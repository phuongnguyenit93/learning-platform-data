# Replacing Dependencies on Internal Details with Supported Contracts

When one module directly calls another module's internal classes, packages, or data structures, the two modules become tightly coupled to the current implementation. A seemingly private change—renaming a class, swapping an ORM, moving a package, or changing how data is stored—can cause consuming code to fail to compile or run. In JPMS, access boundaries help prevent this kind of dependency; supported contracts provide stable integration points so modules can still work together.

## 1. Distinguishing Contracts from Implementation Details

A supported contract is the portion of an API that a module intentionally publishes and commits to maintaining. In a Java module, this contract typically resides in packages declared with `exports` in `module-info.java`. It may include interfaces, classes, enums, exceptions, and data types that callers genuinely need.

Implementation details are the parts that can change without changing how callers invoke functionality: concrete repositories, adapters, caches, ORM entities, HTTP clients, database access classes, internal algorithms, or helper classes. Packages such as `internal`, `impl`, or `persistence` typically hold these details and should not be exported if they are not part of the API.

For example, an application that depends directly on `com.example.invoice.internal.JdbcTaxRepository` would have to know that the implementation uses JDBC. If the module replaces JDBC with a remote service, the application might have to change along with it. The application only needs to know the `TaxPolicy` contract and call the promised behavior.

```text
Tightly coupled design:
  Application ───────> JdbcTaxRepository
                         internal detail

Contract-based design:
  Application ───────> TaxPolicy (API/SPI)
                           ▲
                           │ implements
                  StandardTaxPolicy
                    package internal
```

## 2. Creating a Small, Stable API Boundary

Place interfaces or contract types in a dedicated API package. Export only that package. Signatures of the contract should describe the business capability the caller needs without leaking how the provider performs the work.

A good contract typically has these characteristics:

- Names and methods express business behavior, such as `TaxPolicy`, `PaymentGateway`, or `DocumentStore`, rather than implementation names like `JdbcTaxPolicy`.
- Uses only stable data types in signatures. Prefer Java SE types or DTOs belonging to the API itself; avoid returning ORM entities, connections, internal requests, or classes from implementation libraries.
- Keeps the API surface small. Expose only the methods consumers need; do not export a package merely because a class is convenient for the implementation.
- Clearly specifies nullability, units, error rules, thread safety, and data semantics if those factors affect callers.
- Has a compatibility policy. When extending, prefer backward-compatible changes and verify against real consumers before removing older elements.

Not every `public` class is a supported contract. With named modules, consumers access only exported packages and must also have a readability relationship to that module. A `public` class located in an unexported package can still be an implementation detail.

## 3. Using SPI When Consumers Need a Replaceable Implementation

A Service Provider Interface (SPI) is a form of contract: an API module defines an interface; a service provider module implements the interface; a consumer module knows only the interface. `ServiceLoader` locates registered implementations without forcing the consumer to declare a direct dependency on the provider module.

In JPMS, three directives serve different roles:

| Directive | Where Placed | Meaning |
| --- | --- | --- |
| `exports` | API module | Exposes the package containing the contract to modules that read it. |
| `uses` | Consumer module | Declares that the module will look up implementations of the service interface. |
| `provides ... with ...` | Provider module | Registers the implementation class for the service interface. |

The provider module usually declares `requires` for the API module. The package containing the implementation class does not need to be exported to consumers. For provider classes instantiated via constructor, the provider class must be `public` and have a `public` no-argument constructor; the package itself can still remain hidden. JPMS allows `ServiceLoader` to instantiate the provider based on the `provides` declaration.

## 4. Runnable Example: An Application Depending Only on a Contract

This example has three modules:

- `com.example.invoice.api` defines the `TaxPolicy` SPI and exports the API package.
- `com.example.invoice.standard` implements the SPI in an `internal` package; its module descriptor registers the provider without exporting the implementation package.
- `com.example.invoice.app` requires only the API and declares `uses`. The application locates the implementation using `ServiceLoader`.

Directory structure:

```text
src/
├── com.example.invoice.api/
│   ├── module-info.java
│   └── com/example/invoice/api/TaxPolicy.java
├── com.example.invoice.standard/
│   ├── module-info.java
│   └── com/example/invoice/standard/internal/StandardTaxPolicy.java
└── com.example.invoice.app/
    ├── module-info.java
    └── com/example/invoice/app/Main.java
```

**`src/com.example.invoice.api/module-info.java`**

```java
module com.example.invoice.api {
    exports com.example.invoice.api;
}
```

**`src/com.example.invoice.api/com/example/invoice/api/TaxPolicy.java`**

```java
package com.example.invoice.api;

import java.math.BigDecimal;

public interface TaxPolicy {
    BigDecimal taxFor(String region, BigDecimal netAmount);
}
```

This is the contract understood by both consumer and provider. The signature exposes no database, framework, or internal classes.

**`src/com.example.invoice.standard/module-info.java`**

```java
module com.example.invoice.standard {
    requires com.example.invoice.api;

    provides com.example.invoice.api.TaxPolicy
            with com.example.invoice.standard.internal.StandardTaxPolicy;
}
```

The provider depends on the API contract. The descriptor registers the implementation class for the service; there is no `exports com.example.invoice.standard.internal` line.

**`src/com.example.invoice.standard/com/example/invoice/standard/internal/StandardTaxPolicy.java`**

```java
package com.example.invoice.standard.internal;

import com.example.invoice.api.TaxPolicy;
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class StandardTaxPolicy implements TaxPolicy {
    public StandardTaxPolicy() {
    }

    @Override
    public BigDecimal taxFor(String region, BigDecimal netAmount) {
        if ("VN".equals(region)) {
            return netAmount.multiply(new BigDecimal("0.10"))
                    .setScale(2, RoundingMode.HALF_UP);
        }
        return BigDecimal.ZERO.setScale(2);
    }
}
```

The 10% rate here is solely to illustrate the SPI invocation mechanism and does not represent actual tax regulations. This entire class can be replaced with another implementation without changing the `TaxPolicy` signature.

**`src/com.example.invoice.app/module-info.java`**

```java
module com.example.invoice.app {
    requires com.example.invoice.api;
    uses com.example.invoice.api.TaxPolicy;
}
```

The consumer depends only on the API. It does not declare `requires com.example.invoice.standard`; the relationship with the implementation is established through service binding.

**`src/com.example.invoice.app/com/example/invoice/app/Main.java`**

```java
package com.example.invoice.app;

import com.example.invoice.api.TaxPolicy;
import java.math.BigDecimal;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) {
        TaxPolicy policy = ServiceLoader.load(TaxPolicy.class)
                .findFirst()
                .orElseThrow(() -> new IllegalStateException("No TaxPolicy provider found"));

        BigDecimal tax = policy.taxFor("VN", new BigDecimal("100.00"));
        System.out.println("Tax: " + tax);
    }
}
```

Compile from the directory containing `src`:

```powershell
javac --release 17 --module-source-path src -d out -m com.example.invoice.api,com.example.invoice.standard,com.example.invoice.app
```

Run the application:

```powershell
java --module-path out -m com.example.invoice.app/com.example.invoice.app.Main
```

STDOUT:

```text
Tax: 10.00
```

When running on the module path, the launcher resolves the application module and its dependencies; service binding can bring suitable providers into the layer. `uses` in the consumer and `provides` in the provider allow `ServiceLoader` to discover the implementation without forcing the consumer to reference the `StandardTaxPolicy` class.

## 5. Verifying That the Implementation Package Is Not a Public API

You can package the provider into a modular JAR and inspect the descriptor:

```powershell
New-Item -ItemType Directory -Force build | Out-Null
jar --create --file build/com.example.invoice.standard.jar -C out/com.example.invoice.standard .
jar --describe-module --file build/com.example.invoice.standard.jar
```

Relevant portion of the output:

```text
com.example.invoice.standard
requires com.example.invoice.api
requires java.base mandated
provides com.example.invoice.api.TaxPolicy with com.example.invoice.standard.internal.StandardTaxPolicy
contains com.example.invoice.standard.internal
```

`contains` indicates that the package exists in the module; it does not mean the package is exported. The descriptor has no `exports com.example.invoice.standard.internal` line, so a consumer cannot directly import the implementation class across the module boundary.

Attempting to import `StandardTaxPolicy` from another consumer module will be rejected by the compiler because the package is not exported. Consumers must use `TaxPolicy` and the published provider mechanism.

## 6. When to Use Dependency Injection Instead of `ServiceLoader`?

Not every interface needs `ServiceLoader`. If an application has a fixed implementation and the composition root is allowed to choose the implementation, you can pass the interface through a constructor:

```java
public final class InvoiceService {
    private final TaxPolicy taxPolicy;

    public InvoiceService(TaxPolicy taxPolicy) {
        this.taxPolicy = taxPolicy;
    }
}
```

This is dependency injection: `InvoiceService` knows only the `TaxPolicy` contract; external initialization supplies the concrete object. This approach works well when the application explicitly wires dependencies and does not need runtime provider discovery.

Use `ServiceLoader` when you want to discover providers on the module path, support plugins, or allow adding implementations without editing the consumer. Whichever approach is used, the consumer's dependency should still point to a supported contract. Do not create an interface merely to wrap an internal class if there is no boundary of change or real need for substitution.

## 7. Keeping Contracts Stable While Implementations Change

Before modifying an implementation, check whether the change alters the contract's signature or semantics. Swapping JDBC for HTTP, changing a cache, altering an algorithm, or moving classes within an `internal` package usually requires no consumer changes if the API stays intact.

If the contract needs to be extended, consider:

1. Adding new methods or types in a way compatible with existing consumers; for interfaces, consider `default` methods when a correct and safe default behavior exists.
2. Keeping return types and parameters within the stable API; do not introduce new implementation classes into public signatures.
3. Defining error handling and missing-value behavior clearly so consumers do not depend on internal exceptions or states.
4. Writing contract tests to verify that every provider complies with the same input, output, and error rules.
5. Testing both consumers and providers when upgrading the API module version; verify the actual module path in build and runtime.

Changing an `internal` package can still break plugins if another provider is accessing it improperly via reflection or `--add-exports`. Those accesses are not supported contracts. If a framework needs deep reflection, open only the exact package and exact target module when there is a clear reason; do not open an entire module to bypass design boundaries.

## 8. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `package ... is not visible` | Consumer imports an unexported package. | Use an exported API or add an intentional contract. |
| `No provider found` or service not discovered | Consumer lacks `uses`, provider lacks `provides`, provider is not resolved, or is not on the module path. | Check both descriptors, the module path, and the active module layer. |
| `NoClassDefFoundError` when invoking service | Provider or a provider dependency is absent from the runtime graph. | Check service binding and required dependencies of the provider. |
| Changing an implementation forces consumer edits | Consumer depends on a concrete class or an internal type appearing in the API. | Move the dependency point to a supported interface/DTO. |
| API changes constantly | Contract exposes too many implementation details or lacks a compatibility policy. | Shrink the public surface, stabilize semantics, and add contract tests. |

Do not solve problems by exporting every package or leaving `--add-exports` enabled long-term for the application. Those flags can be helpful during diagnosis or temporary migration, but they do not replace a clearly designed and supported module contract.

## 9. Guiding Principles

- Consumers depend on interfaces or public APIs describing the behavior they need.
- Providers implement the contract in internal packages and register via `provides` when service discovery is needed.
- Consumers declare `uses` and locate providers with `ServiceLoader`; for applications wired directly, use constructor injection.
- Do not place internal entities, repositories, adapters, or framework classes into contract signatures.
- Export packages intentionally; keep implementation packages unexported and verify descriptors with `jar --describe-module`.
- Maintain contract tests and verify compatibility when releasing new API versions.

Replacing dependencies on internal details with supported contracts enables each module to evolve its implementation within its own scope. An API or SPI becomes an intentional point of communication; JPMS controls which packages are exposed, while `uses`/`provides` and `ServiceLoader` allow discovering implementations without forcing consumers to know internal classes.
