# Abstract Pointcuts as Scope Customization Points in AOP

## 1. Why do we need an abstract pointcut?

In **Aspect-Oriented Programming (AOP)**, an **aspect** encapsulates a cross-cutting concern using a **pointcut** (selecting the join points where it applies) and **advice** (the behavior that runs when a join point matches). For instance, advice may measure timing, write audit records, track errors, or block invalid operations.

When writing aspects for multiple areas of a system, we often encounter this situation:

- **Identical advice behavior**: the same log format, the same timer, the same exception-handling policy.
- **Different application scopes**: module A needs to intercept read operations; module B applies only to delete operations; module C uses method-naming rules, annotations, or contextual conditions.
- **No desire to copy advice** across modules, because copies gradually diverge and become hard to update and test.

An **abstract pointcut** is the idea of **leaving the join-point selection blank in an abstract AOP definition**, then requiring a more concrete definition to provide the selection rule. As a result:

> **Shared cross-cutting behavior is defined once; scope is specialized at the extension point.**

In models that support abstract aspects and pointcut inheritance, an abstract aspect can define reusable advice and declare a pointcut without a concrete expression. A concrete aspect supplies the corresponding expression. Some AOP systems lack direct abstract pointcut syntax but still achieve the same idea through **pointcut providers, selector strategies, predicates, or interception configuration**.

**Important:** “abstract pointcut” does not mean “a vague pointcut that runs everywhere”. It is **an unspecialized contract**; an aspect is effectively deployed only once the matching rule and interception mechanism are defined.

> **Scope:** This article covers general basic and advanced AOP. Syntax examples with `abstract aspect`/`pointcut` illustrate *an AOP language model that supports that concept*, not mandatory syntax across every tool. The Java 17+ demo later simulates the extension mechanism using Java Dynamic Proxy for easy execution and verification, and **does not claim to be a full pointcut compiler**.

## 2. Quick review: join point, pointcut, and advice

Three layers to distinguish:

| Concept | Question | Illustration |
| --- | --- | --- |
| **Join point** | Which locations/events can be intercepted? | Method call/execution, constructor, or engine-supported event |
| **Pointcut** | **Which** join points are selected? | Selecting read method executions, matching caller contexts or arguments |
| **Advice** | When matched, **what** behavior executes? | Before log, around latency measurement, after-throwing error logging |

```text
Set of join points observable by the engine
    |
    +-- J1: Repository.fetch(...)
    +-- J2: Repository.erase(...)
    +-- J3: MessageSender.send(...)
    +-- J4: Service.calculate(...)
    |
    +--> Pointcut P(J) [true / false]
             |
          J selected
             |
          Shared advice
```

A pointcut does not necessarily inspect only method names. It can combine **type/signature, target, argument type/value, annotations, and dynamic control flow**, depending on the engine's capabilities.

### “Defining a pointcut” is not “calling a method”

A pointcut is declared using syntax that looks like a method/function in some AOP languages, but it is a **join-point selection rule**, not a business method that callers invoke for side effects. Advice is applied at join points selected by the runtime/weaver; Java does not invoke a pointcut simply because a pointcut name exists in a class.

### One join point can match multiple pointcuts

Pointcuts can overlap in scope. If two concrete aspects both apply advice to an execution, **two advice activations can occur**, governed by the engine's precedence/ordering rules. Separating customization points does not automatically prevent advice from running twice.

## 3. Abstract pointcut as a scope extension contract

A visualization:

```text
         AbstractAuditAspect
         +--------------------------+
         | abstract pointcut scope  |
         | before advice            |
         | after / around advice    |
         | error handling           |
         +--------------------------+
                      ^
              concrete specialization
               /                \
              v                  v
        ReadAuditAspect     SensitiveAuditAspect
        scope = read()      scope = selected delete()
               \                /
                v              v
             Same advice logic,
            different join-point sets
```

The abstract aspect holds **shared logic** without fully deciding scope. Concrete aspects specify a **join-point matching rule** for that abstract pointcut.

### Compared to ordinary abstract methods

There is a similarity to the *Template Method* pattern in object-oriented design:

- The parent class defines the behavioral skeleton.
- An extension point is concretized by a subclass.
- The behavioral skeleton uses values/rules supplied by the subclass.

Key differences, however:

- An abstract method in Java is a **method-call** contract; an abstract pointcut in AOP is a **join-point matching** contract.
- A concrete pointcut expression can contain static/dynamic predicates and bindings.
- The engine decides when to evaluate and apply advice; it is not necessarily “advice calling a function named scope” like an ordinary Java method.
- Pointcut selection must account for **weaving/interception coverage**, unlike method dispatch on a normal object.

Thus, comparing with Template Method helps understand **customization points**, but does not replace AOP semantics.

## 4. Conceptual AOP syntax sketch

A language model supporting abstract pointcuts could be expressed as:

```text
abstract aspect AuditTemplate {
    abstract pointcut selectedOperation(String id);

    before(String id): selectedOperation(id) {
        writeAuditBefore(id);
    }

    after(String id): selectedOperation(id) {
        writeAuditAfter(id);
    }
}

aspect ReadAudit extends AuditTemplate {
    pointcut selectedOperation(String id):
        execution(readOperation(String)) AND args(id);
}

aspect SensitiveDeleteAudit extends AuditTemplate {
    pointcut selectedOperation(String id):
        execution(deleteOperation(String))
        AND args(id)
        AND runtimeValueCondition(id);
}
```

This is **neither Java code nor a DSL guaranteed to compile**. Names like `execution`, `args`, `before`, and `after` convey the idea, not a universal syntax. One engine may support abstract pointcuts without allowing all bindings/runtime conditions above; another may support only application-configured interceptor selectors.

Key takeaways:

1. **`AuditTemplate` contains the advice once**.
2. **`selectedOperation` is left undefined in the template**.
3. **`ReadAudit` and `SensitiveDeleteAudit` select different join-point sets**.
4. **The same advice** is applied to the join-point set defined by each concrete definition.
5. **The `id` binding must be compatible** with the data expected by the advice.

### What if there is no abstract pointcut syntax?

An equivalent design can be built using:

```text
Abstract advice/interceptor template
          |
          +--> Strategy: matches(joinPoint, args)
          |
          +--> Advice handler when matched
```

A Java `PointcutSelector` interface, a `Predicate<Invocation>`, or a configured selector also expresses **separation of concern between matching and action**. However, do not call every Java predicate a “language pointcut” if it only checks calls that already entered a handler; that is **a runtime simulation at the interceptor level**, not an engine's join-point weaving capability.

## 5. Specializing scope without duplicating advice

Consider an audit concern where each selected method needs to:

- Record an event before execution.
- Invoke the target.
- Record success and certain result metadata.
- If the target throws, record failure and preserve the Throwable per contract.
- Leave **unselected** methods unaltered.

Writing three separate aspects with identical advice bodies introduces risks:

- One aspect updates exception handling while two keep the old version.
- Labels, security redaction, or log formats diverge.
- Retry/cleanup bugs get duplicated.
- The same logic tests must be duplicated across advice copies.
- When policy changes, it is hard to ensure all copies are updated.

With an abstract pointcut:

```text
                 Shared audit advice
          before -> proceed -> after / error
                          |
            +-------------+-------------+
            |             |             |
       Scope READ      Scope DELETE     Scope annotated
```

Join-point sets can vary; **measurement/recording logic is standardized**. This makes the **variation point** explicit and supports reuse.

### Reuse does not mean “only one instance”

An abstract aspect specialized into two concrete aspects can result in **two aspect instances**, two instantiation policies, or two advice chains. They reuse **definition/logic**, without necessarily sharing a single singleton object. Instance scope depends on the engine.

## 6. Distinguishing abstract aspect, abstract pointcut, and concrete advice

- **Abstract aspect:** an aspect definition that cannot yet be used as a standalone concrete aspect in the language's model, because an extension point is unprovided or it is marked abstract.
- **Abstract pointcut:** a pointcut declared as a contract without a concrete matching rule at that level.
- **Concrete pointcut:** an expression/selector specifying how to choose join points.
- **Concrete advice:** actual before/after/around behavior that can reside inside an abstract aspect and be inherited/reused per engine semantics.
- **Abstract helper method:** an ordinary OOP method without implementation; it does not become a pointcut just by living in an aspect class.

These concepts interact, yet **cannot be used interchangeably**.

### Can an abstract pointcut have no binding?

Yes. If the advice needs no data from the join point, the pointcut can simply define scope. When advice needs arguments, target, method metadata, or context, the **binding contract** must be preserved in the concrete definition.

## 7. Binding is an essential part of the pointcut contract

An abstract pointcut may take parameters so advice can receive data:

```text
abstract pointcut selected(String customerId);

before(String customerId): selected(customerId) {
    audit(customerId);
}
```

The concrete definition must select join points that can **provide a corresponding value** for `customerId` according to engine semantics.

### Why is matching only by method name insufficient?

Suppose the system has overloads:

```java
// Illustrative code:
void save(String id);
void save(long id);
void save(String id, boolean overwrite);
```

If advice expects `String customerId`, a concrete pointcut matching **every method named save** while trying to bind `long id` to `String` may fail to compile, fail to match, or fail at runtime, depending on the engine or provider implementation.

You must clarify:

- Which signature/overload is selected.
- Binding type and argument position.
- Primitives vs. wrappers, nulls, and subtypes.
- Whether the join point has a target.
- Bindings from `this`/`target`/`args` per supported definitions.
- Runtime conditions that may vary per invocation.

**An abstract pointcut is a contract not only about “which join points”, but also about the data advice can use at those selected join points.**

### Do not assume binding comes from matching variable names

Having an advice parameter and a business parameter both named `id` does not automatically bind them by Java name. An engine may use explicit binding semantics, positional arguments, type annotations, or weaving-supplied metadata.

## 8. Specialization rules: replacement, addition, and intersection

A concrete aspect can specify scope using logical forms:

- **Exact specialization:** select a single exact operation or signature.
- **Union:** include multiple operation groups.
- **Intersection:** matching operation **and** annotated **and** within an allowed module.
- **Difference/exclusion:** choose a broad scope and exclude infrastructure or helper code that advice should not intercept.
- **Dynamic filter:** select based on runtime values or cflow if the engine supports it.

Set notation:

```text
P_read = {J | operation(J) = fetch}

P_delete = {J | operation(J) = erase}

P_sensitive = P_delete ∩ {J | argument0(J) startsWith "SEC-"}

P_safe = P_broad \ P_infrastructure
```

### Specialization does not necessarily mean narrowing

If a subclass defines an abstract pointcut using a **broader union**, advice can run at **more join points**. The term “specialization” refers to **concretizing an extension point**, not a mathematical guarantee that the new set is a subset of some prior set, since an abstract pointcut does not necessarily have a base set.

A concrete pointcut that intentionally broadens scope must be reviewed like a significant behavioral and performance change.

## 9. Complete Java 17+ example — same advice, two concrete pointcuts

Below is a self-contained Java SE program. It uses **Java Dynamic Proxy** to simulate interceptor-based AOP.

**Design:**

- `AbstractAuditAspect` holds **one** shared advice implementation: before, invoke target, after, error.
- `protected abstract boolean matches(Method,Object[])` serves as an **abstract selector** analogous to an abstract pointcut's role.
- `ReadAudit` selects only the `fetch` operation.
- `SensitiveDeleteAudit` selects only `erase` when the argument starts with `"SEC-"`.
- Both use the **same advice code** without duplicating logging logic.
- The target includes an error path `erase("SEC-FAIL")` to prove advice preserves the original error type and message.

**Exact note:** In Java SE, `matches(...)` **is a Java abstract method**, not an abstract pointcut declared in an AOP DSL. The demo shows **advice scope customization** at the proxy/interceptor layer; it does not pretend to be a language-level abstract pointcut or support execution join points outside the proxy.

### 9.1. File `AbstractPointcutDemo.java`

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Objects;

public class AbstractPointcutDemo {

    public interface Operations {
        String fetch(String id);
        String erase(String id);
    }

    static final class Repository implements Operations {
        @Override
        public String fetch(String id) {
            System.out.println("target.fetch " + id);
            return "value:" + id;
        }

        @Override
        public String erase(String id) {
            System.out.println("target.erase " + id);
            if ("SEC-FAIL".equals(id)) {
                throw new IllegalStateException("storage refused");
            }
            return "removed:" + id;
        }
    }

    static abstract class AbstractAuditAspect {
        // "Pointcut" contract in this interceptor model:
        // concrete aspects decide whether an invocation is in scope.
        protected abstract boolean matches(
                Method method, Object[] arguments);

        protected abstract String label();

        // Shared advice template; subclasses do not repeat this logic.
        public final Operations advise(Operations target) {
            Objects.requireNonNull(target);

            return (Operations) Proxy.newProxyInstance(
                    Operations.class.getClassLoader(),
                    new Class<?>[]{Operations.class},
                    (proxy, method, args) -> {
                        Object[] actual = args == null
                                ? new Object[0] : args;

                        if (!matches(method, actual)) {
                            return invokeTarget(method, target, args);
                        }

                        String id = (String) actual[0];
                        System.out.println(
                                label() + ".before "
                                + method.getName() + " " + id);

                        try {
                            Object result = invokeTarget(
                                    method, target, args);

                            System.out.println(
                                    label() + ".after "
                                    + method.getName() + " " + result);

                            return result;
                        } catch (Throwable original) {
                            System.out.println(
                                    label() + ".error "
                                    + method.getName() + " "
                                    + original.getClass().getSimpleName());
                            throw original;
                        }
                    });
        }

        private static Object invokeTarget(
                Method method, Operations target, Object[] args)
                throws Throwable {
            try {
                return method.invoke(target, args);
            } catch (InvocationTargetException wrapped) {
                throw wrapped.getCause();
            }
        }
    }

    static final class ReadAudit extends AbstractAuditAspect {
        @Override
        protected boolean matches(
                Method method, Object[] arguments) {
            return "fetch".equals(method.getName());
        }

        @Override
        protected String label() {
            return "readAudit";
        }
    }

    static final class SensitiveDeleteAudit
            extends AbstractAuditAspect {
        @Override
        protected boolean matches(
                Method method, Object[] arguments) {
            return "erase".equals(method.getName())
                    && arguments.length == 1
                    && arguments[0] instanceof String id
                    && id.startsWith("SEC-");
        }

        @Override
        protected String label() {
            return "sensitiveAudit";
        }
    }

    public static void main(String[] args) {
        Operations target = new Repository();

        System.out.println("== read scope ==");
        Operations auditedReads =
                new ReadAudit().advise(target);

        System.out.println("caller "
                + auditedReads.fetch("A"));
        System.out.println("caller "
                + auditedReads.erase("SEC-9"));

        System.out.println("== sensitive delete scope ==");
        Operations auditedDeletes =
                new SensitiveDeleteAudit().advise(target);

        System.out.println("caller "
                + auditedDeletes.fetch("B"));
        System.out.println("caller "
                + auditedDeletes.erase("PUBLIC-1"));
        System.out.println("caller "
                + auditedDeletes.erase("SEC-9"));

        try {
            auditedDeletes.erase("SEC-FAIL");
        } catch (IllegalStateException original) {
            System.out.println(
                    "caller caught " + original.getMessage());
        }
    }
}
```

### 9.2. Compile and run

Requires JDK 17 or newer:

```bash
javac --release 17 -encoding UTF-8 AbstractPointcutDemo.java
java AbstractPointcutDemo
```

**Expected standard output based on program logic:**

```text
== read scope ==
readAudit.before fetch A
target.fetch A
readAudit.after fetch value:A
caller value:A
target.erase SEC-9
caller removed:SEC-9
== sensitive delete scope ==
target.fetch B
caller value:B
target.erase PUBLIC-1
caller removed:PUBLIC-1
sensitiveAudit.before erase SEC-9
target.erase SEC-9
sensitiveAudit.after erase removed:SEC-9
caller removed:SEC-9
sensitiveAudit.before erase SEC-FAIL
target.erase SEC-FAIL
sensitiveAudit.error erase IllegalStateException
caller caught storage refused
```

Output is deduced from the call flow and if/try/catch structure. In a real application, execute with a JDK to verify, and write integration tests against the actual AOP mechanism used.

### 9.3. Why are read operations audited in the first scope?

`ReadAudit.matches` returns `true` for the method named `fetch`. The handler runs the shared template:

```text
readAudit.before fetch A
target.fetch A
readAudit.after fetch value:A
```

Meanwhile `erase("SEC-9")` **does not match** this pointcut. The handler still invokes the target to preserve business behavior, but **does not run the audit advice logic**.

**Not matching a pointcut does not mean skipping the target.** In an around/interceptor chain, code must continue the invocation per contract unless an explicit blocking policy exists.

### 9.4. Why does the second scope audit only certain delete operations?

`SensitiveDeleteAudit.matches` checks:

1. Method name is `erase`.
2. Exactly one argument.
3. First argument is a `String`.
4. `String` value starts with `SEC-`.

Therefore:

- `fetch("B")`: no match.
- `erase("PUBLIC-1")`: no match.
- `erase("SEC-9")`: match, runs before/after.
- `erase("SEC-FAIL")`: match, runs before then error.

**This is dynamic argument-value selection**. An AOP engine supporting only static metadata pointcuts may require an advice guard or a dedicated runtime interceptor selector to inspect values. Do not assume every abstract pointcut language provides `startsWith` inside pointcut expressions.

### 9.5. Why is the advice logic genuinely reused?

The two concrete classes contain only:

- `matches`: selects scope.
- `label`: observation tag.

They **contain no copy** of before/after/error handling or Reflection unwrapping. If you change how events are recorded in `AbstractAuditAspect.advise`, both scopes use the new logic — provided they run through that template.

### 9.6. Why is the exception not unintentionally altered?

`Repository.erase("SEC-FAIL")` throws `IllegalStateException("storage refused")`. Reflection wraps the target's Throwable in `InvocationTargetException`; the helper `invokeTarget` extracts `wrapped.getCause()` and throws the exact original Throwable.

Advice logs `sensitiveAudit.error erase IllegalStateException` and executes `throw original`. The caller catches `IllegalStateException` with the original message.

**This article focuses on scope selection**, yet the demo still honors the exception contract. A pointcut changes *where* advice runs, not permission to arbitrarily alter target outcomes.

### 9.7. One target, two proxies does not mean both scopes apply simultaneously

`auditedReads` and `auditedDeletes` are **two separate proxies** referencing the same `target`. Calling `auditedReads` runs only `ReadAudit`'s template/selector. Calling `auditedDeletes` runs only `SensitiveDeleteAudit`'s selector. The demo **does not compose both aspects into one advice chain**.

If you nest proxies or use a weaver applying multiple concrete aspects to the same join point, ordering and multiple advice executions will differ. **Reusing a template does not automatically decide precedence.**

### 9.8. Limitations of Java Dynamic Proxy in the demo

- Only intercepts methods invoked via the `Operations` proxy reference.
- Direct calls to raw `target.fetch(...)` do not execute advice.
- Internal calls inside the target via `this` do not go through the wrapper proxy.
- Proxies do not directly represent constructor or field-access execution join points.
- `matches` runs after the method enters the proxy; it is not a static weaver pointcut parser.
- There is no cflow, weaving-time specialization, or abstract aspect compiler in the demo.
- Does not prove every engine allows subclassing concrete aspects like Java classes.
- If methods are overloaded, `matches` should check full signatures rather than method names alone.
- With checked exceptions, declared throws and Java Dynamic Proxy contracts must be respected.

**This is an accurate illustration of designing reusable advice + customizable scope in Java SE, not proof of a specific pointcut DSL.**

## 10. Customization points should only change scope, not arbitrarily alter behavioral contracts

The goal of reuse is to **keep a set of behavioral invariants stable**:

- Selected methods receive consistent before/after/error advice.
- Unselected methods continue working normally.
- Target outcomes are preserved or transformed **only under a separate contracted policy**.
- Logging/metrics contain only permitted data.
- Resources and contexts are properly cleaned up even when exceptions occur.

If concrete aspects simultaneously override too many advice methods, the template can lose meaning. In that case, consider:

- Extracting a **policy object** or **strategy** for what genuinely varies.
- Separating multiple abstract templates once behaviors truly diverge.
- Moving variations into strongly typed metadata/parameters.
- Avoiding deep inheritance just to change a small Boolean condition.

**The most useful extension point is one with clear responsibility boundaries and an easily testable contract.**

## 11. Inheritance and the ability to “override” pointcuts

In an AOP language supporting abstract pointcuts, concrete specialization typically must satisfy:

- Concrete definition has a matching name/contract.
- Compatible binding data and types.
- Valid aspect/concrete declaration per engine rules.
- Visibility/inheritance rules allowing advice to reference the pointcut.
- Pointcut expression specific enough to select real join points.
- Engine capability to weave the join points selected by the pointcut.

**Do not apply Java method overriding rules 1:1 to every AOP language.** Some tools allow overriding named pointcuts; some have other specialization mechanisms; some pointcut definitions are static/declarative and do not behave like Java virtual method dispatch.

### Replacement or addition?

When a concrete definition provides a new pointcut, check in your engine whether:

- It **replaces** the abstract definition (which had no expression).
- It **augments** other concrete pointcuts in the parent.
- Advice is **inherited** or applied per aspect.
- Multiple concrete descendants can be active simultaneously.

Do not assume “concretizing an abstract pointcut” means the engine creates only one advice chain across the whole process. Two concrete aspects can coexist and both match one join point.

## 12. An abstract pointcut is an extension point, not a master kill switch for AOP

If a concrete pointcut always evaluates to false or selects the empty set:

```text
scope(J) = false for all eligible J
```

the associated advice runs at no join points for that scope. This differs from:

- Engine not supporting/weaving the needed join-point kind.
- Target class outside weaving scope.
- Caller bypassing the proxy.
- An outer around advice blocking `proceed`.
- Advice running while the logger/sink is disabled.

During debugging, **“seeing no advice” is not enough to conclude “the abstract pointcut wasn't overridden”**. Inspect matching, interception boundaries, advice selection, ordering, and output sinks independently.

### A concrete scope can be dangerous if overly broad

A selector like “all methods of all classes” can catch:

- Logging/sink methods invoked by advice itself.
- Runtime helpers of the weaver/interceptor.
- Unexpected constructors or lifecycle helpers.
- Extremely hot methods in the program.
- Security-sensitive methods whose outcomes advice must not alter.

This can cause **advice-induced recursion**, event storms, or major performance degradation. Establish **clear scopes and explicit exclusions**, avoiding uncontrolled broad expressions.

## 13. Pointcut composition and multi-level reusability

An abstract pointcut can be concretized by composing **other named pointcuts**:

```text
businessOperation(J) = inBusinessModule(J) AND publicMethod(J)

auditable(J) = businessOperation(J)
               AND NOT insideAuditInfrastructure(J)

selectedRead(J) = auditable(J) AND namedFetch(J)
```

Extracting concepts like `businessOperation` or `insideAuditInfrastructure` into named pointcuts can be useful when they represent independently reusable rules.

However, there are two distinct forms of reuse:

1. **Named pointcut composition:** expressions reusing each other as logical building blocks.
2. **Abstract pointcut specialization:** an advice/template intentionally **leaves scope undefined** for a concrete aspect to supply later.

A system may support one form without fully supporting the other. Do not equate naming an expression with having an abstract pointcut contract.

## 14. Static selection and dynamic selection

The link between a concrete pointcut and advice can include:

**Static predicates:** type name, method signature, visibility, annotation, caller/callee pattern; mostly evaluable from metadata during weaving or proxy creation.

**Dynamic predicates:** argument type/value, receiver object, runtime state, dynamic control flow; may need evaluation **at each occurrence** of the join point.

```text
Static filter (optimizable ahead of time)
   method name = erase
       |
Runtime condition
   first argument starts with "SEC-"
       |
Apply advice
```

### Optimization and correctness

If an engine determines a method definitely fails the static part, it can skip the dynamic check. By contrast, a proxy handler like the demo receives the method invocation first and then calls `matches`. Performance across the two models can differ significantly.

Never cache **runtime argument-value matching** results solely by **method name** while ignoring argument values. If `erase("SEC-9")` matches and `erase("PUBLIC-1")` does not, caching `"erase" → true` breaks scope correctness.

### Type erasure, overloads, and bridge methods

In Java:

- Generic type erasure can make runtime signatures differ from source-level parameterization.
- Overloaded methods share the same name with different parameter types.
- Bridge/synthetic methods may be generated by the compiler for generics/covariant returns.
- A proxy interface `Method` may have a different `DeclaringClass` than implementation method metadata.
- Annotations may appear on interfaces, implementations, or overrides under different lookup rules.

A concrete pointcut specialized via reflection must state **where metadata is read from**. With weaving engines, signature/annotation matching semantics must also be tested on the actual tool.

## 15. Binding target, receiver, and arguments: do not conflate them

An abstract pointcut might bind:

- **`this`** as the object in the join point's context.
- **`target`** as the receiver/target, when present.
- **`args`** as runtime argument values.
- **Method/execution metadata**, annotations, caller location.

These names have semantics depending on **join-point kind and engine**. For a method call, caller context and target receiver can be **two different objects**. Static methods may have no target instance. For constructors or asynchronous callbacks, the “current receiver” may not match an expected business target.

If an advice template requires binding a specific target object, the concrete pointcut must select **a join-point set that actually provides that binding**. Do not assume every join point has a non-null `target`.

### Null/primitives/varargs

If a selector inspects `args`:

- `null` provides no concrete runtime subtype.
- Primitives/wrappers undergo boxing depending on the API/interceptor.
- Varargs in Java generally appear as an array at runtime.
- Some interceptor APIs pass `Object[]` argument values with specific rules.
- Binding to an incompatible type can fail to match or error depending on the engine.

**Verify signatures and binding contracts, not just string conditions inside advice.**

## 16. Customizing scope vs. customizing data are two separate concerns

Suppose shared audit advice needs a `String id`. One concrete pointcut selects `delete`, while in another module the ID is a `UUID` or a nested field in a request object. Two approaches exist:

1. **Preserve the `String id` contract:** the concrete specialization must provide a compatible String binding if supported by the language.
2. **Separate selection from extraction:** the concrete aspect supplies scope, while a separate extractor/metadata provider maps join-point data into a shared event model.

This avoids forcing an abstract pointcut into an unrealistic signature and then coercing every method to take the same `String`.

### Do not lose data semantics

An ID supplied by a caller may not be the canonical business ID. If audit or policy depends on it, verify identity after normalization/authorization. Pointcut binding only passes a value into advice; **it does not guarantee the data is trustworthy or authenticated**.

## 17. Advice scope and security contracts

Abstract pointcuts are very useful for reusing **logging/timing/audit**, yet carry risks when used to select **enforcement checks**.

Example shared template:

```text
checkPermission(target, currentPrincipal);
proceed();
```

The concrete scope determines **which operations require permission checks**. If a concrete pointcut misses an overload, an execution path, or a callback worker, enforcement can be bypassed.

**Never treat a pointcut as merely a log-filtering optimization when its scope defines a security boundary.**

You should:

- Enumerate all entry points requiring protection.
- Check proxy/raw targets, self-invocations, reflection, and callbacks/async.
- Verify pointcuts across overloads, inheritance, and module boundaries.
- Maintain defense-in-depth at trusted boundaries.
- Never use sampling or a “root-only guard” to skip mandatory checks.
- Test coverage via real invocation paths allowed by the application.

### Shared advice does not automatically confer a shared trust level

A concrete aspect applying a template to a package does not make those methods trusted. Context/current principal must be supplied and authenticated by an appropriate system; pointcuts only choose **where logic runs**, not verify identity contents.

## 18. Interaction with proxies, self-invocation, and weaving

A concrete pointcut may aim at **method execution**, yet if AOP is implemented via wrapper proxies, what runtime actually intercepts is usually **calls passing through the proxy**.

```text
caller -> proxy.fetch() -> advice -> target.fetch()
                           |
                    selector.matches()

target.this.otherMethod()  [may bypass the wrapper proxy]
```

If target code calls `this.otherMethod()` directly, the outer Java Dynamic Proxy is **not invoked a second time**. Even if a concrete scope “selects otherMethod”, it cannot force the handler to run along that bypass path.

A bytecode weaver supporting execution join points can intercept directly inside the callee body (when woven), yielding different coverage. **Abstract pointcut customization does not create new join points beyond what the engine can observe**.

### Join-point kind is part of applicability

If a concrete pointcut selects constructor calls, while the runtime only supports method calls via interface proxies, the selector cannot turn a proxy into a constructor interception tool. Pick an appropriate engine/pointcut model or redesign the boundary.

## 19. Using multiple concrete aspects with one template

Suppose:

```text
AbstractTimingAspect
    |
    +-- BusinessTiming:  all business execution
    |
    +-- SlowQueryTiming: selected database query execution
```

A database query inside a business execution can **match both scopes**. Depending on the mechanism, two durations may be recorded or two nested advice activations may occur.

Mandatory questions:

1. Are two concrete aspect instances active at once?
2. Do they apply the same advice body or two specialized versions?
3. Who decides precedence/order?
4. How does around advice nest?
5. Are metrics double-counted?
6. If one advice does not proceed, does the other still run?
7. Can shared state be overwritten?
8. Which error-mapping layers will exceptions pass through?

**Inheritance-based reuse can increase advice occurrences** when concrete scopes overlap. That is behavior to be designed and tested, not an obvious flaw in the abstraction.

## 20. Abstract pointcuts and aspect instance lifecycle

Some AOP models allow shared aspect instances or instances bound to targets/objects/control flows. Scope customization sits on a **different axis** from instantiation policy:

| Decision | Question |
| --- | --- |
| Pointcut scope | Which join points match? |
| Advice kind | What do before/after/around do? |
| Aspect lifecycle | One instance or many, bound to what? |
| Invocation state | Where is temporary per-call data stored? |
| Interception coverage | Can that join point actually be observed? |
| Advice precedence | Which order applies when multiple aspects match? |

If a template advice uses a mutable `currentId` field on a singleton aspect, two concrete scopes do not fix data races or reentrancy bugs. Even with a per-target aspect, two concurrent calls on the same target share state.

**Keep per-invocation state in local variables or invocation context**, using shared immutable configs and concurrency-safe metrics for truly shared data. Do not use an abstract pointcut to mask a state-management bug.

## 21. Data types and around advice contracts

Around advice can block, replace return values, or throw depending on the engine. If a shared template applies across multiple signatures:

- `void` vs. reference return vs. primitive return behave differently.
- Caller API checked exceptions may differ.
- Async methods returning `CompletableFuture<T>` have distinct completion semantics.
- Generic bindings/returns must respect runtime casts and type erasure.

An around template returning `null` when skipping the target might work for reference returns, yet break primitive returns. A template catching every exception and returning a fallback can break contracts of methods newly added by a broader concrete pointcut.

**When a concrete scope expands, inspect *the contracts of the newly selected methods*, not just expression syntax.**

### Advice templates that minimize outcome interference

For observational concerns like timing/logging, prefer preserving returns and exceptions:

```text
around:
    start timer
    try:
        return proceed()
    finally:
        record duration
```

This is AOP pseudocode. A failing recorder can mask a target exception if `finally` throws; an appropriate error policy is required. If advice actually alters outcomes, that policy is part of the contract rather than mere “pointcut customization”.

## 22. Abstract pointcuts and configuration outside compile time

There are two distinct ways to vary scope:

1. **Compile/weave-time specialization:** the concrete pointcut expression is determined when the aspect is compiled/woven and does not arbitrarily change per request.
2. **Runtime selection:** an interceptor/pointcut provider reads configuration or argument values to decide matches at invocation time, within engine limits.

A **language-level abstract pointcut** does not mean a configuration can **hot-reload scope** while the program runs. Changing concrete aspect code may require rebuilding/reweaving or restarting the runtime; a dynamic selector can update config snapshots instead.

### When runtime reloading is needed

Separate:

- **Immutable policy snapshot**: permitted operations/conditions.
- **Safe publication**: `volatile` or `AtomicReference` per Java requirements.
- **Per-invocation selection**: pick the snapshot once when consistency is required.
- **Matching semantics**: which dynamic conditions can be evaluated at runtime?
- **Weaving scope**: uninstrumented join points do not appear automatically upon reload.

Do not promise “changing a config file automatically expands bytecode pointcuts to every class” if the AOP runtime does not support it.

## 23. Performance: broader scope costs more, across two cost layers

A broad concrete pointcut can increase:

- The number of woven join-point candidates.
- Per-invocation dynamic predicate overhead.
- Number of advice executions.
- Allocations of advice contexts, log events, and trace spans.
- Locking/metric sink contention.
- Exception/unwind handling overhead.
- Impact on hot methods or recursive execution.

An abstract pointcut **does not force every invocation to call a virtual Java `matches` method**. In bytecode weaving, expressions can be compiled/optimized to reduce runtime checks. Conversely, the Java proxy demo runs the selector on every handler invocation.

**Evaluate performance of the actual engine and actual scope**, rather than inferring overhead from the “abstract” nature of the pointcut.

### Narrow scope meaningfully

Do not select “every public method” when the requirement is only auditing impactful deletes. Limit by operation/type/signature, exclude helpers/runtime methods, and add dynamic conditions only when necessary.

Yet do not narrow scope so much that mandatory entry points are missed. For audit/security, coverage correctness outweighs the cost of a few checks.

## 24. Designing change-friendly modules with abstract pointcuts

A structure can be organized into three layers:

```text
Concern contract:
    AuditTemplate
       - event shape
       - exception/return semantics
       - safe logger
       - abstract pointcut "auditScope"

Domain-specific aspect:
    ProductAudit
       - auditScope = product mutation operations

Infrastructure composition:
    proxy/weaver setup
       - enables selected aspects
       - precedence
       - instance lifecycle
       - metrics/security policy
```

This organization separates:

- **Concern ownership:** the team owning audit/tracing behavior.
- **Domain scope ownership:** the team knowing which methods/modules belong to the business domain.
- **Runtime ownership:** the team controlling weaving/proxies, deployment, and context propagation.

Domain teams do not have to duplicate log formats or rewrite exception management, and core audit authors do not have to know every domain method name.

### One risk: method renames silently leaving scopes empty

If a concrete pointcut relies on a naming pattern like `erase*`, a rename can cause advice to stop applying even though business behavior still requires auditing. Solutions include:

- Relying on contracted interfaces or governed annotations where appropriate.
- Writing integration tests verifying selected join points.
- Using build-time validation or crosscutting reports if provided by the engine.
- Checking instrumented output in test environments.
- Distinguishing “genuinely unmatched” from “not woven”.

## 25. Avoiding overly vague scopes

A sound concrete pointcut should answer:

1. **Which target?** Target type/interface/module?
2. **Which operations?** Signature/constructor/event?
3. **Which join-point kind?** Call or execution?
4. **Which context?** Runtime args, annotations, cflow?
5. **Which excluded paths?** Logging/metric sinks, helpers, startup?
6. **Expected count?** Once per operation, per attempt, or per execution?
7. **Does the proxy/weaver actually observe that path?**
8. **What changes if the method is overloaded?**
9. **What happens with subclasses, overrides, and generics?**
10. **Does every match supply the bindings advice needs?**
11. **If two concrete aspects overlap, which runs first?**
12. **If the target throws, how does advice uphold the contract?**

If these cannot be answered, a pointcut expression may be “syntactically valid yet semantically wrong”.

## 26. Unit-testing selectors and integration-testing advice

Separate two testing layers:

**Concrete selector unit tests**

- `fetch("A")` matches read scope.
- `erase("SEC-9")` does not match read scope.
- `erase("SEC-9")` matches sensitive delete scope.
- `erase("PUBLIC-1")` does not match sensitive delete scope.
- Does `erase(null)` behave per contract?
- Are overloaded signatures mistakenly matched?

**Real integration tests through interceptor/weaver**

- Advice runs precisely at selected join points.
- Target still runs when selector does not match.
- Returns/Throwables are preserved per contract.
- Raw target/proxy self-invocation behavior is properly understood.
- Overlapping concrete aspects follow expected precedence.
- Advice does not instrument logging sinks into recursion.
- Which async workers/callbacks are in scope?
- Are required modules/class loaders woven?
- Mandatory security/audit paths are never skipped.

### Testing `matches` alone is insufficient

A selector returning true in unit tests may **never execute at runtime** if callers bypass the proxy or executions are unwoven. Conversely, advice may fire on unintended methods due to a broad pattern even when selector unit tests check only a few simple examples.

**Pointcut coverage and advice correctness are two separate test suites.**

## 27. Pointcut selection matrix for a single template

| Concrete scope | Typical condition | Risks to verify |
| --- | --- | --- |
| Read methods | Operation name/signature | Method rename, overload, cache reads outside proxy |
| Write/delete methods | Mutation entry points | Bypass, self-call, side effects |
| By annotation | Annotation on method/type | Interface vs. implementation annotation, inheritance |
| By target type | Subclass/implements interface | Runtime subtype, proxy type, loader |
| By parameters | Argument type/value | Null, boxing, runtime-only matching |
| By tenant/request | Verified context + scope | Security, propagation, stale context |
| By control flow | Join point within root flow | Async boundary, nested flow, recursion |
| By source module | Package/module naming | Refactors silently shifting scope |
| By exception outcome | Around/after-throwing behavior | Type contract, retry/translation |
| By profile/config | Runtime selector snapshot | Reload, cache invalidation, weaving coverage |

**Customization points do not have to live in a concrete inheritance tree.** If a system needs hundreds of dynamic combinations, composition strategies or configuration can be simpler than multi-level subclassing.

## 28. Common design mistakes

1. **“An abstract pointcut is a callable Java method.”** No, it is a join-point selection contract in supporting AOP models.
2. **“An abstract aspect means advice isn't written yet.”** Advice may already be fully defined; only scope is abstract.
3. **“Concrete pointcuts inherently narrow scope.”** They can select an entirely different or broader set.
4. **“Reusing advice means having only one aspect instance.”** Logic reuse and lifecycle are distinct.
5. **“Declaring an abstract pointcut weaves every method.”** Requires concrete definitions and weaving scope.
6. **“Same-named pointcuts behave identically across engines.”** There is no universal syntax.
7. **“Matching parameter names bind automatically.”** Must follow the engine's binding contract.
8. **“Matching method names suffices for overloads.”** Signatures are needed when semantics differ.
9. **“Dynamic argument values always evaluate at weave time.”** Runtime values may only be known at call time.
10. **“Changing concrete scope cannot alter behavior.”** Callers gain or lose advice, changing outcomes and latency.
11. **“Two subclasses cannot target the same join point.”** Scopes can overlap.
12. **“A shared advice template guarantees it won't run twice.”** Precedence/composition must be checked.
13. **“A per-target aspect guarantees safe per-invocation state.”** Two concurrent calls on the same target can race.
14. **“Adding `synchronized` to a singleton fixes correlation state.”** Proper per-call state scoping matters more.
15. **“A pointcut can replace a security boundary.”** Raw/proxy/async bypasses require proper defenses.
16. **“If callback registration is matched, callback execution is matched too.”** Registration differs from execution.
17. **“A call pointcut equals an execution pointcut.”** Two distinct runtime locations.
18. **“Self-invocation in a wrapper proxy is definitely intercepted.”** It can bypass the proxy.
19. **“Abstract pointcuts enable automatic dynamic config reload.”** Depends on runtime and weaving model.
20. **“A map caching match results by method name is always valid.”** Dynamic args, loaders, or revisions may vary.
21. **“A Java Predicate is native abstract pointcut syntax.”** A Predicate only simulates matching conceptually.
22. **“Broad pointcuts only add logs, never affecting correctness.”** Advice can block, retry, or alter exceptions.
23. **“No logs means the pointcut didn't match.”** Interception may be missing or the sink disabled.
24. **“One compiled aspect works across all class loaders.”** Weaving and type identity may differ.
25. **“Aspect inheritance is 100% identical to Java method overriding.”** DSL and weaving semantics can differ.
26. **“All return types work with an around advice returning null.”** Primitive/non-null contracts differ.
27. **“One concrete aspect always replaces another.”** Multiple aspects can be active simultaneously.
28. **“No tests are needed when editing a pointcut expression.”** That is a behavioral scope change.
29. **“Logging helpers are intuitively out of scope.”** With broad patterns, advice can invoke itself recursively.
30. **“Concretizing a pointcut guarantees coverage across async request tasks.”** Cflow/ThreadLocal does not automatically cross threads.

## 29. Advanced question: should an abstract pointcut know the domain?

Two approaches exist:

**Minimal template:** `AuditTemplate` declares only `scope(...)` and handles generic events without knowing `Product` or `Payment`.

**Domain-aware template:** an abstract template knows a shared domain abstraction like `BusinessOperation`, leaving subtype specialization to concrete definitions.

No single abstraction level fits every system. If a template ends up containing many `if (module == ...)` branches or knowing numerous domain-specific DTOs, the abstraction is showing signs of **pushing variability back into the core**.

### Another direction: composition over inheritance

```java
// Illustrates the strategy idea only, not a standalone runnable app.
interface InvocationSelector {
    boolean matches(Invocation invocation);
}

final class AuditInterceptor {
    private final InvocationSelector selector;
    // Shared advice logic; selector is injected.
}
```

Composition fits when runtime needs flexible selector combinations. Abstract aspect inheritance fits when the AOP language supports it and specialization follows a stable structure.

Both approaches achieve **separating where from what**, while differing in runtime semantics, lifecycle, tooling, and pointcut expressiveness.

## 30. Practice exercises

1. Run `AbstractPointcutDemo.java` and match stdout for each call.
2. Why do `ReadAudit` and `SensitiveDeleteAudit` not duplicate the template's `try/catch` code?
3. Add `Operations.update(String id)`; design a concrete scope targeting only update while leaving the template untouched.
4. Change `ReadAudit.matches` to match all methods. Which new log lines appear and why?
5. Modify `SensitiveDeleteAudit` to match `SEC-` except `SEC-FAIL`; does the caller still receive the error?
6. Add an overloaded method with two arguments to the interface; why can matching only by `getName()` be too broad?
7. Create two nested proxies, an outer read selector and an inner broad selector. Predict before/after ordering when both match.
8. Write a conceptual named pointcut `businessOperation`, then use it to construct `selectedMutation` via intersection.
9. Design an abstract pointcut needing to bind a `String id`; if a domain uses `UUID`, how would you adapt it?
10. Compare an abstract pointcut with an abstract Java method; what is similar and different regarding runtime execution?
11. A pointcut targets an annotation on an implementation method; if the proxy sees only the interface `Method`, how might metadata differ?
12. Try invoking the raw target instead of the proxy in the demo. Why is the selector not called?
13. Have one target method internally call another; which calls does the wrapper proxy observe?
14. Design an integration test ensuring sensitive methods are audited across every required path.
15. For a dynamic argument-based pointcut, why is caching results solely by method name wrong?
16. Split a logging template into two concrete aspects with overlapping scopes. How are metric counts affected?
17. Add an around timing aspect and inspect inclusive duration with nested advice and nested target calls.
18. Build a selector using an immutable config snapshot and swap scope at runtime; contrast this with compile-time pointcut specialization.
19. Draw the flow matching → advice → target → result/throw for matching and non-matching scopes.
20. Design a test distinguishing “pointcut did not match” from “join point was not instrumented”.
21. Propose exclusions so audit advice does not intercept its own audit writer.
22. For an async method returning `CompletableFuture`, identify what synchronous advice observes vs. what needs a completion observer.
23. Analyze how a concrete scope can violate a security contract when matching only public methods while raw/internal bypass paths exist.
24. Compare inheritance vs. strategy composition for a product with hundreds of per-tenant policy scopes.
25. Write a review checklist for modifying the expression of a concrete pointcut already used in production.

**Self-check:** What is an abstract pointcut, and how does it differ from a regular named pointcut? Why can advice already be written completely while the pointcut is still abstract? Which bindings must a concrete specialization preserve? Can join-point sets of two concrete aspects overlap? Why is a Java selector inside a proxy only a simulation? Does a concrete pointcut automatically overcome self-invocation proxy bypass? When scope changes, what tests are needed to ensure audit/security is never missed?

## Conclusion

**An abstract pointcut is a scope customization point in AOP:** rather than repeating the same advice across modules, we retain **shared cross-cutting behavior** and let each concrete specialization provide the corresponding **join-point selection condition**. This design standardizes logging, timing, audit, and error handling while keeping domain knowledge of application scope out of shared concern logic.

However, abstract pointcuts do not replace accurate pointcut matching, type-safe binding, weaving/proxy coverage, aspect lifecycle management, advice ordering, and caller contract testing. Always define **what (what advice does)**, **where (where pointcuts select)**, **when (which runtime join points occur)**, and **how (which engine intercepts)**. Once these four factors are verified, abstract pointcuts become a powerful reuse mechanism without hiding the practical limits of AOP.
