# How Does ApplicationModule Represent a Package Region?

In a Spring Boot application, **packages** are commonly used to group source code, yet a package name on its own does not fully express where business boundaries lie. Spring Modulith builds an **application module** model based on the package structure and represents each module with an `ApplicationModule` object. This object helps answer three key questions: **where does the module live, which classes does it own, and which parts are allowed to be used from outside?**

This lesson belongs to the **Module Model** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. Correctly reading an `ApplicationModule` is the foundation for verifying architectural boundaries with `ApplicationModules.verify()`, understanding the scope of `@ApplicationModuleTest`, and bringing invalid dependency checks into CI quality gates. Subsequent hands-on lessons on event, database, and integration testing rely on an accurately identified module model.

## 1. Distinguishing a Java Package and an ApplicationModule

A Java package is a namespace: it organizes code and governs `public`, `protected`, package-private, and `private` visibility according to Java rules. An **application module** is an architectural boundary that Spring Modulith infers or is configured to recognize.

| Concept | Represents | Example |
| --- | --- | --- |
| Java package | A namespace that may contain classes or sub-packages | `com.acme.ticketing.booking.internal` |
| Module package region | The base package of a capability along with the sub-packages within its scope | `com.acme.ticketing.booking` and its sub-packages |
| `ApplicationModule` | The model of **one** module: identity, base package, types, API, and dependencies | The `booking` module |
| `ApplicationModules` | The collection of the application's `ApplicationModule` instances | `booking`, `seat`, `notification` |

Therefore, **an `ApplicationModule` should not be understood as a single Java package**. The model typically spans **an entire package tree** starting at the module's base package. Regular sub-packages contribute to the same business unit.

This model is independent of whether the project is split into multiple Maven/Gradle modules. A monolithic Spring Boot application can still contain multiple application modules with clear boundaries.

## 2. Example: Three Package Regions in a Ticketing Application

Suppose a ticketing application has its main Spring Boot class in `com.acme.ticketing`:

```text
src/main/java/
└── com/acme/ticketing/
    ├── TicketingApplication.java
    ├── booking/
    │   ├── BookingFacade.java
    │   ├── BookingId.java
    │   └── internal/
    │       ├── DefaultBookingFacade.java
    │       ├── Booking.java
    │       └── persistence/
    │           └── BookingRepository.java
    ├── seat/
    │   ├── SeatAvailability.java
    │   ├── SeatId.java
    │   ├── events/
    │   │   └── SeatReserved.java
    │   └── internal/
    │       └── SeatReservationService.java
    └── notification/
        ├── NotificationOperations.java
        └── internal/
            └── EmailNotificationSender.java
```

Root class:

```java
package com.acme.ticketing;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class TicketingApplication {
}
```

Under the default module detection strategy, **each direct sub-package** under the application package is an application module:

| Package | Independent Module by Default? | Explanation |
| --- | --- | --- |
| `com.acme.ticketing.booking` | Yes: `booking` | Direct sub-package of the application package |
| `com.acme.ticketing.seat` | Yes: `seat` | Direct sub-package |
| `com.acme.ticketing.notification` | Yes: `notification` | Direct sub-package |
| `com.acme.ticketing.booking.internal` | No | Belongs to the `booking` package region |
| `com.acme.ticketing.booking.internal.persistence` | No | Still belongs to `booking` despite being one level deeper |
| `com.acme.ticketing.seat.events` | No | Belongs to `seat`; can be declared as a *named interface* |

Thus, the default model has **three** `ApplicationModule` instances, rather than one module per line in the directory tree.

```mermaid
flowchart TB
    APP["Application package<br/>com.acme.ticketing"]
    APP --> B["ApplicationModule: booking<br/>com.acme.ticketing.booking"]
    APP --> S["ApplicationModule: seat<br/>com.acme.ticketing.seat"]
    APP --> N["ApplicationModule: notification<br/>com.acme.ticketing.notification"]
    B --> BI["booking.internal<br/>booking.internal.persistence"]
    S --> SI["seat.internal<br/>seat.events"]
    N --> NI["notification.internal"]
```

The arrows from a module to sub-packages in the diagram represent **containment relationships**, not dependencies between modules. Dependencies are evaluated separately when a type in one module references a type in another module.

### Rule for Determining Ownership Scope

With default configuration, every type in `com.acme.ticketing.booking` **or one of its sub-packages** is considered to lie within the source region managed by the `booking` module:

```text
com.acme.ticketing.booking.BookingFacade             -> booking
com.acme.ticketing.booking.BookingId                 -> booking
com.acme.ticketing.booking.internal.Booking          -> booking
com.acme.ticketing.booking.internal.persistence.*    -> booking

com.acme.ticketing.seat.SeatAvailability             -> seat
com.acme.ticketing.seat.internal.SeatReservationService -> seat
```

Recognition is based on the **package of the Java type**, not on class name prefixes or Spring stereotypes. A `record`, JPA entity, interface, or utility class in a package region is still part of that region even if it is not registered as a Spring bean itself.

The word "ownership" in this context means **architectural ownership**, not operating-system file ownership. Spring Modulith analyzes the model and detects violations; it does not automatically move source files to another package.

## 3. A Module Has a Base Package and Internal Packages

For the `booking` module, `com.acme.ticketing.booking` acts as the **base package**. This region can be divided into:

1. **Base package:** where types intended to be exposed for other modules to call are placed.
2. **Sub-packages:** where internal implementation is organized, such as domain, application services, repositories, and adapters.
3. **Named interface (if declared):** the API portion intentionally exposed from one or more sub-packages.

For example, the `booking` module has a public API:

```java
// com/acme/ticketing/booking/BookingFacade.java
package com.acme.ticketing.booking;

public interface BookingFacade {
    BookingId createBooking(String customerId, String seatCode);
}
```

And the result type is also in the API:

```java
// com/acme/ticketing/booking/BookingId.java
package com.acme.ticketing.booking;

import java.util.UUID;

public record BookingId(UUID value) {
}
```

The business implementation can reside in `booking.internal`:

```java
// com/acme/ticketing/booking/internal/DefaultBookingFacade.java
package com.acme.ticketing.booking.internal;

import com.acme.ticketing.booking.BookingFacade;
import com.acme.ticketing.booking.BookingId;
import com.acme.ticketing.seat.SeatAvailability;
import org.springframework.stereotype.Service;
import java.util.UUID;

@Service
class DefaultBookingFacade implements BookingFacade {

    private final SeatAvailability seats;

    DefaultBookingFacade(SeatAvailability seats) {
        this.seats = seats;
    }

    @Override
    public BookingId createBooking(String customerId, String seatCode) {
        if (!seats.isAvailable(seatCode)) {
            throw new IllegalStateException("Seat is unavailable");
        }

        // Module model demo; saving the booking and reserving the seat are not implemented.
        return new BookingId(UUID.randomUUID());
    }
}
```

The interface that `booking` needs belongs to the base package of the `seat` module:

```java
// com/acme/ticketing/seat/SeatAvailability.java
package com.acme.ticketing.seat;

public interface SeatAvailability {
    boolean isAvailable(String seatCode);
}
```

In this example, `DefaultBookingFacade` belongs to **the `booking` module** but uses `SeatAvailability` from **the `seat` module**. The model records a dependency from `booking` to `seat`.

### Public in Java Is Not Necessarily a Module API

This is the easiest point to confuse:

| Java Type Location | Type Declared `public`? | Default Exposed API of the Module? |
| --- | --- | --- |
| `booking.BookingFacade` | Yes | Yes |
| `booking.BookingId` | Yes | Yes |
| `booking.internal.Booking` | Yes or no | No |
| `booking.internal.persistence.BookingRepository` | Yes or no | No |
| `seat.events.SeatReserved` | Yes | Not yet, unless a named interface is declared |

**Java access modifiers** determine whether the compiler allows access. **Spring Modulith** adds a boundary rule at the application module level: a type, even if `public`, in an internal package cannot be directly depended upon by another module under the default closed module model.

For instance, changing `BookingRepository` to `public` so the `notification` module can import it directly may let Java compile, but it will be flagged as intruding into `booking`'s internals during architectural verification.

## 4. What Information Does an ApplicationModule Store?

`ApplicationModule` is an **architectural descriptor object** created by Spring Modulith from source code. You do not need to add `@ApplicationModule` to every business class for it to "join" a module.

Conceptually, the model of `booking` contains the following groups of information:

| Information Group | Example for `booking` | Value During Verification |
| --- | --- | --- |
| Module identity | `booking`, optional display name | Identifies the module in reports and dependency rules |
| Base package | `com.acme.ticketing.booking` | Defines the ownership region |
| Types in the module | `BookingFacade`, `BookingId`, `DefaultBookingFacade`, `BookingRepository` | Distinguishes internal code from other modules' code |
| Exposed API | `public` types in the base package and valid named interfaces | Checks cross-module references |
| Sub-packages | `internal`, `internal.persistence` | Partitions internal implementation |
| Outgoing dependencies | `booking → seat` | Checks cycles, boundaries, and allowed list |
| Declared metadata | Display name, `allowedDependencies`, module type | Applies additional design rules |

An `ApplicationModule` is not a Spring bean and not a dedicated runtime container for the module. Nor is it equivalent to a `@Configuration` package. Spring Modulith uses this model to analyze architecture before or alongside running the appropriate tests.

### Reading One Module from ApplicationModules

Add `spring-modulith-core` to the project via Spring Modulith's dependency management matching your Spring Boot version. You can then build and query the model:

```java
package com.acme.ticketing;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

public class InspectBookingModule {

    public static void main(String[] args) {
        ApplicationModules modules =
                ApplicationModules.of(TicketingApplication.class);

        ApplicationModule booking = modules.getModuleByName("booking")
                .orElseThrow(() -> new IllegalStateException(
                        "Application module booking not detected"
                ));

        System.out.println(booking);
        modules.forEach(System.out::println);
    }
}
```

`ApplicationModules.of(TicketingApplication.class)` takes the application class's package as the starting point under default detection. `getModuleByName("booking")` looks up a **logical module**, while `forEach(...)` lets you inspect the entire model. You do not need to call `SpringApplication.run(...)` just to build and inspect the module model.

If the output does not include `booking` as expected, check the actual package of `TicketingApplication`, where the code is placed, and the module detection strategy before looking for issues in Spring bean scanning.

## 5. Declaring Metadata for a Package Region with package-info.java

For modules discovered by default, `package-info.java` and the `@ApplicationModule` annotation are **not required** for the module to exist. When you need to clarify its meaning or restrict dependencies, you can use them:

```java
// com/acme/ticketing/booking/package-info.java
@org.springframework.modulith.ApplicationModule(
        displayName = "Booking Management",
        allowedDependencies = "seat"
)
package com.acme.ticketing.booking;
```

This declaration attaches metadata to **the base package of the `booking` module**:

- `displayName` sets a human-readable display name in documentation/output; the default logical identity remains `booking`.
- `allowedDependencies = "seat"` allows `booking` to depend on `seat`'s exposed API; if `booking` references another unlisted module, verification will detect it.
- The allowed list does **not** automatically expose types in `seat.internal`.

If `booking` needs to use `notification`'s API as well, the design must be reviewed before declaring the additional valid dependency. Do not open permissions arbitrarily just to make a test pass.

### When a Sub-package Is an API: Named Interface

Suppose `seat` has a domain event `SeatReserved` located in `com.acme.ticketing.seat.events`:

```java
// com/acme/ticketing/seat/events/SeatReserved.java
package com.acme.ticketing.seat.events;

public record SeatReserved(String seatCode, String bookingId) {
}
```

Because `events` is a sub-package, `SeatReserved` is **not implicitly** an API that other modules may depend on. To intentionally expose this interface, add:

```java
// com/acme/ticketing/seat/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.ticketing.seat.events;
```

Then `seat :: events` is the reference name for the `events` named interface of the `seat` module. The `booking` module can explicitly declare both the base package API and the event interface:

```java
// com/acme/ticketing/booking/package-info.java
@org.springframework.modulith.ApplicationModule(
        displayName = "Booking Management",
        allowedDependencies = {"seat", "seat :: events"}
)
package com.acme.ticketing.booking;
```

Key point: **the named interface still belongs to the `seat` application module**. It only marks **an exposed API part of that module**, rather than turning `seat.events` into an independent application module.

### A Package Named `api` Has No Magic

If a project organizes code as:

```text
com.acme.ticketing.booking
├── api/BookingFacade.java
└── internal/DefaultBookingFacade.java
```

then the name `api` alone does **not** make `booking.api` an exposed API under default rules. You must place public contracts in the base package `booking`, or declare `booking.api` with `@NamedInterface`.

This distinction keeps the model independent of arbitrary developer folder naming and avoids accidentally exposing implementation classes.

## 6. How Do Package Regions Determine Dependency Edges?

Suppose there are the following references:

```text
booking.internal.DefaultBookingFacade
    -> booking.BookingFacade
    -> booking.BookingId
    -> seat.SeatAvailability

notification.internal.EmailNotificationSender
    -> booking.BookingFacade
```

To understand the graph, first assign **each type to its owning module**, then ignore edges that only connect types within the same module:

| Reference | Source Module | Target Module | Result in Module Graph |
| --- | --- | --- | --- |
| `DefaultBookingFacade → BookingFacade` | `booking` | `booking` | Internal; does not create an inter-module edge |
| `DefaultBookingFacade → BookingId` | `booking` | `booking` | Internal; does not create an inter-module edge |
| `DefaultBookingFacade → SeatAvailability` | `booking` | `seat` | `booking → seat` |
| `EmailNotificationSender → BookingFacade` | `notification` | `booking` | `notification → booking` |

```mermaid
flowchart LR
    N["notification"]
    B["booking"]
    S["seat"]
    N -->|"BookingFacade"| B
    B -->|"SeatAvailability"| S
```

Assigning types to package regions explains why a class deep inside `booking.internal.persistence` is still considered "inside `booking`". Package depth does not change module ownership, provided there is no different detection configuration or nested module boundary declared.

### Violation Example: Using Another Module's Internal Class

The following snippet illustrates an architectural error, assuming `SeatReservationService` is declared `public` so Java allows importing it:

```java
package com.acme.ticketing.booking.internal;

import com.acme.ticketing.seat.internal.SeatReservationService;

// INTENTIONALLY ARCHITECTURALLY INCORRECT EXAMPLE
class DirectSeatReservation {
    private final SeatReservationService reservationService;

    DirectSeatReservation(SeatReservationService reservationService) {
        this.reservationService = reservationService;
    }
}
```

The target type belongs to **`seat`'s internal package region**. Even though Java can compile it, default module boundary rules do not allow `booking` to use it directly. The solution is to expose the required operation in `seat`'s valid API or an intentional named interface.

## 7. When Does the "One Sub-package Is One Module" Rule Change?

Spring Modulith supports detection and modeling variants. You should distinguish the **default mechanism** from what has been customized in a real project:

| Scenario | Consequence When Reading Package Regions |
| --- | --- |
| Default detection | Direct sub-packages under the application package are typically peer modules |
| `explicitly-annotated` strategy | Only packages matching the explicit declaration rule are detected as modules; do not assume every sub-package appears |
| Custom detection strategy | Boundaries may differ from the default structure; check the configuration chosen by the application |
| Nested application module | A sub-package region can become a nested module boundary if appropriately configured; not every sub-package is automatically a module |
| Named interface | Exposes part of the API in a sub-package while still belonging to the same module |
| Open application module | Intentionally relaxes internal encapsulation constraints; consider its impact on boundary protection |

Therefore, when exploring an unfamiliar codebase, **do not infer purely from the directory tree**. Build the actual `ApplicationModules` model and inspect which `ApplicationModule` instances are detected.

## 8. Verifying the Model with JUnit

The first test can verify that key modules are recognized:

```java
package com.acme.ticketing;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ModuleModelTest {

    @Test
    void recognizesExpectedPackageRegions() {
        ApplicationModules modules =
                ApplicationModules.of(TicketingApplication.class);

        assertTrue(modules.getModuleByName("booking").isPresent());
        assertTrue(modules.getModuleByName("seat").isPresent());
        assertTrue(modules.getModuleByName("notification").isPresent());
    }

    @Test
    void respectsArchitecturalBoundaries() {
        ApplicationModules.of(TicketingApplication.class).verify();
    }
}
```

The two checks answer two different questions:

- `getModuleByName(...)`: has the model detected **the expected package regions**?
- `verify()`: do dependencies between the detected regions comply with architectural rules?

Under Spring Modulith's default verification configuration, `verify()` checks violation groups such as cyclic dependencies between modules, access to internal types, and `allowedDependencies` constraints. It fails the test when violations are found. This test is primarily based on code structure and **does not need** to boot a full Spring Boot context like `@SpringBootTest`.

### Relationship to @ApplicationModuleTest

`@ApplicationModuleTest` tests a module in a Spring Test context according to the selected module scope and bootstrap configuration. The test determines **which module is the target** based on Spring Modulith's module model; therefore, misidentifying package regions will lead to misunderstanding the test scope.

To avoid confusion:

- `ApplicationModule` is the **model** of a source code region;
- `@ApplicationModuleTest` is an **integration testing mechanism** for a module;
- `verify()` is an **architectural verification check**, not a substitute for testing event behavior, transactions, or database access.

In CI, include at least the `verify()` test in the mandatory test suite before merging code. Additional integration and event tests confirm that the module behaves properly, while the package model and dependency rules prevent classes from other modules from accidentally piercing into internals.

## 9. Diagnosing When ApplicationModule Does Not Match the Expected Package Tree

| Symptom | Common Cause | Direction to Check |
| --- | --- | --- |
| `booking` module not found | Root class is in a package not enclosing `booking`, or detection strategy differs from default | Check the root class package and module detection configuration |
| `booking.internal` does not appear as a separate module | It is an internal sub-package by default | No fix needed if that is the design intent |
| A `public` class in `booking.internal` triggers a violation | Java `public` does not mean Spring Modulith public API | Switch the call to `booking`'s API; do not open all internals |
| `booking.api` is not treated as exposed API | A package named `api` does not create a named interface | Place public types in the base package or declare `@NamedInterface` |
| An unexpected `common` module appears | `common` was placed as a direct sub-package in the default detection region | Decide whether it truly is a separate module, or reorganize packages by responsibility |
| `verify()` reports a cycle | Two or more module regions reference each other in a loop | Review dependency direction, change contracts, or split responsibilities |

A common mistake is moving everything into a `common` package or opening numerous named interfaces just to make errors go away. That can obscure business boundaries and make the module diagram lose its value. Decide the API based on **the business contracts that need to be shared**, and only then update the package structure.

## 10. Hands-On Exercise: Identifying Package Regions and APIs

Given the structure:

```text
com.acme.store
├── StoreApplication.java
├── catalog
│   ├── ProductLookup.java
│   ├── api
│   │   └── ProductView.java
│   └── internal
│       └── ProductJpaRepository.java
├── checkout
│   ├── CheckoutFacade.java
│   └── internal
│       └── CheckoutService.java
└── pricing
    ├── PriceQuote.java
    └── internal
        └── PriceCalculator.java
```

Assume default module detection is used, all types above are declared `public`, and there are no named interfaces or special configurations yet.

**Questions**

1. How many modules does `ApplicationModules.of(StoreApplication.class)` detect, and what are their logical names?
2. Which module does `ProductJpaRepository` belong to? Why cannot `checkout` depend directly on it?
3. Is `catalog.api.ProductView` already an exposed API of `catalog`, even though the package is named `api`?
4. `CheckoutService` references `catalog.ProductLookup`. Which edge appears on the module graph?
5. If you want `checkout` to use `catalog.api.ProductView`, name two appropriate ways to organize the API.

**Answers and Explanations**

1. There are three modules: `catalog`, `checkout`, and `pricing`. These are the three direct sub-packages under `com.acme.store`.
2. `ProductJpaRepository` belongs to `catalog`'s region, but in the `catalog.internal` package; a reference from `checkout` is a cross-module internal access.
3. Not yet. The `catalog.api` sub-package still belongs to `catalog`'s internal region by default, even though the type inside is `public`.
4. The edge `checkout → catalog`, because `CheckoutService` belongs to `checkout` and `ProductLookup` belongs to `catalog`.
5. Move `ProductView` to the `catalog` base package **or** declare `catalog.api` as a named interface and configure allowed dependencies if the project restricts them with `allowedDependencies`.

**Extension exercise:** move `PriceCalculator` into `pricing.domain.internal` and rebuild the model. Under default detection, the number of modules **does not change**, because that type still resides inside the package tree belonging to `pricing`.

## 11. Self-Assessment Before Writing Architectural Tests

Check each of the following in turn:

1. Know the application's root package and the application module detection strategy in use.
2. Identify the base package and all sub-packages managed by each `ApplicationModule`.
3. Distinguish a `public` type in Java from a type belonging to an application module's exposed API.
4. Distinguish an internal sub-package, a named interface, and a nested application module.
5. Understand how Spring Modulith aggregates type references into dependencies between two modules.
6. Have an `ApplicationModules.of(...).verify()` test in CI, along with a plan to test module behavior with `@ApplicationModuleTest`.

**Remember:** `ApplicationModule` represents **a package region belonging to a single business responsibility**. The base package identifies the region; sub-packages are typically internal; exposed APIs can come from the base package and declared named interfaces. You must identify this region accurately before evaluating inter-module dependencies or deciding integration test scope.

## References

- [Spring Modulith Reference — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
