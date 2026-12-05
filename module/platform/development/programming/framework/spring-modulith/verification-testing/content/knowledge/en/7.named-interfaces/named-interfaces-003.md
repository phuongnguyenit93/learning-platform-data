# Exposing a package publicly to other modules

In Spring Modulith, an application module has its own **architectural boundary** even though modules reside together in a single Spring Boot application and a single JVM process. When another module needs to use a type located in a subpackage of the owning module, the explicit way to publish the contract is to **annotate that package with `@NamedInterface`**. The exposed name is then used in dependency rules and can be verified with `ApplicationModules.verify()`.

This lesson belongs to the **Named interfaces** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The focus is on doing three things right: selecting the package as an API, declaring API consumption permissions, and integrating boundary verification into the test suite and CI quality gate. `@ApplicationModuleTest`, event tests, database tests, and integration tests continue to verify the behavior of these contracts.

> "Public" here means **public within the module architectural model**; it does not mean automatically creating REST endpoints, Spring beans, externally published libraries, or new security access permissions.

## 1. Why is a Java `public` package not yet a module API?

For example, an e-commerce application has its startup class at `com.acme.shop.ShopApplication`, and direct subpackages `order` and `inventory` are recognized as application modules under default configuration:

```text
com.acme.shop
├── ShopApplication.java
├── order/                      ← order module
│   ├── OrderManagement.java    ← root package: default API
│   ├── queries/
│   │   ├── package-info.java  ← location to declare the named interface
│   │   ├── OrderQueries.java
│   │   └── OrderSnapshot.java
│   └── internal/
│       ├── OrderRepository.java
│       └── JpaOrderQueries.java
└── inventory/                  ← inventory module
    ├── package-info.java
    └── InventoryAllocationService.java
```

In a **closed module** (closed application module, the standard rule), Spring Modulith distinguishes:

| Type location | Part of module API by default? | Meaning |
| --- | --- | --- |
| `com.acme.shop.order.OrderManagement` | **Yes** | Public types in the module's root package belong to the **unnamed interface** (default API) |
| `com.acme.shop.order.queries.OrderQueries` | **Not yet** | This is a subpackage; it must be explicitly exposed if other modules need to depend on it |
| `com.acme.shop.order.internal.OrderRepository` | **No** | Implementation detail of `order`, should not be imported by other modules |

The Java `public` keyword governs code visibility in Java; **Spring Modulith boundaries** add design rules for dependencies between modules. A `public` class in `order.internal` may be importable in Java, yet Spring Modulith's architecture test will report a violation. Conversely, placing `@NamedInterface` on a package does not make package-private classes `public` in Java.

The problem to solve: `inventory` wants to ask "has the order been confirmed?" via `OrderQueries`, without knowing about `OrderRepository` or how `order` persists data.

## 2. Marking a package with `package-info.java`

The explicit way to declare at the package level is to create a **`package-info.java` file inside the package you want to expose**, and place the `@NamedInterface` annotation before the `package` declaration.

Example path:

```text
src/main/java/com/acme/shop/order/queries/package-info.java
```

Contents:

```java
/**
 * Query contract for order status intended for other modules.
 *
 * <p>Exposes only the required read data. Repositories and persistence entities
 * remain internal implementation details of the order module.
 */
@org.springframework.modulith.NamedInterface("queries")
package com.acme.shop.order.queries;
```

Using the fully qualified `@org.springframework.modulith.NamedInterface` avoids adding an `import` statement in `package-info.java`. Regular imports can also be used if the project prefers keeping annotations concise:

```java
@org.springframework.modulith.NamedInterface("queries")
package com.acme.shop.order.queries;
```

The elements that must match:

1. **File path** corresponds to the Java package: `order/queries/package-info.java`.
2. **Package declaration** must be `com.acme.shop.order.queries`, the actual package containing the types to expose.
3. **Annotation value** `"queries"` is the *logical name* of the named interface.
4. **Providing module name** is `order`, because this package belongs to the `order` application module.
5. **Full interface name** when another module declares dependencies is **`order::queries`**.

The `::` delimiter is syntax used in configuring relationships between a **module** and a **named interface**, not Java package syntax or an expression imported in source code.

### Which types belong to the exposed interface?

Create intentional public types in `com.acme.shop.order.queries`:

```java
// src/main/java/com/acme/shop/order/queries/OrderSnapshot.java
package com.acme.shop.order.queries;

import java.util.UUID;

/** Minimal read data used for decisions by other modules. */
public record OrderSnapshot(UUID orderId, boolean confirmed) {}
```

```java
// src/main/java/com/acme/shop/order/queries/OrderQueries.java
package com.acme.shop.order.queries;

import java.util.Optional;
import java.util.UUID;

/** Lookup interface that does not modify order state. */
public interface OrderQueries {
    Optional<OrderSnapshot> findById(UUID orderId);
}
```

Both `OrderQueries` and `OrderSnapshot` sit inside the marked package, so they are part of the contract other modules can use. `OrderSnapshot` matters because it appears in the signature of `OrderQueries`: **API input and output types must also be validly consumable**, without pulling in internal entities or repositories.

`@NamedInterface` **does not instantiate implementations**. The `order` module must still provide a Spring bean implementing `OrderQueries`, such as an adapter in `order.internal`; that adapter queries the repository and returns `OrderSnapshot`. The consumer only sees the public interface.

## 3. Mark on the providing module, declare dependencies on the consuming module

The two annotations sit on **opposite sides of the relationship**:

- **`@NamedInterface("queries")`** placed on a package in the **`order`** module: declares "this is a part of the API I expose".
- **`@ApplicationModule(allowedDependencies = "order::queries")`** placed on the **`inventory`** module: declares "I only use this part of `order`'s API".

File `src/main/java/com/acme/shop/inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::queries"
)
package com.acme.shop.inventory;
```

Now `InventoryAllocationService` depends on the public contract:

```java
// src/main/java/com/acme/shop/inventory/InventoryAllocationService.java
package com.acme.shop.inventory;

import com.acme.shop.order.queries.OrderQueries;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class InventoryAllocationService {

    private final OrderQueries orders;

    public InventoryAllocationService(OrderQueries orders) {
        this.orders = orders;
    }

    public boolean canAllocate(UUID orderId) {
        return orders.findById(orderId)
                .map(snapshot -> snapshot.confirmed())
                .orElse(false);
    }
}
```

To run this example in Spring, `order` needs a Spring-managed bean implementing `OrderQueries`. `package-info.java` itself does not register beans; it describes the **architectural boundary**. Returning `false` when an order is not found is merely an illustrative rule that should be agreed upon and tested according to real business requirements.

```mermaid
flowchart LR
    subgraph I["inventory module"]
        C["InventoryAllocationService"]
    end
    subgraph O["order module"]
        Q["queries: OrderQueries + OrderSnapshot"]
        R["internal: JpaOrderQueries + OrderRepository"]
        A["root package: OrderManagement"]
        R -->|"implements contract"| Q
    end
    C -->|"allowed: order::queries"| Q
    C -.->|"no direct access"| R
    C -.->|"outside allowedDependencies"| A
```

For `inventory`, writing `order::queries` grants **permission to depend on the named interface**, not arbitrary access to every `public` class of the `order` module.

### How do the default API and a named interface differ?

| Dependency target from `inventory` | With `allowedDependencies = "order::queries"` | Explanation |
| --- | --- | --- |
| `order.queries.OrderQueries` | **Valid** | Present in the exposed `order::queries` API |
| `order.queries.OrderSnapshot` | **Valid** | Public data type belonging to the same interface |
| `order.OrderManagement` | **Invalid** | `order`'s default API is not permitted in this configuration |
| `order.internal.OrderRepository` | **Invalid** | Internal part not belonging to any exposed API |
| `order.internal.JpaOrderQueries` | **Invalid** | Implementation sitting behind the `OrderQueries` contract |

If the consuming module does not declare `allowedDependencies`, **exposed** APIs can generally be used, while internals of closed modules remain protected by architectural rules. `allowedDependencies` serves to **narrow what the consuming module is allowed to depend on**; it does not alter packages on the provider side.

## 4. Marking multiple public packages by purpose

A module can expose multiple distinct API groups instead of packing all types into one large package. For instance, `order` exposes:

```text
order/
├── queries/
│   ├── package-info.java     ← @NamedInterface("queries")
│   ├── OrderQueries.java
│   └── OrderSnapshot.java
├── events/
│   ├── package-info.java     ← @NamedInterface("events")
│   └── OrderConfirmed.java
└── internal/
    ├── OrderRepository.java
    └── JpaOrderQueries.java
```

File `order/events/package-info.java`:

```java
/**
 * Order events exposed for other modules to react to.
 *
 * <p>Payloads do not expose internal storage structures of order.
 */
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
```

Illustrative event type:

```java
// src/main/java/com/acme/shop/order/events/OrderConfirmed.java
package com.acme.shop.order.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(UUID orderId, Instant occurredAt) {}
```

If the `shipping` module only reacts to events, it can declare:

```java
// src/main/java/com/acme/shop/shipping/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::events"
)
package com.acme.shop.shipping;
```

Then `shipping` depending on `OrderConfirmed` is valid, while `shipping` is not automatically permitted to use `OrderQueries`. Whether events are actually published and handled properly is a **behavioral concern** that must be tested separately; exposing `events` only defines **which event types may be referenced architecturally**.

| Exposed API | Example consumer | Purpose | What to keep hidden |
| --- | --- | --- | --- |
| `order::queries` | `inventory` | Look up minimal order data | JPA entities, SQL, repositories |
| `order::events` | `shipping` | Receive business event notifications | Internal adapters and event publishing mechanisms |
| `order` default API | Specifically authorized modules | Public operations in the root package | Implementations in internal subpackages |

**Rule of thumb:** split named interfaces when consumers or purposes differ. Do not expose additional packages merely because they contain `public` classes.

## 5. Verifying exposed packages with `ApplicationModules.verify()`

After marking packages, turn the claim "other modules may only use this part" into an **automated architecture test**.

```java
// src/test/java/com/acme/shop/ModulithArchitectureTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This JUnit test requires Spring Modulith core and appropriate test dependencies on the classpath; it does not need to boot the full Spring ApplicationContext to verify module structure. Depending on module configuration and library version, `verify()` checks key architectural constraints such as dependency cycles, access to unexposed APIs, and `allowedDependencies`.

Try these deliberate changes:

1. **Valid case:** `inventory` imports `order.queries.OrderQueries`. The interface is in a marked package, and `inventory` permits `order::queries`.
2. **Failure due to unexposed package:** temporarily remove `@NamedInterface("queries")` while keeping the import in `inventory`. The `queries` subpackage reverts to being internal to the closed module, so the dependency becomes invalid.
3. **Failure due to consumption permissions:** keep `@NamedInterface("queries")` but set `allowedDependencies = "order::events"` on `inventory`. `OrderQueries` is still exposed, yet `inventory` is not permitted to use that group.
4. **Failure due to touching internals:** import `order.internal.OrderRepository` from `inventory`, assuming the type is declared `public` so Java compiles. The architecture test must block direct dependencies on implementation details.
5. **Restore valid state:** restore the annotation and dependency permission to `queries`, remove the internal import, and re-run the test.

The failures above are **expected practice outcomes**, not results executed against a specific repository. If Java rejects importing a package-private class in step 4, that is only a language-level access error; use a `public` mock type to verify the module rule properly.

### Failures that architecture tests cannot replace

`ApplicationModules.verify()` detects issues in **dependency structure**, but cannot confirm that every feature of `OrderQueries` works properly. Combine it with:

| Test type | Question to answer |
| --- | --- |
| `ApplicationModules.verify()` | Does `inventory` depend strictly on exposed APIs? Are there cycles or invalid internal accesses? |
| `@ApplicationModuleTest` | Do Spring beans within the module scope wire and interact properly? |
| Event tests | Is `OrderConfirmed` published, received, and processed as expected? |
| Repository/database tests | Do queries and mapping to `OrderSnapshot` preserve data, transactions, and constraints? |
| Integration tests | Do ordering, allocation, and shipping flows coordinate properly in a realistic environment? |

When `ApplicationModules.verify()` runs in CI suites (e.g., `./gradlew test` with Gradle, `mvn test` with Maven), an accidental deletion of `@NamedInterface` or an import into an internal package fails the architecture test. The quality gate should treat failed tests as a merge blocker while also running appropriate behavioral tests to prevent regressions.

## 6. Common mistakes when marking packages

### Confusing Java `public` with an exposed API

```java
// order/internal/OrderRepository.java
package com.acme.shop.order.internal;

public interface OrderRepository { /* ... */ }
```

The `public` keyword only grants access under Java rules. It does **not** turn `order.internal` into a module API. If `inventory` imports this type, the architecture test will detect a boundary violation for the closed module even if compilation succeeds.

### Placing `package-info.java` in the wrong location

Suppose the file is located at `order/queries/package-info.java` yet declares:

```java
@org.springframework.modulith.NamedInterface("queries")
package com.acme.shop.order;
```

Then the annotation targets the **root package `order`**, not `order.queries`, which can cause incorrect declarations or confusion. Match both the file location and package declaration to the exact package you intend to expose, and verify the module model with tests. Never substitute a folder name for the actual `package ...;` statement.

### Marking an overly broad package

If you put all DTOs, repositories, service implementations, and entities into `order.api` and annotate it with `@NamedInterface("api")`, other modules easily couple to unstable details. Keep exposed packages **small and business-focused**; place only necessary contracts and data types inside them. Keep implementations in `internal`.

### Marking correctly but mistyping the name in `allowedDependencies`

```java
// Provider side: @NamedInterface("queries")
// Consumer side: allowedDependencies = "order::query" // WRONG NAME
```

`queries` and `query` are two different strings. The full name `order::queries` must match the interface actually exposed by `order`. When renaming, audit all consuming modules and re-run architectural verification.

### Leaking internal types through API signatures

```java
// Design example to avoid
package com.acme.shop.order.queries;

import com.acme.shop.order.internal.OrderEntity;

public interface OrderQueries {
    OrderEntity findById(String id);
}
```

Even though `OrderQueries` sits in a marked package, returning `OrderEntity` pulls consumers toward internal persistence types. Return an `OrderSnapshot` or a public DTO containing just the data they need. For asynchronous communication, expose a stable event type instead of a JPA entity.

### Treating the annotation as a runtime blocker

`@NamedInterface` does not block reflection, install security barriers, or replace the Java Platform Module System. It declares architecture so Spring Modulith tools **verify it from code**. Therefore, sustainable boundary protection requires running architecture tests regularly in CI.

## 7. Complete practice workflow

Goal: the `inventory` module is allowed to query order status; the `shipping` module is allowed to handle confirmation events; neither may directly import `order.internal`.

1. **Create the contract package:** `com.acme.shop.order.queries`, containing `OrderQueries` and `OrderSnapshot`. Shared types must have appropriate Java visibility and not depend on implementations.
2. **Mark the package:** create `order/queries/package-info.java`, declare `@NamedInterface("queries")` with JavaDoc stating purpose, exposed types, and boundaries.
3. **Keep implementations internal:** create or use an adapter in `order.internal` implementing `OrderQueries`; all repository access stays on `order`'s side.
4. **Restrict the calling module:** in `inventory/package-info.java`, set `@ApplicationModule(allowedDependencies = "order::queries")` and only import `order.queries.*` when needed.
5. **Expose a separate event API:** if `shipping` needs to receive `OrderConfirmed`, create `order/events/package-info.java` with `@NamedInterface("events")` and `allowedDependencies = "order::events"` on `shipping`.
6. **Write the architecture test:** use `ApplicationModules.of(ShopApplication.class).verify()`; verify the valid state, then introduce the violations in section 5 to observe the test blocking them.
7. **Test behavior:** add `@ApplicationModuleTest` or suitable tests to verify `OrderQueries`; test events and databases to ensure the API behaves as described.
8. **Integrate into CI:** run all relevant tests in the quality gate; require both boundary verification and behavioral checks to pass before accepting changes.

### Self-assessment questions

**1. Why is a `public` class in `order.internal` insufficient for `inventory` to use validly?** Because Java access rules differ from Spring Modulith's exposed API rules; closed modules treat unexposed subpackages as internal.

**2. Where should `@NamedInterface("queries")` be placed to expose `order.queries`?** In the `package-info.java` of the exact `com.acme.shop.order.queries` package, paired with the matching `package` declaration.

**3. Does declaring `allowedDependencies = "order::queries"` automatically open `order.internal`?** No. It only scopes the relationship to the `queries` named interface exposed by `order`.

**4. Does a passing `verify()` prove the repository queries accurately?** No. `verify()` checks structure; repositories and data require dedicated unit/integration tests.

## 8. Conclusion

To **expose a package publicly to other modules**, deliberately publish a subpackage of a closed module using `@NamedInterface("name")` in `package-info.java`; place only the contract types that genuinely need sharing inside that package; keep implementation and persistence classes internal to the module. Consuming modules reference the exact interface via `module::name` in `allowedDependencies`. Finally, run `ApplicationModules.verify()` and behavioral tests in CI to catch invalid dependencies and regressions.

### References

- [Spring Modulith Reference — Fundamentals: Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
