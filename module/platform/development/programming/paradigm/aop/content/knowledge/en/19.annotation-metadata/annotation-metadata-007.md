# Combining Explicit Markers with Scope Restrictions

## 1. Why Are Markers Alone or Scope Alone Usually Not Enough?

In **Aspect-Oriented Programming (AOP)**, a **pointcut** specifies the set of **join points** an advice can intercept. With AOP mechanisms supporting selection by annotations/metadata, we can directly tag a method or type with a **marker** to declare it belongs to a concern. Simultaneously, we can restrict selection scope by module, package, type role, API boundary, component, or execution context.

These two dimensions answer **two different questions**:

- **Explicit marker:** "Did the code owner declare that this point belongs to the concern?" For example, `@ObservedOperation` indicates an operation needing metrics/tracing.
- **Scope restriction:** "In which region of the program is this aspect permitted or designed to operate?" For example, only within a public module, APIs belonging to a transactional role, or objects inside a defined trust boundary.

If selecting by marker alone, a debug method or internal helper accidentally given the same annotation as a business method could be processed by advice, causing excessive logging, data leaks, or bad retries. If selecting solely by package/role, the aspect could touch every method in that region, including health checks, getters, helpers, or commands with completely different semantics. **Combining both** expresses policies much more cleanly.

> **Mental rule:** `SELECT = MARKED && IN_SCOPE && SUPPORTED_JOIN_POINT && NOT_EXCLUDED`. Each condition is part of the selection contract, not a guarantee that the method is already intercepted or that the business policy is sound.

Example of the selected set:

| Join Point | Has `@ObservedOperation`? | In Published Scope? | Selected? |
| --- | --- | --- | --- |
| `BillingApi.charge()` | Yes | Yes | **Yes**, if the join point is supported by the tool. |
| `BillingApi.health()` | No | Yes | No. |
| `InternalMaintenance.cleanup()` | Yes | No | No. |
| `OtherService.ping()` | No | No | No. |

### After This Lesson You Will Be Able To

1. Distinguish marker annotations, type-level scope, package/module scope, call/execution join points, and runtime contextual filters.
2. Model logical **AND / OR / NOT** conditions without precedence bugs.
3. Understand `@Retention`, `@Target`, annotation placement on interfaces/classes, and `@Inherited` limits.
4. Design explicit positive selection paired with domain/module limits, avoiding overmatching from wildcards.
5. Avoid omissions caused by missing selector metadata, proxy bypass, or scope shifting during refactors.
6. Analyze trade-offs: interface role vs package; declaration scope vs runtime scope; annotations on API vs implementation.
7. Protect security, retries, caching, and audits from unintended changes to the matched set.
8. Run a Java 17 example using a JDK dynamic proxy, with three cases: **both conditions / scope only / marker only**.
9. Build positive/negative coverage tests, error-path tests, nested flows, and async tests to prove correctness.
10. Have a checklist to review adding, removing, changing markers, or moving a class to another scope.

**Lesson scope:** general basic and advanced Aspect/AOP principles. Pointcut syntax, annotation lookup, and join-point kind limits depend on the tool; the matcher sketches below are **conceptual pseudocode** unless marked as runnable Java 17.

## 2. Mathematical Model for Selection: Intersection of Sets

Let:
- \(J\): the set of join points visible to the AOP tool.
- \(M\): the set of join points carrying the marker per the chosen **metadata lookup rule**.
- \(S\): the set of join points within the permitted scope.
- \(E\): the set of join points to exclude explicitly.
- \(C\): the set of join points that can actually be intercepted along existing call paths.

Intended set:

\[
P = J \cap M \cap S \setminus E
\]

The set **actually received by advice** also depends on the interception mechanism:

\[
A = P \cap C
\]

With a proxy, `C` usually includes invocations passing **through the right proxy**, not automatically including direct target calls and self-invocations. With a weaving mechanism, `C` is bounded by class/join-point weaving scope and runtime artifacts.

The condition `MARKED && IN_SCOPE` is still only a **selection model**; it does not guarantee every caller goes through the aspect.

### 2.1. Markers Are Positive Intent

A marker can be an annotation placed on a method/type, a published named role, or governed metadata. In the Java example, the marker is a real annotation to illustrate explicitness:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface ObservedOperation { }
~~~

This is an **illustrative snippet**; imports and enclosing context are needed to compile. When the compiler sees the marker on a declaration, readers of the source understand that this operation is opted in for observability under project convention.

### 2.2. Scope Is an Independent Boundary

Scope should not be defined vaguely as "everything with the same marker." It can be:
- A stable API/interface role.
- A module confirmed by ownership.
- A genuinely enforced package boundary.
- A set of target types.
- A meaningful set of join-point kinds (execution rather than call).
- A dynamic control flow supported by the engine.
- A policy allowed to apply only in a trusted location.

A type with a marker can still be **out of scope**. Conversely, an in-scope method is still excluded if unmarked.

### 2.3. Exclusions Should Not Replace Positive Boundaries

You can define a very long list `NOT helper && NOT logger && NOT health && ...`. Yet if the positive selector is "every method in the application," a newly added component can accidentally be selected before review. Use **positive intent + sufficiently narrow scope**, then add exclusions for identified exceptions.

## 3. Common Scope Units

| Scope | Example | Pros | Cautions |
| --- | --- | --- | --- |
| **API interface** | `BillingApi`. | Clear compile-time role; swapping implementations does not necessarily change scope. | Proxy/execution matching and inherited metadata must be verified. |
| **Type annotation** | `@BusinessBoundary` on interface/class. | Explicit intent; moving packages has minimal impact. | Annotations also require governance. |
| **Module** | Only within published business modules. | Aligns with ownership/deployment. | Module graph, classloading, exports/opens. |
| **Package** | `com.example.billing.api`. | Easy to express when packages are true architectural boundaries. | Renames/moves and overmatching. |
| **Subtype relationship** | Implements a role interface. | Focuses on capability. | Can become too broad if the interface is multi-purpose. |
| **Join-point kind** | Method execution only. | Prevents confusing call with execution or field access. | Engine support varies. |
| **Dynamic context** | Inside logical `checkout()` flow. | Tied to the ongoing operation. | Async, nesting, `ThreadLocal`/context propagation. |
| **Tenant/request policy** | Tenant authenticated at trusted entrypoint. | Context-aware. | Do not take security context from untrusted markers/headers. |

### 3.1. Type-Level Scope Does Not Mean Per-Instance Aspect Scope

A type marked `@BusinessBoundary` means the selector recognizes a **kind of API**; it does not mean every object of that type spawns a new aspect instance. Whether aspect state is singleton/per-target/per-flow/per-invocation is an independent **instantiation model**.

### 3.2. Package Scope Needs Architectural Evidence

`com.example.billing.*` can be a sound policy if the package is governed as a boundary with architecture tests. However, if packages are merely convenient folders, using them as security/audit boundaries is brittle. When classes move, regression tests are needed to prove the matched set stayed unchanged or changed intentionally.

### 3.3. Module Scope Differs from Java Package Names

The Java module system controls `exports`/`opens`, whereas packages are namespaces. A matcher looking at packages may still see type names, yet reflection/bytecode weaving can hit module access limits. **"Matching a name"** and **"being able to execute advice"** are two different things.

## 4. Explicit Markers Are a Contract, Not Magic

An `@ObservedOperation` marker answers "the developer **wants** this operation measured." It does not tell you:
- Is the method safe to retry?
- Is logging all arguments permitted?
- Did authorization actually occur at a trusted boundary?
- Is the method synchronous or async?
- Do calls via proxy reach the marked method?
- Are annotations placed where the engine looks them up?
- If the log sink fails, may it fail the business call?

### 4.1. Markers Should Have Narrow Meaning

If a `@Managed` marker simultaneously enables tracing, caching, retries, masking, transactions, and audits, adding the annotation to a new method triggers many side effects at once. Prefer a dedicated vocabulary per policy:
- `@ObservedOperation`: observation.
- `@AuditedMutation`: audit event per contract.
- `@RetryAllowed`: only when the operation is confirmed idempotent/eligible.
- `@Sensitive`: policy handling data needing masking.

These names are design examples, not standard AOP APIs. Markers **must have documentation and tests** for their exact semantics.

### 4.2. Markers Can Be Class-Level or Method-Level

- **Class-level:** all operations of a type may be considered candidates. Easy to govern by role, yet risks being too broad.
- **Method-level:** developers opt in individual operations. More granular, yet risks forgetting to annotate.
- **Parameter-level:** useful for masking/binding argument metadata, though it does not select the whole method automatically.
- **Type-use annotation:** describes the type used at a valid site, not necessarily a join-point selector.

If you want both type and method confirmation, you can use two markers: e.g., `@BusinessBoundary` on the interface, `@ObservedOperation` on the method. That is the **AND** pattern in this lesson.

### 4.3. Must Missing Markers Fail Closed?

Depends on the concern:
- Optional metrics: missing a marker may simply omit measurement, though coverage tests should catch it.
- Mandatory audit: missing a marker can be a severe contract breach; lint/tests or enforcement by a trusted owner is needed.
- Authorization: never treat the marker's presence as the **entire** trust boundary. Callers might take paths bypassing the interceptor.

Markers carry **intent**, not replacements for domain/security invariants.

## 5. Java Annotations: Retention, Target, Inherited, and Metadata Lookup

When selecting by **marker AND scope**, do not only ask "is the annotation present?" — define clearly **where the marker sits** and **on which type scope is evaluated**. If the two lookups inspect different declarations, the intersection `M ∩ S` can select the wrong set of join points.

| Rule | Question to Decide for Marker/Scope Intersection |
| --- | --- |
| `RetentionPolicy` | Does the matcher run via reflection (`RUNTIME`) or use source/classfiles at weaving time? |
| `@Target` | Is the marker on method, type, or parameter? Is the scope marker at the same level as the operation marker? |
| `@Inherited` | Does it rely on a superclass type? Does **not** auto-inherit method/interface annotations. |
| Method lookup | Does the proxy provide an interface `Method` or does an execution matcher see the implementation method? |
| Repeatable/meta markers | Does the consumer actively unpack repeatable annotations and search meta-annotations? |

For instance, if `@ObservedOperation` is placed on an **interface method** yet the matcher only checks `implementationMethod.isAnnotationPresent(...)`, the "marker" check can evaluate to false even though the use case was annotated per contract. Specify and test **interface → implementation lookup** in the chosen direction; Java reflection does not auto-merge a unified annotation set across all interfaces, superclasses, and overrides. Similarly, a type-level scope marker on an interface does not automatically become an annotation on the concrete implementation.

**Practical design:** pinpoint the method under consideration, resolve marker + scope into two Booleans under the same metadata policy, then apply `AND` (and exclusions) with tests. Do not equate valid annotations with AOP engine **coverage**; even when the condition is true, direct target calls can still bypass a delegation proxy.

## 6. Boolean Combinations: AND, OR, NOT for Pointcuts

Model:

~~~text
# Pseudocode, not standard syntax of any specific AOP engine.
select(
    isMethodExecution
    AND hasMarker(ObservedOperation)
    AND inScope(BusinessBoundary)
    AND NOT isInfrastructureMethod
)
~~~

### 6.1. Use Cases

- **AND:** select only methods that are annotated **and** inside the approved boundary.
- **OR:** accept any of the published scopes, e.g. `BillingApi OR ShippingApi`.
- **NOT:** exclude a specific method/role, e.g. `healthCheck` or `TelemetryExporter`.
- **Context predicate:** activate only when a valid flow context exists, per engine capabilities.

### 6.2. Parentheses Matter Greatly

These two formulas are not equivalent:

~~~text
(MARKED AND BILLING) OR SHIPPING

MARKED AND (BILLING OR SHIPPING)
~~~

The first formula **selects every method in SHIPPING** even if unmarked; the second requires the marker in both scopes. A selector with mistaken `AND/OR` precedence can cause severe **overmatching**.

Because syntax and precedence vary across pointcut languages, use explicit grouping and write both positive/negative tests instead of relying on memory about precedence.

### 6.3. Both Overmatching and Undermatching Are Dangerous

- **Overmatching:** retry advice applied to non-idempotent commands; logging reading secrets; transaction scopes opening wrongly.
- **Undermatching:** missing telemetry, mandatory audits not emitted, authorization policies bypassed if this is the sole enforcement point.
- **Matching the wrong unit:** metrics meant to measure one logical operation actually counting helper attempts; async task success recorded when the method returns a stage.

Define the **unit of observation** before finalizing the selector.

## 7. Runnable Java 17 Example: Method Marker AND Interface Scope

This example demonstrates combining two selection signals on a **JDK dynamic proxy**. It is an example of **AOP-like interception** in plain Java, not simulating every weaving style.

Conditions for recording `ADVICE`:
1. The interface view passed to the proxy has `@BusinessArea` at the **type level**.
2. The interface method has `@ObservedOperation` at the **method level**.

We prepare three test cases:
- `BillingApi.charge`: **marker yes + scope yes**, observed.
- `BillingApi.health`: **marker no + scope yes**, not observed.
- `InternalApi.cleanup`: **marker yes + scope no**, not observed.

We also add a target failure `charge("BAD")` to verify marker logic still applies on the failure path and the handler forwards the original exception.

Create the file **`MarkerScopeDemo.java`**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicInteger;

public class MarkerScopeDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    public @interface BusinessArea { }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface ObservedOperation { }

    @BusinessArea
    public interface BillingApi {
        @ObservedOperation
        String charge(String id);

        String health();
    }

    public interface InternalApi {
        @ObservedOperation
        String cleanup(String id);
    }

    static final class BillingTarget implements BillingApi {
        @Override
        public String charge(String id) {
            System.out.println("TARGET charge " + id);
            if ("BAD".equals(id)) {
                throw new IllegalArgumentException("bad id");
            }
            return "PAID:" + id;
        }

        @Override
        public String health() {
            System.out.println("TARGET health");
            return "UP";
        }
    }

    static final class InternalTarget implements InternalApi {
        @Override
        public String cleanup(String id) {
            System.out.println("TARGET cleanup " + id);
            return "CLEAN:" + id;
        }
    }

    static <T> T observed(
            Class<T> view,
            T target,
            AtomicInteger selectedCount) {
        if (!view.isInterface() || !view.isInstance(target)) {
            throw new IllegalArgumentException("invalid interface view");
        }

        boolean inScope = view.isAnnotationPresent(BusinessArea.class);

        Object proxy = Proxy.newProxyInstance(
                view.getClassLoader(),
                new Class<?>[] { view },
                (proxyObject, method, arguments) -> {
                    if (method.getDeclaringClass() == Object.class) {
                        return switch (method.getName()) {
                            case "equals" -> proxyObject == arguments[0];
                            case "hashCode" ->
                                    System.identityHashCode(proxyObject);
                            case "toString" -> "MarkerScopeProxy";
                            default -> throw new UnsupportedOperationException(
                                    method.getName());
                        };
                    }

                    boolean selected = inScope
                            && method.isAnnotationPresent(
                                    ObservedOperation.class);

                    if (selected) {
                        selectedCount.incrementAndGet();
                        System.out.println(
                                "ADVICE before " + method.getName());
                    }

                    try {
                        Object result = method.invoke(target, arguments);
                        if (selected) {
                            System.out.println(
                                    "ADVICE after " + method.getName());
                        }
                        return result;
                    } catch (InvocationTargetException wrapped) {
                        Throwable cause = wrapped.getCause();
                        if (selected) {
                            System.out.println(
                                    "ADVICE error " + method.getName()
                                    + " "
                                    + cause.getClass().getSimpleName());
                        }
                        throw cause;
                    }
                }
        );

        return view.cast(proxy);
    }

    public static void main(String[] args) {
        AtomicInteger matches = new AtomicInteger();
        BillingApi billing =
                observed(BillingApi.class, new BillingTarget(), matches);
        InternalApi internal =
                observed(InternalApi.class, new InternalTarget(), matches);

        System.out.println("CHARGE=" + billing.charge("A"));
        System.out.println("HEALTH=" + billing.health());
        System.out.println("INTERNAL=" + internal.cleanup("X"));

        try {
            billing.charge("BAD");
        } catch (IllegalArgumentException failure) {
            System.out.println("ERROR=" + failure.getMessage());
        }

        System.out.println("SELECTED=" + matches.get());
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac MarkerScopeDemo.java
java MarkerScopeDemo
~~~

**Expected stdout, in exact order:**

~~~text
ADVICE before charge
TARGET charge A
ADVICE after charge
CHARGE=PAID:A
TARGET health
HEALTH=UP
TARGET cleanup X
INTERNAL=CLEAN:X
ADVICE before charge
TARGET charge BAD
ADVICE error charge IllegalArgumentException
ERROR=bad id
SELECTED=2
~~~

### 7.1. Why Is `charge("A")` Selected?

`observed(BillingApi.class,...)` confirms `BillingApi` has `@BusinessArea`, so `inScope=true`. When the client calls `billing.charge("A")`, the JDK proxy handler receives the interface `Method` carrying `@ObservedOperation`, so `selected=true`. The handler increments `matches`, prints the before line, invokes the target, and prints after. The caller receives `PAID:A`.

Nothing relies on package names or concrete class `BillingTarget`; a new object implementing `BillingApi` passes through the same factory policy as long as it preserves that interface contract.

### 7.2. Why Is `health()` Excluded Despite Being in Scope?

`BillingApi` is in scope, yet the `health` method **has no marker**. `inScope && marked` is false. The proxy still **delegates normally** to the target, printing `TARGET health`, without any advice lines. This is a negative test proving **scope alone is not enough**.

### 7.3. Why Is `cleanup()` Excluded Despite Having the Marker?

`InternalApi.cleanup` has the marker, yet `InternalApi` **lacks** `@BusinessArea`. Thus `inScope=false`; even though the method is annotated, `selected=false`. The target still runs, but without instrumentation. This is a negative test proving **marker alone is not enough**.

### 7.4. Why Is `SELECTED=2`?

Two invocations were selected: `billing.charge("A")` and `billing.charge("BAD")`. `health()` and `internal.cleanup()` were not selected. The counter increments **before** calling the target, so it reflects **attempted selected calls**, not successful completions.

To distinguish successes from failures, use separate counters on the return/throw paths and set clear measurement policies per business logic.

### 7.5. Does the Target Error Preserve Its Type?

When the target throws `IllegalArgumentException("bad id")`, reflective `Method.invoke` wraps the exception in `InvocationTargetException`. The handler extracts the cause, prints the failure log, and `throw cause`, so the caller catches `IllegalArgumentException`. Selection conditions do not alter the target's error contract.

### 7.6. What Are the Limits of This Code?

It restricts **instrumentation to the interface proxy boundary**, without modifying `BillingTarget` or `InternalTarget`. If a caller holds the target and calls it directly, the handler does not run. If the target calls `this.charge(...)`, that invocation also does not automatically go through the proxy. It does not use bytecode weaving or an AOP engine's pointcut DSL.

### 7.7. Key Assumptions of the Demo

- Each proxy has only one interface, so method resolution has no ambiguity from duplicate methods across multiple interfaces.
- Annotation lookup intentionally reads only **declarations on the interface** passed to `observed`, without merging implementation annotations.
- `BillingApi` and `InternalApi` are public nested interfaces, and `@BusinessArea` and `@ObservedOperation` have runtime retention.
- `Object.equals/hashCode/toString` are handled by **proxy identity**; that is an example policy and does not mean target and proxy share the same identity.
- `selectedCount` uses `AtomicInteger`, suitable for aggregate counting if multiple threads invoke the proxy. The target itself may still not be thread-safe in other situations.
- `method.invoke` can throw errors other than `InvocationTargetException`, such as access/argument-setup errors; the code focuses on exceptions from the business target.
- The code does not enforce authorization, durable audits, retries, transactions, or async completion.
- A marker type does not become an aspect instance scope; `inScope` is a Boolean captured in the factory per view, not a task context.
- It does not prove every engine shares the same annotation inheritance or pointcut syntax.

## 8. Designing Boundaries by Interface vs by Package

In the example, scope is a marker on `BillingApi`. Another project might restrict by architecturally governed packages or modules:

~~~text
# Pseudocode
hasMethodMarker(ObservedOperation)
AND declaredInModule("billing-api")
AND isSupportedMethodExecution()
~~~

If the concern applies across multiple modules, you can use:

~~~text
hasMethodMarker(ObservedOperation)
AND (
    implementsRole(BillingOperation)
    OR implementsRole(ShippingOperation)
)
AND NOT isTelemetryInfrastructure()
~~~

### 8.1. When Package-Based Scope Makes Sense

If `com.acme.billing.api` is a namespace reviewed as a public boundary with architecture tests preventing implementation code from leaking in, package-based scope can be durable. However, you need:
- Clear package ownership rules.
- Rename/move tests.
- Include/exclude checks on subpackages.
- Not treating package matching as an authorization boundary.
- Attention to class/module loaders during runtime introspection.

### 8.2. When Interface-Based Scope Makes Sense

If concrete implementations change often while sharing `BillingApi`, a compiler-checked type role can be more stable than implementation package names. Marking `BillingApi` instead of each concrete class decouples semantic intent from how implementations are built.

### 8.3. When a Type Marker on the Implementation Fits

If a concern applies only to certain implementations even though they share an interface, a marker on the **implementation class** may fit. However, the selection rule must explicitly inspect the target's class; if the handler only checks `view.isAnnotationPresent`, annotations on implementations will not be seen automatically.

There is no "annotations everywhere auto-merge"; choose a **source of truth**.

### 8.4. Do Not Assume Scopes Are Equivalent

An object may implement `BillingApi` yet be used outside the billing workflow. An interface-based type scope will still select it on every corresponding proxy call. If policy actually depends on **dynamic context**, add a context condition with a clear lifecycle rather than hoping a type annotation reflects which flow the caller is running in.

## 9. Distinguishing Static Scope from Runtime Context Scope

**Static scope** is typically a condition on declarations/types/modules/packages, decidable at build/load time or proxy creation. **Dynamic scope** relies on execution context such as an active business flow, authenticated principal, or runtime state.

Example:

~~~text
# Pseudocode
methodMarked(ObservedOperation)
AND inOwnedBillingModule()
AND inControlFlow(CheckoutOperation)
~~~

Here:
1. The marker indicates an observable operation.
2. Module/type scope blocks non-billing code.
3. The dynamic flow predicate allows only calls inside the checkout scope.

### 9.1. Can Dynamic Scope Cross Thread Boundaries?

A synchronous control-flow scope based on the call stack does not automatically survive across `CompletableFuture` and executors. If a logical request continues on another thread, explicit context propagation or engine features designed for async are needed.

### 9.2. `ThreadLocal` Does Not Mean Logical Request

If using `ThreadLocal` to store the current flow, restore/remove it in `try/finally`; thread pools reuse threads across different requests. With nested contexts, simply calling `remove()` in the inner scope can wipe out the outer context; use a stack or save the previous value. For async tasks, capture an immutable snapshot and restore it on the worker.

### 9.3. Can Dynamic Runtime Predicates Have Races?

If policy depends on mutable shared state like `currentTenant` in a singleton aspect, two requests can overwrite each other. Per-invocation data must be properly scoped; security/authorization requires a trusted source. Do not put unauthenticated input into context and treat it as proof of privilege.

### 9.4. Measuring at the Right Moment

An around advice selecting `submitAsync` may return `CompletionStage` immediately. The match condition governs a **method invocation**, not whether the stage completed successfully. If the concern needs to measure task outcomes, hook completion per contract and handle cancellation/error/ownership appropriately.

## 10. Join-Point Kind: Also Restrict the Kind of Intercepted Point

Marker and scope are not enough if they select the wrong **kind of join point**.

Some AOP models distinguish:
- **Call:** the code site calling the method.
- **Execution:** when the method body runs.
- **Constructor/initialization:** per engine capabilities.
- **Field get/set:** per engine capabilities.
- **Handler/exception-related:** per engine capabilities.

If a marker is on a method, is it used to select **call** or **execution**? One engine may inspect the interface method at a proxy call; a weaver may inspect implementation execution; reflection-based interception has different metadata.

### 10.1. Include Only the Root or Descendants Too?

If the marker is only on root `checkout()`, selecting calls/executions of the root differs from selecting all methods in the dynamic flow beneath the root. A `within checkout cflow` condition needs separate support; an `@ObservedOperation` annotation does not automatically mark all descendants.

### 10.2. No Matching Outside the Supported Set

If a selector looks right yet the engine does not intercept `private`, `static`, `final`, constructors, or direct field reads under the current model, advice cannot run there automatically. Changing a marker does not turn an unsupported join point into a supported one.

### 10.3. Proxies and Weaving Have Different Capabilities

JDK interface proxies only handle method invocations passing through the proxy interface; source/bytecode weaving can see other join-point kinds depending on the engine. Rely on final artifacts and tool documentation rather than extrapolating from a proxy demo to all weaving strategies.

## 11. Avoiding Overly Broad Scope: Even Observation Has a Cost

A marker on an internal method can get copy-pasted onto all helpers. If scope is declared as an entire module, advice can run heavily:
- Metrics grow in cardinality.
- Loggers emit duplicate events or expose input data.
- Stack traces gain extra frames.
- Trace span trees become noisy.
- System I/O and allocations increase.
- Any instrumentation error can impact the target if not isolated.

### 11.1. Positive Selection Should Match the Unit of Measurement

If wanting to count **logical business operations**, the marker belongs at the public use-case boundary. If wanting to count **storage attempts**, the marker belongs at the attempt boundary. Do not give both the same event name without distinguishing them.

### 11.2. Negative Exclusions Should Be Contractual

For example, a telemetry module has `exportMetrics()` marked due to shared helper annotations, yet an aspect logging `exportMetrics()` calls the exporter itself, risking recursion. Exclude infrastructure modules/types explicitly, or keep marker semantics narrow enough that instrumentation methods are not candidates.

### 11.3. Excluding by Helper Name Can Be Brittle

`NOT *Helper` based on naming conventions can accidentally skip a business operation. Better to have an `InstrumentationInfrastructure` interface/tag or published module ownership attribute. If still using names/packages, govern refactors and write negative tests.

## 12. Markers Cannot Replace Authorization/Security Invariants

One especially important point: **annotations are only metadata**, not privilege certificates.

Suppose `@ProtectedOperation` marks a method requiring permission. If the implementation has a direct call path bypassing the proxy, the `marker && scope` rule does not cover that path. If a developer forgets the marker, the policy may not run. If tenant data sits in an unauthenticated request header, the marker does not turn that value into a trusted principal.

### 12.1. Designing Fail-Safe Boundaries

- Place security invariants at the appropriate trusted entrypoint/domain boundary.
- Govern the set of protected operations with static analysis/contract tests.
- When adding a new operation, verify its authorization policy.
- Verify direct-target/internal calls cannot bypass invariants.
- If advice can short-circuit, check ordering with caching/fallbacks.
- Do not treat package names or `@ProtectedOperation` alone as proof of authorization.

### 12.2. Scope Does Not Mean Tenant Isolation

A `BillingApi` type can serve many tenants. Type-level scope does not know which tenant each caller belongs to. Tenant/principal context must be authenticated and propagated properly, not stored in a shared singleton field applied across all invocations.

### 12.3. Mandatory Audits Differ from Debug Logging

If auditing is a regulatory/business contract requiring durability, "advice logs when marker matches" is not enough. Specify whether events record **before or after commit**, durability, error handling, idempotency, and outbox/transaction boundaries. Pointcuts only help pick interception sites; they do not define event reliability.

## 13. When Multiple Aspects Share the Same Marker and Scope

Suppose `@ObservedOperation` is read by both Trace and Metrics. That is often reasonable reuse. Yet adding Retry, Cache, Audit, and Authorization onto the same matcher can drastically change side effects.

An advice chain:

~~~text
Auth(
  Trace(
    Metrics(
      Retry(
        Target
      )
    )
  )
)
~~~

is merely an illustrative diagram: actual order is decided by the tool/contract. With a single `@Observed` marker for all layers, adding one annotation could accidentally enable retries on a non-idempotent operation.

### 13.1. Separate Observation Vocabulary from Mutation

- Observers: tracing/metrics/logging; ideally preserve results/errors.
- Transformers: cache/fallback/argument normalization; alter outcomes per policy.
- Execution-controllers: retry/timeout; can increase attempts or shift timing.
- Enforcers: authorization/validation; can reject inputs.

These categories should not share a single "enable all" marker without distinguishing eligibility.

### 13.2. Ordering and Short-Circuiting

With `Auth(Cache(Target))`, authorization runs before caching. With `Cache(Auth(Target))`, a cache hit can skip inner authorization. Thus `MARKED && IN_SCOPE` guarantees neither **ordering** nor **coverage when advice short-circuits**.

### 13.3. Return/Throw Contracts

A logging advice matching the right marker/scope that throws `IOException` from a log sink or swallows a target exception still violates the observation contract. Correct scope only solves **where to select**, not **what to do**.

### 13.4. Logical vs Attempt Metrics

`Metrics(Retry(Target))` can count one logical call; `Retry(Metrics(Target))` can count each attempt. In the demo, `SELECTED=2` is the count of **intercepted marked-in-scope invocations** including one error, not the success count.

## 14. Refactoring and Evolution of Annotations/Scopes

Scope restrictions can be defined via interfaces or annotations instead of package names, yet **contracts still evolve**.

### 14.1. When Renaming/Moving Implementations

If scope is anchored to `BillingApi`, a new implementation is still selected when callers use the right interface proxy. This is an advantage of semantic boundaries. However, a new implementation method absent from the interface is not automatically exposed by the proxy.

### 14.2. When Moving Markers

Moving `@ObservedOperation` from an interface method to an implementation method can break matches for the old selector. A migration must either update the metadata-resolution policy or keep compatible annotations during transition.

### 14.3. When Changing Interface Scope

Removing `@BusinessArea` from `BillingApi` causes all method markers in that interface to stop matching in the example. That is a behavioral change to instrumentation, not a pure type-name refactor.

### 14.4. When Adding a New Implementation

A contract test should create a second implementation of the same interface view, confirming marked methods remain observed. Changing the implementation's package/name should not accidentally drop the matched set if scope does not rely on class names.

### 14.5. When Adding Overloads

If adding `charge(ChargeRequest)` and forgetting the marker, it is not selected despite sharing the name. That may be right or wrong per contract. Replacing the pointcut with a name wildcard to "auto-catch all overloads" increases overmatching risk. Put markers on exact declarations and test.

### 14.6. Generics, Bridge, and Synthetic Methods

Generics/covariant overrides can generate bridge methods on compilation. A runtime matcher scanning implementation `getDeclaredMethods()` can see synthetic/bridge methods; a weaver can match them under different rules. Do not assume one source method equals one join point across every toolchain. Test with generic interface implementations if metrics must avoid double counting.

## 15. Reusable Pointcut Structure

A durable design usually separates **vocabulary** from **implementation patterns**.

### 15.1. Define Terms

Examples:
- `BusinessBoundary`: API boundary published by the domain team.
- `ObservedOperation`: operation needing measurement.
- `ApprovedModule`: module permitted by tooling to be instrumented.
- `InfrastructureExclusion`: telemetry exporters, framework helpers, and setup paths to exclude.

### 15.2. Express as a Shared Selector

~~~text
# Pseudocode
NamedPointcut ObservedBusinessOperation =
    hasMethodMarker(ObservedOperation)
    AND hasTypeRole(BusinessBoundary)
    AND withinApprovedModule()
    AND isSupportedMethodJoinPoint()
    AND NOT isInstrumentationInfrastructure()
~~~

Multiple observation advices can reuse the named selector, while still having **individual policies** for logged fields, sampling, counters, and lifecycles.

### 15.3. A Named Pointcut Cannot Fix a Bad Predicate

If `withinApprovedModule` is implemented with an architecturally broken `*.impl.*` wildcard, putting it inside a named pointcut only centralizes fragility. Use architecture tests and owner reviews to ensure the "scope" part expresses its intended meaning.

### 15.4. Ownership

The domain team defines which operations are boundaries; the observability team may manage marker semantics; the platform team manages engines/toolchains; the security team manages trusted authorization. Owners must agree on **which systems are affected by marker and scope changes**.

## 16. Precedence Order When Applying Scope Restrictions

A procedure to use during reviews:

1. **Identify the concern:** metrics, audit, retry, or security?
2. **Identify the logical unit:** request, operation, attempt, internal call, async completion?
3. **Choose the marker:** method/type annotation or explicit role?
4. **Choose the scope:** stable interface, module, enforced package, or dynamic scope.
5. **Choose the join-point kind:** call/execution/other, per engine support.
6. **Choose exclusions:** helpers, health, telemetry sinks, nested/recursive calls.
7. **Define lookup:** interface method vs implementation, annotation inheritance.
8. **Define lifecycle:** advice scope, task scope, context cleanup.
9. **Define order:** cache/retry/auth/metric nesting.
10. **Define failure policy:** target error transparency, instrumentation failures.
11. **Test positive & negative coverage** on the real artifact.
12. **Monitor drift** across refactors/upgrades.

Do not invert the order: starting with a "match everything" wildcard and then figuring out what business contract it represents usually yields vague scopes.

## 17. Mandatory Test Matrix for Marker Combined with Scope

| Test Case | Marker | Scope | Expectation |
| --- | --- | --- | --- |
| Standard business operation | Yes | Yes | Selected; advice runs via proper interception path. |
| Health check in business interface | No | Yes | Not selected. |
| Annotated internal helper | Yes | No | Not selected. |
| Unannotated external class | No | No | Not selected. |
| Add implementation of same interface | Yes on interface method | Yes on interface | Retains selection through right proxy/view. |
| Annotation only on implementation | Yes on impl | Depends | Follows published metadata lookup rule. |
| Rename implementation package | Marker unchanged | Scope semantics unchanged | Intended matches unchanged. |
| Move type to another module | Yes | Changes | Reviewed, no silent overmatching. |
| Add unmarked overload | No on overload | Yes | Not selected unless policy specifies otherwise. |
| Generic bridge method | Depends on metadata | Yes | No double counting outside contract. |
| Direct target call | Metadata present | Yes | Verify intercepted or not per mechanism. |
| Self-invocation | Metadata present | Yes | Do not assume handler sees it if not via proxy. |
| Around advice skips | Yes | Yes | Scope/side effects and inner policy accurate. |
| Target throws | Yes | Yes | Error not swallowed; cleanup proper. |
| Async future fails | Yes | Yes | Distinguish method return from task completion. |
| Retried multiple attempts | Yes | Yes | Metric counts exact attempt/logical unit. |
| Nested flow | Yes | Yes, per flow | Does not mix parent/child contexts. |
| Reused worker thread | Yes | Per task | Old context does not leak into new request. |
| Multiple aspects | Yes | Yes | Ordering/side effects accurate. |
| Untrusted caller spoofing marker-like data | Unrelated to Java declaration | Depends | Never becomes authorization. |

### 17.1. Positive Tests Are Not Enough

If you only assert `billing.charge("A")` produces logs, a buggy matcher `selected = inScope || marked` would also pass the positive test. Assert both negative cases:
- In scope without marker.
- Marked without scope.

This catches **OR instead of AND** bugs very effectively.

### 17.2. Error Paths Are Part of the Selection Contract

A failing method is still a selected invocation if marker/scope match. If a counter is defined as "attempts," it must still count failures. If defined as "successes," increment only normally after target completion. Never blur the two semantics.

### 17.3. Test Metadata in the Right Place

Use reflection/JDK proxies to verify interface method annotations when that is the rule. If an engine matches implementation methods, use fixtures annotated only on interface, only on target, and on both to compare.

### 17.4. Test Execution Scope

A Boolean selector evaluating to true does not prove advice runs. Integration tests must invoke via the proxy or real woven artifact. If security policy is mandatory, assert direct target/internal paths too per the trust boundary.

### 17.5. Test Advice Chain Interactions

Test a cache hit skipping inner advice, a retry that throws then succeeds, and a throwing observer. Verify critical policies are not bypassed, side effects do not repeat unexpectedly, and exceptions are preserved.

## 18. Performance and Cost of Metadata Selection

### 18.1. Do Not Conclude Annotation Matchers Are Always Slow

Some engines resolve pointcuts at compile/load time; another proxy interceptor reads `Method.isAnnotationPresent` per invocation; another implementation caches method metadata. Overhead depends on the engine, runtime, join-point count, advice body, contention, and allocations.

### 18.2. Narrower Scope Reduces Noise

A positive interface scope restricts candidates before calling advice. This can reduce log/metric event volume, recursion, and cardinality. Optimize only when **faithful to the contract**; never drop mandatory operations just to make charts lighter.

### 18.3. Cache Annotation Metadata When Needed

If a custom interceptor reads annotations repeatedly, you can cache `Method -> Descriptor` or details per interface view. Yet storing `Method`/`Class` keys in a global strong-reference cache can retain classloaders longer when plugins unload. Ownership/eviction and avoiding overly broad cache keys are needed.

### 18.4. Main Bottlenecks Usually Sit in Advice Bodies, Not Predicates

An advice serializing JSON of entire payloads can be far more expensive than an annotation lookup. `@ObservedOperation` should not mean "log all parameters/results" by default. Apply field allowlists, sampling, bounded queues, and sanitized data.

### 18.5. Metrics Must Measure the Right Unit

A marked in-scope method can execute multiple times due to retries. If a metric is tagged `logical_operations` while the advice sits inside retry, counts are wrong even though the selector is 100% accurate. Test units of measure and advice order.

## 19. Failure Scenarios and How to Diagnose Them

### Scenario A — Marker Exists Yet Advice Does Not Run

Check in order:
1. Is the marker on the interface/implementation at the right lookup site?
2. Does `@Retention` match the metadata processing stage?
3. Is the type/module/package inside the allowed scope?
4. Is `AND/OR/NOT` grouped incorrectly?
5. Is the join-point kind supported?
6. Is the class/proxy actually instrumented?
7. Did the caller invoke the target directly or via self-call?
8. Did the runtime engine load the right artifact/configuration?

### Scenario B — Advice Runs Too Broadly

- Was `OR` used instead of `AND`?
- Is scope overly broad like `all public methods`?
- Does a type-level marker implicitly apply to all methods per the tool?
- Does a meta-annotation/composed rule match unintended methods?
- Does a target implement multiple interfaces/roles?
- Was an interface `@BusinessArea` confused with a runtime flow condition?
- Is telemetry/exporter exclusion missing?
- Are generated/bridge methods double counting?

### Scenario C — Advice Runs Yet Business Behavior Breaks

- Does around advice return/rethrow per contract?
- Can the log/metrics sink throw an exception masking a target error?
- Were retry/cache/fallback enabled by an inappropriate marker?
- Did nested precedence skip authorization?
- Did shared context race across threads?
- Was async completion recorded at method-return?
- Did a policy rely on an unauthenticated tenant input?

These questions separate **selection** bugs, **interception coverage** bugs, and **advice behavior** bugs.

## 20. Migration Path from a Brittle Pointcut

Suppose an aspect currently selects `com.example.legacy.internal.*.do*`. To migrate to marker + scope cleanly, proceed methodically:

### Step 1 — Inventory and Classification

List currently matched methods and why they belong to the concern. Distinguish public operations, helpers, event handlers, and storage attempts. Even with a tool computing the match set, verify **actual invocations**.

### Step 2 — Establish Semantic Vocabulary

Pick `@ObservedOperation` for operations worth measuring. Pick type/module role `BusinessArea` for permitted scope. Publish that new selection is the **intersection** of both conditions, not the union.

### Step 3 — Annotate Source Under Review

Attach markers on interface methods or implementation methods per the tested lookup rule. Mark type/interface scope where an owner exists. Do not mass-annotate every method automatically just because it matched the old wildcard.

### Step 4 — Write a Golden Coverage Set

Verify:
- Mandatory operations have both marker and scope.
- Out-of-policy methods are excluded.
- Internal methods are not annotated solely to keep old logs.
- Same-name/overload/refactor cases are handled.
- Mandatory security/audit paths have separate enforcement.

### Step 5 — Compare Both Selectors in a Test Environment

Compare **read-only match diagnostics** only if advice causes side effects. Enabling both production advices can duplicate audits, retries, or metrics. Review differences in matched sets by business intent rather than aiming for a blind 100% match with the old set.

### Step 6 — Cut Over Gradually and Test Runtime

Run integration tests on the real artifact, including proxies/weaving, classloaders, interface/implementation metadata, exception paths, async, and concurrency. Verify error contracts and ordering stay intact.

### Step 7 — Monitor Drift and Remove Old Wildcards

After deployment, monitor selected call counts, missing instrumentation, unexpected names, event volumes, and error shifts. Remove the legacy selector once sufficient evidence exists rather than keeping two conflicting mechanisms long-term.

## 21. Common Mistakes

**"Having an annotation is enough to select everywhere."** Not if architectural/trust scope restrictions are needed.

**"Being in the right package is enough."** Not if only marked operations are meaningful.

**"Using `OR` vs `AND` makes little difference."** False; `OR` can widen scope drastically.

**"Type-level markers always appear on method declarations."** No; placement and metadata lookup differ.

**"`@Inherited` propagates interface method markers down to all implementation methods."** No.

**"Runtime reflection sees all annotations even with `SOURCE` retention."** No.

**"A marker means security authorization was enforced."** No; it is only intent metadata.

**"Pointcut matcher matching means advice is guaranteed to run."** No; proxy/weaving coverage and call paths still govern.

**"A proxy selecting an interface method also reads annotations on the implementation method."** Not automatically.

**"Renaming an implementation package does not affect package selectors."** It can break matches if scope hardcodes packages.

**"Within scope, every overload should match."** Not if overloads have different semantics and the marker applies to only one declaration.

**"Having an annotation makes retrying non-idempotent commands safe."** No; retry eligibility needs its own contract.

**"Annotation scope represents per-request state by itself."** No; type markers and task contexts are different concepts.

**"`ThreadLocal` automatically follows async logical operations."** No; explicit propagation is needed.

**"`@Observed` means log all arguments."** No; data minimization/privacy policies are required.

**"One positive test proves an `AND` predicate is right."** No; two negative cases testing each condition are needed.

**"A failing logger should turn target success into failure."** Only if that is a published policy; best-effort observers should not break business results.

**"Two aspects sharing a marker share the same ordering."** No; precedence must be declared separately.

**"Generated/bridge methods do not matter."** They can affect reflection and double counting; test them.

**"Just fixing package name wildcards is enough when migrating."** No; scope semantics and ownership must be defined.

## 22. Applied Exercises with Answers

### Question 1 — Right Marker, Wrong Scope

`DebugApi.cleanup()` has `@ObservedOperation` yet does not belong to the business module. Under `MARKED && IN_SCOPE`, does advice run?

**Answer:** No, assuming no extra selector exists. The marker is a necessary condition, not sufficient by itself.

### Question 2 — Right Scope, Missing Marker

`BillingApi.health()` belongs to `@BusinessArea` without `@ObservedOperation`. Outcome?

**Answer:** Not selected. This is a negative test confirming scope does not pull all methods into advice automatically.

### Question 3 — Changing AND to OR

The predicate is changed to `MARKED || IN_SCOPE`. What is the risk?

**Answer:** Every method in scope or every marked method outside scope can be selected, causing overmatching, metric noise, and side effects from other policies.

### Question 4 — Interface Annotation

The marker sits on `BillingApi.charge`, and the target implementation override omits the annotation. Does Java reflection on the implementation method find the interface marker automatically?

**Answer:** Not by default. In the demo, the handler reads the `Method` on the interface view so it sees it. Other engines must define explicit lookup rules.

### Question 5 — Swapping Implementations

The team replaces `OldBillingImpl` with `NewBillingImpl`, both implementing `BillingApi`. Does the demo selector change?

**Answer:** No, as long as calls pass through the same interface proxy view; the condition inspects `BillingApi` and method annotations, not concrete classes.

### Question 6 — Direct-Target Call

A caller holds raw `BillingTarget` and calls `charge`, bypassing the proxy. Are marker and scope enough?

**Answer:** Not enough to make the handler run; that is a bug or limitation in **interception coverage**, not the predicate.

### Question 7 — Exception

`billing.charge("BAD")` has both marker and scope, and the target throws. If a counter counts selected attempts, does it increment?

**Answer:** Yes. The demo increments before invocation, yielding `SELECTED=2` covering success `A` and failure `BAD`.

### Question 8 — Runtime Retention

A handler uses `Method.isAnnotationPresent`, yet the annotation declares `@Retention(SOURCE)`. Expect the marker at runtime?

**Answer:** No. `RUNTIME` retention is needed for reflection-based selection.

### Question 9 — Authorization

A method lacks a security marker and matches no advice, yet handles sensitive data. Can the fallback solution be "allow" by default?

**Answer:** Not by default. Trusted security enforcement and mandatory contract/architecture tests covering coverage are required.

### Question 10 — Async Metric

A selected method returns a pending future. After-returning advice logs success upon receiving the future. Does it measure task completion?

**Answer:** No; that is merely a successful method return-handle. Measuring task outcome requires hooking completion.

### Question 11 — `cflow` and Type Scope

A join point has both marker and type scope yet is not inside the active checkout flow. If the selector also has `AND inFlow(checkout)`, does it match?

**Answer:** No. The context predicate is a third condition that must hold; the engine needs proper support and propagation.

### Question 12 — Named Pointcut

Trace and Metrics share the named pointcut `ObservedBusinessOperation`. The team adds Retry using that exact same name. What needs review?

**Answer:** The marker only describes observability; it does not guarantee targets are idempotent. Retry needs separate eligibility, attempt/failure policies, and ordering.

### Question 13 — Log Labels

A `charge` method is retried three times. A metric advice inside retry records three events. Is this a bug?

**Answer:** If the metric measures **attempts**, it can be right; if it measures **logical charge operations**, it is wrong. Set selector/ordering to match the unit of measure.

### Question 14 — Metadata Across Modules

Marker and scope match, yet runtime cannot access the method due to module access constraints. Should the warning be ignored?

**Answer:** No. Matching and ability-to-intercept are two stages; adjust toolchain/boundaries validly or use an appropriate wrapper/API.

## 23. Pre-Deployment Review Checklist

1. **Intent:** Does the marker express a single, clear concern?
2. **Placement:** On which method/interface/class is the annotation placed?
3. **Retention:** Is metadata available at the stage the tool uses?
4. **Target:** Does annotation `@Target` match declaration sites?
5. **Lookup:** Does the tool read interface declarations or implementations/targets?
6. **Type scope:** Is there a published role/API boundary?
7. **Module scope:** Is package/module a real architectural boundary?
8. **Dynamic scope:** Does it depend on request/control-flow context with proper propagation?
9. **Logic:** Are `AND`, `OR`, `NOT` used with explicit grouping?
10. **Exclusions:** Are helpers/exporters/health checks excluded intentionally?
11. **Join point:** Which call/execution/constructor/field join points are supported?
12. **Proxy:** Do callers pass through the right proxy?
13. **Weaving:** Have binary/classloader artifacts genuinely been woven?
14. **Self-invocation:** Are internal calls selected or not, by which mechanism?
15. **Generics:** Do overloads/bridges/synthetic methods cause mismatches?
16. **Concurrency:** Does shared aspect state have races, visibility issues, or retain args/results?
17. **Async:** Method return differs from task completion; is lifecycle handled right?
18. **Errors:** Are target results/exceptions masked?
19. **Ordering:** Do retry/cache/auth/metrics have clear precedence and semantics?
20. **Security:** Can trusted enforcement be bypassed by missing markers/scope?
21. **Positive test:** Are marked and in-scope methods instrumented?
22. **Negative tests:** Are marked out-of-scope and unmarked in-scope methods uninstrumented?
23. **Refactor test:** Does renaming/moving implementation classes/packages preserve intended matches?
24. **Migration:** Do marker/type/module changes have versioning and rollout plans?
25. **Diagnostics:** Are missing/extra selected invocations measured?
26. **Performance:** Are advice overhead, metric cardinality, log rate, and p99 reasonable?
27. **Privacy:** Are secrets prevented from being logged simply because a marker exists?
28. **Ownership:** Who approves adding/removing markers and scopes?
29. **Fallback:** When metadata is missing, how does the policy fail safely?
30. **Rollback:** Can scope be narrowed/disabled safely if overmatching occurs?

## Conclusion

**Combining explicit markers with scope restrictions** gives pointcuts both **clear intent at each join point** and **governed application boundaries**. The formula `MARKED && IN_SCOPE` avoids two common mistakes: selecting everything sharing an annotation anywhere, or selecting every operation merely for sitting in the same package/type. When needed, add join-point kind constraints, exclusions, and dynamic context per published semantics.

However, an accurate selector still does not prove advice actually runs or is safe: verify proxy/weaving coverage, metadata lookup, direct/self calls, aspect ordering, error/result contracts, privacy, and security boundaries. The Java 17 demo uses three contrasting scenarios to prove the `AND` predicate and failure path; larger systems should add **architecture governance, positive/negative coverage tests, refactor tests, and runtime integration verification**. The goal is not adding as many annotations as possible, but ensuring **every marker has meaning**, **every scope has an owner**, and **every policy runs in the right place, at the right time, under the right contract**.
