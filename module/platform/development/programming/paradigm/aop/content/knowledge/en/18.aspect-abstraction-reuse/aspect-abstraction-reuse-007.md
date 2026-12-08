# Limiting Dependencies on Package Names and Internal Signatures

## 1. The problem: a pointcut works today and vanishes after one refactor

In **Aspect-Oriented Programming (AOP)**, an aspect centralizes cross-cutting behavior such as tracing, logging, metrics, condition checks, retries, or auditing. To apply advice, a **pointcut** must identify the right **join points** supported by the AOP mechanism. In Java, join points tied to method calls/executions are often described or filtered using type names, package names, method names, modifiers, argument types, or metadata.

The quickest way is writing a rule like:

~~~text
Pointcut pseudocode example (not universal syntax across all AOP engines):
    within package com.example.orders.internal
    AND method name startsWith "handle"
    AND first parameter type = com.example.orders.internal.LegacyCommand
~~~

The configuration looks convenient, yet carries hidden dependencies:

- Renaming `com.example.orders.internal` to `com.example.sales.engine` makes the old selector stop matching.
- Renaming helper `handlePayment(...)` to `runChargeStep(...)` causes metrics to stop firing.
- Replacing class `LegacyCommand` with interface `ChargeRequest` changes the signature even though use-case meaning stays the same.
- Adding a new overload with the same name `handlePayment` makes the selector too broad or wrong-typed.
- Another class accidentally satisfies a wildcard pattern, applying advice outside policy.
- A generated or bridge method changes observed join-point counts or signatures from expectations.
- A caller invokes the target directly or a self-call skips the proxy, so the pointcut does not trigger even though it “matches the pattern”.

Therefore: **limiting dependencies on package names and internal signatures** means designing pointcuts and abstractions around **stable semantics, capabilities, and published contracts**, rather than coupling the AOP architecture tightly to volatile implementation details.

> **Core principle:** The points where an aspect observes or enforces policy should be identified by **published business or technical boundaries**, not by what package they happen to sit in or what internal helpers are named. Whenever package/signature matching is still necessary, treat it as a documented, tested, and maintained dependency.

### Learning outcomes

After this article, you will be able to:

1. Distinguish a **semantic boundary** from a **lexical/structural selector**.
2. Understand coupling caused by package names, class names, method signatures, visibility, and call vs. execution join-point kinds.
3. Evaluate trade-offs among **marker annotations**, **interface/role-based selection**, **named pointcut composition**, and **package patterns**.
4. Detect breakage when renaming/moving packages, adding overloads, encountering generic erasure or bridge methods, or adding implementations.
5. Avoid confusing **points selected by a matcher** with **points actually intercepted by the engine**.
6. Design reusable pointcuts using stable vocabulary and apply ownership/versioning principles.
7. Understand limitations of annotation inheritance, interface metadata, runtime reflection, and build/weaving scope.
8. Control advice ordering, result/error contracts, security, and side effects when selectors expand.
9. Write a **runnable Java 17 demo** selecting an interface method by annotation rather than implementation class names.
10. Build regression tests so refactors do not silently drop or expand advice coverage.

This article covers general basic and advanced AOP. **There is no single pointcut syntax across all engines.** Matching expressions are shown as pseudocode or abstract designs unless explicitly marked as runnable Java code.

## 2. What kinds of coupling commonly arise?

### 2.1. Package coupling

An aspect selects “all methods in `company.application.impl`”. The rule binds policy to **where source/types live in the namespace**. Packages may be split by bounded context, renamed, merged across modules, moved from `impl` to `adapter`, or restructured while API behavior remains unchanged.

**Risk:** package refactors drop matches; or moving new classes into the matched region applies advice too broadly.

### 2.2. Concrete-type coupling

An aspect selects only methods belonging to `LegacyPaymentService`. Once code moves to `DefaultPaymentGateway` or two implementations, policy fails to extend automatically to the “payment gateway” role.

**Risk:** policy is defined by concrete class rather than the capability required by the contract.

### 2.3. Signature coupling

An aspect depends on `charge(String,long)`, yet the API evolves to `charge(ChargeRequest)`, adds overload `charge(String,BigDecimal)`, or generic erasure alters how runtime reflects the method.

**Risk:** the selector drifts away from the original operation or picks up unintended new methods.

### 2.4. Internal-helper coupling

An aspect attaches to a private/internal method `preCommit()`. Inlining, splitting, renaming, or tweaking the algorithm removes the method while the *public operation* still works properly.

**Risk:** implementation maintenance accidentally alters cross-cutting concern semantics.

### 2.5. Call-path/tool coupling

A selector may target the right interface method, yet the interception mechanism observes only calls passing through a proxy. An internal `this.work()` call skips the handler. A weaver observing method-execution join points has a different scope.

**Risk:** developers read the pattern and assume policy “covers everything”, even though the interception model does not.

### 2.6. Metadata coupling

Adding `@Observed` to an interface establishes a new contract; the aspect depends on annotation placement, retention, and metadata-resolution policy. Annotations are often more stable than helper names, yet **not coupling-free**. They need ownership, versioning, and tests.

## 3. Lexical selectors vs. semantic selectors

A **lexical selector** relies on properties easily seen in source text: namespaces, signatures, class names. A **semantic selector** expresses “this operation belongs to capability X”, “this method is a public domain boundary”, or “this invocation is marked for audit”.

Comparison table:

| Selection basis | What it really says | Refactor stability | Risks |
| --- | --- | --- | --- |
| Package `*.impl.*` | Code currently sits in a namespace area. | Low if package is merely organizational layout. | Rename/move causes false negatives. |
| Concrete class | Specific runtime/declared type. | Low when swapping implementations. | Misses new implementations. |
| Method name wildcard | A naming convention. | Medium/low depending on naming discipline. | False positives/negatives. |
| Exact method signature | One precise declaration. | Good when signature is a published contract. | Brittle if internal symbols change. |
| Interface/role | A published abstraction. | Good when interface is stable. | Depends on proxy/weaver, override metadata. |
| Annotation/marker | Author-declared intent. | Good if marker is governed. | Missing/overused markers, metadata lookup. |
| Named pointcut | A reusable selection concept. | Good if central definition is stable. | Inner definition can still be brittle. |
| Runtime context predicate | Condition on flow/arguments/context. | Useful for semantic policies. | Overhead, context validity, nondeterminism. |

Package matching is not always wrong, nor are annotations always right. If a policy **intentionally targets every class at a module boundary**, and packages are an enforced architectural boundary, package matching can fit well. Just confirm the package boundary is a contract, not an accidental folder.

## 4. Moving from “method name” to “published contract”

Suppose there is a business operation `submitOrder`, whose current implementation calls helpers:

~~~text
Public API: OrderSubmission.submit(order)
       |
       +-- DefaultSubmitter.normalizeFields(...)
       +-- DefaultSubmitter.reserveSlots(...)
       +-- DefaultSubmitter.persistInternal(...)
~~~

If the concern is **latency of a logical submission**, the right point is usually the **public use-case boundary** `OrderSubmission.submit`, rather than `persistInternal`:
- The helper might be called twice or replaced when changing databases.
- The helper might vanish after optimization.
- One `submit` might still return a result even if persistence is batched.
- Metrics on helpers count internal attempts/steps rather than logical submissions.

If the concern is **storage-attempt latency**, the internal method may be the right spot — provided the metric is clearly labeled **storage attempt** and the selection is maintained by the storage module owner alongside internal code.

### 4.1. One workflow can have multiple valid boundaries

~~~text
SubmitOrder API
  -> Permission check
  -> Retry policy
       -> Storage attempt
  -> Return receipt
~~~

An aspect measuring **logical calls** belongs around the `SubmitOrder` boundary. An aspect measuring **each retry attempt** belongs at the storage-attempt boundary. No single pointcut fits every metric; define the unit of observation first.

### 4.2. Avoid selecting points merely because they are `public`

A public method might be a library helper or implementation detail. An API boundary might be an interface method guarded by a proxy rather than every public method in a package. Choose points by **contract and function**, then express them using your tool's selector capabilities.

### 4.3. Stable boundaries need an owner

If `OrderSubmission.submit` is an official contract, breaking signature changes go through review and versioning. That makes the pointcut far more reliable than `normalizeFields`, which carries no stability promise.

## 5. Interface/role-based selection

One way to reduce coupling is selecting join points tied to a stable **interface or role**:

~~~java
interface PaymentPort {
    Receipt charge(ChargeRequest request);
}
~~~

This is **illustrative code**; `Receipt` and `ChargeRequest` are undeclared, so this is not a standalone program.

If `PaymentPort` defines the operation AOP should observe, tools can select the method by:
- Interface declaration.
- Interface implementation.
- Proxies implementing the interface.
- Annotation metadata placed on interface methods.

Still, **the engine must clarify** which declaration it matches, whether at call site or execution, and where metadata is searched.

### 5.1. Benefits

- Replacing `LegacyPaymentImpl` with `ModernPaymentImpl` preserves the `PaymentPort` role.
- Changing the implementation's package need not alter the interface contract.
- New implementations can be added and automatically share the concern.
- The compiler helps enforce method contracts.
- Tests can use interface-level fixtures.

### 5.2. Limitations

- An overly broad interface pulls advice onto unintended operations.
- A class implementing multiple interfaces may have multiple metadata sources for the same signature.
- Implementations may add methods outside the interface that selectors miss.
- Interface annotations are not automatically inherited onto implementation methods by Java reflection.
- A JDK proxy exposes only interface methods, not all concrete methods.
- Direct calls or self-invocations can bypass proxies.

**Proper design:** keep interfaces cohesive around meaningful capabilities, stabilize contracts, and test both selected and unselected operations.

## 6. Annotation-based selection: clear intent, yet metadata must be governed

A marker such as:

~~~java
// Illustrative; omits imports and full API.
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface ObservedOperation { }
~~~

lets developers state explicitly “this operation is observed”, instead of “any method named `execute*`”. With multiple implementations, a marker on the **interface method** can become the selection contract if the interceptor inspects interface declarations.

### 6.1. Annotations do not propagate everywhere automatically

With Java reflection:
- `@Retention(RUNTIME)` keeps annotations visible to runtime reflection on the declared element.
- `@Target(METHOD)` restricts placement to methods.
- `@Inherited` applies inheritance semantics only to **class-level annotations**; it does not make method annotations on interfaces appear on implementation methods.
- A `Method` obtained from an interface and a `Method` obtained from an implementation are two distinct metadata views.
- An AOP engine may resolve annotations by its own conventions; rely on that engine's documentation and tests.

If a marker sits on an interface, a handler calling `method.getDeclaringClass()` or `isAnnotationPresent` must ensure `method` actually represents the interface declaration, rather than assuming every execution join point sees identical annotations.

### 6.2. Annotations are both API and policy binding

`@ObservedOperation` declares intent. Annotating a new method can enable whole instrumentation suites; removing it alters coverage. Therefore markers must be governed:
- Name them after semantics, not legacy team or package names.
- Assign an owner and write documentation.
- Write coverage tests.
- Review annotation edits as behavioral changes.
- Never apply markers wholesale via scripts/wildcards without understanding side effects.

### 6.3. Never overload one marker for unrelated concerns

If the same marker enables logging, retries, transactions, authorization, and masking, one annotation edit flips multiple policies at once. Separate vocabulary by meaning:
- Boundary for tracing/metrics.
- Idempotent operation eligible for retry.
- Audited operation with durable persistence contract.
- Protected operation under trusted security policy.

A marker does not enforce those properties by itself; the annotation is only a **selection signal**, while policies must still be implemented and tested.

## 7. Named pointcuts: abstracting join-point selection

When multiple aspects repeat the same pattern:

~~~text
aspect Trace:
    select methods under package x.y.impl

aspect Metrics:
    select methods under package x.y.impl

aspect Audit:
    select methods under package x.y.impl
~~~

one refactor forces editing all three. Some engines support **named pointcuts** or equivalent abstractions:

~~~text
pointcut LogicalOperations:
    method matches stable boundary role or explicit marker

Trace:   select LogicalOperations
Metrics: select LogicalOperations
Audit:   select LogicalOperations
~~~

This is **pseudocode**, not standard syntax. Benefits:
- Single place to manage the selection contract.
- Shared vocabulary across aspects for “logical operation”.
- Easier matcher testing.
- Fewer duplicate wildcard patterns.
- Lower risk of one aspect clinging to an old package name.

### 7.1. Abstracting a bad rule does not make it good

If `LogicalOperations` still resolves internally to `package(*.impl)`, it remains package-coupled — merely **centralized coupling**. To be resilient, review the semantic basis of the matcher.

### 7.2. Separating roles by level

An architecture can define:
- `BusinessOperation`: logical business API entry.
- `RepositoryAttempt`: single data access attempt.
- `ExternalCall`: call to an external dependency.
- `AuditedMutation`: data-modifying operation requiring audit.

These roles are far more useful than a sweeping `allMethods` pointcut. When an operation belongs to two roles, clarify aspect ordering and policies.

### 7.3. Named pointcuts have lifecycles and versions

If two modules share a named selector, modifying its definition changes logging, metrics, and auditing at once. Require integration tests and compatibility notes rather than treating it as a “behavior-preserving refactor”.

## 8. Runnable Java 17: selecting by interface marker, not implementation name

This example uses **JDK dynamic proxy** to demonstrate a clear selection strategy. It does not claim this is the syntax or algorithm of every AOP engine.

**Idea:**
- Interface `Gateway` publishes `execute(String)` marked with `@Boundary`.
- `LegacyEngine` and `RefactoredEngine` have different class names and internal logic while both implementing `Gateway`.
- A proxy interceptor inspects annotations on the **interface method** received by the proxy, never checking implementation packages or concrete class names.
- `ping()` lacks the marker, so it delegates normally without advice logs.
- When the target throws `IllegalArgumentException`, the interceptor unwraps `InvocationTargetException` and rethrows the cause.
- Counter `matched` counts **every marked invocation**, including invocations ending in failure.

Create file **`StableBoundaryDemo.java`**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicInteger;

public class StableBoundaryDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Boundary { }

    public interface Gateway {
        @Boundary
        String execute(String id);

        String ping();
    }

    static final class LegacyEngine implements Gateway {
        @Override
        public String execute(String id) {
            System.out.println("TARGET legacyHandler " + id);
            if ("BAD".equals(id)) {
                throw new IllegalArgumentException("invalid id");
            }
            return "OK:" + id;
        }

        @Override
        public String ping() {
            System.out.println("TARGET ping");
            return "PONG";
        }
    }

    static final class RefactoredEngine implements Gateway {
        @Override
        public String execute(String id) {
            System.out.println("TARGET renamedPipeline " + id);
            if ("BAD".equals(id)) {
                throw new IllegalArgumentException("invalid id");
            }
            return "OK:" + id;
        }

        @Override
        public String ping() {
            System.out.println("TARGET ping");
            return "PONG";
        }
    }

    static Gateway observe(Gateway target, AtomicInteger matched) {
        return (Gateway) Proxy.newProxyInstance(
                Gateway.class.getClassLoader(),
                new Class<?>[] { Gateway.class },
                (proxy, method, arguments) -> {
                    if (method.getDeclaringClass() == Object.class) {
                        return switch (method.getName()) {
                            case "equals" -> proxy == arguments[0];
                            case "hashCode" -> System.identityHashCode(proxy);
                            case "toString" -> "GatewayProxy";
                            default -> throw new UnsupportedOperationException(
                                    method.getName());
                        };
                    }

                    boolean selected = method.isAnnotationPresent(Boundary.class);
                    if (selected) {
                        matched.incrementAndGet();
                        System.out.println("ADVICE before " + method.getName());
                    }

                    try {
                        Object value = method.invoke(target, arguments);
                        if (selected) {
                            System.out.println("ADVICE after " + method.getName());
                        }
                        return value;
                    } catch (InvocationTargetException wrapped) {
                        Throwable cause = wrapped.getCause();
                        if (selected) {
                            System.out.println("ADVICE error " + method.getName()
                                    + " " + cause.getClass().getSimpleName());
                        }
                        throw cause;
                    }
                }
        );
    }

    public static void main(String[] args) {
        AtomicInteger selectedCount = new AtomicInteger();
        Gateway oldVersion = observe(new LegacyEngine(), selectedCount);
        Gateway newVersion = observe(new RefactoredEngine(), selectedCount);

        System.out.println("OLD=" + oldVersion.execute("A"));
        System.out.println("NEW=" + newVersion.execute("B"));
        System.out.println("PING=" + oldVersion.ping());

        try {
            newVersion.execute("BAD");
        } catch (IllegalArgumentException error) {
            System.out.println("ERROR=" + error.getMessage());
        }

        System.out.println("MATCHED=" + selectedCount.get());
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac StableBoundaryDemo.java
java StableBoundaryDemo
~~~

**Expected stdout:**

~~~text
ADVICE before execute
TARGET legacyHandler A
ADVICE after execute
OLD=OK:A
ADVICE before execute
TARGET renamedPipeline B
ADVICE after execute
NEW=OK:B
TARGET ping
PING=PONG
ADVICE before execute
TARGET renamedPipeline BAD
ADVICE error execute IllegalArgumentException
ERROR=invalid id
MATCHED=3
~~~

### 8.1. Why does renaming the implementation not break the selector?

The handler inspects annotations on the `method` passed to the JDK proxy: that method belongs to interface `Gateway`. Both targets implement the same interface contract, so the selector based on `@Boundary` on `execute` continues matching regardless of whether the concrete class is named `LegacyEngine` or `RefactoredEngine`.

In the demo, both implementations sit in one source file; **it does not simulate a real package refactor**. Even so, the match condition contains no package or implementation class names, so a valid rename/refactor preserving the interface contract requires no edit to this selector.

### 8.2. Why does `ping()` not print ADVICE before/after?

`ping()` has no `@Boundary` on the interface declaration. The handler still invokes the target (printing `TARGET ping`) without emitting instrumentation. This illustrates **positive/negative coverage**: both matched and unmatched points require tests.

### 8.3. Why is `MATCHED=3` instead of 2?

There are three `execute` calls: A succeeds, B succeeds, and BAD throws. The counter increments when advice sees the method selected, **before calling the target**, so it measures attempted boundary invocations rather than success count.

To count successes, increment on the normal completion path of `method.invoke`. To count results and errors separately, maintain separate counters.

### 8.4. Is the target error preserved intact?

When `RefactoredEngine.execute("BAD")` throws `IllegalArgumentException`, `Method.invoke` wraps it in `InvocationTargetException`. The handler retrieves `getCause()`, logs the error, and rethrows the cause. The caller catches the exact `IllegalArgumentException` with message `invalid id`. It is strictly **instrumentation**, never turning failures into fake values.

### 8.5. Limitations of the example

- JDK dynamic proxy intercepts **calls going through the proxy**, not internal target executions.
- The interface marker is read directly from the `Method` passed to the proxy; method annotations placed only on concrete implementations are not automatically “merged” there by Java reflection.
- `method.getDeclaringClass() == Object.class` handles three core `Object` methods with proxy identity semantics. That is not an equality policy suited to every domain.
- The code runs sequentially; `AtomicInteger` merely demonstrates a thread-safe counter if multiple threads update it, without making targets thread-safe.
- There is no annotation processor, aspect compiler, bytecode weaving, or pointcut DSL here.
- There are no signature collisions across multiple interfaces; if present, verify the specific proxy's method-resolution behavior.
- Does not prove “every critical operation is annotated”; that belongs to design review and coverage tests.
- Does not measure transaction commits, async completions, or retries; the counter counts only proxy invocation matches.

### 8.6. Exercise to extend the demo

Add an implementation `RemoteEngine` in another package/module still implementing `Gateway`; wrap it via the same factory and confirm `execute` is observed. Renaming private helpers inside `RemoteEngine` must leave the selector unaffected.

Try removing `@Boundary` from the interface method and verify `MATCHED=0` while target methods still run. Try placing the marker **only** on the implementation method and note that the demo's proxy matcher will not match unless the interface method carries it. That is a useful test of metadata lookup contracts.

## 9. Internal signatures: why one refactor can change the join-point set

### 9.1. Internal renames

Method `calculateInternalTotal(Order)` is renamed `recalculateTotals(Order)`. If a selector matches the exact name, it stops matching. Business behavior still works, so functional tests miss the lost metrics/audit.

### 9.2. Moving across packages

Method `PaymentHelper.authorize` moves from `legacy.impl` to `payment.internal`. A wildcard `within legacy.impl..` loses the match. Package boundaries also affect Java visibility, reflection access, and JPMS exports/opens.

### 9.3. Adding overloads

Previously there was `process(String)`, now `process(Request)` is added. A selector matching name `process` matches both. If only `process(Request)` represents the public operation, the old overload might become a helper, causing metrics/audits to double-count whenever one calls the other.

### 9.4. Changing parameter representation

Changing `int amountInCents` to `Money amount` is a type-safety improvement. If the pointcut binds `charge(int)`, it breaks even though `charge` still exists in the new interface.

### 9.5. Generic erasure and bridge methods

Java generic APIs can generate **bridge methods** to preserve overriding semantics after type erasure, depending on compilation. Reflection matchers inspecting runtime methods may see synthetic/bridge entries; AOP engines may apply their own rules to skip or merge them.

Do not assume source-level methods map 1-to-1 to bytecode or reflection join points. Test generic interface implementations, covariant returns, and bridge methods whenever double counting matters.

### 9.6. Private, final, and static methods

Some proxy-based interception models have limits on private, final, or static methods; weavers may support different join-point kinds. A selector matching a private helper name does not guarantee the current tool can intercept it.

**Scope note:** this accurately describes Java and general AOP; verify actual match/interception capabilities on your chosen engine and toolchain rather than assuming all engines behave identically.

## 10. Binary APIs differ from internal source signatures

A **public interface method** may belong to a compatibility contract. A private helper can be renamed at any time during refactoring.

Yet “public” does not automatically mean stable:
- A public method can sit inside an internal package offering no compatibility guarantee.
- A public interface can still be module-internal API.
- A package-private method might be a team-managed architectural boundary unsuitable for cross-module use.
- Generated and bridge methods can be `public` in bytecode while not intended for callers.

A stable selector needs a **semantic contract** published by maintainers, not just a visibility modifier.

### 10.1. Creating a boundary vocabulary

For example, a system establishes governed terms:
- `BusinessCommand`
- `QueryBoundary`
- `ExternalDependencyCall`
- `AuditedMutation`
- `RetryableRead`

Each term should define:
- Which operations belong to the group?
- Which operations are intentionally excluded?
- Are handle-returns or task completions counted?
- Are internal calls counted?
- Are annotations/interfaces required?
- Who approves additions/removals?
- Is it for security or only instrumentation?

### 10.2. Avoid “catch-all” buckets

If a broad pointcut applies tracing+audit+retry+authorization to every method named `execute`, a newly added non-idempotent command can accidentally get retries. The broader the selector, the more strictly policies need role separation and review.

### 10.3. When contracts change, selectors may rightly change too

Limiting coupling does not mean pointcuts **never change**. If a published business boundary genuinely changes (splitting use cases or altering semantics), advice placement should be intentionally revisited. The goal is **changing only when contracts change**, not breaking on helper renames.

## 11. Choosing call vs. execution join points has major impact

Some AOP models distinguish:
- **Call join point:** the site calling a method.
- **Execution join point:** execution of the method body itself.
- **Initialization/field/constructor events:** where supported by the engine.

To measure one logical operation, call and execution can produce different counts:
- One method may be called multiple times by callers.
- A proxy sees wrapper calls while missing direct calls.
- Execution-level AOP sees internal invocations that call-site pointcuts miss.
- Async calls return early while actual tasks continue.
- Retries execute the same method body multiple times.

Therefore, **stabilizing method names is not enough**; choose the **join-point kind** matching your semantics.

### 11.1. Self-invocation

In delegating proxies:

~~~text
Caller -> proxy.outer()
             -> target.outer()
                    -> this.inner()
~~~

The handler generally misses `inner()` because the target invokes `this.inner()` directly. If `inner`'s pointcut must catch all executions, proxy-only interception may be insufficient. Do not try fixing that by changing package wildcards; inspect the **interception boundary**.

### 11.2. Aspect weaving observes differently from proxies

Source/bytecode weaving can inject code at execution or call sites according to engine-supported join-point kinds. Still, weaving scope, classloaders, and generated artifacts govern actual coverage. Never claim direct weaving automatically covers every call path.

### 11.3. Choosing trusted boundaries

If the concern is **mandatory** security/authorization, enforce it at a trusted boundary traversed by all accesses. Never rely solely on a pointcut that callers can bypass via raw target references or unwoven modules. A stable interface marker alone does not create a security boundary.

## 12. Extending pointcuts without introducing new implicit dependencies

### 12.1. Separate matchers from policies

The layer selecting join points should not simultaneously hardcode:
- Business eligibility.
- Authorization.
- Audit sinks.
- Retry exception filters.
- Exception mappings.

If everything rides on one wildcard, changing the pattern changes everything. A compositional design uses:
- Selection contract: **which points are chosen**.
- Advice: **what runs at those points**.
- Policy: **conditions permitted to alter outcomes**.
- Ordering: **how nested frames wrap**.
- Testing: **matching, interception, and side-effect verification**.

### 12.2. Pointcut composition

Some engines support combining conditions:

~~~text
BusinessBoundary
AND NOT InstrumentationHelpers
AND NOT HealthChecks
AND WithinAllowedDeploymentModule
~~~

This pseudocode shows:
- Positive role-based selector.
- Negative selector excluding instrumentation recursion and health checks.
- Deployment scope preventing unintended module interception.

When a **module boundary** has a stable naming convention, package/module conditions can be one small clause in a composite selector rather than the entire definition.

### 12.3. Explicit exclusions rather than guessing by name

If every class ending in `Helper` is excluded, a business service named `RiskHelper` gets skipped; `!startsWith("internal")` breaks when teams change naming habits. Prefer formal typed markers/roles or deployment metadata whenever possible.

### 12.4. Define fallback semantics when metadata is missing

If a newly added method lacks an annotation, should it:
- Not match, with tests catching missing coverage?
- Fail build/lint when published boundaries lack markers?
- Match by interface rule as default?

It depends on the concern. Never let an unannotated method silently bypass mandatory security policies.

## 13. Scopes, modules, and package boundaries can be real contracts

Not every package dependency must be eliminated. A module might enforce: “all classes in namespace `company.adapters.outbound` are outbound adapters”. Here the package is an **enforced architectural boundary**, not arbitrary source layout.

### 13.1. Conditions for reliable package-based policies

1. Naming/packaging conventions are documented.
2. CI runs architecture tests/linters preventing misplaced classes.
3. Package moves are reviewed as behavioral changes.
4. Positive/negative matchers are explicit, avoiding overly broad wildcards.
5. Tests run against real compiled/runtime artifacts.
6. Toolchain respects classloaders and module boundaries.
7. An owner maintains versioning.
8. Packages are never treated as the sole security trust boundary.

### 13.2. Java packages and JPMS modules

Package names are namespaces, whereas module descriptors govern exports/opens and reflective access. Aspects relying on reflection into implementation packages can break when modules tighten access, even when name matchers still recognize the method.

If source/bytecode weaving accesses non-public members, verify how the tool handles modules, classloaders, and access restrictions. Do not assume a matching package regex grants reflective invocation rights.

### 13.3. Module reorganization can be a semantic change

If a team moves code from `internal` to `public-api` because ownership policy changed, the pointcut *should* be reviewed. The goal is **avoiding accidental breakage**, not forcing selectors to keep matching boundaries whose meaning changed.

## 14. Annotations and interfaces carry stability risks too

Annotation-based selectors still have limitations:

### 14.1. Misplaced markers

A developer annotates a private helper instead of the published operation, instrumenting the wrong unit. Coverage tests and clear docs are needed.

### 14.2. Copy-pasted markers

`@Retryable` gets copy-pasted onto a non-idempotent command, duplicating side effects. Placing a marker does not prove policy safety; verify business semantics.

### 14.3. Markers only on implementations

If a proxy interceptor inspects interface method reflection, markers placed solely on implementation methods are invisible. Conversely, a weaver inspecting target execution declarations may miss interface annotations. Define an explicit **metadata lookup rule**.

### 14.4. Overly broad type hierarchies

Placing a marker on a base interface pulls all subclasses/implementations into the pointcut even when not all operations belong to the concern. Prefer method-level markers or use-case-specific interfaces.

### 14.5. Annotation versioning

Renaming a marker, moving its package, or changing `@Retention` breaks selectors and processors. Relocation requires deprecation and migration plans, not just an IDE rename.

### 14.6. Dynamic proxies and sealed interfaces

JDK proxies can only be generated for interfaces permitted for runtime proxy generation; do not assume every sealed interface can be arbitrarily proxy-implemented. Where runtime proxies cannot be built, proxy-based pointcut strategies cannot cover that boundary. Adapters, explicit composition, or other AOP mechanisms may be needed depending on Java constraints.

## 15. Safely refactoring existing pointcuts

A long-lived module may have dozens of selectors matching `com.old.project.impl..`. You do not have to convert everything to annotations in one commit. Migrate systematically with evidence.

### Step 1 — Inventory pointcuts

List:
- Pointcuts and the advice using them.
- Positive and negative patterns.
- Actual matched classes/methods.
- Whether the concern is metrics, tracing, audit, security, or transformation.
- Effects of missed matches or over-matches.
- Engine, join-point kind, compile-time vs. load-time.

Do not merely count patterns; understand **why** each pattern exists.

### Step 2 — Identify semantic boundaries

From the actual match list:
- Do matches share a domain role?
- Is there a corresponding stable public API/interface?
- Are some helpers matched accidentally?
- Are matches logical operations or internal attempts?
- Are there governed module boundaries?

Define a contract vocabulary before changing selectors.

### Step 3 — Choose the representation mechanism

Consider:
- Interface/role.
- Annotation.
- Named pointcut composition.
- A genuinely stable module-level boundary.
- A validated context predicate with clear lifecycle.
- Direct instrumentation at API boundaries if the tool lacks semantic selectors.

You need not rely on just one criterion.

### Step 4 — Establish a baseline match set (golden set)

Run tests/inspections to establish:
- Join points that must match.
- Join points that must never match.
- Optional join points.
- Expected occurrence counts per workload.
- Direct-target/internal calls currently bypassed.

The golden set is a **specification**, not a blind snapshot of the old matcher, because the old matcher may already be wrong.

### Step 5 — Compare old vs. new selectors

In a test environment, compare coverage:
- Which matches were added?
- Which matches were dropped?
- Are those differences intentional?
- Did advice ordering or side-effect counts change?
- Did dynamic binding/cflow increase overhead?

Avoid enabling two production advices simultaneously if they cause duplicate audits/retries; during comparison phases, use read-only match diagnostics.

### Step 6 — Refactor and run regression tests

Test:
- Renaming implementation classes.
- Moving implementation packages.
- Modifying private helpers.
- Adding new implementations.
- Adding overloads.
- Changing generic types / covariant returns.
- Direct target vs. proxy paths.
- Exceptions, async, and cancellation.
- Module/classloader build variants.

### Step 7 — Monitor deployment

After release, track:
- Expected boundary invocations.
- Join-point match counts.
- Missing instrumentation rates.
- Duplicate events.
- Latency and error shifts.
- Designed policy-bypass detection.

Even a “stable” selector needs maintenance and verification as the system evolves.

## 16. Coverage tests: the minimum requirement to limit coupling

Replacing a wildcard with an annotation merely shifts the risk from “package rename” to “forgotten marker”. The solution is **treating coverage tests as a contract**.

### 16.1. Positive tests

Ensure advice runs:
- On primary interface boundaries.
- With both old and new implementations.
- After an implementation changes packages.
- With valid subclasses or proxies.
- On both normal returns and exceptions.
- With generic/overloaded methods per published semantics.

### 16.2. Negative tests

Ensure advice **does not run**:
- Out-of-policy health checks or diagnostics.
- Internal helpers inside implementations.
- Differently named methods in the same package.
- `Object` methods (`equals`, `hashCode`, `toString`) if excluded from the concern.
- Newly added unmarked public helpers.
- Disallowed tenant/module methods.

### 16.3. Simulated refactor tests

A contract test can define two implementations of one stable interface with different class names, as in the Java demo. With real AOP engines, create test fixtures in separate packages/modules and assert the matched set stays unchanged.

### 16.4. Test actual activation, not expression evaluation alone

A metadata matcher may return true for a method while the proxy was never created/registered or calls bypass directly to the target. Integration tests must **call through the real runtime boundary** and assert advice events are actually emitted.

### 16.5. Test error behavior, not only log counts

If logging advice throws on the failure path, it can mask the target's error. If around advice retries and re-runs an external command, match counts may look right while domain contracts fail. Check **results, exceptions, side effects, and ordering**.

## 17. Runtime discovery, bridge/synthetic methods, and compiler-generated code

### 17.1. Which declarations does reflection return?

`Class.getMethods()` returns public methods including inherited public methods. `getDeclaredMethods()` returns methods declared directly on the class, excluding inherited ones. The two APIs do not return identical sets.

A runtime matcher using one API while pointcut docs describe the other is painful to debug. When writing custom matchers, know exact metadata sources and method identities.

### 17.2. Bridge methods

Generics and covariant overriding can generate bridge methods. `Method.isBridge()` and `Method.isSynthetic()` help inspect metadata under reflection; however, filtering/merging bridge methods must align with the goal.

Never write a rule “skip all synthetic methods” without understanding whether the engine relies on them to preserve dispatch.

### 17.3. Lambdas and generated types

Class names of lambdas, generated proxies, anonymous classes, or code-generated types are unstable and unpublished. Matching runtime class names with regular expressions as a business boundary is very brittle. Target interface/role/metadata at the boundary instead of hardcoding generated class names.

### 17.4. Build artifacts vs. source views

Bytecode-level pointcut matching reflects compiled descriptors that differ from source-level generic type names. If criteria rely on generic parameterization, choose supporting tools/metadata and test the real implementation rather than assuming JVM runtime preserves full generic type semantics across every dispatch.

## 18. Aspect ordering: decoupling selectors alone is not enough

A single operation may match simultaneously:
- Authorization.
- Caching.
- Retries.
- Metrics.
- Tracing.
- Auditing.

If pointcut abstraction causes them to converge on a new boundary, **ordering** can alter outcomes:

~~~text
Auth(Cache(Target))
versus
Cache(Auth(Target))
~~~

With cache short-circuiting, inner authorization can be bypassed on cache hits. Conversely, `Metrics(Retry(Target))` vs. `Retry(Metrics(Target))` measure logical calls vs. per-attempt counts differently.

Those are **behavioral consequences**, not merely performance details.

### 18.1. Stable matchers do not guarantee stable ordering

A selector may stay untouched after refactoring while aspect registration/precedence shifts when adding modules, changing builds, or altering classloaders. Declare ordering contracts explicitly per engine and test the effective chain.

### 18.2. Overmatching hurts worse than missing metrics for some policies

If a pointcut suddenly expands to match all methods in `*.service.*`, a retry aspect can repeat data-modifying writes; a logging aspect can leak secrets; a transaction aspect can open/close resources in the wrong scope.

Maintain strong negative coverage especially for advice that **alters outcomes or side effects**.

### 18.3. Security requires trusted enforcement

A permission aspect working well on proxies may still fail to guard direct calls. Even a stable annotation-based selector does not prove every entry path traverses a trusted boundary. Design authorization as a security invariant, not merely a naming convention.

## 19. Performance: pattern matching and metadata lookup

A broad pointcut increases the number of instrumented join points, adding overhead to:
- Advice invocations.
- Reflection/metadata resolution.
- Context/binding allocations.
- Tracing/metric events.
- Lock contention/aggregation.
- Log I/O and serializing args/results.
- Class loading/weaving work.

### 19.1. Do not guess costs solely from selector type

“Annotation matching is always slower than package matching” or vice versa is not universally true: many engines resolve selectors at compile/load time or cache metadata. Performance depends on the pointcut model, caching, JIT, actual matched join counts, and advice bodies.

### 19.2. Main costs usually sit in advice behavior

Advice writing JSON of every argument to disk often costs far more than metadata matching. Overbroad selectors produce massive log volumes, secret exposure, or high-cardinality metrics. Optimize by starting with **accurate scope**, then profiling CPU, allocations, and latency.

### 19.3. Metadata caches carry lifecycle risks

Building custom `Map<Method,Descriptor>` caches can retain references to classes and classloaders across hot reloads or plugin unloads. Use proper registry ownership, eviction, or weak references so metadata caching does not become a memory leak.

### 19.4. Semantic boundaries reduce noise

Selecting one public operation instead of ten internal helpers makes traces clearer, cuts event volume, and avoids confusing per-attempt with per-request metrics. When low-level profiling is actually needed, internal join points remain valuable if maintained within the module.

## 20. Decision matrix: package, signature, interface, or annotation?

| Situation | Favored mechanism | What to verify |
| --- | --- | --- |
| Stable public business API | Interface/role boundary. | Proxy/weaving coverage, method semantics. |
| Unrelated types sharing a concern | Marker annotation or named selection. | Governance, retention, lookup rules. |
| Internal storage attempts published by module owner | Named internal boundary/signature. | Refactor tests, owner/versioning. |
| Selecting operations strictly inside an enforced layer | Package/module plus architecture checks. | Rename/move reviews and exclusions. |
| Cannot modify third-party source | Adapter/instrumentation at owned boundary. | API availability, deployment/classloaders. |
| Mandatory privacy/security enforcement | Trusted entry point / domain boundary. | Direct calls, bypasses, authorization tests. |
| Generated/proxy implementations with shifting runtime names | Interface/contract metadata. | Never rely on generated class names. |
| Generic methods with bridges/erasure | Stable logical method identity. | Engine handling of synthetic/bridge methods. |
| Async task completion metrics | Async completion hook/policy. | Never confuse method return with task end. |
| Temporary debug profiling of private helpers | Short-lived internal selector. | Never promote to a production contract. |

**No single strategy wins every row.** Always document **what the selector governs**, **who maintains it**, and **how drift is tested**.

## 21. Roadmap for architecting a reusable AOP module

### 21.1. Vocabulary layer

Define stable concepts:
- Logical business operation.
- External dependency attempt.
- Auditable mutation.
- Retryable idempotent read.

Document these concepts with examples and anti-examples.

### 21.2. Binding contract layer

Choose the representation:
- Interface method declaration.
- Typed annotation.
- Explicit API wrapper.
- Engine-specific named pointcut.
- Stable module/package boundary (when enforced).

Keep business concerns ignorant of each team's implementation packages.

### 21.3. Independent advice layer

Advice receives typed/contracted context and avoids hardcoding:
- Caller package prefixes.
- Concrete service classes.
- Private helper names.
- Generated proxy class names.
- Implicit ordering across aspects.

Observers return original results/errors unless transformation policy is documented. Per-invocation state stays local; shared metrics use appropriate concurrent primitives.

### 21.4. Integration test layer

Run a test matrix across implementations, packages, and refactor fixtures. Snapshot matched operations while avoiding brittle snapshots of unstable generated bytecode details.

### 21.5. Operations layer

Monitor coverage/drift, instrumentation failures, performance, and security policies. When an interface upgrades to a new API version, review aspect migration explicitly instead of assuming wildcards will “just catch it”.

## 22. Common mistakes and fixes

**“The pointcut matches all methods in package `impl`, so we're good.”** Not if the package is an organizational detail subject to refactoring. Prefer semantic boundaries or enforced package architectures.

**“Renaming a helper is a refactor that can't change behavior.”** It changes aspect behavior if selectors depend on helper names. Write refactor regression tests.

**“An annotation is on the interface, so reflection on the implementation always sees it.”** Wrong regarding Java method annotation inheritance. Verify lookup sites.

**“An interface marker guarantees the method is intercepted.”** No. Proxy creation, weaver scope, call paths, and join-point kinds all matter.

**“Just change the pointcut to public methods.”** No. Public methods can include helpers, overloads, or methods with differing semantics.

**“Name-based matchers don't change when overloads are added.”** False; new overloads can match unintentionally.

**“Full generic types appear in runtime method descriptors.”** Java has erasure and bridge methods; check metadata sources and engines.

**“Abstracting a pointcut eliminates coupling.”** Not if it still hardcodes a package inside.

**“Adding an annotation affects only logging.”** It can trigger multiple advices if the same marker drives retries, audits, or security. Separate policy vocabularies.

**“Async callback failure equals method invocation throw.”** No. Methods return pending stages normally while stages fail later.

**“Metrics counts are always success counts.”** Not if incremented before `proceed()`; that counts attempted invocations.

**“Putting authorization on a proxy protects every underlying method.”** Not if direct-target or self-invocation bypasses exist.

**“Broadening wildcard scopes only measures more.”** It can trigger side effects like retries, masking, or resource handling on unsuitable operations.

**“Generated proxy class names are stable APIs.”** Never match on generated names.

**“One passing test after a rename means instrumentation covers everything.”** No. Verify positive/negative coverage, failures, async, direct calls, and integrated artifacts.

## 23. Applied exercises with answers

### Q1 — Package refactor

An aspect measures all methods in `billing.impl`. The team moves implementations to `billing.engine` while keeping the `BillingPort` API unchanged. Why did metrics vanish?

**Answer:** The matcher depended on package paths instead of semantic boundaries. Move selection to a stable interface/role or a governed named selector tested across package renames.

### Q2 — Internal helper rename

A pointcut matches `saveInternal`, which gets inlined into `save`. Business behavior stays identical, yet auditing stops running. How to improve?

**Answer:** Place auditing at the real operation boundary (e.g., public commit/event) or define an explicit contract for storage attempts; never rely on internal helpers lasting forever.

### Q3 — Interface annotations

`Gateway.execute` is annotated, and the overriding implementation has no annotation. Does Java reflection on the implementation method automatically see the interface annotation?

**Answer:** Not by default. In the demo, the handler inspects the interface `Method` passed to the proxy, so it sees the marker. Other engines need explicit metadata lookup rules.

### Q4 — Overloads

`process(String)` is measured. The team adds `process(Request)`; the pointcut matches only the name `process`. What is the risk?

**Answer:** It may match an out-of-policy operation or double-count when one overload delegates to the other. Test exact signatures and roles.

### Q5 — Bridge methods

A generic class overrides a method, producing a bridge method. Could the method be logged twice?

**Answer:** Possibly, depending on the engine/matcher. Inspect synthetic/bridge methods and join-point semantics rather than assuming one source method produces one event in every model.

### Q6 — Direct targets

One test calls the service through a proxy and sees advice run. Another caller holds the raw target and calls it directly without advice. Where is the flaw?

**Answer:** Interception coverage/boundary, not package naming. Mandatory policies require controlling access at trusted boundaries or using an appropriate interception mechanism.

### Q7 — Retry markers

A developer copies a retry marker onto a non-idempotent money-transfer method. Does marker-based selection make it safe?

**Answer:** No. Markers only select join points; idempotency and allowed failure conditions are domain policies requiring review and testing.

### Q8 — Packages as architecture

A project enforces placing all outbound adapters in `app.outbound` via architecture tests. Are package pointcuts always bad?

**Answer:** No. When packages are governed architectural contracts, package-based selection can be sensible. Still monitor moves, exclusions, and tool scope.

### Q9 — Async success

`submitAsync()` returns a pending future. Around advice reports success right after `proceed()` returns. Did it measure task completion?

**Answer:** Not yet. It observed only returning the handle; hook terminal outcomes when measuring task success.

### Q10 — Shared named pointcuts

Trace, audit, and retry all share a named pointcut `OperationBoundary`. The team expands the selector to include a query method. What is the risk?

**Answer:** All three concerns apply together, including unwanted retries or audits. Separate selection vocabularies or policy predicates and test negative cases.

### Q11 — Generic API refactors

An API changes `load(String)` to `load(Key)`, and a `String`-hardcoded selector breaks. Must you keep `String` forever for AOP to work?

**Answer:** No. Update pointcuts alongside published contracts, or target governed roles/markers. Never preserve weakly typed APIs for the sake of brittle selectors.

### Q12 — Security and markers

A method needing authorization forgot `@Protected`. Can “no match” mean “allowed”?

**Answer:** Not safely; trusted authorization boundaries must uphold invariants. Fail build/lint checks when published operations lack policy metadata and test bypass paths.

### Q13 — Generated class names

An aspect matches class names starting with a prefix emitted by a proxy generator. After a JDK upgrade, names change. Conclusion?

**Answer:** Generated class names are not semantic contracts. Match interface/API boundaries or tool-provided stable metadata.

### Q14 — Logical vs. attempt metrics

An operation retries three times, with `Metrics` inside retry. Is count=3 correct?

**Answer:** Yes if the metric counts **attempts**. Wrong if dashboards label it **logical operations**. Align pointcuts and aspect ordering with the unit being measured.

## 24. Checklist for designing and reviewing resilient pointcuts

1. **Goal:** Which logical boundary does the concern truly target?
2. **Abstraction:** Is there a published interface, role, or annotation?
3. **Ownership:** Who is authorized to change the selector contract?
4. **Package:** If using package matchers, is the package an enforced architectural boundary?
5. **Signature:** Are refactor-prone internal method or parameter types hardcoded?
6. **Overloads:** Will adding same-named methods cause unintended matches?
7. **Generics:** Have bridge, synthetic, and covariant behaviors been evaluated?
8. **Join-point kind:** Which of call, execution, or proxy invocation does the engine support?
9. **Visibility:** Can private, static, or final methods be intercepted under this mechanism?
10. **Metadata:** Do annotations sit on interfaces, implementations, or wrappers? What is the lookup rule?
11. **Retention:** Do markers survive into the required compile/load/runtime phase?
12. **Named selectors:** Can selection logic be shared while keeping semantic contracts clear?
13. **Positive coverage:** Are all required operations matched?
14. **Negative coverage:** Are health checks, internal helpers, and `Object` methods excluded?
15. **Direct paths:** Do direct targets or self-invocations bypass?
16. **Ordering:** Are retry, cache, security, metrics, and audit properly ordered?
17. **Errors:** Does advice preserve exceptions and results?
18. **Side effects:** Could broadening the selector unintentionally multiply target executions?
19. **Async:** Are handle-returns distinguished from task completion?
20. **Security:** Are mandatory policies enforced at trusted boundaries?
21. **Concurrency:** Is shared aspect state thread-safe?
22. **Performance:** Are match counts, logging overhead, cardinality, and p99 measured?
23. **Build:** Do compile/weaving/config settings cover the right artifacts, classloaders, and modules?
24. **Refactor tests:** Do renames, moves, overloads, and implementation swaps preserve intended coverage?
25. **Versioning:** Do annotations, interfaces, and named pointcuts have deprecation/migration plans?
26. **Documentation:** Are exceptions and special rules explained for contributors?
27. **Rollback:** If a selector overmatches in production, is there a safe way to narrow or roll back?

## Conclusion

Limiting dependencies on **package names and internal signatures** is a core requirement for **AOP abstraction and reuse**. Rather than anchoring concerns where implementations happen to have a method named `doInternal`, define a **meaningful, published boundary**: an interface role, marker annotation, semantic named pointcut, or governed module/package boundary. When implementations are renamed, helpers split, packages moved, or new implementations added, pointcuts should need updates only if **the contract itself changes**, never breaking on benign refactors.

No technique is coupling-free. Interfaces and annotations form new contracts requiring ownership and testing; package patterns remain valid when packages are enforced boundaries; proxy-only interception still has bypass paths; bytecode weaving remains subject to build and classloader scopes. To make aspects both **reusable** and **trustworthy**, combine **semantic selectors + explicit ownership + positive/negative coverage tests + real-runtime integration checks**, always upholding return/error, side-effect, concurrency, and security invariants per published contracts.
