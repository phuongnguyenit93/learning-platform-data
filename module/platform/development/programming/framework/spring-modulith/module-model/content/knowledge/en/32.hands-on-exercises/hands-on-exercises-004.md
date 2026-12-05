# Adding `@NamedInterface` to an SPI Package

In a modular monolith, a module sometimes needs to expose a contract so another module can provide an implementation. This is a classic Service Provider Interface (SPI) scenario: the module owning the capability defines the interface; another module implements that interface; and Spring wires the implementation into the application at startup.

In this hands-on exercise, the `shipping` module defines the `ShippingRateProvider` SPI in the `com.acme.shipping.spi` package. The `carrier` module provides an implementation for that contract. Initially, the `spi` package is an internal subpackage. You will mark it with `@NamedInterface("spi")`, restrict the `carrier` module's dependencies with `allowedDependencies = "shipping :: spi"`, and verify the model with Spring Modulith.

## Expected Outcomes

After completing this exercise, you will be able to:

- Create an SPI package belonging to the contract-owning module.
- Expose that package using `@NamedInterface("spi")` in `package-info.java`.
- Place the interface and contract data types in the exposed package.
- Write an implementation in a provider module without making the SPI-owning module depend back on the provider.
- Declare `allowedDependencies` to permit the provider module to use only the required named interface.
- Read the dependency graph and verify it with `ApplicationModules.verify()`.
- Distinguish internal package errors from disallowed dependency errors.
- Verify whether the Spring runtime discovers the provider implementation.

## Exercise Context

A delivery application has two modules:

- `shipping` is responsible for selecting a shipping method and calculating quotes.
- `carrier` integrates with a specific carrier to supply rate quotes.

The `shipping` module should not depend directly on `carrier`'s implementation class. When adding a new carrier, the `shipping` module should require no source code changes. Instead, `shipping` owns the `ShippingRateProvider` contract; each provider module depends on and implements this contract.

```mermaid
flowchart LR
    Carrier[carrier module<br/>FastCarrierProvider]
    SPI[shipping :: spi<br/>ShippingRateProvider]
    Shipping[shipping module<br/>ShippingService]
    Carrier -->|implements contract| SPI
    Shipping -->|uses own SPI contract| SPI
```

Source-level dependencies run from `carrier` to `shipping::spi`, because the implementation class imports the interface owned by `shipping`. At runtime, `ShippingService` invokes implementing beans through the interface. `shipping` does not import any packages or classes from `carrier`.

## Target Project Structure

Assume the Spring Boot application class sits at `com.acme.Application` and modules are direct subpackages of `com.acme`:

```text
src/main/java
└── com/acme
    ├── Application.java
    ├── shipping
    │   ├── package-info.java
    │   ├── internal
    │   │   └── ShippingService.java
    │   └── spi
    │       ├── package-info.java
    │       ├── ShippingRateProvider.java
    │       ├── ShippingRequest.java
    │       └── ShippingQuote.java
    └── carrier
        ├── package-info.java
        └── internal
            └── FastCarrierProvider.java
```

Each `package-info.java` file serves a distinct role:

| File | Role |
|---|---|
| `shipping/package-info.java` | Identifies the module owning the SPI |
| `shipping/spi/package-info.java` | Exposes the `spi` named interface |
| `carrier/package-info.java` | Restricts the provider's dependencies to `shipping :: spi` |

If your project uses a different root package or module identifiers, replace the names in the examples to match your actual structure. Values in `allowedDependencies` must use logical module identifiers, not implementation class names.

## Part 1: Declaring the `shipping` Module

Create `src/main/java/com/acme/shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(id = "shipping")
package com.acme.shipping;
```

`shipping` is the module owning the SPI contract. The `shipping` identifier is declared explicitly so dependency rules in other modules remain readable and stable if packages change according to project conventions.

If the project already has a `package-info.java` containing `@ApplicationModule`, add or adjust attributes on the existing annotation. Each package needs only one package declaration; do not create two `package-info.java` files for the same package.

## Part 2: Creating the SPI Package

Create `src/main/java/com/acme/shipping/spi/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shipping.spi;
```

The `@NamedInterface("spi")` annotation exposes the `com.acme.shipping.spi` package as an API named `spi` of the `shipping` module.

Key points to remember:

- `spi` is the logical name of the named interface.
- The package name and named interface name may match by convention, but its meaning is determined by the annotation.
- Only types in the exposed package belong to this named interface.
- Deeper subpackages do not automatically become part of the named interface unless configured accordingly.
- `@NamedInterface` does not create a new application module.

Without this annotation, `com.acme.shipping.spi` remains an internal subpackage by default. Declaring the interface `public` is not enough for other modules to be allowed to depend on it.

## Part 3: Defining the SPI Contract

Create `ShippingRequest.java` in package `com.acme.shipping.spi`:

```java
package com.acme.shipping.spi;

public record ShippingRequest(
    String destinationPostalCode,
    int weightInGrams
) {
    public ShippingRequest {
        if (destinationPostalCode == null || destinationPostalCode.isBlank()) {
            throw new IllegalArgumentException("Postal code is required");
        }
        if (weightInGrams <= 0) {
            throw new IllegalArgumentException("Weight must be positive");
        }
    }
}
```

Create `ShippingQuote.java`:

```java
package com.acme.shipping.spi;

import java.math.BigDecimal;

public record ShippingQuote(
    String providerCode,
    BigDecimal amount,
    int estimatedDeliveryDays
) {}
```

Create `ShippingRateProvider.java`:

```java
package com.acme.shipping.spi;

public interface ShippingRateProvider {

    ShippingQuote quote(ShippingRequest request);
}
```

These three types belong to the same SPI contract. Provider modules need to know the request, response, and method to implement. Placing them in the same package allows a single named interface to expose the entire required contract cleanly.

Do not place JPA entities, repositories, or Spring beans in the SPI. The contract should contain stable data types independent of the owning module's implementation.

## Part 4: Using the SPI Inside the `shipping` Module

Create `ShippingService.java` in `com.acme.shipping.internal`:

```java
package com.acme.shipping.internal;

import java.util.Comparator;
import java.util.List;

import com.acme.shipping.spi.ShippingQuote;
import com.acme.shipping.spi.ShippingRateProvider;
import com.acme.shipping.spi.ShippingRequest;
import org.springframework.stereotype.Service;

@Service
public class ShippingService {

    private final List<ShippingRateProvider> providers;

    public ShippingService(List<ShippingRateProvider> providers) {
        this.providers = List.copyOf(providers);
    }

    public ShippingQuote quote(ShippingRequest request) {
        return providers.stream()
            .map(provider -> provider.quote(request))
            .min(Comparator.comparing(ShippingQuote::amount))
            .orElseThrow(() -> new IllegalStateException(
                "No shipping rate provider is available"
            ));
    }
}
```

`ShippingService` knows only the `ShippingRateProvider` interface. It does not import `FastCarrierProvider`, does not know how many provider modules exist, and needs no changes when new providers are added.

Spring can inject a list of beans implementing the interface. If no provider is registered, the list is empty and the `quote` method throws a clear error. In a real application, a team can add fallbacks, provider availability checks, or quote selection policies.

## Part 5: Declaring the `carrier` Module's Dependencies

Create `src/main/java/com/acme/carrier/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "carrier",
    allowedDependencies = "shipping :: spi"
)
package com.acme.carrier;
```

The `carrier` module is permitted to depend on the `spi` named interface of the `shipping` module. This rule makes it explicit that the provider only needs the contract to implement.

If `carrier` tries to import another type from the `shipping` root package, such as a service or class outside the `spi` named interface, the dependency may be rejected because the allowlist permits only `shipping :: spi`.

Do not add `carrier` to `shipping`'s `allowedDependencies`. Doing so would reverse source-code dependencies and make the SPI owner aware of its providers. The contract is defined on the side of the module needing the capability; providers depend on that contract.

## Part 6: Writing the Provider Implementation

Create `FastCarrierProvider.java` in `com.acme.carrier.internal`:

```java
package com.acme.carrier.internal;

import java.math.BigDecimal;

import com.acme.shipping.spi.ShippingQuote;
import com.acme.shipping.spi.ShippingRateProvider;
import com.acme.shipping.spi.ShippingRequest;
import org.springframework.stereotype.Component;

@Component
class FastCarrierProvider implements ShippingRateProvider {

    @Override
    public ShippingQuote quote(ShippingRequest request) {
        BigDecimal amount = request.weightInGrams() <= 1_000
            ? new BigDecimal("45000")
            : new BigDecimal("65000");

        return new ShippingQuote("FAST", amount, 2);
    }
}
```

The implementation lives in the internal package of `carrier`. The class does not need to be `public` because no other module references it directly. Spring component scanning can register beans in this package when the `com.acme` application root scans the entire application.

When adding a new carrier, create another provider module, implement `ShippingRateProvider`, and allow only the `shipping :: spi` dependency. The `shipping` module still never needs to import provider modules.

## Part 7: Inspecting the Dependency Graph

After creating the package metadata and implementation, the source-level dependency graph should look like this:

```mermaid
flowchart LR
    Carrier[carrier module]
    ShippingSpi[shipping :: spi]
    Shipping[shipping module]
    Carrier -->|implements ShippingRateProvider| ShippingSpi
    Shipping -->|invokes provider interface| ShippingSpi
```

The only inter-module compile-time dependency in this example is:

```text
carrier -> shipping :: spi
```

`ShippingService` uses the SPI within the `shipping` module itself; that is not an inter-module dependency. At runtime, Spring injects `FastCarrierProvider` into `ShippingService` via the interface. Runtime invocation does not create any reverse import from `shipping` to `carrier`.

## Part 8: Verifying with Spring Modulith

Create a model test, for example `ApplicationModuleStructureTests.java`, in the test source set:

```java
package com.acme;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleStructureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

When configured properly, verification must accept the dependency from `carrier` to `shipping :: spi`. It also continues to check default module rules such as dependency cycles and internal package accesses.

Before concluding, print the module model if needed:

```java
var modules = ApplicationModules.of(Application.class);
modules.forEach(System.out::println);
```

Verify that:

- `shipping` is recognized as an application module.
- `carrier` is recognized as an application module.
- `com.acme.shipping.spi` appears under the `spi` named interface.
- `carrier` depends only on the `shipping :: spi` contract.
- No module imports `com.acme.carrier.internal`.

## Part 9: Observing the Error When Removing the Annotation

To understand the effect of the named interface, perform a controlled experiment:

1. Keep `carrier/package-info.java` with `allowedDependencies = "shipping :: spi"`.
2. Temporarily remove `@NamedInterface("spi")` from `shipping/spi/package-info.java`.
3. Re-run model verification in your development environment.
4. Observe the error: package `com.acme.shipping.spi` is no longer exposed as a named interface, so the provider cannot use it as a valid API.
5. Restore `@NamedInterface("spi")` and run verification again.

Another experiment is keeping `@NamedInterface` while temporarily removing `allowedDependencies` or replacing it with a wrong interface name. When a module has explicit dependency rules, verification reports a disallowed dependency. These two cases demonstrate two distinct layers of conditions:

| Condition | Question |
|---|---|
| `@NamedInterface("spi")` | Is the package exposed as an API? |
| `allowedDependencies = "shipping :: spi"` | Is the consuming module permitted to use that API? |

Getting either condition wrong can make the dependency invalid.

## Part 10: Verifying Spring Runtime Discovers the Provider

Model verification confirms dependency boundaries. It does not prove that Spring has registered the provider bean. To verify runtime wiring, create an application-level integration test:

```java
package com.acme;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import com.acme.shipping.internal.ShippingService;
import com.acme.shipping.spi.ShippingRequest;

@SpringBootTest
class ShippingProviderIntegrationTests {

    @Autowired
    ShippingService shipping;

    @Test
    void usesRegisteredCarrierProvider() {
        var quote = shipping.quote(new ShippingRequest("700000", 800));

        assertThat(quote.providerCode()).isEqualTo("FAST");
        assertThat(quote.amount()).isEqualByComparingTo("45000");
    }
}
```

This test assumes the application scans package `com.acme` and has the Spring Boot test dependency in test scope. It boots the full application context to verify that `FastCarrierProvider` is registered and injected into `ShippingService`.

If the model test passes but the runtime test fails because no provider is found, inspect component scanning, profiles, conditional beans, or bean creation configuration. Do not relax `allowedDependencies` to fix a Spring wiring issue; the two issues belong to different layers.

## Completion Criteria

The exercise is complete when all of the following conditions hold:

- [ ] The `shipping` module is detected and has logical identifier `shipping`.
- [ ] Package `com.acme.shipping.spi` has a `package-info.java` with `@NamedInterface("spi")`.
- [ ] `ShippingRateProvider`, `ShippingRequest`, and `ShippingQuote` reside in the SPI package.
- [ ] `ShippingService` depends only on the SPI interface and does not import provider implementations.
- [ ] The `carrier` module has `allowedDependencies = "shipping :: spi"`.
- [ ] `FastCarrierProvider` sits in an internal package of `carrier` and implements the SPI.
- [ ] There is no reverse source dependency from `shipping` to `carrier`.
- [ ] `ApplicationModules.of(Application.class).verify()` accepts the dependency graph.
- [ ] An integration test confirms Spring discovers the provider and returns a quote.
- [ ] The annotation-removal experiment shows verification detects an unexposed API package.

## Common Issues and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| `carrier` reported for accessing internal package | Missing `@NamedInterface` or annotation placed in wrong package | Place the annotation in `shipping/spi/package-info.java` |
| Dependency `shipping :: spi` not found | Module identifier or named interface name mismatch | Verify the module `id` and the annotation value |
| Verification reports disallowed dependency | `allowedDependencies` missing or misspelled | Declare exact `shipping :: spi` in the `carrier` module metadata |
| `shipping` has to import `FastCarrierProvider` | Reversing dependency direction and bypassing abstraction | Inject only `ShippingRateProvider` in `shipping` |
| `ShippingService` has no providers | Component scan or profile does not register the bean | Check `@Component`, package scanning, and bean conditions |
| Consumer uses `ShippingRequest` but type is outside SPI | Contract does not group all required data types | Move request/response types into the appropriate named interface or API package |
| Implementation placed in `shipping.spi` | API package mixes contract and implementation | Keep SPI strictly to interfaces and contract types; put implementations in provider modules |
| Adding `@ApplicationModule` to `spi` package | Accidentally creating a nested module | Use `@NamedInterface` to expose an additional API |

## Extending the Exercise

After finishing the main requirements, try these modifications:

**Add a second provider.** Create an `economy-carrier` module implementing `ShippingRateProvider`. Allow only the `shipping :: spi` dependency. `ShippingService` will receive two provider beans with no code changes.

**Add another SPI version or capability.** If the `shipping` module needs another contract, such as `DeliveryTrackingProvider`, consider a separate `tracking` package and named interface. Do not lump unrelated contracts together just to reduce package count.

**Tighten dependency rules.** Try allowing `carrier` to depend on `shipping :: *` or `shipping :: **`, then compare with `shipping :: spi`. Choose the narrowest rule that satisfies real needs.

**Test dependency direction.** Temporarily add an import from `shipping` to an internal class of `carrier`, run verification, and observe the error. Then remove the import and keep dependencies one-way through the SPI.

**Separate adapters from providers.** If the `carrier` module has multiple integrations, organize subpackages such as `internal.http`, `internal.mapping`, or corresponding adapters, without exposing them as named interfaces if consumers do not need access.

## Self-Check Questions

1. Why is `ShippingRateProvider` placed in the `shipping` module even though its implementation lives in `carrier`?
2. What problem does `@NamedInterface("spi")` solve that the `public` modifier cannot?
3. Why is `allowedDependencies` declared on the `carrier` module?
4. In which direction does the compile-time dependency between the two modules point?
5. Why should you not inject `FastCarrierProvider` directly into `ShippingService`?
6. If model verification passes but the integration test cannot find a provider, which configuration layer should you inspect?
7. When should you create a second named interface instead of adding every type to `spi`?

## Conclusion

An SPI package is a contract defined by the capability-owning module and implemented by provider modules. `@NamedInterface("spi")` exposes a subpackage as a named API; `allowedDependencies = "shipping :: spi"` restricts the provider to using only that contract. Source-code dependencies run from the provider to the SPI-owning module, while the Spring runtime can inject implementations into the contract owner without any reverse imports. Combining model verification with integration tests confirms both module boundaries and bean wiring.

## References

- [Spring Modulith Reference — Fundamentals: Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API — `NamedInterface`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Spring Modulith API — `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
