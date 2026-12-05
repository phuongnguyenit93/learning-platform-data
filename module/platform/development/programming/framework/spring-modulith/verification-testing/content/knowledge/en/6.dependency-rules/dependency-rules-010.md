# Distinguishing True Dependencies from Mere Data Associations

When analyzing a Spring Modulith architecture, the question **"does the `orders` module depend on the `customers` module?"** must be placed in a clear context. An order object may store `customerId = "C-001"`, yet **that value alone does not create a Java-type dependency edge** from `orders` to `customers`. Conversely, if a class in `orders` has a field of type `customers.CustomerProfile`, the architectural dependency edge `orders → customers` is formed, even if the code never calls a single method on `CustomerProfile`.

Both design options can relate to the same customer in business terms. Therefore, we must distinguish:

1. **Dependency in the module/Java model**: code in A references types or members owned by B; this is the primary subject of dependency rules in Spring Modulith.
2. **Data association**: A's data carries a key, identifier, value, or logical reference to data managed by B, without that representation itself necessarily referencing a Java type in B.
3. **Runtime coupling or business contracts**: two modules depend on schemas, topic names, identifier semantics, record existence, or an external system. These dependencies can be **very real** even though static checks do not always see them.

This lesson belongs to the **Dependency rules** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` course. The module's goal is using `ApplicationModules` and dependency rules to verify application boundaries, practicing `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent invalid dependencies and regressions. The focus of this lesson is **accurately classifying the relationship under examination before deciding whether it is a module boundary violation**.

## 1. What Kind of Relationship Should Be Understood as a "True Dependency"?

In the context of structural verification with Spring Modulith, we focus on **dependency edges between application modules created by Java references**. Convention:

```text
A → B = code in module A uses a type/member belonging to module B
```

Example in the `orders` module:

```java
import com.example.shop.customers.CustomerProfile;

class OrderEnricher {
    private CustomerProfile customer; // orders → customers
}
```

The `CustomerProfile` type is owned by `customers`. No real object needs to be created and no Spring context needs to run for this Java dependency to exist.

Compare with:

```java
package com.example.shop.orders;

public record OrderSnapshot(
        String orderId,
        String customerId,
        String currencyCode
) {}
```

From `String customerId` alone, you cannot conclude that `OrderSnapshot` **references a type from the `customers` module**. `String` belongs to the standard Java library, and `OrderSnapshot` belongs to `orders` itself. Still, the `customerId` data carries an associative meaning to a customer and may require runtime validity checks.

**Principle:** "No dependency in the Java module graph" **does not mean** "no business relationship" or "no risk when making changes".

## 2. Baseline Example: Three Modules in an E-Commerce System

Suppose we have a Spring Boot application:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderSnapshot.java
│   ├── OrderAdmissionService.java
│   ├── OrderLine.java
│   └── internal
│       └── OrderEntity.java
├── customers
│   ├── CustomerLookup.java
│   ├── CustomerProfile.java
│   └── internal
│       ├── CustomerEntity.java
│       └── DefaultCustomerLookup.java
└── inventory
    ├── StockLookup.java
    └── internal
        └── InventoryEntity.java
```

Under default module detection conventions, `orders`, `customers`, and `inventory` are three application modules. With **closed modules**, the root package is the default API; `*.internal` sub-packages are internal and must not be arbitrarily type-referenced by other modules unless properly exposed.

Business example: an order stores `orderId`, `customerId`, and `sku/quantity` lines. Customer data is managed by `customers`; stock quantities belong to `inventory`.

```mermaid
flowchart LR
    O["orders<br/>OrderSnapshot(customerId, sku)"]
    C["customers<br/>CustomerEntity"]
    I["inventory<br/>InventoryEntity"]
    O -.->|"customerId: data link"| C
    O -.->|"sku: data link"| I
```

The dashed diagram depicts **data associations / business meaning**; it does not assert the existence of two Java-type dependency edges `orders → customers` and `orders → inventory`. To draw type edges, you must inspect **actual Java code**.

## 3. Case A: Sharing `customerId` Without a Cross-Module Java Edge

One way to store order details:

```java
// orders/OrderLine.java
package com.example.shop.orders;

public record OrderLine(String sku, int quantity) {}
```

```java
// orders/OrderSnapshot.java
package com.example.shop.orders;

import java.util.List;

public record OrderSnapshot(
        String orderId,
        String customerId,
        List<OrderLine> lines
) {}
```

Both types belong to `orders`; they use Java's `String` and `List`. **There is no direct type reference to `customers` or `inventory` from these two declarations**. Even so, values `"C-001"` and `"SKU-001"` are understood by the application as identifiers for customers and products/stock.

This has two sides:

- **Type-boundary advantage:** `orders` does not have to import entities or internal DTOs from `customers` merely to hold a customer identifier.
- **Semantic risk:** a `customerId` value might not exist, be deleted, or change formatting conventions; a `sku` might become invalid. Lacking a Java type reference does not automatically guarantee business integrity.

In DDD/modular monolith design, storing an **identifier of another aggregate** often avoids pulling an entire object graph across boundaries. However, the project must still define **who is responsible for validating identifiers and handling changes to target records**.

## 4. Case B: Adding `CustomerProfile` Creates a True Dependency Edge

Suppose `customers` exposes a DTO:

```java
// customers/CustomerProfile.java
package com.example.shop.customers;

public record CustomerProfile(String id, String displayName) {}
```

In `orders`, a developer expands a DTO:

```java
// orders/OrderView.java
package com.example.shop.orders;

import com.example.shop.customers.CustomerProfile;

public record OrderView(String orderId, CustomerProfile customer) {}
```

Now `OrderView` **directly references the `CustomerProfile` type**, thereby creating **`orders → customers`**.

```mermaid
flowchart LR
    O["orders<br/>OrderView"]
    C["customers<br/>CustomerProfile"]
    O -->|"CustomerProfile type"| C
```

This is a type dependency analyzable by Spring Modulith/ArchUnit. It is **not automatically a violation**: if `CustomerProfile` belongs to `customers`'s published API, `orders` is allowed to depend on `customers`, and no cycle is created, the relationship can be valid.

However, if `orders` replaces it with `customers.internal.CustomerEntity`, that becomes **cross-module internal access** under the typical closed-module model, even if the entity class has the `public` modifier. Merely changing a field from `String customerId` to `CustomerEntity customer` changes **the dependency architecture**, not just payload formatting.

**Review question:** when adding a type to A's DTO/API, ask whether it causes A to expose B's model externally. A return type containing B's DTO can pull A's consumers into B's contract as well, increasing the cost of API changes.

## 5. Decision Table: What Kind of Relationship Is Present?

| Declaration in `orders` | Type edge `orders → customers`? | Other coupling to watch out for |
| --- | --- | --- |
| `String customerId` | **Not inferred from this declaration alone** | ID format conventions, customer existence |
| `UUID customerId` | **No**, if `UUID` is just `java.util.UUID` | Identifier lifecycle and conventions |
| `CustomerProfile profile` (type in `customers`) | **Yes** | B's DTO contract |
| `CustomerLookup lookup` (interface in `customers`) | **Yes** | API contract and bean wiring |
| `CustomerEntity entity` (type in `customers.internal`) | **Yes** | Additional risk of violating internal API |
| `String topic = "customers.changed"` | **Not from the string alone** | Runtime event/topic contract |
| `Class.forName("...customers.internal.CustomerEntity")` | **No direct class literal from string alone** | Runtime reflection to internal class |
| `@ManyToOne CustomerEntity customer` | **Yes** due to `CustomerEntity` type | Also creates ORM/database relationship |
| `@Column(name = "customer_id") String customerId` | **Not from the column name alone** | Schema mapping, possible foreign key |

This table examines **references to the `customers` module from the listed declaration itself**. A class may still create that edge via other fields, methods, annotations, or calls. Also avoid equating an unused `import` with an actual bytecode dependency; cross-check compiled code and verification output.

## 6. Using a Typed API to Validate Data Associations

To validate customers before placing an order, `customers` can expose a contract:

```java
// customers/CustomerLookup.java
package com.example.shop.customers;

public interface CustomerLookup {
    boolean exists(String customerId);
}
```

Implementation owned by `customers`:

```java
// customers/internal/DefaultCustomerLookup.java
package com.example.shop.customers.internal;

import com.example.shop.customers.CustomerLookup;
import org.springframework.stereotype.Component;

@Component
class DefaultCustomerLookup implements CustomerLookup {

    @Override
    public boolean exists(String customerId) {
        // Fixed data for illustration; in practice this could call a repository.
        return "C-001".equals(customerId);
    }
}
```

The `orders` module consumes the API:

```java
// orders/OrderAdmissionService.java
package com.example.shop.orders;

import com.example.shop.customers.CustomerLookup;
import org.springframework.stereotype.Service;

@Service
public class OrderAdmissionService {

    private final CustomerLookup customers;

    public OrderAdmissionService(CustomerLookup customers) {
        this.customers = customers;
    }

    public boolean canAccept(String customerId, int quantity) {
        return quantity > 0 && customers.exists(customerId);
    }
}
```

This is a **true dependency in the Java graph: `orders → customers`** via `CustomerLookup`, yet it is a dependency **expressed through a published contract**, rather than accessing internal entities. It can be a far better design than letting `orders` open `customers`'s repository and query the customer table itself.

### Storing an ID vs. Calling an API: Not Mutually Exclusive

In many cases, the right design is **both storing `customerId` in `OrderSnapshot` and calling `CustomerLookup` when validation is needed**. The type dependency arises from the lookup API, **not** from the `customerId` variable.

Therefore, do not conclude:

- "It has `customerId`, so `orders` definitely depends directly on `customers` according to ArchUnit" — **false** if based solely on field name/value.
- "It uses `customerId`, so `orders` does not need to care about customer data" — **also false**, since validation, deleted-customer handling, and consistency requirements remain.

## 7. Where Can an Identifier Value Become a Type Dependency?

How an ID is represented determines the dependency surface:

```java
// In the customers module:
package com.example.shop.customers;

public record CustomerId(String value) {}
```

If `orders` uses:

```java
// In the orders module:
private com.example.shop.customers.CustomerId customerId;
```

then **`orders → customers`** still exists, even though `CustomerId` merely wraps a string. Switching from `String` to B's value object introduced a Java type reference.

This is not necessarily a problem: using a public `CustomerId` can strengthen type checking and prevent mixing up customer IDs with order IDs. The decision depends on **dependency policies and contract stability**.

If the architecture requires `orders` not to depend on `customers` in the Java graph, consider an `orders`-owned neutral ID or a contract owned by the appropriate module. Avoid creating a vague `common` module just to relocate all IDs: a shared module still has its own ownership, lifecycle, and change impact.

**Design lesson:** "Simple-looking data" does not decide whether an architectural edge exists; **which module owns the data type** is what matters.

## 8. Databases: Foreign Keys Do Not Equal Java Type Dependencies

Consider orders and customers tables:

```sql
CREATE TABLE customers (
    id VARCHAR(64) PRIMARY KEY,
    display_name VARCHAR(255) NOT NULL
);

CREATE TABLE orders (
    id VARCHAR(64) PRIMARY KEY,
    customer_id VARCHAR(64) NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

The foreign key `fk_orders_customer` creates an **integrity constraint at the database layer**: you cannot arbitrarily store a `customer_id` pointing to a nonexistent record (depending on constraint configuration and state). Yet placing a foreign key in DDL **does not by itself create a Java type reference** `orders → customers`.

Compare two ORM approaches:

**Approach 1 — store a raw ID in `orders`'s entity:**

```java
// orders/internal/OrderEntity.java
package com.example.shop.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
class OrderEntity {

    @Id
    String id;

    @Column(name = "customer_id", nullable = false)
    String customerId;
}
```

`OrderEntity` does not use `CustomerEntity`. From this declaration alone, there is no Java type edge to `customers`, **even though the schema has an inter-table foreign key**.

**Approach 2 — cross-module JPA object association:**

```java
// Anti-pattern example in orders, assuming Java visibility to the target class
@jakarta.persistence.ManyToOne
@jakarta.persistence.JoinColumn(name = "customer_id")
private com.example.shop.customers.internal.CustomerEntity customer;
```

In Approach 2, `CustomerEntity` is a type owned by `customers` and resides in an internal package; therefore, there is a **Java dependency edge and a module API violation risk**. JPA relationships do not cause Spring Modulith rules to overlook an invalid type reference.

### Why Must Data Dependencies Still Be Managed?

Even when using `String customerId`, `orders` can still be affected when:

- `customers` changes ID generation/deletion rules or permits customer merges.
- A database migration renames columns, key types, or foreign-key policies.
- Two modules both write to a table owned by one module, causing transaction conflicts.
- A query in `orders` directly joins the `customers` table and relies on internal columns.

**Do not label this as "zero dependency".** More accurately: "there is no **Java module dependency edge** from the examined declarations yet, but there is **data/schema coupling**". Migration tests, integration tests, and data-ownership rules are needed to govern the rest.

## 9. Events: Associating by ID vs. Using Another Module's Event Type

Suppose the `customers` module publishes an event when a customer changes:

```java
// customers/CustomerRenamed.java
package com.example.shop.customers;

public record CustomerRenamed(String customerId, String newName) {}
```

The `orders` module listens:

```java
// orders/internal/CustomerRenamedListener.java
package com.example.shop.orders.internal;

import com.example.shop.customers.CustomerRenamed;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class CustomerRenamedListener {

    @EventListener
    void on(CustomerRenamed event) {
        // Example: update cached customer name copy if business logic requires it.
    }
}
```

Here `CustomerRenamed` **is a Java type owned by `customers`**, so the listener creates the **`orders → customers`** edge. The fact that the record contains two `String` fields does not remove the edge: **the listener parameter** references the `CustomerRenamed` type itself.

Conversely, when two applications/modules integrate over a message broker using the topic name `"customers.renamed"` and a JSON payload containing only `customerId`/`newName`, **the topic string and JSON body do not themselves create a Java type reference to the `customers` module**. However, the consumer depends on the runtime message contract. Changing JSON fields, schema versions, or topic names can cause failures even when static checks pass.

```mermaid
flowchart LR
    O["orders listener"]
    C["customers event type"]
    O -->|"CustomerRenamed (Java type)"| C
    J["orders JSON consumer"] -.->|"customers.renamed (message contract)"| T["topic / schema"]
```

**Direction note:** if `customers` publishes `CustomerRenamed` and `orders` receives it, runtime event flow goes from `customers` to `orders`, yet the listener's type reference is **`orders → customers`**. Do not draw Java edges according to data flow direction.

## 10. HTTP, JSON, Resources, and Bean Names Must Also Be Classified

Name-based interactions often leave no direct reference to types in the target business module:

```java
// Example metadata/strings only, not importing customers types:
String url = "/customers/C-001";
String topic = "customers.renamed";
String file = "classpath:customers/default-profile.json";
String beanName = "customerLookup";
```

Yet if `orders` actually calls that endpoint, reads that resource, or looks up a bean using these values, an **operational dependency** can exist:

| Mechanism | Java edge to B from name alone? | Real-world risk |
| --- | --- | --- |
| HTTP path `"/customers/{id}"` | No | API contract, status codes, auth, latency |
| JSON containing `"customerId"` | No | Schema/versioning and ID validity |
| `ApplicationContext.getBean("customerLookup")` | Does not infer B's type from name alone | Bean wiring, profiles, bean renames |
| `@Qualifier("customerLookup") CustomerLookup x` | **Yes**, because `CustomerLookup` belongs to B | Both type constraint and qualifier constraint |
| `ClassPathResource("customers/default-profile.json")` | No | Resource path, format, and owner |
| `Class.forName("...customers.internal.CustomerEntity")` | No class literal from string | Runtime reflection, hard-to-see internal coupling |

Therefore, code reviews should inspect **where the string is consumed** rather than merely searching for module names in code. An unused URL literal is just data; an HTTP client calling a real API is an integration relationship. Likewise, an ID sitting inside a record does not prove a cross-boundary call.

## 11. When Is a Data Link Enough, and When Must You Call an API?

There is no single formula; choose based on consistency requirements and domain responsibilities:

| Need | Typically sound design | What to verify |
| --- | --- | --- |
| Store reference for later lookup | Store `customerId`/`sku` in A's entity | Point-in-time validity and deletion policy |
| Reject order creation when customer does not exist | Call `customers.CustomerLookup` via public API | Unit/module tests for business condition |
| Display customer name snapshotted at purchase time | Store snapshot name string in A, define update rules | Snapshot semantics, not auto-synced with B |
| React when customer changes name | Publicly contracted event or versioned message | Event integration, retry/idempotency |
| Prevent orphaned references in the same DB | Foreign key if aligned with ownership/schema model | Migrations, transactions, deletion policy |
| Query customer-specific attributes | API/query service published by B instead of reading internal table | Boundary review, integration tests |

For instance, order creation may require **synchronous validation** that the customer is active, whereas order history should preserve **a snapshot of the customer's name at purchase time**. Using the same `customerId` does not imply identical consistency demands in both cases.

If you want modules to stay relatively independent, avoid frequent back-and-forth calls just to fetch individual fields. Design contracts at the right granularity, adopt eventual consistency/snapshots where appropriate, and never substitute "having an ID is enough" for business rules.

## 12. Which Edges Does Spring Modulith Verify?

A JUnit structural verification test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` evaluates the architectural rules applied to application modules, typically including:

1. **No dependency cycles** between application modules.
2. **No accessing internals** of other modules outside exposed APIs/named interfaces.
3. **Compliance with `allowedDependencies`** when modules declare permitted dependencies.

In the examples above, `orders.OrderView` using `customers.CustomerProfile` or `orders.OrderAdmissionService` using `customers.CustomerLookup` both create the **`orders → customers`** edge. Validity depends on exposed APIs and the allowed-dependencies list.

Conversely, a record holding only `String customerId`, a `customer_id` column, or a `"customers.renamed"` topic string **does not by itself prove a Java type edge**. `verify()` passing does not confirm foreign keys, ID values, JSON payloads, or HTTP contracts are correct; those lie outside what automated type analysis proves.

### Declaring Allowed Dependencies

To allow `orders` to depend on `customers`'s API, you can declare:

```java
// orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "customers"
)
package com.example.shop.orders;
```

The `"customers"` string states **a policy**; by itself it creates no actual edge. If `orders` also uses `inventory`'s API, review the allowed list against the real design rather than assuming `customers` alone.

If `customers` exposes a dedicated API slice in `customers.api`:

```java
// customers/api/package-info.java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.customers.api;
```

then `orders` can restrict `allowedDependencies = "customers::api"` and use only the correspondingly exposed types. That **does not turn every `customerId` string into a dependency on the named interface**. This mechanism protects **the Java type surface** when code actually uses it.

## 13. `@ApplicationModuleTest` to Verify Real Interactions

`ApplicationModules.verify()` is a **structural** check. To confirm `orders` beans actually invoke the customer API and handle IDs properly, use a module integration test:

```java
// src/test/java/com/example/shop/orders/OrdersModuleTests.java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersModuleTests {

    @Autowired
    OrderAdmissionService service;

    @Test
    void validatesCustomerAndQuantity() {
        assertTrue(service.canAccept("C-001", 1));
        assertFalse(service.canAccept("C-404", 1));
        assertFalse(service.canAccept("C-001", 0));
    }
}
```

This test uses the illustrative `DefaultCustomerLookup` implementation shown earlier; in a real application, prepare corresponding beans/repositories and test data. `DIRECT_DEPENDENCIES` expands the Spring context scope to modules that the tested module directly depends on according to the Spring Modulith model.

This test proves **behavior within the test context**, does not replace `verify()`, and does not guarantee identical production configuration, transactions, or live data. In particular, when a dependency is expressed solely via bean/resource name strings, the module graph may not detect the target module; scoped test bootstrapping does not automatically guarantee all implicit coupling is caught.

### For Data Relationships, Add Matching Tests

- **Repository/DB:** test constraints, migrations, transactions, and customer deletion/merge scenarios; do not only test a `customerId` getter.
- **Events:** test event publication and consumption, payloads, idempotency, retries, and commit timing; avoid assuming an event with only `String` fields has no contract.
- **HTTP/messages:** test versioning, schemas, timeouts, and failure behavior when A uses B's API/messages.
- **Resources/names:** test locations, profiles, and bean wiring if modules read files or look up beans by name.

These are **complementary** verification layers: a passing runtime test does not legitimize a Java reference into `customers.internal`, while a passing architecture test does not prove database constraints or data are accurate.

## 14. Data Association Does Not Mean Permission to Access Internals

The following two statements mean very different things:

> "An order stores the customer ID to know whom the order belongs to."

> "The orders module reads the customer module's table or uses its internal entity."

The first describes a **data relationship**. The second describes an **integration implementation**: using `CustomerEntity` or an internal repository can create a forbidden Java edge. Using a SQL string to read the `customers` table may **create no Java edge**, yet still creates data coupling and ties `orders` to `customers`'s private schema.

Review responsibilities:

- Identify the module that **owns the data** and defines ID lifecycle rules.
- Check whether A is **storing an identifier** or **reading B's live state**.
- If reading live state, prefer B's API/contract or an agreed integration contract.
- Never "fix" an internal API violation by switching an import to reflection/SQL strings so `verify()` misses it.
- Write tests for data constraints and business logic matching the chosen integration approach.

**Dependencies can be hidden, not eliminated, when Java types are replaced with strings.**

## 15. Decision Flow When Reviewing a Change

```mermaid
flowchart TD
    S["Relationship between A and B's data/functionality"]
    T{"Does A's code use Java types/members owned by B?"}
    R["Record type edge A → B"]
    Q["Check API, allowedDependencies, cycles"]
    U{"Does A call/read B's data via strings, IDs, or config?"}
    V["Evaluate business/runtime/schema contract"]
    N["Insufficient evidence of a cross-module edge from this declaration"]
    X["Appropriate unit/module/integration tests"]
    S --> T
    T -->|Yes| R --> Q --> X
    T -->|No| U
    U -->|Yes| V --> X
    U -->|Not seen| N
```

This is not an automated algorithm validating every system; it is a **classification checklist**. A single class can simultaneously hold both a Java edge A → B and data/schema dependencies. Examine the full code and business flow, not just one declaration line.

## 16. CI Quality Gates: Checking Both Architecture and Data

An illustrative pipeline:

```text
Pull request
    ↓
Compile Java and test classes
    ↓
JUnit ModularityTests
    └── ApplicationModules.verify()
        ├── No cycles?
        ├── No accessing internals?
        └── Valid allowedDependencies?
    ↓
Unit tests
    └── customerId handling, business validation, mapping
    ↓
@ApplicationModuleTest
    └── API wiring between orders and customers, behavioral tests
    ↓
Integration tests
    └── Foreign keys, migrations, repositories, events/messages
    ↓
Merge when required gates PASS
```

When deploying, ensure the CI job **actually runs** `ModularityTests` and required integration tests; do not skip tests via filters or `skipTests` settings. Data tests require reproducible environments, especially when testing foreign keys, migrations, or transactions.

**Example regression to block:** a developer replaces `String customerId` in the order entity with `customers.internal.CustomerEntity`. Unit tests might still pass, yet `verify()` should be expected to detect the type reference into another module's internals. Conversely, a migration renaming the `customer_id` column can break `orders`'s SQL even though `verify()` still passes; DB integration tests are the proper safeguard there.

## 17. Exercise: Classifying Dependencies

Suppose `orders` is A and `customers` is B. Module B is closed, with its public API in its root package; `customers.internal` is not exposed.

| Scenario | Type edge A → B from that declaration? | Risk / test |
| --- | --- | --- |
| `record Order(String customerId)` | No | Validate ID per business rules |
| `record Order(CustomerProfile customer)` with `CustomerProfile` in B | Yes | Check API/named interface and `allowedDependencies` |
| `private CustomerEntity customer` with `CustomerEntity` in `B.internal` | Yes | Internal boundary violation |
| `@Column(name = "customer_id") String customerId` | Not from annotation/column alone | Check DB mapping and schema |
| `@ManyToOne CustomerEntity customer` | Yes | Type edge and ORM/schema coupling |
| `@EventListener void on(CustomerRenamed event)` with `CustomerRenamed` in B | Yes | Java event contract and listener tests |
| `String topic = "customers.renamed"` | Not from string alone | Broker/schema/message tests |
| `CustomerLookup lookup` with type exposed by B | Yes | Public API and wiring |

### Question 1 — Changing ID Representation

The `orders` module changes `String customerId` to `customers.CustomerId`, where `CustomerId` is a public `record` in B. Is it still a mere data association?

**Answer:** It is no longer just a data association. `orders` now references **the `customers.CustomerId` type**, so a Java edge `orders → customers` exists. This can be valid if the contract is exposed and dependency rules allow it.

### Question 2 — Foreign Key

The schema has `orders.customer_id REFERENCES customers(id)`, while `OrderEntity` only stores `String customerId` without importing any type from B. Does `verify()` prove the foreign key is valid?

**Answer:** No. There is a **data dependency** in the DB; the Java code itself creates no type edge to B. Integration/migration tests are needed to check the schema and insert/delete behavior.

### Question 3 — Events via Type vs. via JSON

`orders` listens to `customers.CustomerRenamed` using `@EventListener`. Later, the system switches to receiving JSON from the `"customers.renamed"` topic and mapping it to an `orders`-only DTO. Which kind of dependency changes?

**Answer:** The Java type reference to `customers.CustomerRenamed` can be eliminated if no other usage remains. However, `orders` still depends on the runtime **message contract**: topic name, JSON structure, ID semantics, and versioning rules. Structural tests do not replace message contract tests.

### Question 4 — Bidirectional and Cycles

`orders` uses `customers.CustomerLookup`. `customers` in turn references `orders.OrderSummary` in a field. Even if both modules only exchange records containing IDs, is there a cycle?

**Answer:** Yes. `orders → customers` via `CustomerLookup`, and `customers → orders` via `OrderSummary`. Having `String` fields inside the records does not make the two Java type edges disappear. Contract ownership or boundary design must change to break the cycle.

### Question 5 — Bean Names

`orders` only calls `context.getBean("customerLookup")`, without importing B's API. `verify()` passes. Is there sufficient basis to claim A is completely independent of B?

**Answer:** No. The bean is resolved at runtime; a name string does not establish a Java type edge, yet can create real coupling to a bean registered by B. Run Spring context tests and consider a typed API if this is a stable contract.

## 18. Summary

**An ID, foreign key, topic name, or resource path can link two modules' data without directly creating a Java-type dependency edge.** Conversely, a field, parameter, return type, annotation, or call referencing a type owned by another module signals a **true dependency in the Java module graph** that Spring Modulith aims to verify.

Never call data/runtime associations "zero dependency" in an absolute sense: they can still impact schema changes, event versioning, transactional consistency, and data deletion/updates. The proper approach is **classifying the relationship**, then combining `ApplicationModules.verify()` for structural boundaries with `@ApplicationModuleTest`, unit tests, and integration tests for contracts, data, and operational behavior. Keeping these checks in CI prevents both architectural regressions and integration failures.

## References

- [Spring Modulith — Fundamentals: Application Modules, Named Interfaces, and Allowed Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [ArchUnit User Guide — Dependencies and Architecture Rules](https://www.archunit.org/userguide/html/000_Index.html)
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html)
