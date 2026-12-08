# Separating Aspect Code, Configuration, and Shared Libraries

## 1. The Problem: Reusable Aspects Need Clear Boundaries

In Aspect-Oriented Programming (AOP), an **aspect** encapsulates a cross-cutting concern across multiple components, such as timing, tracing, access checks, retry limits, or auditing. As a project grows, putting all advice, pointcut expressions, configuration parameters, proxy/weaving activation code, and shared utilities into a single package means modifying one policy can impact many services.

The goal of separation is to establish boundaries around **who defines the contract, who implements the policy, who configures the policy, and who wires the policy into business logic**. Splitting into multiple directories alone is not proper separation: you must examine **dependency direction**, **configuration ownership**, **when AOP is applied**, and **integration testing**.

After this lesson, you will be able to:

- Distinguish **aspect/advice code**, **configuration**, and **shared libraries** by responsibility and lifecycle.
- Determine where to place pointcuts, precedence, proxy/weaving mechanisms, and the composition root.
- Design unidirectional dependencies so business code stays unaware that advice exists.
- Package, version, and test each part independently while still verifying the call path is intercepted.
- Apply a concrete model in Java 17+ with a small contract library and an application assembling an around-advice chain.

The scope is **general AOP**. There is no single universal standard dictating project layout or precedence algorithms across all AOP tools. The example uses **JDK dynamic proxy** to demonstrate standalone component separation; compile-time and load-time weaving integration are analyzed separately in later sections.

## 2. Four Responsibility Boundaries

| Boundary | What belongs here? | What does not belong here? | Who changes it? |
| --- | --- | --- | --- |
| **Shared AOP contract** | Continuation/invocation interface, advice API, context data types, contract exceptions if needed. | Domain-specific pointcuts; per-application config variables; secrets. | Tooling library owners. |
| **Aspect/policy code** | Logic for tracing, authorization, audit, retry; before/after/around join point handling. | Reading application config files directly; bootstrapping the engine; knowing per-environment deployment details. | Cross-cutting policy owners. |
| **Configuration and application rules** | Allowed feature toggles, timeouts, selectors/pointcuts, precedence order, mapping policies to join points. | Business logic, advice algorithms, implicit dependencies on global mutable state. | Application or deployment layer, within granted permissions. |
| **Composition root / integration layer** | Instantiating aspects, injecting dependencies, choosing proxy/weaver, connecting targets with advice, validating config. | Domain business logic and deep internal logic of each aspect. | Application consuming the libraries. |

A **shared library** does not mean "a dumping ground for code you don't know where to put." Only share concepts with stable contracts that are genuinely used across multiple modules. For example, an AroundAdvice interface can belong to the shared core, whereas a rule like "only write audit logs for paid orders" belongs to that policy or the business-owning application.

**Guiding principle:** the business target does not depend on concrete aspect classes. The application knows which aspects to use during wiring; aspects depend on a minimal API and injected services, never reaching back into the application's entry point.

## 3. Unidirectional Dependency Architecture

One way to organize modules is:

~~~text
                    host-app
                     /  |  \
                    v   v   v
          aop-aspects  aop-engine   app-config
                 \       /          (owned by app)
                  v     v
                aop-contract

    domain-business  <--- wired with advice by host-app
          |
          +--- does not reference aop-aspects or aop-engine
~~~

This diagram shows **usage relationships**, not a mandate for every project to publish four separate artifacts. For a small program, these boundaries can be packages within one artifact; only consider splitting into independent modules/JARs when multiple consumers need reuse.

### 3.1. aop-contract: Minimal API

The core defines continuation operations such as proceed and the around-join-point contract. If metadata about the method, arguments, target, context, or request identity is needed, design those data types to be **immutable or have clear mutability rules**, avoiding turning the API into a catch-all "bag" of arbitrary data. Do not tie the contract to a specific engine/proxy if reusability is the goal.

**Note:** each call to proceed may execute the remainder of the chain. Some around advice permits calling proceed multiple times or skipping it; this must be documented in the contract, docs, and tests.

### 3.2. aop-aspects: Bootstrap-Independent Policies

An aspect implements one clear concern. For example, tracing only decides **which events are emitted**, in what format, and how emission errors are handled; it should not read environment variables directly or decide which business classes need wrapping. Access checks only receive an authorization/decision source via an interface; they should not depend on another application's implementation.

Split an overly large aspect into testable, single-responsibility advice units, but avoid fragmenting so arbitrarily that one rule touches dozens of artifacts. Keep reusable helper classes inside the aspect library if they serve only that policy internally.

### 3.3. app-config: Validated, Typed Inputs

Configuration determines which policies are active, at what thresholds, in what precedence order, and which join points are selected. The configuration adapter layer reads sources (CLI arguments, files, environment variables, or supported config sources), validates the schema, and constructs **typed configuration objects**. Advice receives those objects or already-validated values.

An invalid configuration option should fail clearly at startup (*fail fast*) if it could disable a protective policy. Do not silently turn every parse error into a convenient default value.

### 3.4. host-app: Composition Root and Entry Point

The composition root is the single place that assembles the pieces: creating targets, instantiating aspects, ordering them, wiring them into the interception mechanism, and handing the complete object to callers. It is allowed to know both the domain and AOP libraries. This keeps business code free from manually calling "tracing.before" and "tracing.after" inside every method.

## 4. Aspect, Pointcut, and Precedence Boundaries

Three concepts are easily conflated:

1. **Advice:** what to do before/around/after a join point, including when the target throws?
2. **Pointcut/selector:** which join points receive the advice?
3. **Precedence/order:** when multiple advice apply, which wraps outside and which wraps inside?

An aspect can carry static code-level pointcuts, but **application-dependent selection rules** should usually live in the integration/configuration layer (when the engine allows). For instance, a tracing library knows how to record events; the application chooses to trace only public service calls, skipping internal methods and logging code itself to prevent loops.

In an around chain:

~~~text
caller
  TraceAdvice.enter
    AccessAdvice.check
      target.execute()
    AccessAdvice.return
  TraceAdvice.exit
caller receives result
~~~

Trace **outside** Access observes errors blocked by Access; Trace **inside** Access may not run if access is denied. Either may be right depending on the goal; never rely on "alphabetical class names" or "accidental registration order" to infer precedence.

**Ordering contracts** must be documented and verified with event traces: recording advice enter, proceed, advice exit/catch, and target enter. When an AOP system applies order via annotations, precedence declarations, DSL configuration, or registration order, verify against the **actual engine documentation and version**. Do not project the rules of the hand-written interceptor below onto other engines.

## 5. Multi-File Java 17+ Example: Separating Contract, Aspect Code, and Configuration

This small example requires no third-party libraries. It uses JDK dynamic proxy for a business interface and separates packages to simulate module boundaries.

**File structure:**

~~~text
demo/
├── api/
│   ├── Invocation.java
│   └── AroundAdvice.java
├── core/
│   └── AdviceChain.java
├── aspect/
│   ├── TraceAdvice.java
│   └── AccessAdvice.java
├── config/
│   └── AspectSettings.java
└── app/
    ├── OrderService.java
    └── Main.java
~~~

The eight files below are **complete code**. In this example they compile on the same classpath for ease of study; when splitting into separate artifacts, preserve the dependency direction outlined earlier. Advice list order is explicit: the first element is the **outermost** layer.

### 5.1. Shared API: demo/api/Invocation.java

~~~java
package demo.api;

@FunctionalInterface
public interface Invocation {
    Object proceed() throws Throwable;
}
~~~

**Invocation** serves as the continuation. It knows nothing about the OrderService domain, configuration loading, or proxy mechanics.

### 5.2. Shared API: demo/api/AroundAdvice.java

~~~java
package demo.api;

@FunctionalInterface
public interface AroundAdvice {
    Object apply(Invocation next) throws Throwable;
}
~~~

This simple contract accepts a continuation and can return a result or throw an error. The example intentionally keeps the API minimal; production AOP libraries may need an InvocationContext carrying join point, Method, arguments, and metadata, along with explicit contracts for multiple proceed calls.

### 5.3. Interception Core: demo/core/AdviceChain.java

~~~java
package demo.core;

import demo.api.AroundAdvice;
import demo.api.Invocation;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.List;

public final class AdviceChain {
    private AdviceChain() {}

    public static <T> T wrap(Class<T> contract, T target,
                             List<AroundAdvice> advices) {
        if (!contract.isInterface() || !contract.isInstance(target)) {
            throw new IllegalArgumentException("target must implement interface");
        }
        return contract.cast(Proxy.newProxyInstance(
                contract.getClassLoader(), new Class<?>[]{contract},
                (proxy, method, args) -> {
                    Invocation current = () -> {
                        try {
                            return method.invoke(target, args);
                        } catch (InvocationTargetException wrapper) {
                            throw wrapper.getCause();
                        }
                    };
                    for (int i = advices.size() - 1; i >= 0; i--) {
                        AroundAdvice layer = advices.get(i);
                        Invocation next = current;
                        current = () -> layer.apply(next);
                    }
                    return current.proceed();
                }));
    }
}
~~~

The core builds the chain by iterating backward through the list, so the first advice runs before the remaining advice and receives the result last. The target is invoked via reflection; InvocationTargetException is unwrapped so advice sees the original exception.

This is an example of **interface-proxy interception**, not a complete AOP engine. A production implementation must handle special methods like equals/hashCode/toString, validate return types, checked exceptions, arguments, default methods, and proxy limitations. In particular, JDK proxy only intercepts calls that **actually go through the proxy**; it does not weave all method executions across the program.

### 5.4. Tracing Aspect: demo/aspect/TraceAdvice.java

~~~java
package demo.aspect;

import demo.api.AroundAdvice;
import demo.api.Invocation;

public final class TraceAdvice implements AroundAdvice {
    @Override
    public Object apply(Invocation next) throws Throwable {
        System.out.println("TRACE enter");
        try {
            Object result = next.proceed();
            System.out.println("TRACE exit");
            return result;
        } catch (Throwable failure) {
            System.out.println("TRACE error=" + failure.getClass().getSimpleName());
            throw failure;
        }
    }
}
~~~

TraceAdvice knows only the invocation contract, not OrderService or CLI arguments. In a real application, replace System.out with an event/logging abstraction and define behavior when logging fails; never accidentally swallow business exceptions.

### 5.5. Condition-Checking Aspect: demo/aspect/AccessAdvice.java

~~~java
package demo.aspect;

import demo.api.AroundAdvice;
import demo.api.Invocation;
import java.util.Objects;
import java.util.function.BooleanSupplier;

public final class AccessAdvice implements AroundAdvice {
    private final BooleanSupplier allowed;

    public AccessAdvice(BooleanSupplier allowed) {
        this.allowed = Objects.requireNonNull(allowed);
    }

    @Override
    public Object apply(Invocation next) throws Throwable {
        if (!allowed.getAsBoolean()) {
            throw new SecurityException("Denied");
        }
        System.out.println("CHECK allowed");
        return next.proceed();
    }
}
~~~

AccessAdvice receives a decision-providing dependency via BooleanSupplier. This is only a **mock condition to demonstrate wiring**, not a real authorization system; real authorization requires trusted identities, request context, default-deny policies, authority source failure handling, and testing unprotected paths.

### 5.6. Typed Configuration: demo/config/AspectSettings.java

~~~java
package demo.config;

public record AspectSettings(boolean tracing, boolean allowRequest) {
    public static AspectSettings parse(String[] args) {
        boolean tracing = true;
        boolean allowRequest = true;
        for (String arg : args) {
            switch (arg) {
                case "--no-trace" -> tracing = false;
                case "--deny" -> allowRequest = false;
                default -> throw new IllegalArgumentException("Unknown option: " + arg);
            }
        }
        return new AspectSettings(tracing, allowRequest);
    }
}
~~~

The record holds immutable values after parsing. The two demo flags produce test scenarios with deterministic output. The allowRequest value is **demo mock data**, not a recommended configuration for disabling a security mechanism in production.

Configuration is created once at the composition root and passed into aspect constructors/lambdas. Advice does not call System.getenv or read files on every invocation. If an application supports dynamic configuration updates at runtime, it needs an atomic snapshot policy and a dedicated safe reload design.

### 5.7. Business Contract: demo/app/OrderService.java

~~~java
package demo.app;

public interface OrderService {
    String create(String sku);
}
~~~

The business contract imports no aspect code at all.

### 5.8. Wiring Application: demo/app/Main.java

~~~java
package demo.app;

import demo.api.AroundAdvice;
import demo.aspect.AccessAdvice;
import demo.aspect.TraceAdvice;
import demo.config.AspectSettings;
import demo.core.AdviceChain;
import java.util.ArrayList;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        AspectSettings settings = AspectSettings.parse(args);
        OrderService target = sku -> {
            System.out.println("BUSINESS order=" + sku);
            return "ok:" + sku;
        };

        List<AroundAdvice> advices = new ArrayList<>();
        if (settings.tracing()) {
            advices.add(new TraceAdvice());
        }
        advices.add(new AccessAdvice(settings::allowRequest));
        OrderService service = AdviceChain.wrap(OrderService.class, target, advices);

        try {
            System.out.println("RESULT " + service.create("BOOK-1"));
        } catch (SecurityException denied) {
            System.out.println("RESULT blocked");
        }
    }
}
~~~

Main is the **composition root**: only Main knows it uses TraceAdvice, AccessAdvice, AspectSettings, AdviceChain, and OrderService together. The business target still just processes SKUs. Registration order puts **TRACE outside ACCESS**, so when ACCESS denies, TRACE observes and logs the exception.

### 5.9. Compiling and Running

Run in the directory **containing the demo/ folder**. The command lists files explicitly so it works in both Bash and PowerShell on JDK 17+:

~~~bash
javac -d out demo/api/Invocation.java demo/api/AroundAdvice.java demo/core/AdviceChain.java demo/aspect/TraceAdvice.java demo/aspect/AccessAdvice.java demo/config/AspectSettings.java demo/app/OrderService.java demo/app/Main.java
java -cp out demo.app.Main
~~~

**Default mode stdout, verified on JDK 21:**

~~~text
TRACE enter
CHECK allowed
BUSINESS order=BOOK-1
TRACE exit
RESULT ok:BOOK-1
~~~

Disable tracing alone to see component control residing in configuration and the composition root:

~~~bash
java -cp out demo.app.Main --no-trace
~~~

~~~text
CHECK allowed
BUSINESS order=BOOK-1
RESULT ok:BOOK-1
~~~

Test the simulated denial branch to observe TRACE wrapping outside ACCESS:

~~~bash
java -cp out demo.app.Main --deny
~~~

~~~text
TRACE enter
TRACE error=SecurityException
RESULT blocked
~~~

The three outputs demonstrate the **same business target**, with policies and configuration changed externally without inserting tracing/authorization calls inside create(). This is the core design benefit of AOP separation.

**Limitations of the example:** there is no general pointcut matcher, engine precedence resolver, field access or constructor interception, or bytecode weaving. The example wrapper applies the chain to all methods called via the interface proxy; in a real deployment, you must constrain the exact join point set and prevent interceptors from affecting unintended calls.

## 6. Drawing Boundaries When Moving from Packages to Independent JARs/Modules

The example compiled everything at once for ease of practice. When multiple applications share an aspect suite, artifact organization might look like:

~~~text
aop-contract/     -> around advice API, invocation/context model
aop-engine/       -> proxy adapter or weaving integration, depends on contract
aop-aspects/      -> trace/audit/retry implementations, depends on contract
host-app/         -> config, domain, entry point; depends on needed parts
~~~

**You do not necessarily need to publish a separate library per aspect.** Only split into separate artifacts when there is a need for independent lifecycles, shared consumers, or clear ownership boundaries. If aop-aspects always changes and releases alongside host-app, splitting JARs may only add maintenance overhead.

Desired dependency matrix:

| Component | Allowed references | Avoid referencing |
| --- | --- | --- |
| aop-contract | Stable Java APIs, foundational data types | host-app, domain code, deployment configs |
| aop-engine | aop-contract, specific proxy/weaving mechanism | Specific business policies |
| aop-aspects | aop-contract, appropriate logging/clock/policy abstractions | Main, host-app domain implementations |
| host-app | API, engine, selected aspects, domain | No reverse restriction since this is the assembly point |

Example dependency setup in Gradle Groovy DSL **solely to illustrate reference direction**, not a complete build script:

~~~groovy
// aop-engine/build.gradle
dependencies {
    implementation project(':aop-contract')
}

// aop-aspects/build.gradle
dependencies {
    implementation project(':aop-contract')
}

// host-app/build.gradle
dependencies {
    implementation project(':aop-contract')
    implementation project(':aop-engine')
    implementation project(':aop-aspects')
}
~~~

The demo code directly imports AroundAdvice in host-app; when published, the contract must be properly exposed (such as an API dependency or explicit consumer dependency). Do not let a library arbitrarily pull in transitive dependencies that accidentally introduce another weaving/proxy mechanism into the application.

### 6.1. Contract Stability Across Releases

For shared libraries, publish and document:

- Stable namespaces/packages for public APIs.
- Semantics of proceed, invocation count rules, exception propagation, and return values.
- Supported thread-safety and lifecycle guarantees of advice/context.
- Minimum Java version and required runtime artifacts.
- Deprecation rules, breaking change policies, and compatibility checks.
- AOP engine version, especially if the pointcut configuration API depends on the engine.

Changing the AroundAdvice signature or altering the meaning of "first in list" can break many consumers even when code still compiles. Verify source/binary compatibility of public APIs and behavior with contract tests before releasing.

### 6.2. Packaging Rules to Prevent Duplicate Libraries

An application accidentally pulling in two versions of an AOP API can hit class linkage errors, missing method errors, or classloader mismatches. Use dependency graphs/lockfiles or appropriate version management to control this. Never "shade" public APIs into multiple JARs if different parties need the exact same AroundAdvice type; doing so can create two similarly named classes with incompatible identities.

## 7. Where Should Configuration Live?

### 7.1. Separating Configuration Values from Advice Logic

Common configuration examples:

| Value | Appropriate owner | Risk if mixed into advice |
| --- | --- | --- |
| tracingEnabled | host-app / deployment | Hard to toggle controllably, hard to test. |
| traceSampleRate | host-app; aspect consumes validated number | Repeated parsing, inconsistency across instances. |
| retryMaxAttempts | per application/policy | A library forces retries on all operations, multiplying side effects. |
| auditSink | integration layer picks implementation | Library hard to test, coupled to external infrastructure. |
| pointcut expression | integration layer or engine-specific artifact | Library hardcodes class/domain names, reducing reuse. |
| precedence | engine integration layer | Implicit ordering shifts alter behavior and error handling. |

Declare **schemas**, types, intentional defaults, valid ranges, units, source precedence, and required-vs-optional behavior. For example: max retry counts are non-negative, timeouts include units, pointcut expressions must compile validly, or access-control configs must never fall back to "allow all" on parse failure.

### 7.2. Configuration Source Precedence

A system may draw values from build defaults, config files, environment variables, and CLI arguments. **Define explicit precedence**, such as CLI arguments overriding environment variables, environment overriding files, and files overriding defaults. This is **an example policy**, not a universal AOP rule.

Avoid letting each aspect invent its own source-resolution algorithm. Provide a centralized resolution step producing an **immutable configuration** to record the startup snapshot. For secrets, use dedicated secret provisioning, avoid printing sensitive values to logs, and never package secrets into JARs.

### 7.3. Dynamic Runtime Configuration Changes

An immutable configuration injected at aspect creation will not update automatically just because an external file changed. If reloading is genuinely needed, design an atomic update mechanism (swapping the entire snapshot), rules for in-flight invocations, cross-instance synchronization, change auditing, and rollback. Never let advice read files on every proceed call—it adds overhead and causes inconsistent state within a single request.

### 7.4. Only Make Safe Features Optional

Tracing may be toggleable in test environments; mandatory authorization/auditing should never be disabled by an easily misused global flag. The demo includes `--deny` to illustrate a policy branch, **not to represent a real security system**. Classify each policy: mandatory, optional, or reconfigurable; verification when a required policy is missing must be explicit.

## 8. Integrating the Three AOP Application Mechanisms

The boundaries between aspect code, configuration, and shared libraries remain useful, though **engine integration points** differ by mechanism.

### 8.1. Proxy Interception

The composition root instantiates the target, builds the proxy, and hands the **proxy** to callers. Direct calls to the raw target bypass advice; internal self-calls on the same instance may also bypass interception. Different proxy mechanisms have different constraints around interfaces, method visibility, finality, and target objects.

A crucial integration test is calling through **the same reference type** used by the real application, not only calling advice directly. If advice unit tests pass while the application emits no logs, check where proxies are created, where references are passed, and what callers actually invoke.

### 8.2. Compile-Time Weaving

The engine weaves advice into bytecode at build time. The integration layer must own compiler/weaver options, loaded aspect sources, pointcuts, precedence, and build step ordering. An aspect library merely sitting on the classpath is **not enough** to guarantee targets are woven if the build requires a dedicated step.

Preserve build evidence: weaver version, configuration, input/output classes, logs of matched join points, and the released artifact. If the build runs a separate weave task, run tests against the **post-weaving artifact**, not solely pre-transformation classes.

### 8.3. Load-Time Weaving

The weaver transforms classes as they load at runtime, typically needing a bootstrap/agent or tool-provided integration hook. The configuration owner must specify startup agents and options, observed classloaders, included/excluded classes/paths, and load ordering.

An MRE using only proxies does not prove load-time weaving works. Verify which loader loaded each class, whether weaving happens before class definition, whether module access is granted, and whether actual methods are intercepted. Agent syntax, configuration files, and join point selection rules are **engine-specific**; follow the documentation for your exact version.

### 8.4. Keep Engine Details Out of Business APIs

An application may have to pick a specific AOP engine. However, if you want to reuse the same tracing/policy logic across multiple engines, place engine-specific adapters in **aop-engine** or separate adapter packages; keep pure policies dependent on a neutral contract. When two engines support different join point sets, do not hide those differences under an over-promising abstraction: document what is actually supported.

## 9. Managing Ordering, State, and Side Effects Across Multiple Aspects

### 9.1. Ordering Must Be Testable

Suppose you have TRACE, CHECK, and RETRY. If RETRY wraps outside CHECK, checks may repeat per attempt; if CHECK wraps outside RETRY, it checks once before the entire retry loop. If TRACE wraps outside RETRY, a trace can represent one logical request; if TRACE wraps inside RETRY, each attempt can produce its own trace.

There is no single universally right order for all applications. The proper order depends on **business contracts**, idempotency, failure boundaries, and measurement semantics. Document the order and guard it with tests asserting exact event sequences.

### 9.2. Advice Object Lifecycle

A single advice instance may serve many calls and multiple threads. Do not store "current request" in shared instance fields without an explicit isolation mechanism. Pass metadata via invocation context or a clearly scoped context; if using ThreadLocal, enforce cleanup rules and handle thread switching.

**Invariants worth checking:** one request never leaks its correlation id to another; proceed is invoked the exact number of times specified by contract; side effects occur only when policy permits.

### 9.3. Performance and Failure Policy

Advice on hot paths can increase latency even when business methods are simple. Avoid repeated configuration parsing, unnecessary reflection, excessive allocations, synchronous network I/O, or unbounded logging at every join point. If caching metadata, ensure correctness across multiple classloaders and class reloads.

Explicitly specify what happens when an aspect subsystem fails: e.g., metric emission failure may be handled differently from access-control failure. Never lump all Throwables into "ignore error and continue"; fail-open vs. fail-closed decisions must stem from each policy's contract and be tested.

## 10. Boundary-Aligned Testing Strategy

| Test layer | How to execute | What it proves |
| --- | --- | --- |
| **Contract test** | Call AroundAdvice with a mock Invocation having call counters and predetermined Throwables. | Advice calls proceed/return/throw per contract. |
| **Configuration unit test** | Parse valid arguments, malformed values, missing required flags; verify immutable settings. | Default policies, input validation, fail-fast behavior. |
| **Aspect unit test** | Inject mock BooleanSupplier, clock/sink; observe output/events. | Tracing/check rules work independently of the engine. |
| **Proxy integration test** | Invoke through real proxy, compare call counts/exceptions with target. | Wiring, ordering, and interface interception work. |
| **Weaving integration test** | Build/run with actual weaving engine and config, inspect join points. | Aspects are genuinely applied in bytecode/runtime. |
| **Compatibility test** | Consumers compile/run against supported old and new library versions. | Public APIs and semantics remain compatible. |

For the example, checking the three stdout outputs is a useful smoke test, while real applications should use assertions instead of eyeballing logs. For instance:
- Default: target runs once; TRACE enter/exit each appear once; CHECK allows; result is ok:BOOK-1.
- No tracing: target still runs once; zero TRACE events; result unchanged.
- Denied: target does not run; TRACE records SecurityException; caller receives blocked.
- Reordered advice (in a separate test): event trace reflects outer/inner wrapping matching configuration.

For retries, add a test where the target fails once then succeeds and a test where the target exhausts all attempts; verify execution counts, final exception, side effects, and which advice ran on each attempt. Those properties matter far more than asserting generated proxy class names.

### 10.1. Testing Pointcuts

Do not only ask "does advice run?" Also test **where it must not run**. Create one matching method and one non-matching method, plus nested calls, logging helper methods, and callers holding raw target references. If a pointcut change causes an aspect to intercept its own calls, it can trigger reentrancy or recursion.

### 10.2. Thread and State Testing

Launch concurrent invocations with distinct inputs/identities; verify contexts never bleed across invocations. Use CountDownLatch or controlled synchronization barriers to reproduce races. A test relying on Thread.sleep with arbitrary timing does not prove thread safety.

## 11. Releasing and Deploying Shared AOP Libraries

You can follow this sequence:

1. **Lock the contract:** define public APIs, proceed semantics, join point metadata, exception contracts, and minimum Java version.
2. **Compile and test independently:** build contract, engine adapters, and aspect libraries; run tests at every boundary.
3. **Audit dependencies:** verify no cyclic paths back to host-app; ensure no unintended extra engines/weavers are pulled in.
4. **Publish versioned artifacts:** immutable artifacts, metadata, and changelogs highlighting new APIs, precedence changes, or default configuration shifts.
5. **Integrate into applications:** declare dependencies and typed configurations; create proxies or configure weaving; verify pointcuts match properly.
6. **Verify final artifacts:** test on the exact deployment artifact format, especially with weaving; check startup diagnostics, performance, and security.
7. **Observed rollout:** monitor aspect-originated errors, latency, blocked call counts, retry rates, side effects, and rollback readiness.

If using the Java Platform Module System (JPMS), package visibility, module reads/exports/opens, and reflective access can determine whether proxies/weavers work. Do not blindly open every package just to "silence errors"; grant the minimum access required by the engine and test on the real runtime.

### 11.1. Avoiding Configuration Drift Across Environments

Identical aspect code with different pointcuts, precedence, or startup flags can behave differently. Record the **effective configuration** (with secrets redacted) alongside artifact fingerprints/versions. Compare staging and production on values affecting join points. Deployments need a way to verify "is the expected aspect active?", not just "did the app start?"

### 11.2. Real Rollback Readiness

Downgrading a library version may not restore prior state if configurations or woven bytecode changed. Rollback plans must preserve matching artifact versions, configurations, and build/weaving pipelines. Treat changes to precedence or retry/audit semantics as behavioral changes that can affect data, not mere package refactors.

## 12. Common Separation Anti-Patterns

1. **One shared library that knows every domain.** The aspect imports OrderService, PaymentService, InventoryService from other apps; every business change forces a new library release. Move pointcut/domain mapping decisions to each application or dedicated domain adapters.
2. **Advice reads global config on every call.** Bugs become hard to reproduce, tests depend on environment state, and configuration can drift mid-request. Parse centrally, inject dependencies, and define snapshots.
3. **Dumping everything into a giant "AspectUtils".** Unclear ownership and easy dependency cycles. Keep contracts tiny; split policies by responsibility.
4. **Applications calling advice manually.** Business services import tracers and call enter/exit in every method; business code becomes tightly coupled to cross-cutting concerns. Move wiring to the composition root when cross-cutting interception is required.
5. **Relying on accidental precedence.** Adding a new aspect silently alters error handling, return values, or retry counts. Publish explicit ordering and test event sequences.
6. **Putting a weaving mechanism inside a policy library without telling consumers.** Consumers add the dependency expecting advice to run automatically. Document build/runtime configuration, agents, classloaders, and pointcut capabilities clearly.
7. **Duplicating public APIs across multiple artifacts.** Two same-named classes loaded by different classloaders/versions break wiring. Control versions and dependency graphs.
8. **Vague proceed contracts.** Advice calls proceed multiple times or returns early, causing unintended side effects. Document continuation conditions and test them.
9. **Using shared mutable state per request.** Data leaks across threads or gets overwritten under concurrency. Move state into an invocation context with an explicit lifecycle.
10. **Disabling all checks on config errors.** Especially dangerous for audit/authorization. Enforce fail-fast or fail-closed as appropriate for protective policies.
11. **Testing only advice implementations, skipping integration.** Unit tests pass while callers invoke raw targets so advice never runs. Test actual call paths through proxies/weavers and pointcuts.
12. **Splitting modules prematurely.** Making every class a separate JAR inflates release lifecycles and dependencies. Start with packages until independent reuse is truly needed.

## 13. Practice Exercises

### Exercise A — Add an Aspect Without Editing Business Logic

Create a TimingAdvice class implementing AroundAdvice that accepts a time source via constructor (e.g., LongSupplier) and measures elapsed time around next.proceed() using try/finally. In Main, register TimingAdvice in the list. Do not modify OrderService.java or the order-processing lambda. Write a test using a fake clock to compute deterministic durations without relying on wall-clock timing.

### Exercise B — Reorder Advice to Observe Error Scope

Move AccessAdvice before TraceAdvice. Run with `--deny`. Predict whether TRACE will still print "TRACE enter", explaining via outer/inner wrapping order. Write down the expected event sequence before running to verify your understanding of proceed semantics.

### Exercise C — Split into Real Modules

Move demo/api into an aop-contract module, demo/core into aop-engine, demo/aspect into aop-aspects, keeping demo/config and demo/app in host-app. Declare unidirectional dependencies as shown in Section 6. Rerun all three scenarios and compare stdout against the single-classpath version. If publishing JARs, verify that the exact same API type is shared between engine and aspects with no duplicate copies.

### Exercise D — Real AOP Tool Pointcuts

Using an AOP engine of your choice, create two methods: one matched by a pointcut and one out of scope. Port the TRACE logic into an engine aspect and configure the pointcut at the integration layer. Run tests verifying both **intercepted** and **unintercepted** behavior. Describe the exact mechanism (proxy, compile-time weaving, or load-time weaving) and how it differs from the JDK proxy example.

## 14. Pre-Sharing Design Checklist

- [ ] Business targets do not import aspect code or engine-specific adapters.
- [ ] AroundAdvice/Invocation contracts clearly define proceed, return, exception, and thread-safety rules.
- [ ] Aspects focus on policy; configuration is parsed/validated externally and injected.
- [ ] Pointcuts, precedence, and interception mechanisms have clear owners and concrete verification.
- [ ] The composition root instantiates objects and passes proxies/woven instances along real call paths.
- [ ] Package/artifact dependencies are unidirectional, acyclic, and free of duplicated shared APIs.
- [ ] Tests cover contract units, configuration, standalone aspects, real AOP integration, and non-intercepted cases.
- [ ] Versioning, compatibility, effective configuration, final artifacts, and rollback paths are managed.
- [ ] Mandatory protective mechanisms cannot be disabled by unguarded config flags.
- [ ] Runtime cost, per-invocation state, failure behavior, and retry/side effects have been evaluated.

**Technical conclusion:** Proper separation does not stop at file placement. **Contracts** let parts speak the same language; **aspects** implement policies; **configuration** chooses how they apply; **composition roots/engines** connect advice to real join points. When boundaries and dependency directions are clear, you can swap policies, config environments, or proxy/weaving mechanisms with measurable impact while keeping business logic independent and integration tests well-evidenced.
