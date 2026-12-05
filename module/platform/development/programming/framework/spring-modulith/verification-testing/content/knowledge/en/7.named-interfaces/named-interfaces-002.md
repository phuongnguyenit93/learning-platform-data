# Naming and describing named interfaces

A **named interface** in Spring Modulith is a portion of an application module's API assigned a **logical name** so other modules can reference it explicitly. Good naming helps readers immediately recognize **what capability a module provides**; good descriptions help them know **which types are permitted, what they are for, and which contracts must be followed**. In the **SPRING_MODULITH_VERIFICATION_TESTING** track, this is a necessary step to turn module design into dependency rules verifiable by `ApplicationModules` and CI.

A named interface's name is not the name of a specific Java `interface`, not a REST path, and not a runtime security mechanism. It is an **identifier for a group of public types** within the Spring Modulith architectural model.

## 1. Three naming layers to distinguish

Suppose an application has modules `order` and `inventory`. `inventory` needs to look up orders without knowing how `order` stores data. We name this lookup API part `queries`:

```java
// src/main/java/com/acme/shop/order/api/queries/package-info.java
@org.springframework.modulith.NamedInterface("queries")
package com.acme.shop.order.api.queries;
```

Then the following three names play different roles:

| Element | Example | Meaning |
| --- | --- | --- |
| **Application module name** | `order` | Owner of the API, usually derived from the module package by default |
| **Named interface name** | `queries` | Contract group explicitly exposed by the `order` module |
| **Full name in dependency constraints** | `order::queries` | Target allowed by a consuming module in `allowedDependencies` |

The package `com.acme.shop.order.api.queries` is the **location of the Java code**. The string `queries` is the **architectural name** recorded in `@NamedInterface`. Placing `@NamedInterface("queries")` on the package puts eligible public types in that package into the named interface. Naming a package `queries` by itself does **not** declare a named interface; the annotation expresses the intent to expose the API.

The package name and the named interface name **can differ**—for example, the package `order.publicapi.readmodel` can still expose `@NamedInterface("queries")`. However, unless there is a special reason, keeping them closely aligned makes the codebase easier to discover.

> **Distinction:** the root package of an application module forms its **default API** (unnamed interface). Named interfaces allow exposing additional APIs in selected subpackages rather than moving all shared code up to the root package.

## 2. Choose names based on capability and contract semantics

A good name should answer the question: *"If another module is allowed to depend on this interface, what kind of work will it be able to do?"*

### Practical criteria

1. **Express a single clear purpose.** `queries` indicates read operations; `events` indicates event types for other modules to observe; `reservations` indicates stock reservation contracts.
2. **Short yet distinguishable.** Prefer one or two domain-meaningful words; avoid long names like `allPublicTypesUsedByOtherModules`.
3. **Stable over time.** The name appears in dependency configurations of consuming modules; renaming it can cause architectural verification tests to fail.
4. **System-wide consistency.** Similar kinds of contracts should use similar naming across modules; do not let `events`, `messages`, and `signals` mean the same thing without deliberate intent.
5. **Do not promise broader scope than reality.** `everything`, `shared`, `commons`, or `api` are often too generic and easily become dumping grounds for arbitrary types.
6. **Readable in dependency syntax.** `order::queries` conveys the relationship more clearly than `order::v2x` or `order::misc`.

These are **recommended design conventions**, not a list of keywords enforced by Spring Modulith. In Java projects, lowercase ASCII names such as `queries`, `events`, and `reporting` are typically convenient for aligning package names, annotations, and `allowedDependencies`.

| Communication need | Names to consider | Misleading names | Why? |
| --- | --- | --- | --- |
| Other modules look up order status | `queries`, `orderQueries` | `utils` | Clearly states a read-data contract instead of a vague bag of utilities |
| Other modules subscribe to react to events | `events` | `internalEvents` | Intentionally exposes events; `internal` contradicts an API role |
| Other modules reserve inventory | `reservations` | `service` | Expresses a business capability, not merely a technical artifact kind |
| Other modules call a defined integration port | `integration`, `partners` | `all` | Clearly bounds the audience and purpose of the contract |

There is no single naming scheme that fits every project. For instance, `events` may fit if all events are exposed to internal modules; if events target partners with their own stability policy, a more specific name like `partnerEvents` may convey the boundary better.

## 3. Describing a named interface: document the contract, not just the name

The `@NamedInterface("queries")` annotation marks the **name and members of the API**. It does not replace behavioral documentation. To let others know whether an interface serves their needs, document the following aspects:

| Item to describe | Question to answer | Example for `order::queries` |
| --- | --- | --- |
| **Purpose** | What business capability is provided? | Looking up order status and minimal order details |
| **Consumers** | Which modules have a valid reason to depend on it? | `inventory`, `shipping` |
| **Exposed types** | Which interfaces, records, and events form the API? | `OrderQueries`, `OrderView` |
| **Inputs/outputs** | What are the identifiers, DTOs, and validity conditions? | Lookup by `orderId`; returns `Optional<OrderView>` |
| **Behavioral semantics** | Read-only or side-effecting? | Does not modify order state |
| **Errors and edge cases** | How are not-found or integration errors handled? | Returns `Optional.empty()` when not found |
| **Guarantees/consistency** | Are immediate consistency, idempotency, or event ordering required? | State consistency limits explicitly if applicable |
| **Scope limits** | What must not be used or exposed? | Do not expose repositories, JPA entities, or payment internals |
| **Owner and changes** | Who approves contract changes? | `order` module maintainers; CI checks dependencies |

It is not necessary to copy the entire table into every file. For a small API, **JavaDoc on `package-info.java`** stating purpose and limits, combined with **JavaDoc on public types** specifying each operation, is a practical structure.

### Example description directly on the package

```java
/**
 * Order query API for internal modules such as inventory and shipping.
 *
 * <p>Exposes only the information needed to check business conditions.
 * Does not expose JPA entities, repositories, detailed payment state,
 * or order mutation operations.
 *
 * <p>Public contract consists of OrderQueries and OrderView.
 */
@org.springframework.modulith.NamedInterface("queries")
package com.acme.shop.order.api.queries;
```

In the same package, place the two public types:

```java
// OrderView.java
package com.acme.shop.order.api.queries;

/** Minimal read model that other modules are allowed to know about an order. */
public record OrderView(String orderId, String status) {}
```

```java
// OrderQueries.java
package com.acme.shop.order.api.queries;

import java.util.Optional;

/** Read-only order contract that performs no data mutation operations. */
public interface OrderQueries {

    /**
     * Find an order by its identifier.
     *
     * @param orderId order identifier, must not be blank
     * @return order details if present; otherwise Optional.empty()
     */
    Optional<OrderView> findById(String orderId);
}
```

`OrderView` is placed in **the same exposed API** because it appears in the public signature of `OrderQueries`. If `findById()` were declared to return `order.internal.OrderEntity`, consuming modules would have to know about an internal type; the contract would leak and could violate architectural boundaries.

Describing an operation as "read-only" is a **behavioral commitment that must be tested**: `@NamedInterface` and `ApplicationModules.verify()` only inspect dependency structure and do not guarantee that the implementation does not update the database.

## 4. A module can expose multiple named interfaces

The same `order` module can offer two different consumer groups two separate API surfaces: synchronous queries and events. Separate names and descriptions by **consumption purpose**:

```text
com.acme.shop
├── ShopApplication.java
├── order/
│   ├── api/
│   │   ├── queries/
│   │   │   ├── package-info.java    ← @NamedInterface("queries")
│   │   │   ├── OrderQueries.java
│   │   │   └── OrderView.java
│   │   └── events/
│   │       ├── package-info.java    ← @NamedInterface("events")
│   │       └── OrderConfirmed.java
│   └── internal/
│       ├── OrderQueryAdapter.java
│       └── OrderRepository.java
└── inventory/
    ├── package-info.java
    └── InventoryReservationService.java
```

In `order/api/events/package-info.java`:

```java
/**
 * Business events confirmed and published by order so that
 * other modules can react independently.
 *
 * <p>Payloads contain only the public data needed by consumers.
 * Events represent facts that occurred, not callbacks into order.
 */
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.api.events;
```

The event type belonging to the named interface:

```java
// OrderConfirmed.java
package com.acme.shop.order.api.events;

import java.time.Instant;

/** Notification that an order has transitioned to confirmed status. */
public record OrderConfirmed(String orderId, Instant occurredAt) {}
```

Two named interfaces have **distinct names**, exposed by **the same owner**:

| Interface | Used for | What it should not contain |
| --- | --- | --- |
| `order::queries` | Querying state, obtaining controlled read data | Persistence entities, mutation operations, SQL queries |
| `order::events` | Publishing domain events for listeners in other modules | Spring repositories, adapters, internal update commands |

`OrderQueryAdapter` and `OrderRepository` remain in `order.internal`. They may implement the API or publish events, but **are not part of the exposed interface**.

### When to split and when to combine?

Split into two named interfaces when consumer groups, change cadences, or dependency policies differ. For example, `shipping` only cares about `order::events`, whereas `inventory` also needs `order::queries`. Combine when types always evolve together and are consumed as one cohesive contract; over-splitting makes configuration hard to track.

Do not mechanically create `read`, `write`, and `events` names for every module. Base them on **business boundaries that have real consumers**.

## 5. Testing names with an actual dependency rule

Good names should be informative when reading a dependency declaration. The `inventory` module needs both APIs from `order`:

```java
// src/main/java/com/acme/shop/inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "order::queries",
        "order::events"
    }
)
package com.acme.shop.inventory;
```

This states: *inventory may only know about the query and event APIs that order exposes*. It does **not** automatically grant access to all public classes in `order`, and does not permit using `order.internal.OrderRepository`.

```mermaid
flowchart LR
    subgraph I["inventory (consuming module)"]
        S["InventoryReservationService"]
    end
    subgraph O["order (providing module)"]
        Q["queries: OrderQueries, OrderView"]
        E["events: OrderConfirmed"]
        N["internal: OrderRepository, adapters"]
    end
    S -->|"order::queries"| Q
    S -->|"order::events"| E
    S -. "not exposed" .-> N
```

Part of code review is reading `allowedDependencies` and asking: "Just by looking at the names `order::queries` and `order::events`, do we understand why `inventory` needs them?" If the answer is no, consider renaming or splitting the contract.

### Distinguishing architectural constraints from written documentation

- `@NamedInterface("queries")` tells Spring Modulith **which types belong to which named interface**.
- `@ApplicationModule(allowedDependencies = "order::queries")` tells Spring Modulith **which interface the consuming module is allowed to reference**.
- JavaDoc and design docs tell **humans** the **meaning and commitments** of the interface.
- Unit/integration tests confirm **the implementation fulfills those commitments**.

Good descriptions do not replace annotations. Conversely, valid annotations alone are not enough for consumers to guess data policies, consistency, or business error handling.

## 6. What problems does poor naming cause?

| Situation | Consequence | Fix |
| --- | --- | --- |
| `@NamedInterface("api")` covers many unrelated capabilities | Unclear which module needs which part; changing one part has wide impact | Split parts with distinct consumers, e.g., `queries` and `events` |
| `@NamedInterface("helpers")` contains entities or repositories | Other modules start depending on implementation details | Design DTOs/domain contracts, move internal classes back to `internal` |
| Package named `queries` without `@NamedInterface` | Subpackage in a closed module is not yet an exposed API | Place the annotation on the corresponding `package-info.java` |
| Annotation named `query`, while `allowedDependencies` writes `order::queries` | Named interface reference does not match | Align the exact string name on both sides |
| Renaming `queries` to `readApi` without updating consumers | Old architectural rules no longer point to an exposed name | Search for `order::queries` references, update carefully, and run architecture tests |
| Returning `OrderEntity` in an exposed API | Leaks internal types and couples other modules to persistence | Expose `OrderView` or an appropriate data type inside the API |
| Named `events` while contents are mostly order-mutation commands | Name and semantics clash; consumers misuse it | Redesign the contract or split into more accurate interfaces |

A useful principle: **do not fix dependency errors by widening the API endlessly**. If another module only needs to read order status, provide an appropriate read contract; do not turn all of `order.internal` into an API.

## 7. Verifying names and boundaries with `ApplicationModules`

Suppose the startup class `com.acme.shop.ShopApplication` is annotated with `@SpringBootApplication`. Create a JUnit test:

```java
// src/test/java/com/acme/shop/ModulithArchitectureTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void moduleDependenciesFollowPublishedInterfaces() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This verification can detect closed-module boundary violations, `allowedDependencies` violations, and dependency cycles. Below are scenarios to check `inventory`'s current rules:

| Reference from `inventory` to `order` | Expected result | Explanation |
| --- | --- | --- |
| `order.api.queries.OrderQueries` | Valid | Exposed via `order::queries` and listed in the allowlist |
| `order.api.events.OrderConfirmed` | Valid | Exposed via `order::events` and listed in the allowlist |
| `order.internal.OrderRepository` | Violation | Internal type, not exposed |
| Default API in `order`'s root package | Violation if not additionally allowed | Allowlist permits only the two named interfaces |
| `order::newApi` only mentioned in `allowedDependencies` | Does not create an API automatically | Must have a matching named interface exposed by `order` |

The rows above represent **design verification expectations**, not actual test execution output in this lesson. When intentionally creating failure cases, remember to keep the Java type language-accessible (e.g., `public`) so you see the **architectural** error rather than stopping at a compile error.

Place the `verify()` test in the suite executed by CI, such as `./gradlew test` or the corresponding Maven test command. When renaming a named interface, run tests before and after the change to locate places still depending on the old name. Then use `@ApplicationModuleTest`, event tests, and database/integration tests to verify behavior of the exposed contracts; they complement structural verification.

## 8. Managing the lifecycle of names and descriptions

The name `order::queries` is part of the **architectural contract**. Every consuming module may write this exact name in `allowedDependencies`, so renaming should be treated as a change affecting API consumers.

A safe change workflow:

1. **Clarify the need:** did the interface genuinely change meaning, or only its naming? If documentation is simply unclear, prefer updating JavaDoc.
2. **List consuming modules:** search for references to the old full name (e.g., `order::queries`) and imports of the API types.
3. **Design the new contract:** clarify public types, return data, and usage policies; avoid leaking `internal` types.
4. **Update in sync:** update `@NamedInterface` declarations, `allowedDependencies`, consumer code, examples, and documentation when genuinely changing names or structure.
5. **Run the quality gate:** run architecture tests, module tests, event tests, and relevant integration tests; require all checks to pass before merging.
6. **Communicate the meaning:** clearly state the new name, reason for the change, contract differences, and who maintains it.

Keep names relatively stable, yet **do not sacrifice boundaries just to preserve an overly broad interface**. If `queries` gradually takes on command creation as well, re-evaluate responsibilities and split when consumers need distinct boundaries.

## 9. Practice exercise: designing `order`'s API catalog

Suppose an application has three modules: `order`, `inventory`, and `shipping` with these needs:

- `inventory` needs to check whether an order has been confirmed.
- `shipping` only needs to react when an order is confirmed.
- Neither module is allowed to access `order`'s repositories or persistence entities.

Carry out the following on your own:

1. **Name two named interfaces** and explain why `queries` and `events` suit the two interaction styles. If you choose other names, justify their clarity and consistency.
2. **Write JavaDoc for both `package-info.java` files** covering purpose, intended consumers, public types, and what must not be exposed.
3. **Design the contracts:** `OrderQueries.findById(String)` returns `Optional<OrderView>`; `OrderConfirmed` contains `orderId` and timestamp.
4. **Declare constraints:** `inventory` may use `order::queries`; `shipping` may use `order::events`. Only allow additional interfaces when justified.
5. **Run architecture tests:** verify the valid state; then try importing `OrderRepository` from a consuming module to prove the boundary is enforced.
6. **Controlled rename:** suppose `queries` changes to `orderQueries`; list all places needing updates beforehand and the tests to run afterwards.

**Completion criteria:** Code readers can look at `order::queries` or `order::events` and understand the exposed capability; JavaDoc describes behavior and boundaries; architecture tests reject dependencies on internals; behavioral tests confirm the contracts work as expected.

## 10. Takeaways

**Name** a named interface to identify a clear business capability that reads naturally in the form `module::interface`. **Describe** it as a contract with purpose, consumers, public types, inputs/outputs, boundaries, and change rules. **Verify** it with `@NamedInterface`, `allowedDependencies`, and `ApplicationModules.verify()`; use module, event, and integration tests to ensure descriptions match real behavior.

### References

- [Spring Modulith Reference — Fundamentals, Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
