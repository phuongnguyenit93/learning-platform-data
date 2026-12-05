# Suppressing Dependency Cycles Without Justification

In the **Common Mistakes** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module, a dangerous mistake is **disabling dependency-cycle checks between application modules** solely to turn CI green, without recording the cause, scope, owner, or remediation plan.

Spring Modulith aims for modules with verifiable boundaries and dependency directions. A cycle such as `orders → invoicing → orders` destroys source-dependency independence between the two modules: changing one side's public API can force the other side to change; test bootstrapping becomes hard to isolate; extracting modules or swapping persistence implementations becomes costly. “Suppressing” via `@Disabled`, dropping `ApplicationModules.verify()` from the pipeline, or freezing all violations may hide the error, **but it does not make the dependency graph acyclic**.

This lesson focuses on **cycles at the Spring Modulith module level** (static source dependencies), featuring Java 17+ and JUnit Jupiter examples, resolution via events or ports, and a controlled exception-handling process. The goal is using `ApplicationModules.verify()`, `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`, and CI quality gates for their proper responsibilities, without conflating them with transaction/database or bean-wiring bugs.

## 1. A Cycle Is an Architectural Problem, Not a Harmless Warning

Consider an application with two application modules:

```text
com.example.shop
├── orders
│   ├── OrderPlacementService.java
│   └── OrderPlaced.java
└── invoicing
    ├── InvoiceCommands.java
    └── internal
        └── OrderInvoicingListener.java
```

- `orders.OrderPlacementService` imports `invoicing.InvoiceCommands` to synchronously request invoice creation.
- `invoicing.internal.OrderInvoicingListener` imports `orders.OrderPlaced` to receive order events.

**Static dependency** graph:

```mermaid
flowchart LR
    O["orders"] -->|"OrderPlacementService imports InvoiceCommands"| I["invoicing"]
    I -->|"OrderInvoicingListener imports OrderPlaced"| O
```

This is a **module-level** cycle, even though Java compiles and Spring starts up. There does not have to be a direct constructor-injection cycle between two beans. An architectural cycle can also arise from method signatures, interface implementations, annotations, DTOs, or configuration classes.

### 1.1. Observable Consequences

| Consequence | Practical example | Verification evidence |
| --- | --- | --- |
| Bidirectional coupling | Changing `InvoiceCommands` forces `orders` changes; changing `OrderPlaced` forces `invoicing` changes | Inspect dependency/import graph |
| Hard-to-isolate bootstrapping | Each side's `@ApplicationModuleTest` pulls in unintended dependencies and configuration | Inspect module scope and bean startup |
| Unsafe refactoring | Extracting `invoicing` from the monolith while `orders` still calls its interfaces | Audit public contracts and callers |
| Easy duplicate business work | Orders calls invoice creation directly, then publishes an event causing the listener to create another | Assert invoice/result-event count by `orderId` |
| Loss of architectural gate | `ApplicationModules.verify()` test is disabled because of the cycle | Inspect CI test execution status |

**Do not assume every cycle throws an immediate runtime exception.** An application may still run today. The purpose of architecture verification is to block structural risk **before** it turns into regressions or slows down change.

### 1.2. Three Easily Confused Symptoms

- **Static module cycle:** A depends on types in B and B depends on types in A; `ApplicationModules.verify()` inspects the module model.
- **Spring bean creation cycle:** two or more beans require each other for constructor injection; Spring may report `BeanCurrentlyInCreationException` at context startup. A bean cycle is not required for a module cycle to exist.
- **Runtime event loop:** a handler for event A emits B, and B's handler emits A repeatedly. That can happen even when source code uses public event abstractions with no corresponding static dependency cycle.

Each category requires distinct evidence and fixes. Never disable `verify()` upon seeing a bean-cycle stack trace, and never try to fix event retries by randomly moving packages.

## 2. Reading the Graph Properly: Which Edge Creates the Cycle, and Which Is Only Event Flow?

Define a static dependency edge `A → B` when module A's source code depends on a type or API belonging to module B. Cycles:

```text
orders → invoicing → orders
```

can be two edges short, yet larger systems also form:

```text
orders → payments → customers → orders
```

Indirect dependencies still form cycles; do not look only for two classes importing each other in adjacent packages.

### 2.1. Edge Investigation Order

1. Record the **module path** reported by the verifier, preserving edge order.
2. For each edge, locate the **source class**, **target class**, and reference kind: constructor, parameter, return type, generic, annotation, inheritance, or listener event type.
3. Classify the dependency: **synchronous command/query**, **public event contract**, **shared domain type**, **persistence implementation**, or **test-only import**.
4. Determine who **owns the invariant**: which module is the source of business truth/decisions?
5. Propose **removing one dependency direction**, rather than simply renaming packages.
6. Re-run architectural and behavioral checks along the new direction.

### 2.2. Do Not Confuse Event Direction with Java Dependency Direction

Suppose `orders` publishes `OrderPlaced` and `invoicing` listens:

```text
Runtime event flow:
orders --OrderPlaced--> invoicing

Source import relationship:
invoicing --import orders.OrderPlaced--> orders
```

The producer `orders` depends only on Spring's `ApplicationEventPublisher` and the event type **owned by `orders` itself**. It **never needs to import the consumer**. That dependency direction can remain acyclic.

Conversely, if `orders` both publishes the event and imports `invoicing.InvoiceCommands`, we add the **`orders → invoicing`** edge and form a cycle. **A one-way event flow does not automatically make Java dependencies point that same way.**

### 2.3. Identifying the Minimal Cut Point

In a bidirectional graph, removing **a single edge** breaks the cycle:

| Cut point | Meaning | When appropriate |
| --- | --- | --- |
| Remove `orders → invoicing` | Orders emits an event; invoicing processes independently | Eventual processing is acceptable |
| Remove `invoicing → orders` | Invoicing stops importing orders's events/types | A truly independent contract can be designed |
| Invert via a caller-owned port | Orders depends on an interface **owned by orders**, and invoicing implements it | Synchronous answer is required while reducing coupling |
| Extract shared/domain contract into a third module | Both depend on an independent abstraction | Genuine shared contract types, not a “dumping ground” |
| Merge into one module | The two parts lack sufficiently independent business boundaries | One aggregate/invariant requires a synchronous transaction |

The cut point must be rooted in the **business contract**, not just making the graph look pretty. If creating an invoice is an inseparable decision within the order-placement transaction, design a proper transaction/port or revisit module boundaries instead of switching to async events and dropping the invariant.

## 3. Cycle-Inducing Code: `orders` Calls `invoicing`, `invoicing` Imports `orders`

The example below is the **broken version for analysis**, not source files meant to coexist with the fixed version in Section 5. Assume `ShopApplication` sits in `com.example.shop` and the two subpackages `orders` and `invoicing` are application modules.

File `com/example/shop/invoicing/InvoiceCommands.java`:

```java
package com.example.shop.invoicing;

import java.math.BigDecimal;
import java.util.UUID;

public interface InvoiceCommands {
    void createForOrder(UUID orderId, BigDecimal amount);
}
```

File `com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        BigDecimal amount) {
}
```

File `com/example/shop/orders/OrderPlacementService.java`, **cycle-inducing version**:

```java
package com.example.shop.orders;

import com.example.shop.invoicing.InvoiceCommands;
import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final InvoiceCommands invoices;
    private final ApplicationEventPublisher publisher;

    public OrderPlacementService(
            InvoiceCommands invoices,
            ApplicationEventPublisher publisher) {
        this.invoices = invoices;
        this.publisher = publisher;
    }

    public void place(UUID orderId, BigDecimal amount) {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(amount);

        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                    "amount must be positive");
        }

        invoices.createForOrder(orderId, amount); // orders -> invoicing
        publisher.publishEvent(new OrderPlaced(orderId, amount));
    }
}
```

In the `invoicing` module, there is a listener:

```java
package com.example.shop.invoicing.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class OrderInvoicingListener {

    @EventListener
    public void on(OrderPlaced event) {  // invoicing -> orders
        // Prepare invoice according to domain contract.
    }
}
```

In this hypothetical system, there are **two bidirectional static references**:

| Edge | Source class | Target class | Why it creates an edge |
| --- | --- | --- | --- |
| `orders → invoicing` | `OrderPlacementService` | `InvoiceCommands` | Constructor field and method call |
| `invoicing → orders` | `OrderInvoicingListener` | `OrderPlaced` | `@EventListener` parameter |

`InvoiceCommands` sits in `invoicing`'s root API, so the Java import looks fine; the listener also imports only the public event from `orders`'s root API. **Both edges can be individually valid in visibility yet still combine into a dependency cycle.** Therefore, checking only `internal` packages or `allowedDependencies` is insufficient.

### 3.1. Do Not Confuse Architectural Bugs with Double-Processing Bugs

In the broken code, if `InvoiceCommands.createForOrder(…)` already creates an invoice and the listener does so again on `OrderPlaced`, there can be **two invoice-creation paths**. Yet duplicate side effects **do not automatically occur** if the listener does something else or is idempotent. Two distinct questions must be verified independently:

- **Architecture:** there is a static cycle `orders ↔ invoicing` even before handling a single request.
- **Behavior:** does a single `orderId` produce more invoices or result events than the contract specifies?

Do not use “we haven't seen duplicates yet” to excuse a cycle; nor use a passing `verify()` to prove downstream side effects are exactly-once.

### 3.2. Recording the Failure Format Accurately

A test calling `ApplicationModules.verify()` can report architectural errors from module analysis **before running any use case**. Do not copy an invented stack trace with guessed exception/version names and pass it off as executed output. In a real issue, record:

```text
Architecture verification: FAILED
Detected cycle: orders → invoicing → orders
Edge 1: orders.OrderPlacementService → invoicing.InvoiceCommands
Edge 2: invoicing.internal.OrderInvoicingListener → orders.OrderPlaced
Code revision: <actual commit>
Verifier output excerpt: <actual message>
```

This is a **report template**; placeholders must be filled from an actual run.

## 4. “Suppressions” That Fail to Address the Root Cause

### 4.1. Disabling the Entire Architecture Test

The most obvious anti-pattern:

```java
package com.example.shop;

import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Disabled("Temporary: cycle not fixed")
class DisabledArchitectureVerificationTests {

    @Test
    void verifiesModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`@Disabled` causes JUnit **not to run** this test. That **turns off the entire quality gate**, rather than selectively accepting one edge. The cycle persists, and any new cycles introduced afterward slip right through.

Likewise, excluding the test class from the build, removing the architecture job from CI, letting a failing job report success, or running `./mvnw -DskipTests` in place of a mandatory gate **never fixes a cycle**.

### 4.2. `@SuppressWarnings` Does Not Disable the Modulith Verifier

```java
@SuppressWarnings("all")
public class OrderPlacementService {
    // Static dependency still exists.
}
```

`@SuppressWarnings` suppresses specific warnings from compilers or supported static tools. It **does not alter the module graph** and is not an API telling `ApplicationModules.verify()` to ignore cyclic dependencies. Never confuse a class-level compiler annotation with an active exception rule for the architecture verifier.

### 4.3. `allowedDependencies` and `NamedInterface` Do Not Break Cycles

Suppose someone opens a bidirectional allowlist:

```java
// orders/package-info.java — NOT a fix for a cycle.
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "invoicing")
package com.example.shop.orders;
```

```java
// invoicing/package-info.java — NOT a fix for a cycle.
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders")
package com.example.shop.invoicing;
```

`allowedDependencies` restricts which modules may be referenced; it is not a mechanism that turns a cyclic graph into a DAG. `@NamedInterface` exposes part of a module's API and **does not break import directions either**. Two questions must remain separate:

1. **Is edge `A → B` permitted to access that public/named interface?**
2. **Is the overall module graph free of cycles?**

An edge can satisfy the first question and still participate in a cycle under the second.

### 4.4. Freezing All Violations with a Permanent Baseline

Some teams use baseline/“freeze existing violations” features from architecture analysis tools such as ArchUnit. That **can** help bring legacy code under incremental control, yet accepting all violations without an owner or expiration date means:

- Old cycles are never reduced.
- Adding new edges can worsen the situation unnoticed if the baseline is overly broad.
- New team members cannot tell whether an exception reflects an invariant or mere history.
- Releases continue carrying coupling risk.

Do not assume an ArchUnit suppression API can be passed directly into `ApplicationModules.verify()`. If you use a baseline on a **separate ArchUnit rule**, document clearly what that rule checks, whether remaining rules stay intact, and which complementary checks remain active.

### 4.5. What Does a “Justified” Suppression Require?

Even when immediate refactoring is impossible, at minimum document:

| Element | Example to record |
| --- | --- |
| **Specific cycle** | `orders → invoicing → orders`, with exact classes/files creating each edge |
| **Reason it cannot be fixed yet** | Migrating synchronous API to a port; must remain compatible with an in-flight contract |
| **Current impact** | Module tests require widened scope; API changes touch both sides |
| **Owner** | Team/person accountable for the design decision |
| **Ticket/ADR** | `ARCH-214` / ADR describing the remediation plan |
| **Expiration** | Concrete sprint/release date |
| **Allowed scope** | Only the documented legacy cycle; zero new cycles allowed |
| **Exit criteria** | `verify()` passes once the identified import direction is removed |

Note: this table is a **risk-governance policy**, not an annotation that makes Spring Modulith accept cycles automatically. While the standard gate remains failing, make a transparent pipeline decision paired with proper monitoring rather than secretly ignoring it.

## 5. Direct Refactor: Remove `orders → invoicing` Using a Public Event

Assume the business permits: **an order is placed first, and the invoice is prepared as a consequence**, without waiting for invoice completion to accept the order. In that case, `orders` should not call `InvoiceCommands`. It simply publishes the public event `OrderPlaced`, and `invoicing` is an independent consumer.

Graph after the fix:

```mermaid
flowchart LR
    O["orders"] -->|"publishes public OrderPlaced"| B["Spring event infrastructure"]
    B -->|"dispatch"| I["invoicing listener"]
    I -->|"InvoiceCreated"| E["public outcome"]
    D["Static dependency: invoicing → orders"] -.-> I
```

In Java code, **only `invoicing → orders` remains** because the listener imports `OrderPlaced`. Runtime events flow from producer to consumer, yet the producer never imports the consumer.

### 5.1. Source Structure After Refactoring

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderPlaced.java
│   └── OrderPlacementService.java
└── invoicing/
    ├── InvoiceCreated.java
    ├── InvoiceQueries.java
    ├── InvoiceView.java
    └── internal/
        ├── InvoiceMemoryStore.java
        └── OrderInvoicingListener.java

src/test/java/com/example/shop/
├── ArchitectureVerificationTests.java
├── orders/
│   └── OrderPlacementModuleTests.java
└── invoicing/
    └── InvoicingModuleTests.java
```

This is a **self-contained example of modules, events, and tests** using in-memory state. It does not simulate DB transactions or brokers; later sections note where integration tests are required if production deploys outbox/JPA.

### 5.2. Spring Boot Application Root

File `src/main/java/com/example/shop/ShopApplication.java`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

### 5.3. Keeping `orders`'s Public Event Intact

File `src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        BigDecimal amount) {
}
```

The public event belongs to **the module that owns order placement**. `invoicing` may depend on this type to handle it. Do not move `OrderPlaced` into `invoicing.internal`; doing so inverts ownership and introduces unwanted dependencies.

### 5.4. `orders` Service No Longer Imports `invoicing`

File `src/main/java/com/example/shop/orders/OrderPlacementService.java`, **fixed version**:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final ApplicationEventPublisher publisher;

    public OrderPlacementService(
            ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void place(UUID orderId, BigDecimal amount) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(amount, "amount");

        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                    "amount must be positive");
        }

        publisher.publishEvent(new OrderPlaced(orderId, amount));
    }
}
```

Compared to Section 3's code, **`import com.example.shop.invoicing.InvoiceCommands`, the `invoices` field, and `invoices.createForOrder(…)` have been removed**. Inspect **every** code path in the `orders` module, not only `place`: if another config, DTO, or utility still imports `invoicing`, the cycle persists.

### 5.5. Public Outcome and Read Contract of `invoicing`

File `src/main/java/com/example/shop/invoicing/InvoiceCreated.java`:

```java
package com.example.shop.invoicing;

import java.math.BigDecimal;
import java.util.UUID;

public record InvoiceCreated(
        UUID orderId,
        BigDecimal amount) {
}
```

File `src/main/java/com/example/shop/invoicing/InvoiceView.java`:

```java
package com.example.shop.invoicing;

import java.math.BigDecimal;
import java.util.UUID;

public record InvoiceView(
        UUID orderId,
        BigDecimal amount) {
}
```

File `src/main/java/com/example/shop/invoicing/InvoiceQueries.java`:

```java
package com.example.shop.invoicing;

import java.util.Optional;
import java.util.UUID;

public interface InvoiceQueries {
    Optional<InvoiceView> findByOrderId(UUID orderId);
}
```

The public query here makes sense when a real caller needs to read invoices. If production has no query requirement, consumer tests can verify `InvoiceCreated` alone; **do not add a public API solely so a test can inspect internal state**.

### 5.6. In-Memory Store Implementing the Public Query, Kept Internal

File `src/main/java/com/example/shop/invoicing/internal/InvoiceMemoryStore.java`:

```java
package com.example.shop.invoicing.internal;

import com.example.shop.invoicing.InvoiceQueries;
import com.example.shop.invoicing.InvoiceView;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
class InvoiceMemoryStore implements InvoiceQueries {

    private final ConcurrentMap<UUID, InvoiceView> invoices =
            new ConcurrentHashMap<>();

    boolean insertIfAbsent(InvoiceView view) {
        return invoices.putIfAbsent(view.orderId(), view) == null;
    }

    @Override
    public Optional<InvoiceView> findByOrderId(UUID orderId) {
        return Optional.ofNullable(invoices.get(orderId));
    }
}
```

The store is package-private: the `orders` module does not need to know it exists. `ConcurrentHashMap.putIfAbsent` prevents duplicates per `orderId` within **a single JVM**; it does not guarantee transactions, durability, or exactly-once behavior across multiple application instances.

### 5.7. `invoicing` Listener Imports Only the Public `OrderPlaced`

File `src/main/java/com/example/shop/invoicing/internal/OrderInvoicingListener.java`:

```java
package com.example.shop.invoicing.internal;

import com.example.shop.invoicing.InvoiceCreated;
import com.example.shop.invoicing.InvoiceView;
import com.example.shop.orders.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderInvoicingListener {

    private final InvoiceMemoryStore invoices;
    private final ApplicationEventPublisher publisher;

    OrderInvoicingListener(
            InvoiceMemoryStore invoices,
            ApplicationEventPublisher publisher) {
        this.invoices = invoices;
        this.publisher = publisher;
    }

    @EventListener
    public void on(OrderPlaced event) {
        var view = new InvoiceView(
                event.orderId(), event.amount());

        if (invoices.insertIfAbsent(view)) {
            publisher.publishEvent(new InvoiceCreated(
                    event.orderId(), event.amount()));
        }
    }
}
```

The `invoicing` module **depends on `orders` at compile time** through the public event. The `orders` module does not depend on `invoicing`. The `@EventListener` in this demo is synchronous and needs no transaction to fire; if production uses `@TransactionalEventListener(AFTER_COMMIT)`, a real commit is required before the consumer runs.

**Do not convert every synchronous call into an event mechanically.** In this demo, the business contract explicitly defines invoice preparation as a downstream event consequence. With durable infrastructure, add outbox/retry/idempotency tests, never assuming `publishEvent` means an invoice was committed.

## 6. Real Boundary Verification: `ApplicationModules.verify()` Must Run

Architecture test after refactoring:

File `src/test/java/com/example/shop/ArchitectureVerificationTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void moduleDependenciesAreAcyclicAndValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

What to expect:

| Source state | Graph | Expected architecture test result |
| --- | --- | --- |
| Both `orders → invoicing` **and** `invoicing → orders` exist | Cycle | **FAIL** |
| Removed only one call, while another `invoicing` import remains in `orders` | May still cycle | Do not assume PASS without running verify |
| Entire `orders` module has zero `invoicing` imports; `invoicing` imports only public `orders.OrderPlaced` | One-way | **PASS**, assuming no other violations |
| Test disabled via `@Disabled` | Verify did not execute | **Not a PASS** |
| Bidirectional `allowedDependencies` added | Cycle still exists | Do not treat as cycle fixed |

`ApplicationModules.verify()` also verifies other module rules supported by Spring Modulith, such as internal API access, allowed dependencies, and cycles. Consequently, a test can still fail **after eliminating the cycle** due to a different architectural violation. Read **the full root-cause report** rather than blaming everything on the old cycle.

### 6.1. Safeguards Against “Pipeline Suppression”

Keep architecture verification inside the **mandatory test suite**. If a dedicated CI job runs this test, ensure:

1. The test is **discovered and executed**, not merely compiled.
2. The job fails when `verify()` throws an exception; no `continue-on-error` or exit-code swallowing.
3. The test class has no `@Disabled` or exclude pattern.
4. In reports, **skipped** tests are never misread as passed.
5. PRs altering module structure carry evidence that the gate ran, not just a green screenshot from a test-skipping task.

Illustrative commands, only when the project has the corresponding wrapper:

```bash
./mvnw -Dtest=ArchitectureVerificationTests test
```

Or:

```bash
./gradlew test --tests "com.example.shop.ArchitectureVerificationTests" --stacktrace
```

**These commands were not run while authoring this lesson.** When applying them to a real repository, record the commit, build tool/version, and exact output; never fabricate a “verify passed” result.

### 6.2. Distinguishing Production Code from Test-Only Sources

`ApplicationModules.of(ShopApplication.class).verify()` analyzes the application module model and focuses primarily on **production classes**. If only a test under `src/test/java` imports `invoicing.internal.*`, do not assume this call automatically checked all test-only dependencies. Code review or a dedicated rule explicitly importing compiled test classes may be needed.

That **does not lessen cycles in production sources**. In Section 3's example, both edges live in `src/main/java`, putting them squarely inside the architectural scope under verification.

### 6.3. Minimum Failure Evidence in a Pull Request

```text
Root cause: cycle orders -> invoicing -> orders
Edge 1: OrderPlacementService imports InvoiceCommands
Edge 2: OrderInvoicingListener imports OrderPlaced
Change: removed orders' direct InvoiceCommands dependency
New static direction: invoicing -> orders only
Architecture test: <actual result with revision>
Behavior tests: <actual publisher/consumer results>
Remaining constraints: <transaction/outbox/integration tests if any>
```

If tests have not been executed yet, write `not executed`; never put guesses into result fields.

## 7. Java/JUnit Guarding Behavior After Breaking the Cycle

Architecture verification detects static cycles; it **does not prove** that events are published properly or that listeners create invoices. Therefore, write two module tests with separate ownership scopes.

### 7.1. `orders` Test Checks Only Public `OrderPlaced`

File `src/test/java/com/example/shop/orders/OrderPlacementModuleTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPlacementModuleTests {

    @Autowired
    OrderPlacementService orders;

    @Test
    void acceptedOrderPublishesExactlyOneOrderPlaced(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("120.00");

        orders.place(orderId, amount);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(e -> orderId.equals(e.orderId())))
                .hasSize(1)
                .allSatisfy(e ->
                        assertThat(e.amount())
                                .isEqualByComparingTo(amount));
    }

    @Test
    void invalidAmountDoesNotPublishOrderPlaced(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();

        assertThatThrownBy(() ->
                orders.place(orderId, BigDecimal.ZERO))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("amount must be positive");

        assertThat(events.ofType(OrderPlaced.class)
                .matching(e -> orderId.equals(e.orderId())))
                .isEmpty();
    }
}
```

**Significance:** The `@ApplicationModuleTest` in `orders` does not need to bootstrap `invoicing` to verify `OrderPlaced` is published properly. That is a practical benefit of removing **`orders → invoicing`**: the producer module gets a lean contract test without faking `InvoiceCommands`.

### 7.2. `invoicing` Test Handles `OrderPlaced` and Emits `InvoiceCreated`

File `src/test/java/com/example/shop/invoicing/InvoicingModuleTests.java`:

```java
package com.example.shop.invoicing;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderPlaced;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class InvoicingModuleTests {

    @Autowired
    ApplicationEventPublisher publisher;

    @Autowired
    InvoiceQueries invoices;

    @Test
    void orderPlacedProducesInvoiceOutcome(
            Scenario scenario,
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("120.00");

        scenario.stimulate(() ->
                        publisher.publishEvent(
                                new OrderPlaced(orderId, amount)))
                .andWaitForEventOfType(InvoiceCreated.class)
                .matching(e -> orderId.equals(e.orderId()))
                .toArriveAndVerify(e ->
                        assertThat(e.amount())
                                .isEqualByComparingTo(amount));

        assertThat(events.ofType(OrderPlaced.class)
                .matching(e -> orderId.equals(e.orderId())))
                .hasSize(1);

        assertThat(invoices.findByOrderId(orderId))
                .contains(new InvoiceView(orderId, amount));
    }

    @Test
    void repeatedOrderPlacedHasOneInvoiceOutcome(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("120.00");
        var source = new OrderPlaced(orderId, amount);

        publisher.publishEvent(source);
        publisher.publishEvent(source);

        assertThat(events.ofType(InvoiceCreated.class)
                .matching(e -> orderId.equals(e.orderId())))
                .hasSize(1);

        assertThat(invoices.findByOrderId(orderId))
                .contains(new InvoiceView(orderId, amount));
    }
}
```

Key distinctions:

- The consumer test belongs to `invoicing`, so the listener sits within `@ApplicationModuleTest`'s verification scope.
- The source event `OrderPlaced` is a public contract from `orders`; the consumer test can fire it directly without bringing `OrderPlacementService` into the test context.
- `Scenario` waits for the public outcome by `orderId`; `InvoiceQueries` verifies observable state rather than reading fields of internal `InvoiceMemoryStore`.
- The duplicate test in the demo relies on `putIfAbsent`, verifying a single outcome when the same `orderId` arrives twice; this is **in-memory idempotency**, not a replacement for database unique constraints.

### 7.3. Why Two Tests Are Still Not Enough for Production DB/Async

The demo example is in-memory with a synchronous `@EventListener`. If production uses JPA/`@TransactionalEventListener(AFTER_COMMIT)`, separate integration tests must verify:

1. The source transaction genuinely commits before the after-commit callback.
2. The invoice row persists properly with a unique constraint on the business key.
3. The consumer is idempotent when events are redelivered.
4. Side effects are committed before being reported as successful if the contract demands it.
5. The listener/async executor has all needed beans when the module bootstraps properly.

Never “fix a cycle” by arbitrarily turning `@EventListener` into `@Async` or increasing `Scenario` timeouts: asynchronous execution **does not remove static dependency edges**.

## 8. When Business Requires Synchronous Calls: Invert Dependency via a Port or Change Boundaries

Events work well when invoicing can happen **after** order placement. However, if `orders` needs an immediate decision inside the same use case—such as **checking credit before accepting an order**—do not switch to events just to hide a cycle and drop a mandatory check.

### 8.1. Defining the Port in the Calling Module

Instead of `orders` importing `invoicing.CreditService`, `orders` defines a contract it **owns**:

File `orders/OrderCreditPolicy.java` (architectural variant, **not** part of the event-only demo source in Section 5):

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public interface OrderCreditPolicy {
    boolean mayPlaceOrder(UUID customerId, BigDecimal amount);
}
```

The service in `orders` injects only the interface **owned by `orders`**:

```java
@Service
public class OrderPlacementService {

    private final OrderCreditPolicy credit;
    private final ApplicationEventPublisher publisher;

    public OrderPlacementService(
            OrderCreditPolicy credit,
            ApplicationEventPublisher publisher) {
        this.credit = credit;
        this.publisher = publisher;
    }

    public void place(UUID customerId, UUID orderId,
                      BigDecimal amount) {
        if (!credit.mayPlaceOrder(customerId, amount)) {
            throw new IllegalStateException("Credit rejected");
        }
        publisher.publishEvent(new OrderPlaced(orderId, amount));
    }
}
```

This is an **abbreviated class template** for comparison with Section 5's service: in a real implementation, add package, imports, validation, and ensure it **replaces** rather than coexists with the event-only version. The goal is showing that the signature uses `orders`'s `OrderCreditPolicy`, without directly depending on a type inside `invoicing`.

The implementing adapter lives in `invoicing`:

```java
package com.example.shop.invoicing.internal;

import com.example.shop.orders.OrderCreditPolicy;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class InvoicingOrderCreditPolicy
        implements OrderCreditPolicy {

    @Override
    public boolean mayPlaceOrder(
            UUID customerId, BigDecimal amount) {
        // Demo: simple decision; production requires a real policy.
        return amount.signum() > 0
                && amount.compareTo(new BigDecimal("1000.00")) <= 0;
    }
}
```

Graph:

```text
orders.OrderPlacementService
  -> orders.OrderCreditPolicy (same module)

invoicing.internal.InvoicingOrderCreditPolicy
  -> orders.OrderCreditPolicy (module invoicing -> orders)

No static dependency orders -> invoicing.
```

**Runtime note:** In a `STANDALONE` `@ApplicationModuleTest` of `orders`, the real adapter from `invoicing` may **not be bootstrapped**. A contract test can use `@TestConfiguration` to supply a fake `OrderCreditPolicy`; an integration test including both modules uses the real adapter. This is an intentionally configured test-scope dependency, not an excuse to go back to importing `invoicing.internal`.

### 8.2. Unit/Module Test for the Port Covering Both Accept and Reject Paths

Example testing the port-based variant:

```java
@ApplicationModuleTest
@Import(OrderCreditModuleTests.FakeCreditConfig.class)
class OrderCreditModuleTests {

    @Autowired
    OrderPlacementService orders;

    @TestConfiguration(proxyBeanMethods = false)
    static class FakeCreditConfig {

        @Bean
        OrderCreditPolicy creditPolicy() {
            return (customerId, amount) ->
                    amount.signum() > 0
                    && amount.compareTo(
                            new BigDecimal("1000.00")) <= 0;
        }
    }

    @Test
    void allowedOrderPublishesEvent(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        orders.place(customerId, orderId,
                new BigDecimal("120.00"));

        assertThat(events.ofType(OrderPlaced.class)
                .matching(e -> orderId.equals(e.orderId())))
                .hasSize(1);
    }

    @Test
    void deniedCreditDoesNotPublishEvent(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        assertThatThrownBy(() ->
                orders.place(customerId, orderId,
                        new BigDecimal("1500.00")))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("Credit rejected");

        assertThat(events.ofType(OrderPlaced.class)
                .matching(e -> orderId.equals(e.orderId())))
                .isEmpty();
    }
}
```

This is **another illustrative test class**, requiring appropriate imports for JUnit, AssertJ, `@Autowired`, `@TestConfiguration`, `@Bean`, `@Import`, `@ApplicationModuleTest`, `PublishedEvents`, `UUID`, and `BigDecimal`. It applies only when the service has switched to the **port** version. Do not run it against the event-only `OrderPlacementService` from Section 5 without updating the signature.

### 8.3. When to Extract a Contract Module, and When to Merge Modules?

If `orders` and `invoicing` share a genuinely stable concept (such as `Money` or a credit-decision contract with clear ownership), you can extract a `financial-contracts` module:

```text
orders ──────→ financial-contracts
invoicing ───→ financial-contracts
```

**Do not** dump every DTO, entity, and repository into `common` just to silence cycle warnings. A shared module without clear ownership easily turns into a “god module” that every module ends up depending on.

If two parts mutate an inseparable invariant aggregate together, a sounder solution is **merging them into one application module** with a coarser business boundary. Any such merge must be backed by an ADR/review rather than done merely to hide a cycle.

## 9. When It Cannot Be Fixed Immediately: Manage Exceptions with Evidence, Never Drop the Gate

In a legacy system, migrating both sides to public events or ports can take time. A temporary exception is **responsible only** when everyone knows **what risk is accepted**, **until when**, and **how new cycles are prevented**.

### 9.1. Technical Decision / Waiver Template

```yaml
decision_id: "ADR-ARCH-CYCLE-014"
title: "Temporary cycle orders <-> invoicing"
status: "temporarily-accepted"
detected_edges:
  - "orders.OrderPlacementService -> invoicing.InvoiceCommands"
  - "invoicing.internal.OrderInvoicingListener -> orders.OrderPlaced"
reason: "Legacy synchronous API is still being migrated"
owner: "<team-or-maintainer>"
issue: "<tracking-ticket>"
created_at: "<actual-date>"
expires_at: "<agreed-review-date>"
allowed_scope: "Only the documented legacy cycle; no new cycles"
target_design: "Remove orders -> invoicing; keep invoicing -> orders"
exit_criteria:
  - "ApplicationModules.verify() passes on new design"
  - "Orders PublishedEvents contract passes"
  - "Invoicing consumer Scenario contract passes"
  - "Relevant DB/transaction integration tests pass"
ci_controls: "<actual narrowly scoped controls and reports>"
```

This is a **decision document template**, not a Spring Modulith configuration file. Bracketed placeholders must be replaced with verified data. Even with a waiver, `ApplicationModules.verify()` **does not magically turn into PASS**: the pipeline must transparently display the violation status, and a disabled gate must never be labeled “architecture verified.”

### 9.2. Technical Exceptions Must Be Narrow and Removable

If a team uses a separate ArchUnit rule capable of baselining/ignoring violations:

- Record only **the known offending edge**, never disabling the entire “no cycles” rule.
- Never allow auto-updating baselines on every PR without review.
- Keep an active check that **rejects any new cycle**, using rules and tools verified on the active version.
- Every exception has an owner, ticket, and review date.
- Regularly compare cycle counts and graph components before and after changes.

**Do not invent an exclude API for `ApplicationModules.verify()`.** If the only workaround was turning off the verifier with no replacement check, state clearly that CI **lost its architecture gate** instead of calling it “safely suppressed.”

### 9.3. Tests Verifying Milestones Along the Roadmap

| Milestone | Mandatory condition | What must NOT be claimed yet |
| --- | --- | --- |
| **Documented** | Recorded graph edges, owner, and ticket | “Cycle is fixed” |
| **Static edge broken** | Code no longer imports the reverse direction | “Production behavior is definitely right” |
| **Architecture gate** | `ApplicationModules.verify()` executes and PASSes | “Listener committed DB properly” |
| **Module behavior** | Publisher and consumer tests pass | “Broker exactly-once” |
| **Integration** | Transaction/database/outbox contracts pass | “Zero risk outside tested scope” |
| **Waiver closed** | Exception removed; zero cycles reported in scope | “We can turn off the gate from now on” |

Switching from a synchronous callback to an event can change the consistency model; review business guarantees and transactions rather than relying solely on static graph results.

## 10. Review Checklist, Short Exercises, and Completion Criteria

### 10.1. Checklist Before Accepting Module Changes

- [ ] Identified the **exact module cycle** and the classes/references forming each edge.
- [ ] Did not confuse a static module cycle with `BeanCurrentlyInCreationException` or an event feedback loop.
- [ ] Included an import graph diagram **before and after** the change.
- [ ] Confirmed that public APIs/`NamedInterface` **do not automatically resolve** cycles.
- [ ] Did not put `@Disabled` on `ApplicationModules.verify()` to turn CI green.
- [ ] Did not use `@SuppressWarnings` as a way to “exclude” cyclic dependencies.
- [ ] Did not add bidirectional `allowedDependencies` and claim the module graph is valid.
- [ ] Did not make an entire `internal` package public just to appease tests or the verifier.
- [ ] Removed edge aligns with **ownership and business invariants**; events did not discard synchronous requirements.
- [ ] `orders` module test asserts the source event; `invoicing` module test asserts the outcome.
- [ ] When using async/`AFTER_COMMIT`, appropriate commit and side-effect tests exist.
- [ ] `ApplicationModules.verify()` is **executed** in CI, never skipped.
- [ ] If legacy exceptions remain, ADR/ticket, owner, deadline, scope, removal plan, and new-cycle monitoring are in place.

### 10.2. Verification Exercises

1. **Draw the graph:** from Section 3's code, pinpoint the exact two classes and two import lines creating the `orders ↔ invoicing` cycle.
2. **Test invalid suppression:** add `@Disabled` to the architecture test. Explain why green CI due to a skipped test is completely different from `verify()` PASSing.
3. **Inspect allowlists:** add bidirectional `allowedDependencies`, redraw the graph, and explain why the cycle does not disappear.
4. **Event refactor:** remove `InvoiceCommands` from `orders`; keep `OrderPlaced` in `orders` and the listener in `invoicing`. State the remaining static dependency direction.
5. **Architecture assertion:** write `ApplicationModules.of(ShopApplication.class).verify()`, record pre/post-refactor results from actual runs without guessing exception messages.
6. **Publisher contract:** write `@ApplicationModuleTest` in `orders`, using `PublishedEvents` to verify one `OrderPlaced` with the right `orderId`/amount.
7. **Consumer contract:** place a test in `invoicing`, publish `OrderPlaced`, and use `Scenario` to await `InvoiceCreated` by `orderId`.
8. **Synchronous case:** suppose `orders` requires credit approval before placing an order. Choose an `orders`-owned port and write a fake covering both accept and reject branches.
9. **DB integration:** if `invoicing` uses JPA, design a real commit test and read the invoice via an `invoicing`-owned repository; do not rely on a single `Scenario` outcome to claim durability.
10. **Tech-debt governance:** fill out the Section 9 waiver, specifying exit criteria and how new cycles are blocked during the transition.

### 10.3. Layering Quality Gates in CI

| Gate | Passing signal | Red signal |
| --- | --- | --- |
| **Architecture** | `verify()` actually runs and finds zero violations | Module cycle, internal access, allowed-dependency violation |
| **Publisher module** | Accurate `OrderPlaced` count/payload | Valid order fails to emit or emits wrong event |
| **Consumer module** | `InvoiceCreated`/`InvoiceView` match contract | Listener fails to produce outcome or produces bad data |
| **Synchronous port contract** | Fake accepts/rejects per rule | Service bypasses credit decision |
| **DB/transactions** | Data persisted after commit when contract requires | Lost side effects, duplicates, broken rollback |
| **Waiver governance** | Owner/timebox exists and no new violations added | Indefinite exceptions, auto-loosened baselines |

### 10.4. Conclusion

**Suppressing dependency cycles without justification** eliminates the **warning**, not the **dependency**. An `orders → invoicing → orders` cycle can emerge from two public-API imports that individually look legitimate; `@SuppressWarnings`, `allowedDependencies`, or dropping `ApplicationModules.verify()` will not break that cycle. The real fix is **removing one edge according to ownership**: an event-driven consumer when business semantics allow downstream processing; a caller-owned port when synchronous decisions are required; or redesigning module boundaries when the two cannot stay independent.

In Spring Modulith, keep `ApplicationModules.verify()` as the architecture quality gate, `@ApplicationModuleTest` + `PublishedEvents` for producers, `Scenario` and public state contracts for consumers, and integration tests for transactions/databases. Whenever technical debt must be accepted temporarily, require **specific edges, an owner, a deadline, monitoring, and exit criteria**; never call a skipped test “architecture verified.”

## References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Application Module Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Javadoc — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith Javadoc — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [ArchUnit User Guide — Architecture Rules](https://www.archunit.org/userguide/html/000_Index.html)
- [JUnit 5 User Guide — Disabling Tests](https://junit.org/junit5/docs/current/user-guide/#writing-tests-disabling)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
