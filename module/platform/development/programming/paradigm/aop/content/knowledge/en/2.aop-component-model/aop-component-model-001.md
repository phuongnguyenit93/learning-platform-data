# An Aspect Is the Unit That Encapsulates a Cross-Cutting Concern

In aspect-oriented programming (*Aspect-Oriented Programming*, AOP), an **aspect** is the unit that modularizes a **cross-cutting concern**: a policy or behavior that needs to take effect consistently across multiple places in a program. Instead of scattering the same piece of code across business classes, an aspect groups **the behavior to execute** and **the rules determining where to apply it** into a single unit with a name and a responsibility that can be reviewed and tested.

For example, `CheckoutService`, `ReportService`, and `MessageService` perform different business operations, yet all of them need to record execution time. If each method records timing itself, technical logic becomes scattered. We can create an `ExecutionTiming` aspect to state the timing rule at selected boundaries. The three business classes remain focused on their own purposes.

**Core point:** An aspect is not merely "a function that runs before/after." An aspect expresses a *cross-cutting policy* together with how that policy attaches to the program. AOP in general is a model for designing and composing these units; the syntax for defining an aspect, the set of join points, and the execution technique depend on the specific AOP system.

## 1. Why Do We Need a Separate Encapsulation Unit?

Regular modules are usually organized around vertical responsibilities, such as "order processing," "user management," or "report generation." Some requirements cut across many vertical responsibilities: logging, tracing, auditing (*audit*), performance measurement, access control, or resource context management.

Two common phenomena occur when handling these directly at each location:

- **Scattering:** A common rule appears across many methods or classes. When the rule changes, multiple places must be edited.
- **Tangling:** A single method both carries out business logic and contains many technical handling snippets that do not directly describe the business domain.

An illustrative example of the idea, **not a standalone Java program**:

```java
// BEFORE: three places have the same technical handling pattern.
void createOrder() {
    audit("createOrder: begin");
    createOrderCore();
    audit("createOrder: done");
}

void cancelOrder() {
    audit("cancelOrder: begin");
    cancelOrderCore();
    audit("cancelOrder: done");
}

void submitReport() {
    audit("submitReport: begin");
    submitReportCore();
    audit("submitReport: done");
}
```

This snippet also lacks exception handling, meaning the "done" record does not appear when the operation fails. If error branches and context information are added in every method, duplicated code balloons and easily diverges across places.

With AOP, we aim for:

```text
Business modules             Aspect module
------------------          ----------------------------
Order operations             Audit aspect
Report operations    <----   - Select operations to audit
Message operations           - Before: record start
                             - Success: record result
                             - Error: record failure

        The AOP mechanism combines both sides at selected execution points.
```

This is a separation of **ownership of responsibility**: business logic decides *what work to do*; the aspect manages a policy for *at which boundaries and in what way it applies*. This separation is meaningful when it clarifies responsibilities, not merely to save a few lines of code.

## 2. Components Encapsulated in an Aspect

An aspect model typically connects the following concepts:

| Component | Role in the aspect | Question to answer |
| --- | --- | --- |
| **Concern** | The single purpose of the module | Which cross-cutting problem is the aspect solving? |
| **Join point** | An execution point that *can* be affected, according to the AOP model in use | Which execution points are supported by the system? |
| **Pointcut** | A rule that selects a set of join points | Which exact operations fall within the scope of application? |
| **Advice** | Additional behavior at selected join points | What needs to be done before, after, on error, or around? |
| **Context** | Information permitted to be observed/passed into advice | Which method, arguments, result, or context can be read? |
| **Ordering/precedence** | Combination rules when multiple aspects match the same point | Which aspect wraps outside, and which sits inside? |
| **Lifecycle/state** | How it exists and manages state, if any | Is state shared or per object/per invocation? |

**Not every tool requires declaring all of the above in the same file or class.** Some tools express pointcuts and advice with specialized declarations, some represent aspects via configuration and interceptors, and some weave into bytecode. The concept "an aspect is a unit of encapsulation" describes a **boundary of responsibility**, not a mandate for a single syntactic form.

### 2.1. How an Aspect Differs from Join Point, Pointcut, and Advice

Consider the requirement "record an audit for every execution of a data publication operation":

- **Join point:** a specific execution of the `publish(...)` method.
- **Pointcut:** the criterion selecting `publish(...)` executions within the publication scope.
- **Advice:** the code recording the audit before the operation, and recording success or failure after the operation.
- **Aspect:** the `PublicationAudit` unit packaging the selection rule and the audit behavior.

If you only write an advice while scattering selection criteria across unrelated places, responsibility has not truly been modularized well. Conversely, one aspect can contain **multiple related advice/pointcut definitions for the same concern**, such as audit on start, audit on success, and audit on failure.

### 2.2. Cohesion: An Aspect Should Have One Reason to Change

An `AuditTrail` aspect may contain rules for recording audit events across several operation types if they share the same policy. However, lumping audit, cache, authorization, retry, and exception translation together into `CommonAspect` gives that unit many reasons to change, making it very difficult to test and maintain.

A useful design rule: **group by a single coherent cross-cutting goal**. Neither "one aspect per method" nor "all technical tasks into one giant aspect." If two concerns have different applicability rules, reliability requirements, or change lifecycles, they should usually have separate modules.

## 3. Aspects and Behavioral Contracts

Even though an aspect lives outside business code, it can still affect the observable outcome of a program. Therefore, an aspect needs a clear **behavioral contract**.

### 3.1. Scope of Intervention

Being able to write a pointcut that "selects every method" does not mean that is the right choice. A controllable scope usually answers:

1. Which operations **must** match?
2. Which operations **must not** match?
3. Do calls through an interface, direct calls on a target, and internal calls go through the interception mechanism?
4. When renaming, overloading, moving classes, or adding methods, does the matched set change unintentionally?

This is part of the aspect contract, because **undermatching** leaves gaps in the policy, while **overmatching** applies the policy in the wrong places.

### 3.2. Level of Impact

Not every advice "merely observes":

- **Observation:** recording logs/metrics/tracing, striving not to change return values or exceptions.
- **Guard:** checking before allowing an operation to proceed; may block the operation.
- **Transformation:** modifying arguments, results, or exceptions if the mechanism allows.
- **Execution control:** around advice can decide when to proceed, whether to proceed at all, or even invoke again.

The greater the degree of intervention, the higher the requirements for documentation, testing, and ordering. "Using AOP" by itself does not guarantee that advice preserves the semantics of the target method.

### 3.3. Arguments, Results, and Exceptions

What data an aspect is allowed to observe or transform depends on the API and weaving mechanism. The design must answer: does it need to read arguments; may the result be replaced; must exceptions be propagated intact; and should a failure to write an audit cause the business operation to fail?

For example, a proper timing aspect usually uses a `try/finally` structure around the forwarding point so it still records when the target throws an error. An aspect that only uses "after returning" will not observe invocations that terminate with an exception. An audit aspect may need to distinguish those two cases clearly.

## 4. Going from Aspect Definition to Running Behavior

Conceptually, the application process consists of four steps:

1. **Declare a concern** and the advice representing the shared behavior.
2. **Define a pointcut** to indicate the set of join points the aspect is allowed to affect.
3. **Weave** the aspect with target code using a mechanism supported by the tool.
4. **Execute**: when the program passes through a matching join point, the aspect's advice runs according to the corresponding semantics and ordering.

```text
                +-----------------------+
                | Aspect: AuditTrail    |
                | concern = audit       |
                | pointcut = publish(*) |
                | advice = around       |
                +-----------+-----------+
                            |
                     combine / weaving
                            |
Caller -----> [selected publish point] -----> Target.publish()
                            |
               audit attempt / result / error
```

The diagram only illustrates the *idea*; it does not define a standard pointcut syntax. The combination point can be implemented via proxy, interceptor, or bytecode transformation at compile time or class-load time. **Do not assume a proxy exists in every AOP technique.**

An important distinction is that **method call** and **method execution** can be two different kinds of join points. A tool that only supports interception at a proxy typically observes calls that actually pass through the proxy; a bytecode-level weaving tool may recognize additional execution points, depending on its capabilities.

## 5. Java 17+ Example: Two Aspects as Two Independent Modules

The example below uses Java SE to build a small AOP mechanism on `java.lang.reflect.Proxy`. Each aspect **self-contains a `matches` pointcut and an `around` advice**. The shared advice-chaining mechanism resides in a mediating function, not in business logic. This is a runnable learning example, **not a full AOP implementation**.

Save the entire code to **`AspectModuleDemo.java`**:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.List;

public class AspectModuleDemo {
    // Represents the next operation inside the advice chain.
    @FunctionalInterface
    interface Proceed {
        Object call() throws Throwable;
    }

    // Each aspect module owns both where it applies and its behavior.
    interface AspectRule {
        boolean matches(Method method);

        Object around(Method method, Object[] args, Proceed next)
                throws Throwable;
    }

    static final class TraceAspect implements AspectRule {
        @Override
        public boolean matches(Method method) {
            return method.getDeclaringClass() != Object.class;
        }

        @Override
        public Object around(Method method, Object[] args, Proceed next)
                throws Throwable {
            System.out.println("[trace:begin] " + method.getName());
            try {
                Object result = next.call();
                System.out.println("[trace:ok] " + method.getName());
                return result;
            } catch (Throwable error) {
                System.out.println("[trace:failed] " + method.getName());
                throw error;
            } finally {
                System.out.println("[trace:end] " + method.getName());
            }
        }
    }

    static final class PublicationAuditAspect implements AspectRule {
        @Override
        public boolean matches(Method method) {
            return method.getName().equals("publish")
                    && method.getParameterCount() == 1;
        }

        @Override
        public Object around(Method method, Object[] args, Proceed next)
                throws Throwable {
            System.out.println("[audit:attempt] " + method.getName());
            try {
                Object result = next.call();
                System.out.println("[audit:ok] " + method.getName());
                return result;
            } catch (Throwable error) {
                System.out.println("[audit:failed] " + method.getName());
                throw error;
            }
        }
    }

    public interface PublicationService {
        String publish(String id);
        String status();
    }

    public static final class PublicationServiceImpl
            implements PublicationService {
        @Override
        public String publish(String id) {
            if ("bad".equals(id)) {
                throw new IllegalArgumentException("id bị từ chối");
            }
            return "published:" + id;
        }

        @Override
        public String status() {
            return "READY";
        }
    }

    static Object invokeTarget(Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static PublicationService weave(
            PublicationService target, List<AspectRule> aspects) {
        return (PublicationService) Proxy.newProxyInstance(
                PublicationService.class.getClassLoader(),
                new Class<?>[]{PublicationService.class},
                (proxy, method, args) -> {
                    Proceed chain = () -> invokeTarget(method, target, args);

                    // The first aspect in the list is the outermost layer.
                    for (int i = aspects.size() - 1; i >= 0; i--) {
                        AspectRule aspect = aspects.get(i);
                        if (aspect.matches(method)) {
                            Proceed next = chain;
                            chain = () -> aspect.around(method, args, next);
                        }
                    }

                    return chain.call();
                });
    }

    public static void main(String[] args) {
        PublicationService target = new PublicationServiceImpl();
        PublicationService service = weave(
                target,
                List.of(new TraceAspect(), new PublicationAuditAspect()));

        System.out.println(service.publish("P-7"));
        System.out.println(service.status());

        try {
            service.publish("bad");
        } catch (IllegalArgumentException error) {
            System.out.println("caller:" + error.getMessage());
        }
    }
}
```

Compile and run in the directory containing the file, saved with UTF-8 encoding:

```bash
javac -encoding UTF-8 AspectModuleDemo.java
java AspectModuleDemo
```

Expected output:

```text
[trace:begin] publish
[audit:attempt] publish
[audit:ok] publish
[trace:ok] publish
[trace:end] publish
published:P-7
[trace:begin] status
[trace:ok] status
[trace:end] status
READY
[trace:begin] publish
[audit:attempt] publish
[audit:failed] publish
[trace:failed] publish
[trace:end] publish
caller:id bị từ chối
```

### 5.1. What Do the Aspects Encapsulate in the Example?

**`TraceAspect`** is a module for the "execution flow tracing" concern:

- `matches` selects methods declared by the business interface, excluding methods declared directly on `Object`.
- `around` prints start, success/failure, and end markers.
- `try/catch/finally` ensures the end line is printed even if the operation throws an exception.

**`PublicationAuditAspect`** is another module for the "publication operation audit" concern:

- `matches` selects methods named `publish` with exactly one parameter within the demo proxy scope.
- `around` records the publication attempt and the outcome of the call.
- `status()` does not match the pointcut so it is not audited, yet it is still traced.

**`PublicationServiceImpl`** is the target: it contains only the real operation. It does not need to call `TraceAspect` or `PublicationAuditAspect`. The independence of the target from aspect classes is an example of *reducing tangling*, but the caller must invoke through `service` (the proxy) for advice to run.

**`weave(...)`** is the chaining mechanism for the example. It is separated from the two concerns so adding a new aspect does not require modifying `PublicationServiceImpl`. The function name "weave" here only refers to runtime advice chaining via a proxy; it does not perform compile-time or bytecode weaving.

### 5.2. Why Is the Log Order Like That?

The aspect list places `TraceAspect` before `PublicationAuditAspect`. The loop builds from the end backward, so trace becomes the **outer layer** and audit is the inner layer:

```text
Trace.before
    Audit.before
        Target.publish()
    Audit.after-success-or-error
Trace.after-success-or-error
Trace.finally
```

When `publish("bad")` throws `IllegalArgumentException`, `Method.invoke` temporarily wraps the exception in `InvocationTargetException`. `invokeTarget` unwraps it so both aspects see and rethrow the original error. The "ok" branch does not run when an error occurs.

### 5.3. Intentional Limitations

This is an interception mechanism via an interface proxy, therefore:

- Calling `target.publish(...)` directly will **not** trigger the two aspects.
- Internal calls from the target via `this` do not route back through the proxy.
- The pointcut checks method name and parameter count for ease of learning; in large systems, those two conditions can accidentally match overloads or become brittle during refactoring.
- There is no dedicated support for field access, constructors, compile-time weaving, or a general pointcut language.
- Printing audit info to stdout is for illustration only; real auditing needs its own security, storage, and reliability policies.

Therefore, the **modeling value** of the example lies in `AspectRule`: a single unit owning both the applicability criteria and the cross-cutting behavior. The proxy technique is just one way to realize that model.

## 6. How Does an Aspect Differ from Utility Classes, Decorators, and Interceptors?

Different techniques can handle shared code, yet they express responsibility differently.

| Organization style | What is encapsulated? | How is it applied? |
| --- | --- | --- |
| **Utility/function** | A reusable operation | Call sites explicitly call the function. |
| **Decorator** | Behavior wrapping a wrapped object/interface | Objects are constructed or configured via wrappers. |
| **Interceptor/middleware** | Processing behavior at a pipeline or call boundary | Applied at a defined pipeline/hook. |
| **Aspect** | A concern along with point-selection rules and advice | Combined at join points permitted by the AOP model. |

An interceptor can serve as the *execution mechanism* for an aspect, but not every interceptor is a full aspect. A decorator can be a great fit when you only need to wrap a specific object or interface and want to keep all wiring explicit.

**When does an aspect provide greater benefit?** When a rule spans many separate components and the set of application sites needs to be expressed as part of the policy. If there is only a single call site, an explicit function or decorator can be easier to maintain.

Nor does an aspect **replace OOP encapsulation**. Business classes still maintain domain invariants and domain behavior; aspects encapsulate cross-cutting policies at appropriate boundaries.

## 7. Designing Aspect Boundaries: Selecting the Right Set of Execution Points

An aspect is well encapsulated only when **the pointcut selects the exact operations belonging to the same cross-cutting concern**. For instance, `PublicationAuditAspect` must audit real publication actions, not every helper that happens to be named `publish`.

| Selection approach | Advantage for aspect responsibility | Risks to verify |
| --- | --- | --- |
| Name/signature | Easy to identify on the code interface | Renaming, overloading, or changing signatures can undermatch/overmatch |
| Annotation/metadata | Clearly expresses "operation requiring audit" | Must read the right interface/implementation, retention, and lookup; markers do not trigger advice by themselves |
| Package/type | Ties the concern to architectural boundaries | Adding/moving helpers, callbacks, or classes changes the matched set |
| Dynamic conditions | Selects by arguments, receiver, or context | Incurs overhead, varies by flow/data; does not automatically guard every entry path |

If a Java matcher uses reflection at runtime, the annotation must have appropriate retention (such as `RetentionPolicy.RUNTIME`) and be looked up on the right method. A bytecode weaver may use a different metadata mechanism.

Test both **positive** (must select) and **negative** (must not select) cases. When bounding a pointcut, favor the concern's contract over a wildcard that merely makes current cases pass. How to read the four cases:

```text
                         Selected by pointcut?
Needs policy + Selected      → CORRECT
Needs policy + Not selected  → POLICY GAP
Not needed + Selected        → MISAPPLIED
Not needed + Not selected    → CORRECT
```

## 8. Aspects Working Together: Composition and Precedence

When multiple aspects select the same join point, the program has a **composite behavior chain**. This chain is not necessarily commutative: changing the order can change the observable outcome.

For example, suppose there are two aspects: `Authorization` (permission check) and `Audit` (operation logging). If audit sits outside authorization, it can observe denied requests as well. If audit sits inside authorization, a request blocked on the outside may not be audited. There is no single always-correct order for every application; the system contract must decide.

Two important consequences:

1. **Advice does not just run sequentially end-to-end:** with around advice, behaviors nest like wrappers; the completion phase runs in reverse order of entry.
2. **Precedence is an architectural decision:** when aspects intersect, ordering must be specified using the tool's supported mechanism rather than relying on arbitrary ordering assumptions.

A composition diagram:

```text
             Caller
               |
        Security around
               |
          Audit around
               |
           Target work
               |
        exits through Audit
               |
       exits through Security
               |
             Caller
```

Swapping `Security` and `Audit` into reverse order can change the logging policy for blocked requests. If an advice intentionally **does not proceed**, inner advice and the target may not run. If it proceeds twice, the target may run twice. This is especially risky for payments, event publishing, data writes, and non-idempotent operations.

### 8.1. Dependencies Between Aspects

Two aspects needing to coordinate does not mean they should be merged into one aspect. You can keep each concern separate while describing a contract: for instance, "trace context is created before audit writes an event" or "authorization check must occur before updating data."

When aspects have a required ordering, there should be **a single place managing precedence** and tests protecting that order. Circular dependencies like "A must precede B, B must precede C, C must precede A" indicate the design cannot be ordered into a consistent chain.

### 8.2. Do Not Swallow Errors Unintentionally

A typical observation aspect should rethrow exceptions after recording them. If an aspect alters or swallows an error, the caller may receive a "success" result even though the target operation failed. Only perform such modifications if it is an explicit, well-scoped, and tested policy.

## 9. Aspect State and Lifecycle

An aspect may be **stateless per invocation**, or hold state per target, per context, or per aspect object. The specific lifecycle model varies by AOP technique. Do not assume each call creates a fresh aspect instance.

### 9.1. Stateless Is Usually Easier to Control

A logging aspect that only uses data from the call and a thread-safe shared logger is generally simpler than an aspect holding "current username" in an instance field. If one instance is shared across multiple threads, mutable fields can overwrite each other.

Dangerous design example:

```java
// Pseudocode illustrating an anti-pattern: this field can be overwritten by multiple threads.
class UnsafeAuditState {
    String currentRequestId;
}
```

If the same instance is shared, and request A writes its ID and then request B writes its ID before A finishes, A's log record may carry B's ID by mistake.

### 9.2. Per-Invocation State and Context Propagation

Temporary data such as start timestamps should prefer local variables in the advice, because each invocation has its own context. When context needs to span multiple calls or asynchronous execution, explicit context propagation or a proven context mechanism must be designed. Do not assume data bound to one thread automatically follows the work across thread, executor, or callback boundaries.

### 9.3. Reentrancy and Recursion

A logging aspect may call into a logging component; if that component also matches the aspect's own pointcut, the system risks infinite self-recursion. Prevention methods include narrowing the pointcut, excluding advice infrastructure, or placing accurately scoped guards. A shared global guard easily drops independent concurrent invocations.

## 10. Static and Dynamic Cross-Cutting

Aspects modularize **dynamic** effects such as running advice around methods. Some AOP models also support **static** effects, such as declaring additional members, interfaces, or structural relationships on a type (*inter-type declaration/introduction*).

This is an advanced capability and **not universal**. Tools that only use proxies at interface boundaries typically cannot arbitrarily add fields or methods to a compiled class. Therefore, when evaluating an aspect module, distinguish:

- **Behavioral cross-cutting:** adding logic at selected execution moments.
- **Structural cross-cutting:** adding to or altering program type structure, when supported by the model and mechanism.

Both aim to encapsulate a concern, yet their impact scope and compatibility risks differ. Structural changes demand special attention to public APIs, compilation, reflection, and consumers of that type.

## 11. How Does Weaving Affect Encapsulation?

An aspect module describes intent; **the weaving/interception mechanism** determines where that intent actually affects the running program.

| Mechanism | Main characteristic | What to verify |
| --- | --- | --- |
| **Compile-time weaving** | Advice is combined during compilation | Has the artifact been woven with the right configuration? |
| **Post-compile weaving** | Compiled bytecode is transformed in a separate step | Does it affect builds, debugging, and bytecode compatibility? |
| **Load-time weaving** | Combined when classes are loaded | Do the class loader and load order ensure the mechanism applies? |
| **Runtime proxy** | Calls route through an intermediary object | Are there direct or internal call paths that bypass the proxy? |

An `AuditAspect` definition can look very clean, yet if some call paths bypass the AOP mechanism, auditing is not actually enforced everywhere expected. Modularization on paper only delivers value when **the boundary of impact is verified by actual runtime behavior**.

A safe principle: do not choose AOP as the sole security control layer if access paths that bypass advice still exist; core business invariants and security boundaries must be protected where coverage is guaranteed.

## 12. Quantifying Benefits and Costs

Benefits of a well-designed aspect:

- **Centralized policy:** changing audit/metric format or applicability rules in fewer places.
- **Increased cohesion:** business code focuses on business logic; the aspect focuses on the shared concern.
- **Reusability:** the same aspect can apply to a well-defined set of join points.
- **Consistency:** reduces the risk of each class handling exceptions, timing, or context differently.
- **Module-level testing:** advice logic, pointcuts, and composition with targets can be tested separately.

Costs to account for accurately:

- **Behavior invisible at the call site:** reading a method alone may not reveal all controls executing around it.
- **Fragile pointcuts:** code edits can unintentionally alter the matched set.
- **Precedence complexity:** multiple intersecting aspects increase combinations and interaction possibilities.
- **Overhead:** extra intermediary calls, reflection, pointcut checks, metric/log creation, or injected bytecode.
- **Harder debugging:** stack traces and breakpoints may pass through code layers not directly called by business logic.

Performance must be measured on real execution paths, especially at high-frequency join points. Do not claim a fixed overhead percentage for all tools; cost depends on implementation mechanism, pointcut, advice, and workload.

## 13. Separating Responsibilities Along Architectural Boundaries

An understandable conceptual layout:

```text
business/
  PublicationService       (business contract)
  PublicationServiceImpl   (execution logic)

crosscutting/
  TraceAspect              (application points + trace behavior)
  PublicationAuditAspect   (application points + audit behavior)

composition/
  AspectConfiguration      (activation, ordering, and application mechanism)
```

This is a **suggested organizational layout**, not a mandatory folder structure. Its meaning:

- Business code does not directly depend on aspect classes.
- Each aspect has a purpose-expressing name and a single reason to change.
- The composition layer determines which aspects are active and in what order.
- Important configurations live where they can be found and audited.

Do not turn an aspect module into a "black box" containing critical domain decisions. For example, "refunds are only allowed when the order status permits" is a business invariant; it must live in the domain model and be protected directly. An aspect may add logging/auditing around the refund operation, but should not be the only place hiding core state rules.

## 14. Testing an Aspect as an Independent Module and When Composed

AOP testing must prove **both the point-selection policy** and **advice behavior**.

| Case | Required verification |
| --- | --- |
| Join point matches pointcut | Advice runs the right number of times and in the right relative position. |
| Join point does not match | Advice does not run; business logic still works as expected. |
| Target returns normally | Return value and success-after branch are accurate. |
| Target throws an exception | Error/finally branch is accurate; original exception is preserved if required by contract. |
| Two aspects match together | Entry/exit order matches defined precedence. |
| Direct and internal calls | Verify exact limits of the interception mechanism. |
| Concurrent tasks | No context/state leaks or overwrites across invocations. |
| Pointcut after refactoring | No undermatching or overmatching introduced. |

For the Java example in section 5, we can start with four assertions:

1. `service.publish("P-7")` writes trace and audit, returning `published:P-7`.
2. `service.status()` writes only trace, returning `READY`.
3. `service.publish("bad")` runs the failure branch of both aspects, and the caller receives `IllegalArgumentException`.
4. `target.publish("P-7")` produces no logs from either aspect because it does not pass through the proxy.

The fourth test carries great value: it prevents confusing "the aspect has been defined" with "every call path to the target is covered."

In addition to unit tests for each aspect, there should be **integration tests** for the actual weaving configuration and **regression tests** on representative join points. A unit test of `matches` is not enough to prove that real classes have been transformed or that callers are using the proxy.

## 15. Common Design Mistakes

### "An aspect is just a place to gather utility functions"

If a concern has no join-point application rule and every site still must call a utility explicitly, it may just be a utility module. There is nothing wrong with that; name the concept accurately to design the right mechanism.

### "One aspect handles all technical concerns"

Lumping audit, cache, authorization, exception mapping, retry, and metrics into one aspect creates tight coupling and makes precedence testing hard. Define cohesion by concern, splitting when responsibilities change independently.

### "Having a pointcut means complete coverage"

Actual scope also depends on join-point capabilities and call paths through the AOP mechanism. With proxies, direct target calls or internal calls can bypass advice; with bytecode weaving, you must verify that the build/load step actually applied.

### "Advice only adds logs so it cannot affect business logic"

Synchronous logging can add latency; logging failures can fail the call if unhandled; printing full arguments can leak sensitive data. Even observation aspects need a failure contract and a data policy.

### "Around advice can retry any operation"

Calling `proceed` multiple times can create duplicate side effects. Retry only when there is a clear policy on idempotency, timeouts, ordering, and exception conditions.

### "Aspects are always stateless"

Some models carry state per aspect instance, per target, or per context. When sharing mutable state across multiple threads, race conditions, lifecycle, leaks, and reentrancy must be controlled.

### "More aspects always means cleaner code"

Splitting too finely can obscure the final behavior chain, increase precedence rules, and complicate debugging. The goal is modules with clear responsibilities, not maximizing aspect count.

## 16. Reinforcement Exercises

Starting from `AspectModuleDemo.java`:

1. Add a `health()` method to the interface and implementation, run it through the proxy, and explain why `TraceAspect` matches while `PublicationAuditAspect` does not.
2. Swap the order of the two elements in `List.of(...)`, re-run `publish("P-7")`, and observe how the outer/inner log order changes.
3. Add an overloaded method `publish(int version)` and analyze why the current pointcut might match it by mistake. Fix `matches` to check the required parameter type.
4. Try calling `target.publish("P-7")` directly after calling through `service`. Why does the direct call produce no trace/audit records?
5. Move the logic that intentionally omits calling `next.call()` into a separate aspect. Describe the risks if this aspect is used on methods with side effects.
6. Sketch two independent aspects `ExecutionTiming` and `PublicationAudit`. Specify the applicability conditions, recorded data, error handling, and desired order in a concrete scenario.

**Quick self-check:** How does an aspect differ from advice? Why is a pointcut an important part of module boundaries? Can one aspect contain multiple advice definitions? What does the order of two around advice affect? With a proxy, why are direct calls to the target not intercepted? When is a simple wrapper more appropriate than an aspect?

## Conclusion

**An aspect is the unit encapsulating a cross-cutting concern**, with a coherent goal, selection criteria for application points, and corresponding behavior. Its design value lies in clarifying *who owns a shared policy*, *where the policy takes effect*, and *what it changes in the execution flow*. For an aspect to be genuinely useful, preserve cohesion, bound pointcuts precisely, declare impact on results/exceptions, define precedence, and test the weaving mechanism on real call paths.