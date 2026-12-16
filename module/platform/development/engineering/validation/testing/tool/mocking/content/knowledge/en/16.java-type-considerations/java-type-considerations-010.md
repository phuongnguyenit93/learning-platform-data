# Package Scope, Classloaders, and the Java Platform Module System

When writing Java unit tests with Mockito, not every failure stems from `when(...)`, `verify(...)`, or how mocks are declared. Some errors strike **before tests can even run**: the compiler cannot see a constructor, Mockito fails to mock a type, a framework cannot access a field via reflection, or the application throws `ClassCastException` even though two classes print the exact same name.

To diagnose accurately, separate **three distinct boundaries**:

1. **Package scope and access modifiers**: which Java code is allowed to see and call a class, constructor, method, or field?
2. **Classloaders**: is the runtime using the exact **same Java type**, or two copies of a class sharing the same name yet loaded by different classloaders?
3. **Java Platform Module System (JPMS)**: does a named module have readability to another module and **export/open packages** to callers or framework reflection?

These boundaries interact, yet **do not replace one another**. Putting a test in the same package name does not guarantee module errors disappear; `--add-opens` does not let Java source code call a `private` method; and two classes sharing a name under different classloaders do not become the same type simply by being in the same package.

This lesson places those rules into the context of test doubles, Mockito, JUnit 5, and dependency injection for Java 17+. The goal is not opening every package so tests can reach inside everything, but **designing testable boundaries and fixing root causes accurately when errors occur**.

## 1. Learning Objectives

Upon completion, you will be able to:

1. Explain `public`, `protected`, *package-private*, and `private` access in Java.
2. Place tests in appropriate packages to test package-private classes/ports without being forced to make APIs public solely for unit tests.
3. Distinguish a **class name** from **runtime type identity**, including binary name and defining classloader.
4. Recognize mock or casting errors caused by multiple classloaders in test runners, plugin systems, or application servers.
5. Distinguish `requires`, `exports`, and `opens` in JPMS; understand the difference between **Java code access** and **reflective access**.
6. Understand the effects and limits of `--patch-module`, `--add-reads`, `--add-exports`, and `--add-opens`.
7. Read `getClassLoader()`, `getModule()`, and `getPackageName()` to diagnose test environments.
8. Choose tool-independent designs: real services, visible ports, mocking the right dependencies, avoiding overly broad module or reflective access.

## 2. Three Boundary Layers Affecting a Mockito Test

Imagine a use case: `CheckoutService` calls `TaxGateway` to retrieve tax. The test wants to mock the gateway and inject it into the real service.

```mermaid
flowchart TD
    T["CheckoutServiceTest"] --> A{"Java access: can test see type and constructor?"}
    A -- "No" --> E1["Compile error: inaccessible / not public"]
    A -- "Yes" --> L{"Runtime: same Class object and classloader?"}
    L -- "No" --> E2["ClassCastException / LinkageError / class not found"]
    L -- "Yes" --> M{"JPMS: module reads, exports/opens properly?"}
    M -- "No" --> E3["IllegalAccessError / InaccessibleObjectException / mock setup failure"]
    M -- "Yes" --> R["Mockito creates mock, real SUT runs, test asserts/verifies"]
```

The sequence in the diagram is a **diagnostic thinking order**, not three isolated checks that the JVM must perform strictly in that sequence. JPMS also affects compile/linking; classloaders also participate in class resolution and runtime access checks.

| Question | Primary Mechanism | Example Symptom |
| --- | --- | --- |
| Can a test outside the package call the constructor? | Java access modifiers | `SomeClass is not public`, `constructor is not accessible` |
| Are two `com.acme.TaxGateway` instances the same interface? | Classloader and type identity | `ClassCastException` even though class names print identically |
| Can the test module read the production module? | JPMS readability | Module cannot read the module containing the API |
| Can a framework reflect on private fields? | JPMS openness and Java reflection | `InaccessibleObjectException` |
| Does a passing mock mean behavior is correct? | Business testing | Requires appropriate `assertEquals` and `verify`, not merely mock creation |

## 3. Java Access Rules by Package

Java supports four standard member access levels:

| Modifier | Within Same Class | Other Class in Same Package | Subclass in Different Package | Unrelated Class in Different Package |
| --- | --- | --- | --- | --- |
| `public` | Yes | Yes | Yes | Yes, when type/module also allows |
| `protected` | Yes | Yes | Yes, subject to **protected access rules** via subclass | No |
| *Package-private* (no modifier) | Yes | Yes | Not merely by being a subclass | No |
| `private` | Yes, per modern Java nestmate rules | Not merely by sharing a package | No | No |

**Package-private** is the absence of an access modifier:

```java
package com.acme.billing;

interface TaxGateway {                // Package-private interface
    long taxFor(String region, long subtotalVnd);
}

final class QuotePolicy {              // Package-private class
    static long combine(long subtotal, long tax) {
        return Math.addExact(subtotal, tax);
    }
}
```

Classes in `com.acme.billing` can call `TaxGateway` and `QuotePolicy` directly. Classes in `com.acme.billing.tests` **cannot**: that is a **different package**, not a subpackage with inherited access rights.

Specifically, `com.acme.billing` and `com.acme.billing.internal` are completely independent packages regarding access control. Dots in package names only structure naming; they grant zero access inheritance.

### Top-Level Classes and Member Classes

- Top-level Java types can only be `public` or package-private, never `protected` or `private`.
- Fields, methods, constructors, and nested types follow their modifier rules.
- Placing a test file in the same package **does not** grant direct access to `private` methods of the class under test.
- A subclass in another package can access `protected` members under Java's rules, though not every `someBase.protectedMethod()` expression is valid.

Mockito can use mock generation, reflection, and instrumentation to perform actions regular Java source cannot write directly. However, **being able to mock a class** does not mean **a test compiles when calling all of its methods directly**.

## 4. Java 17 Example: Testing Package-Private Ports From the Same Package

Suppose production places two classes in `src/main/java/com/acme/billing/`. Below is a self-contained dependency injection example:

### 4.1. Production Code

```java
// src/main/java/com/acme/billing/TaxGateway.java
package com.acme.billing;

interface TaxGateway {
    long taxFor(String region, long subtotalVnd);
}
```

```java
// src/main/java/com/acme/billing/QuoteService.java
package com.acme.billing;

final class QuoteService {
    private final TaxGateway taxes;

    QuoteService(TaxGateway taxes) {
        this.taxes = java.util.Objects.requireNonNull(taxes);
    }

    long total(String region, long subtotalVnd) {
        if (region == null || region.isBlank() || subtotalVnd <= 0) {
            throw new IllegalArgumentException("Invalid quote request");
        }
        long tax = taxes.taxFor(region, subtotalVnd);
        if (tax < 0) {
            throw new IllegalStateException("Invalid tax");
        }
        return Math.addExact(subtotalVnd, tax);
    }
}
```

Notes:

- `TaxGateway` and `QuoteService` are both package-private; the constructor is also package-private.
- Unit tests do not have to widen visibility to `public` merely to inject mocks.
- `QuoteService` is the **real object**, while `TaxGateway` is an **external dependency** to isolate.
- If an adapter must instantiate `QuoteService` from another package, production architecture needs a public factory, public interface, or appropriate API boundary; do not pick package-private while ignoring actual usage needs.

### 4.2. Same-Package Unit Test

```java
// src/test/java/com/acme/billing/QuoteServiceTest.java
package com.acme.billing;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock TaxGateway taxes;

    @Test
    void tinhTongTuThueDuocStub() {
        QuoteService service = new QuoteService(taxes);
        when(taxes.taxFor("VN", 200_000L)).thenReturn(20_000L);

        long actual = service.total("VN", 200_000L);

        assertEquals(220_000L, actual);
        verify(taxes).taxFor("VN", 200_000L);
    }

    @Test
    void yeuCauSaiKhongGoiPort() {
        QuoteService service = new QuoteService(taxes);

        assertThrows(IllegalArgumentException.class,
                () -> service.total("", 200_000L));

        verifyNoInteractions(taxes);
    }
}
```

In a **standard classpath project**, tests in the same package `com.acme.billing` can access package-private types and constructors as shown. `@InjectMocks` is unnecessary for automatic wiring; constructor injection makes dependencies clear and easier to diagnose.

If a project uses **named modules**, merely copying `package com.acme.billing;` inside a **separate test module** may not work. JPMS enforces module, split-package, and runtime-package rules; see Sections 9–12.

## 5. Same Package Name Does Not Mean Same Scope Across All Runtimes

In simple projects, main and test code are usually loaded by the same classloader or arranged so the test runner lets them share a runtime package. Yet in plugin systems, application servers, OSGi, or custom test runners:

```text
Loader A: com.acme.billing.QuoteService
Loader A: com.acme.billing.TaxGateway

Loader B: com.acme.billing.QuoteServiceTest
Loader B: com.acme.billing.TaxGateway
```

Both sides may print the exact string `"com.acme.billing.TaxGateway"`, yet they are not necessarily the **same `Class` object**.

To the JVM, a class or interface's identity is defined by its **binary name and defining classloader**. For package-private access at runtime, matching package names **and** matching runtime package/classloader conditions are critical; JPMS adds further module constraints.

This explains why:

- A test compiles cleanly yet throws `IllegalAccessError` at runtime when classloaders differ.
- A mock of an interface loaded by loader B cannot be passed into a method expecting the "same-named" interface from loader A.
- You may see a `ClassCastException` whose message reads as if casting a class to itself.
- `getClass().getName().equals(...)` is insufficient proof that two objects share the same Java type.

**Do not invent custom classloaders** merely to patch the symptom. First determine why two bytecode copies or two class-loading paths exist.

## 6. Type Identity: Binary Name + Defining Classloader

Conceptual example:

```text
com.acme.spi.PaymentPort (defined by PluginClassLoader@A)
com.acme.spi.PaymentPort (defined by AppClassLoader@B)

Binary name: identical.
Class object: distinct.
Casting across the boundary: can fail.
```

Not every `ClassLoader` that "sees a class" is the **defining classloader** of that class. Parent delegation often causes a child loader to return a class already defined by a parent loader. Therefore, inspect `SomeType.class.getClassLoader()` and `actual.getClass().getClassLoader()`, not just whichever loader was passed to `Class.forName(...)`.

### Safe Diagnostic Tooling

```java
static void describeType(Class<?> type) {
    System.out.println("name   = " + type.getName());
    System.out.println("loader = " + type.getClassLoader());
    System.out.println("module = " + type.getModule());
    System.out.println("pkg    = " + type.getPackageName());
}

describeType(TaxGateway.class);
describeType(QuoteService.class);
```

Note: `getClassLoader()` can return `null` for types defined by the bootstrap classloader; that is **not** an error. `getModule().getName()` can also return `null` if the class belongs to an unnamed module.

When verifying whether an actual argument matches an expected type:

```java
Class<?> required = TaxGateway.class;
Object candidate = taxes; // TaxGateway mock from the test.

assertTrue(required.isInstance(candidate));
```

This requires statically importing `org.junit.jupiter.api.Assertions.assertTrue` and is strictly a technical diagnostic check. In normal `QuoteServiceTest` tests, Java's type system already guarantees this, so do not add redundant assertions.

### Do Not Use Class Names for Type Checks

An expression like:

```java
candidate.getClass().getName().contains("TaxGateway")
```

does not protect type identity. Mockito may also generate proxy/subclass types or instrument classes depending on the mock maker. When troubleshooting classloader issues, compare **actual `Class<?>`, loaders, and modules**, rather than guessing from Mockito-generated class names.

## 7. Classloaders and Mockito/Byte Buddy

Mockito must create or instrument an object so that it is **type-compatible with what the code under test expects**. Depending on the mock maker and version, this can involve subclass generation, bytecode instrumentation, and other runtime mechanisms.

Situations requiring extra attention:

- A service inside a plugin is loaded by a dedicated classloader, while the test mocks the interface from a separate JAR on the application classloader.
- Two versions of a library containing the same interface exist: one in test dependencies and one provided by a server.
- A test runner isolates modules or uses a custom classloader.
- Dynamically generated classes cannot see a needed dependency, or Mockito cannot instrument the class under the active configuration.

**Preferred fix:** unify the definition source for interfaces/DTOs crossing boundaries so participating classloaders **share the exact same type identity**. If plugins share an SPI, place the interface in a shared module/library loaded by a common loader visible to all sides, rather than bundling duplicate copies of the SPI inside each plugin.

There is no magic rule that "adding `--add-opens` fixes classloader errors": `--add-opens` addresses **reflective access across module boundaries**, not merging two `Class<?>` objects from separate loaders.

## 8. What Boundaries Does the Java Platform Module System Add?

Since Java 9, JPMS defines **named modules** via `module-info.java`. Modules declare dependencies and specify which packages are exposed externally.

For example:

```java
// src/main/java/module-info.java
module com.acme.checkout {
    exports com.acme.checkout.api;
}
```

Suppose the module contains:

```text
com.acme.checkout
├── com.acme.checkout.api          (public API, exported)
└── com.acme.checkout.internal     (implementation, neither exported nor opened)
```

A `public` class inside `com.acme.checkout.internal` **is not automatically accessible to other modules** simply because it is declared `public`. Its package must be exported appropriately and the caller must establish readability.

Conversely, an exported package **does not turn `private` or package-private members into `public`**. JPMS is an **additional** access-control layer; it does not erase standard Java visibility rules.

### Named Modules vs. Unnamed Modules

- Code on the **module path** can be organized into **named modules** via `module-info.java`.
- Code placed on the traditional **classpath** belongs to one or more **unnamed modules** (associated with classloaders), with different access semantics than named modules.
- A module may be declared as an *open module*, though opening every package to reflection is a broad choice and should not be the default for applications.

Consequently, a test that passes on the classpath is not guaranteed to run unchanged when moved onto the module path.

## 9. `requires`, `exports`, and `opens`: Three Concepts Not to Confuse

| Directive | Purpose | What It Does NOT Automatically Do |
| --- | --- | --- |
| `requires other.module;` | Current module **reads** another module | Does not expose all packages of the target module |
| `exports com.acme.api;` | Grants other modules Java API access to **public types** in the package | Does not permit deep reflection on private fields |
| `exports com.acme.api to friend.module;` | Qualified export to the listed module | Does not expose the package to other modules |
| `opens com.acme.internal;` | Permits **deep reflection** into the package at runtime under appropriate rules | Does not grant compile-time/source access like `exports` |
| `opens com.acme.internal to test.module;` | Opens the package for reflection to a specific target module | Does not open to arbitrary callers |
| `open module com.acme.checkout { ... }` | Opens all packages of the module for reflection | Does not turn `private` into `public` in Java syntax |

Illustrative `module-info` example (referenced module names must exist at runtime):

```java
module com.acme.checkout {
    exports com.acme.checkout.api;

    // Illustrative only when reflective test access is genuinely required:
    opens com.acme.checkout.internal to com.acme.checkout.tests;
}
```

`exports` is for normal public API access; `opens` is for cases where frameworks use reflection to bypass encapsulation. Allowing `setAccessible(true)` via `opens` does not make a direct source statement like `new InternalClass()` from another package or module compile.

**Remember:** to use a `public` API in another module, the caller must **read the owning module** and the package must be **exported** to the caller; to use deep reflection on non-public types or members, the package must be **opened** to the reflecting module.

## 10. Why Can JUnit 5 or Mockito Hit JPMS Barriers?

JUnit 5 commonly instantiates test classes, discovers `@Test` methods, and drives lifecycle/extensions via reflection. Mockito creates mocks, instruments classes, injects `@Mock` fields, or supports mechanisms like spies and constructor mocking.

When packages containing tests or production code reside in named modules **not opened as required by frameworks**, failures can occur during test discovery, fixture setup, or mock creation.

Common symptom:

```text
java.lang.reflect.InaccessibleObjectException:
  Unable to make ... accessible:
  module ... does not "opens ..." to ...
```

Or a Mockito message such as:

```text
MockitoException: Cannot mock this class
```

**Do not conclude every Mockito error is an `opens` problem.** "Cannot mock this class" can also stem from the mock maker, Byte Buddy/agent, classloaders, JVM constraints, type characteristics, or instrumentation limits. Always inspect the **root cause (`Caused by`)** before altering flags.

Conversely, if the compiler reports a package-private type is invisible, adding `opens` will not fix it: that is a **Java access** or source/module layout issue.

## 11. Same Package in JPMS: Different From Same Package on the Classpath

Consider:

```text
Production named module: com.acme.checkout
  com.acme.checkout.internal.QuoteService

Test named module: com.acme.checkout.tests
  com.acme.checkout.internal.QuoteServiceTest
```

Even though both sources declare `package com.acme.checkout.internal;`, they **should not be treated as a single runtime package** when living in two separate named modules. JPMS restricts **split packages** across module resolution; designing tests as "same package in a separate module" easily triggers compilation or module-resolution failures.

Two distinct strategies:

**Strategy A — Tests Inside the Same Module via Patching**

- Build/test tools can compile or attach test classes as an **extension of the production module**.
- `--patch-module` is a JVM/toolchain mechanism to merge classes/resources from a path into a named module.
- Once tests belong to the right module, package-private access can work according to the corresponding compilation/runtime configuration.
- Test frameworks and mocking libraries still require appropriate readability/openness relationships.

**Strategy B — Tests as an Independent Module via Public API**

- Tests import only `exports` packages and use public ports, constructors, or factories intended for consumers.
- Do not try to bypass package-private boundaries in another module merely by matching test package names.
- Use integration/contract tests to verify public boundaries across modules.

Neither option fits every project universally. Internal unit tests often fit module patching; cross-module contract tests generally belong on the public API.

## 12. Four Common JVM/Toolchain Options When Testing With JPMS

| Option | Primary Effect | Limitations |
| --- | --- | --- |
| `--patch-module MOD=PATH` | Adds classes/resources from path into a named module during the given phase | Does not automatically grant readability/reflection to every test framework |
| `--add-reads MOD=OTHER` | Adds a **module read** relationship | Does not export or open OTHER's packages |
| `--add-exports MOD/PACKAGE=TARGET` | Exports package to an extra target for public API access | Does not open private members to deep reflection |
| `--add-opens MOD/PACKAGE=TARGET` | Opens package for **runtime deep reflection** | Does not make private/package-private members public in source code |

**Syntax illustration examples**, not complete run commands for every project:

```text
--add-opens com.acme.checkout/com.acme.checkout.internal=ALL-UNNAMED
--add-exports com.acme.checkout/com.acme.checkout.api=ALL-UNNAMED
--add-reads com.acme.checkout=ALL-UNNAMED
--patch-module com.acme.checkout=build/classes/java/test
```

Here `ALL-UNNAMED` refers to **unnamed modules**. If JUnit/Mockito or test code runs as a **named module**, the target must match the **actual module name** rather than assuming `ALL-UNNAMED` applies.

The lines above are **independent flag examples**, not advice to turn on all four for a single test run. `build/classes/java/test` merely illustrates one possible build output layout; Maven, Gradle, and IDEs each have their own layouts and orchestration. Adding `--patch-module` at runtime also does not substitute for **compiling** tests with the right module configuration.

### When to Use Which Flag?

1. Test source cannot access a package-private type → check **same package and how tests are attached to the module**, rather than blindly opening reflection.
2. Test module cannot read the production module → check `requires`/`--add-reads`.
3. Test needs to call a public API in an unexported package → check `exports`/`--add-exports` and ensure readability.
4. Framework uses reflection on non-public members and the JVM denies it → check `opens`/`--add-opens` for the **exact package and target module**.
5. Type identity/classloader error → check dependency graph and classloaders instead of treating module flags as a cure-all.

**Principle of least privilege:** open **only the specific package to the exact caller that needs it**, and only when genuinely necessary. Do not start with `--add-opens java.base/java.lang=ALL-UNNAMED` or a blanket `open module` just to silence an undiagnosed error.

## 13. Example Designing Public Ports to Avoid Opening Internals

If a component must be invoked from another module, a clean design exposes the **contract** publicly while keeping implementations internal:

```java
// com/acme/billing/api/TaxPort.java
package com.acme.billing.api;

public interface TaxPort {
    long taxFor(String region, long subtotalVnd);
}
```

```java
// com/acme/billing/api/BillingService.java
package com.acme.billing.api;

public final class BillingService {
    private final TaxPort taxes;

    public BillingService(TaxPort taxes) {
        this.taxes = java.util.Objects.requireNonNull(taxes);
    }

    public long total(String region, long subtotalVnd) {
        if (region == null || region.isBlank() || subtotalVnd <= 0) {
            throw new IllegalArgumentException("Invalid data");
        }
        return Math.addExact(
                subtotalVnd, taxes.taxFor(region, subtotalVnd));
    }
}
```

Production module:

```java
module com.acme.billing {
    exports com.acme.billing.api;
}
```

Tests in another module (configured to read `com.acme.billing`) can use the public API:

```java
package com.acme.billing.tests;

import com.acme.billing.api.BillingService;
import com.acme.billing.api.TaxPort;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class BillingServiceContractTest {
    @Test
    void tinhGiaQuaPublicPort() {
        TaxPort taxes = mock(TaxPort.class);
        BillingService service = new BillingService(taxes);
        when(taxes.taxFor("VN", 100_000L)).thenReturn(10_000L);

        assertEquals(110_000L, service.total("VN", 100_000L));
    }
}
```

This example **does not require tests to access `private` fields or internal methods** of `BillingService`. It verifies the public contract with a real SUT and a boundary mock. This is usually the most maintainable style in multi-module projects.

That does not mean every interface must become `public` purely for unit testing. Follow **actual architectural usage**: internal unit tests can use package-private visibility and module patching; cross-module communication should expose explicit public/exported APIs.

## 14. Mockito Does Not Erase Language Visibility Rules

Common misconceptions:

| Claim | Accurate Assessment |
| --- | --- |
| "If Mockito can mock a class, tests can call all private methods." | **False.** Java access rules and Mockito mockability are separate concerns. |
| "Putting tests in a package with a similar name to production is enough." | **False.** Package names must match identically; classloaders and modules also govern runtime behavior. |
| "`exports` lets frameworks call `setAccessible(true)` on any private field." | **False.** Deep reflection requires appropriate openness. |
| "`opens` lets the compiler accept a package-private type from another module." | **False.** Opening does not equate to exporting or changing access modifiers. |
| "Two classes with the same `getName()` can definitely be cast to each other." | **False.** Defining classloaders and type identity must match. |
| "`@InjectMocks` bypasses all module restrictions." | **False.** That annotation does not replace required access or reflection permissions. |
| "A mock maker supporting `final` can mock any type." | **False.** Runtime, mock maker, instrumentation, module, and API limits still apply. |

Mockito supports different mocking mechanisms depending on configuration and version. Some mechanisms handle `final`, static methods, or constructor interception; none of them **should serve as a substitute** for clean dependency separation. When errors occur, identify the **exact active mock maker** and inspect the root cause instead of guessing from exception names alone.

## 15. Diagnosing Problems Through Three Question Groups

### 15.1. Compile/Access Errors Before Tests Run

Example:

```text
TaxGateway is not public in com.acme.billing;
cannot be accessed from outside package
```

Ask:

- Does the test declare `package com.acme.billing;` identically?
- Is the constructor/method package-private or `private`?
- Is the test accidentally in a subpackage like `com.acme.billing.test`?
- Are main and test sources compiled under the right module configuration?

**Fix:** align the test in the right package/module, or expose a public API if it represents an external contract. Never use reflection solely to work around an unclear API boundary.

### 15.2. Runtime Classloader/Type Identity Errors

Example error categories:

```text
ClassCastException
LinkageError: loader constraint violation
ClassNotFoundException / NoClassDefFoundError
```

Ask:

- Are two JAR copies supplying the same class/interface?
- Does a plugin, test runner, or application server use its own classloader?
- Is the `Class<?>` expected by the constructor/service identical to the one mocked by the test?
- Is there a transitive dependency conflict or shading/relocation issue?

**Fix:** unify the shared API artifact and classloader relationships, remove duplicate dependencies, and use consistent classloaders; do not try to patch around it with matchers or forced casts.

### 15.3. Module/Reflection Errors

Example:

```text
InaccessibleObjectException:
module com.acme.billing does not "opens com.acme.billing.internal"
to unnamed module ...
```

Ask:

- Which package was denied access?
- **Which module** owns that package?
- Does the **caller** performing reflection live in a named or unnamed module?
- Is `exports` needed for public API calls, or `opens` for framework reflection?
- Is `--patch-module`/`--add-reads` required in the test configuration?

**Fix:** open the specific package to the specific caller, or adjust test design to avoid reflecting into internal implementation details. Do not add broad `--add-opens` flags without reading the error message first.

## 16. A Diagnostic Helper When Mockito Does Not Recognize a Type Properly

Inside a Mockito test fixture, you can log runtime details of a type and its mock:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;

TaxGateway gateway = mock(TaxGateway.class);
Class<?> contract = TaxGateway.class;
Class<?> generated = gateway.getClass();

System.out.println("contract.name = " + contract.getName());
System.out.println("contract.loader = " + contract.getClassLoader());
System.out.println("contract.module = " + contract.getModule());
System.out.println("mock.name = " + generated.getName());
System.out.println("mock.loader = " + generated.getClassLoader());
System.out.println("mock.module = " + generated.getModule());

assertTrue(contract.isInstance(gateway));
```

**Do not automatically assume the mock and contract must share the same `getClassLoader()`:** mock makers can generate subclasses/proxies using separate loaders, so the generated mock class's loader may differ. What matters is that the JVM confirms `contract.isInstance(gateway)` and the service receives an object satisfying the contract.

To check the parameter type expected by the service:

```java
Class<?> expectedParameter =
        QuoteService.class.getDeclaredConstructors()[0]
                .getParameterTypes()[0];

assertSame(TaxGateway.class, expectedParameter);
```

This assumes `QuoteService` has **one constructor** as in Section 4; if a class has multiple constructors, look up the exact signature instead of index `0`. Statically import `org.junit.jupiter.api.Assertions.assertSame`.

Use logging only while diagnosing environment issues; avoid adding reflection assertions into healthy business unit tests.

## 17. Pitfalls Combining JPMS With Reflection or Instrumentation

### 17.1. Do Not Open Production Packages Solely to Test Private Helpers

If a unit test can only guard a formula by reflecting on a private method, consider:

- Testing through intentionally designed **public/package-private behavior**.
- Extracting pure calculations into a testable collaborator or function.
- Injecting external ports and using Mockito at dependency boundaries.

Opening modules broadly exposes internals to other code without proportional testing value.

### 17.2. Do Not Fix Every Error With `@InjectMocks`

`@InjectMocks` helps wire dependencies in some cases using its constructor/field/setter selection rules; it does not guarantee every path gets injected or that module access is permitted. When diagnosing problems, an explicit constructor call such as `new QuoteService(taxes)` is far clearer.

### 17.3. Do Not Assume Every Type Is Mockable on Every JDK

Mockability of `final` classes, records, sealed interfaces, or specialized types depends on the mock maker and environment. Prefer **real value objects** for records/DTOs and mock interfaces representing external dependencies.

When encountering Byte Buddy or agent errors, inspect `Caused by` and JVM/mock maker details. Enabling the inline mock maker may depend on instrumentation support and compatibility with the active runtime; exact requirements vary by version.

### 17.4. Never Use `--add-opens` as a Classloader Fix

If two types were defined by separate loaders, opening a package alters only **reflection permissions**, not type identity. Inspect the dependency graph, classloader delegation, classpath/module-path layout, and how SPIs are shared.

### 17.5. Tests Pass in the IDE Yet Fail in CI

IDEs, Maven, Gradle, and CI can differ across:

- Classpath versus module path;
- JAR ordering or versions;
- `--patch-module`, `--add-opens`, `--add-reads` configuration;
- JDK version, test runner plugins, and Mockito/mock maker;
- Classloader isolation or forked test JVMs.

Compare the **actual Java command lines** and **root causes** rather than staring only at test source code. Keep test configuration managed consistently in the build rather than local-only IDE flags.

## 18. Checklist for Design Choices and Troubleshooting

| Situation | Preferred Practice |
| --- | --- |
| Testing package-private classes on the classpath | Place tests in the **exact same package**, inject mocks via constructor |
| Testing a public contract from another module | Use `exports` APIs and ensure module readability |
| Internal tests for a named module | Configure build-managed test/module patching; open packages only if frameworks require it |
| Test tries to read private fields via reflection | Prefer behavior testing; if unavoidable, open only the exact package/target |
| `ClassCastException` with identical type names | Check `Class<?>`, defining classloaders, duplicate JARs, modules |
| Mockito reports it cannot mock a type | Inspect cause, mock maker, JDK, type, and module access |
| A private helper is hard to test | Extract logic or inject ports rather than defaulting to spies/reflection |
| Tests require many JPMS flags just to run | Revisit module architecture and test runner setup before adding more |

An effective workflow:

1. **Read the first error and root cause.** Classify it as compile/access, classloader, module/reflection, or mock maker.
2. **Verify actual types and packages.** Remember subpackages carry no special access privileges.
3. **Check runtime classloaders/modules** when failures happen only at runtime.
4. **Find the right API boundary.** Test through real services with mocked ports whenever possible.
5. **Add only minimal flags/module directives** backed by clear evidence of which package/target needs them.
6. **Keep unit tests behavior-focused:** assert outcomes and verify business interactions rather than checking classloader details in every test.

## 19. Practice Exercises

### Exercise A — Package-Private Access and Mockito

Given package `com.example.orders` with package-private `OrderService` and `OrderRepository`. `OrderService.create(id)` must call `OrderRepository.insert(id)` and return a success status.

1. Write a JUnit 5 test in package `com.example.orders`, inject `@Mock OrderRepository` via constructor, assert the result, and call `verify(...)`.
2. Move the test file to `com.example.orders.test`. Predict which compile error occurs without changing access modifiers.
3. Propose two solutions: moving the test back to the same package, or designing an appropriate public API if external-package consumers genuinely need to call it.
4. If the code uses named modules, explain why "the same `package` line across two separate modules" is not guaranteed to work.

### Exercise B — Reading a JPMS Error Message

Suppose the test runner reports:

```text
module com.example.orders does not "opens com.example.orders.internal"
to unnamed module ...
```

Identify:

- Which package was denied access?
- Which module owns the package?
- Does the caller belong to a named or unnamed module?
- If runtime reflection is mandatory, which flag **could** resolve that exact boundary?
- Why is `--add-exports` not a full substitute for `--add-opens`?

Syntax hint for **an unnamed-module caller**:

```text
--add-opens com.example.orders/com.example.orders.internal=ALL-UNNAMED
```

Do not apply this flag when the real mistake is Java source calling a package-private class from another package.

### Exercise C — Classloaders and Type Identity

A plugin returns an `Object` whose `getClass().getName()` is `"com.example.spi.Command"`. A service tries casting it to `com.example.spi.Command` and throws `ClassCastException`.

1. Why do identical names not prove identical types?
2. Write down the diagnostics to log for the **required type** and the **actual object**: `Class<?>`, defining classloader, module.
3. Why does adding `--add-opens` fail to unify two `Class<?>` objects?
4. How should SPI interfaces/DTOs be shared across classloaders to avoid duplicate type packaging?

### Exercise D — Choosing the Right Test Level

`CheckoutService` has a private discount helper, a repository, and a publisher. Current tests use reflection to call the private method, requiring module opens and static helper mocking.

Refactor on paper: extract the discount calculation into **pure logic with clear inputs** used by the real service, while injecting repository/publisher via ports. Design two test groups:

- Unit tests for pure calculation: assert values and boundaries without Mockito.
- Orchestration unit tests: mock both ports, assert outcomes, and verify event publishing without reflecting on private helpers.

Explain when `--add-opens` becomes **no longer necessary** after refactoring.

## 20. Summary

**Packages, classloaders, and JPMS guard three distinct aspects of a Java system.** Packages/access modifiers govern which code may call members; classloaders form part of **runtime type identity**; JPMS adds readability, exports, and openness between named modules.

With Mockito, prefer **real services + mocking only boundary dependencies**, use intentionally designed APIs or package-private access, and configure module/reflective access only when the environment genuinely requires it. When errors arise, avoid guessing "Mockito is broken": pinpoint whether the issue lies in **Java access**, **classloaders**, **modules**, or the **mock maker**, and fix the right boundary layer.

Designing this way keeps unit tests runnable in your current build environment while minimizing coupling to framework internals across JDK upgrades, module reorganizations, or application refactoring.
