# Abstract Aspects and Shared Behavior in AOP

## 1. The problem: one behavior, multiple application scopes

In **Aspect-Oriented Programming (AOP)**, an **aspect** is a module that groups cross-cutting concerns such as logging, metrics, audit, validation, policy, or contract checking. A **pointcut** selects the **join points** that the AOP tool can recognize; **advice** provides the behavior at those selected points.

Suppose an application has three groups of operations:

- Order operations must record start/end information.
- Payment operations must record similar information, but with different selection criteria.
- Report operations only need timing measurement, reusing some observation steps.

If three nearly identical aspects are created, code can be duplicated:

```text
Aspect A: select Order -> before -> run -> after/exception -> cleanup
Aspect B: select Payment -> before -> run -> after/exception -> cleanup
Aspect C: select Report -> before -> run -> after/exception -> cleanup
```

A sensible abstraction direction is to **separate shared behavior from scope decisions**:

```text
             AbstractTracingAspect
             + common advice logic
             + common helper methods
             + abstract selection contract
                        ^
                        |
            +-----------+-----------+
            |                       |
    OrderTracingAspect      PaymentTracingAspect
    + pointcut for Order    + pointcut for Payment
    + optional hook         + optional hook
```

As a result:

1. The **common** part is written, tested, and maintained centrally.
2. The **varying** part is implemented in each concrete aspect.
3. Consumers still understand which operations each aspect applies to.
4. Handling of returns, exceptions, and cleanup is consistent, if policy requires it.

In AOP languages that support **aspect inheritance**, this structure can be expressed using an **abstract aspect**. However, **not every framework or AOP engine supports abstract aspects**; in interceptor/proxy-based systems, the same idea can be implemented via strategy, abstract base class, composition, or template method.

**Scope of this article:** general Aspect/AOP knowledge from basic to advanced. AspectJ syntax snippets are explicitly noted as examples of **a specific tool**, not universal AOP syntax or plain Java 17 code.

## 2. Defining an “abstract aspect”

An **abstract aspect** is a modular construct declared abstract in a supporting AOP language to share:

- Common methods, hooks, and fields.
- Fully defined pointcuts.
- **Abstract pointcuts** for child aspects to supply selection expressions.
- Advice based on extended or implemented pointcuts.
- Other organizational rules if the tool permits.

A concrete aspect (*concrete aspect*) completes the required abstract parts and participates in the actual advice application mechanism.

Conceptual example:

```text
abstract aspect BaseAudit:
    abstract selectedOperations()

    before selectedOperations():
        auditStart()

    afterReturning selectedOperations():
        auditSuccess()

concrete aspect OrderAudit extends BaseAudit:
    selectedOperations() = execution of order operations
```

This is **pseudocode**, not the syntax of every AOP language.

### 2.1. An abstract aspect is not like a “disabled” aspect

An abstract aspect may contain syntactically valid advice, yet it is not used standalone as a **full concrete aspect**. When abstract advice is brought into runtime depends on the engine's inheritance/instantiation model.

In code-style AspectJ, a **concrete aspect** is required to inherit and complete the abstract pointcut in order to apply advice; one cannot assume that declaring a single abstract aspect automatically weaves the same behavior as a concrete aspect with a valid selection.

### 2.2. Abstract aspect vs. Java abstract class

They share a similarity in the goal of **design reuse**, but differ in responsibilities:

| Characteristic | Java abstract class | Abstract aspect (in supporting tools) |
| --- | --- | --- |
| Abstract part | Abstract method | Can have abstract pointcuts and abstract methods |
| Shared part | Field, method, template method | Helper, pointcut, advice, state |
| Scope of impact | Java object/interface/contract | Join points selected by the AOP tool |
| Runtime deployment | Normal method calls | Compiler/weaver/interception per tool semantics |
| Instance creation | Via concrete subclass and `new` (if valid) | Aspect instances are typically managed by runtime/weaver |
| Automatically applies advice to business code | No | Possible after proper configuration/build/weaving |

A Java abstract class used only as a base for an interceptor is **not automatically** a true abstract aspect.

## 3. Where an abstract aspect sits in the AOP conceptual system

Three components have distinct responsibilities:

**Join point:** a point or event in the execution model, such as method execution or method call, if supported by the engine.

**Pointcut:** an expression or predicate that selects join points. It answers “where/when the aspect can take effect”.

**Advice:** “what to do at the selected point”, with forms such as before, after returning, after throwing, around, or equivalent forms.

**Abstract aspect:** a **way to organize modules**, not a new kind of join point. It can hold shared pointcuts, advice, and hooks so concrete aspects can specialize their scopes.

Diagram:

```text
Abstract aspect defines:
    selected()     <-- extension point
    before selected(): commonBefore()
    after selected(): commonAfter()

Concrete aspect A:
    selected() = join points of Service A

Concrete aspect B:
    selected() = join points of Service B
```

Two aspects can reuse the same behavior while selecting **different** join points. If the two sets intersect, **both concrete aspects may apply advice to the same join point**; this is an issue that must be controlled, and one must not assume the behavior runs only once simply because the shared source code resides in one base aspect.

## 4. Benefits of consolidating shared behavior

### 4.1. Reducing meaningful duplication

When multiple aspects share:

- The same way of recording trace start/end.
- The same way of classifying errors.
- The same data protection rules before logging.
- The same mechanism for saving and restoring context.
- The same naming conventions for metrics, invocation IDs, or audit IDs.

you can fix issues in one place instead of copying the same bug fix into multiple aspects.

### 4.2. A consistent observation contract

If every business group needs:

```text
before: emit attempt
after success: emit completed
after error: emit failure
finally: release context
```

keeping the shared part centrally helps avoid situations where one aspect forgets cleanup or classifies exceptions differently from another.

### 4.3. Allowing scopes to change independently

A pointcut selecting Order execution can change without modifying shared audit logic. Conversely, sensitive data masking rules can change centrally without editing each pointcut.

### 4.4. Improving testability

You can test the **shared contract** once across foundational scenarios and test **each concrete aspect** for matching, exclusions, and combined effects.

However, reuse does not eliminate the need for integration tests: compiler behavior, precedence, dynamic guards, proxy bypasses, and build configuration can still differ across concrete aspects.

## 5. Designing the variable part: abstract pointcuts

An **abstract pointcut** represents an extension point: the base aspect knows that behavior will run at “selected” join points, but **does not fix the selected set yet**.

Pseudocode:

```text
Base:
    abstract scope()

    before scope():
        sharedBefore()

Concrete A:
    scope() = call sites of A

Concrete B:
    scope() = executions of B
```

You need to distinguish:

1. **Pointcut signature:** its name and the list of data it can expose/bind.
2. **Concrete selection expression:** the join point set of a concrete aspect.
3. **Runtime conditions:** `args`, `target`, `this`, control flow, or guards if supported by the engine.
4. **Join-point kind:** call and execution differ; a single base advice does not make the two kinds equivalent.

### 5.1. A pointcut is not a Java data-checking method

An AspectJ abstract pointcut is not simply:

```java
abstract boolean isSelected(Method method);
```

That is merely **a Java strategy idea**, usable for plain proxies/interceptors. An abstract pointcut in an AOP language typically participates in the **join-point selection process** under compiler/weaver semantics, rather than being equivalent to a Java boolean-returning method call.

### 5.2. Do not broaden scope recklessly when implementing a pointcut

If the base aspect only allows audit behavior on business operations, a concrete aspect should not define a wildcard pointcut that matches the logger or audit sink itself if doing so causes the aspect to trigger itself.

A contract should specify:

- Inclusions.
- Exclusions.
- Join-point kind.
- Dynamic binding.
- Weaving/proxy boundary.
- Bypass paths and non-advisable points.
- Precedence/instantiation conditions.

## 6. AspectJ syntax: abstract aspect and abstract pointcut

**AspectJ** is an example of an AOP language with *code-style aspect* syntax that supports aspect extension.

Skeleton example:

```java
public abstract aspect BaseTrace {
    protected abstract pointcut operations();

    before(): operations() {
        System.out.println("trace:before");
    }
}
```

A concrete aspect:

```java
public aspect OrderTrace extends BaseTrace {
    protected pointcut operations():
        execution(* OrderService.*(..));
}
```

These two snippets are **AspectJ syntax**, not Java source code that can be compiled with `javac`. The compiler/weaver must support `.aj` files, the Java language level, and the appropriate bytecode version.

In this model:

- `BaseTrace` declares the **shared handling**.
- `operations()` is the extension point without a selection expression yet.
- `OrderTrace` provides the concrete pointcut.
- Advice from the base aspect is **inherited** into the concrete aspect according to AspectJ rules.
- `execution(* OrderService.*(..))` is a **tool-specific pattern** selecting executions of matching methods belonging to `OrderService`; this pattern cannot be assumed to apply across all engines.

### 6.1. Relevant semantics from the AspectJ specification

Several constraints worth remembering:

- An aspect may **extend a class** and **implement interfaces**, but cannot be instantiated with `new` like an ordinary class; aspect instances are managed by the AOP mechanism.
- An ordinary Java class **may not extend an aspect**.
- An aspect may extend another aspect **only when the parent aspect is abstract** under AspectJ code-style rules.
- Fields, methods, and pointcuts can be inherited; advice and declared behaviors of the base are applied according to the engine's semantics.
- A concrete aspect must complete any remaining abstract members.
- The aspect instantiation model is **inherited from the parent aspect** in AspectJ; do not assume every abstract aspect becomes a singleton.
- Advice ordering between subaspect and superaspect has dedicated precedence rules.

These are **tool-specific rules**, not a general AOP specification.

## 7. Reusing processing logic via helpers/hooks

In addition to abstract pointcuts, a base aspect can declare **helper methods**:

```text
BaseTracing:
    abstract selected()
    before selected(): logStart()
    after selected(): logExit()

    logStart(): format trace event
    logExit(): format completion event
```

Helpers can:

- Normalize operation names.
- Mask or redact sensitive information.
- Build metric labels.
- Record start times.
- Construct audit events.
- Classify errors and select log levels.
- Clean up context after each invocation.

### 7.1. Hooks for valid variation

A base aspect can keep the overall workflow while providing hooks:

```text
formatOperationName(joinPoint)
shouldSample(joinPoint)
errorCategory(error)
recordEvent(event)
```

A concrete aspect can customize certain hooks, provided the language/tool supports them and the hook has clear semantics.

### 7.2. Do not turn every helper into an abstract hook

If a helper has only one correct implementation, keep it concrete. Too many abstract hooks turn a base aspect into a hard-to-understand mini-framework, prone to bugs from subclasses combining incompatible logic.

A good criterion: create extension points only for **meaningful variation** that has already appeared across multiple consumers or clearly belongs to the abstract contract.

## 8. Template Method and Strategy as two useful ways of thinking

**Template Method**: the base class/aspect defines the processing order, and subclasses replace only a few steps.

```text
before -> validateContext -> emitStart
proceed -> business or inner advice
afterReturn/afterThrow -> emitOutcome
finally -> cleanup
```

If a class alters the traversal through these steps arbitrarily, the shared contract may no longer hold.

**Strategy**: the varying selection or processing part is passed in through a policy object instead of inheritance.

```text
ReusableAdvice(SelectionStrategy, FormattingStrategy, Sink)
```

Advantages of composition:

- Many selection approaches can be configured without increasing subclass count.
- Strategies can be tested independently.
- Coupling between processing logic and the join-point set is reduced.
- Does not depend on engine support for abstract aspect inheritance.

**Distinction:** an abstract aspect is a **capability of an AOP model/tool**; Template Method and Strategy are **design patterns** that can achieve a similar goal even when the engine does not support aspect inheritance syntax.

## 9. Complete AspectJ example: base advice + concrete selection

This example consists of normal Java classes and two `.aj` files. It illustrates **a concrete aspect inheriting shared advice** and selecting its own method.

**File `Jobs.java`:**

```java
public class Jobs {
    public void run() {
        System.out.println("business:run");
    }

    public void skip() {
        System.out.println("business:skip");
    }
}
```

**File `AbstractJobTrace.aj`:**

```java
public abstract aspect AbstractJobTrace {
    protected abstract pointcut selected();

    before(): selected() {
        System.out.println("trace:before:"
                + thisJoinPointStaticPart.getSignature().getName());
    }

    after() returning: selected() {
        System.out.println("trace:returned:"
                + thisJoinPointStaticPart.getSignature().getName());
    }

    after() throwing(Throwable error): selected() {
        System.out.println("trace:threw:"
                + error.getClass().getSimpleName());
    }
}
```

**File `ConcreteJobTrace.aj`:**

```java
public aspect ConcreteJobTrace extends AbstractJobTrace {
    protected pointcut selected():
        execution(void Jobs.run());
}
```

**File `Demo.java`:**

```java
public class Demo {
    public static void main(String[] args) {
        Jobs jobs = new Jobs();
        jobs.run();
        jobs.skip();
    }
}
```

### 9.1. Relationship among the three components

- `Jobs` is ordinary business code and has no knowledge of `AbstractJobTrace` or `ConcreteJobTrace`.
- `AbstractJobTrace` holds shared advice and **does not fix** which executions are selected.
- `ConcreteJobTrace` defines the set of executions via `selected()`.
- `Jobs.run` is in scope and receives advice.
- `Jobs.skip` is out of scope.
- If you replace the pointcut in the concrete aspect with a broader selection, the same advice applies to other points — without modifying the advice body.

### 9.2. Building and running

**Command illustration only for an environment with an AspectJ compiler compatible with Java 17 installed**:

```bash
ajc -17 -d out Jobs.java AbstractJobTrace.aj ConcreteJobTrace.aj Demo.java
java -cp "out:<path-to-aspectjrt.jar>" Demo
```

On Windows, the classpath separator is `;` instead of `:`. `<path-to-aspectjrt.jar>` must be replaced with the actual runtime path. This is **not** a program that runs with just a JDK installation; it requires a compatible `ajc` version and proper classpath setup.

**Expected output according to example semantics when woven properly:**

```text
trace:before:run
business:run
trace:returned:run
business:skip
```

There is no `trace` for `skip`, because the concrete pointcut does not select that execution.

### 9.3. Boundaries of the example

- There is **one** concrete aspect, so there are no precedence conflicts from multiple concrete aspects in the demo.
- `after() throwing` is defined, though the demo does not exercise an error path.
- If `run` throws, after-returning does not run on that error path; after-throwing may run if matched and the error propagates under the corresponding semantics.
- Selecting execution differs from selecting call sites; do not change join-point kinds without checking the desired result.
- Advice is applied only when the class/module is within the appropriate build/weave scope.
- The example does not promise that every AspectJ version supports Java 17; a compatible toolchain must be chosen.

## 10. Why keep abstract pointcuts sufficiently clear?

An abstract pointcut is an **extension contract**. Its name should clearly indicate its purpose.

Unclear names:

```text
abstract pointcut stuff();
abstract pointcut anything();
```

Better names:

```text
abstract pointcut selectedBusinessOperations();
abstract pointcut auditedMutations();
abstract pointcut measuredExecutions();
```

If a pointcut needs to bind data, its signature and binding constraints must be designed explicitly. Do not assume all concrete XML configurations or all runtime pointcut types support exposing args/state identically.

### 10.1. Binding and advice parameters

A before advice might want access to:

- Join-point signature.
- Target or receiver.
- Arguments.
- Annotations/metadata.
- Runtime context/correlation ID.

Depending on the model, an abstract pointcut can be defined with parameters/bindings. Concrete pointcuts must preserve binding compatibility so advice receives the proper data.

An abstract pointcut that does not expose state is simpler for many forms of automated configuration. When complex dynamic binding is needed, consider **code-based aspect inheritance** rather than expecting every deployment configuration to implement it.

### 10.2. Do not force consumers to understand implementation helpers

Consumers only need to know: where the aspect applies, what it changes, and what exceptions or side effects it may cause. Details like an `EventFormatter` class or a private helper should be separated into implementation documentation.

## 11. Standalone Java 17 example: design-equivalent interceptor abstraction

Plain Java 17 **has no built-in abstract aspect / abstract pointcut weaving syntax**. The following example uses an **abstract class + wrapper** to illustrate **separating shared behavior from the selected scope**.

Verification requirements:

1. Two concrete policies inherit a single enter/return/throw/finally handler.
2. The outer policy applies to **all actions**.
3. The inner policy applies only to actions starting with `A` or equal to `FAIL`.
4. Outer and inner policy advice have a clear nesting order.
5. An action not matching the inner policy is still observed by the outer policy.
6. An exception propagates through both policies, with finally executed properly.
7. A caller invoking the raw target directly **does not go through the wrapper**, highlighting proxy/adapter limits.

Create file `AbstractPolicyDemo.java`:

```java
public class AbstractPolicyDemo {
    @FunctionalInterface
    interface Work {
        String run(String action);
    }

    abstract static class BasePolicy {
        private final String id;

        BasePolicy(String id) {
            this.id = id;
        }

        protected abstract boolean matches(String action);

        protected void before(String action) {
            System.out.println(id + ":before:" + action);
        }

        protected void afterReturning(String action, String result) {
            System.out.println(id + ":return:" + action + ":" + result);
        }

        protected void afterThrowing(
                String action, RuntimeException error) {
            System.out.println(id + ":throw:" + action + ":"
                    + error.getClass().getSimpleName());
        }

        protected void afterFinally(String action) {
            System.out.println(id + ":finally:" + action);
        }

        final Work wrap(Work next) {
            return action -> {
                if (!matches(action)) {
                    return next.run(action);
                }

                before(action);
                try {
                    String value = next.run(action);
                    afterReturning(action, value);
                    return value;
                } catch (RuntimeException error) {
                    afterThrowing(action, error);
                    throw error;
                } finally {
                    afterFinally(action);
                }
            };
        }
    }

    static final class AllActions extends BasePolicy {
        AllActions() {
            super("all");
        }

        @Override
        protected boolean matches(String action) {
            return true;
        }
    }

    static final class SelectedActions extends BasePolicy {
        SelectedActions() {
            super("selected");
        }

        @Override
        protected boolean matches(String action) {
            return action.startsWith("A") || "FAIL".equals(action);
        }
    }

    static void call(String label, Work work, String action) {
        System.out.println("case:" + label);
        try {
            System.out.println("caller:" + work.run(action));
        } catch (RuntimeException error) {
            System.out.println("caller:error:"
                    + error.getClass().getSimpleName()
                    + ":" + error.getMessage());
        }
    }

    public static void main(String[] args) {
        Work target = action -> {
            System.out.println("business:" + action);
            if ("FAIL".equals(action)) {
                throw new IllegalStateException("operation failed");
            }
            return "done:" + action;
        };

        Work managed = new AllActions().wrap(
                new SelectedActions().wrap(target));

        call("both", managed, "A1");
        call("outer-only", managed, "skip");
        call("error", managed, "FAIL");
        call("direct-target", target, "A2");
    }
}
```

Run with JDK 17 or newer:

```bash
javac AbstractPolicyDemo.java
java AbstractPolicyDemo
```

**Deterministic stdout:**

```text
case:both
all:before:A1
selected:before:A1
business:A1
selected:return:A1:done:A1
selected:finally:A1
all:return:A1:done:A1
all:finally:A1
caller:done:A1
case:outer-only
all:before:skip
business:skip
all:return:skip:done:skip
all:finally:skip
caller:done:skip
case:error
all:before:FAIL
selected:before:FAIL
business:FAIL
selected:throw:FAIL:IllegalStateException
selected:finally:FAIL
all:throw:FAIL:IllegalStateException
all:finally:FAIL
caller:error:IllegalStateException:operation failed
case:direct-target
business:A2
caller:done:A2
```

### 11.1. What is reused?

`BasePolicy.wrap` implements the shared cycle:

```text
matches?
  no -> next.run()
  yes ->
      before()
      try next.run()
      on success: afterReturning()
      on RuntimeException: afterThrowing(), rethrow
      finally: afterFinally()
```

`AllActions` and `SelectedActions` only define different **selection strategies**. If you change the event format or common context cleanup in `BasePolicy`, both use that behavior without copying code.

### 11.2. Why can two policies run on the same operation?

`A1` matches both `AllActions` and `SelectedActions`. The two wrappers are **two independent instances** in the chain; therefore the caller sees two before/after pairs.

Reusing base code **does not eliminate double instrumentation** when selection sets overlap.

### 11.3. Why does the inner policy's after appear first?

`AllActions` is the outer wrapper and `SelectedActions` is the inner wrapper:

```text
AllActions(
    SelectedActions(
        Business
    )
)
```

On the return path, the inner part finishes before the outer part. This is the **order defined by Java wrapper nesting**. It illustrates the general logic, not a claim about the ordering of every AOP compiler.

### 11.4. Why are there two throw events for the error?

`FAIL` causes business code to throw `IllegalStateException`. The inner policy logs the error and rethrows; the outer policy catches the error thrown by the inner continuation and also logs it. Each layer's finally runs.

If both events are logged, you must distinguish **two observations of the same exception** from **two independent exceptions**. Trace IDs and span context help prevent miscounting.

### 11.5. Why does direct target have no advice?

`call("direct-target", target, "A2")` invokes the `Work` target directly without going through the wrapper. This is a **limitation of wrapper-based implementation**. In a mechanism that weaves directly into method execution, the application scope may differ.

### 11.6. This program is not an AspectJ abstract aspect

This is plain Java 17, so:

- There is no pointcut DSL.
- Join points are not automatically intercepted.
- There is no bytecode weaving.
- Callers must use the `managed` reference.
- `BasePolicy` is only an **interceptor abstraction design**, not an `abstract aspect` in tool semantics.
- Catching only `RuntimeException` is an example choice, not a specification of all after-throwing advice kinds.

## 12. Abstract pointcut and concrete pointcut: watch the join-point kind

An abstract aspect may define shared advice:

```text
before selectedOperation():
    emitStart()
```

Yet concrete aspects choose:

```text
A: execution of method
B: call to method
```

In tools that distinguish `call` and `execution`, the two selections observe at **different locations**:

- **Call join point:** at the call site, which may depend on woven call sites.
- **Execution join point:** at the execution of the method body, which can include direct invocations once the class is woven.

This affects:

- Receiver/target.
- Runtime binding.
- Exceptions.
- Overhead.
- Scope when code resides in libraries/JDK.
- Whether an internal `this.inner()` call is intercepted.
- Coverage when only some modules are woven.

**Do not lump all concrete pointcuts together just because they implement the same name `selected()`.** A base advice may require minimal assumptions about join-point kind to work properly across all specializations.

## 13. Reuse and aspect lifecycle

In AOP systems with aspect instances, a base aspect may have fields for storing state. However, that state carries semantics determined by the **aspect instantiation model**.

Common models in advanced AOP may include:

- A single shared aspect instance.
- One instance bound to the target object.
- One instance per object at the call site/receiver.
- One instance per control-flow scope.
- One instance per request or context region provided by the engine.

**There is no universal default across all tools.**

In AspectJ, models such as `issingleton()`, `perthis(...)`, `pertarget(...)`, `percflow(...)`, or `percflowbelow(...)` are specified. Per AspectJ documentation, a concrete aspect's instantiation criterion is **inherited from the parent aspect**. This is an important detail when designing a base aspect with mutable state.

### 13.1. Do not misinterpret “a base aspect has one shared field”

A field in an abstract aspect can become state on **each concrete aspect instance** per the engine's lifecycle; you cannot assume it is always one program-wide shared field.

A `static` field in code has different semantics again. This particularly affects counters, caches, correlation IDs, and mutable policy configs.

### 13.2. Do not place invocation state in a shared singleton field

Common mistake:

```text
baseAspect.startTime = now()

outer enters: startTime=T0
inner enters: startTime=T1
outer exits: duration=now()-T1 (wrong)
```

Even with a single thread, nested invocations can overwrite timestamps. Use a per-advice-invocation local frame, a properly owned stack, or an appropriate context.

### 13.3. Thread safety and reentrancy

Multiple concrete aspects can exist simultaneously; one concrete aspect can serve multiple threads. Mutable state must be managed per contract:

- Invocation-local variables.
- Immutable metadata.
- Thread-locals with cleanup where appropriate.
- Context propagation across async boundaries.
- Synchronization/atomic state for shared counters.
- Avoiding calls to logger/metric clients that match the aspect's own pointcut.

Code inheritance does not automatically grant thread safety.

## 14. Aspect extension in AspectJ: key rules

The AspectJ documentation describes:

1. **Aspects may extend classes** and implement interfaces, while still subject to aspect instantiation constraints.
2. **Classes may not extend aspects.**
3. **Aspects extending aspects:** an aspect may extend an abstract aspect; a concrete aspect cannot be used as a superaspect under the standard code-style model.
4. Fields, methods, and pointcuts (and advice per inheritance semantics) can be reused.
5. A concrete aspect must complete remaining abstract declarations.
6. Advice application is tied to the **concrete aspect instance and matched points**, not merely the existence of a base declaration.

### 14.1. Do not build unnecessarily deep inheritance trees

```text
BaseAspect
   |
PolicyAspect
   |
TracingAspect
   |
OrderTracingAspect
```

The more layers there are, the harder it becomes to know where a pointcut changed, which layer overrode a hook method, and which aspect advice comes from. A long inheritance tree increases cognitive load and the risk of unintended behavior changes.

Prefer:

- One or a few genuinely stable base aspects.
- Interfaces or composition for auxiliary policies.
- Thin concrete aspects with clear pointcuts.
- Integration tests for combined behavior.

## 15. “Inherited advice” does not mean advice runs only once

Suppose a base aspect:

```text
AbstractAudit:
    before selection: emitEvent()
```

Two concrete aspects extend the base:

```text
ConcreteA -> selection of operation X
ConcreteB -> selection of operation X
```

If both are woven/activated, operation X can receive **two advice activations**. This is not a language inheritance bug; it is the result of **both concrete aspects matching**.

To avoid double-counting:

- Check whether pointcut sets A and B intersect.
- If overlap is intentional, define the meaning of both events and the source aspect name.
- If unintentional, narrow scopes/exclusions.
- Attach invocation/correlation ID and aspect ID when logging.
- Do not use a naive global flag to skip all nested advice and hide duplicates.
- Test the exact counts of before/after/throw events.

### 15.1. A reusable base aspect may still need distinct policies

Sharing an audit event format does not mean sharing the same event count or retention level. Shared **processing pattern** can still differ in **scope**, **security**, and **side effects** contracts.

## 16. Precedence: ordering among concrete aspects and advice

When multiple concrete aspects apply at a single join point, you must know their **precedence**.

In AspectJ, the documentation defines:

- Precedence relationships can be declared with `declare precedence`.
- If a subaspect and superaspect both affect a join point, the subaspect has higher precedence than the superaspect under the relevant default rules.
- Independent concrete aspects with no explicit precedence relationship may have **unconstrained/unspecified** ordering.
- A higher-precedence around advice can decide whether to `proceed` down to lower-precedence advice.

**Do not write code relying on class name, alphabetical order, or source order** unless officially guaranteed by the engine.

### 16.1. Before and after can invert observed order

With the model:

```text
Outer(
    Inner(
        Business
    )
)
```

The order is:

```text
Outer.before
Inner.before
Business
Inner.after
Outer.after
```

This is a property of **wrapping layers**. It does not mean “a higher-precedence aspect has all of its statements appear earlier”.

### 16.2. Concrete aspects in `declare precedence`

AspectJ syntax example:

```java
declare precedence: SecurityAudit, OrderTrace, *;
```

This is a tool-specific language fragment, not plain Java. Precedence relationships take effect on the selected concrete aspects; declarations naming only abstract aspects might not apply as expected to derived concrete aspects.

The AspectJ specification also supports type patterns with the `+` suffix when selecting subtype/descendant aspects within permitted scope.

## 17. Shared behavior on the error path

To share logic correctly, distinguish:

- **Before advice:** can block the target if it throws before proceeding.
- **After returning advice:** applies only when the observed part completes normally.
- **After throwing advice:** applies when the observed part terminates with a matching exception.
- **Finally/after advice:** executes within the scope defined by the tool.
- **Around advice:** can catch errors, translate errors, return a fallback, or re-invoke continuation if permitted by the language.

A base aspect that only logs errors in `after throwing` does not guarantee that business state is rolled back. If after-logging itself throws an error, the caller may receive the new error instead of seeing the original error.

### 17.1. Combining shared aspects with retry

```text
RetryAround(
    SharedAuditAdvice(
        Business
    )
)
```

With multiple attempts, the inner audit can run multiple times. If reversed:

```text
SharedAuditAdvice(
    RetryAround(
        Business
    )
)
```

the outer audit can observe only the overall outcome of one logical request. The two orders serve different contracts.

**Do not assume sharing a base aspect automatically unifies retry semantics.** Contracts must distinguish request count, attempt count, and actual business execution count.

## 18. Sharing advice around async-returning methods

With Java `CompletableFuture<Result>`:

```text
Caller -> advised method -> returns Future
                       -> task completes later
```

If a base aspect uses after-returning at method execution, it may only record **that the method returned a Future**, not **that the logical task succeeded**.

A concrete aspect selecting an async method must decide:

- Emit events when the method returns the Future or when the Future completes?
- Handle exceptional completion?
- Is the correlation ID propagated across the executor?
- On cancellation/timeout, log differently from success/failure?
- Can a completion callback of the aspect itself cause reentrancy or errors that alter the outcome?

A base aspect assuming every method is synchronous will **not automatically be right** when a concrete subclass selects async points. A separate base strategy or an explicit shared contract for the completion boundary may be required.

## 19. Reusing via interfaces, helper classes, and composition

There are at least four levels of reuse:

| Level | Approach | Portability |
| --- | --- | --- |
| Common utility | Helpers to format events, mask data, map errors | Generally usable in plain Java |
| Template interceptor | Abstract Java class preserving before/after/finally order | Usable wherever wrappers/interceptors exist |
| Strategy/composition | Pass matcher, sink, error translator | Few inheritance constraints, easy to test |
| Abstract aspect | Base aspect + abstract pointcut/inherited advice | Depends on supporting AOP language/compiler |

Sometimes the best solution is a **combination**:

- The base aspect handles only pointcut and advice boundaries.
- Business-independent formatting lives in utilities/strategies.
- Concrete aspects decide only scope.
- Security/transaction constraints are enforced at trusted boundaries.

Avoid putting everything into one giant base aspect; it easily becomes a “god aspect” enforcing conflicting policies across multiple business domains.

## 20. Avoiding self-interception when sharing helpers

A shared logging helper can accidentally match a concrete aspect's own pointcut. For example:

```text
ConcreteOrderTrace.before
  -> BaseTrace.logStart
      -> Logger.write
          -> ConcreteOrderTrace.before
              -> ...
```

Options:

1. **Choose narrow pointcuts** targeting operations that genuinely need interception.
2. Exclude helpers, loggers, and sinks by appropriate join-point kind and type.
3. Use lexical exclusion when supported by the tool, while understanding call vs. execution differences.
4. Use dynamic control-flow guards if the helper also needs advice in other contexts.
5. Place short-scoped guards around emission, cleaning up in `finally`.
6. Test that nested business calls still receive advice without overly broad exclusions.

A shared base aspect calling a broad logger can propagate recursion bugs to **all concrete aspects**, making the failure worse than a small duplicate at one point.

## 21. Abstract contracts and substitutability

A base aspect should publish:

- Preconditions for hook implementations.
- Side effects the base will always perform.
- Masking/tracing rules.
- Return/exception guarantees.
- Rules for preserving cause/suppressed exceptions.
- Maximum number of continuation calls.
- Thread-safety and reentrancy requirements.
- Permitted join-point kinds.
- Operations that **must not** be selected because they create cycles or bypass security.

If a concrete aspect overrides a helper and throws a new exception or skips cleanup, it can **invalidate the base contract**.

### 21.1. Do not tighten preconditions silently

For example, a base validator allows any request with a valid ID, but a concrete aspect alters a hook to reject an additional valid request type without updating the public API contract. This can be a breaking behavior change.

### 21.2. Do not weaken postconditions of shared advice

If base logging promises “does not alter target return/exception”, a concrete hook must not discard the original exception and return false success. If behavioral transformation is needed, separate it into **a distinct publicly documented policy**.

### 21.3. Do not use abstract aspects to hide implicit dependencies

A concrete aspect should not have to guess that the base secretly reads a thread-local, uses a service locator, or makes network calls. Shared dependencies must be documented and tested for failure modes.

## 22. Versioning a base aspect: cascading impacts

A change to a base aspect can affect every concrete aspect using it.

Examples:

- Renaming or changing the signature of an abstract pointcut.
- Changing a hook from returning void to returning a value.
- Adding a mandatory abstract hook.
- Changing error translation.
- Adding new advice in the base.
- Changing order among before/after/around.
- Changing default sampling.
- Changing the aspect instantiation model or state ownership.
- Broadening a base pointcut so more join points match.
- Changing the visibility of helpers called by concrete aspects.

### 22.1. Source compatibility differs from behavior compatibility

A concrete aspect may still compile after modifying the base, yet logging might double or public exception types might change. Regression tests must examine **event order**, **target call count**, **returns/throws**, and **state**, not merely compiler pass status.

### 22.2. Weaving configuration is part of the artifact

If consumer runtimes load unwoven classes or activate only some aspects, behavior may differ from build/test. When releasing a shared aspect module, explicitly specify:

- Compatible compiler/weaver versions.
- Java language/bytecode target.
- Expected concrete aspects list.
- Precedence rules.
- Artifact/source weaving scope.
- Module/classloader assumptions.
- Release notes for breaking pointcut changes.

## 23. When not to use an abstract aspect?

Not every small difference calls for inheritance.

**Avoid favoring an abstract aspect when:**

- There is only one concrete aspect and no clear reuse need yet.
- You only want to share a few utility methods.
- The current engine supports only proxies/interceptors and not aspect inheritance.
- Concrete aspects have conflicting error semantics.
- Business groups have different lifecycles or completion boundaries.
- A base pointcut forces all concrete aspects onto the same join-point kind even when inappropriate.
- Policies need frequent runtime changes; strategy may be more flexible.
- The base aspect must contain excessive type checks or branching on concrete aspect names.
- Deep inheritance chains make advice order hard to understand.
- Reuse ties modules tightly to a specific compiler/weaver unintentionally.

**Principle:** abstract what is **semantically stable**, not merely lines of code that happen to look alike.

## 24. Common design patterns

### 24.1. Template Advice

The base provides shared advice; concrete aspects provide selection and a few hooks.

Pros: workflow consistency. Cons: coupling between base and subclasses.

### 24.2. Policy Strategy

Base logic delegates to policy objects:

```text
ReusableInterceptor(
   Matcher,
   EventSink,
   ErrorPolicy,
   SamplingPolicy
)
```

Pros: easy to unit-test and customize. Cons: must manage objects/configuration and interception selection separately.

### 24.3. Role-specific mixin + advice

If the tool supports **inter-type declarations**, you can add roles/state to targets and use advice to update them at join points. This is a **structural crosscutting** problem distinct from abstract aspects; they can be combined but are not identical.

### 24.4. Marker/annotation-driven selection

Concrete aspects or strategies can select operations via annotations/metadata. You must understand:

- Annotation retention and visibility.
- Where annotations are inherited or not inherited.
- Bridge methods and generics.
- Annotations on interfaces vs. implementations.
- Which method runtime proxies/weavers inspect.

Do not assume a marker annotation guarantees every engine will apply advice.

## 25. Layered testing for base and concrete aspects

A good test strategy has three levels.

**Level 1 — Shared logic unit tests:**

- Formatting/masking helpers.
- Error classification.
- Context lifecycle.
- Guard reset after exceptions.
- Idempotency if applicable.

**Level 2 — Concrete scope tests:**

- Pointcut selects expected positive cases.
- Pointcut excludes expected negative cases.
- Does not accidentally match loggers/audit sinks.
- Call vs. execution matches the use case.
- Dynamic conditions work as arguments vary.

**Level 3 — Integration/weaving tests:**

- Base advice actually applies via the concrete aspect.
- Compiler/weaver and runtime setup are correct.
- Multiple concrete aspects matching together are detected.
- Return/error precedence and exception wrapping are correct.
- Direct target/proxy bypasses are verified if wrapping is used.
- Concurrency, nested invocations, and async completion honor the contract.

### 25.1. Testing reused code does not replace scope testing

A base aspect can reach 100% branch coverage in unit tests while a concrete pointcut `execution(* *(..))` matches far too broadly. Scope is **part of correctness**; every concrete aspect needs its own evidence.

### 25.2. Negative tests are especially important

Do not only assert “operation A has logs”. Assert:

- Out-of-scope operations **produce no logs**.
- Loggers/helpers are not processed by the aspect itself.
- Target is not invoked when a security precondition denies access.
- A method with a similar annotation on the wrong type is not selected.
- When multiple aspects match, advice counts match policy.

## 26. Recommended test matrix

| Case | Expectation |
| --- | --- |
| Abstract base aspect without concrete aspect | Do not assume advice is deployed |
| Concrete pointcut selects one method | Only that method receives inherited advice |
| Concrete pointcut excludes another method | That other method does not receive inherited advice |
| Two concrete aspects select same method | Overlap and advice count are detected |
| Shared before advice | Runs at the right phase for selected join points |
| Shared after returning | Observes only normal completions in scope |
| Shared after throwing | Observes exceptions matching type binding |
| Shared around advice | Proceed/short-circuit honors contract |
| Customized concrete hook | Does not break return/error/cleanup guarantees |
| Shared helper throws error | Best-effort vs. fail-closed policy is explicit |
| Reentrant/nested invocation | Per-invocation context remains independent |
| Multi-thread | No mixing of mutable state across requests |
| Retry | Distinguishes logical operation from individual attempts |
| Async Future | Does not confuse returning Future with completion |
| Pointcut overlaps logger | Does not cause infinite self-interception |
| Missing class weaving | Missing configuration detected, not silently passing |
| Incorrect compiler version | Build reports a clear error |
| Precedence changed | Event order and behavior match documentation |
| Base upgrade | Regression tests across all concrete aspects |
| Raw target bypasses proxy | If wrapping mechanism, limits are properly tested |
| Null/invalid args | Preconditions enforced at the right boundary |

### 26.1. An event collector is better than checking stdout alone

In demo articles, stdout helps illustrate ordering. In real tests, collect structured events:

```text
aspectId
joinPointId
invocationId
parentInvocationId
phase
outcome
attemptId
```

then assert exact counts and ordering. This is useful for nested calls and multiple aspects, while avoiding reliance on raw timestamps as proof of a total order in async systems.

## 27. Debugging when inherited advice does not run

Proceed in order:

1. Is any concrete aspect **actually activated**?
2. Does it extend the right abstract base aspect?
3. Has it implemented all abstract pointcuts/methods?
4. Does the concrete pointcut select the right join-point kind?
5. Are the target/caller code within **weaving scope**?
6. If using a proxy, does the caller hold the proxy reference?
7. Are dynamic guards/bindings correct?
8. Is higher-precedence advice short-circuiting lower in the chain?
9. Are helpers or pointcut exclusions filtering out the method by mistake?
10. Are multiple aspects matching and having logs overwritten/filtered?
11. Is the aspect instance created under the right lifecycle?
12. Does the build/deployment load the right binaries/configuration?

Do not fix it simply by changing the pointcut to a broad wildcard. That may make advice run in one test case while causing recursion and unintended interception in production.

## 28. Debugging when advice runs multiple times

Common causes:

- Two concrete aspects inherit the same base and have intersecting scopes.
- One operation is selected at both method call and method execution.
- Around advice retries `proceed` multiple times.
- Nested business methods are all advised.
- A logging helper falls inside the pointcut.
- Callers pass through two layers of proxies/wrappers.
- A test/app activates the same aspect via multiple weaving/configuration mechanisms.
- Observation configuration emits duplicate events even though the target ran once.

To distinguish them, collect:

- Concrete aspect ID.
- Join-point kind and signature.
- Receiver/target identity if permitted.
- Invocation/attempt ID.
- Business execution counter.
- Advice enter/exit counter.
- Event sink acknowledgement (if any).

**More log lines do not always prove business logic ran multiple times.** Likewise, a single business execution can legitimately receive multiple advice activations.

## 29. Common misconceptions

**“An abstract aspect is just a renamed Java interface.”** No. It can contain advice, pointcuts, lifecycles, and dedicated weaving semantics.

**“Simply declaring an abstract aspect makes advice run.”** Not under the standard AspectJ code-style model; a concrete aspect and proper weaving are required.

**“Every AOP engine supports abstract aspects.”** No. Some provide only interceptor chains or decorators.

**“An abstract pointcut is a boolean Java method.”** Not in AspectJ; it is a declaration interpreted by the compiler/weaver to select join points.

**“Inheriting shared code guarantees each operation is advised only once.”** False if multiple concrete aspects match or multiple wrappers are nested.

**“A concrete aspect can always extend any concrete aspect.”** Not in the specified AspectJ code-style model; aspect-to-aspect extension requires an abstract parent.

**“A shared helper method is thread-safe because it lives in the base.”** No. Mutable state and lifecycle determine thread safety.

**“A field in an abstract base aspect is always a shared singleton.”** Cannot be assumed; depends on the instantiation model and static vs. instance fields.

**“Higher subaspect precedence means all after advice runs first.”** No; nesting and advice kinds govern entry/exit order.

**“One concrete pointcut using call and another using execution have the same coverage.”** No; those are two different join-point kinds.

**“An advice returning success after a Future is created means the async task succeeded.”** False; method-return differs from task completion.

**“Reuse means putting every policy into one base aspect.”** No. A base with too much behavior creates high coupling and is hard to test.

**“Using a Java abstract wrapper class creates a real abstract aspect.”** No: a Java wrapper requires references to go through it and does not weave join points automatically.

**“Changing a base hook signature does not affect consumers if the business API stays unchanged.”** False; concrete aspects may fail to compile or change behavior.

**“No logs means business logic did not run.”** False when unmatched, bypassed, short-circuited, or the logger fails.

**“A shared logging aspect suffices as a security boundary.”** No if callers have bypass paths or policies can be disabled; invariants must be enforced at trusted boundaries.

## 30. Practice exercises

### Exercise 1 — Separating shared and specific parts

Order and Payment both need start/end logging, but select methods via different expressions. Which parts belong in the base, and which in concrete aspects?

**Hint:** The base contains shared advice/hooks; concrete aspects define domain-specific pointcuts, plus domain-specific policies only if genuinely needed.

### Exercise 2 — Abstract pointcut

A base aspect has `abstract pointcut selected()` with no concrete aspect yet. Can you claim all business methods are already advised?

**Hint:** No. A concrete implementation, build/weaving, and proper pointcut matching are required.

### Exercise 3 — Aspect inheritance

In code-style AspectJ, a concrete aspect wants to extend another concrete aspect. What must be checked?

**Hint:** Per documentation, an aspect may extend an **abstract aspect**, not use a concrete aspect as a normal superaspect; refactor shared logic into an abstract base or use composition.

### Exercise 4 — Overlapping selection points

Two concrete aspects inherit the same base, and both select `execution(* Order.submit(..))`. Could one or multiple before events occur?

**Hint:** Multiple advice activations can occur, one per concrete aspect application. Check precedence and exact counts.

### Exercise 5 — State in a singleton aspect

The base holds `long startedAt`; an advised outer method calls an advised inner method. Why can the outer duration be wrong?

**Hint:** The inner call overwrites the outer state. Use a per-invocation local frame or an appropriate context.

### Exercise 6 — Error isolation policy

Base audit preserves the original exception; a concrete hook throws a sink error without preserving `cause`. Does it still uphold the base contract?

**Hint:** No, if transparent error propagation was promised. Isolate auxiliary failures or explicitly publish the failure policy change.

### Exercise 7 — Async

A concrete aspect selects a method returning `CompletableFuture`, and inherited after-returning advice logs “success” as soon as the method returns. Is this accurate?

**Hint:** Only if “success” means **returning the Future normally**. If task success is desired, completion must be observed separately.

### Exercise 8 — No abstract aspects in the current tool

You have interface proxies and a Java abstract base interceptor; can you achieve reuse?

**Hint:** You can reuse the design logic, but do not call it a language-level abstract aspect or assume every method is woven.

### Exercise 9 — Overly broad pointcut override

A concrete aspect defines a pointcut covering all `execution(* *(..))`, and inherited logging advice calls a matched logger. What is the risk?

**Hint:** Self-interception/recursion, overhead, and unintended interception; appropriate scope and exclusions are required.

### Exercise 10 — Releasing a base aspect

A base update adds after-throwing advice. The business API does not change. Are regression tests needed?

**Hint:** Yes. Exception propagation, event counts, performance, and behavior across all concrete aspects can change.

## 31. Design and implementation checklist

- [ ] At least two use cases genuinely share logic and contracts.
- [ ] Shared behavior is separated from meaningful variation.
- [ ] Confirmed whether the engine supports abstract aspects or needs an equivalent pattern.
- [ ] Abstract pointcuts have clear names and contracts.
- [ ] Concrete aspects implement accurate join-point kinds and scopes.
- [ ] Exclusions prevent logger/metric/audit sink recursion.
- [ ] No unintended application-wide wildcards are used.
- [ ] Parameter bindings and dynamic conditions are verified.
- [ ] Visibility/access rules of the aspect language are verified.
- [ ] Lifecycle/instantiation models of base and concrete aspects are understood.
- [ ] No mutable singleton fields are used for per-invocation state.
- [ ] Hooks preserve return/exception/cleanup contracts.
- [ ] Concrete aspects do not unintentionally break public API pre/postconditions.
- [ ] Direct call/proxy bypass is distinguished from weaving coverage.
- [ ] Precedence policy exists when multiple aspects match.
- [ ] Overlap between concrete selections is tested.
- [ ] Before, normal return, throwing, finally, and short-circuit paths are tested.
- [ ] Nested/reentrant operations and post-error cleanup are tested.
- [ ] Retries, target execution counts, and side effects are tested.
- [ ] Async completion is tested if concrete scopes include Futures/tasks.
- [ ] Concurrency is tested if aspects hold state.
- [ ] Error taxonomy and cause/suppressed rules exist if auxiliary code throws.
- [ ] Unit tests exist for shared helpers/strategies.
- [ ] Compile/weave integration tests exist for concrete aspects.
- [ ] Source/binary/deployment compatibility tests run when upgrading the base.
- [ ] Dependencies and behaviors are not all dumped into a “god aspect”.
- [ ] Configuration, target operations, and known limitations are published to consumers.
- [ ] Release notes accompany scope/hook/precedence changes.
- [ ] Do not rely on class names or source order instead of explicit precedence configuration.
- [ ] Compiler/runtime versions are checked against tool documentation.

## 32. References and applicability boundaries

The following resources are semantic sources for **AspectJ as an AOP example with abstract aspects**. They do **not** turn AspectJ syntax or limitations into a universal standard across all engines:

- [Eclipse AspectJ Programming Guide — Aspects](https://eclipse.dev/aspectj/doc/released/progguide/semantics-aspects.html): aspect extension, abstract parents, instantiation lifecycle.
- [Eclipse AspectJ Programming Guide — Static crosscutting](https://eclipse.dev/aspectj/doc/released/progguide/semantics-declare.html): sample abstract aspects, abstract pointcuts, and concrete aspect precedence.
- [Eclipse AspectJ Programming Guide — Advice](https://eclipse.dev/aspectj/doc/released/progguide/semantics-advice.html): before, after, around, exception handling, and precedence.
- [Eclipse AspectJ Development Guide — Concrete Aspects](https://eclipse.dev/aspectj/doc/latest/devguide/ltw.html): one way of turning an abstract pointcut into a concrete aspect via deployment configuration, along with its specific limitations.
- [Java SE 17 — Language Specification](https://docs.oracle.com/javase/specs/jls/se17/html/index.html): abstract classes, inheritance, method overriding, and exception semantics used in the plain Java example.

For production deployment, consult documentation for your **exact compiler/weaver and runtime versions**, and verify with builds and tests in a deployment-like environment.

## 33. Conclusion

**An abstract aspect is a way to reuse cross-cutting behavior when an AOP model supports aspect-level inheritance/abstraction.** The base aspect holds stable advice and helpers; concrete aspects define domain-appropriate pointcuts and hooks. The goal is to avoid duplication without mixing scopes that have different contracts.

Three things must stay clear:

1. **Reusing behavior** does not mean **all concrete aspects select the same join points**.
2. **One base advice** does not mean **each join point is advised only once** when multiple concrete aspects match.
3. **An abstract aspect in an AOP language** differs from a **Java abstract class/interceptor wrapper**: application mechanism, lifecycle, and weaving boundaries differ.

A sound design states **scope, lifecycle, precedence, extension contracts, and error semantics**; uses positive/negative tests per concrete aspect plus integration tests when multiple aspects coexist. If an engine does not support abstract aspects, use **composition, strategy, or template interceptors** while staying honest about actual interception capabilities.
