# Reading Location Information and Dependency Paths in `ApplicationModules.verify()`

## 1. Why Is Reading Dependency Traces Important?

When running `ApplicationModules.verify()`, a Spring Modulith application can report errors because a module accesses an internal package, depends on a disallowed module, or forms a **dependency cycle**. Simply knowing that "the architecture is wrong" is not enough to fix it: developers need to identify **which class creates the relationship, where in the code the relationship originates, and which dependency path causes the violation**.

For example, "the `ordering` module has an invalid dependency on `catalog`" is fairly broad. A more helpful report might tell you that `ordering.internal.CheckoutService` references `catalog.internal.ProductJpaRepository` in its constructor. From there, you can locate the exact spot to switch to `catalog`'s public API.

In the `SPRING_MODULITH_VERIFICATION_TESTING` unit, reading traces is the bridge skill between **verifying architecture with `ApplicationModules`** and **fixing the design**. After fixing, you need to re-run the architecture test along with appropriate `@ApplicationModuleTest`, event testing, database testing, and integration tests; finally, feed the results into a CI quality gate to prevent regressions.

**Lesson objectives:**

- Understand the meaning of **source module**, **target module**, **source type**, **target type**, and **source location**.
- Distinguish a **direct dependency edge** from a **multi-edge path** on the graph.
- Read reports about internal package access, dependencies outside `allowedDependencies`, and module cycles.
- Isolate the Java type and location to fix even when the message does not provide every source line.
- Use verification in JUnit/CI without hiding errors.

## 2. Starting from the Application Module Model

Suppose the application has the following structure:

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── ordering/
│   ├── CheckoutService.java
│   ├── OrderQuery.java
│   └── internal/
│       └── OrderJpaRepository.java
├── catalog/
│   ├── ProductCatalog.java
│   └── internal/
│       └── ProductJpaRepository.java
├── payment/
│   ├── PaymentFacade.java
│   └── internal/
│       └── PaymentProcessor.java
└── inventory/
    ├── StockGateway.java
    └── internal/
        └── StockRepository.java
```

With the default module detection strategy, `ordering`, `catalog`, `payment`, and `inventory` are four application modules because they are direct subpackages under the application package. Types placed in a module's root package, such as `catalog.ProductCatalog`, belong to the default API; types in subpackages such as `catalog.internal.ProductJpaRepository` are considered internal unless an appropriate publication mechanism is configured.

Spring Modulith can identify **static dependency relationships between Java types** (via bytecode-based architecture analysis, such as ArchUnit) and map them to **relationships between application modules**. Therefore, reports can describe a module-level edge accompanied by concrete Java-level class evidence.

```mermaid
flowchart LR
    S["ordering.CheckoutService"] -->|"type reference"| T["catalog.ProductCatalog"]
    A["Module ordering"] -->|"inter-module edge"| B["Module catalog"]
```

In the example, if `CheckoutService` has a field or constructor parameter of type `ProductCatalog`, that creates a **direct edge** `ordering → catalog`. The edge itself is not necessarily wrong: it must be checked against the target API, allowed dependency scope, and other architectural rules.

## 3. Five Pieces of Information to Extract from a Report

When `verify()` fails, break the information down using the following table:

| Information | What to understand? | Example |
| --- | --- | --- |
| **Source module** | Module that depends on another module | `ordering` |
| **Source type** | Class/interface creating the static reference | `ordering.CheckoutService` |
| **Target type** | Class/interface used by the source type | `catalog.internal.ProductJpaRepository` |
| **Target module** | Module owning the used type | `catalog` |
| **Location and rule** | Where the reference is declared/written, if reported; violated rule | `CheckoutService.java:18`, "Internal API" |

**Not every library version and verification rule prints all five pieces of information.** Error messages may state fully qualified class names, module names, packages, a bytecode-derived location, or a multi-module dependency path. Missing `file:line` in the output does not mean no violation exists.

### Source and Target Modules Can Be Inferred from Packages

For example:

```text
com.acme.shop.ordering.CheckoutService
com.acme.shop.catalog.internal.ProductJpaRepository
```

In the default model:

- `com.acme.shop.ordering...` → module `ordering`.
- `com.acme.shop.catalog.internal...` → module `catalog`, while the target type resides in an **internal subpackage**.

If the project uses a custom module detection strategy, consult the **actual module model** instead of guessing solely from the first two segments of the package name.

### Location: How Does `file:line` Differ from a Package Name?

In architecture analysis tools, source locations are sometimes displayed like `(CheckoutService.java:18)`. In that case:

- `CheckoutService.java` is the file involved in the dependency relationship.
- `18` is the line position attached to the relationship in analysis metadata, if available.
- Type names tell you **who** references whom; location helps find **where**.

Do not assume the line number points directly to the `import` statement or the exact call you have in mind. Depending on bytecode, debug information, and reference kind, the location may point to a **field declaration, constructor, signature, or usage line**; it may also be absent. When files have been edited since the last compile, rebuild/re-test before matching line numbers.

## 4. Example of Reading an Internal Package Access Error

Suppose `ordering.CheckoutService` references a repository in `catalog.internal`:

```java
// src/main/java/com/acme/shop/ordering/CheckoutService.java
package com.acme.shop.ordering;

import com.acme.shop.catalog.internal.ProductJpaRepository;

public class CheckoutService {

    private final ProductJpaRepository products;

    public CheckoutService(ProductJpaRepository products) {
        this.products = products;
    }

    public boolean isKnownProduct(Long productId) {
        return products.existsById(productId);
    }
}
```

Because `ProductJpaRepository` resides in a subpackage of `catalog` and has not been published as an API, this relationship violates module encapsulation.

To practice reading, suppose the tool provides the following **illustrative** information. This is **not verbatim output or a guaranteed format** from Spring Modulith:

```text
Architecture violation
  Rule: module access / internal package
  From: com.acme.shop.ordering.CheckoutService
  To:   com.acme.shop.catalog.internal.ProductJpaRepository
  At:   CheckoutService.java:9
```

Analysis:

1. `From` gives the **source type** `CheckoutService` belonging to `ordering`.
2. `To` gives the **target type** `ProductJpaRepository` belonging to `catalog`.
3. `catalog.internal` is an unpublished implementation area; this is an **API boundary error**, not merely "`ordering` imports `catalog`".
4. `At`, if present in output, is a **clue** for finding the declaration or type usage. In the example code, both the constructor and field reference the repository, so both must be checked.

### Fixing at the Root

`catalog` should publish a business interface:

```java
// src/main/java/com/acme/shop/catalog/ProductCatalog.java
package com.acme.shop.catalog;

public interface ProductCatalog {
    boolean existsById(Long productId);
}
```

`ordering` uses the public interface:

```java
// src/main/java/com/acme/shop/ordering/CheckoutService.java
package com.acme.shop.ordering;

import com.acme.shop.catalog.ProductCatalog;

public class CheckoutService {

    private final ProductCatalog products;

    public CheckoutService(ProductCatalog products) {
        this.products = products;
    }

    public boolean isKnownProduct(Long productId) {
        return products.existsById(productId);
    }
}
```

The `ProductCatalog` implementation and `ProductJpaRepository` remain in `catalog.internal`. After the change, **the `ordering → catalog` edge still exists** but goes through the published API. When a test reports an error, the goal is to **redirect the specific reference**, not to erase the `catalog` module name from the entire graph.

## 5. How Does a Dependency Path Differ from a Direct Edge?

Suppose the graph has three edges:

```mermaid
flowchart LR
    O["ordering"] --> C["catalog"]
    C --> I["inventory"]
    I --> P["payment"]
```

At this point:

- `ordering → catalog` is a **direct edge**.
- `catalog → inventory` is a **direct edge**.
- `inventory → payment` is a **direct edge**.
- `ordering → catalog → inventory → payment` is a **multi-hop path**.

**Do not automatically conclude there is a direct edge `ordering → payment`** just because a path to `payment` exists. `ordering` might not reference any Java type from `payment` at all.

When checking `allowedDependencies`, look for **direct relationships created by Java types**. When checking **cycles**, however, you must evaluate **paths composed of multiple edges**: a new edge can close a loop that already existed as an open path.

### Reading Edges and Paths in Reports

A report may display a list of relationships in a form such as:

```text
ordering  --> catalog
catalog   --> inventory
inventory --> payment
```

Treat each row as **one directed relationship**. If the tool only lists the modules in a cycle, trace the **Java types causing each edge** to locate where to fix. Do not mistake the order of lines in the message for a runtime call stack.

An architectural **dependency path** is a path on the **static dependency graph**, which is different from the JVM **call stack** when the program runs.

## 6. Reading Paths When a Module Cycle Is Detected

Suppose:

- `ordering.CheckoutService` references `payment.PaymentFacade`.
- `payment.PaymentFacade` references `inventory.StockGateway`.
- `inventory.StockGateway` references `ordering.OrderQuery`.

We have:

```mermaid
flowchart LR
    O["ordering"] -->|"CheckoutService → PaymentFacade"| P["payment"]
    P -->|"PaymentFacade → StockGateway"| I["inventory"]
    I -->|"StockGateway → OrderQuery"| O
```

This is an **indirect three-module cycle**: `ordering → payment → inventory → ordering`. Even though no pair of modules calls each other directly back and forth, following the edges still leads back to the starting node.

Example output **illustrating meaning**, not a guaranteed real format:

```text
Cyclic module dependency:
  ordering -> payment -> inventory -> ordering

Contributing references:
  ordering.CheckoutService  -> payment.PaymentFacade
  payment.PaymentFacade     -> inventory.StockGateway
  inventory.StockGateway    -> ordering.OrderQuery
```

If the tool only prints the path `ordering → payment → inventory → ordering` without listing `Contributing references`, the developer must **open the relevant classes and find the type references creating each edge**; do not guess that a single file is the cause of the whole cycle.

### Why Must You Find Every Edge?

In a multi-module cycle, properly changing one relationship can break the closed loop. For example, if `inventory` only needs stock information and should not know about orders, the `inventory → ordering` edge may indicate misplaced responsibility. However, the fix decision must be grounded in business logic; there is no rule saying "always remove the last edge in the report".

A useful way to take notes during investigation:

| Edge in cycle | Source type | Target type | Design question |
| --- | --- | --- | --- |
| `ordering → payment` | `CheckoutService` | `PaymentFacade` | Should it call directly, publish an event, or use a port? |
| `payment → inventory` | `PaymentFacade` | `StockGateway` | Does payment really need to query stock? |
| `inventory → ordering` | `StockGateway` | `OrderQuery` | Why does inventory need to know about ordering? |

After choosing a resolution direction, re-run `verify()` to check whether the cycle is gone and whether other violations remain.

## 7. Reading `allowedDependencies` and Named Interface Errors

A module can publish a valid API, yet the source module is **not permitted to depend** on it. For example, `ordering/package-info.java`:

```java
@ApplicationModule(allowedDependencies = "catalog")
package com.example.shop.ordering;

import org.springframework.modulith.ApplicationModule;
```

If `ordering.CheckoutService` references `payment.PaymentFacade`, the `ordering → payment` edge violates the list above, even though `PaymentFacade` sits directly in `payment`'s root package.

When reading errors, separate two possibilities:

| Target type | Allowed by source module? | Target API published? | Violated rule |
| --- | --- | --- | --- |
| `catalog.ProductCatalog` | Yes, via `catalog` | Yes | Does not violate these two rules |
| `catalog.internal.ProductJpaRepository` | Module `catalog` is on the list | No | **Internal access** |
| `payment.PaymentFacade` | No, `payment` is not listed | Yes | **Outside `allowedDependencies`** |

### How Do Named Interfaces Appear in Dependency Paths?

Suppose the `payment` module publishes a contract in `payment.spi`:

```java
// payment/spi/package-info.java
@NamedInterface("spi")
package com.acme.shop.payment.spi;

import org.springframework.modulith.NamedInterface;
```

```java
// payment/spi/PaymentPort.java
package com.acme.shop.payment.spi;

public interface PaymentPort {
    void requestPayment(Long orderId);
}
```

The `ordering` module is permitted to use this API region when declared as:

```java
@ApplicationModule(allowedDependencies = {"catalog", "payment::spi"})
package com.example.shop.ordering;

import org.springframework.modulith.ApplicationModule;
```

In that declaration, `payment::spi` is the **named interface `spi` of module `payment`**, not a filename or Java package string. A reference to `payment.spi.PaymentPort` differs in permissions from a reference to `payment.internal.PaymentProcessor`.

If the report states that `ordering` depends on `payment.PaymentFacade` while only `payment::spi` is allowed, check **which specific API** was opened. A module publishing a named interface does not automatically grant permission to use all other APIs of that module.

**Note:** An edge permitted by `allowedDependencies` can still form a cycle when a reverse path exists. In that case you must read the entire cycle, not just the `package-info.java` declaration.

## 8. A Method for Tracing from Message to Source Code

A concise and repeatable workflow:

1. **Keep the full error message** from the `verify()` test in local/CI logs.
2. **Write down the source and target modules**, then identify fully qualified type names if present in the output.
3. **Classify the error** as: internal API access, dependency outside allowed list, or graph cycle.
4. **Locate the source file** using the provided class name, package, and location. When `file:line` is unclear, search for references to the target module's types inside the source module.
5. **Inspect the actual relationship** in fields, constructors, method signatures, inheritance, annotations, or call sites.
6. **Fix at the business boundary**, such as using a public API, an appropriate named interface, or changing communication direction.
7. **Re-run `verify()` and related behavioral tests** to confirm the fix.

In projects using `ripgrep`, you can search quickly in source code as follows:

```bash
# Find references to the internal repository
rg -n "ProductJpaRepository" src/main/java

# Find types appearing in the cycle path
rg -n "PaymentFacade|StockGateway|OrderQuery" src/main/java

# Find allowedDependencies and named interface configurations
rg -n "allowedDependencies|NamedInterface" src/main/java
```

These are command examples when using a terminal in a project that has `rg`; they are not steps Spring Modulith runs on its own. If your system does not have `rg`, you can search in your IDE. What matters is checking the **actual type reference sites**, not just `import` lines.

### Why Can Reading Only `import` Lead to Wrong Conclusions?

- An unused `import` may leave no actual dependency in bytecode.
- A type can be written using its **fully qualified Java name** without an `import`.
- A dependency can reside in a constructor, generic signature, or inheritance relationship, not just a method call.

If the output points to a source class, inspect all signatures and type usage sites. For cycle errors, sometimes multiple types between the same pair of modules create same-direction edges: fixing one reference while another remains may still leave the cycle intact.

## 9. Common Misconceptions When Reading Dependency Paths

| Misconception | Accurate understanding |
| --- | --- |
| "`ordering → catalog → inventory` proves ordering calls inventory directly" | That is a **path**, not proof of a direct edge `ordering → inventory`. |
| "Just editing the file on the first line of output eliminates the cycle" | You must inspect **every edge forming the cycle**; output is not necessarily ordered by fix priority. |
| "The class is `public`, so it must be a valid API" | Application module APIs also depend on **root package / named interfaces** and `allowedDependencies` rules. |
| "The error mentions `CheckoutService.java:18`, so just edit the `import` at the top" | Location is a hint; inspect the actual **field, constructor, signature, or usage site**. |
| "A dependency path is the runtime call stack" | This is a **static type relationship**; the JVM may have a different runtime call flow. |
| "Each `verify()` run reports only one error" | Multiple violating relationships can exist; how reports are aggregated depends on the version/verifier. |
| "No `file:line` shown means verify does not know which class failed" | Reports may omit line locations; continue tracing using modules and type names. |

One more point: if source files were edited after building, locations from older results can drift. Rebuild/re-test to get fresh traces before digging deep.

## 10. Applying Report Reading in a JUnit Test

An architecture test:

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the module model. If `verify()` detects violations, it **throws an exception** and the JUnit test fails if the exception propagates out. Developers read the message, identify source/target/path, fix it, and re-run.

**Do not `catch` the exception and merely log it without rethrowing**, because JUnit may record the test as passing even while the architecture remains broken. Also do not write the real application's quality gate using `assertThrows` expecting broken architecture.

Normally this verification does not need to start a full Spring application context or database, because its goal is static dependency structure analysis. However, the project must have compatible Spring Modulith/JUnit dependencies and the build/test tool must actually execute the test.

### What If Only Module Names Appear Without Detailed Paths?

Reports may contain less detail than you want. When that happens:

- Identify the source module's package and relevant target types.
- Search for all static references from the source module to the target module in your IDE/code search.
- For a cycle `A → B → C → A`, inspect each pair `A → B`, `B → C`, `C → A` to find the classes creating each edge.
- Use diagnostics or module/architecture model APIs **supported by your current version** if deeper inspection is needed; avoid assuming a fixed helper method or trace format across all versions.

**The goal is having enough evidence to fix the issue**, not matching output to an online example.

## 11. After Fixing Dependencies, What Else Needs Checking?

`verify()` answers: **does the static dependency graph comply with published boundaries?** It does not prove business logic works properly. For instance, changing `CheckoutService` from injecting a repository to `ProductCatalog` removes the encapsulation error, yet the new implementation could still query wrong data.

| Verification layer | Question | Tools / approach |
| --- | --- | --- |
| Architecture | Are there remaining invalid edges, cycle paths, or named interface violations? | `ApplicationModules.of(...).verify()` |
| Module behavior | Do each module's beans and logic still run properly? | `@ApplicationModuleTest`, unit tests |
| Events | Are events published, received, and processed properly in scenarios? | Event/scenario testing in Spring Modulith |
| Data | Do repositories, mappings, transactions, and rollbacks work properly? | Database integration tests |
| External integration | Do HTTP endpoints, payment gateways, and message brokers meet contracts? | Contract/integration tests; Testcontainers when appropriate |

Some dynamic links such as HTTP URLs, message broker topic names, reflection, or sharing database tables **do not necessarily create Java type edges** between application modules. Therefore, even if they do not show up in `verify()` reports, data ownership conventions and runtime interactions must still be verified with appropriate tests.

### Choosing a Port vs. an Event When a Path Forms a Cycle

If direct calling creates a cycle, consider:

- **Port/interface:** place the contract in the module owning the need and have the capability-providing module implement it, thereby inverting the static dependency direction.
- **Domain event:** the module publishes an event it owns and another module listens without creating a reverse call to implementation types.

Whichever option you choose, verify **type signatures on all sides** to ensure no unwanted edge remains. Using events does not automatically guarantee asynchronous execution, retries, delivery, or transactions; those properties require dedicated design and testing.

## 12. Preserving Traceability in the CI Quality Gate

Place the `ModuleArchitectureTests` test in `src/test/java` and let the build tool run it:

```bash
# Maven Wrapper
./mvnw test

# Or Gradle Wrapper
./gradlew test
```

Configure a test job on pull requests and mark it as a **required check** on the protected branch:

```mermaid
flowchart LR
    PR["Pull request"] --> TEST["CI runs JUnit"]
    TEST --> VERIFY["ApplicationModules.verify()"]
    VERIFY -->|"Violations found"| FAIL["Test failed; keep trace logs"]
    FAIL --> FIX["Read source/target, paths; fix dependency"]
    FIX --> TEST
    VERIFY -->|"No violations"| NEXT["Module / event / DB / integration tests"]
    NEXT -->|"All pass"| MERGE["Eligible to merge"]
```

Keep full test error output in logs and preserve appropriate build reports so reviewers can inspect **source types, target types, and location/path information** without guessing. CI truly blocks architectural regressions only if **the test is run** and **a passing result is mandatory for merging**.

After refactoring, also run related behavioral tests: fixing the graph alone does not guarantee Spring wiring, event processing, or transactions are correct.

## 13. Hands-On Exercise: Reading Dependency Paths

Suppose a verification run shows the following illustrative output:

```text
Violation A
  ordering.CheckoutService --> catalog.internal.ProductJpaRepository
  Location: CheckoutService.java:18
  Rule: target module API

Violation B
  ordering -> payment -> inventory -> ordering
  Rule: module dependency cycle
```

**Question 1.** In Violation A, what are the source and target types?

**Answer:** `ordering.CheckoutService` is the source; `catalog.internal.ProductJpaRepository` is the target. The inter-module edge is `ordering → catalog`. The problem lies in the **target type belonging to an unpublished internal API**, not the `catalog` module name itself.

**Question 2.** Does `CheckoutService.java:18` let us assert that line 18 is an `import` statement?

**Answer:** No. It is a **location hint** based on information provided by the tool. You must open the file, inspect fields, constructors, signatures, or type usages, and compare against the current build.

**Question 3.** Does Violation B prove there is a direct edge `ordering → inventory`?

**Answer:** No. The path consists of **three direct edges**: `ordering → payment`, `payment → inventory`, `inventory → ordering`. Do not infer an extra `ordering → inventory` edge.

**Question 4.** For Violation B, is opening just a single class enough to finish fixing it?

**Answer:** Not necessarily. You must identify the types causing **each edge in the cycle**, choose which dependency direction to change based on business responsibilities, and then re-run `verify()` to confirm no other cycles remain.

**Question 5.** Violation A is fixed with `catalog.ProductCatalog` and `verify()` passes. Are database tests still needed?

**Answer:** Yes, if the change involves queries, mappings, transactions, or business logic. `verify()` only verifies module structure, not data or behavioral correctness.

**Question 6.** If CI reports green while a violation still exists, what should you check first?

**Answer:** Confirm that the `verify()` test actually runs, exceptions are not swallowed, module detection configuration is correct, and the job is set as a required check on the protected branch.

**Takeaway:** When reading `ApplicationModules.verify()` results, separate **source code locations** from **graph paths**, then trace along **source type → target type → owning module → architectural rule**. A direct edge is a single type relationship; a dependency path can span multiple edges and close into a cycle. Fix the exact spot based on evidence, then re-run `verify()`, `@ApplicationModuleTest`, and event, data, and integration tests before relying on CI to prevent regressions.
