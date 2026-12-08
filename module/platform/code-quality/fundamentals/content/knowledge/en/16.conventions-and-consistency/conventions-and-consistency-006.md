# Rules Suited to Language Version and Module Kind

## 1. Lesson Objectives

In the **Conventions and Consistency** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we examine how to establish Java coding rules **suited to the language version, runtime environment, and module role**. Good conventions do more than make files look alike: they help code compile on supported environments, express dependency boundaries properly, and uphold contracts used by other components.

The module's goal is **understanding the properties that determine whether source code is reliable, understandable, and changeable**. A convention chosen for the wrong context can prevent a library from running on a customer's JDK, expose internal classes, or force an entire application into overly complex structures. Conversely, well-scoped conventions create **meaningful** consistency instead of forcing every file to look identical regardless of its job.

After this lesson, you can:

- Distinguish **Java syntax version**, **standard library API**, **compiling JDK**, and **runtime JVM**.
- Explain why rules for `record`, `sealed`, `var`, or newer APIs must align with the target Java release.
- Distinguish modules by **build tool**, **JPMS**, and **architectural responsibility**.
- Choose suitable conventions for shared libraries, deployable applications, integration adapters, and test code.
- Read a Java 17 example of a library with a public contract and internal implementation, paired with behavioral tests.
- Determine when to enforce repository-wide rules and when scoped, justified exceptions are needed.

## 2. Two Questions to Answer Before Choosing a Convention

Before proposing "from now on every data class uses `record`" or "every package must be `exports`-ed", you must know:

1. **What Java version and environment must the code run on?** Which JDK compiles it, which bytecode and standard APIs are allowed, and which JVM must run it?
2. **What kind of module does the code belong to?** A shared public library, a standalone deployable application, a framework-dependent adapter, test code, or a JPMS named module?

For example, Java 17 supports `record`, yet a library targeting Java 11 **cannot** put `record` in its public API and expect Java 11 consumers to use it normally. Conversely, when an entire application reliably runs on Java 17, banning all `record`s just because another module in the repository still supports Java 11 can make code unnecessarily verbose and harder to read.

Likewise, a rule like "no framework annotations in domain models" helps a **pure calculation library**, whereas an **HTTP/JSON integration adapter** exists specifically to interact with frameworks and external contracts. You need to know the boundary before judging whether code is consistent.

| Decision axis | Examples to confirm | Impact on conventions |
| --- | --- | --- |
| **Language level** | Java 11, 17, or 21? | Permitted syntax, types, and language features. |
| **JDK API level** | Standard APIs from which Java release? | Whether standard library classes/methods exist on target runtime. |
| **Build/runtime environment** | Compiling with a newer JDK for an older runtime? | Requires release flags and real compatibility checks. |
| **Module kind** | Library, application, adapter, test | Different rules for public APIs, DI, resources, and frameworks. |
| **Module boundary** | Build subproject or JPMS named module? | How dependencies, package exports, and encapsulation are expressed. |
| **Release lifecycle** | Shared library or single-deployment app? | Degree of API compatibility protection, upgrade policy, and versioning. |

## 3. Conventions Must Match the Target Java Version

### 3.1. Significant Feature Milestones

| Java version | Examples of features available in that version | Implications for conventions |
| --- | --- | --- |
| **Java 8** | Lambdas, method references, Stream API | Choose loops or streams based on readability and task. |
| **Java 11** | `var` for local variables (from Java 10); standard HTTP Client in Java 11 | A project targeting Java 11 can use these features but not `record` yet. |
| **Java 17** | `record` (finalized in Java 16), `sealed` (finalized in Java 17), pattern matching for `instanceof` (finalized in Java 16) | Can simplify value models and type hierarchies where semantically fitting. |
| **Java 21** | Virtual threads, pattern matching for `switch` (finalized in Java 21) | Use only in code whose target environment actually supports them. |

The table illustrates capabilities **permitted by version**, not a claim that using newer features is always better.

For instance, `record` fits value data types that do not need components mutated after construction. It is **not automatically deeply immutable** if it holds mutable objects. Using `record` for an entity with complex lifecycle and internal state changes just because "we're on Java 17" can obscure the model.

Similarly, `sealed` helps when a domain truly has a closed set of variant types. There is no need to make every shared interface `sealed` if the application must allow new adapters supplied by other modules.

### 3.2. Do Not Confuse Compiler Version With Compatibility Target

Running `java -version` on a developer machine shows what Java version is installed there; it does **not** confirm what version the product must support. When building with a newer JDK, code can accidentally use syntax or APIs absent on older runtimes.

For `javac` supporting `--release`, setting:

```text
javac --release 17 ...
```

compiles code targeting the language level, bytecode, and standard API surface of **Java 17**. This is an **illustrative compiler option example**, not a build command for the current repository. Build tools like Maven or Gradle typically offer corresponding toolchain/release configuration.

`--release` also **does not by itself guarantee the whole application runs properly**: dependencies may target newer versions; runtime configuration, native code, JPMS, OS details, and integration behavior still need testing in the target environment.

Align on **each artifact's compatibility level** and enforce it in CI. Never let a build file specify Java 11 while the style guide assumes `record` or Java 17-only APIs.

### 3.3. Preview Features Need Explicit Policy

Some syntax appears as **preview** before becoming permanent. A rule like "we're on this JDK so any feature is fair game" is unsafe: preview features may require special compile/run flags, change semantics across releases, and raise upgrade costs.

For libraries shared across projects, a prudent policy is **never putting preview features in public contracts** without clear rationale and compatibility commitments. For controlled experimental apps, a team might allow preview features within a defined scope, documenting enabling flags and upgrade steps. Rules should reflect **deployment lifecycle**, not just the appeal of shiny syntax.

## 4. "Module" Can Mean Several Things

The word *module* in Java projects can refer to different concepts. Confusing them leads to unworkable conventions.

### 4.1. Build-Tool Modules

A **Maven module** or **Gradle subproject** is a unit of build configuration, dependencies, and artifacts in that tool. For instance, a repository may have subprojects `shipping-core`, `shipping-adapter-db`, and `shop-app`.

They can target different compatibility levels if the release process permits. **Having multiple Gradle subprojects does not mean they are all JPMS named modules.**

### 4.2. Modules Under Java Platform Module System (JPMS)

Introduced in Java 9, JPMS uses `module-info.java` descriptors to declare a **named module**, which modules it depends on (`requires`), and which packages it exposes (`exports`). An unexported package is not accessible as public API from another named module under standard module-path rules.

JPMS is a **Java compile-time and runtime mechanism**, not merely directory layout. Running on the **classpath** versus the **module path** enforces different encapsulation rules; simply having `module-info.java` does not prove every deployment environment enforces JPMS boundaries.

Beyond `exports`, frameworks using reflection may need `opens` on specific packages. Open only packages that actually need it; do not open an entire module because of a single reflection error without investigating the cause.

### 4.3. Modules by Architectural Responsibility

In design, *module* can also mean a slice responsible for a group of behaviors: **domain**, **application service**, **adapter**, **API contract**, **test support**. These boundaries **may** coincide with subprojects or named modules, though they do not have to.

For instance, a simple library with `api` and `internal` packages inside one artifact can still have crisp responsibilities. Conversely, splitting into ten subprojects does not guarantee dependencies point in the right direction.

| Concept | Representation or mechanism | Central question |
| --- | --- | --- |
| Build subproject | Maven/Gradle | Which artifacts are built and published? |
| JPMS named module | `module-info.java`, module path | Which modules may read/depend on others; which packages are exported/opened? |
| Logical/architectural module | Packages, APIs, code structure, dependency rules | Which responsibilities belong together, and what may know about what? |

**Good conventions must state which kind of module they govern.** A rule like "every module must have `module-info.java`" only makes sense if the project genuinely adopts JPMS and has compatibility plans for its libraries and frameworks.

## 5. Conventions by Module Role

A repository can hold diverse component types while sharing a set of **common principles**: meaningful names, contractual error handling, purposeful tests, and consistent formatting. **Specific rules** should vary when a component's reason to exist differs.

| Role | Primary priority | Fitting conventions | What not to impose mechanically |
| --- | --- | --- | --- |
| **Shared library/API** | Stable contract, compatibility, minimal unnecessary dependencies | Export only needed types; document input/output/errors; control minimum supported Java version | Using new syntax that breaks older consumers just to save lines |
| **Domain/core** | Express business rules accurately; easy to test independently | Favor meaningful types and functions; limit I/O/framework dependencies unless needed | Forcing every domain class to extend a framework base class |
| **Deployable application** | Wire components, configuration, and end-to-end behavior | Clear composition root; manage lifecycles, timeouts, logs/metrics | Demanding public-library API stability for every internal helper |
| **Integration adapter** | External protocol/framework compatibility | Keep payload shapes at boundaries; map to internal contracts; clarify errors and resources | Banning all framework annotations or framework-specific types |
| **Test code** | Produce repeatable, readable evidence | Behavioral test names; deterministic data; scoped fakes/fixtures | Requiring fixtures or test helpers to maintain library-grade API stability |
| **Generated code** | Match generator and source contract format | Fix generator/templates or generation workflow when needed | Hand-editing generated files only for the next build to overwrite them |

**Consistency is not absolute sameness.** A shared library and an application consuming it can share code-style standards while having **different Java targets**, **different compatibility requirements**, and **different framework boundaries**. Express exceptions as scoped policies rather than "each team does whatever it wants".

## 6. Java 17 Example: Library Contract and Internal Implementation

Suppose a team builds a **shipping fee library** shared by several applications. Applications may see input requirements and quote outputs, without needing to know where the free-shipping threshold sits.

Constraints of the example:

- The library artifact targets **Java 17**.
- Currency unit is **whole VND**, represented as `long`.
- `subtotalVnd` is non-negative. Below **500,000 VND**, regular customers pay **30,000 VND** and members pay **15,000 VND**; 500,000 VND or above is free.
- Total equals merchandise subtotal plus fee; `long` addition overflow must be caught.
- Only the `api` package is the contract for other applications; calculation specifics are **internal details**.

This is an example separating **published API** from **implementation**, not a mandate that every small app must build this exact layout.

### 6.1. Public Data Types Using Stable Java 17 Features

```java
// com/example/shop/shipping/api/ShippingRequest.java
package com.example.shop.shipping.api;

public record ShippingRequest(long subtotalVnd, boolean member) {
    public ShippingRequest {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "subtotalVnd must not be negative");
        }
    }
}
```

```java
// com/example/shop/shipping/api/ShippingQuote.java
package com.example.shop.shipping.api;

public record ShippingQuote(
        long subtotalVnd, long shippingFeeVnd, long totalVnd) {
    public ShippingQuote {
        if (subtotalVnd < 0 || shippingFeeVnd < 0) {
            throw new IllegalArgumentException(
                    "subtotal and shipping fee must be non-negative");
        }
        if (Math.addExact(subtotalVnd, shippingFeeVnd) != totalVnd) {
            throw new IllegalArgumentException(
                    "totalVnd must equal subtotalVnd + shippingFeeVnd");
        }
    }
}
```

`record` in Java 17 expresses components clearly and supplies accessors, `equals`, `hashCode`, and `toString` based on component values. Compact constructors enforce **contract invariants**. With primitive components in this example, no mutable objects sit inside.

Do not conclude from this that **every public API must be a record**. If data needs partial mutability, specific inheritance, or consuming frameworks demand different rules, evaluate the contract instead of forcing a template.

### 6.2. Fee Rules Inside Library Internals

```java
// com/example/shop/shipping/internal/StandardShippingPolicy.java
package com.example.shop.shipping.internal;

import com.example.shop.shipping.api.ShippingRequest;

public final class StandardShippingPolicy {
    private static final long FREE_FROM_VND = 500_000;
    private static final long MEMBER_FEE_VND = 15_000;
    private static final long REGULAR_FEE_VND = 30_000;

    private StandardShippingPolicy() {}

    public static long feeVnd(ShippingRequest request) {
        if (request.subtotalVnd() >= FREE_FROM_VND) {
            return 0;
        }
        return request.member()
                ? MEMBER_FEE_VND : REGULAR_FEE_VND;
    }
}
```

`StandardShippingPolicy` is declared `public` so classes in `api` can call it across packages. **Java-level `public` does not mean the package must be exported from a JPMS named module.** When the library runs as a named module exporting only `api`, consuming modules cannot directly import classes from `internal` under standard JPMS boundaries.

In classpath-only projects, `exports` boundaries are not enforced the same way; thus the `internal` package still relies on **conventions and dependency discipline**. Never treat a package named `internal` as a security boundary or complete class-hiding mechanism.

### 6.3. Public API With a Clear Responsibility

```java
// com/example/shop/shipping/api/ShippingQuotes.java
package com.example.shop.shipping.api;

import java.util.Objects;
import com.example.shop.shipping.internal.StandardShippingPolicy;

public final class ShippingQuotes {
    private ShippingQuotes() {}

    public static ShippingQuote quote(ShippingRequest request) {
        Objects.requireNonNull(request, "request");

        long feeVnd = StandardShippingPolicy.feeVnd(request);
        long totalVnd = Math.addExact(request.subtotalVnd(), feeVnd);

        return new ShippingQuote(
                request.subtotalVnd(), feeVnd, totalVnd);
    }
}
```

`ShippingQuotes` exposes the **get quote** capability applications need. It spares callers from instantiating `StandardShippingPolicy` or knowing threshold constants. Input invariants, currency unit, and overflow behavior are clear in the contract.

This is a pure library: synchronous computation with no I/O. If rules later become configurable or fetched over the network, introducing dependencies, caches, or clocks must come with **a new contract for consistency, errors, and evaluation timing**. Never hide new side effects just to preserve an unchanged method signature.

### 6.4. JPMS: Export API, Keep Internals Unexported

If the project actually uses JPMS on the module path, **illustrative** descriptors might look like:

```java
// Library's module-info.java, not a file to create in this lesson
module com.example.shop.shipping {
    exports com.example.shop.shipping.api;
}
```

This module does not declare `exports com.example.shop.shipping.internal;`. A consuming application as a named module can declare:

```java
// Consuming app's module-info.java, shown separately
module com.example.shop.checkout {
    requires com.example.shop.shipping;
}
```

These are **two descriptors in two separate modules**, not placed side-by-side inside one `module-info.java`. The application module uses public types from `api` and cannot depend directly on `internal` under JPMS export rules.

JPMS does not replace good contract design: if `api` returns a type living in an unexported package, callers still hit usage errors. Moreover, frameworks using reflection need `opens` on the right packages; `exports` and `opens` serve different access modes, so never open every package automatically.

## 7. Testing Contracts and Version Boundaries

Within Java 17, JUnit 5 tests can protect business behavior without calling `internal` classes directly. Example:

```java
// ShippingQuotesTest.java in test sources
package com.example.shop.shipping.api;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingQuotesTest {
    @Test
    void standardMemberFeeAppliesBelowThreshold() {
        ShippingQuote result = ShippingQuotes.quote(
                new ShippingRequest(499_999, true));

        assertEquals(
                new ShippingQuote(499_999, 15_000, 514_999),
                result);
    }

    @Test
    void shippingIsFreeAtThreshold() {
        assertEquals(
                new ShippingQuote(500_000, 0, 500_000),
                ShippingQuotes.quote(new ShippingRequest(500_000, false)));
    }

    @Test
    void regularCustomerPaysFeeForEmptySubtotal() {
        assertEquals(
                new ShippingQuote(0, 30_000, 30_000),
                ShippingQuotes.quote(new ShippingRequest(0, false)));
    }

    @Test
    void invalidValueAndOverflowAreRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> new ShippingRequest(-1, false));
        assertThrows(ArithmeticException.class,
                () -> new ShippingQuote(Long.MAX_VALUE, 1, 0));
    }
}
```

These tests verify the **499,999/500,000 VND** boundary, regular customer fee, input invariants, and rejecting construction of a `ShippingQuote` whose `long` sum overflows. They do **not** prove complete library compatibility: artifact packaging, build tools, dependencies, and consumption from external modules still need verification.

When tests sit alongside a JPMS named module, running JUnit may require module-path configuration, opening packages to the test runner, or `--patch-module` depending on the build setup. **Do not modify `module-info.java` haphazardly just to make tests run**; design and document a JPMS test policy suited to the project environment.

Specifically, if library consumers require **Java 11**, the `record` example above misses the target. All-green business tests on JDK 17 **do not make Java 17 bytecode or APIs compatible with Java 11**.

## 8. When Java 11 Must Be Supported, Data Representation Rules Change

For a library targeting Java 11, `record` is not supported syntax. An equivalent value type in terms of **data and immutability** can be written as a `final` class with `private final` fields and a validating constructor.

Example **replacing** the Java 17 `ShippingRequest` (do not place two identically named definitions in one artifact):

```java
// ShippingRequest.java - Java 11-compatible variant
package com.example.shop.shipping.api;

public final class ShippingRequest {
    private final long subtotalVnd;
    private final boolean member;

    public ShippingRequest(long subtotalVnd, boolean member) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "subtotalVnd must not be negative");
        }
        this.subtotalVnd = subtotalVnd;
        this.member = member;
    }

    public long subtotalVnd() {
        return subtotalVnd;
    }

    public boolean member() {
        return member;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof ShippingRequest)) return false;
        ShippingRequest that = (ShippingRequest) other;
        return subtotalVnd == that.subtotalVnd
                && member == that.member;
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(subtotalVnd, member);
    }

    @Override
    public String toString() {
        return "ShippingRequest[subtotalVnd=" + subtotalVnd
                + ", member=" + member + "]";
    }
}
```

The accessors are **intentionally named** `subtotalVnd()` and `member()` to mirror `record`'s API, though a Java 11 project that already published a JavaBean with `getSubtotalVnd()`/`isMember()` may have different compatibility constraints. **The public contract dictates which names stay**, not a refactorer's taste.

If moving the entire library down to Java 11, `ShippingQuote` must also be replaced with a Java 11-compatible type; converting `ShippingRequest` alone is not enough. Re-test values, `equals`/`hashCode`, serialization if any, binary API compatibility, and how frameworks use the types.

**Lesson on conventions:** two variants can share the principles **valid values, safe from unintended mutation, clear public names** while **differing in syntax and implementation**. Consistency lives in **guarantees and supported scope**, not necessarily in every file using the same keyword.

## 9. Designing Module-Specific Rules Without Fragmenting the Repository

An effective policy usually has two layers:

### 9.1. Repository-Wide Shared Rules

Examples:

- Names express meaning; avoid obscure abbreviations out of context.
- Formatting is applied automatically using a consistent configuration.
- Every public API defines clear input, output, error, and side-effect contracts.
- Keep secrets out of source and logs; manage resources properly across their lifecycle.
- Tests verify real behavior and critical boundary cases.
- Dependency directions have clear rationale: core domain logic does not pull in frameworks merely because adapters use them.

### 9.2. Explicitly Documented Scoped Exceptions

| Scope | Sensible rule or exception | Reason to document |
| --- | --- | --- |
| `legacy-client-api` targeting Java 11 | Do not use `record`/`sealed` in sources built for Java 11 | Preserve published Java support level. |
| `shipping-core` targeting Java 17 | Can use `record` for values; avoid framework leakage into core | Simplify models and cut dependencies. |
| `web-adapter` | Allow framework annotations, DTOs, and protocol field names at adapter | External framework/API compatibility. |
| `shop-app` | Holds runtime injection, resource, and monitoring wiring | Responsibility of the deployable application. |
| `test-support` | Allows small internal APIs for fakes and fixtures | Supports testing, not a permanent public library. |
| `generated-sources` | Checks focus on generator and output schema | Avoid manual edits overwritten on regeneration. |

Subproject names in the table are **hypothetical examples**, not descriptions of an actual repository layout. What matters is that when someone opens a file, they know **which shared rules apply and which exceptions are permitted in that scope**.

A sound policy avoids two extremes:

1. **One blind standard ignoring context:** accidentally banning useful Java 17 capabilities or breaking Java 11 library compatibility.
2. **Every group inventing its own standards:** identical responsibilities handled with completely different naming, error conventions, and structure, hurting maintainability.

When exceptions become widespread, re-evaluate whether the shared rule has the wrong scope instead of piling up "special cases" nobody remembers.

## 10. Rules Must Be Enforced by Builds, Tools, and Tests

A style guide gains real value when paired with **feedback mechanisms**. Different tools check different classes of rules:

| Mechanism | Can verify | Cannot conclude on its own |
| --- | --- | --- |
| Compiler with proper release flag | Syntax, bytecode, and standard APIs for the Java target | That external dependencies and real environments are compatible. |
| Formatter/linter | Formatting, imports, naming, and selected code rules | Whether module design matches business responsibilities. |
| Static analysis | Selected bug patterns or suspicious constructs | That all APIs or business rules are correct. |
| Dependency/package checks | Selected dependency directions or banned packages | Runtime reflection and full integration behavior. |
| Unit tests | Selected behavior, invariants, boundary cases | Whether the artifact runs on the target JVM or module path. |
| Integration/compatibility tests | Artifact compatibility, JPMS/classpath, frameworks, real dependencies | That every possible combination has been tested. |
| Code review | Whether semantics and exceptions make sense | Automatically catching every defect without evidence. |

A **minimal check suite** for a shared library might include:

1. Build with the published `--release` level to prevent accidental use of newer JDK APIs.
2. Verify dependencies do not require a higher runtime than the library promises.
3. Run unit tests protecting public contracts and boundary cases.
4. Test consuming the artifact from a sample project on the **target runtime** and packaging mode (classpath/JPMS module path).
5. If using JPMS, verify API packages are exported cleanly, internals are inaccessible, and adapter reflection works as configured.
6. Review public API changes and compatibility policy before release.

This is a **suggested workflow**, not a claim that any step ran in this repository. Running builds, automated tests, and runtime checks are separate engineering/QA duties; writing down conventions does not prove overall code quality.

## 11. Upgrading Java Versions or Changing Module Boundaries

Upgrading from Java 11 to Java 17 **should not** just mean bumping a number in the build file and converting classes into records en masse. Clarify:

1. **Which artifacts still need Java 11 support?** If a library serves older consumers, it may stay on Java 11 even as main apps move to Java 17.
2. **Which public APIs are actively consumed?** Switching a class to a record can alter constructors, accessors, inheritance, serialization, or binary compatibility.
3. **Are frameworks and dependencies compatible?** Check bytecode, reflection, annotation processing, and actual runtime behavior.
4. **Which rules should change, and which should stay?** Adopt `record`/`sealed` only where they clarify meaning without breaking contracts.
5. **Module path or classpath?** Moving to JPMS requires designing `requires`, `exports`, `opens`, and testing actual consumption.
6. **Is there regression evidence?** Unit/integration/compatibility tests, canary rollout observation, and rollback readiness.

Do not bundle every big shift into one hard-to-evaluate refactor. Separate **runtime/toolchain upgrades**, **API contract changes**, and **internal restructuring** into evidenced steps when practical.

### Case: An Old Library Needs Compatibility While a New App Wants New Features

You can keep the core library on Java 11 while the Java 17 application uses `record` for its own DTOs and maps to the library contract in an adapter. This is a boundary trade-off: an extra mapping step in exchange for protecting Java 11 users.

Conversely, if all consumers upgrade to Java 17 together and accept public API changes, updating the library may make sense. **The deciding factor is not "Java 17 is newer"**, but each artifact's contract and lifecycle.

## 12. Common Mistakes

**"Developer machines have JDK 21, so every module can use Java 21 features."** False: a module may target 11 or 17; it depends on build configuration and deployment runtime.

**"Using `record` makes every data class deeply immutable."** False: fields referencing mutable collections or objects can still mutate internally; apply contracts and defensive copying where appropriate.

**"Every Gradle subproject needs `module-info.java`."** False: build modules and JPMS named modules are distinct concepts; they can work together yet are not identical.

**"Naming a package `internal` guarantees nobody can use it."** False: a package name states intent, not access control on the classpath. JPMS on the module path enforces exports, yet still requires proper design and configuration.

**"Both libraries and adapters should ban all framework dependencies."** Unreasonable: adapters exist to encapsulate framework details; the boundary to guard is preventing frameworks from leaking into core logic that needs no awareness of them.

**"Enable all preview features to keep code shortest."** Can create compatibility and maintenance headaches, especially across public APIs or diverse runtimes.

**"Passing format and lint means the module is well designed."** Tools check presentation and selected patterns; they do not confirm dependency direction, business contracts, or multi-environment compatibility.

**"Upgrading the JDK just means modernizing syntax."** You can inadvertently alter public APIs, binary compatibility, or serialization models. Define scope and test compatibility.

**"More style exceptions mean more flexibility."** Unexplained exceptions force maintainers to memorize hidden rules; document scope, owner, and removal conditions.

## 13. Checklist for Reviewing Conventions in a Module

When reviewing a Java change, answer:

1. **Which Java version must the module run on?** Are language level, standard APIs, compiler release, dependencies, and runtime aligned?
2. **Which kind of module is involved?** Build subproject, JPMS named module, library API, application, adapter, or test?
3. **Are language features valid and semantically fitting?** Is `record` used to model a value, or merely to save lines?
4. **Who consumes the contract?** How much compatibility must the public API keep; are internal or framework types leaking?
5. **Are encapsulation boundaries enforced in the real runtime?** If using JPMS, are package exports and reflection handled properly?
6. **Are shared conventions and exceptions clearly stated?** Can a newcomer opening the module tell which rules apply?
7. **Is there verification evidence?** Target compiler/build, unit tests, and artifact consumption checks on the relevant runtime/module path?
8. **Is the change cost justified?** Does it impose abstractions, new syntax, or module mechanisms the problem does not need?

If a principle holds for **all components**, put it in shared rules and automate where possible. If it holds only for **one module kind or Java level**, record its exact scope. This is the foundation of sustainable consistency.

## 14. Practice Exercise

Suppose a repository has three parts:

- **`legacy-payments-api`:** a library used by multiple Java 11 applications; publishes payment input and result classes.
- **`shop-app`:** an application running on Java 17 that calls the payments library and outputs JSON.
- **`shop-app-tests`:** a test suite using JUnit 5 that can construct fake data.

Someone proposes:

> "For consistency, convert all DTOs across all three parts to records, add `module-info.java` to every subproject, and let application classes call the library's `internal` package directly."

Analyze:

1. Which part **cannot** switch to `record` while keeping a Java 11 target?
2. Which parts can use `record` for new data without forcing the legacy public API to change?
3. Why is adding `module-info.java` to every build subproject not necessarily right? What must be tested if JPMS is actually used?
4. Should the application depend directly on the library's `internal` package? If a capability is missing from the public API, how should it be handled?
5. Which tests are needed to verify version compatibility, payment behavior, and artifact consumption?

**Hint:** A library committed to Java 11 cannot use `record` in its Java 11 code; the Java 17 application can use `record` for its own DTOs and map to the library API. JPMS must be chosen based on release model and real runtime execution, not subproject count. Applications should rely on published contracts; if the contract lacks a capability, extend it under compatibility policy rather than reaching into internals. Build for the target release, check dependencies, run contract tests, and verify application consumption on the real runtime.

## 15. Key Takeaways

**Consistency rules must match the Java version and each module's responsibility.** Java 11, 17, and 21 offer different syntax and APIs; libraries, applications, adapters, and tests have different contracts and constraints; build subprojects do not automatically equate to JPMS named modules. Establish **shared principles**, publish **scoped exceptions**, verify compatibility targets, and protect public boundaries with tests. When conventions reflect real context, source code becomes **more understandable, reliable, and changeable without sacrificing essential compatibility**.
