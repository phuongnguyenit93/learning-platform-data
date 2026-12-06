# Unit Testing Domain Rules and Integration Testing ORM Behavior

A Hibernate application can pass many unit tests and still fail against a real database: wrong column types, cascades that do not save children, lazy associations triggering queries outside a transaction, unique constraints only checked at flush time, or two transactions overwriting data without optimistic locking detecting it. Conversely, a project with many integration tests can still allow paying for a cancelled order if domain rules are not verified.

The two test groups answer two different questions:

- **Domain rule unit test:** is the business logic correct for a specific state and action?
- **ORM behavior integration test:** do Hibernate, mappings, transactions, and the database work together properly to save, load, query, and protect data according to the contract?

**Principle:** test rules where the rules are enforced; test persistence using Hibernate and a database. Mocking a repository does not prove a query is correct, and booting a Spring context does not replace unit tests for domain logic.

> **Version scope:** examples use modern Java, JUnit Jupiter 5, AssertJ, Jakarta Persistence, and Hibernate ORM 6.x. Spring examples use `@DataJpaTest` and `TestEntityManager`. Hibernate 5.x uses `javax.persistence` and has some different integration APIs. Cross-check against the project's Hibernate, Spring Boot, JDBC driver, and DB versions.

---

## 1. Two Test Types Protect Two Different Contracts

| Criterion | Domain rule unit test | ORM integration test |
| --- | --- | --- |
| Target | Entity/domain service/value object | Hibernate + mapping + database |
| Database | Not needed | Usually needs a real DB or equivalent engine |
| Spring context | Not needed | JPA slice or appropriate context |
| Speed | Very fast | Slower, requires setup/cleanup |
| Best at detecting | Invariants, state transitions, calculations, validation | Mapping, SQL, constraints, cascade, lazy loading, transactions, dialect |
| Test doubles | Can mock gateway/clock | Usually do not mock EntityManager/Hibernate |

Example requirement "cannot pay a cancelled order":

- Unit test calls `order.markPaid()` on a CANCELLED Order and verifies the exception.
- Integration test loads a CANCELLED Order from the database, calls the service, flushes, and confirms the transaction does not write unauthorized changes.

One test protects the domain invariant; the other proves the invariant is applied through the persistence path.

## 2. Test Pyramid for Hibernate Applications

```mermaid
flowchart TB
    E["End-to-end / system tests<br/>Few, verify critical flows"]
    I["ORM integration tests<br/>Hibernate + DB + migrations"]
    U["Domain unit tests<br/>Rules, state transitions, value objects"]
    E --> I
    I --> U
```

Unit tests form a wide layer and run frequently. ORM integration tests focus on risky mappings and behavior. End-to-end tests verify a few flows spanning multiple components. This is not a fixed ratio; the goal is to place tests at the right boundary.

## 3. Identify Domain Rules Before Writing Tests

Suppose an order management application has the following rules:

1. A new Order starts in DRAFT.
2. Only a DRAFT Order may have order lines added.
3. An Order must have at least one line before confirmation.
4. Only a CONFIRMED Order may be paid.
5. A CANCELLED Order cannot be paid.
6. The quantity of each line must be greater than 0.
7. Lines in an Order must use the same currency.
8. The total amount equals the sum of the line subtotals.

| Rule | Input state | Action | Result |
| --- | --- | --- | --- |
| Default state | New Order | Constructor | DRAFT |
| Add line | DRAFT | Add valid quantity | Line added |
| Add line invalid | DRAFT | Quantity = 0 | Rejected |
| Add after confirm | CONFIRMED | Add line | Rejected |
| Confirm empty | DRAFT, no lines | Confirm | Rejected |
| Confirm valid | DRAFT, has lines | Confirm | CONFIRMED |
| Pay valid | CONFIRMED | Pay | PAID |
| Pay cancelled | CANCELLED | Pay | Rejected |
| Currency invariant | DRAFT, USD | Add EUR line | Rejected |
| Total | DRAFT, multiple lines | Calculate | Exact sum |

This table helps derive test cases from the domain contract rather than from DB table structure.

## 4. Write a Domain Model That Can Be Tested Independently

An entity can be both a JPA entity and contain business behavior. Unit tests do not need to initialize Hibernate just to invoke plain Java methods.

Value object:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(
        BigDecimal amount,
        Currency currency) {

    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);

        if (amount.scale() > 4) {
            throw new IllegalArgumentException(
                "Amount has too many decimal places"
            );
        }
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money multiply(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        return new Money(
            amount.multiply(BigDecimal.valueOf(quantity)),
            currency
        );
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Currency mismatch"
            );
        }
    }
}
```

`Money` is an immutable value object with no database ID and no dependency on Session. The scale limit in the example is an illustrative policy; real systems must decide rounding/precision according to currency and financial rules.

### Unit Test for Money

```java
import static org.assertj.core.api.Assertions.*;

import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.Test;

class MoneyTest {

    private static final Currency USD =
        Currency.getInstance("USD");

    @Test
    void addsAmountsInSameCurrency() {
        Money first = new Money(
            new BigDecimal("10.25"), USD
        );
        Money second = new Money(
            new BigDecimal("4.75"), USD
        );

        Money total = first.add(second);

        assertThat(total.amount())
            .isEqualByComparingTo("15.00");
        assertThat(total.currency()).isEqualTo(USD);
    }

    @Test
    void rejectsDifferentCurrencies() {
        Money usd = new Money(
            new BigDecimal("10.00"),
            Currency.getInstance("USD")
        );
        Money eur = new Money(
            new BigDecimal("10.00"),
            Currency.getInstance("EUR")
        );

        assertThatThrownBy(() -> usd.add(eur))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("Currency mismatch");
    }

    @Test
    void rejectsNonPositiveQuantity() {
        Money price = new Money(
            new BigDecimal("12.50"), USD
        );

        assertThatThrownBy(() -> price.multiply(0))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

`isEqualByComparingTo` is suitable for `BigDecimal` when scales differ but numerical values are equal. `BigDecimal.equals` compares scale as well, so `15.0` and `15.00` are not equal according to `equals`.

## 5. Unit Testing Aggregate State Transitions

An Order can control its state through business methods:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.Currency;

public class Order {

    public enum Status {
        DRAFT, CONFIRMED, PAID, CANCELLED
    }

    public record Line(
            String productCode,
            int quantity,
            Money unitPrice) {

        public Line {
            Objects.requireNonNull(productCode);
            Objects.requireNonNull(unitPrice);

            if (productCode.isBlank()) {
                throw new IllegalArgumentException(
                    "Product code is required"
                );
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "Quantity must be positive"
                );
            }
        }

        public Money subtotal() {
            return unitPrice.multiply(quantity);
        }
    }

    private Status status = Status.DRAFT;
    private final List<Line> lines = new ArrayList<>();

    public Status status() {
        return status;
    }

    public List<Line> lines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(Line line) {
        requireStatus(Status.DRAFT);
        Objects.requireNonNull(line);

        if (!lines.isEmpty()) {
            Currency expected =
                lines.get(0).unitPrice().currency();

            if (!expected.equals(
                    line.unitPrice().currency())) {
                throw new IllegalArgumentException(
                    "All lines must use one currency"
                );
            }
        }
        lines.add(line);
    }

    public Money total() {
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An empty order has no total"
            );
        }

        Money result = lines.get(0).subtotal();
        for (int i = 1; i < lines.size(); i++) {
            result = result.add(lines.get(i).subtotal());
        }
        return result;
    }

    public void confirm() {
        requireStatus(Status.DRAFT);
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "Cannot confirm an empty order"
            );
        }
        total();
        status = Status.CONFIRMED;
    }

    public void markPaid() {
        requireStatus(Status.CONFIRMED);
        status = Status.PAID;
    }

    public void cancel() {
        if (status == Status.PAID) {
            throw new IllegalStateException(
                "A paid order requires a refund workflow"
            );
        }
        if (status == Status.CANCELLED) {
            throw new IllegalStateException(
                "Order is already cancelled"
            );
        }
        status = Status.CANCELLED;
    }

    private void requireStatus(Status expected) {
        if (status != expected) {
            throw new IllegalStateException(
                "Expected " + expected + " but was " + status
            );
        }
    }
}
```

The example uses `List.get(0)` for Java 17+ compatibility. Newer collection APIs can use `getFirst()` if the project runs on Java 21+.

### Unit Test for Transitions

```java
import static org.assertj.core.api.Assertions.*;

import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.Test;

class OrderTest {

    private final Currency usd =
        Currency.getInstance("USD");

    private Money money(String amount) {
        return new Money(new BigDecimal(amount), usd);
    }

    private Order orderWithOneLine() {
        Order order = new Order();
        order.addLine(
            new Order.Line("SKU-1", 2, money("12.50"))
        );
        return order;
    }

    @Test
    void startsAsDraft() {
        assertThat(new Order().status())
            .isEqualTo(Order.Status.DRAFT);
    }

    @Test
    void confirmsOrderWithLines() {
        Order order = orderWithOneLine();
        order.confirm();

        assertThat(order.status())
            .isEqualTo(Order.Status.CONFIRMED);
    }

    @Test
    void rejectsConfirmingEmptyOrder() {
        Order order = new Order();

        assertThatThrownBy(order::confirm)
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("empty order");
    }

    @Test
    void rejectsAddingLineAfterConfirmation() {
        Order order = orderWithOneLine();
        order.confirm();

        assertThatThrownBy(() ->
            order.addLine(
                new Order.Line("SKU-2", 1, money("3.00"))
            )
        ).isInstanceOf(IllegalStateException.class);
    }

    @Test
    void onlyConfirmedOrderCanBePaid() {
        Order order = new Order();

        assertThatThrownBy(order::markPaid)
            .isInstanceOf(IllegalStateException.class);

        order.addLine(
            new Order.Line("SKU-1", 1, money("5.00"))
        );
        order.confirm();
        order.markPaid();

        assertThat(order.status())
            .isEqualTo(Order.Status.PAID);
    }

    @Test
    void computesTotalFromAllLines() {
        Order order = new Order();
        order.addLine(
            new Order.Line("SKU-1", 2, money("12.50"))
        );
        order.addLine(
            new Order.Line("SKU-2", 3, money("4.00"))
        );

        assertThat(order.total().amount())
            .isEqualByComparingTo("37.00");
    }
}
```

These tests run fast and need no database. If `confirm()` is modified incorrectly, the test pinpoints the error right at the domain boundary.

## 6. Verify Invariants with Multiple Inputs

Rules for quantity, money, status, and limits often have many boundaries:

- Quantity: negative, 0, 1, large values.
- Amount: negative, 0, large scale, extremely large values.
- Currency: same currency, different currency, null.
- Status: all valid and invalid states for each command.
- Collection: empty, single element, multiple elements.
- Text: null, blank, whitespace, Unicode, exceeding length limit.

JUnit parameterized tests:

```java
import static org.assertj.core.api.Assertions.*;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

class OrderLineTest {

    static Stream<Integer> invalidQuantities() {
        return Stream.of(-10, -1, 0);
    }

    @ParameterizedTest
    @MethodSource("invalidQuantities")
    void rejectsInvalidQuantity(int quantity) {
        assertThatThrownBy(() ->
            new Order.Line(
                "SKU-1",
                quantity,
                new Money(
                    new BigDecimal("1.00"),
                    Currency.getInstance("USD")
                )
            )
        ).isInstanceOf(IllegalArgumentException.class);
    }
}
```

Use parameterized tests for inputs that are equivalent under a rule. Do not create hundreds of duplicate cases just to inflate test counts.

## 7. Unit Tests Do Not Need to Mock Every Dependency

A common anti-pattern:

```java
@Mock
Order order;

when(order.getStatus()).thenReturn(Order.Status.DRAFT);
```

This test does not verify real Order logic. It only verifies mock behavior.

For domain objects and value objects:

- Create real instances.
- Call real methods.
- Check state/result/exception.
- Use clock or ID generator abstractions if determinism is needed.
- Mock external boundaries such as payment gateways, email senders, or external pricing services.

Application service example:

```java
class CapturePaymentService {

    private final OrderRepository orders;
    private final PaymentGateway gateway;

    CapturePaymentService(
            OrderRepository orders,
            PaymentGateway gateway) {
        this.orders = orders;
        this.gateway = gateway;
    }

    void capture(long orderId) {
        Order order = orders.getRequired(orderId);
        order.confirm();
        gateway.capture(order.total());
        order.markPaid();
        orders.save(order);
    }
}
```

Service unit tests can mock the repository/gateway to verify orchestration, while Order domain unit tests must still test invariants independently. Real payment workflows need to handle authorization, idempotency, timeouts, compensation, and transaction boundaries; do not arbitrarily call an external gateway inside a DB transaction.

## 8. Inject Clock for Deterministic Time Testing

Do not let a domain service call `Instant.now()` directly if logic depends on time and needs exact boundary testing.

```java
public class SubscriptionPolicy {

    private final Clock clock;

    public SubscriptionPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

```java
@Test
void expiresAtBoundaryIsExpired() {
    Instant boundary =
        Instant.parse("2026-01-01T00:00:00Z");

    Clock clock = Clock.fixed(
        boundary,
        ZoneOffset.UTC
    );

    SubscriptionPolicy policy =
        new SubscriptionPolicy(clock);

    assertThat(policy.isExpired(boundary)).isTrue();
}
```

Do not use `Thread.sleep` to test time when you can control Clock. Sleep makes tests slow and flaky due to scheduler/CI load.

## 9. Inject ID Generator When Domain Needs Deterministic IDs

If a domain service needs to generate an ID before saving, an abstraction can be injected:

```java
public interface IdGenerator {
    UUID nextId();
}
```

In unit tests, use a deterministic implementation:

```java
final class FixedIdGenerator implements IdGenerator {

    private final UUID id;

    FixedIdGenerator(UUID id) {
        this.id = id;
    }

    @Override
    public UUID nextId() {
        return id;
    }
}
```

No need to mock static `UUID.randomUUID()` across every test. A small abstraction clarifies who owns ID issuance.

If Hibernate is responsible for generating IDs via `@GeneratedValue`, domain unit tests do not need to verify DB ID generation; that belongs to ORM integration tests.

## 10. Test Domain Events via State and Facts

If an aggregate emits domain events, unit tests should confirm that valid commands produce the right events, invalid commands do not produce success events, payloads and event order match expectations, and replay/apply does not perform external side effects outside the domain.

```java
@Test
void paymentCaptureProducesDomainEvent() {
    Order order = confirmedOrder();

    order.markPaid();

    assertThat(order.domainEvents())
        .singleElement()
        .isInstanceOf(PaymentCaptured.class);
}
```

`domainEvents()` is an illustrative API provided by the aggregate. Do not assume Hibernate Envers or JPA lifecycle callbacks automatically emit true domain events.

Unit tests do not verify outbox transactions. Only integration tests with a transaction/database prove that an entity update and an outbox row are committed or rolled back together.

---

## 11. When Is an Integration Test with Hibernate Needed?

Whenever the outcome depends on mappings/provider/database, testing against a real persistence stack is required.

| Behavior group | What needs to be proven |
| --- | --- |
| Entity mapping | Columns, data types, nullability, enums, converters |
| Identifier | IDENTITY/SEQUENCE/UUID generated properly |
| Associations | FKs, owning side, join columns, composite keys |
| Cascade/orphan removal | Entity graph persisted/removed properly |
| Lazy loading | Fetch behavior and Session boundaries |
| Queries | HQL/JPQL/Criteria/native SQL and pagination |
| Constraints | NOT NULL, UNIQUE, FK, CHECK |
| Transactions | Commit, rollback, isolation |
| Optimistic locking | Version conflict detected |
| Generated values | Defaults, triggers, generated columns hydrated |
| Auditing | Envers callbacks/revisions if used by the project |
| Schema migrations | Migrations create a schema compatible with mappings |

You do not need an integration test for every getter/setter. Focus on behavior that depends on persistence.

## 12. Why Mocking EntityManager Is Not an ORM Integration Test

```java
@Mock
EntityManager entityManager;

when(entityManager.find(Order.class, 10L))
    .thenReturn(order);
```

This mock does not run Hibernate mapping metadata, SQL generation, the JDBC driver, database constraints, transaction synchronization, flush/dirty checking, cascade/lazy behavior, entity listeners, or dialect-specific SQL.

It is useful for unit testing an application service if the service depends directly on EntityManager, but it cannot prove persistence behavior.

**A test that only mocks a repository does not prove the repository query is correct.** To verify queries, you need a database.

## 13. Using JUnit Jupiter and Spring Data JPA Slice Tests

For Spring Boot projects, `@DataJpaTest` creates a test slice focused on JPA components.

```java
import static org.assertj.core.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;

@DataJpaTest
class PurchaseOrderRepositoryTest {

    @Autowired
    TestEntityManager entityManager;

    @Autowired
    PurchaseOrderRepository repository;

    @Test
    void savesAndFindsOrder() {
        PurchaseOrder order =
            new PurchaseOrder("SO-001", new BigDecimal("25.00"));

        entityManager.persist(order);
        entityManager.flush();
        entityManager.clear();

        PurchaseOrder loaded =
            repository.findById(order.getId()).orElseThrow();

        assertThat(loaded.getOrderNumber())
            .isEqualTo("SO-001");
    }
}
```

This is an illustrative example. Constructors and getters must exist on the project's actual entity.

### Why Call `flush()`?

`persist()` typically only places the entity into the persistence context. Hibernate may defer SQL until flush/commit. `flush()` forces Hibernate to synchronize pending changes to the database, enabling the test to catch constraint violations, SQL type/mapping errors, invalid associations, and generated SQL failures.

### Why Call `clear()`?

`clear()` detaches all entities from the current persistence context. When the repository reads again, Hibernate must load data from the database instead of returning the same managed instance from the L1 cache.

Without `clear()`, a test may pass because the object is still in memory even if the row in the DB was never read back.

## 14. Flush and Reload: A Very Important Pattern

```java
entityManager.persist(entity);
entityManager.flush();
entityManager.clear();

Entity loaded = entityManager.find(
    Entity.class,
    entity.getId()
);

assertThat(loaded.getValue()).isEqualTo(expected);
```

Meaning of the three steps:

1. Persist: asks the ORM to manage the entity.
2. Flush: sends SQL to the DB and surfaces errors.
3. Clear/reload: confirms mappings can read back the saved data.

If you only assert on the original object immediately after `persist`, the test may fail to verify database state.

### When Do You Need to Test an Actual Commit?

`@DataJpaTest` typically runs tests inside a transaction and rolls back after each test. Flush + clear still tests SQL and reloads within that transaction, but does not prove all post-commit behavior.

Cases requiring a real transaction commit: `afterCommit` event listeners, transactional outbox relays reading only committed rows, transaction synchronization, isolation between two transactions, visibility from another connection/session, deferred constraints, or DB-specific commit triggers.

Use dedicated tests that manage transactions explicitly instead of relying on default rollback semantics.

## 15. Testing Constraints by Flushing

Suppose the database has a unique constraint:

```java
@Entity
@Table(
    name = "customers",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customer_email",
        columnNames = "email"
    )
)
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String email;

    protected Customer() {}

    public Customer(String email) {
        this.email = email;
    }
}
```

Integration test:

```java
@Test
void databaseRejectsDuplicateEmail() {
    entityManager.persist(new Customer("a@example.test"));
    entityManager.flush();

    entityManager.persist(new Customer("a@example.test"));

    assertThatThrownBy(entityManager::flush)
        .isInstanceOf(PersistenceException.class);
}
```

The specific exception wrapper can be a different Hibernate/JPA/Spring exception depending on the stack. Tests can assert root cause/SQL state if needed, but avoid depending on DB driver message text unless it is a contract.

`@NotNull` or validation annotations may catch errors at the application/provider layer. They do not replace a database NOT NULL constraint, because external writers can still bypass validation. If data integrity is critical, schema constraints and integration tests confirming them are needed.

## 16. Testing Enum, Converter, and Embeddable Mappings

Enum mapping example:

```java
@Enumerated(EnumType.STRING)
@Column(nullable = false)
private OrderStatus status;
```

Integration tests should persist the entity, flush, clear, reload, and confirm the enum is read correctly. Using `EnumType.STRING` avoids ordinal-position dependency when enums are reordered, though renaming an enum constant can still affect stored data; a migration is needed if the database contract changes.

### AttributeConverter

```java
@Converter
public class CurrencyConverter
        implements AttributeConverter<Currency, String> {

    @Override
    public String convertToDatabaseColumn(Currency value) {
        return value == null ? null : value.getCurrencyCode();
    }

    @Override
    public Currency convertToEntityAttribute(String value) {
        return value == null ? null : Currency.getInstance(value);
    }
}
```

Pure Java converter tests can verify encoding/decoding. Integration tests must prove Hibernate applies the converter to the right field, column type, and query parameter.

### Embedded Value Object

```java
@Embeddable
public class Address {

    private String street;
    private String city;
    private String postalCode;

    protected Address() {}

    public Address(
            String street,
            String city,
            String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }
}
```

Test mappings to confirm fields sit in the right columns, null semantics, and overrides if `@AttributeOverride` is used.

## 17. Testing Cascade and Orphan Removal with a Real DB

Example Order containing OrderLines:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

A unit test can confirm `removeLine` modifies the collection per domain rules. However, only an integration test proves Hibernate executes the orphan DELETE as expected.

```java
@Test
void removingLineDeletesOrphanRow() {
    PurchaseOrder order = createOrderWithTwoLines();

    entityManager.persist(order);
    entityManager.flush();

    Long orderId = order.getId();
    Long removedLineId = order.getLines().get(0).getId();

    order.removeLine(removedLineId);

    entityManager.flush();
    entityManager.clear();

    PurchaseOrder loaded =
        entityManager.find(PurchaseOrder.class, orderId);

    assertThat(loaded.getLines()).hasSize(1);
    assertThat(entityManager.find(
        OrderLine.class,
        removedLineId
    )).isNull();
}
```

The helper `createOrderWithTwoLines` must establish bidirectional associations properly, e.g., `line.setOrder(order)` if the mapping requires the owning side.

In bidirectional associations, JPA relies on the owning side to write the FK. If you only add a line to the inverse collection without setting the owning side, the in-memory collection may look right, but the FK is not saved.

```java
public void addLine(OrderLine line) {
    lines.add(line);
    line.setOrder(this);
}
```

Integration tests must flush/clear/reload to catch this bug.

## 18. Testing Lazy Loading at the Proper Session Boundary

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

Test inside a transaction:

```java
@Test
void loadsCustomerWhenAssociationIsAccessed() {
    PurchaseOrder order = createAndPersistOrder();
    entityManager.flush();
    entityManager.clear();

    PurchaseOrder loaded =
        entityManager.find(PurchaseOrder.class, order.getId());

    assertThat(loaded.getCustomer().getName())
        .isEqualTo("Alpha Ltd");
}
```

This test only proves the association can be loaded within the current persistence context. It does not prove API serialization is safe after the Session closes.

To test the lazy boundary after detachment, ensure the transaction/EntityManager is truly closed or the entity is detached and the association is uninitialized. Accessing the association afterward can throw `LazyInitializationException`. Do not access the association before closing the Session.

In production, DTOs are usually mapped inside the transaction rather than returning detached entities for a JSON serializer to trigger lazy fields.

## 19. Testing Repository Queries Against a Database

A repository query:

```java
@Query("""
    select o
    from PurchaseOrder o
    where o.status = :status
      and o.createdAt >= :from
    order by o.createdAt desc, o.id desc
    """)
List<PurchaseOrder> findRecent(
    OrderStatus status,
    Instant from
);
```

Integration tests should create distinguishable data: an order with a different status, an order before the timestamp, an order right on the boundary, two orders with the same timestamp to test tie-break sorting, and some unrelated rows.

Then assert the exact IDs/order. Do not just assert size equals two if the query could return two wrong rows.

## 20. Testing Pagination and Count Queries

A repository returning `Page<T>` typically executes a content query and may execute a count query.

```java
Page<PurchaseOrder> page =
    repository.findByStatus(
        OrderStatus.PAID,
        PageRequest.of(
            1,
            10,
            Sort.by("createdAt").descending()
                .and(Sort.by("id").descending())
        )
    );

assertThat(page.getContent()).hasSize(10);
assertThat(page.getTotalElements()).isEqualTo(expectedTotal);
assertThat(page.getTotalPages()).isEqualTo(expectedPages);
```

Fixture data must be large enough to test page boundaries. If using a non-unique sort field, row ordering can be unstable; add a unique tie-breaker like ID.

For DTO projections, verify constructor/property binding, null handling, enums/converters, native projection aliases, count queries, and that Hibernate does not unnecessarily hydrate the entire entity graph.

## 21. Testing Native SQL and Dialect

Native queries can depend on table/column names, SQL dialect, JSON functions, window functions, CTEs, RETURNING/generated keys, pagination syntax, collation, and timezone behavior.

A native query running on H2 is not guaranteed to run on production PostgreSQL/MySQL/Oracle. If native SQL is critical, integration tests should run on the exact compatible DB engine/version or a supported engine with sufficiently close semantics. H2 remains useful for simple logic, but is not an oracle for every dialect.

## 22. Testing Generated IDs and Database Defaults

ID generation can depend on the database: `IDENTITY`, `SEQUENCE`, UUID, custom generators, or database triggers/defaults.

```java
@Test
void generatesSequenceId() {
    PurchaseOrder order = new PurchaseOrder("SO-100");

    entityManager.persist(order);
    entityManager.flush();

    assertThat(order.getId()).isNotNull();
}
```

If an ID strategy fetches a value before INSERT, the ID may be ready earlier than flush. With the identity strategy, Hibernate may need to execute INSERT to retrieve the generated key. Do not write domain unit tests assuming every strategy issues IDs at the same time.

If a column has `DEFAULT CURRENT_TIMESTAMP`, test without setting the field in Java, flush, and verify the DB-generated value is synchronized by Hibernate per the mapping. Run on the target DBMS because generated-value retrieval differs across dialects/drivers.

## 23. Testing Transaction Rollback

Resource-local transaction example:

```java
EntityManager em =
    entityManagerFactory.createEntityManager();
Long id = null;

try {
    em.getTransaction().begin();

    PurchaseOrder order =
        new PurchaseOrder("SO-ROLLBACK");

    em.persist(order);
    em.flush();
    id = order.getId();

    em.getTransaction().rollback();
} finally {
    em.close();
}

EntityManager verifier =
    entityManagerFactory.createEntityManager();
try {
    assertThat(verifier.find(PurchaseOrder.class, id))
        .isNull();
} finally {
    verifier.close();
}
```

Do not use `getTransaction()` with a container-managed Spring EntityManager.

In Spring Boot tests, `@DataJpaTest` usually opens a transaction and rolls back after the test. To test rollback mid-test, `TestTransaction` or `TransactionTemplate` can be used depending on the test framework.

Verify state using a new transaction/Session, avoiding L1 cache still holding the rolled-back entity.

## 24. Testing Optimistic Locking with Two Persistence Contexts

Entity:

```java
@Version
private long version;
```

Goal: two transactions load version 3 together; transaction A commits an update, transaction B tries to update stale version 3 and hits a conflict.

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant B as Transaction B
    participant DB as Database
    A->>DB: Load row version=3
    B->>DB: Load row version=3
    A->>DB: UPDATE ... WHERE version=3
    DB-->>A: 1 row updated, version=4
    B->>DB: UPDATE ... WHERE version=3
    DB-->>B: 0 rows updated
    B-->>B: OptimisticLockException
```

Do not test with two references to the same managed entity in one Session; two independent EntityManagers/Sessions and separate transactions are needed.

Pseudocode:

```java
// Each callback runs with an independent EntityManager/transaction.
PurchaseOrder first = transactionA(() ->
    entityManagerA.find(PurchaseOrder.class, orderId)
);

PurchaseOrder second = transactionB(() ->
    entityManagerB.find(PurchaseOrder.class, orderId)
);

transactionA(() -> {
    PurchaseOrder managed =
        entityManagerA.find(PurchaseOrder.class, orderId);
    managed.rename("A");
    entityManagerA.flush();
});

assertThatThrownBy(() ->
    transactionB(() -> {
        PurchaseOrder managed =
            entityManagerB.merge(second);
        managed.rename("B");
        entityManagerB.flush();
    })
).hasRootCauseInstanceOf(OptimisticLockException.class);
```

This pseudocode must be adapted to concrete transaction/session lifecycles: each transaction has an independent persistence context; the detached entity from B is merged into B's context; do not use an already-closed transaction. Integration tests can be written with two manually opened EntityManagers to avoid an enclosing Spring test transaction.

Use a third EntityManager or a new context to confirm A's value persists and the version incremented. Do not only assert the exception while ignoring the final state.

## 25. Testing Isolation and Transaction Semantics

Isolation levels, locking, and visibility can differ across DBMSs. Questions to test:

- Does transaction B see A's uncommitted update?
- When A commits, does B re-reading see the new state?
- Are there lost updates if `@Version` is omitted?
- Does a pessimistic lock block or time out as intended?
- Are unique constraints checked immediately or deferred until commit?
- Are deadlocks reported and retried at the proper boundary?
- Is a read-only transaction actually read-only per the DB/provider contract?

Do not assume H2 behavior matches the production database. If semantics affect correctness, test on the target engine.

---

## 26. Choosing a Database for Integration Tests

| Environment | Pros | Limitations |
| --- | --- | --- |
| H2 in-memory | Fast setup, convenient for simple tests | Differs in dialect, types, locks, JSON, sequences, and plans |
| Testcontainers with PostgreSQL/MySQL/... | Close to production DB, tests real migrations/SQL | Slower, requires suitable Docker/runtime |
| Embedded database of same engine family | Can simplify setup | Not every DBMS has an equivalent embedded mode |
| Shared test DB | Can test realistic infrastructure | Requires isolation, cleanup, and preventing test data collisions |

**Choose the database based on the risk being tested.** A pure Java converter test does not need Testcontainers; a PostgreSQL-specific native query should run on real PostgreSQL.

### Why Can H2 Create a False Sense of Security?

H2 may accept syntax that the production DB rejects or vice versa; type conversion/timestamp precision, JSON/array/collation, locking/isolation, identity/sequence, query optimizer, and constraint deferral also differ.

If the production project runs PostgreSQL, use a PostgreSQL container for critical mapping/query/constraint tests.

## 27. Testcontainers Example with PostgreSQL

Illustrative dependencies, with versions managed by an appropriate BOM:

```kotlin
dependencies {
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.postgresql:postgresql")
}
```

Test:

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class PurchaseOrderPostgresTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("app_test")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void databaseProperties(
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
    TestEntityManager entityManager;

    @Test
    void persistsOrderOnPostgres() {
        PurchaseOrder order =
            new PurchaseOrder("SO-POSTGRES");

        entityManager.persist(order);
        entityManager.flush();
        entityManager.clear();

        PurchaseOrder loaded =
            entityManager.find(
                PurchaseOrder.class,
                order.getId()
            );

        assertThat(loaded).isNotNull();
        assertThat(loaded.getOrderNumber())
            .isEqualTo("SO-POSTGRES");
    }
}
```

JUnit/Testcontainers/Spring Boot imports must match project versions. `@DynamicPropertySource` is Spring Test support. Image tags should be pinned according to CI/security policy; do not default to `latest`.

If the build uses Flyway/Liquibase, configure tests to run real migrations and avoid conflicting schema auto-generation. Do not let Hibernate generate a schema different from production migrations and conclude that mappings are verified.

## 28. Testing Migrations, Not Just Hibernate DDL

In production, schemas are usually managed by Flyway or Liquibase. Integration tests should verify migrations create the exact schema expected by Hibernate mappings.

1. Initialize an empty DB.
2. Run migrations from the beginning.
3. Boot Hibernate to validate mappings.
4. Persist/load several key entities.
5. Check required constraints/indexes.
6. If there is an upgrade path, create the schema at an old version, seed legacy data, and run new migrations.
7. Verify old data is still readable and new invariants are enforced.

```properties
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
```

`validate` checks some mapping/schema differences supported by Hibernate; it does not prove every index, trigger, RLS policy, or business constraint is present. Verify those via migration assertions/DB catalog queries if important.

## 29. Testing Repositories Against a Database with Deterministic Data

Fixtures should have distinct names and IDs, without relying on INSERT order.

```java
@BeforeEach
void setUp() {
    entityManager.persist(
        new PurchaseOrder("SO-001", OrderStatus.DRAFT)
    );
    entityManager.persist(
        new PurchaseOrder("SO-002", OrderStatus.PAID)
    );
    entityManager.persist(
        new PurchaseOrder("SO-003", OrderStatus.PAID)
    );

    entityManager.flush();
    entityManager.clear();
}
```

```java
@Test
void findsOnlyPaidOrders() {
    List<PurchaseOrder> result =
        repository.findByStatus(OrderStatus.PAID);

    assertThat(result)
        .extracting(PurchaseOrder::getOrderNumber)
        .containsExactlyInAnyOrder("SO-002", "SO-003");
}
```

Do not assert a specific order if the query lacks ORDER BY. SQL row order is not guaranteed unless requested.

Fixtures must be independent per test, not relying on ID sequences starting at 1, execution order, warm cache from another test, or a shared DB row without cleanup.

## 30. Testing Associations and Foreign Keys

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

Test whether an Order without a Customer is rejected, whether the actual FK is created, whether deleting a referenced Customer is blocked or cascades per policy, whether reloading the association retrieves the right Customer, whether the owning side is set properly, and whether N+1 occurs when reading Order/Customer lists.

Do not rely solely on the in-memory object graph. Flush/clear/reload proves FK and association mappings.

With `@OneToMany`, test cascade persist/remove, orphan removal, owning side, and collection ordering. Do not use `CascadeType.ALL` just to make a test pass; cascades must reflect aggregate ownership.

## 31. Testing Optimistic/Pessimistic Locking

`@Version` should be tested with two independent transactions. Assertions should confirm version increments, stale updates are rejected, the application translates conflicts properly, and retries do not execute side effects twice.

If using `@Lock(LockModeType.PESSIMISTIC_WRITE)`, tests require two transactions and controlled timeouts. Verify the DBMS supports the corresponding lock semantics; timeout exceptions/SQL states can vary.

Do not use `Thread.sleep()` as primary synchronization between transactions; use latches/barriers and bounded timeouts. Only test locking when the application truly relies on it to protect invariants.

## 32. Testing Service Transaction Boundaries

A `@Transactional` service can have important semantics: multiple repository calls in one transaction, rollback on exception, `REQUIRES_NEW`, `readOnly=true`, after-commit listeners, outbox rows committing alongside entities, and lazy loading within the transaction.

A unit test mocking repositories does not prove any of these. Use Spring integration tests or `TransactionTemplate` to check DB state via a new transaction after commit/rollback.

### Testing Outbox Atomicity

Within one transaction:

```java
orderRepository.save(order);
outboxRepository.save(event);
```

Test two cases:

1. Commit: Order and Outbox row coexist.
2. Rollback: neither exists.

This is an integration test for transaction atomicity. Consumer delivery/idempotency needs separate tests at the messaging layer.

## 33. Testing Envers If the Application Enables Auditing

If an entity has `@Audited`, integration tests should prove revisions are created when entities change via the ORM, revision types match ADD/MOD/DEL, actor metadata is attached properly, rollbacks leave no revisions for uncommitted changes, history queries return expected snapshots, and audit table migrations are compatible.

```java
@Test
void recordsEntityRevision() {
    PurchaseOrder order =
        new PurchaseOrder("SO-AUDIT");

    entityManager.persist(order);
    entityManager.flush();

    Long id = order.getId();

    order.confirm();
    entityManager.flush();

    entityManager.clear();

    AuditReader reader =
        AuditReaderFactory.get(entityManager);

    List<Number> revisions =
        reader.getRevisions(PurchaseOrder.class, id);

    assertThat(revisions).hasSizeGreaterThanOrEqualTo(2);
}
```

Ensure the entity is `@Audited`, Envers dependency matches the version, and transaction/session semantics are appropriate. Do not depend on absolute revision numbers if fixtures/bootstrapping can generate other revisions.

## 34. Testing Tenant Isolation Using Two Tenants

With Hibernate `@TenantId`, integration tests should have at least two tenants and easily colliding data.

```text
tenant alpha:
  Order SO-001, id=101

tenant beta:
  Order SO-001, id=102
```

Test Sessions for alpha and beta separately, confirming mapped HQL/`find` only sees the proper scope per the version contract. Add negative tests for native SQL, tenant mismatch, composite FKs, application cache keys, and background jobs.

Do not only test that the resolver returns the right string; test actual database results.

## 35. Testing Generated Values and Triggers

If using DB defaults/triggers/generated columns:

1. Run migrations creating the default/trigger.
2. Persist entity without setting the generated field.
3. Flush.
4. Confirm Hibernate synchronizes the generated value or reloads per mapping.
5. Open another Session to verify the persisted value.
6. Test UPDATE events if a trigger fires on update.
7. Run against the target DBMS.

H2 may not faithfully emulate triggers, RETURNING, precision, or generated keys of the production engine.

## 36. Testing Entity Equality and Collections

Entity equality can depend on an ID generated after persist:

```java
Set<PurchaseOrder> orders = new HashSet<>();
PurchaseOrder order = new PurchaseOrder(...);

orders.add(order);
entityManager.persist(order);

assertThat(orders.contains(order)).isTrue();
```

If `hashCode()` depends on the ID and the ID changes after the entity has been placed into a HashSet, lookup can fail.

Do not apply a single `equals/hashCode` implementation blindly to every entity. Define identity semantics and test transient/persistent states, proxy/concrete classes, same DB identity across two persistence contexts, HashSet before/after persist, composite IDs, and detached/merged instances.

## 37. Distinguishing Test Slices from Full Application Integration Tests

| Test type | Components started | When to use |
| --- | --- | --- |
| Pure unit | Domain class/service | Business rules |
| `@DataJpaTest` | JPA repositories, Hibernate, test DB | Mapping/query/ORM |
| `@JdbcTest` | JDBC layer | SQL/JdbcTemplate |
| `@SpringBootTest` | Nearly entire application context | Transaction/security/event integration across beans |
| End-to-end | App + external dependencies/test environment | Cross-system user flows |

Do not use `@SpringBootTest` for every repository query if `@DataJpaTest` suffices. Long context startup slows the feedback loop and makes tests harder to isolate.

Conversely, `@DataJpaTest` does not prove security filters establish tenant context before a transaction; that behavior needs testing at a broader integration boundary.

## 38. Test Configuration Should Not Accidentally Differ from Production

Dangerous differences:

- Production PostgreSQL vs. test H2.
- Production Flyway migrations vs. test `ddl-auto=create-drop`.
- Production `open-in-view=false` vs. test keeping Session open.
- Production L2 cache enabled vs. test lacking provider.
- Production UTC timezone vs. test using local timezone.
- Production isolation level differing from test.
- Production naming strategy/dialect differing from test.
- Production Envers/RLS/tenant resolver disabled in test.

Unit tests do not need Spring properties. ORM integration tests use compatible DB engines and real migrations when needed. Some tests can use H2 if behavior is portable. You do not need to clone the entire production infrastructure for every unit test.

## 39. Default Rollback in Transactional Tests: Benefits and Limits

Spring `@DataJpaTest` typically runs each test inside a transaction and rolls it back afterward.

Benefits: easy test isolation, no manual cleanup needed in many cases, faster than dropping/creating the DB for each test.

Limits:

- Does not verify commit callbacks as a truly committed transaction would.
- May not see visibility from another connection/transaction like production.
- Deferred constraints may only be checked at commit.
- Async consumers do not automatically see uncommitted data.
- Other threads do not automatically join the test transaction.

When a test needs a real commit, design explicit transaction boundaries and separate cleanup. Do not assume `@Transactional` on a test method always simulates an application transaction.

## 40. Test Cleanup and Parallel Execution

Isolation approaches:

- Transaction rollback per test.
- Separate database/container per test suite.
- Separate schema per worker/test.
- Unique namespace for test data.
- Truncate/delete in dependency order if sharing a DB.
- Appropriate Testcontainers lifecycle.
- Never let parallel tests write to the same shared row.

If tests run in parallel, a `Statistics.clear()` or resetting a shared DB/cache can affect other tests. Inspect shared resources, not just test source code.

## 41. Testing Migrations with Legacy Data

A migration can succeed on an empty database yet fail on real data.

1. Create the schema at the old version.
2. Insert representative data, including edge cases/nulls/duplicate candidates.
3. Run the migration to the new version.
4. Check row counts and transformed values.
5. Check unique/FK/not-null constraints.
6. Boot Hibernate to validate mappings.
7. Load old entities and perform a new write.
8. Confirm no data was assigned the wrong tenant/currency/status.

This is a critical integration test when changing entity columns, enum values, ID types, or tenant models.

## 42. Do Not Assert Overly Detailed SQL Text Unless It Is a Contract

A test comparing the full SQL string is brittle when Hibernate changes aliases, whitespace, parameter ordering, or dialects.

Assert behavior instead: query returns the right rows, constraints are enforced, statement counts stay within budget in appropriate tests, query plans/indexes are verified separately if required by performance contracts, and SQL shape/fingerprint is asserted only with clear justification.

If native SQL is a contract owned by the application, test SQL behavior against the target DB without depending on unimportant formatting.

## 43. Testing Query Counts: Avoiding Brittle Tests

A SQL counting test can be useful to prevent N+1:

```java
long before = statistics.getPrepareStatementCount();

List<OrderDto> result = service.listOrders();

entityManager.flush();

long delta =
    statistics.getPrepareStatementCount() - before;
```

`Statistics` is typically a shared `SessionFactory` counter. In an isolated, sequential test where fixtures/setup finish before reading `before`, the delta is more meaningful. In production concurrency, do not use this approach to measure per-request counts.

You can assert "no more than 3 SQL statements for page size 20" if the query is stable and the test is isolated. Avoid asserting exactly 1 statement if Hibernate/provider can validly issue count/sequence/metadata statements. Assert query counts across page sizes to catch linear N+1 growth; low SQL counts alone do not guarantee fast queries.

## 44. Test Timeouts and Avoiding Flaky Tests

Do not use sleep to wait for a DB lock or async job when better synchronization primitives exist.

Use `CountDownLatch` or `CyclicBarrier` to synchronize threads, Awaitility/polling with timeouts, DB transaction/lock timeouts, container health checks, fixed Clocks, and unique fixtures.

Always put an overall timeout on concurrency tests so CI does not hang indefinitely. Do not assert a query finishes under 5ms on shared runners; latency tests need stable environments and realistic thresholds.

## 45. Testing Exception Translation

Hibernate/JDBC exceptions can be translated by Spring into `DataIntegrityViolationException`, `OptimisticLockingFailureException`, or other exceptions depending on the call path.

Test at two layers:

- ORM/database integration test proving the real constraint/conflict occurs.
- Application service test proving the error is translated into an appropriate domain/API response.

Do not force the domain model to depend on Hibernate exception types. Domain exceptions describe business meaning; persistence exceptions are handled at the repository/application boundary.

## 46. Testing Security and Tenant Resolvers at the Right Layer

A `@DataJpaTest` can manually open a tenant Session and test `@TenantId` query scoping. However, it does not automatically test HTTP headers, principal membership, filter ordering, ThreadLocal cleanup, async propagation, or unauthorized tenant switching.

Separate clearly:

- ORM test: tenant A Session only sees A's data.
- Security integration test: a user without membership in A cannot create a Session/request for A.
- Database security test: RLS/DB role cannot read another tenant if policy requires it.

## 47. Testing Timezones and Precision

Temporal fields easily diverge across JVM, JDBC, and database: `Instant`, `OffsetDateTime`, `LocalDateTime`, timestamp with/without time zone, database precision, JVM timezone, DST, and driver conversions.

Integration tests should set timezones explicitly, use values with definite offsets/precision, and compare according to the actual contract. A DB storing only microseconds may truncate nanoseconds; do not assert a round trip preserves 9 digits if the schema cannot do so.

## 48. Testing Decimal and Numeric Precision

With `BigDecimal`:

- `precision`/`scale` mappings must match.
- Rounding mode is decided in the domain/application, not left to the DB.
- Test maximum boundary values and maximum scale.
- Check overflow/constraint behavior.
- Compare numerically using `isEqualByComparingTo` when scale is not part of the contract.

```java
@Column(precision = 19, scale = 2)
private BigDecimal amount;
```

If the real database column has a different scale, round trips may alter the value. Integration tests on the target DB will catch this.

## 49. Testing Batch Behavior and Persistence Context Size

A batch job processing thousands of entities needs tests for SQL batching, flush/clear correctness, associations after detachment, optimistic versions, memory/GC, transaction atomicity, and mid-batch failures.

You do not need absolute performance tests on every CI run. Use integration correctness tests and a separate benchmark suite with large datasets.

## 50. Testing Callbacks, Listeners, and Lifecycle

If using `@PrePersist` / `@PreUpdate`, Hibernate interceptors, event listeners, Envers revision listeners, or custom generators:

- Unit tests can test pure Java helper logic.
- Integration tests must prove the callback is actually invoked by Hibernate at the appropriate lifecycle phase.
- Verify expected ordering and rollback semantics.
- Do not just call `listener.onEvent(...)` directly and conclude Hibernate wiring works; that is only a listener unit test.

## 51. Testing Merge and Detached Entities

`merge()` has different semantics from `persist()`: the passed entity may be detached; Hibernate copies state to another managed instance; the caller's object does not necessarily become managed; associations/cascade merge can affect the graph; version conflicts can arise.

Integration test:

1. Persist entity.
2. Flush/clear to detach.
3. Modify the detached instance per the use case.
4. Merge in a new transaction.
5. Flush/clear/reload.
6. Assert state and version.
7. Test stale version or invalid association.

Do not only assert that the object passed to `merge()` has the right fields; check the managed result and DB state.

## 52. Testing Delete Semantics

Distinguish `EntityManager.remove(entity)`, JPQL/HQL bulk delete, native SQL DELETE, database `ON DELETE CASCADE`, and Hibernate `@OnDelete`/soft-delete mappings if used.

These paths do not share the same callbacks, cascades, Envers behavior, cache invalidation, or version semantics. Test the exact path the application uses. If multiple paths exist, each has its own contract.

## 53. Testing Cache Behavior and Non-ORM SQL

If using L2/query cache, test cache hits/misses across new Sessions, invalidation on update/delete, association caches, external SQL writers, and multi-tenant isolation. Do not rely on exact counters if provider/version differences can issue extra lookups; focus on behavior.

If the application uses `JdbcTemplate`, stored procedures, or CDC, test SQL predicates/tenant filters, constraints, transaction sharing, cache invalidation, rollback, and idempotency. JPA slice tests can configure JdbcTemplate with the same transaction manager, but confirm they share the same resource semantics per the stack.

## 54. Test Data Builders and Object Mothers

Long fixtures make tests hard to read:

```java
PurchaseOrder order = new PurchaseOrder(
    "SO-001",
    OrderStatus.CONFIRMED,
    customer,
    address,
    paymentMethod,
    currency,
    createdAt
);
```

Builders can help:

```java
PurchaseOrder order = anOrder()
    .withNumber("SO-001")
    .forCustomer(customer)
    .withStatus(OrderStatus.CONFIRMED)
    .withTotal(money("100.00", "USD"))
    .build();
```

Defaults must be domain-valid; override only fields relevant to the test; do not hide important behavior; allow creating invalid fixtures explicitly; do not reuse mutable entities across tests.

## 55. Use Behavior-Describing Test Names and Arrange–Act–Assert

Clear names:

```java
@Test
void rejectsPaymentWhenOrderIsCancelled() {}
```

```java
@Test
void reloadsOrderLinesAfterCascadePersistAndFlush() {}
```

A readable unit test typically has three parts:

```java
@Test
void cannotAddLineAfterConfirmation() {
    // Arrange
    Order order = confirmedOrder();

    // Act + Assert
    assertThatThrownBy(() ->
        order.addLine(validLine())
    ).isInstanceOf(IllegalStateException.class);
}
```

Integration tests follow the same structure, though Arrange may include fixture persistence and flush; Act runs the repository/service; Assert typically clears/reloads or inspects the DB.

## 56. One Test Should Verify One Primary Behavior

Not necessarily one assertion. A test can verify multiple fields of the same behavior. For instance, `savesOrderWithLines` can check the order, lines, and foreign keys after reload.

Do not combine cascade persist, optimistic locking, Envers, pagination, rollback, and tenant switching into a single test. When it fails, the root cause is hard to pinpoint and setups become interdependent.

## 57. Avoid Test Execution Order Dependencies

Anti-patterns:

- Test A creates static singleton data that test B uses.
- ID sequences must start at 1.
- Test B assumes the cache is warmed by test A.
- Using shared DB rows without cleanup.
- A test calls `Statistics.clear()` while another test runs.
- Pinning method order to "fix" a race.

Each test should prepare its own state and be able to run independently. If large shared fixtures are needed, manage lifecycle at the suite level and ensure tests do not mutate shared state.

## 58. Separate Performance Tests from Correctness Suites

Do not run tight latency assertions on CPU-shared CI runners:

```java
assertThat(duration.toMillis()).isLessThan(10);
```

Timing depends on JVM warmup, CPU scheduling, container startup, disk/network, and DB load.

Separate unit correctness, ORM integration correctness, performance benchmarks with controlled environments/seeds/concurrency, load tests, and regression guards like query counts. A query-count test catches N+1 more reliably than an "API under 20ms" test.

## 59. Testing Database Failure Modes

Depending on criticality, you may test lost connections, query timeouts, deadlocks, constraint violations, serialization failures, database unavailability at startup, pool exhaustion, rollbacks, replica lag, and migration failures.

You do not need to simulate every failure in every repository test. Create a dedicated failure-injection/integration suite for resilience and transaction policies.

## 60. Evaluating Test Coverage Properly

High code coverage does not prove behavior is correct. A unit test can execute every line of `markPaid()` without asserting the right state/exception. An integration test can run a query whose fixture fails to distinguish cases.

Prioritize coverage by business invariants, boundary cases, persistence mapping risks, transactions/concurrency, external SQL paths, migrations, and security/tenant boundaries. Coverage tools are signals for finding unexecuted code, not substitutes for meaningful assertions.

## 61. When to Use Property-Based and Mutation Testing?

For domain calculations/state machines with many inputs, property-based testing (e.g., jqwik) can uncover edge cases. Properties for Money might include: adding the same currency preserves currency; adding zero preserves value; associativity holds within precision/rounding; currency mismatch is always rejected. Use `BigDecimal` and define scale/rounding explicitly.

Mutation testing makes small code changes, such as removing a validation condition, to see if tests fail. If removing the check "only CONFIRMED can become PAID" still passes tests, a unit test for the invariant may be missing. Use mutation testing for critical domain rules; not necessarily for the entire integration suite.

## 62. A Clear Test Directory Structure

```text
src/
  main/java/
    domain/
      Order.java
      Money.java
    application/
      CapturePaymentService.java
    persistence/
      PurchaseOrderEntity.java
      PurchaseOrderRepository.java

  test/java/
    domain/
      OrderTest.java
      MoneyTest.java
    application/
      CapturePaymentServiceTest.java
    persistence/
      PurchaseOrderRepositoryTest.java
      PurchaseOrderMappingTest.java
      OrderConcurrencyTest.java
    migration/
      SchemaMigrationTest.java
```

Package names depend on the project. What matters is organizing tests by the behaviors they protect, not necessarily mirroring every production file.

---

## 63. Common Testing Mistakes

1. **Mocking a domain entity to test a rule:** mocks do not run real logic. Instantiate real domain objects.
2. **Only testing repositories with mocks:** does not run Hibernate/SQL/database. Add integration tests.
3. **Only asserting entities after persist:** objects may only sit in L1 cache. Flush, clear, and reload.
4. **Not flushing:** constraints may not have fired yet. Flush where DB errors should surface.
5. **Not clearing before reload:** may just read the managed object. Clear or open a new EntityManager.
6. **Assuming DataJpaTest proves commit:** test transactions normally roll back at test end. Test commit/after-commit separately.
7. **Using H2 to conclude production native SQL is right:** dialects/locking/types differ. Use Testcontainers with the target DB.
8. **Using ddl-auto=create-drop instead of migrations:** test schema differs from production. Run Flyway/Liquibase and validate mappings.
9. **Testing lazy associations while Session remains open:** misses detached/serialization boundaries. Test DTO mapping and lazy access after close when needed.
10. **Setting only the inverse side of a bidirectional relation:** the owning-side FK may not be saved. Maintain both sides and flush/reload.
11. **Thinking cascade ALL is always right:** can accidentally delete shared entities. Test ownership lifecycles.
12. **Testing optimistic locking in the same persistence context:** no stale concurrent state. Use two EntityManagers/transactions.
13. **Using Thread.sleep to test locking:** flaky and slow. Use barriers/latches and timeouts.
14. **Testing that ID always equals 1:** sequences/containers/test order can vary. Assert non-null/uniqueness.
15. **Testing BigDecimal with equals when scale is not part of the contract:** 10.0 differs from 10.00 by equals. Use numeric comparison.
16. **Testing time with sleep:** scheduler-dependent. Inject `Clock.fixed`.
17. **Mocking static UUID everywhere:** coupling and complexity. Inject `IdGenerator` when the domain needs it.
18. **Turning service unit tests into Hibernate tests:** wrong mocking layer or overly broad context boot. Separate orchestration and ORM behavior.
19. **Assuming DataJpaTest tests security filters:** test security/tenant resolvers at the request boundary.
20. **Shared mutable fixtures:** order-dependent tests. Use independent setup/rollback/isolation.
21. **Asserting only result size:** a query can return the wrong rows of the same count. Assert IDs/fields.
22. **Pagination without a tie-break sort:** unstable order. Add a unique sort key.
23. **Asserting overly detailed SQL strings:** Hibernate changes aliases/whitespace. Assert DB behavior/query contracts.
24. **Not testing migrations with legacy data:** seed old data and run real upgrades.
25. **Not testing database-generated values:** run on the target engine.
26. **Testing Envers only by calling listeners directly:** really persist/update and query `AuditReader`.
27. **Native SQL forgetting tenant predicates:** test SQL/RLS/constraints per policy.
28. **Overly tight performance assertions in CI:** benchmark separately, use query-count guards.
29. **Resetting Statistics during parallel tests:** isolate shared resources.
30. **High coverage without asserting outcomes:** assertions must tie to business/persistence contracts.

---

## 64. Hands-On Exercises

1. **Unit test Money:** add same currency, reject mismatch, negative/0 quantity, and scale/rounding policy.
2. **Unit test Order state machine:** DRAFT, CONFIRMED, PAID, CANCELLED; test every valid and invalid transition.
3. **Inject Clock:** test expiration before, at, and after boundary; do not use sleep.
4. **Inject ID generator:** fake deterministic implementation, independent of UUID randomness.
5. **Cascade persist:** create Order and two OrderLines, persist parent, flush, clear, reload.
6. **Orphan removal:** remove one line, flush, clear, verify row deleted.
7. **Lazy loading:** test association inside Session and after detachment; design DTO before Session closes.
8. **Constraints:** duplicate business key and invalid FK; flush to prove DB constraint.
9. **Pagination:** seed identical statuses/timestamps; test stable sort, page boundaries, count, and projections.
10. **Optimistic locking:** two EntityManagers/transactions load the same version; one commits, the other fails as stale.
11. **Rollback:** persist entity and outbox in a transaction then roll back; new context confirms neither exists.
12. **Migration upgrade:** create old schema, seed legacy data, run migrations, and validate mappings.
13. **Native query:** use PostgreSQL Testcontainers, test CTE/window function/JSON operator.
14. **Envers:** persist/update/delete audited entity, use AuditReader to inspect revisions and rollback.
15. **Classify suites:** determine unit/integration/end-to-end for domain invariants, FKs, pagination, concurrency, tenant security, outbox atomicity, and API serialization.

---

## 65. Self-Check Questions

**1. What question does a domain unit test answer?**  
Whether business rules and state transitions are correct for specific inputs/states.

**2. What question does an ORM integration test answer?**  
Whether Hibernate mappings, SQL, transactions, and the database fulfill the persistence contract.

**3. Do you need to boot Spring/Hibernate to test Money?**  
No.

**4. Does mocking a repository prove the SQL query is correct?**  
No.

**5. Why is flush important?**  
It forces Hibernate to sync pending changes to the DB and surfaces SQL/constraint errors early.

**6. Why clear before reload?**  
To remove managed entities from the L1 persistence context and confirm data can be read back from the DB.

**7. Does persist always execute INSERT immediately?**  
No; SQL may be deferred until flush/commit depending on the strategy.

**8. Does DataJpaTest usually roll back after a test?**  
Yes, by default Spring Boot JPA slices run tests in a transaction and roll back.

**9. Why is testing a real commit necessary?**  
To verify after-commit callbacks, visibility from other transactions, deferred constraints, and outbox relays.

**10. Can H2 replace PostgreSQL in every integration test?**  
No; dialects, types, locking, and query behavior differ.

**11. When should Testcontainers be used?**  
When correctness depends on DB engine/version/driver, migrations, native SQL, or concurrency semantics.

**12. Do entity unit tests need Hibernate annotations to be active?**  
No, if only testing pure Java logic.

**13. Why not mock domain entities in rule unit tests?**  
Mocking bypasses the real implementation under test.

**14. What does Clock.fixed help with?**  
It creates deterministic time, avoiding sleep/flaky boundary tests.

**15. When should an ID generator be injected?**  
When domain/application logic needs IDs and deterministic values in tests are required.

**16. What should cascade integration tests verify?**  
Persist/remove/orphan semantics and FK rows after flush/clear/reload.

**17. Why is the owning side important?**  
It determines which mapping writes the FK to the database.

**18. How do you test lazy loading?**  
Ensure the association is uninitialized, then access it inside/outside the Session per expected behavior.

**19. Why are two EntityManagers needed for optimistic lock tests?**  
To have two independent persistence contexts and stale versions.

**20. What should optimistic locking tests check besides the exception?**  
Final state/version in the DB via a new context.

**21. Is testing a unique constraint only with Bean Validation enough?**  
No; database constraints need integration tests.

**22. Why not assert that IDs always start at 1?**  
Sequences/identity and test environments do not guarantee fixed values.

**23. How should BigDecimal be compared when scale is not part of the contract?**  
Compare numeric values, e.g., AssertJ `isEqualByComparingTo`.

**24. Which DB should native SQL tests run against?**  
The target DBMS/dialect or a confirmed equivalent engine.

**25. Where should migration tests start?**  
An old schema version with representative legacy data, then running the actual upgrade.

**26. Does merge turn the input object into a managed one?**  
Not necessarily; it returns the managed instance that receives the copied state.

**27. Does bulk delete share the same callback/cascade semantics as remove(entity)?**  
No; bulk DML bypasses the entity lifecycle differently.

**28. Why can query-count tests be flaky?**  
Global Statistics, concurrent tests, sequence/setup SQL, and different providers/versions.

**29. Should performance tests use a 5ms threshold in shared CI?**  
Usually no; latency is affected by the environment. Separate benchmarks out.

**30. Does high code coverage guarantee rules are correct?**  
No; meaningful assertions and boundary test cases are required.

**31. When is property-based testing suitable?**  
When there are many input combinations/invariants expressible as properties.

**32. What does mutation testing help with?**  
Checking whether the test suite detects when logic is altered incorrectly.

**33. Can security tenant resolver tests use only DataJpaTest?**  
No, if HTTP/auth filters need testing; a broader test boundary is required.

**34. Why avoid Thread.sleep to synchronize concurrency tests?**  
It depends on the scheduler and easily flakes; use latches/barriers/timeouts.

**35. What should a good integration test check?**  
Real persistence behavior via Hibernate and DB, with isolated fixtures, flush/reload, and contract-based assertions.

---

## 66. Checklist for Building a Hibernate Test Suite

### Domain Unit Tests

1. [ ] Test critical invariants and state transitions.
2. [ ] Use real domain objects; do not mock the logic under test.
3. [ ] Test input boundaries: null, blank, zero, negative, maximum.
4. [ ] Test calculations/rounding/currency semantics.
5. [ ] Inject Clock/ID generator when deterministic behavior is needed.
6. [ ] Mock external gateways at the application boundary.
7. [ ] Do not start Hibernate/DB if unnecessary.
8. [ ] Use behavior-describing test names.
9. [ ] Isolate fixtures; do not share mutable objects.
10. [ ] Add parameterized/property tests when helpful.

### ORM Integration Tests

11. [ ] Use Hibernate and a real database or engine compatible with the risks being tested.
12. [ ] Test real migrations/schema when the project uses a migration tool.
13. [ ] Persist, flush, clear, and reload for important behaviors.
14. [ ] Test generated IDs, enums, converters, embeddables, and column precision.
15. [ ] Test PK/FK/UNIQUE/CHECK/NOT NULL constraints.
16. [ ] Test cascade, owning side, and orphan removal.
17. [ ] Test lazy boundaries and DTO mapping.
18. [ ] Test repository queries, sorting, pagination, and projections.
19. [ ] Test transaction rollback/commit per required semantics.
20. [ ] Test optimistic/pessimistic locking when the application relies on them.
21. [ ] Test DB-generated values/triggers on the target DB.
22. [ ] Test native SQL/JDBC paths separately.
23. [ ] Test Envers/tenant/cache behavior if used by the application.
24. [ ] Test legacy migrations with old data.
25. [ ] Do not mock EntityManager and call it ORM integration.

### Test Suite and Operations

26. [ ] Separate unit, ORM integration, system, and performance suites.
27. [ ] Do not depend on test order or fixed sequence IDs.
28. [ ] Isolate databases/caches/Statistics when running in parallel.
29. [ ] Use timeouts/synchronization for concurrency tests.
30. [ ] Avoid tight latency assertions in shared CI.
31. [ ] Keep test data free of real secrets/PII.
32. [ ] Record DB engine/version and migration state explicitly in test setup.
33. [ ] Clean up Testcontainers/resources properly per lifecycle.
34. [ ] Create regression tests for previously occurring bugs.
35. [ ] Review test coverage by risk, not just line percentage.

## 67. Summary

- **Unit tests** protect domain rules: invariants, calculations, state transitions, and validation.
- **ORM integration tests** protect behavior needing Hibernate/database: mapping, SQL, constraints, associations, flush, transactions, lazy loading, and concurrency.
- **Mocking repositories/EntityManager does not test real Hibernate.**
- **Flush + clear + reload** is an essential pattern to avoid asserting only L1 cache state.
- **`@DataJpaTest`** is useful for repository/JPA slices, but defaults to transaction rollback and does not cover full security/request lifecycles.
- **Testcontainers** fits when DB dialects, migrations, constraints, native SQL, or locking affect correctness.
- **Two independent EntityManagers and transactions** are needed to test real optimistic locking.
- **Fast unit tests do not replace integration tests**, and broad integration tests do not replace unit tests for individual business invariants.
- Tests must be isolated, deterministic, and verify behavior rather than unstable implementation details.
- Performance, security, and migration tests have their own boundaries; do not cram everything into one repository test.

**Final takeaway:** use unit tests to prove "domain rules do not allow invalid state," and use integration tests to prove "Hibernate and the database carry out what the application requests." When both test layers protect the same contract from two sides, business bugs and persistence bugs are caught where they are easiest to understand and fix.

---

## References

1. [Hibernate ORM User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): mapping, persistence context, flushing, transactions, locking, and SQL behavior.
2. [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): semantics of EntityManager, persist/merge, relationships, transactions, and optimistic locking.
3. [Spring Boot Reference — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html): test slices, `@DataJpaTest`, `@SpringBootTest`, and test database configuration.
4. [Spring Boot Data JPA Test API](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/test/autoconfigure/orm/jpa/DataJpaTest.html): scope of JPA slice tests.
5. [Testcontainers for Java](https://java.testcontainers.org/): running isolated database services in integration tests.
6. [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): lifecycle, parameterized tests, assertions, and test execution.
7. [AssertJ Core](https://assertj.github.io/doc/): fluent assertions for Java tests.
8. [Flyway Documentation](https://documentation.red-gate.com/flyway): managing schema migrations.
9. [Liquibase Documentation](https://docs.liquibase.com/): change logs and database migrations.

Examples are learning templates; adjust imports, constructors, transaction management, and test configuration according to your project's Java/Hibernate/Spring Boot/DB versions. Integration tests only prove the execution paths they actually run; list critical writers and database behaviors to avoid missing non-ORM paths.
