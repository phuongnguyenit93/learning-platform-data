# Fragile Pointcuts When Renaming, Moving, or Overloading Methods in AOP

## 1. Identifying the problem

**Aspect-Oriented Programming (AOP)** uses **pointcuts** to select the **join points** where advice executes. When an application is refactored, method names, class names, packages, interfaces, parameter lists, and call paths frequently change. If a pointcut relies tightly on these details, business code still compiles and runs normally, yet cross-cutting behaviors (logging, transactions, access control, retries, monitoring) can **silently vanish** or **attach to the wrong calls**.

For example, suppose an audit logger initially intercepts `OrderService.submit(String)`. Later the development team:

- Renames `submit(String)` to `place(String)` to match domain language.
- Moves the interface from an old package to a new package.
- Adds an overload `submit(int)` to look up an order by numeric ID.
- Keeps the pointcut expression `execution(* *.submit(..))` unchanged.

Now order creation calls may go unaudited, while the read-only lookup overload is erroneously instrumented. If the advice handles authorization or transaction management, the consequence is not merely a missing log line: it can be a broken execution policy.

This guide helps you:

1. Understand how selectors based on name, package, type, signature, modifiers, and annotations can change meaning after refactoring.
2. Distinguish **false negatives** (missing join points that must be intercepted) from **false positives** (accidentally intercepting join points outside the policy).
3. Design pointcuts around **semantic contracts** and real execution paths while governing contract drift.
4. Handle overloads, overrides, generic bridge methods, inheritance, proxies, and weaving accurately according to the tool model.
5. Test **join point selection scope** and **actual advice execution**, including direct calls, self-invocation, callbacks, and interfaces.
6. Practice with a compilable, runnable Java 17 example demonstrating failures of name/class-coupled pointcuts and how business metadata resolves them.

The focus is **general AOP**. Expressions like `execution(...)` below illustrate a common family of pointcut syntax; do not assume every library or interceptor supports the exact same grammar.

## 2. A pointcut is not a function name

Three concepts must be kept distinct:

- **Join point:** an event or location that can be observed: method execution, method call, field access, object construction, etc. Available kinds depend on the weaving/interception tool.
- **Pointcut:** a predicate selecting join points based on their properties; it may inspect name, signature, type, annotations, lexical scope, runtime target, or other conditions.
- **Advice:** behavior triggered for join points matched by a pointcut, such as writing audit logs, measuring duration, checking permissions, or applying retries.

An illustrative selector:

```text
execution(* example.orders.OldOrderService.submit(..))
```

The intent is to select the *execution join point* of a method named `submit` in a specific type. As soon as that type moves or the method is renamed, the selected join point set can become empty. Even when non-empty, a selector does not by itself prove intended business calls actually route through it.

**Successful compilation does not prove a pointcut is still valid.** A pointcut expression inside a string or configuration file may not be refactored by the Java compiler alongside method symbols, and some mechanisms validate selectors only at startup or when join points appear.

## 3. What makes a pointcut "fragile"?

Let:

- `E`: the set of join points **intended** to be selected by the policy.
- `M`: the set of join points **actually** selected by the pointcut.
- `E \ M`: missed join points (**false negatives**).
- `M \ E`: over-selected join points (**false positives**).

A valid refactor can change both `E` and `M`. Define the **semantic** target first, then verify the selector still captures the updated set.

Example table:

| Change | Original Pointcut | Risk |
|---|---|---|
| Rename `submit` to `place` | Matches name `submit` | Misses operation requiring audit |
| Move `old.orders.Service` to `new.orders.Service` | Matches old class/package FQN | Misses all moved operations |
| Add `submit(int)` | Matches `submit(..)` | Intercepts overload with different semantics |
| Change `submit(String)` to `submit(Command)` | Matches `String` parameter | Missed because signature changed |
| Swap implementation while keeping interface | Matches based on declaring/impl class | May miss depending on join point kind |
| Add override in subclass | Matches only one method or type | May miss actual overriding execution |
| Compiler generates generic bridge method | Counts/matches all reflected methods | May double-count or pick wrong method |
| Switch from proxy call to direct call | Proxy interception | Advice stops running |
| Expand package wildcard | `..*Service.*(..)` | Captures many helpers or unrelated methods |

Fragility results from **depending on volatile details**. This does not mean avoiding exact signatures in all cases: sometimes a specific overload is an important contract. What matters is selecting properties that are **governed and tested as part of the architecture**.

## 4. Three major sources of change

### 4.1. Renaming methods

A pointcut relying purely on the string `submit` stops working when refactored to `place`, even though the business operation is still placing an order. Method names serve API design, not always stable identifiers for **business actions**.

```text
Before:
  OrderActions.submit(String orderId)   -> ORDER_PLACE

After:
  OrderActions.place(String orderId)    -> ORDER_PLACE

Name-based pointcut:
  name == "submit"       // loses ORDER_PLACE after refactor

Action-code-based pointcut:
  action == ORDER_PLACE  // still identifies renamed operation
```

Some renames reveal genuine semantic splits: `save` may previously have handled both creation and update, then split into `create` and `update` with different policies. In that case, do not mechanically copy the same annotation/action code to both. **Selector stability is never more important than an accurate business contract.**

### 4.2. Moving classes, packages, or modules

Pointcuts tied to specific package or class names break when teams reorganize modules, change namespaces, or swap implementations. With bytecode weaving, you must know whether matching checks **declaring type**, **runtime type**, subtype hierarchies, or lexical location. With proxies, you must know which interfaces the proxy implements and whether the join point is at the call site or method execution.

```text
Before:
  old.application.OrderCommands.submit(...)

After:
  app.orders.usecase.OrderCommands.place(...)
```

A string selector referencing `old.application..*` may be skipped by refactoring tools. Conversely, an overly broad wildcard `*..*` captures unwanted operations. Never fix missed selectors with uncontrolled wildcards; define **named, contracted architectural boundaries**.

In practice, packages can still signal application regions to inspect, yet should be combined with **method contracts** rather than driving selection alone.

### 4.3. Method overloading

Java allows a type to define multiple methods with the same name and different parameter type lists:

```java
// Illustrative snippet, not a standalone program.
void submit(String orderId); // place order
void submit(int orderNumber); // look up existing order
```

Selector `name == "submit"` intercepts both, while `name + parameterTypes == (String)` intercepts only one overload. If the new overload represents a different action, intercepting both can cause:

- Unnecessary transactions around read-only lookups.
- Skewed metrics; identical span names for distinct actions.
- Unsafe or inappropriate retries on the new overload.
- Wrong permission rules: users allowed to place orders forced to hold lookup permissions, or vice versa.
- Inappropriate argument logging, increasing exposure risk.

**Overloading is not overriding.** Overloads are resolved by signature at compile time; overrides provide new implementations across inheritance hierarchies via runtime dispatch. A pointcut must state whether it selects **declaration, implementation, call site, or execution**.

## 5. Why name-only selectors are usually too weak

Names typically reflect how code is written rather than full business meaning. For example, `save` might mean:

- Persisting an invoice, requiring transactions and auditing.
- Writing a cache entry, needing no business transaction.
- Saving a system log line, which must not retry unconditionally.
- A helper building an object, with no security action involved.

A broad selector like "every method named `save`" affects all of them uniformly. An ultra-narrow selector pinned to FQN and signature breaks when interfaces change, packages move, or overloads shift.

Practical choices:

1. Select **logical boundaries** the team maintains as contracts: command/query services, creation/approval/export operations.
2. Identify actions with stable semantic codes (`ORDER_PLACE`, `ORDER_LOOKUP`), annotations, or explicit registries.
3. Combine scope constraints so selectors do not open across the entire application.
4. Test both the selected join point list and that real calls pass through interception.
5. When refactoring, update contracts and tests alongside business code.

Annotations are not a "silver bullet" either. They can be forgotten, copied wrongly, lost due to retention, placed on interfaces when the interceptor reads implementations, or remain unchanged when a method's semantics change.

## 6. Turning business semantics into metadata

One design pattern declares intent explicitly:

```java
// API illustration snippet, not a standalone program.
@BusinessAction("ORDER_PLACE")
Receipt place(CreateOrderCommand command);

@BusinessAction("ORDER_LOOKUP")
OrderView submit(int orderNumber);
```

Interception selects join points via annotations and/or registries, then reads the action code to drive advice. If `place` is renamed to `confirm` without changing meaning, `ORDER_PLACE` can stay intact. If the action changes meaning, the author must update the policy and tests.

Watch out for these details:

- **Retention:** annotations read via runtime reflection require `@Retention(RetentionPolicy.RUNTIME)`. When weaving happens at other stages, exact requirements depend on the tool.
- **Target:** method annotations differ from type annotations; placing one on a type does not automatically apply per method unless designed to.
- **Interface vs. implementation:** `method.getAnnotation(...)` inspects metadata on that exact `Method` object. Never assume interface annotations copy automatically onto implementation methods.
- **Inheritance:** `@Inherited` mainly affects class-level annotation lookups; it does not make interface or overridden method annotations inherit automatically under standard reflection.
- **Missing declarations:** a new method at a protected boundary must receive an appropriate policy or explicit public classification; never implicitly treat missing annotations as unrestricted.
- **Action code stability:** action codes need a catalog and owner; renaming action codes requires controlled migration.
- **Multiple semantics on one method:** e.g., an operation requiring both audit and transaction. Separate metadata/policies per concern if they do not share the exact same join point set.

For third-party APIs where annotations cannot be added, a **typed registry** mapping methods/signatures to policies works well, provided it stays synchronized and coverage-tested as APIs evolve.

## 7. Complete Java 17 example: pointcuts by name, signature, and action

This example uses standard JDK only: reflection and dynamic proxies.

- `fragileExact` simulates a selector requiring `LegacyCommands.submit(String)`.
- `fragileName` simulates a selector matching only the name `submit`.
- `semantic` selects action code `ORDER_PLACE` from method annotations.
- `Commands.place(String)` is the renamed operation with the same order-placing intent.
- `Commands.submit(int)` is a new overload meaning **lookup**, despite having the old method name.
- Proxy `guarded` performs metadata-driven interception. It demonstrates call interception mechanics without real authorization or transaction logic.

Save in file **PointcutStabilityDemo.java**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class PointcutStabilityDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface BusinessAction { String value(); }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface PublicAction {}

    interface LegacyCommands {
        @BusinessAction("ORDER_PLACE")
        String submit(String orderId);
    }

    interface Commands {
        @BusinessAction("ORDER_PLACE")
        String place(String orderId);

        @BusinessAction("ORDER_LOOKUP")
        String submit(int orderNumber);

        @PublicAction
        String health();
    }

    static final class Handler implements Commands {
        public String place(String orderId) { return "placed:" + orderId; }
        public String submit(int orderNumber) { return "lookup:" + orderNumber; }
        public String health() { return "ok"; }
    }

    static boolean fragileExact(Method method) {
        return method.getDeclaringClass() == LegacyCommands.class
                && method.getName().equals("submit")
                && method.getParameterCount() == 1
                && method.getParameterTypes()[0] == String.class;
    }

    static boolean fragileName(Method method) {
        return method.getName().equals("submit");
    }

    static boolean semantic(Method method) {
        BusinessAction action = method.getAnnotation(BusinessAction.class);
        return action != null && action.value().equals("ORDER_PLACE");
    }

    static Commands guarded(Commands target) {
        return (Commands) Proxy.newProxyInstance(
                Commands.class.getClassLoader(),
                new Class<?>[] { Commands.class },
                (proxy, method, args) -> {
                    BusinessAction action = method.getAnnotation(BusinessAction.class);
                    if (action != null) {
                        System.out.println("intercept=" + action.value());
                    } else if (!method.isAnnotationPresent(PublicAction.class)) {
                        throw new IllegalStateException("Unclassified operation");
                    }
                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException ex) {
                        throw ex.getCause();
                    }
                });
    }

    public static void main(String[] args) throws Exception {
        Method old = LegacyCommands.class.getMethod("submit", String.class);
        Method renamed = Commands.class.getMethod("place", String.class);
        Method overloaded = Commands.class.getMethod("submit", int.class);
        System.out.println("legacy_exact=" + fragileExact(old));
        System.out.println("renamed_exact=" + fragileExact(renamed));
        System.out.println("renamed_name=" + fragileName(renamed));
        System.out.println("overload_name=" + fragileName(overloaded));
        System.out.println("renamed_semantic=" + semantic(renamed));
        System.out.println("overload_semantic=" + semantic(overloaded));

        Commands api = guarded(new Handler());
        System.out.println(api.place("A-7"));
        System.out.println(api.submit(7));
        System.out.println(api.health());
    }
}
```

Compile and run with Java 17:

```bash
javac --release 17 -encoding UTF-8 PointcutStabilityDemo.java
java PointcutStabilityDemo
```

Verified output:

```text
legacy_exact=true
renamed_exact=false
renamed_name=false
overload_name=true
renamed_semantic=true
overload_semantic=false
intercept=ORDER_PLACE
placed:A-7
intercept=ORDER_LOOKUP
lookup:7
ok
```

Line-by-line explanation:

1. `legacy_exact=true`: the old selector still matches the signature in `LegacyCommands`.
2. `renamed_exact=false`: after refactoring, the operation lives on interface `Commands` named `place`, so the old type/signature matcher misses it.
3. `renamed_name=false`: the name-based matcher for `submit` also misses the renamed order-placing operation.
4. `overload_name=true`: the name-based matcher erroneously catches `submit(int)`, a separate lookup action.
5. `renamed_semantic=true` and `overload_semantic=false`: when asking *"is this ORDER_PLACE?"*, metadata distinguishes the two operations accurately.
6. When invoked through the proxy, both annotated methods are instrumented with their proper action codes; `health()` carries `@PublicAction` and runs without an `intercept=` line.

**Important:** `semantic` in this example selects only `ORDER_PLACE`, whereas the `guarded` proxy intentionally intercepts *every method annotated with `@BusinessAction`* to log its action code. These two behaviors do not conflict: a selector filtering one specific action differs from a shared interceptor handling all business actions.

**Scope:** JDK proxies intercept only calls **through the proxy interface**. The example does not replace a full weaving engine and does not prove all join points in an application are intercepted. `@BusinessAction` and `@PublicAction` are placed on the interface; moving annotations to the implementation requires updating metadata lookup per contract. The demo handler also omits complete handling of `Object` methods on the proxy; production code must specify how `equals/hashCode/toString` and non-protected methods behave.

## 8. `call` vs. `execution` interception points differ

AOP can observe **method calls** at the call site or **method executions** at the implementation; different tools support different join point sets.

```text
Caller -> [call join point] -> dynamic dispatch -> [execution join point] -> body
```

Points to consider:

- The called method may be declared on an interface/superclass; the executed method may live in a different subclass.
- Compile-time type at the call site differs from runtime target type.
- A pointcut selecting `call` within one package can miss callers moved to another package even though the target method is unchanged.
- A pointcut selecting `execution` by declaring type can shift when methods are overridden or moved to another implementation.
- Proxy interception catches calls routed through the proxy; self-invocation via `this.method()` typically skips the proxy. Weaving can cover different scopes, but rely on the actual engine rather than generic assumptions.

Hence, "the pointcut matches method X" is incomplete. Document **which join point kind, which code/classes, static vs. dynamic conditions, build/load/runtime binding, and which call paths are covered**.

## 9. Overriding, inheritance, and generic bridge methods

### 9.1. Overriding changes where execution occurs

A method exposed via an interface can have multiple implementing classes. If a pointcut matches one concrete class, new implementations may go unintercepted. Conversely, a broad subtype selector may capture implementations requiring different policies.

Before refactoring, clarify:

- Does the advice belong to the **interface** contract or an implementation?
- Should new subclass overrides be included?
- Are there interface `default` methods and calls targeting them?
- Does the dynamic proxy receive the exact interface method? Does weaving select implementation execution?
- Are there synthetic/bridge methods the tool might expose as separate join points?

### 9.2. Generics and type erasure

Java erases most generic type information at runtime. Methods like `process(List<Order>)` and `process(List<Customer>)` cannot exist as two overloads differing only by generic element type because they share the same erasure. Building runtime pointcuts from source-level generic names can fail to match as expected.

Compilers also emit **bridge methods** to preserve polymorphism across type erasure. Reflection exposes `Method.isBridge()` and `Method.isSynthetic()`; never assume every method returned by `getDeclaredMethods()` represents a distinct business operation.

An AOP tool may already handle bridge/synthetic methods for you, or it may not. If building custom reflection-based interception/registries, establish a clear policy normalizing original vs. bridge methods and test generic overrides.

### 9.3. Return types and covariant returns

Java does not distinguish overloads by return type alone. An overriding method may return a narrower subtype (*covariant return*), potentially generating a bridge method. Selectors or registries storing full bytecode descriptors must handle differences between Java source signatures and bytecode method descriptors.

### 9.4. Varargs

`send(String...)` compiles to a `String[]` parameter. Pointcuts/registries inspecting runtime parameter types see an array, not "arbitrary argument count" as seen at call sites. Reflection offers `Method.isVarArgs()` to check semantics. Changing `send(String)` to `send(String...)` can break exact selectors.

## 10. Parameter names, modifiers, and annotations also have limits

Pointcuts or advice sometimes rely on parameter names to infer meaning:

```java
// Illustrative snippet, not a standalone program.
void approve(String documentId, String reviewerId);
```

At Java runtime, `Parameter.getName()` may return `arg0`/`arg1` unless compiled with `-parameters` and backed by metadata. Renaming variables can also break rules even when the operation contract is unchanged. Prefer types, positions, annotations, or controlled request schemas when extracting policy inputs.

Modifiers like `public`, `protected`, `private`, `static`, and `final` affect interceptability depending on mechanism. Not every engine intercepts constructors, field accesses, or `final`/`private` methods identically. Do not write a pointcut "broad on paper" and assume all member kinds are observed.

**Annotation matching** also requires testing retention and lookup location. Placing annotations on interfaces, implementations, or overrides may yield different behavior. Never copy an annotation from an old method to a new one if semantics changed.

## 11. Consequences vary by advice type

The same false negative or false positive carries vastly different risks:

| Concern | Missed Pointcut | Over-Selected Pointcut |
|---|---|---|
| Logging/observability | Missing traces, audits, metrics | Log noise, sensitive data exposure, extra cost |
| Authorization | Operations may run unchecked | Valid operations denied or wrong policy applied |
| Transaction | Missing intended commit/rollback boundary | Long transactions, extra locks, wrong commit rules |
| Retry | Loses transient failure recovery | Re-runs non-idempotent side effects |
| Cache | Misses intended caching | Caches wrong data/actor context |
| Rate limit | New call paths bypass limits | Throttles lightweight read helpers |
| Timing/metrics | Missing business measurements | Double-counted metrics, skewed cardinality |

For **authorization and data integrity**, never depend solely on a method-name selector without guards/constraints close to the business mutation. AOP can act as a boundary PEP, yet internals still need key invariants verified in transactions/storage when multiple entry paths exist.

## 12. Designing more resilient pointcuts

A sound design typically combines **two layers of conditions**:

1. **Architectural scope:** selects only the managed operation boundary group owned by the application.
2. **Semantic classification:** selects specific business actions/annotations/registries defined by contract.

Conceptual expression:

```text
isManagedBusinessBoundary(method)
    AND operationContract(method).action == ORDER_PLACE
```

That way, moving packages may require updating boundary definitions and coverage tests, without catching arbitrary methods simply because they share a name. Conversely, action annotations will not accidentally apply to helpers outside the boundary.

Principles:

- **Principle of least scope:** intercept only the scope needed for the concern.
- **Explicit contract:** every sensitive operation must declare an explicit policy, even when public.
- **Appropriate fail-closed:** if an operation sits on a protected boundary yet lacks classification, do not execute it; missing policies should fail build/startup or be rejected per contract.
- **Decouple semantics from implementation names:** business action IDs can stay stable across renames, moves, and implementation swaps while intent stays unchanged.
- **Verify pointcut execution coverage:** real calls must traverse advice, not just reflection metadata checks.
- **Do not overload one selector with too many concerns:** authorization, telemetry, retries, and transactions may require different join point sets.
- **Review contract changes:** splitting or merging operations requires policy re-evaluation; do not keep old IDs merely for convenience.

There is no free "immutable pointcut." The goal is ensuring changes impacting selectors are **detected and evaluated deliberately**.

## 13. Testing pointcuts as part of the architectural contract

Testing only that a method returns the right value is insufficient. Specifically test **whether advice runs for the exact right set of calls**.

### 13.1. Positive tests

Create fixtures with calls that must be intercepted; assertions can verify:

- Advice increments a counter or emits a test-only event.
- Exact action code and metadata are used.
- `proceed()` is invoked per contract (e.g., once when no retry applies).
- Policy actually denies before side effects when authorization applies.

### 13.2. Negative tests

Create methods with similar names but different semantics or outside the boundary. Assert advice does not run where out of scope. For example, `submit(int)` must not wrongly receive the `ORDER_PLACE` policy.

### 13.3. Refactoring tests

In architectural tests, enumerate command/query methods in managed regions and require **explicit classification**. Then:

- Rename a method on a fixture: the right semantic action is still selected.
- Move a type to a new boundary package: coverage is not silently lost.
- Add an overload with different meaning: it does not inherit the old overload's policy.
- Add an implementation/override: real calls still traverse required interception points.
- Add an unclassified method: build/test fails instead of defaulting to public.
- Remove an annotation: test flags the classification gap or fails closed.

These tests should evolve when business contracts change, rather than freezing old method names forever.

### 13.4. Distinguishing match tests from execution tests

A `pointcut.matches(Method)` test can PASS while advice **never executes** because the app calls the implementation directly, calls internally via `this`, or uses another entry point. You need all three:

- **Static/metadata tests:** do selectors and registries pick the intended methods?
- **Integration tests:** do calls through real paths trigger interceptors/weaving?
- **Behavior tests:** are side effects, exceptions, audits/metrics/transactions actually right?

With Java reflection, filter or normalize synthetic/bridge methods when counting coverage; avoid counting bridge methods as separate operations or missing real contract methods.

## 14. Safe refactoring: step-by-step migration

When migrating a fragile pointcut to a more stable contract:

**Step 1 — Snapshot the current join point set.** From configs and tests, record which methods are currently intercepted, which concerns use that pointcut, and the business intent.

**Step 2 — Determine the intended set.** Business owners confirm which actions require authorization, transactions, retries, auditing, etc. Never assume the currently intercepted set is completely right: legacy bugs may already exist.

**Step 3 — Define metadata/registry.** Assign clear action names, type scopes, public command handling, and missing-metadata policies.

**Step 4 — Build coverage tests.** Positive/negative assertions for renames, overloads, new implementations, self-calls, exceptions, and async. For security, include "no side effects when unauthorized" tests.

**Step 5 — Switch interception and guard against duplication.** If old and new pointcuts run concurrently, avoid double auditing, dual transactions, or nested retries. Shadow evaluation mode can compare runs where appropriate, while avoiding multiplying side effects.

**Step 6 — Remove legacy selectors after verification.** Document the new boundary, how methods are declared, and enforce checks in CI.

**Step 7 — Review on subsequent changes.** Adding overloads/methods, moving packages, or changing call paths are architectural changes requiring policy review.

Be especially cautious about "replacing everything with wildcard `*`": doing so may cure false negatives by dramatically inflating false positives.

## 15. Pointcut coverage in asynchronous scenarios

A method may return a `CompletableFuture` or an object describing an asynchronous stream. A pointcut at **method entry** intercepts only handle creation, not every subsequent callback, attempt, subscription, or handler execution.

Example:

```text
submitOperation() --returns future--> caller
     |
     +-- executor task --> callback --> external side effect
```

If refactoring moves side effects from the synchronous method body into a callback, pre-method advice may still match by name/type yet **no longer cover when effects actually occur**. That is a change in **join point semantics**, undetectable by inspecting method name strings.

For async boundaries:

- Determine where the action is **accepted**, **scheduled**, or **executed**.
- Re-check permissions, transactions, and data where side effects actually occur if state can change.
- Propagate correlation/security context across executors/schedulers via snapshot and restore; never assume `ThreadLocal` follows automatically.
- Observe completion when measuring duration or recording final outcomes rather than stopping at future return.
- Ensure pointcuts do not merely mark API wrappers while missing consumers or worker tasks.

For queues and message handlers, route or serializer changes can likewise drop new handlers from old pointcuts. Test from entry point through effect.

## 16. Common mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Advice disappears after rename | Matching literal method name | Bind to business action contract and add positive tests |
| Trace stops after package move | Matching old FQN/package | Govern boundary registry and test on moves |
| Adding overload triggers wrong policy | Wildcard `methodName(..)` | Distinguish actions, parameter signatures, or annotations |
| Swapping implementation silences interceptor | Selector bound to old implementation | Specify join point/declaring type and test execution |
| Self-invocation skips guard | Proxy intercepts only proxy calls | Maintain clear boundaries and enforce close to data |
| Interface pointcut misses implementation | Reading annotation from wrong location | Look up methods/metadata per explicit strategy |
| Advice runs twice | Bridge method or duplicate interception layers | Normalize methods and deduplicate by scope |
| New method left unprotected | Missing metadata/contract check | Default deny at managed boundaries, CI check |
| Wildcard pointcut catches helpers | Overly broad pattern match | Constrain scope + semantic action |
| Unit tests pass while production bypasses | Only unit-testing predicate | Integration test real call paths |
| Pointcut matches yet timing is wrong | Side effects moved to future/queue | Place guards/observation at appropriate execution boundary |

## 17. Pre-release pointcut review checklist

- [ ] Intended join point set is described by **business semantics**, not just method name strings.
- [ ] Selector specifies join point kind (`call`, `execution`, or proxy invocation) and type scope.
- [ ] Renames, package/module moves, and overloads have both positive and negative tests.
- [ ] Overriding, inheritance, generic bridges, varargs, and covariant returns are accounted for where relevant.
- [ ] Annotations or registries are placed and read properly across interfaces/implementations with right retention.
- [ ] New methods at sensitive boundaries cannot silently skip policies.
- [ ] No raw instances, self-invocations, or out-of-scope entry points accidentally bypass enforcement.
- [ ] Tests prove advice **actually executes**, not merely reflection predicate matching.
- [ ] Authorization/transaction/retry/audit are not misapplied to overloads or executed twice.
- [ ] Async callbacks/message consumers are verified at corresponding side-effect boundaries.
- [ ] Instrumentation scope and action registries are updated with refactors in code review/CI.
- [ ] Monitoring per logical action flags sudden drops or spikes in interception counts at rollout.

## 18. Key takeaways

**Pointcuts coupled to source-code shape become fragile whenever that shape changes.** Renaming methods can drop coverage, overloading can trigger false selections, and moving classes or altering call paths can silence advice while the app appears fine. Resilience requires **clear business boundaries, semantic metadata/registries, well-defined interception scope, and tests covering both included and excluded points**. For critical concerns like authorization and data integrity, pair boundary interception with safeguards near side effects so a pointcut drift never becomes an unguarded access path.