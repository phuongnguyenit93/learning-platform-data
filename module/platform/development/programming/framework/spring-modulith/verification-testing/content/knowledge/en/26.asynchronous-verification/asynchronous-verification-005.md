# Handling Eventual Consistency in Assertions

> **Chapter:** Async verification  
> **Curriculum:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Focus:** Writing accurate assertions when one Spring Modulith module has committed data while another module, read model, or integrated system **has not yet reflected the change**. This lesson combines `ApplicationModules`, `@ApplicationModuleTest`, post-commit events, JPA, integration tests, and CI quality gates.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **eventual consistency** and distinguish it from lost data, uncommitted transactions, or stale-read caches.
2. Identify the right **observation point** and **completion criterion** for an asynchronous assertion, including entity ID, state, and version.
3. Write `Awaitility.untilAsserted(...)` for eventually consistent read models instead of guessing durations with `Thread.sleep(...)`.
4. Distinguish producer **event publication**, transaction commit, and consumer **projection commit**.
5. Design integration tests for an `orders → orderviews` flow using `@ApplicationModuleListener`, JPA, and a public query API.
6. Detect false positives caused by stale data, wrong IDs, lower versions, overly weak assertions, or transactions holding stale snapshots.
7. Test terminal failures, retries, duplicates, and out-of-order events; recognize the limits of asserting data **does not exist**.
8. Choose `@ApplicationModuleTest`, full integration, Testcontainers, and HTTP E2E scopes according to the claim to prove.
9. Integrate eventual consistency verification and dependency boundaries into CI quality gates.

**Central question:** The order API returns a valid `orderId`, yet the endpoint reading from another module's read model returns “not found” for a few hundred milliseconds. **Should the test fail immediately, sleep a fixed time, or await a bounded condition?**

The answer depends on the system's **consistency contract**. If the read model is designed to update eventually, the test must allow acceptable lag while rejecting incorrect outcomes indefinitely.

## 2. What Is Eventual Consistency in a Modular Monolith?

In Spring Modulith, application modules run inside the same application yet can have **distinct transaction boundaries and execution timings**. Even without Kafka, asynchronous post-commit event handling creates a window where data across modules is temporarily out of sync.

Example:

- `orders` is the **source of truth** for orders.
- `orderviews` owns the **read model** optimized for fast queries.
- `orders` publishes `OrderPlaced` inside the order creation transaction.
- `orderviews` uses `@ApplicationModuleListener` to run after commit and build the projection in a separate transaction.
- A GET right after POST may not yet find the projection even though the order in `orders` already exists.

~~~mermaid
sequenceDiagram
    participant C as Test/Client
    participant O as orders
    participant DB1 as Orders DB
    participant EV as Spring Events
    participant V as orderviews
    participant DB2 as Projection DB

    C->>O: place(customerId)
    O->>DB1: INSERT order in T1
    O->>EV: publish OrderPlaced
    O->>DB1: COMMIT T1
    O-->>C: orderId
    C->>V: find(orderId) attempt 1
    V-->>C: Optional.empty
    Note over C,V: This may be valid lag
    EV-->>V: @ApplicationModuleListener after commit
    V->>DB2: UPSERT projection in T2
    V->>DB2: COMMIT T2
    C->>V: find(orderId) attempt 2
    V-->>C: OrderView(sourceVersion=1, PLACED)
~~~

**Core point:** `Optional.empty()` on the first read **is not necessarily a bug** if the contract states the read model updates asynchronously. However, if the system promises immediate *read-your-writes*, that behavior could be a design flaw or a bug.

### Two Consistency Models Not to Conflate

| Requirement | Expected observation | Appropriate test |
| --- | --- | --- |
| **Strong/transactional consistency** | Right after synchronous API success, reading from the authoritative source sees the data | Immediate assertion within committed boundary |
| **Eventual consistency** | Projection catches up to source state within a reasonable deadline | Condition await on read model with deadline |
| **Session read-your-writes** | A specific client reads its own writes | Test session/token/routing per contract |
| **Monotonic reads** | Client never sees an older version than already observed | Verify version/routing/caching |
| **Causal ordering** | Projection does not let an older event overwrite a newer event | Version/out-of-order tests |
| **Durable recovery** | After failure/restart, projection eventually converges | Persistent publication + recovery integration |

*Eventual consistency* does not mean “everything will unconditionally be fine eventually”. The system needs reliable event delivery, recoverable consumers, idempotent logic, and observable status when convergence fails.

## 3. Distinguishing Three Facts: Source Committed, Event Published, Projection Visible

For one order creation command, there are at least three distinct assertions:

~~~text
P — Published:
    OrderPlaced(orderId, sourceVersion=1) was published.

S — Source committed:
    OrderEntity(orderId) committed in orders.

V — View visible:
    OrderView(orderId, sourceVersion=1, state=PLACED)
    committed in orderviews and is readable.
~~~

| Milestone | Evidence | Do not infer |
| --- | --- | --- |
| `publishEvent(...)` called | Producer emitted event in current mechanism | Transaction T1 definitely committed |
| `PublishedEvents` contains event | Test observed producer-emitted event | Consumer listener succeeded |
| Order readable after T1 | Source data committed | Projection already synchronized |
| Listener invoked | Consumer began processing | Transaction T2 committed |
| Read model returns matching ID, version, state | Projection holds desired result | Event registry survives restarts |
| Registry publication completed | Listener finished per registry semantics | All external business steps finished |

A test verifying only **P** can pass while **V** fails. There is no contradiction: they are **two independent claims**.

### When Is an Assertion Considered Successful?

In this example, the completion criterion is:

> “For the newly created `orderId`, the public query API of `orderviews` returns a projection with the **same ID**, **same customerId**, **`sourceVersion = 1`**, and **`state = PLACED`** within the agreed wait budget.”

This is stronger than “`findAll()` has at least one row” or “listener logged success”, because it proves the exact **request**, exact **data**, and exact **version**.

## 4. The Trap of Immediate Assertions

Common mistake:

~~~java
UUID orderId = orders.place("CUS-01");

// May run before consumer T2 commits.
assertThat(orderViews.find(orderId)).isPresent();
~~~

Because `orderviews` updates asynchronously, results can vary:

~~~text
Run 1: projection committed before assert -> PASS
Run 2: listener not yet scheduled       -> FAIL
Run 3: DB pool busy                     -> FAIL
Run 4: warm context, idle thread pool   -> PASS
~~~

**This is a flaky test caused by an assertion mismatched with the consistency contract.** Not necessarily broken business logic.

### Another Mistake: Adding Thread.sleep

~~~java
UUID orderId = orders.place("CUS-01");
Thread.sleep(2_000);
assertThat(orderViews.find(orderId)).isPresent();
~~~

- Consumer finishes in 20 ms → test still wastes 2 seconds.
- Consumer finishes in 2,100 ms → test fails even when permitted by contract.
- Consumer never runs → test only reports absence with poor diagnostics.
- Consumer updates the **wrong version** → `isPresent()` still passes.

**Solution:** Wait for **contract-compliant outcomes**, not a fixed duration.

## 5. Basic Assertion Patterns with Awaitility

Awaitility retries a predicate or assertion until the condition holds or the deadline expires.

### 5.1. Waiting for Existence by Exact ID

~~~java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() ->
                assertThat(orderViews.find(orderId)).isPresent());
~~~

This condition improves on `Thread.sleep` and checks the exact `orderId`. Yet it **only proves existence**; if the projection can be stale or wrong, stronger assertions are needed.

### 5.2. Waiting for a Complete Snapshot

~~~java
await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            var snapshot = orderViews.find(orderId);
            assertThat(snapshot).isPresent();

            var view = snapshot.orElseThrow();
            assertThat(view.orderId()).isEqualTo(orderId);
            assertThat(view.customerId()).isEqualTo(customerId);
            assertThat(view.sourceVersion()).isEqualTo(1L);
            assertThat(view.state()).isEqualTo(OrderViewState.PLACED);
        });
~~~

**Strength:** Each poll fetches one snapshot and validates **ID + payload + version + state on that same snapshot**. It avoids accidentally mixing states from two separate queries.

### 5.3. Predicate Form with until

~~~java
await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .until(() -> orderViews.find(orderId)
                .filter(view -> view.sourceVersion() == 1L)
                .filter(view -> view.state() == OrderViewState.PLACED)
                .isPresent());
~~~

`until` is concise for boolean predicates. `untilAsserted` usually produces richer failure messages when checking multiple fields. Pick **one** style clear enough for your goal.

### 5.4. Do Not Blindly Ignore All Exceptions

If the database is briefly unavailable, an application may retry according to policy. However, if a query hits `SQLGrammarException` from a missing table or HTTP 401 from bad auth, ignoring all exceptions turns a crisp defect into a vague timeout.

Classify them:

- **Valid temporary states:** `Optional.empty()` or `PROCESSING` per contract → keep polling.
- **Transient policy-covered errors:** 429/503, dropped connections in resilience scenarios → bounded retries with logging.
- **Terminal errors / bugs:** Schema mismatch, access denied, unparseable payload → fail clearly without swallowing errors.

Never add `ignoreExceptions()` blindly just to make tests “stable”.

## 6. Sample Module Layout: orders → orderviews

Illustrative project structure:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/                               # Source application module
│   ├── OrderCommands.java                 # Public API
│   ├── OrderPlaced.java                   # Public event
│   └── internal/
│       ├── OrderApplicationService.java
│       └── persistence/
│           ├── OrderEntity.java
│           └── OrderRepository.java
└── orderviews/                            # Read-model application module
    ├── OrderViews.java                   # Public query API
    ├── OrderView.java                    # Public snapshot
    ├── OrderViewState.java               # Public enum
    └── internal/
        ├── OrderPlacedProjectionListener.java
        ├── OrderViewQueryService.java
        └── persistence/
            ├── OrderViewEntity.java
            └── OrderViewRepository.java
~~~

Spring Modulith typically detects direct subpackages under the application root as application modules. Root packages form default APIs; `internal` holds private implementation.

### Ownership Conventions

- `orders` owns the **authoritative business data** for orders.
- `orderviews` owns the query projection; it never directly mutates source-of-truth orders.
- The consumer may import `orders.OrderPlaced` but **must not** import `orders.internal.persistence.OrderRepository`.
- The projection may temporarily **lag behind** the source. That must be documented in the API contract.

For systems requiring immediate read-your-writes, query the authoritative module directly or design the command response to return the committed producer snapshot. Do not treat an eventual read model as an instant source merely for convenience.

## 7. Producer Source Code: Source of Truth and Public Event

### 7.1. Spring Boot Application

**`src/main/java/com/example/shop/ShopApplication.java`**

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@SpringBootApplication
@EnableAsync
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

`@EnableAsync` lets Spring use an executor for async listeners as configured. It **does not automatically enable** a durable event registry, infinite retries, or exactly-once delivery.

### 7.2. Public API of orders

**`src/main/java/com/example/shop/orders/OrderCommands.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderCommands {
    UUID place(String customerId);
}
~~~

**`src/main/java/com/example/shop/orders/OrderPlaced.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        String customerId,
        long sourceVersion) {}
~~~

The event record belongs to the public API and includes an explicit revision so the consumer knows which source version the projection reflects.

### 7.3. Source Persistence

**`src/main/java/com/example/shop/orders/internal/persistence/OrderEntity.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_orders")
public class OrderEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(nullable = false)
    private String customerId;

    @Column(nullable = false)
    private long sourceVersion = 1L;

    protected OrderEntity() {}

    public OrderEntity(String customerId) {
        this.customerId = customerId;
    }

    public UUID getId() {
        return id;
    }

    public String getCustomerId() {
        return customerId;
    }

    public long getSourceVersion() {
        return sourceVersion;
    }
}
~~~

**`src/main/java/com/example/shop/orders/internal/persistence/OrderRepository.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
~~~

The example uses Java 17+, Jakarta Persistence, and a JPA provider supporting `GenerationType.UUID`. For other ID types, adjust to your database without affecting eventual consistency reasoning.

### 7.4. Service Creating Orders and Publishing Inside T1

**`src/main/java/com/example/shop/orders/internal/OrderApplicationService.java`**

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.orders.OrderCommands;
import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.internal.persistence.OrderEntity;
import com.example.shop.orders.internal.persistence.OrderRepository;

@Service
class OrderApplicationService implements OrderCommands {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Override
    @Transactional
    public UUID place(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                    "customerId must not be blank");
        }

        OrderEntity entity = orders.save(
                new OrderEntity(customerId));

        publisher.publishEvent(new OrderPlaced(
                entity.getId(),
                entity.getCustomerId(),
                entity.getSourceVersion()));

        return entity.getId();
    }
}
~~~

`publishEvent(...)` is invoked **before T1 commits** inside the service body. When called via the transaction proxy with no outer transaction, T1 commits once the method succeeds. Still, the `orderviews` read model needs its own transaction T2 to update.

## 8. Consumer Source Code: Read Model That May Lag the Source

### 8.1. Public Snapshot and Query API

**`src/main/java/com/example/shop/orderviews/OrderViewState.java`**

~~~java
package com.example.shop.orderviews;

public enum OrderViewState {
    PLACED
}
~~~

**`src/main/java/com/example/shop/orderviews/OrderView.java`**

~~~java
package com.example.shop.orderviews;

import java.util.UUID;

public record OrderView(
        UUID orderId,
        String customerId,
        long sourceVersion,
        OrderViewState state) {}
~~~

**`src/main/java/com/example/shop/orderviews/OrderViews.java`**

~~~java
package com.example.shop.orderviews;

import java.util.Optional;
import java.util.UUID;

public interface OrderViews {
    Optional<OrderView> find(UUID orderId);
}
~~~

`Optional.empty()` only means **the projection was not yet observed at read time**. It cannot by itself distinguish a non-existent order ID, a running consumer, a failed consumer, or a lost event. When exposing read models over a public API, design an appropriate strategy for expressing `UNKNOWN`/`PENDING`/`FAILED`.

### 8.2. Projection Entity and Repository

**`src/main/java/com/example/shop/orderviews/internal/persistence/OrderViewEntity.java`**

~~~java
package com.example.shop.orderviews.internal.persistence;

import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import com.example.shop.orderviews.OrderView;
import com.example.shop.orderviews.OrderViewState;

@Entity
@Table(name = "order_views")
public class OrderViewEntity {

    @Id
    private UUID orderId;

    @Column(nullable = false)
    private String customerId;

    @Column(nullable = false)
    private long sourceVersion;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderViewState state;

    protected OrderViewEntity() {}

    public OrderViewEntity(
            UUID orderId,
            String customerId,
            long sourceVersion,
            OrderViewState state) {
        this.orderId = orderId;
        this.customerId = customerId;
        this.sourceVersion = sourceVersion;
        this.state = state;
    }

    public OrderView snapshot() {
        return new OrderView(
                orderId,
                customerId,
                sourceVersion,
                state);
    }
}
~~~

**`src/main/java/com/example/shop/orderviews/internal/persistence/OrderViewRepository.java`**

~~~java
package com.example.shop.orderviews.internal.persistence;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderViewRepository
        extends JpaRepository<OrderViewEntity, UUID> {}
~~~

### 8.3. After-Commit Projection Listener

**`src/main/java/com/example/shop/orderviews/internal/OrderPlacedProjectionListener.java`**

~~~java
package com.example.shop.orderviews.internal;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.orderviews.OrderViewState;
import com.example.shop.orderviews.internal.persistence.OrderViewEntity;
import com.example.shop.orderviews.internal.persistence.OrderViewRepository;

@Component
class OrderPlacedProjectionListener {

    private final OrderViewRepository views;

    OrderPlacedProjectionListener(OrderViewRepository views) {
        this.views = views;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        if (!views.existsById(event.orderId())) {
            views.save(new OrderViewEntity(
                    event.orderId(),
                    event.customerId(),
                    event.sourceVersion(),
                    OrderViewState.PLACED));
        }
    }
}
~~~

This listener follows Spring Modulith's common model: **after commit**, **asynchronous**, and **in its own transaction**. Hence querying `order_views` right after `orders.place(...)` can temporarily return empty.

**Important limitation of this sample code:** `existsById` then `save` illustrates a **single creation event**, not a production-safe upsert under duplicate/concurrent delivery or higher-version updates. When idempotency, conditional version updates, and database constraints are needed, see sections 15–16.

### 8.4. Service Reading the Projection via API

**`src/main/java/com/example/shop/orderviews/internal/OrderViewQueryService.java`**

~~~java
package com.example.shop.orderviews.internal;

import java.util.Optional;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.orderviews.OrderView;
import com.example.shop.orderviews.OrderViews;
import com.example.shop.orderviews.internal.persistence.OrderViewRepository;

@Service
class OrderViewQueryService implements OrderViews {

    private final OrderViewRepository views;

    OrderViewQueryService(OrderViewRepository views) {
        this.views = views;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<OrderView> find(UUID orderId) {
        return views.findById(orderId)
                .map(view -> view.snapshot());
    }
}
~~~

Each call to `OrderViews.find(...)` returns an immutable snapshot, preventing tests from holding a managed JPA entity expecting it to refresh automatically. When the test has no long-lived outer transaction, each poll opens an appropriate read transaction able to observe newly committed rows.

## 9. Producer Module Test: Verify Event, Do Not Wait for Read Model

Place the test in package `com.example.shop.orders`:

**`src/test/java/com/example/shop/orders/OrderPublicationTest.java`**

~~~java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:orders-publication;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrderPublicationTest {

    @Autowired
    OrderCommands orders;

    @Test
    void publishes_order_placed_with_version(
            PublishedEvents events) {

        var orderId = orders.place("CUS-PUBLISH");

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.orderId()).isEqualTo(orderId);
                    assertThat(event.customerId())
                            .isEqualTo("CUS-PUBLISH");
                    assertThat(event.sourceVersion()).isEqualTo(1L);
                });
    }

    @Test
    void invalid_customer_cannot_publish(
            PublishedEvents events) {

        assertThatThrownBy(() -> orders.place(" "))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
~~~

**What is proven:** The producer publishes an `OrderPlaced` event with matching type, `customerId`, `orderId`, and revision.

**What is not proven:** That the `orderviews` listener is loaded, the projection committed, the event survives restarts, or only one unique event was published. `anySatisfy(...)` only requires **at least one** matching event. If cardinality is required, add a count assertion using the API for your library version.

**Why not add Awaitility here?** The test's claim covers producer publication; a module-scoped test may not bootstrap `orderviews`. Waiting for a projection here violates boundaries and makes the test slower/harder to diagnose.

## 10. Consumer Integration Test: Waiting for Data Convergence

To verify `orders → event → orderviews`, use a context with both modules, a transaction manager, and a real database.

**`src/test/java/com/example/shop/OrderProjectionIntegrationTest.java`**

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.TestPropertySource;

import com.example.shop.orders.OrderCommands;
import com.example.shop.orderviews.OrderViews;
import com.example.shop.orderviews.OrderViewState;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:orders-projection;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrderProjectionIntegrationTest {

    @Autowired
    OrderCommands orders;

    @Autowired
    OrderViews orderViews;

    @Test
    void view_eventually_matches_committed_order() {
        String customerId = "CUS-" + UUID.randomUUID();
        UUID orderId = orders.place(customerId);

        await()
                .atMost(Duration.ofSeconds(10))
                .pollInterval(Duration.ofMillis(100))
                .untilAsserted(() -> {
                    var found = orderViews.find(orderId);

                    assertThat(found).isPresent();

                    var view = found.orElseThrow();
                    assertThat(view.orderId()).isEqualTo(orderId);
                    assertThat(view.customerId())
                            .isEqualTo(customerId);
                    assertThat(view.sourceVersion())
                            .isEqualTo(1L);
                    assertThat(view.state())
                            .isEqualTo(OrderViewState.PLACED);
                });
    }
}
~~~

### Why Is This an Eventual Consistency Assertion?

- **Fresh source:** `orders.place(...)` commits a transaction managed by the service.
- **Observation point:** The `OrderViews.find(orderId)` API of the read-model module.
- **Time:** Awaitility allows bounded lag.
- **Correlation:** ID and customer ID come from the exact command just run.
- **Version:** `sourceVersion=1` verifies the projection matches the expected source revision.
- **State:** `PLACED` is the defined business outcome.
- **Clear failure:** If the listener is missing, query is wrong, version mismatches, or T2 rolls back, the condition fails.

### Why Not Use @Transactional on the Test?

If the test method has `@Transactional`, `orders.place(...)` can join the outer test transaction and get rolled back by Spring Test afterward. `AFTER_COMMIT` listeners then have no commit to trigger on. Moreover, a long-running read transaction can hold a stale snapshot, preventing polling from seeing committed projections.

The test above **omits `@Transactional`** so the producer service commits for real and each query executes through the public API Spring bean.

### What Does the 10-Second Budget Mean?

`atMost(10s)` only bounds polling **after `place(...)` returns**. If the requirement is “from HTTP request start to projection readiness under 10 seconds”, start the clock before the request. The 10-second figure here is illustrative; production SLAs require measuring latency distributions under representative load.

## 11. Assertion Anti-Patterns and How to Fix Them

| Assertion or habit | Why it is wrong/weak | How to fix |
| --- | --- | --- |
| `assertThat(find(id)).isPresent()` right after producer | Projection may not be updated yet | Await state with deadline |
| `Thread.sleep(2000)` then assert | Flaky, always waits full duration, poor diagnostics | Await meaningful condition |
| `await().until(() -> countAll() > 0)` | Can pass from stale test data | Query by correlation ID |
| `await().until(() -> find(id).isPresent())` | May only observe a stale version | Assert version + state + payload |
| `await().until(() -> view.version() >= 2)` | Version 3 might be a different state; not necessarily expected | Tie version to state/correlation contract |
| Read entity once and wait for fields to change | Entity/snapshot does not auto-refresh | Query a fresh snapshot on each poll |
| Keep test transaction across polls | Stale snapshot or blocks source commit | Short read transactions; do not wrap T1 |
| `ignoreExceptions()` for all errors | Hides schema/auth/serialization bugs | Retry only defined transient errors |
| `await().until(() -> !find(id).isPresent())` | Can be true right before consumer runs | Controlled negative test; see section 19 |
| Check only `PublishedEvents` | No evidence read model updated | Cross-module integration test |
| Conclude timeout = lost event | Timeout only means “not seen within deadline” | Inspect transactions, listener, and registry |
| Drop `ApplicationModules.verify()` because integration passes | Still allows illegal `internal` imports | Keep architecture gate separate |

A good assertion must be **falsifiable** by significant use-case bugs. If changing the event payload to the wrong `customerId` still lets the test pass, the assertion is too weak.

## 12. Every Poll Must Perform a Meaningful Fresh Read

A seemingly puzzling failure occurs when a task/projection has committed to the database, yet the test keeps reading old state until timeout.

### 12.1. Do Not Reuse a Snapshot Captured Before Awaitility

Wrong:

~~~java
var snapshot = orderViews.find(orderId);

await()
        .atMost(Duration.ofSeconds(10))
        .until(() -> snapshot.isPresent());
~~~

`snapshot` is an `Optional` evaluated before waiting. Repeating the predicate **never re-runs the query**, so the result never changes.

Right:

~~~java
await()
        .atMost(Duration.ofSeconds(10))
        .until(() -> orderViews.find(orderId).isPresent());
~~~

### 12.2. Do Not Hold Stale Managed JPA Entities

Inside a persistence context, JPA maintains a first-level cache. If a test holds an old entity/projection and repeatedly calls getters, it may miss commits from other transactions.

**Solution:** Re-query via a public read API returning immutable snapshots; depending on setup, `EntityManager.clear()`, refresh, or short isolated transactions may be needed, without forcing modules to expose internal `EntityManager` or repositories solely to simplify assertions.

### 12.3. Watch Transaction Isolation

| Isolation / read point | Polling risk | What to check |
| --- | --- | --- |
| Read committed, short transactions | Each query usually sees latest committed data | Still check caches and replicas |
| Repeatable read with long transaction | Can pin an old snapshot | Do not poll inside a long outer transaction |
| Querying via read replica | May have replication lag | Choose observation point per contract |
| Long-TTL application cache | Queries return stale data until TTL expires | Invalidation, version/token, TTL |
| In-memory test database | Does not fully match production DB | Use Testcontainers if isolation/locking matters |

**Waiting longer cannot fix a polling loop that only reads a stale snapshot.** The bug lies in **how you observe**, not in the timeout number.

## 13. Eventual Consistency Must Be Bounded and Diagnosable

A proper test never waits forever:

~~~java
await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() ->
                assertThat(orderViews.find(orderId)).isPresent());
~~~

### Roles of atMost and pollInterval

- `atMost` is the maximum budget allowing the test to observe convergence.
- `pollInterval` sets query cadence; too short adds load, too long slows feedback.
- The condition can succeed early without waiting out the timeout.
- Individual HTTP GET / DB query timeouts must still be bounded; Awaitility is not a complete replacement for network read timeouts.

### Suggested Starting Points by Test Type, Not Defaults

| Environment | Trial initial timeout | Trial initial poll interval |
| --- | --- | --- |
| In-process consumer + H2 | 5–10 seconds | 50–200 ms |
| Ready PostgreSQL Testcontainers | 5–15 seconds | 100–250 ms |
| HTTP `RANDOM_PORT` + local DB | 10–20 seconds | 100–500 ms |
| Broker/registry with retries | Per valid total backoff | Per retry schedule |
| External provider sandbox | Per contract and measured latency | Suitable rate limit/backoff |

These values are starting points for **measurement**. Never blindly set “CI = twice local”; use metrics like p95/p99 with sufficient sample sizes, representative load, and baselines. Functional eventual-success tests and performance SLO tests do not necessarily share the same thresholds.

### What Should Be Reported on Timeout?

Useful diagnostics:

~~~text
workflowId=...
orderId=...
expectedSourceVersion=1
expectedState=PLACED
lastObservedVersion=<none>
lastObservedState=<none>
publisherCommit=COMMITTED
consumerAttempt=...
publicationPending=...
elapsedWaitMs=...
~~~

These fields are **application/test-added instrumentation examples**, not built-in Spring Modulith logs verbatim. Avoid putting sensitive data into logs unnecessarily.

## 14. Assertions for Read Models Beyond Revision 1

A projection is often updated multiple times:

~~~text
OrderPlaced(orderId, revision=1, state=PLACED)
OrderPaid  (orderId, revision=2, state=PAID)
OrderShipped(orderId, revision=3, state=SHIPPED)
~~~

If a test must verify the read model caught up to **revision 2**, asserting `find(id).isPresent()` is too weak: the revision 1 projection already existed.

### Waiting for a Specific Version

One condition form:

~~~java
long expectedRevision = 2L;

await()
        .atMost(Duration.ofSeconds(10))
        .untilAsserted(() -> {
            OrderView snapshot = orderViews.find(orderId)
                    .orElseThrow();

            assertThat(snapshot.sourceVersion())
                    .isEqualTo(expectedRevision);
            assertThat(snapshot.state())
                    .isEqualTo(OrderViewState.PAID);
        });
~~~

**The snippet above is for an extended model**, requiring `PAID` in `OrderViewState` and corresponding events/handlers. Do not paste it directly into the revision-1 code from sections 7–8 expecting it to run.

### Use >= or ==?

- `version == expected` fits when the test wants to observe an **exact snapshot** at a checkpoint with no concurrent newer updates.
- `version >= expected` fits when the contract is “the read model caught up to **at least** that revision”, though it **does not guarantee the expected revision's state** remains visible after a subsequent update.
- When multiple updates race, assert **business invariants of the latest state** rather than forcing intermediate states to appear.

For instance, if the projection already reached revision 3 `SHIPPED`, an assertion demanding “revision 2 and state=PAID” should not fail if the **real requirement** is simply “processed at least revision 2”. In that case check `sourceVersion >= 2` **plus a valid state along business progression**, rather than asserting `PAID` which may be bypassed.

### When Should an API Return a Revision?

Update commands can return `expectedRevision` or a read token. Clients/tests use that token to await view catch-up rather than guessing by time or execution order.

~~~text
POST command -> 202 Accepted
response: { orderId, expectedVersion: 2 }

GET projection:
{ orderId, sourceVersion: 1, state: "PLACED" }   # stale
GET projection:
{ orderId, sourceVersion: 2, state: "PAID" }     # caught up
~~~

This is an **illustrative JSON contract**, not an API generated by Spring Modulith. Applications must define tokens/versions and decide whether clients poll.

## 15. Duplicate or Out-of-Order Events: Convergence Is Not Automatic

In asynchronous systems, events can be redelivered and arrive out of order, especially with retries or multiple consumers/executors. If a handler always overwrites the projection without checking revision, an old event can **regress the read model**.

~~~text
Event revision 2 -> projection state PAID, version 2
Late event revision 1 -> projection state PLACED, version 1
=> Read model regressed even though both handlers "succeeded".
~~~

### Invariants to Protect

1. **Never overwrite with an older version:** Once revision 2 is applied, revision 1 must not roll state backward.
2. **Idempotent replay:** Reprocessing revision 2 does not duplicate side effects.
3. **Gap detection:** Receiving revision 4 while the projection is at revision 2 requires an explicit policy: apply full snapshot, wait for revision 3, or rebuild from source.
4. **Atomicity:** Version checking and writing must be safe under concurrency.
5. **Correlation:** Never infer order B's state from order A's revision.

### Example Conditional SQL Upsert for PostgreSQL

Assuming each event carries a **full snapshot** for its revision and the table has unique/primary key `order_id`:

~~~sql
INSERT INTO order_views
    (order_id, customer_id, source_version, state)
VALUES
    (:id, :customer_id, :version, :state)
ON CONFLICT (order_id)
DO UPDATE SET
    customer_id = EXCLUDED.customer_id,
    source_version = EXCLUDED.source_version,
    state = EXCLUDED.state
WHERE order_views.source_version < EXCLUDED.source_version;
~~~

**Effect:** Newer updates win; duplicate-revision or older events do not overwrite newer state. However, this **strategy fits only when every event is a complete snapshot**. If events are ordered *deltas*, skipping old events or gaps can corrupt the projection; you then need ordering, version continuity, outbox, or rebuild policies.

### Do Not Rely on “Check-Then-Save” for Concurrency

~~~java
if (incomingVersion > currentVersion) {
    repository.save(updatedEntity);
}
~~~

If two transactions both read current version 1, then write versions 2 and 3 without locking/optimistic locking, the final row can regress to 2. Use **atomic compare-and-set**, database conditional updates, proper locking, or properly handled optimistic locking.

### Out-of-Order Tests

| Scenario | Trustworthy oracle |
| --- | --- |
| Apply revision 1 then 2 | Final projection at version 2, new state |
| Apply revision 2 then 1 | Projection does not regress to 1 |
| Apply revision 2 twice | Single business effect and no unhandled replay failure |
| Two different revision events concurrently | Final state matches policy, no lost update |
| Missing intermediate revision | Gap state/workflow handled per contract |

**You cannot conclude idempotency just because an Awaitility assertion eventually sees version 2.** The handler may have thrown repeated errors before happening to settle on the right state. Reliability tests must inspect exceptions, retries, and publication state per policy.

## 16. Consumer Terminal Failures and Retries Need Dedicated Assertions

A slow projection is not necessarily broken; yet consumers can hit **unrecoverable errors**.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING
    PROCESSING --> APPLIED: Projection committed
    PROCESSING --> RETRY_WAIT: Transient error
    RETRY_WAIT --> PROCESSING: Retry
    PROCESSING --> FAILED: Terminal error
    RETRY_WAIT --> FAILED: Retry policy exhausted
    APPLIED --> [*]
    FAILED --> [*]
~~~

This is an **illustrative monitoring state model**, not an enum auto-generated by Spring Modulith. Applications without a workflow state table may only observe missing projections; tests then need logs, failure injection, or the publication registry to separate **normal lag** from **errors**.

### When a Public Workflow State Exists

~~~text
PENDING / PROCESSING / RETRY_WAIT -> continue polling
APPLIED with matching sourceVersion -> success
Terminal FAILED                    -> fail fast, display reason
Deadline expired non-terminal      -> timeout/unknown
~~~

Do not write `untilAsserted` checking only `APPLIED` while ignoring an explicit `FAILED` state; the test will wait needlessly.

### When to Ignore Exceptions?

- Transient database/network exceptions permitted in a defined resilience scenario: bounded retries are reasonable.
- Schema validation errors, missing beans, serialization bugs, HTTP 401/403: should fail clearly.
- Ignoring all exceptions: turns deterministic bugs into vague timeouts.

When the API/framework supports fail-fast checks, use the version's exact semantics; otherwise implement explicit state/error classification outside the polling loop.

## 17. HTTP API E2E: Do Not Demand Immediate Read-After-Write for Eventual Contracts

An API can create an order and return:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"orderId":"...", "expectedVersion":1}
~~~

The client then polls a **read-model status resource**:

~~~text
GET /api/order-views/{id}

Initially: 202/PENDING or 404 per contract
Later:     200 + {id, sourceVersion:1, state:"PLACED"}
~~~

Some APIs always return HTTP 200 for status resources with `state=PENDING`; others return HTTP 404 when the projection does not exist yet. **There is no single mandatory convention.** Tests must follow the published contract and avoid treating every 404 as transient if it could mean a non-existent ID.

### E2E Skeleton Testing Eventual Consistency over HTTP

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderReadModelHttpTest {

    @Autowired
    TestRestTemplate http;

    @Test
    void projection_eventually_reflects_created_order() {
        String customerId = "CUS-" + UUID.randomUUID();

        var response = http.postForEntity(
                "/api/orders",
                Map.of("customerId", customerId),
                JsonNode.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.ACCEPTED);
        assertThat(response.getBody()).isNotNull();

        String id = response.getBody()
                .path("orderId").asText();
        long expectedVersion = response.getBody()
                .path("expectedVersion").asLong();

        await()
                .atMost(Duration.ofSeconds(15))
                .pollInterval(Duration.ofMillis(200))
                .untilAsserted(() -> {
                    var view = http.getForEntity(
                            "/api/order-views/{id}",
                            JsonNode.class,
                            id);

                    assertThat(view.getStatusCode())
                            .isEqualTo(HttpStatus.OK);
                    assertThat(view.getBody()).isNotNull();
                    assertThat(view.getBody()
                            .path("orderId").asText())
                            .isEqualTo(id);
                    assertThat(view.getBody()
                            .path("customerId").asText())
                            .isEqualTo(customerId);
                    assertThat(view.getBody()
                            .path("sourceVersion").asLong())
                            .isEqualTo(expectedVersion);
                    assertThat(view.getBody()
                            .path("state").asText())
                            .isEqualTo("PLACED");
                });
    }
}
~~~

**This is a test skeleton following a hypothetical REST contract**: the sources in sections 7–8 only include Java APIs and JPA, **not controllers yet**. In practice, implement HTTP endpoints, security, JSON schema, and an appropriate test datasource. If GET returns HTTP 404 or 202 while pending, Awaitility retries the assertion; decide explicitly which statuses allow waiting and which must fail fast.

**Caution:** HTTP connect/read timeouts for each GET must be configured separately; `atMost(15s)` does not guarantee a blocked network call cancels right at the deadline.

## 18. Rollback Testing: Absence Does Not Prove Everything

Scenario:

~~~text
BEGIN T1
    INSERT order
    publish OrderPlaced
    subsequent step throws exception
ROLLBACK T1
~~~

With an `AFTER_COMMIT` listener, no projection should be created for a rolled-back transaction. However, seeing `OrderPlaced` in `PublishedEvents` **does not** contradict rollback: the event was published before T1 aborted.

### Triggering Rollback with a Real Transaction

Snippet in an integration test injecting `OrderCommands` and `TransactionTemplate`:

~~~java
@Autowired
TransactionTemplate transactions;

@Test
void rolls_back_order_after_event_publication() {
    UUID id = transactions.execute(status -> {
        UUID created = orders.place("CUS-ROLLBACK");
        status.setRollbackOnly();
        return created;
    });

    assertThat(id).isNotNull();

    // Add an orders public query or database fixture
    // to confirm the row rolled back.
}
~~~

This is only a **rollback-triggering snippet**, insufficient as a complete test ensuring the consumer never creates a projection. To gain sound evidence:

1. Verify the source transaction **actually rolled back**.
2. Verify the listener uses `AFTER_COMMIT` and fallback policy matches expectations.
3. Control/observe dispatch lifecycle or publication state per design.
4. Never claim “no row will ever appear later” based solely on one immediate negative read.

### The until(!condition) Trap

~~~java
await()
        .atMost(Duration.ofSeconds(5))
        .until(() -> orderViews.find(id).isEmpty());
~~~

This check can pass **immediately** before the consumer does anything, even if a misconfigured listener writes the projection moments later.

If the contract only requires proving “projection does not appear within a window”, Awaitility supports `during(Duration)` depending on version, yet a finite window **is not equivalent** to proving “never”. For rollbacks, combine transaction semantics, controlled executors, or registry checks for strong evidence.

## 19. Event Publication Registry, Retries, and Eventual Durability

Spring Modulith supports an **event publication registry** and corresponding storage adapters. When properly configured, publications can be tracked and recovered. Distinguish:

| Signal | What it proves | What it does not prove |
| --- | --- | --- |
| `PublishedEvents` records event | Producer published | Consumer committed projection |
| Publication pending | A publication is not yet marked complete per registry | Business definitely failed |
| Publication completed | Listener finished per registry semantics | Projection has right payload/version if listener has bugs |
| Projection reaches expected revision | Read model converged for inspected snapshot | Publication survives restarts |
| External provider receipt | External step confirmed per contract | All internal projections are accurate |

### Recovery Testing When Promised

1. Use a persistent registry adapter and suitable database/infrastructure.
2. Intentionally fail the consumer after producer commit.
3. Confirm the publication is pending via the adapter's API.
4. Clear the fault and resubmit/restart using the **mechanism supported by your project version**.
5. Await the projection reaching the expected revision/state.
6. Verify handler idempotency and publication completion per policy.

Never assume `@ApplicationModuleListener` retries infinitely by itself, never assume every adapter shares one table/API name, and never infer exactly-once delivery just because the final projection is correct.

## 20. Testcontainers When Visibility / Isolation Is a Risk

H2 lets examples run quickly. However, PostgreSQL/MySQL differ in isolation levels, unique constraints, SQL dialects, and locking. When eventual consistency assertions fail due to transaction visibility or out-of-order updates, test on a production-like database.

PostgreSQL Testcontainers skeleton:

~~~java
package com.example.shop;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrderProjectionPostgresTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // Inject OrderCommands and OrderViews.
    // Use the same id + sourceVersion + state oracle from section 10.
}
~~~

**This is a configuration skeleton** without test methods yet. It requires Testcontainers Jupiter/PostgreSQL, Spring Boot Testcontainers, a JDBC driver, and Docker/container runtime. `@ServiceConnection` is supported since Spring Boot 3.1; use a compatible version.

If production uses Flyway/Liquibase, critical integration tests should execute real migrations rather than only `hibernate.ddl-auto=create-drop`. Replay and out-of-order tests must exercise concurrent transactions on a real database when atomicity is part of the claim.

### Do Not Mix Container Startup with Convergence Time

- **Container readiness:** DB started and accepts connections.
- **Context bootstrap:** Spring initializes entity manager, repositories, listeners.
- **Projection convergence:** From command/commit until projection reaches expected version.

These three durations are distinct. Raising `Awaitility.atMost` to cover Docker image pulls, migration errors, or broken container lifecycles addresses the wrong layer.

### TestContext Cache and Container Lifecycles

Spring's TestContext cache can retain application contexts across test classes; Testcontainers manages container lifecycles separately. If a context stays cached while an earlier class's container stopped, queries fail. Do not mistake that for “slow eventual consistency”; design compatible lifecycle management.

## 21. When to Use @ApplicationModuleTest vs. Full Integration?

| Evidence | Appropriate test type | Required observation |
| --- | --- | --- |
| Domain logic of `orders` | Unit test | Synchronous value/exception |
| Producer emits right event | `@ApplicationModuleTest` + `PublishedEvents` | Type, payload, version |
| Read model query mapping | Repository/slice test | `OrderViewEntity → OrderView` |
| Consumer handles event and updates projection | Cross-module integration | Post-commit snapshot |
| Projection handles out-of-order/replay | Consumer reliability integration | Version never regresses, no duplicate effect |
| PostgreSQL upsert/locking | Testcontainers integration | Atomicity in production-like DB |
| HTTP client reads eventual projection | `@SpringBootTest(RANDOM_PORT)` | API contract, polling by ID/version |
| Modules do not import other internals | `ApplicationModules.verify()` | Valid dependency graph |
| Publications recover across restarts | Registry/recovery integration | Pending recovers per policy |

### A Note on Bootstrap Modes

`@ApplicationModuleTest` defaults to bootstrapping only the relevant module scope; modes include `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES`. **Do not assume the consumer module is loaded** when placing tests inside the producer: static dependency direction of an event listener is typically `orderviews → orders`, not `orders → orderviews`.

When the goal is testing both producer and projection from the application entry point, `@SpringBootTest(webEnvironment = NONE)` is an explicit choice. A module test inside `orderviews` can use an appropriate dependency mode to test consumer with producer, provided you verify the actual module graph.

## 22. Architectural Verification: Preserving the Public Event API

Consumer `orderviews` may import the public event:

~~~java
import com.example.shop.orders.OrderPlaced;
~~~

Yet must not import the producer's JPA implementation:

~~~java
// Violates default module boundaries:
import com.example.shop.orders.internal.persistence.OrderEntity;
~~~

Architecture verification test:

**`src/test/java/com/example/shop/ModuleArchitectureTest.java`**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void application_modules_respect_dependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` validates Spring Modulith architectural rules such as dependency cycles and access outside public APIs. It does **not** verify eventual consistency or listener commits. Run **architecture tests** alongside **event integration tests**.

If `orderviews` may only depend on `orders`, declare:

~~~java
@ApplicationModule(allowedDependencies = "orders")
package com.example.shop.orderviews;

import org.springframework.modulith.ApplicationModule;
~~~

The whitelist reflects reviewed architecture; never widen it casually to make tests pass. If events reside in a named interface `orders::events`, configure the whitelist using the declared interface name.

## 23. CI Quality Gates for Eventually Consistent Read Models

~~~mermaid
flowchart LR
    PR["Pull request"] --> A["Unit + architecture"]
    A --> P["Publisher module test"]
    P --> C["Projection consumer integration"]
    C --> R["Replay / ordering / retry tests"]
    R --> DB["Production-like DB tests"]
    DB --> E["Critical HTTP E2E"]
    E --> G{"All required gates pass?"}
    G -- "Yes" --> OK["Merge/release"]
    G -- "No" --> FIX["Fix bugs or regressions"]
~~~

| Gate | Risk guarded | Suggested cadence |
| --- | --- | --- |
| `ApplicationModules.verify()` | Illegal API/package dependencies | Every PR, mandatory |
| Producer module + `PublishedEvents` | Missing/wrong event ID, payload, version | Every PR touching `orders` |
| Projection integration | Listener absent, T2 rollback, bad mapping | Every PR touching read model |
| Contract/version tests | Changed version/snapshot semantics | Every PR affecting event contract |
| Reliability | Duplicates, out-of-order, retries, recovery | Risk-based, especially pre-release |
| PostgreSQL Testcontainers | Atomic upserts/isolation/constraints | When DB semantics matter |
| HTTP E2E | POST followed by GET final read model | Selected public journeys |

### Discipline Around Timeouts

- Set finite deadlines grounded in **measured latency** and contracts, not copy-pasted numbers.
- Poll by ID/version to avoid false positives.
- Separate container/context startup from convergence time.
- Track timeout rate and time-to-version p50/p95/p99 when data permits.
- Investigate schema errors, missed events, retries, or stale snapshots **before** raising timeouts.
- Avoid widespread `Thread.sleep` slowing down the suite.
- Never disable flaky tests indefinitely; determine whether the cause is a race bug or slow infrastructure.
- Never treat an eventual-success test as sufficient proof of durable recovery.

### Valuable Negative Controls

In a practice branch:

1. Remove the `OrderPlaced` publish line → producer test must fail.
2. Remove `@ApplicationModuleListener` → producer test may still pass, projection integration must fail.
3. Change `sourceVersion` in the event to a wrong number → version assertion must fail.
4. Change projection `customerId` to another value → payload assertion must fail.
5. Add an import from `orderviews` to `orders.internal` → architecture test must fail.

These experiments demonstrate each test protects an **independent claim**, not merely “a test suite with many classes”.

## 24. Troubleshooting Eventual Consistency Assertions

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| `PublishedEvents` green, projection always empty | Listener not registered or T2 failed | Context, annotations, listener logs, and DB |
| Projection appears on attempt 2, test fails on attempt 1 | Immediate assertion despite eventual contract | Await proper condition |
| Awaitility keeps reading empty despite DB row | Pre-polling snapshot, old transaction/cache | Re-query each poll, short read transaction |
| Test passes from old data | `countAll() > 0` query or fixed ID fixture | Unique correlation ID |
| Projection exists with lower version | Consumer lagging or lost event | Assert version, inspect publication state |
| High version with invalid state | Out-of-order or mapping bug | Version-conditional update + business assertion |
| Listener invoked yet read model missing | T2 uncommitted or rolled back | Query/transaction/exceptions |
| Timeout only on CI | Executor/DB contention, stale reads, or flaky fixtures | Logs, p95/p99, pool metrics |
| Every HTTP 500 turns into timeout | Overly broad exception retries | Classify terminal vs. transient |
| Duplicate event triggers unique violation | Check-then-insert race | DB constraints + upsert/idempotency |
| Old event overwrites new state | No atomic revision check | CAS/versioned upsert |
| Test uses `@Transactional` | No producer commit / `AFTER_COMMIT` | Remove outer rollback from consumer test |
| Registry completed yet projection payload wrong | Listener technically succeeded with bad logic | Assert full snapshot |
| PostgreSQL differs from H2 | Different locking/isolation/SQL | Production-like Testcontainers |
| Integration green yet architecture red | Consumer imports `orders.internal` | Fix API boundary |

**Ordered diagnostic path:** Producer commit → event published → listener loaded/invoked → consumer transaction committed → query right ID → `sourceVersion`/state → cache/isolation/replica → registry/retries → environment and deadline.

Never conclude “eventual consistency just means waiting longer” when evidence points to wrong queries, lost events, or terminal `FAILED` states.

## 25. Practice Exercises

### Exercise A — Convert an Immediate Assertion to an Eventual Assertion

Given:

~~~java
UUID id = orders.place("CUS-A");
assertThat(orderViews.find(id)).isPresent();
~~~

Convert it to Awaitility using `untilAsserted`, `atMost`, and `pollInterval`. Add assertions on `orderId`, `sourceVersion=1`, and `state=PLACED`.

**Pass criterion:** The test must fail if the listener annotation is removed, version is wrong, or `customerId` is wrong; not just waiting for any row.

### Exercise B — Catch False Positives from Stale Test Data

Create two orders with distinct `orderId`s. Write a flawed test using `countAll() > 0` and a proper test using `find(secondOrderId)`. Explain why the flawed test can pass before the second order's projection appears.

### Exercise C — Prove Polling a Stale Snapshot Is Wrong

Call `OrderViews.find(id)` once before Awaitility and keep the `Optional` in a variable. Have the consumer update the projection on another thread; observe the predicate on the stale variable never changes. Fix it by calling `find(id)` inside each poll.

### Exercise D — Catch a Lagging Read Model Version

Design a revision-2 update event and public API returning `sourceVersion`. With revision 1 already present, temporarily block the revision-2 listener using a controlled port/latch. Verify an `isPresent()`-only assertion passes falsely while `version>=2` does not pass yet. Release the listener and confirm convergence.

### Exercise E — Out-of-Order Events

Create a revision-2 snapshot event and then replay revision 1. Verify the projection does not regress in version/state. Implement a database conditional update or optimistic-locking policy and test concurrent delivery.

### Exercise F — Negative Assertion After Rollback

Use `TransactionTemplate` to create an order, publish the event, and roll back. Explain why `await().until(find(id).isEmpty())` can pass falsely; add checks for source rollback and `AFTER_COMMIT` phase, controlling dispatch when needed.

### Exercise G — Handling Consumer Failure

Make the listener fail once. If the project configures a durable event publication registry, observe pending state, resubmit, and verify the projection reaches the right version after clearing the fault. Separate business `FAILED` from test timeouts.

### Exercise H — HTTP Polling Contract

Design `POST /orders` returning `orderId` and `expectedVersion`, and `GET /order-views/{id}` returning state. Write E2E tests keyed by ID/version, handling pending states and 401/403/404/429 errors explicitly. Avoid ignoring all responses and waiting for one shared timeout.

### Exercise I — Protect Module Boundaries

Run `ApplicationModules.verify()`. Try making the consumer import `orders.internal.persistence.OrderEntity`; verify the architecture test fails. Fix it using the public event `OrderPlaced` and `orderviews`'s public query API.

### Self-Assessment Questions

1. Why is `Optional.empty()` from a read model right after POST not necessarily a bug?
2. How does `PublishedEvents` differ from asserting a committed projection?
3. Why does `Thread.sleep(...)` make tests slow and flaky?
4. Why can `findAll().size() > 0` produce false positives?
5. When must you assert ID, version, state, and payload together?
6. Is `sourceVersion >= 2` sufficient to prove the exact state of revision 2?
7. Why do long transactions or stale caches prevent polling from seeing updates?
8. Why is `until(find(id).isEmpty())` not a trustworthy negative test?
9. Is version-only upsert suitable for snapshot events or delta events?
10. When should you test with a persistent registry and Testcontainers?
11. Why does timing out not equal workflow `FAILED`?
12. Why is `ApplicationModules.verify()` still needed even when integration tests pass?

## 26. Checklist Before Approving Eventual Consistency Assertions

- [ ] Authoritative data source and lagging read models are clearly identified.
- [ ] Contract explicitly specifies immediate vs. eventual consistency without conflating them.
- [ ] Completion criterion is an observable business outcome, not merely listener invocation.
- [ ] Assertions use the current request's exact correlation ID.
- [ ] Source version/revision is checked when the read model may already exist.
- [ ] State and payload checks are strong enough to catch mapping/semantic errors.
- [ ] Each poll actually queries a fresh snapshot.
- [ ] Tests do not hold unnecessary outer transactions or stale snapshots.
- [ ] Deadline is finite with sensible poll intervals; no guessed `Thread.sleep`.
- [ ] HTTP/database exceptions are not blindly ignored.
- [ ] Terminal `FAILED` state is distinguished from timeout/unknown.
- [ ] Negative assertions cannot pass immediately before the consumer starts.
- [ ] Duplicate/out-of-order events have idempotency/version policies when needed.
- [ ] Database constraints and atomicity are tested on a production-like engine.
- [ ] `@ApplicationModuleTest` + `PublishedEvents` are used solely as producer evidence.
- [ ] Consumer integration tests use real listeners and real committed transactions.
- [ ] Durability/recovery is claimed only after testing a persistent registry and restarts.
- [ ] Public APIs/dependencies are verified with `ApplicationModules.verify()`.
- [ ] CI quality gates actually run critical tests and retain diagnostic logs.
- [ ] Negative controls fail tests when publisher, listener, or version is broken.

## 27. Key Takeaways

**Eventual consistency in assertions** does not mean waiting “a long time” until a result shows up. You must know **which data can lag**, **which version is expected**, **which outcome counts as complete**, and **whether the observation point actually reads fresh data**. Awaitility lets you wait for a condition with a finite deadline; it cannot fix lost events, stale snapshots, regressed versions, or broken transactions.

In Spring Modulith, `@ApplicationModuleTest` and `PublishedEvents` verify producer event publication; integration tests with `@ApplicationModuleListener` and a database verify post-commit projection convergence; reliability tests verify duplicates, out-of-order events, retries, and restarts. Combine `ApplicationModules.verify()` with CI quality gates to prevent both illegal dependencies and regressions in asynchronous read models.
