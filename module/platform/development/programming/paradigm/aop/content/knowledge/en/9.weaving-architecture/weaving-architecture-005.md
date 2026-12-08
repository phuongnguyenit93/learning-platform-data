# Intra-Module and Inter-Module Weaving Scope in AOP

**Weaving** is the process of combining **aspect/advice** code into **join points** selected by a **pointcut**. In small applications, it is easy to think "declare an aspect and it applies everywhere." Yet when an application is split into multiple **modules**, the critical question is:

**Which code is placed into weaving scope, on the caller side or the execution side, and which module boundaries can or cannot be crossed by the AOP mechanism?**

An aspect defined in module A does not automatically intercept every call in module B. Even if A can call B's API, the weaving mechanism must still **see the right join point**, be allowed to instrument the required code, compose advice into the artifact/bytecode or pass through an appropriate interceptor, and deliver the woven result into the real runtime.

Two scopes must be distinguished:

- **Intra-module weaving:** the interception point and related executable code reside within the scope of the same code/build/deployment unit you control. It can include internal calls if the tool supports that join point kind and weaving mode.
- **Inter-module weaving:** the pointcut/advice needs to apply at the call boundary from one module to another, or at target execution in a dependent module. Success depends on module structure, artifact distribution, visibility, class loading, and where weaving actually takes place.

> **Knowledge scope:** This article covers general AOP, from fundamentals to advanced weaving organization. Java 17+ is used to illustrate module graphs and interceptor limits. There is no single mandatory module model or AOP engine; point-selection expressions like `module=A` or `execution(B.Service.method)` below are **conceptual notation**, not pointcut syntax usable verbatim in every tool.

## 1. Review: Aspect, Pointcut, Join Point, and Weaving

In the AOP model:

1. **Aspect** encapsulates a cross-cutting concern, such as auditing, tracing, or timing.
2. **Pointcut** is the criterion selecting join points.
3. **Join point** is an interceptable location/event, such as a method call or method execution, depending on the engine.
4. **Advice** is the behavior applied at matching points.
5. **Weaving** is the activity of combining advice with code/program so that behavior actually appears at runtime.

```text
Pointcut + Advice + Target program
                    |
               Weaving process
                    |
                    v
           Program after weaving
                    |
                    v
       Join point matches -> advice executes
```

**A properly written pointcut does not mean advice has been woven.** A class may exist, an annotation may be present, or an interceptor may be created, yet if execution does not pass through it, cross-cutting behavior does not happen.

Weaving can occur at compile time, post-compile, at class load time, or be simulated at runtime boundaries via proxies/interceptors. These mechanisms have **different code and join point scopes**; they are not equivalent names for the same operation.

## 2. "Module" Can Refer to Different Boundaries

The word *module* does not have a single meaning. Before analyzing intra-/inter-module weaving, clarify **which unit** is meant.

| Boundary kind | Example | Consequence for AOP |
| --- | --- | --- |
| **Package** | `com.example.billing` | Name grouping and Java access boundary, not necessarily a build unit |
| **Build module** | A subproject producing a JAR | Has its own artifact and compile workflow; often the unit included in or excluded from weaving |
| **JAR/library** | `billing-api.jar`, `billing-impl.jar` | Code can be packaged separately; weaving must process the JAR containing the relevant join points |
| **Java Platform Module System (JPMS)** | `module com.example.billing { ... }` | Has module descriptor, readability, exports, opens, module path |
| **Class loader domain** | Module/plugin loaded by its own class loader | Access rights and class identity can affect weaving capability |
| **Runtime process/service** | Two services running on separate JVMs | No shared call stack or object graph; local AOP does not automatically weave across processes |

**A package is not automatically a JPMS module.** A JAR is also not necessarily a **named JPMS module**; it may run on the classpath (unnamed module), be an automatic module, or contain `module-info.class`. One build module may contain multiple packages and produce one or more artifacts.

Therefore, "weave in the Billing module" requires further clarification: **weave which classes, which artifacts, at which build step, in which class loader, and which join point kinds**?

### Process Boundaries Are Not Normal Bytecode Weaving Boundaries

If module A calls module B **within the same JVM**, a bytecode instrumentation mechanism can potentially intercept on the appropriate sides. However, if "B" is a service in **another process**, JVM A only has a client/protocol call. Weaving `B.Service.process()` requires intervening in B's artifacts/runtime; it does not appear automatically simply because A was woven.

Tracing can be used across both services and linked via trace context, yet **that is protocol correlation**, not a Java method-call join point stretching across the network.

## 3. Weaving Scope Is a Concrete Code Set, Not a Global Slogan

Let us denote:

- `M`: set of application modules.
- `C(m)`: classes/bytecode belonging to module `m`.
- `W`: set of classes or call sites actually placed into the tool's weaving scope.
- `J(W)`: join points the tool can recognize within that set.
- `P`: pointcut condition.

Points receiving advice lie in principle in the **intersection**:

```text
EligibleJoinPoints = J(W) ∩ Matches(P) ∩ SupportedByEngine
```

This is a **conceptual set model**, not a mandatory runtime formula. Beyond these three conditions, there may also be constraints on class-load timing, visibility, dynamic dispatch, deployment, and interception mechanisms.

### Two Kinds of "Scope" Frequently Conflated

**Matching scope:** how many join points the pointcut describes. For example, selecting all `save(String)` executions within a given set of types.

**Weaving coverage:** the classes, call sites, and execution paths to which the engine can actually apply advice.

A very broad pointcut can still yield low coverage if only one JAR is woven. A tool can instrument the whole application while a very narrow pointcut selects only one method. **You cannot infer coverage solely from the breadth of a pointcut expression.**

## 4. Intra-Module Weaving: Basic Cases

Suppose module `catalog` contains:

```java
// Illustrative code, not a standalone Java file.
class CatalogService {
    void publish(String id) {
        validate(id);
        save(id);
    }

    private void validate(String id) { }

    void save(String id) { }
}
```

Within the same module, at least three events must be distinguished:

- **Execution** of `publish`.
- **Call sites** inside `publish` issuing calls to `validate`, `save`.
- **Execution** of `validate` and `save`.

If an engine supports instrumenting **this class's bytecode** and supports the right join point kinds, it can recognize many of the events above. However, if the mechanism is only an **external proxy around the service**, a call `serviceProxy.publish(...)` can be intercepted, whereas `this.validate(...)` and `this.save(...)` inside the target may go straight to method bodies without returning through the proxy.

**Being in the same module does not guarantee self-invocation receives advice.** That is the difference between **code location** and **interception path**.

### Intra-Module: Convenient, Yet Not Automatically Comprehensive

- Can control the same build pipeline and process multiple classes in one weave pass.
- Can access metadata, bytecode, or type hierarchies more easily when all sit in the same build inputs.
- Can manage shared pointcut configuration within module scope.
- Yet limitations remain for private/static/final methods, synthetic methods, reflection, native methods, and join points unsupported by the engine.
- Classes **not included in `W`** still go unwoven even if they belong to the same build project.

## 5. Inter-Module Weaving: Caller and Callee on Two Sides

Suppose module `checkout` calls module `billing`:

```text
+----------------------------+       +----------------------------+
| Module checkout            |       | Module billing             |
| CheckoutFlow.submit()      |       | InvoiceService.create()    |
|       |                    |       |      ^                     |
|       +--- CALL ---------- +------>+------ EXECUTION ----------|
|                            |       |                            |
+----------------------------+       +----------------------------+
```

The cross-cutting concern can be placed on:

1. **Caller side:** "Every call issued from `checkout` to the billing API must be counted." If selecting a **method call join point**, the site to instrument may lie **in `checkout`'s bytecode**.
2. **Callee side:** "Every execution of `InvoiceService.create` must be audited, regardless of caller." If selecting a **method execution join point**, the site to instrument may lie **in `billing`'s bytecode**.
3. **An intermediary layer:** an internal proxy/API gateway inside the JVM receives calls before reaching the target. Coverage depends on **whether every protected call actually goes through this layer**.

These are three different strategies. Declaring an aspect in module `observability` does not automatically instrument both caller and callee.

### Table of Where to Weave by Goal

| Requirement | Natural observation site | Code typically needing weaving/interception |
| --- | --- | --- |
| Record all calls **from Checkout** to Billing | Method call in checkout | Caller `checkout` |
| Audit every time `Billing.create` actually runs | Method execution in billing | Callee `billing` |
| Observe only APIs passing through a common gateway | Interceptor at gateway | Call path through gateway |
| Track both direct calls and self-invocation | Appropriate execution instrumentation | Instrumented target methods |
| Measure end-to-end duration across network | Client/server instrumentation + context | Both sides separately, linked by protocol metadata |

The table is architectural guidance, **not asserting that every engine supports both call/execution and all method kinds**.

## 6. One Module Defines the Aspect, Another Contains the Target

Suppose:

```text
observability-module
    └── TraceAspect

business-module
    ├── OrderService
    └── InvoiceService
```

There are at least three independent issues:

**(1) Is advice available at weaving time?** The engine needs to locate the aspect/advice definitions and required types. If the aspect sits in an artifact not placed on the proper build/load path, weaving may fail or the produced artifact may fail at runtime.

**(2) Is business bytecode woven?** If the engine processes only `observability-module` without processing `business-module`, **no business execution join points may be transformed**. An aspect in a separate module does not automatically transform classes in the other module.

**(3) Does the runtime load the exact woven result?** A build may produce a woven artifact, yet the runtime loads the original JAR, a stale cache, or classes from another path. This causes the "build reports weave succeeded yet advice never runs" bug.

Separating the aspect module is a good code-organization choice, yet **weaving boundaries** must be configured for the modules containing join points to cover.

### Module Containing Interface Differs from Module Containing Implementation

An API may live in `billing-api` while its implementation lives in `billing-impl`. If a pointcut selects **calls to the interface**, call-issuing code may reside in client modules. If it selects **execution of the implementation**, instrumented classes reside in the implementation module.

Weaving `billing-api` alone is usually **not enough** to weave implementation method bodies residing in another artifact. Interfaces may define contracts while logic bodies sit elsewhere. This is especially critical in layered architectures.

## 7. Weaving Mechanisms and Corresponding Module Scopes

| Mechanism | Timing | Scope to control | Limits to verify |
| --- | --- | --- | --- |
| **Compile-time weaving** | When compiling code | Sources/modules passed to compiler/weaver | Dependency sources/binaries may not be among inputs |
| **Post-compile weaving** | After compiling, before running | Specific classes/JARs transformed | Must deploy the **woven artifact**, not the original |
| **Load-time weaving** | When JVM loads classes | Class loaders, agent, class-selection config | Classes loaded before agent applies may need another mechanism; loader boundaries matter |
| **Runtime proxy/interceptor** | When caller passes through intermediary/hook | Real calls passing through interceptor | Direct calls/self-invocation easily bypass |
| **Build-time generated wrapper** | At build or source generation | APIs and call sites using the wrapper | Wrapper does not automatically replace calls not using it |

**A proxy is not necessarily bytecode weaving.** Proxies help demonstrate interception and call-path scope, but must not be used as proof that the target's method bodies were transformed.

### Compile-Time: Must Feed the Right Modules into the Pipeline

With modules `A` and `B`, if a pointcut selects call sites in A, the compiler/weaver must process A's call-site code. Compiling only B with the aspect without instrumenting the caller does not guarantee call advice in A will exist.

If the pointcut selects execution in B, method executions in B must be instrumented. Some toolchains can read aspects from another artifact; others impose conditions on compilers, plugins, or classpath/module path. The stable principle is: **feed the exact code needing modification into the weaving process**.

### Post-Compile: Controlling Output Artifacts

A pipeline often looks like:

```text
Compile module A -> A.jar
Compile module B -> B.jar
                 |
          Post-compile weave
                 |
          A-woven.jar / B-woven.jar
                 |
          Runtime loads chosen artifacts
```

You do not necessarily need to weave both A and B. Choose based on **the join point kinds needed**. Weaving the wrong artifact or placing originals into runtime can produce unexpected test results. Packaging, shading, JAR signing, or other bytecode transforms must be sequenced consistently in the pipeline.

### Load-Time: Scope Depends on Class Loading

Load-time weaving can intercept when classes are defined by the JVM, provided the agent/transformer is installed in time and classes fall within processing scope. Verification points include:

- Is the transformer invoked for classes in the target module?
- Were classes already defined before the transformer was ready?
- Are there different class loaders / child loaders?
- Is bytecode also modified by another transformer?
- Are module permissions or package `opens` configs required?
- Are certain class types / JDK internals outside permitted scope?

Do not promise that an "LTW switch" will weave every class across the entire JVM.

## 8. Java JPMS Is Not Synonymous with a Weaving Mechanism

**Java Platform Module System (JPMS)**, available since Java 9 and standard in Java 17+, lets you organize **named modules** via `module-info.java`. JPMS governs **module readability** and **package accessibility**; it **does not automatically implement pointcuts or advice**.

Example:

```java
module com.example.core {
    exports com.example.core.api;
}
```

Another module:

```java
module com.example.app {
    requires com.example.core;
}
```

From the JPMS perspective:

- `requires com.example.core` establishes module dependency/readability under proper resolution conditions.
- `exports com.example.core.api` permits access to matching public types/members from modules that read it.
- Unexported implementation packages can still be used **internally** within core; app cannot directly import public classes in unexported packages as public API.
- `opens` is for deep reflective access under module rules. It **differs** from `exports`.
- `open module` or `opens package` does not automatically mean an AOP engine will recognize and weave all classes in the package.
- Adjusting the module graph via runtime flags can alter accessibility, but does not replace weave-point configuration and security policies.

**JPMS is a language/runtime boundary; weaving is an advice-composition mechanism.** The two interact, yet should not be equated.

### How Do `exports` and `opens` Differ?

| Declaration | Primary meaning | Does NOT mean |
| --- | --- | --- |
| `exports p;` | Exposes public API of package `p` to modules reading it | Grants arbitrary reflective access to private members |
| `exports p to q;` | Conditionally exposes public API to module `q` | Exposes public API to all other modules |
| `opens p;` | Allows deep reflection on package `p` at runtime per JPMS rules | Makes package an exported compile-time API |
| `opens p to q;` | Deep reflection restricted to module `q` | Automatically instruments code in `p` |
| `requires q;` | Module needs to read module `q` | All packages of `q` are exported |

A bytecode-manipulating engine may need different permissions than a proxy calling only public interface methods. **Do not blindly add `opens` for whole modules** just "to make AOP work" without a concrete access-permission error and a properly scoped solution.

## 9. Java 17+ Example: Two Real Modules, Proxy Illustrating Interception Boundaries

The following example creates **two JPMS named modules**:

- `com.example.core`: has API and implementation. Package `com.example.core.api` is exported; package `com.example.core.internal` is not exported.
- `com.example.app`: depends on the core module, creates a proxy in front of `PriceService`, and observes calls passing through the proxy.

We verify three paths:

1. `app → proxy → core.quote`: advice is observed at the module boundary.
2. `core.quote → core.basePrice`: internal call does not pass through app's proxy.
3. `app → raw core.quote`: caller calls the target directly, bypassing the proxy.

**Clear distinction:** This is a **runtime interception illustration**, not an example that performed compile-time weaving into core's bytecode. It shows why a module/proxy boundary **does not automatically cover all internal method executions**. A bytecode weaving engine may support a different scope.

### 9.1. Directory Structure

```text
project/
  src/
    com.example.core/
      module-info.java
      com/example/core/api/PriceService.java
      com/example/core/api/Services.java
      com/example/core/internal/DefaultPriceService.java
    com.example.app/
      module-info.java
      com/example/app/Tracing.java
      com/example/app/Main.java
```

Create the exact files below. Files named `module-info.java` are **module descriptors**, not ordinary classes.

### 9.2. `src/com.example.core/module-info.java`

```java
module com.example.core {
    exports com.example.core.api;
}
```

The API package is exported. Implementation package `com.example.core.internal` is unexported, though code inside core still has permission to use internal classes of its own module.

### 9.3. `src/com.example.core/com/example/core/api/PriceService.java`

```java
package com.example.core.api;

public interface PriceService {
    int quote(String sku);
    int basePrice(String sku);
}
```

This is the public contract. Having both `quote` and `basePrice` on the interface does not force an internal call inside the implementation to pass through a proxy; **the proxy is only used if the actual receiver is the proxy**.

### 9.4. `src/com.example.core/com/example/core/api/Services.java`

```java
package com.example.core.api;

import com.example.core.internal.DefaultPriceService;

public final class Services {
    private Services() { }

    public static PriceService create() {
        return new DefaultPriceService();
    }
}
```

The factory instantiates the implementation in the internal package and returns it via the public interface, letting app use the API without importing unexported implementation classes.

### 9.5. `src/com.example.core/com/example/core/internal/DefaultPriceService.java`

```java
package com.example.core.internal;

import com.example.core.api.PriceService;

public final class DefaultPriceService implements PriceService {
    @Override
    public int quote(String sku) {
        System.out.println("core.quote " + sku);
        return basePrice(sku) + 5;
    }

    @Override
    public int basePrice(String sku) {
        System.out.println("core.basePrice " + sku);
        return 10;
    }
}
```

`quote` **calls `basePrice` on itself** within the same object. In this example, that call does not loop back through app's proxy.

### 9.6. `src/com.example.app/module-info.java`

```java
module com.example.app {
    requires com.example.core;
}
```

App reads the core module and accesses exported APIs. There is no need to open internal packages solely to create a proxy over a public interface.

### 9.7. `src/com.example.app/com/example/app/Tracing.java`

```java
package com.example.app;

import com.example.core.api.PriceService;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public final class Tracing {
    private Tracing() { }

    public static PriceService wrap(PriceService target) {
        return (PriceService) Proxy.newProxyInstance(
                PriceService.class.getClassLoader(),
                new Class<?>[] { PriceService.class },
                (proxy, method, args) -> around(method, args, target));
    }

    private static Object around(
            Method method, Object[] args, PriceService target)
            throws Throwable {
        String name = method.getName();
        System.out.println("app.before " + name);

        try {
            Object result = method.invoke(target, args);
            System.out.println("app.after " + name);
            return result;
        } catch (InvocationTargetException e) {
            throw e.getCause();
        }
    }
}
```

This is an interceptor wrapping calls **passing through the proxy**. `around` uses Reflection to forward to the target, preserve the return value, and unwrap any target error from `InvocationTargetException`.

Do not call this "weaving all of core": `Tracing` does not transform `DefaultPriceService` bytecode and does not automatically recognize internal calls.

### 9.8. `src/com.example.app/com/example/app/Main.java`

```java
package com.example.app;

import com.example.core.api.PriceService;
import com.example.core.api.Services;

public class Main {
    public static void main(String[] args) {
        PriceService raw = Services.create();
        PriceService wrapped = Tracing.wrap(raw);

        System.out.println("result " + wrapped.quote("A"));
        System.out.println("result " + wrapped.basePrice("A"));
        System.out.println("result " + raw.quote("A"));
    }
}
```

### 9.9. Compiling and Running

Stand in the `project` directory containing `src`. The commands below use `javac`'s **module source path** feature, with no external libraries needed:

```bash
javac --module-source-path src -d out -m com.example.core,com.example.app
java --module-path out -m com.example.app/com.example.app.Main
```

**Exact standard output:**

```text
app.before quote
core.quote A
core.basePrice A
app.after quote
result 15
app.before basePrice
core.basePrice A
app.after basePrice
result 10
core.quote A
core.basePrice A
result 15
```

These files and commands have been verified with a modern JDK; the code uses features present in **Java 17**. If running from another directory, adjust the relative `src`/`out` paths accordingly.

### 9.10. Analyzing the Three Call Paths

**Path 1 — `wrapped.quote("A")`:** the caller in module app invokes the proxy, so the handler prints `app.before quote`. Then core executes `quote`, internally calls `basePrice`, and prints two `core.*` lines. The handler receives the result and prints `app.after quote`. **There is no `app.before basePrice` inside `quote`** because that is a direct internal call on the target.

**Path 2 — `wrapped.basePrice("A")`:** the app caller makes a separate call through the proxy, so the handler prints `before basePrice`/`after basePrice`. That is a different interception event from the `basePrice` call originating inside `quote`.

**Path 3 — `raw.quote("A")`:** app can still call the interface directly on the target obtained from the factory. The call crosses the module boundary yet **bypasses the proxy**, so no `app.before`/`app.after` lines appear. Module boundaries do not force callers to use an interceptor.

### 9.11. What Changes If Bytecode Is Actually Woven?

If an AOP engine can weave the **execution entry** of `DefaultPriceService.basePrice`, advice can observe both the internal call from `quote` and other direct calls, **provided the right class was woven and execution join points are supported**.

If the engine only weaves **call sites inside app**, it can see expressions `wrapped.quote` or `raw.quote` per criteria, yet **does not automatically see the `basePrice` call site inside core** if core is not woven. If the engine weaves **call sites inside core**, it can observe the internal call `quote → basePrice` if the join point kind matches.

The difference lies in **which code owns the join point**, not where the aspect file is written.

## 10. Diagram of Module Scope and Coverage Capability

```text
                     MODULE APP
             +-------------------------+
             | Main / external callers |
             |     |             |     |
             |     v             |     |
             |  Proxy            |     |
             |     |             |     |
             +-----|-------------|-----+
                   |             |
         inter-module call       | direct call
                   |             |
             +-----v-------------v-----+
             | MODULE CORE             |
             | DefaultPriceService     |
             |     quote()             |
             |        |                |
             |        +--> basePrice() |
             |          intra-module   |
             +-------------------------+
```

If only proxying in app, both paths through the proxy are covered, while direct/internal calls may not be. If weaving target execution in core, execution entry can be covered regardless of caller, provided instrumentation is complete. If weaving call join points of app, impact is mainly on call sites owned by app.

**Do not equate where the concern is implemented with the scope of instrumented points.** An aspect can live in an independent module yet weave points in multiple other modules, or reside in the same module as the target while only a subset of classes is woven.

## 11. Choosing Call or Execution When the Target Is in Another Module?

Suppose three clients `A`, `B`, `C` all call `SharedService.handle` in module `Shared`.

A **call join point** pointcut attaches to call sites owned by clients:

- Weaving caller A: may observe only calls originating from A.
- Weaving caller B: observes correspondingly from B.
- Not weaving caller C: may not observe C's call sites even though it calls the same target.
- If the target calls another method on itself, that call site lies in Shared, not in A/B.

An **execution join point** pointcut attaches to the method defined in Shared:

- Weaving `SharedService.handle` method execution: can observe every execution called by A/B/C, including supported direct paths.
- However, if other implementations or subclasses exist that go unwoven, coverage gaps can remain.
- Execution advice does not automatically know a single static caller; restricting to "only caller A" usually requires additional mechanisms/context.

### Selection Table

| Question to answer | Interception point direction | Reason |
| --- | --- | --- |
| "How many times does module A call API B?" | Call in A, or enforced client boundary | Cares about the call's origin |
| "How many times does B process the operation?" | Execution in B | Cares about the target operation actually running |
| "Are all internal calls in B logged?" | Call sites/executions belonging to B | Caller A does not contain B's internal call sites |
| "Do all clients obey a common limit?" | Trusted execution boundary or unbypassable adapter | Weaving only one client is insufficient |
| "Did a call in A succeed end-to-end?" | Client-side outcome plus B observation when needed | Return/throw at client boundary differs from outcome inside B |

**One call event does not necessarily equal one execution event:** the target might not be entered due to a caller error, around advice might not proceed, or retries might trigger multiple executions. Thus caller-side and callee-side counts can legitimately differ.

## 12. Are Dependent Modules Within the Application's Weaving Authority?

An application may use external libraries or modules available only as binary artifacts. Ability to weave them depends on licensing, artifact modification rights, build/runtime tools, and class-loading mechanisms.

Common cases:

**Application owns B's source and build:** easy to include B in the compile/post-compile weaving pipeline, while still needing to specify module path, resulting artifacts, and tests.

**Application only uses binary JAR B:** some weavers can weave JAR bytecode; others cannot. Verify class-file compatibility, JAR signing, licensing, and testability of transformed builds. Do not conclude "without source, weaving is impossible," nor promise every JAR can be transformed safely.

**Application only calls B's public API via proxy:** can instrument on the client side without modifying B, yet coverage is limited to calls passing through the proxy/adapter. This is not equivalent to weaving B's internal execution.

**B is a JDK runtime module:** intervening in JDK internals faces stricter limits on modules, security, instrumentation, version compatibility, and support. Never use a wildcard weaving the entire JDK by default.

### Independent Compilation and Version Mismatch Risk

Module A may be compiled against an older version of B's API while runtime loads a newer B. A rule based on name/signature/hierarchy may miss or mis-match when the API changes. With bytecode-embedded weaving, there are also risks involving descriptors, bridge methods, and transformation step order.

Treat **artifact version + aspect/weaver version + weaving config + classloader/module graph** as one configuration to be tested together.

## 13. Module Path, Classpath, and Class Loaders

In Java, one application may combine named modules on the **module path** and classpath entries in the **unnamed module**. Supporting this combination depends on actual structure and JPMS constraints.

Checklist when advice does not run:

- Was the target module resolved and loaded from the expected path?
- Is the code running with `--module-path`, or was a JAR accidentally placed on `-classpath`?
- **Which class loader** loaded the class needing weaving?
- Are there **two copies of the same class name** in different loaders?
- Did the runtime load the woven version or the unwoven version?
- Does the module descriptor have proper `requires`/`exports` for application code?
- Are there Reflective API access errors because a package was not properly opened?

**Class identity in the JVM depends on both class name and its defining class loader**, not just the fully qualified name. An aspect configured for a class loaded by loader A must not be assumed equivalent to a same-named class loaded by loader B. This occurs in plugin, container, or hot-reload architectures.

### One Module with Multiple Packages

When a JPMS module contains both `api` and `internal`, exporting `api` does not make every method in `internal` automatically instrumented. Export boundaries govern API access, whereas the weaver selects classes/bytecode per its configuration and runtime capabilities.

### Split Packages and Aspect Organization

JPMS enforces rules avoiding package conflicts between named modules in an appropriate module graph/layer. Do not place aspect classes and target classes in **the same package name across different named modules** assuming Java treats them as one package sharing package-private access. A common practice is placing aspects in their own package and using proper APIs/weaving rather than relying on cross-module package-private access.

## 14. Visibility Is Not Only `public` vs. `private`

There are three distinct permission groups:

1. **Java access rights:** private, package-private, protected, public; in JPMS also readability/exports.
2. **Reflective access rights:** depend on Reflection API, module `opens`, and runtime conditions.
3. **Instrumentation capability:** depends on compiler/weaver, class loaders, transformers, and supported join points.

A `private` method in B cannot be called directly by app A as public API, yet **it can still execute internally**. A given bytecode weaving engine may be able to place advice on its execution if the code is instrumented and supported by the tool. An external interface proxy typically cannot catch private methods like a public call through the proxy.

Therefore:

> "Not directly callable from module A" does not mean "no join point exists"; and "able to call public API" does not mean "all related executions are woven."

### When Is `opens` Actually Needed?

If a resolver/advice needs deep reflection into a package in a named module, Java may enforce access restrictions. A module descriptor can open **the specific package to the specific module performing reflection**, if appropriate for design and tooling.

However, do not open all internals to fix a bug caused by **the weaver failing to instrument the right class**. First diagnose: is the failure **no advice inserted**, **calls bypassing the interceptor**, or **a Reflection access error**? The three issues have different solutions.

## 15. Method Visibility, Overriding, and Cross-Module Dynamic Dispatch

A client module can call through an interface or superclass:

```java
// Illustrative declarations, not a standalone program.
interface Processor {
    void process(String data);
}

class FileProcessor implements Processor {
    @Override
    public void process(String data) { }
}
```

If A references `Processor` while B contains `FileProcessor`, the call site in A knows the interface signature; runtime execution enters the implementation method. This affects matching:

- A **call** pointcut can match the interface signature at the caller.
- An **execution** pointcut can match the implementing class at the callee.
- Another implementation, or a new override, can change the set of matched executions.
- Generic type erasure/bridge methods can generate extra method descriptors the weaver must handle.
- An instrumented base class whose overriding subclass goes uninstrumented can create coverage gaps, depending on join point kind and weaving mode.

When high precision is required, write out the matrix of **caller static type × runtime implementation × module containing method × join point kind**, rather than relying only on method names.

## 16. Aspects Across Multiple Modules and Composition Order

An application may have:

```text
module observability -> TraceAspect
module security      -> AccessAspect
module business      -> OrderService
```

If both aspects match `OrderService.place`, **precedence** must be defined:

```text
Trace.before
  Access.before
    OrderService.place()
  Access.after
Trace.after
```

That is one hypothetical order. Another order might make Trace see the call only after Access, or Access throw an error before Trace is entered. If an around advice wraps a method, it may skip calling `proceed`, causing inner advice and the target not to run.

**Which module contains an aspect does not automatically decide advice order.** Ordering is usually a separate AOP policy and cannot be inferred from module names, JAR order, or source declaration order unless the tool explicitly promises that.

### Repeated Weaving and Duplicate Advice Weaving

In a multi-module pipeline, you can accidentally **weave an artifact twice**, or weave an aspect again that was already integrated in a previous step. Consequences can include duplicate logs, doubled metrics, or behavior transformed multiple times. Some engines have deduplication mechanisms, though it is not a universal guarantee.

Verify inputs/outputs at every step, actual advice counts per join point, and build repeatability. An **idempotent build pipeline** is a different goal from an **idempotent business operation**; both require attention.

## 17. Modules Communicating Over HTTP or Message Queues

Two "modules" running in two separate processes do not share a JVM stack. Example:

```text
JVM A                           Network                 JVM B
OrderClient.send()
    |
    +-- HTTP request ----------> server.handle()
                                      |
                                      +--> BusinessService.execute()
```

AOP on side A can observe the client call, encode trace context, and measure round-trip time. AOP on side B can observe the server handler or business execution. Yet **method execution in B is not a join point in A's bytecode**.

To link both activities:

- Generate or propagate **correlation/trace IDs** via headers/message metadata.
- On the receiving side, validate/extract data at the proper trust boundary.
- Establish context within B's request/task scope, then clean up.
- Have appropriate instrumentation in **both processes**.
- Distinguish events: client sent, server received, server processed, and response reached client.

This is especially important with async queues: a message can be retried and processed multiple times. Advice on the sending side does not guarantee advice on the receiving side executes exactly once.

## 18. Async Within the Same JVM Also Changes Observation Scope

Even when both modules run inside the same JVM, module A may call:

```java
// Illustrative, assuming executor and task are defined.
executor.submit(() -> businessService.process());
```

There are two different moments:

- **Call `submit`** occurs on the caller thread in A.
- **Execution `process`** occurs on a worker thread, possibly in module B.

A method call join point around `submit` does not equal execution of `process`. If advice selects based on **caller control flow** or `ThreadLocal`, the worker does not automatically inherit that context. To observe fully and link causality, specify propagation across the task boundary.

### Measuring Performance at the Right Boundaries

- Duration around `submit` typically reflects **task scheduling/submission time**, not necessarily execution.
- Execution advice on `process` can measure target execution time if that point is woven.
- End-to-end latency requires combining submission timestamp, queue wait, and completion.
- A `CompletableFuture<T>` result is an object returned before computation may finish; after-returning of the future-returning method does not automatically observe the later outcome.

Do not use a pointcut named "business operations" to claim all async work is measured accurately.

## 19. Annotations Across Modules: Where Does Metadata Live?

An API module may contain an annotated interface:

```java
// Illustrative, annotation and imports not declared in snippet.
interface PaymentApi {
    @Audited
    void charge(String orderId);
}
```

An implementation module may override the method without repeating `@Audited`. Annotations on **interface methods** do not automatically become annotations on overriding implementations under Java's method annotation inheritance rules.

If a pointcut or advice resolver reads **the implementation method** while the annotation sits only on the **API interface**, it may fail to find the metadata. You may need a lookup rule such as **interface method → implementation method → class-level default**, or another explicitly designed order.

When running with JPMS, access to annotation types/reflective methods also depends on module dependencies/visibility. Yet opening a package does not make a missing annotation appear on a different element.

### Retention Type and Weaving Phase

Annotations have retention `SOURCE`, `CLASS`, or `RUNTIME`. Normal runtime reflection requires `RUNTIME` retention, while source/bytecode analysis tools can read metadata at other phases if supported.

If a pointcut relies on an annotation yet a module was compiled with retention incompatible with the mechanism, advice may miss expected join points. This is a **metadata availability** issue, not "module B is too far away."

## 20. Architectural Risk: A Global Policy Woven Only Partially

A cross-cutting concern like auditing may be required **system-wide**. Yet if only the web/client module is woven, the following paths can be missed:

- Batch workers calling the business module directly.
- Another module calling the business API without going through the shared proxy.
- Self-invocation inside the business implementation.
- Reflection or callbacks invoking methods on the target.
- A lazily loaded module/plugin outside the weaving set.
- Another process sharing the same business API while running an unwoven artifact.

**Do not use partial weaving as the sole protection layer for business invariants or mandatory authorization.** If a policy is an unbypassable constraint, define a boundary **every relevant execution path passes through**, or weave/instrument completely with tests proving coverage within supported scope.

### Observation and Protection Are Different Expectation Levels

Losing a log may be an observability bug. Missing an authorization check is a security vulnerability. For critical concerns, answer explicitly:

1. Is partial coverage acceptable?
2. Are there tests detecting new bypass paths when modules are added?
3. Is the goal **enforcement** or **best-effort recording**?
4. When the weaver/agent fails to activate, should the application still be allowed to start?
5. If an aspect is missing in a deployed module, what alerts operators?

Scope and failure policies must be documented design choices, not left to default behavior.

## 21. Performance, Build Size, and Cost of Expanding Scope

The more classes woven, the more attention needed for:

- Build time, artifact size, and runtime transformation cost.
- High-frequency methods unintentionally instrumented.
- Whether collecting context/arguments/results allocates too many objects or logs excessively.
- Dynamic join point detection cost and reading annotations/configs.
- Advice impact on inlining/JIT, stack traces, debugging, and profiling.
- Number of co-matching aspects increasing advice chain depth.
- Upgrade complexity across compiler, JDK, class file versions, and dependencies.

Optimization does not always mean shrinking weaving down to one JAR. If the goal requires execution coverage across multiple modules, shrinking improperly drops data. A sound approach is **explicitly defining needed scope, checking actual matched points, and then measuring overhead**.

### Cross-Module Wildcards Can Be Dangerous

A pattern "selecting every method of every module" easily creates unexpected side effects:

- Logging deep into libraries or internal infrastructure.
- Advice calling methods also matched by the pointcut, causing reentrancy.
- Serialization/logging exposing sensitive data.
- Lifecycle boundaries on threads or async tasks left unhandled.
- Every dependency upgrade introducing newly intercepted methods.

Use **explicit type/package/module/artifact conditions** and exclusion lists for the aspect's own infrastructure where supported by the tool.

## 22. Mapping Weaving Scope Before Implementation

A short design note can have four sections:

**(1) Module graph:**

```text
app (caller)
  -> api (contracts)
      -> implementation (targets)
observability (aspects)
```

**(2) Join points to select:**

```text
call: app.CheckoutFlow -> api.PaymentApi.pay(String)
execution: implementation.PaymentService.pay(String)
```

**(3) Code/artifacts to instrument:**

```text
call join point       -> weave app call sites
execution join point  -> weave implementation method bodies
```

**(4) Paths to test:**

```text
app -> proxy -> target
app -> direct target
implementation -> this.otherMethod()
batch -> target
reflection -> target
worker task -> target
```

Only when all four parts are clear should you select compile-time, post-compile, load-time weaving, or suitable proxies. Avoid deciding based on marketing slogans like "cross-cutting = global"; **ability to compose concerns does not automatically create global coverage**.

## 23. Step-by-Step Process for Multi-Module Weaving

1. **Identify real module units:** package, build module, JAR, named JPMS module, class loader, or process?
2. **Choose concern and join point:** auditing execution at target, or measuring calls from caller?
3. **Draw the dependency graph:** which modules contain interfaces, implementations, aspects, and entry points?
4. **Determine bytecode ownership:** who builds/can transform target or caller modules?
5. **Choose mechanism:** compile-time, post-compile, load-time, or proxy/interceptor. Do not treat them as equivalent.
6. **Choose class/artifact scope:** which modules are woven, which package/type sets are included?
7. **Check JPMS/access:** `requires`, `exports`, `opens` only when genuinely needed; avoid over-broad permissions.
8. **Handle build artifacts:** ensure the woven build is actually packaged and loaded.
9. **Define precedence:** if aspects from multiple modules match together, is ordering explicit?
10. **Test call paths:** external/internal/direct/override/async/reflection.
11. **Evaluate failure policy:** if weaving, annotations, class loading, or the agent fails, may execution continue?
12. **Monitor and upgrade:** adding new modules or dependencies must trigger regression coverage checks.

This is a **design and verification workflow**; exact build flags and plugins for each AOP engine must come from the chosen tool rather than being inferred from JPMS.

## 24. Intra-/Inter-Module Test Matrix

| Scenario | What to prove |
| --- | --- |
| Caller and target in same module | Is the corresponding join point supported and woven by the engine? |
| Caller in A, target in B | Is advice at call site A or execution B? |
| Module C uses the same target B | Does coverage automatically include C or require weaving C? |
| B calls its own method | Does proxy get bypassed; does bytecode execution cover it? |
| Client goes through proxy | Does advice run once per contract? |
| Client calls raw target | Are there unintended bypass paths? |
| Implementation in unexported package | Does app properly use public factory/interface API? |
| Reflection into unopened package | Is there an access error; is it actually a weaving error? |
| Method overridden in subtype | Does pointcut apply to the new implementation execution? |
| Interface has annotation, implementation lacks it | Does resolver find the metadata properly? |
| Generic bridge method | Is advice duplicated or missed? |
| Woven JAR vs. runtime loading original JAR | Does test catch the wrong artifact? |
| Plugin module uses separate class loader | Does transformer/resolver cover that loader? |
| Task runs on worker thread | Are context, advice, and outcome right on the execution path? |
| Call to another process | Does each side have own instrumentation and trace propagation? |
| Two aspects in two modules | Are precedence and advice counts stable? |
| Interception point errors out | Does caller receive proper result/exception per contract? |
| New module/version added | Does coverage regression run before release? |

### Do Not Assert Only Log Line Counts

A test verifying "an audit log appeared" does not reveal whether it logged **on every execution** without missing bypass paths. For critical concerns, include:

- Separate counter/log on target to know real execution count.
- Separate counter/log at call/interception boundary.
- Tests for both **must have advice** and **must not have advice**.
- Single-sided toggle tests—**weave A only**, **weave B only**, **weave both**—if supported by the tool to confirm understanding of join point locations.
- Comparing artifact hashes/bytecode metadata in pipelines when verifying deployed woven builds.

## 25. Diagnosing "This Module Sees No Advice"

When a method in module B has no advice despite a seemingly correct pointcut, check in order:

**Step 1 — Identify the real call path.** Is the caller invoking the proxy object or the raw target? Is there self-invocation? If the target is never entered due to an exception at the caller, does execution advice have anywhere to run?

**Step 2 — Identify the join point kind.** Do you want call at caller A or execution at target B? Does the engine support that kind?

**Step 3 — Check weaving scope.** Are classes/JARs containing the interception point in build/transform inputs? Excluded? Were classes loaded before the transformer?

**Step 4 — Check module path and loaders.** Is runtime loading classes from the right artifact/module/loader? Are original and woven versions mixed?

**Step 5 — Check pointcut matching.** Are signature, package, type hierarchy, visibility, and annotations/interface/implementation right?

**Step 6 — Check access.** Are there specific JPMS `exports`/`opens` errors or Reflection access errors?

**Step 7 — Check precedence and around.** Did an outer aspect skip `proceed`, swallow exceptions, or alter results preventing inner advice from running?

**Step 8 — Check runtime tasking.** Did the call run on another worker/process? Was context/`ThreadLocal` lost?

**Step 9 — Check output and tests.** Maybe advice ran, yet logging/metrics were disabled, sampled, or failed at the sink. Separate testing "advice entered" from "log emitted."

This workflow distinguishes **not woven**, **not matched**, **bypass**, **insufficient access**, and **advice ran yet output unobserved**.

## 26. Common Thinking Errors

1. **"The aspect lives in module A, so it only affects A."** Not necessarily; scope is determined by weave points and configuration, not only where advice code sits.
2. **"The aspect lives in module A, so it automatically affects all modules."** Also false; targets/callers must be brought into the interception mechanism.
3. **"Two methods in the same module definitely get self-invocation interception."** False for many proxy models.
4. **"Module A having `requires B` means AOP will weave B."** JPMS readability does not automatically trigger weaving.
5. **"An `exports` package lets Reflection read every private member."** False; deep reflection has different rules.
6. **"Adding `opens` is enough to make advice run."** False if bytecode is unwoven or calls do not pass through interceptors.
7. **"Weaving the API interface weaves all implementations."** Not automatically, since implementation bodies may reside in another module.
8. **"Call join point from A equals execution join point in B."** Different sides and different observed call sets.
9. **"A woven JAR means every runtime uses the woven version."** Must verify deployment/module path/class loaders.
10. **"Without dependency source, any interception is impossible."** Binary weaving or proxies may be possible depending on tools/permissions.
11. **"An interceptor in app catches every internal call inside core."** Internal calls can bypass app's proxy.
12. **"An HTTP call is also a method execution join point in the caller JVM."** False; the remote process has its own stack/runtime.
13. **"Annotations on interfaces are always found by reflection on implementations."** Java does not automatically inherit method annotations that way.
14. **"Weaving all packages guarantees safety."** Broad wildcards can cause recursion, sensitive logging, and high cost; coverage still depends on runtime paths.
15. **"Syntactically valid pointcut needs no real test."** Matching, weaving, and runtime deployment are three separate layers.
16. **"Module/JAR order determines precedence."** Only true if the engine promises those semantics; do not guess.
17. **"Measuring `submit` measures task execution."** False when tasks run asynchronously.
18. **"An audit aspect merely existing guarantees the audit policy."** Needs trustworthy boundaries and test coverage across all relevant paths.

## 27. Hands-On Exercises

1. **Run two JPMS modules:** create all seven files of `com.example.core` and `com.example.app`; compile/run using the listed commands and verify all stdout.
2. **Compare proxy and raw target:** remove `wrapped.basePrice("A")` while keeping `wrapped.quote("A")`. How many `app.before basePrice` lines appear and why?
3. **Modify internal call:** edit `quote` to call `basePrice` twice. Predict the count of `core.basePrice` lines and advice lines.
4. **Change API boundary:** try directly importing `com.example.core.internal.DefaultPriceService` in app. Observe the compile error from the unexported package, then explain why a public factory avoids the problem.
5. **Filter by type:** in `Tracing.around`, print advice only if the method name is `quote`. Does the proxy's `basePrice` method still run business logic?
6. **Add client module C:** a new named module `com.example.batch` requires core and calls `Services.create().quote(...)` without going through app's proxy. Does that call log `app.before`?
7. **Design a call pointcut:** a policy measures only calls from module app to core. State where to weave and why weaving core execution would also observe the batch client.
8. **Design an execution pointcut:** a policy must audit every actual execution of `DefaultPriceService.basePrice`. State the target scope to instrument and paths tests must cover.
9. **Build analysis:** draw compile A/B → post-compile weave B → runtime. If original `B.jar` is deployed, which test result must fail?
10. **Module permissions:** distinguish when `exports` is needed vs. when a reflection tool might need `opens`. Why avoid `open module` indiscriminately?
11. **Overriding:** add a second `PriceService` implementation in module core. Which calls might an execution pointcut selecting only the first implementation miss?
12. **Async:** place `wrapped.quote("A")` inside a task on an executor. Does proxy advice still run, and does a trace ID from caller `ThreadLocal` automatically travel to the worker?
13. **Multiple aspects:** add an audit proxy wrapping the tracing proxy, then compare log order when inverting how the two proxies nest.
14. **Network boundary:** draw two processes A/B exchanging HTTP. List local join points on each side, where trace headers are passed, and differences among send/receive/execute.
15. **Coverage tests:** build a matrix with at least five paths that must have advice and five outside the policy; specify one runtime verification for each path.

**Self-check:** When selecting execution in B, which module holds the bytecode needing weaving? When selecting calls originating from A, where do call sites sit? Do `requires`/`exports` automatically run advice? Does an app proxy automatically intercept self-invocation in core? Does a broad pointcut guarantee modules outside the instrumented set are covered? Under what conditions can the same target in another module be observed from both call and execution?

## Conclusion

**Intra-module and inter-module weaving scope is not decided solely by package organization or where an aspect resides.** It depends on **join point kind**, **which code owns the call site or execution entry**, **the set of woven classes/artifacts**, **compile-time/post-compile/load-time/proxy mechanisms**, and **actual module graphs/class loaders/deployments**. With Java JPMS, `requires`, `exports`, and `opens` define access boundaries, rather than automatically inserting advice into the program. A reliable multi-module AOP architecture must design coverage explicitly, test external calls as well as internal/bypass calls, specify precedence, and verify woven artifacts actually execute. Only then does an aspect fulfill its cross-cutting concern **within the right scope, across sufficient paths, and in a verifiable way**.
