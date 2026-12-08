# Aspect Inheritance When Supported by the Language Model in Aspect/AOP

In **Aspect-Oriented Programming (AOP)**, aspects encapsulate *cross-cutting concerns* using **pointcuts**, **advice**, and sometimes state or supporting members. When multiple aspects perform nearly identical tasks — recording the same traces, measuring timing the same way, enforcing the same check across different groups of join points — copying the full pointcut and advice into every aspect easily introduces maintenance bugs.

Some **AOP languages and models** allow **aspect inheritance**, particularly through an **abstract aspect** as a base and concrete aspects as specializations. In such models, the parent can define shared behaviors and extension points, while children supply concrete pointcuts or supporting methods.

However, **not every AOP system allows aspect inheritance**. Some technologies support only proxy-based interceptors, some use configuration or annotations, and some support dedicated aspect source declarations with specific constraints: which classes may serve as parents, which aspects may be inherited from, which pointcuts can be abstract, how advice is passed down, how instances are created, and precedence rules.

The key takeaway of this article: **inheritance is for reusing and specializing an explicit AOP contract, not a way to automatically swap advice or merge every aspect into one inheritance hierarchy**. You must distinguish **behavior inheritance**, **join-point selection**, **instance lifecycle**, and **the order of multiple aspects running at the same point**.

This article focuses on **general basic and advanced Aspect/AOP**. AspectJ syntax sections are noted as a specific example of a supporting language; the runnable plain-JDK Java 17 demo simulates the idea of **abstract base policy + concrete specializations** via an interceptor chain, without claiming that JDK proxies are a complete aspect weaver.

## 1. Learning objectives

After this article, you will be able to:

1. Explain why similar cross-cutting behaviors are abstracted rather than copied across multiple aspects.
2. Distinguish **abstract aspect**, **concrete aspect**, **abstract pointcut**, parent-defined advice, and overridable supporting methods.
3. Understand that aspect inheritance **depends on language-model capabilities**; do not treat every AOP system as a Java-class-like inheritance hierarchy.
4. Identify what should stay fixed in the parent vs. specialized in children: join-point sets, label formatting, error policies, state choices.
5. Distinguish **declaration inheritance** from **advice precedence** and around advice nesting.
6. Evaluate **inheritance and aspect instance creation policies** such as singleton/per-target/per-flow when supported.
7. Recognize limitations around `private`/`protected`, modules/packages, abstract contracts, constructors, and mutable state.
8. Compare inheritance with **composition, delegation, helper services, named pointcuts, and reusable interceptors**.
9. Compile, run, and explain a Java 17 example with an abstract interceptor and two concrete specializations where return values and exceptions are preserved.
10. Design tests avoiding duplicate advice, mis-selected pointcuts, proxy bypasses, unclear precedence, and parent–child aspect coupling.

## 2. Concepts to keep separate

| Concept | Role | Example |
| --- | --- | --- |
| **Aspect definition** | Declares a cross-cutting concern | `TracingAspect` |
| **Abstract aspect** | Partially specified blueprint, not used directly as a concrete instance in supporting models | `BaseTracing` |
| **Concrete aspect** | An aspect with sufficient detail to be applied/instantiated per technology policy | `OrderTracing` |
| **Abstract pointcut** | Join-point selection contract awaiting a condition from a child | “Which operations must be traced?” |
| **Concrete pointcut** | Actual join-point selection condition | “Execution of `OrderService.place(..)`” |
| **Advice** | Before/after/around behavior attached to matched points | Log start, log result, preserve exception |
| **Support method/field** | Code and state supporting advice | Formatter, counter |
| **Instantiation policy** | Specifies aspect instance count and scope per instance | Shared or per-flow if supported |
| **Advice precedence** | Relative ordering of multiple advice/aspects at one join point | Auth wrapping outside Trace |
| **Structural introduction** | Adding members/type relationships if supported | Inter-type method |
| **Composition/delegation** | Using another object/mechanism to share behavior | `AuditSink` or `Policy` |

**Aspect inheritance does not mean target class inheritance.** For example, `OrderTracing extends BaseTracing` describes a relationship between **two aspect definitions**, not making `OrderService` extend `BaseTracing`.

Nor is **aspect inheritance equivalent to inheriting the target object's API**. An aspect applying advice on `order.place()` execution does not give `Order` new methods or fields; structural modification is a separate mechanism.

## 3. Why abstract an aspect?

Suppose there are three business operations:

```text
OrderService.place()    -> needs tracing
InvoiceService.create() -> needs tracing
ShippingService.send()  -> needs tracing
```

If each aspect rewrites before/after logging and error handling, they can easily diverge accidentally:

- Group A logs duration on throw paths too; Group B logs only after return.
- Group C catches `Exception` and returns a fallback, altering the business contract.
- Log labels across groups are inconsistent.
- One aspect stores arguments in a singleton field while others use local variables.
- When changing how correlation IDs are set or sensitive data is masked, many places need edits.
- One group retries by mistake when logging fails.

A **base abstraction** can own the shared invariants:

```text
on selected join point:
    begin observation
    try:
        result = proceed()
        record normal result
        return result
    catch original error:
        record failure
        rethrow original error
    finally:
        release local observation state
```

Concrete aspects specify only **which join points are in scope** or **which labels/policies apply**. This avoids duplicating fragile control skeletons.

### 3.1. Abstraction does not mean cramming every policy into one parent

A base aspect handling auth, caching, retry, transactions, and audit can turn into a “super aspect” full of toggle flags. Concrete aspects then get dragged into complex dependencies and orderings, or a subclass accidentally disables a mandatory check.

Consolidate only parts that truly share **invariants and lifecycle**. Distinct concerns should be **combined via composition, precedence, or coordinators** when needed, rather than forced into one inheritance tree.

## 4. Abstract aspect and concrete aspect model

In a supporting language model:

```text
AbstractObservationAspect
    |
    +-- shared advice: before/around/after
    +-- helper: normalizeName(), safeRecord()
    +-- abstract pointcut: observedOperations()
    |
    +-- OrderObservationAspect
    |     +-- observedOperations = OrderService.place(..)
    |
    +-- InvoiceObservationAspect
          +-- observedOperations = InvoiceService.create(..)
```

The parent defines “**how selected operations are observed**”. The child defines “**which operations are selected**”. Check the tool's semantics to see how advice is inherited/bound to concrete pointcuts.

### 4.1. Why shouldn't an abstract aspect apply standalone?

An abstract aspect may still have **undefined abstract pointcuts** or unfulfilled contracts. If the runtime treated it as a concrete aspect alongside every subclass, invocations could be recorded twice. In a proper abstract-aspect inheritance model, only **valid concrete** definitions are applied as complete aspects under the instantiation policy.

Do not infer that an abstract aspect cannot contain advice: it can contain **ready-written** advice, while needing a concrete context to apply.

### 4.2. Pointcuts as specialization contracts

An abstract pointcut works like a “hook” for a concrete aspect to supply join-point scope. Unlike an abstract Java method, **a pointcut describes a set of program events**, rather than returning a value from a normal function call.

If a child defines an **overly broad** pointcut, shared parent advice may run at thousands of points and cause recursion when it logs via a method that also gets matched. If defined **too narrowly**, points needing protection may be missed.

### 4.3. What must a concrete aspect fulfill?

Depending on the model, a child may have to:

- Provide all missing abstract pointcuts;
- Implement abstract helper methods required by the parent;
- Satisfy `public`/`protected`/package/private visibility rules;
- Comply with superclass and instantiation policy constraints;
- Avoid creating conflicting member signatures;
- Supply a valid pointcut within join points supported by the weaver;
- Be included in compilation/weaving scope and packaged properly.

Do not treat an aspect declaration compiling with `extends` as proof that all advice is properly applied in the runtime artifact.

## 5. AspectJ syntax example: abstract pointcut and inherited advice

Below is an **illustration in the AspectJ language**; this is not code compilable by ordinary `javac`. Assume the project has `demo.OrderService` with `place(..)`, `demo.InvoiceService` with `create(..)`, and uses a compatible compiler/weaver.

```java
// File: BaseObservation.aj
package demo;

public abstract aspect BaseObservation {
    protected abstract pointcut selected();

    before(): selected() {
        System.out.println("OBSERVE before");
    }

    after() returning: selected() {
        System.out.println("OBSERVE returned");
    }

    after() throwing(Throwable error): selected() {
        System.out.println("OBSERVE failed "
                + error.getClass().getSimpleName());
    }
}
```

Two concrete specializations:

```java
// File: OrderObservation.aj
package demo;

public aspect OrderObservation extends BaseObservation {
    protected pointcut selected():
        execution(* demo.OrderService.place(..));
}
```

```java
// File: InvoiceObservation.aj
package demo;

public aspect InvoiceObservation extends BaseObservation {
    protected pointcut selected():
        execution(* demo.InvoiceService.create(..));
}
```

**Meaning:**

1. `BaseObservation` is an **abstract aspect** containing advice and an unimplemented `selected()` declaration.
2. `OrderObservation` and `InvoiceObservation` provide pointcuts for different join points.
3. The before/after/error skeleton is defined **once**.
4. Because the two children select distinct method groups, a call to `OrderService.place(..)` normally matches only its corresponding specialization; if pointcuts **overlap**, multiple advice from multiple concrete aspects can run together.
5. `after returning` only indicates **the method returned normally**; do not infer “business committed” solely from the absence of an exception.

**Syntax note:** These are `.aj` files; `pointcut`, `before`, `after`, `returning`, and `execution(* ...)` belong to AspectJ syntax, not general AOP keywords or standard Java code. Check exact visibility and abstract pointcut override rules for your actual toolchain version.

### 5.1. One root can be selected by two concrete aspects

If `OrderObservation` selects `execution(* OrderService.*(..))` while `InvoiceObservation` selects a broad pattern including `OrderService.place(..)`, the same join point can trigger two sets of advice.

Inheriting from the same abstract base **does not automatically eliminate intersections**. The tool can instantiate each concrete aspect and apply each advice; you must check **pointcut scopes and precedence**, rather than assuming “only the closest child runs”.

### 5.2. Advice inheritance is not Java method overriding

A declaration `before(): selected() { ... }` is not a Java method named `before` that subclasses override with `@Override` to replace the body freely. AOP languages have dedicated rules for advice declaration, inheritance, and precedence.

If you want children to customize behavior safely, design **explicit method hooks** or inject a policy/delegate, rather than assuming any advice can be directly overridden like a method.

## 6. Inheritance and language limitations

No single aspect inheritance rule applies to all AOP technologies:

| Question | Must verify |
| --- | --- |
| Is `abstract aspect` supported? | Some languages have it; many proxy frameworks lack this declaration |
| What may a child aspect extend? | Abstract aspect, ordinary class, or interface depending on rules |
| Can a concrete aspect be subclassed further? | Some models restrict extending concrete aspects |
| Is parent advice inherited? | Declaration semantics and concrete aspect scope |
| How must abstract pointcuts be defined by children? | Name, signature, modifiers, binding parameters |
| Can abstract Java helper methods be used? | If the language supports Java members inside aspects |
| Are state/instantiation policies inherited? | Per model and specific constraints |
| Are multiple base aspects allowed? | Java-class-like inheritance may permit only one superclass |
| Are parent private methods/fields accessible? | Visibility and language-specific privileges |
| Can name collisions occur between parent/child? | Overloading, overriding, hiding, ITD collisions |
| Must subclasses and targets be woven separately? | Toolchain and join-point boundaries |
| Can an abstract aspect be packaged as a library? | Binary compatibility and weaver support |

In a model like AspectJ, read **the specific restrictions of aspect inheritance** rather than applying ordinary Java class subclassing rules wholesale. For example, do not assume every concrete aspect can have a concrete aspect subclass; check language policy for validity.

### 6.1. Do not confuse multiple interfaces with multiple superclasses

Java allows a class to extend one direct superclass while implementing multiple interfaces. This **does not mean** an aspect can extend multiple base aspects to “inherit all advice”. Multiple shared concerns can be handled by **composing separate aspects**, helpers/delegates, or strategy composition.

### 6.2. Extending a regular class does not make a valid aspect

An AOP language may allow an aspect to extend certain supporting classes, yet that does not turn an arbitrary `class BaseLogger` into a base aspect carrying pointcuts/advice. Know which **metadata/syntax** registers a type in the aspect model.

Similarly, a Java class `extends`-ing a helper does not guarantee the helper's pointcuts exist or activate.

## 7. Template method and safe extension points

The **Template Method** pattern is an effective mental model:

```text
Base aspect:
    select pointcut per contract
    begin observation
    invoke business exactly once
    record result or error
    clean up state in finally

Concrete aspect:
    provide join-point set
    provide valid label/context
    optionally define presentation policy
```

**Invariants to lock in the base:** observation advice does not swallow target errors, does not call `proceed` repeatedly unintentionally, does not leak state out of scope, and does not log sensitive data automatically.

**Extension points should stay small:** pointcut selection, labels, extracting non-sensitive metadata, formatting observation results. If a subclass needs to completely alter retry or transaction semantics, it should likely be **a different aspect**, not forced under the same base just because it is named “logging”.

### 7.1. Hooks called from advice must have an error contract

Suppose base advice calls a `formatLabel()` method overridden by a child. If the child throws, that error occurs **inside advice**, potentially preventing the target from running or masking the target's result.

A base class can provide a guarded region with an explicit policy for **optional observation errors**, yet should not catch every `Throwable` around the entire `proceed` and turn business failures into “logger offline”.

### 7.2. Do not make per-request state a singleton field

If a base aspect has a mutable field `currentRequestId` and a concrete aspect is shared across threads, callers A and B can overwrite each other. Even if a field is syntactically inherited correctly, **lifecycle and thread safety** must still hold.

For data scoped to one invocation, use local variables. If shared across multiple join points in a dynamic flow, use an appropriate state/scope model (per-flow if supported, or explicit context). Inheritance does not grant per-request isolated state automatically.

## 8. Naming pointcuts, members, and compatibility

In a hierarchy with multiple aspect classes:

```text
BaseObservation
  |
  +-- FinanceObservation
  +-- WarehouseObservation
  +-- UserObservation
```

Names like `selected()`, `onSuccess()`, and `counter` may be inherited or hidden/overridden per language semantics. If a subclass redeclares a member with the same name but wrong signature, the result may be **a new declaration** instead of the intended override.

### 8.1. Separating namespaces and ownership

- Define a clear contract for abstract pointcuts and binding parameters.
- Name helper methods descriptively rather than overly generic `handle` or `run`.
- Use `protected` for hooks truly meant for subclasses when supported; keep internal helpers private when appropriate.
- Fix APIs that children should not alter using language capabilities, avoiding accidental invariant breakage.
- Do not let multiple concrete aspects introduce identically signatured methods/fields into the same target unless the tool defines clear safety rules.
- Check target method names after library upgrades: a wildcard pointcut or introduction may match/collide with new members.

### 8.2. Overloading and pointcut binding

An abstract pointcut might need to bind an argument, such as an `orderId`, while concrete pointcuts select methods with different signatures. Binding contracts can then become incompatible:

```text
Base requires: selected(String id)
Child A chooses: work(String)
Child B chooses: work(int)
```

If `Child B` cannot supply a `String` under the pointcut language's semantics, simply renaming a parameter does not make it valid. You need an **explicit type contract** or an intermediate abstraction for observation metadata.

### 8.3. Generics and erasure

A Java helper method inside an aspect obeys Java erasure rules: `process(List<String>)` and `process(List<Integer>)` are not two valid overloads in the same class after erasure. When extending base helpers, account for bridge methods, covariant returns, and visibility.

Do not mistake a Java type-system conflict for “aspect ordering” — advice precedence does not resolve duplicate method declarations.

## 9. Instance lifecycle cannot be inferred solely from the inheritance tree

A common mistake: seeing `OrderObservation extends BaseObservation` and assuming the runtime creates:

```text
one BaseObservation instance + one OrderObservation instance
```

You cannot assume that. In an OO inheritance model, a subclass instance typically **contains the state inherited from the base**, without necessarily having a separate base object like a sibling aspect. An abstract aspect is normally not applied as an independent concrete aspect.

For **two concrete subclasses** `OrderObservation` and `InvoiceObservation`, they can have **distinct aspect instances** according to each concrete aspect's instantiation policy. However, object scope and count still depend on the AOP technology.

### 9.1. Shared state in base fields

If the base defines `protected long counter`, each concrete aspect instance owns a state field under standard OO semantics. However, if the base uses `static long counter`, static data can be shared at the class/loader level rather than becoming a per-subclass counter automatically.

Under multithreading, unsynchronized mutable counters can lose updates. Use proper concurrency constructs for global aggregates, and invocation-local variables for single-call data.

### 9.2. Per-control-flow and nested roots

Some AOP models support instantiation per dynamic control flow (concepts such as `percflow`). When abstract/concrete aspects have flow conditions, verify:

- On which type the instantiation policy is declared;
- Whether children inherit or can change that policy;
- Which activations/instances each root creates;
- If roots nest, which root's instance state is used;
- When a root throws, when the binding is torn down;
- Whether async tasks on other threads share the flow or require explicit propagation.

Do not equate “inherit aspect” with “inherit dynamic call stack”. Inheritance is a **type relationship**, whereas cflow is a **runtime call relationship**.

### 9.3. Initialization and cleanup

A constructor or field initializer on the base may run when creating a concrete aspect instance under specific rules, but do not take that as evidence that every target invocation gets a new instance.

Resources created by the base such as files, sockets, listeners, or caches need **ownership, cleanup, and lifecycle management**. Disabling a concrete aspect or skipping weaving does not necessarily trigger a destructor or undo created registrations.

## 10. Advice inheritance differs from precedence across multiple aspects

Suppose there are two concrete aspects:

```text
SecurityAspect     -> guards execution of transfer
TracingAspect      -> observes execution of transfer
```

The relationship `TracingAspect extends BaseObservation` **does not decide** whether Security wraps outside or inside Trace. When one join point has multiple advice, precedence/order is a separate contract.

In a wrapping model:

```text
Security(Trace(Target))
```

Security can reject before Trace runs. Whereas:

```text
Trace(Security(Target))
```

Trace can observe rejected attempts as well. The two structures have different goals, and inheriting an abstract tracing base **does not change** those goals.

### 10.1. Before/after reverse under around nesting

If A wraps outside B:

```text
A.before
  B.before
    Target
  B.after
A.after
```

Wanting “A to run before B” requires clarifying whether you mean **before** or **after**. Do not use the presence of `extends` as a topological sort across all advice.

### 10.2. Overlapping parent and child advice

A concrete subclass may add **its own advice**, alongside advice inherited per the technology. If both select the same join point, multiple processing blocks can run. Do not assume subclass advice **overrides** base advice just because they use similar pointcuts.

For predictable behavior, test the number of advice/target calls and their order, or consolidate invariants inside a **contracted template/hook**.

## 11. Runnable Java 17 example: abstract policy and two concrete subclasses

The following program simulates **reusing an interception skeleton through inheritance**:

- `AbstractTraceAspect` defines the **template** for before, return, throw, and finally while **preserving exactly one `proceed` call**.
- Two subclasses `AllOperationsAspect` and `PriorityOperationsAspect` specialize **selection condition** and **label**.
- `ServicePort` is the business interface; `WorkService` is the real target.
- `Proxy` and the chain intercept only calls passing **through the proxy**, without adding a separate aspect language or bytecode weaving.
- Calls starting with `vip-` are selected by both aspects, so **two observation layers run nested**, rather than “the subclass overriding parent advice”.
- When the target throws `IllegalArgumentException`, all applicable observation advice rethrow the original exception.

This is a **template-method reuse model**, not a claim that an abstract Java class is an abstract aspect across all AOP languages.

Create file `AspectInheritanceDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.List;

public class AspectInheritanceDemo {
    interface ServicePort {
        String process(String name);
    }

    static final class WorkService implements ServicePort {
        @Override
        public String process(String name) {
            System.out.println("TARGET " + name);
            if ("bad".equals(name)) {
                throw new IllegalArgumentException("invalid");
            }
            return "done:" + name;
        }
    }

    @FunctionalInterface
    interface Proceeding {
        Object proceed() throws Throwable;
    }

    static abstract class AbstractTraceAspect {
        protected abstract boolean select(Method method, Object[] args);
        protected abstract String label();

        // Template is final: subclasses cannot silently omit proceed.
        public final Object around(
                Method method, Object[] args, Proceeding next)
                throws Throwable {
            if (!select(method, args)) {
                return next.proceed();
            }

            String operation = (String) args[0];
            System.out.println(label() + " before " + operation);
            try {
                Object result = next.proceed();
                System.out.println(label() + " return " + result);
                return result;
            } catch (Throwable error) {
                System.out.println(label() + " throw "
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                System.out.println(label() + " finally");
            }
        }
    }

    static final class AllOperationsAspect extends AbstractTraceAspect {
        @Override
        protected boolean select(Method method, Object[] args) {
            return method.getName().equals("process")
                    && method.getParameterCount() == 1;
        }

        @Override
        protected String label() {
            return "ALL";
        }
    }

    static final class PriorityOperationsAspect
            extends AbstractTraceAspect {
        @Override
        protected boolean select(Method method, Object[] args) {
            return method.getName().equals("process")
                    && args[0] instanceof String name
                    && name.startsWith("vip-");
        }

        @Override
        protected String label() {
            return "VIP";
        }
    }

    static Object callTarget(
            Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static Object invokeAt(
            int position,
            List<AbstractTraceAspect> aspects,
            Method method,
            Object[] args,
            Object target) throws Throwable {
        if (position == aspects.size()) {
            return callTarget(method, target, args);
        }

        AbstractTraceAspect aspect = aspects.get(position);
        return aspect.around(method, args,
                () -> invokeAt(position + 1, aspects,
                        method, args, target));
    }

    static ServicePort wrap(ServicePort target,
                            List<AbstractTraceAspect> aspects) {
        return (ServicePort) Proxy.newProxyInstance(
                ServicePort.class.getClassLoader(),
                new Class<?>[] { ServicePort.class },
                (proxy, method, args) ->
                        invokeAt(0, aspects, method, args, target));
    }

    public static void main(String[] args) {
        ServicePort proxy = wrap(
                new WorkService(),
                List.of(new AllOperationsAspect(),
                        new PriorityOperationsAspect()));

        System.out.println("CALL " + proxy.process("ordinary"));
        System.out.println("CALL " + proxy.process("vip-1"));
        try {
            proxy.process("bad");
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac -encoding UTF-8 AspectInheritanceDemo.java
java AspectInheritanceDemo
```

**Exact expected stdout:**

```text
ALL before ordinary
TARGET ordinary
ALL return done:ordinary
ALL finally
CALL done:ordinary
ALL before vip-1
VIP before vip-1
TARGET vip-1
VIP return done:vip-1
VIP finally
ALL return done:vip-1
ALL finally
CALL done:vip-1
ALL before bad
TARGET bad
ALL throw IllegalArgumentException
ALL finally
CALLER invalid
```

### 11.1. Why does `ordinary` run only ALL?

`AllOperationsAspect.select` matches every properly shaped `process` call, whereas `PriorityOperationsAspect.select` matches only names starting with `"vip-"`. Because `ordinary` is not `vip-`, VIP skips logging and delegates forward exactly once. The target runs and returns `done:ordinary`; ALL logs return and then finally.

### 11.2. Why does `vip-1` have two observation layers?

Both ALL and VIP select the same join point. They are **not** in a relationship where “ALL is the parent instance of VIP”; they are **two concrete interceptor instances** both inheriting the `AbstractTraceAspect` template.

The chain places ALL outside VIP: `ALL(VIP(Target))`. Thus the order is ALL before, VIP before, target, VIP return/finally, ALL return/finally. Reversing the list changes log order, while the two policies remain code-independent.

### 11.3. Why is the original exception preserved?

`WorkService.process("bad")` throws `IllegalArgumentException("invalid")`. `callTarget` unwraps reflection's `InvocationTargetException`, and `AbstractTraceAspect` logs the error type and **rethrows that exact error**. Because VIP does not select `bad`, only ALL logs the error, and the caller catches the exact `IllegalArgumentException`.

In the example, `label()` and `System.out.println` do not throw on the tested paths. For real observers, formatter/exporter errors must be handled separately per contract, rather than catching broadly around `next.proceed()` and discarding business errors.

### 11.4. Why is the `final` template useful?

`around` is marked `final`, so subclasses cannot silently write a custom control block that drops `finally`, swallows target errors, or invokes `proceed` multiple times. What they vary is strictly **`select` and `label`**.

This is a **design rule for the Java example**. Do not infer from it that every AOP language supports `final advice` with similar syntax.

### 11.5. Limitations to keep clear

- This is plain Java with **JDK dynamic proxy and a custom chain**, not native aspect inheritance/weaving.
- JDK proxies apply only to calls through the interface; calling `new WorkService().process(...)` directly bypasses all logic.
- ALL's `select` is simplistic and does not inspect parameter types deeply; APIs with multiple overloads require full signature/declaring-type matching.
- The example has no mutable per-call fields, avoiding state overwrites under concurrent proxy usage.
- Real models may involve more advice types, join-point kinds, and instantiation policies not simulated here.
- `@Override` in subclasses overrides **Java helper hooks**, not an AOP language's advice declarations.
- If a handler applies globally to `Object` methods like `equals`/`hashCode`, an explicit contract is needed; the demo only calls `process`.
- If a subclass's `select` or `label` throws, the target might not run or outcomes might change; review the contract carefully.

## 12. Comparing inheritance, composition, and delegation

Inheritance is useful when you need a contract meaning **“is a specialized version of the same shared behavior”**. Composition fits when multiple policies of **different natures** must operate together.

| Reuse approach | Strengths | Pitfalls |
| --- | --- | --- |
| **Abstract aspect + concrete aspects** | Shares advice/hooks, specializes pointcuts | Strong coupling to base and tool inheritance rules |
| **Named pointcut definitions** | Reuses join-point sets | Does not automatically share advice bodies or lifecycles |
| **Helper service** | Shares formatters/metric sinks/validation logic | Still must manage errors and DI/ownership |
| **Composition of aspects** | Independent concerns, transparent precedence | Multiple advice can overlap |
| **Delegation to policy object** | Swaps algorithms via interfaces, low hierarchy coupling | Must choose and pass the right policy |
| **Interceptor/decorator chain** | Behavior and ordering visible in code/config | Depends on interception scope (e.g., proxy) |
| **Copy/paste multiple aspects** | Simple initially | Semantics easily diverge when modified |
| **Structural introduction** | Adds API/types where supported | Can cause member collisions, binary/API compatibility issues |

### 12.1. When to favor an abstract aspect

- Multiple use cases share **one advice skeleton with identical return/throw/cleanup rules**.
- Differences are primarily **pointcuts, labels, or small helper methods**.
- The AOP language and toolchain have a **clear, tested inheritance contract**.
- The base can remain stable long-term without forcing constant child updates.
- Concrete aspects can be tested individually without creating dangerous pointcut overlaps.

### 12.2. When to favor composition

- One aspect handles audit, one handles retry, and one handles transactions with differing semantics.
- Two policies must be toggled and versioned independently.
- Precedence matters more than type relationships.
- You need to support AOP technologies lacking native abstract aspect inheritance.
- Combinatorial variants exist; a subclass tree would explode into countless classes.
- Some logic should be usable directly in non-AOP code via interfaces/helpers.

Inheritance is not the goal; **preserving contracts and reducing meaningful duplication** is the goal.

## 13. Designing good abstract pointcuts

An abstract pointcut should have a name reflecting its **semantic contract**, such as `businessOperations()` instead of `anyMethod()`.

### 13.1. Defining selection and exclusion sets

If the base contains telemetry advice, clarify:

- Which execution/call join points are allowed to be selected?
- Could logger/exporter code match the pointcut back and make advice reentrant?
- Are harmless getters/setters or hot paths selected?
- Are new overloads/implementations selected?
- Are type/annotation/argument-binding conditions required?
- Are unsupported constructors, field accesses, or internal calls being selected?

A concrete aspect defining an overly broad wildcard `selected(): execution(* *(..))` can accidentally advise the logger itself, increasing overhead or causing stack overflow from recursive tracing.

### 13.2. Using intentional negative conditions

Some pointcut languages support `&&`, `||`, `!`, or named pointcuts. Conceptually:

```text
selectedBusinessOperations()
  AND NOT insideTelemetryInfrastructure()
```

This is **pseudocode**, not standard Java. Avoid fragile negative filters based on accidental class names; test whenever packages are refactored or new classes added.

### 13.3. Checking intersections across concrete subclasses

If a base has three concrete subclasses, also test **intersections of pointcut sets**:

```text
ObservedByOrder ∩ ObservedByInvoice
ObservedByOrder ∩ ObservedByGeneral
ObservedByInvoice ∩ ObservedByGeneral
```

A point falling into two sets can receive advice twice from two concrete aspects per tool model. If intentional, document ordering and data. If unintentional, narrow pointcuts or consolidate into one aspect with explicit policy.

## 14. Shared aspect libraries and module boundaries

A team may publish an **abstract base aspect** as a library while applications supply concrete specializations. This enables cross-module reuse, but adds **versioning** responsibilities:

- If the base adds a new abstract pointcut, existing concrete aspects may become invalid upon recompilation.
- If the base changes hook visibility/signatures, old subclasses may no longer validly override.
- If the base switches advice type from before to around, return/exception/timing semantics can change.
- If the base widens a pointcut scope from narrow to broad, new points can be instrumented unintentionally.
- If the base changes state from local to a singleton field, concurrency or retention issues can arise.
- If the base introduces a new member colliding with a subclass member name, conflicts can appear.
- If an artifact includes only the base or only concrete declarations missing dependencies, weaving can fail or advice may not apply.

Maintain a **compatibility matrix** across base versions, concrete specializations, and AOP compiler/weaver versions; do not assume “same major Java version” suffices.

### 14.1. JPMS and class loaders

When base aspects, concrete aspects, and targets reside in different modules or class loaders, evaluate access boundaries, exports/opens, reflection, and real-environment weaving capabilities.

A class with the same name in two loaders is not automatically the same runtime type. A concrete aspect compiled against one interface version while runtime targets use another can hit `ClassCastException`, `NoSuchMethodError`, or linkage errors depending on the scenario.

### 14.2. Do not turn the base into a request storage bin

A base aspect sharing mutable fields to hold `lastArgs`, `currentUser`, `target`, or large payloads can retain objects past an invocation. If concrete aspects use long-lived instances, the bug exists across **every subclass**.

Good design keeps per-invocation data in local variables, holding instance-level aggregate state only when genuinely needed and thread-safe.

## 15. Override conflicts, visibility, and pointcut contracts

A subclass truly overrides a Java method only when signatures and Java rules align. Likewise, a concrete aspect truly fulfills an abstract pointcut only when **name, parameters/bindings, modifiers, and declaration kind** obey the AOP language's rules.

Common mistakes:

- Child declares `selected(String)` when parent requires `selected()`: this may be a separate declaration that fails to fulfill the hook.
- Child narrows hook visibility when the contract requires `protected` or `public`.
- A `static` helper method is mistaken for overriding an instance method.
- Using an incompatible return type on an overridden helper method.
- Changing parameter names/binding types incompatible with actual pointcuts.
- Expecting child-declared advice to “replace” inherited advice without checking semantics.
- Mixing member introductions onto the same target, causing collisions.
- Assuming `private` fields on the base are directly accessible to children.

**Design tip:** put `@Override` on Java helper hooks where supported and use compile-time validation for abstract pointcut contracts. For the pointcut/advice language, follow tool syntax and test the actual built artifact.

## 16. Inheritance does not automatically solve control-flow errors

Around advice in the base can call `proceed`; concrete aspects can inherit that version. What you must not do is think “base runs before child” guarantees safety.

### 16.1. Short-circuiting

If an outer aspect skips `proceed` and returns a cache hit, inner aspect advice may not run. Inheriting from the same base does not prevent that.

If authorization is mandatory before any access, place that policy at a **trusted boundary**; do not rely on aspects sharing `BasePolicy` inheritance.

### 16.2. Retries and execution counts

If a subclass's around advice retries by calling `proceed` multiple times, the target can run multiple times. A base trace using `before`/after may count **attempts** or **logical requests** depending on nesting order. Inheritance does not automatically standardize measurement units.

### 16.3. Observer errors vs. target errors

If the base serves an optional observer, it should isolate **errors caused by the observer itself** per contract without swallowing original target exceptions. If a concrete subclass replaces a formatter and the formatter throws, the base must decide whether to abort the invocation.

If the base serves a mandatory policy like authorization, defaulting to fail-open is dangerous. Hence a “universal around” base for both telemetry and guards is overly broad.

## 17. Aspect inheritance test matrix

| Scenario | Must prove |
| --- | --- |
| One concrete subclass defines a valid pointcut | Inherited advice runs at expected join points |
| Join point outside subclass pointcut | Does not run that subclass's inherited advice |
| Unspecialized abstract aspect | Not unintentionally applied as a standalone concrete policy |
| Two subclasses with disjoint pointcuts | No extra or duplicate events |
| Two subclasses with overlapping pointcuts | Advice/instance count and order are explicit |
| Concrete subclass missing abstract pointcut | Build catches the unfulfilled contract |
| Valid helper hook override | Invokes the child's implementation |
| Wrong hook signature/visibility | Compile/build catches it instead of silently creating another function |
| Target returns normally | Advice preserves exact result |
| Target throws | Advice preserves original exception/cause per contract |
| Observer helper throws | Dedicated error policy applies, never swallows target error |
| Pointcut targets different overload | Does not match unintentionally |
| Recursive/self-invocation | Does not cause unintended advice loops/bypasses |
| Multi-threaded aspect state | Invocation data does not mix |
| Per-target/per-flow instantiation if supported | Instance counts and scopes are verified |
| Precedence with other aspects | Before/after/around ordering is accurate |
| Raw proxy target called directly | Bypass path is detected |
| Different modules/class loaders | Access/linkage follows contract |
| Woven build and deployment artifact | Final artifact contains required advice |
| Base library version upgrade | Concrete specializations remain compatible |
| Adding a new concrete aspect | Does not alter semantics of older subclasses |

### 17.1. Useful property tests

For purely observational aspects, invariants to check:

- Each invocation runs the target **the exact number of times** defined by the contract.
- Target returns/exceptions are not altered merely due to logging.
- Unselected join points produce **no** logs.
- No context/ThreadLocal/registration leaks after return or throw.
- When two concrete aspects apply together, each records per intended semantics and published order.
- User data is not retained in a singleton base.

### 17.2. Do not test only the child's output

A concrete aspect may “work” in a unit test while inherited advice fails to weave in the application because the build/runtime loads different classes. Verify **weaver coverage and the deployed artifact**, not only Java objects instantiated in unit tests.

## 18. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming every AOP tool has aspect inheritance | Nonexistent APIs/syntax | Verify technology capabilities |
| Treating an abstract aspect as a self-running concrete singleton | Extra advice runs or wrong instance expectations | Understand actual instantiation policy |
| Confusing abstract pointcuts with abstract Java methods | Invalid binding contracts | Apply proper AOP syntax/semantics |
| Thinking a child overrides advice by declaring new advice | Advice stacks and run counts break | Use supported hooks, test precedence |
| Using `extends` to resolve ordering across multiple aspects | Broken security/timing/audit semantics | Declare precedence explicitly |
| Base matches all methods and child fails to filter | Recursion and heavy overhead | Narrow abstract pointcuts, test scope |
| Inheriting a `currentRequest` field in a shared aspect | Races and prolonged request retention | Appropriate local/context scope |
| Treating a static counter as per-subclass | Data shared across subclasses unintentionally | Explicit instance state or keyed storage |
| Changing hook signatures without checking children | Compile/build breakage | Semantic versioning, contract tests |
| Letting multiple concrete subclasses match the same effect | Duplicate logging/auditing | Check pointcut intersections |
| Treating abstract base inheritance as a target mixin | Callers see no new API | Separate structural introduction from inheritance |
| Using a proxy and thinking the target is woven | Direct calls bypass | Verify exact objects and artifacts |
| Sharing one base between guards and observers | Conflicting error policies | Separate concerns by invariant |
| Not testing throw/cleanup paths | Leaked scopes or masked original errors | Test return, throw, timeout/cancel as applicable |
| Ignoring AOP compiler version | Behavior differs across environments | Pin toolchain and test end-to-end |

## 19. Applied exercises with answers

### Exercise 1 — What is an abstract pointcut for?

You have five concrete tracing aspects with identical before/after logging logic selecting five different groups of method executions. Should you duplicate advice in all five?

**Answer:** If the language allows, place **shared advice** in an abstract aspect and let each concrete aspect supply its corresponding abstract pointcut. If the technology lacks support, reuse helpers/interceptors via composition or delegation.

### Exercise 2 — Does an abstract aspect apply application-wide automatically?

An abstract base declares an undefined `selected()`. Should it be treated as a standalone aspect running advice everywhere?

**Answer:** No. That is an incomplete contract missing concrete specialization. Instantiation varies by tool, but do not assume the runtime creates a concrete instance from an abstract definition.

### Exercise 3 — Two children selecting the same method

Two concrete aspects inherit `BaseObservation` and both select `OrderService.place(..)`. Will advice run only once because they share the base?

**Answer:** You cannot conclude that. Both concrete aspects can apply to the join point. Check instance counts, advice counts, and precedence; if overlap is unintended, narrow pointcuts or merge policies.

### Exercise 4 — Advice overriding

A child defines a new `before()` inside its aspect declaration to “override” the parent's `before()`. Is this Java overriding?

**Answer:** No. Advice declarations have their own syntax and semantics, unlike Java methods of the same name overridden with `@Override`. For customizable points, use abstract pointcuts or language-supported method hooks/strategies.

### Exercise 5 — Shared fields

A base aspect has `String currentUser`; two concrete aspects run the same logic across threads. Is this safe for per-call data?

**Answer:** Not by default. Fields belong to aspect instances with specific lifetimes, not per-invocation. Races and retention can occur, especially with shared instances; use short-lived contexts or local variables.

### Exercise 6 — Difference from precedence

`TraceAspect extends AbstractTrace`, while `AuthAspect` is a separate aspect. Does inheritance guarantee Trace runs after Auth?

**Answer:** No. Ordering between Trace and Auth is a separate **precedence/chain nesting** concern that must be configured and tested.

### Exercise 7 — Overly broad pointcut

A child defines `selected()` to match even the logger called by advice. What is the risk?

**Answer:** Advice can re-trigger itself via the logger, creating recursion, log storms, or overload. Narrow join points and intentionally exclude observation infrastructure.

### Exercise 8 — Java 17 demo

Why does `vip-1` print two pairs of before/return/finally while `ordinary` prints only one?

**Answer:** Both `AllOperationsAspect` and `PriorityOperationsAspect` select `vip-1`, while only ALL selects `ordinary`. Two concrete objects share the template via inheritance rather than “overriding advice”.

### Exercise 9 — Proxy bypass

When calling `new WorkService().process("vip-1")` directly instead of through the proxy in the demo, do two logging layers run?

**Answer:** No. In the demo, the chain lives inside the JDK proxy. The raw target is not woven; callers outside the proxy do not trigger interceptor logic.

### Exercise 10 — Modifying an abstract hook in the base

A new base version adds a mandatory abstract method/hook. What must happen for old concrete aspects?

**Answer:** Check compatibility and add implementations per contract. This can break source/binary compatibility and requires build/weaving tests across all consuming modules.

### Exercise 11 — When to drop inheritance?

An abstract aspect has many `isAudit`, `isSecurity`, and `isCache` configuration branches, and subclasses constantly override both cleanup and retry semantics. Should you keep adding hooks?

**Answer:** Revisit the abstraction. Policies with different invariants and lifecycles should be split into independent aspects coordinated via precedence/coordinators or composition, rather than maintaining an overly broad base.

## 20. Takeaways

- **Aspect inheritance applies only when supported by the language/tool model.** Never assume every AOP framework has `abstract aspect`, `extends`, or inherited advice.
- **Abstract aspects** share logic; **concrete aspects** supply concrete pointcuts/hooks per contract.
- **An abstract pointcut is a join-point selection contract**, not an ordinary Java abstract method.
- **Advice inheritance is not Java method overriding**; child aspects adding new advice can introduce extra executions that must be tested.
- **Inheritance does not determine precedence**, does not automatically create per-request instances, and does not substitute for pointcut coverage.
- Keep **return/throw/cleanup** invariants in the base; let subclasses specialize only what genuinely varies.
- Mutable base state still obeys **concrete instance lifetime and concurrency**; never store requests in shared fields.
- When reuse does not fit a type hierarchy, use **composition, delegation, helper services, or reusable interceptor chains**.
- Test against **real tools and artifacts**, covering overlapping pointcuts, exceptions, instance scopes, module access, proxy bypasses, and library upgrades.
