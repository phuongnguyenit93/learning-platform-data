# Comparing AOP with Shared Functions, Collaborating Objects, and Component-Based Design

## 1. The Design Problem: One Concern Appearing in Many Places

In a system, business code answers **what the program does**: create orders, calculate prices, record payments, update state. Alongside it sit concerns such as logging, timing, auditing, access control, or standardizing error handling. When the same rule appears across multiple execution paths, we call it a **cross-cutting concern**.

Suppose there are three operations: creating an order, canceling an order, and looking up an order. All three need to record start/end timestamps, yet each operation retains its own business rules. There are at least four ways to organize this:

1. Call a **shared function** at the places requiring recording.
2. Have the business object work with a **collaborating object** responsible for recording.
3. Compose **components** performing business logic and outer wrappers in an explicit order.
4. Declare **AOP** rules selecting appropriate execution points and attaching recording behavior there.

All four approaches can eliminate duplicating the *body* of the logging function. The main differences lie in **who decides when the behavior executes, where the dependency is expressed, and how control flow can be verified**.

Two symptoms to distinguish:

- **Scattering:** the same rule appears scattered across many classes or methods; changing the rule requires touching many places.
- **Tangling:** a single method mixes multiple responsibilities, making business logic harder to read and test.

Extracting into a shared function can eliminate duplication of the logging algorithm while still leaving scattered call sites. AOP can centralize both the rule and the application points, at the cost of adding an extra control layer that must be managed explicitly.

## 2. Shared Functions: Reusing Algorithms, Calls Remain Explicit

**How it works.** Place the repeated operation into a utility function or a higher-order function that accepts the action to run. Calling code decides when to invoke the function.

~~~java
static <T> T trace(java.util.function.Supplier<T> action) {
    System.out.println("start");
    try {
        return action.get();
    } finally {
        System.out.println("end");
    }
}

// Example inside another method:
String result = trace(() -> orderService.place("A"));
~~~

This is an **illustrative snippet**, not a standalone program. The **finally** keyword ensures the end line is printed even if the action throws an exception; it does not turn an exception into success.

**Advantages:**

- Cause-and-effect is visible right at the call site; IDEs can trace directly to the function.
- Easy to understand in plain Java, requiring no weaving mechanism or execution-point selector.
- Well suited for small operations, only a few call sites, or cases where each call needs its own argument choices.
- Higher-order functions can preserve return values and exceptions if the wrapper is written carefully.

**Limitations:**

- Developers can forget to call the function on a new path.
- If the rule must wrap an entire operation, calling a logging function at the top is insufficient; a try/finally block must be organized manually.
- Changing application scope often forces editing many call sites.
- Business code still visibly carries knowledge of the concern, even though the function body itself is reused.

**Choose when:** scope is small, the call has business meaning right at that location, or keeping actions explicit in code matters more than mass application.

## 3. Collaborating Objects: Separating Responsibilities and Declaring Dependencies

**How it works.** Instead of putting shared behavior inside the business class itself, pass in an object with a clear interface: **Audit**, **Metrics**, **Clock**, **AccessPolicy**, etc. The business object calls the collaborator when an event needs handling.

~~~java
interface Audit {
    void record(String event);
}

final class Checkout {
    private final Audit audit;

    Checkout(Audit audit) {
        this.audit = audit;
    }

    void complete(String orderId) {
        // Validate conditions and complete order...
        audit.record("order-completed:" + orderId);
    }
}
~~~

This is an **illustrative snippet**. An Audit implementation can print to the console, persist to an audit store, or act as a fake object in tests.

An important characteristic is that **Checkout** expresses a **meaningful business event**: the order was completed. This event differs from the technical requirement "record a mark whenever any method is called." Do not automatically move all business events into AOP, because when an event occurs is often a decision belonging to the domain model.

**Advantages:**

- Clear contract; implementations can be swapped for fakes, event recorders, or message dispatchers.
- Easy to test the conditions emitting events, call ordering, and passed data.
- Dependencies appear in constructors; applies the Dependency Inversion Principle.
- Handles cases requiring domain-specific data, such as order cancellation reason or approval type.

**Limitations:**

- Every place needing the concern must still declare the collaborator and call it at the right time.
- If every method across hundreds of classes needs the same technical call, adding the collaborator to every class can become boilerplate.
- Overly broad interfaces or "one object doing every utility" turn into hard-to-maintain dependency hubs.
- A collaborating object only enables reusing a responsibility; it does not automatically intercept all relevant methods.

**Choose when:** the concern must be triggered actively by business logic, domain-semantic data must be passed, or the collaboration contract is an important part of the design.

## 4. Component-Based Design: Assembling Behavior via Explicit Structure

**How it works.** Each component performs one responsibility; the system builds workflows by composing them. For example, using the **Decorator** pattern: multiple objects implement the same **OrderService** interface, and each outer wrapper delegates to an inner component.

~~~text
Caller
  → MetricOrderService
      → AuditedOrderService
          → CoreOrderService
~~~

The metrics component can run before/after delegation. The audit component records events; the core component creates orders. This is **composition**: assembly relationships are observable from initialization code or configuration.

Do not equate *component-based design* solely with Decorator. This design style also covers splitting modules, using interfaces, service components, pipelines or middleware, and function composition. Decorator is simply a visible example of adding behavior around a call.

**Advantages:**

- The list and order of components are usually explicitly defined at the assembly site.
- Multiple pipeline variants can be created without editing the core: with metrics, without metrics, with auditing, etc.
- Each wrapper is an independently testable unit; component configuration can be verified.
- Requires no hidden pointcuts or weaving mechanisms; fits service boundaries, interfaces, or pipelines well.

**Limitations:**

- Every call path must pass through the assembled component chain; direct access to the core object bypasses outer wrappers.
- Requires sufficiently stable boundaries, interfaces, and assembly sites.
- Composing many wrappers can become complex; wrapper order alters behavior.
- Does not automatically reach every operation inside a component (e.g., field accesses, internal calls) merely because it exists.

**Choose when:** execution flows have clear stages, added behavior is compositional in nature, or flexible configuration is needed while keeping call paths relatively easy to trace.

## 5. AOP: Centralizing Rules *and* Application Conditions

**Aspect-Oriented Programming (AOP)** is a way to modularize cross-cutting concerns by describing **additional behavior** together with **the set of execution points** where that behavior takes effect. AOP is typically used alongside object-oriented design and composition, rather than replacing the need to decompose objects, assign responsibilities, or define interfaces.

Foundational terms:

| Term | Meaning |
|---|---|
| **Join point** | A point during execution that the AOP mechanism can recognize and act upon; supported points depend on the tool, such as method execution, method call, or field access. |
| **Pointcut** | An expression/rule selecting a set of join points by name, signature, annotation, context, or conditions supported by the mechanism. |
| **Advice** | Code running before, after, on normal return, on exception, or around a join point. |
| **Aspect** | Unit packaging a concern consisting of pointcuts and advice, optionally with state/configuration. |
| **Target** | Original object or code carrying the selected base behavior. |
| **Weaving** | Process of attaching or combining aspect behavior into the program's execution paths. |

**Conceptual flow:**

~~~text
Call to base behavior
     ↓
Does it match the pointcut?
     ├─ No  → Run base behavior
     └─ Yes → Run appropriate advice
                  ↓
              Run/wrap base behavior
                  ↓
              Handle result or exception
~~~

*Not all advice runs in a single fixed sequence.* **Before** advice runs prior to the join point; **after-returning** relates to normal completion; **after-throwing** relates to completion via exception; **after/finally** is exit behavior in supporting models; **around** holds control over executing the base behavior. An **around** advice can decide not to proceed, proceed once, or (if supported by the model) proceed multiple times; changing invocation count can drastically alter semantics.

Example in **tool-independent pseudocode**, not compilable Java syntax:

~~~text
aspect ExecutionTrace
    pointcut selectedOperations =
        execution(method in applicationService with @Observed)

    before selectedOperations:
        recordStart()

    afterFinally selectedOperations:
        recordEnd()
end
~~~

The example illustrates the difference: the business class does not need to call **recordStart** and **recordEnd** directly. The applicable set of methods is declared by the pointcut. Pointcut syntax and ability to match annotations/fields/constructors depend on the specific AOP tool.

### 5.1. Where does weaving happen?

- **Compile-time weaving:** the tool integrates aspect behavior when compiling source into bytecode or executable code.
- **Post-compile/binary weaving:** transforms compiled code in a step after compilation.
- **Load-time weaving:** injects/transforms behavior when classes are loaded into the runtime environment.
- **Runtime interception:** proxy objects, call interceptors, or equivalent mechanisms coordinate calls at runtime.

These are families of techniques, not capabilities guaranteed to coexist in one tool. In particular, **proxies intercept only calls that actually pass through the proxy**. A bytecode-level weaver can observe other kinds of join points depending on the weaver's capabilities. Therefore, you cannot conclude "a pointcut is written so every relevant call is intercepted" without knowing the exact application mechanism.

### 5.2. How does cross-cutting differ from function reuse?

Suppose a policy changes from "record two methods" to "record every operation marked with @Observed":

- **Shared function:** must ensure every appropriate call wraps the operation with the function.
- **Collaborating object:** must add/verify event emission from each location.
- **Composition:** must configure every required path through the corresponding component/wrapper.
- **AOP:** can update the pointcut or attach the annotation at appropriate boundaries; application will be handled by the AOP mechanism at actually supported join points.

AOP is therefore particularly valuable when **a uniform technical policy cuts across many components** and application boundaries can be expressed stably. If boundaries are vague or pointcuts rely on fragile method names, the benefit drops sharply.

## 6. Same Business Logic, Four Implementations in Java 17

The following example runs on Java 17 or newer. It illustrates a shared function, a collaborating object, composition via Decorator, and call interception using a **JDK dynamic proxy**. The proxy at the end is a concrete example of *one interception mechanism*, **not synonymous with all AOP capabilities** (there is no general pointcut language and it does not automatically weave all join points).

Create **CompareApproaches.java**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.function.Supplier;

public class CompareApproaches {
    interface OrderService {
        String place(String id);
    }

    static class CoreOrderService implements OrderService {
        public String place(String id) {
            return "created:" + id;
        }
    }

    static class TraceFunctions {
        static <T> T around(Supplier<T> action) {
            System.out.println("[trace] start");
            try {
                return action.get();
            } finally {
                System.out.println("[trace] end");
            }
        }
    }

    interface Audit {
        void record(String event);
    }

    static class ConsoleAudit implements Audit {
        public void record(String event) {
            System.out.println("[audit] " + event);
        }
    }

    static class AuditedOrderService implements OrderService {
        private final OrderService next;
        private final Audit audit;

        AuditedOrderService(OrderService next, Audit audit) {
            this.next = next;
            this.audit = audit;
        }

        public String place(String id) {
            audit.record("place:" + id);
            return next.place(id);
        }
    }

    static class MetricOrderService implements OrderService {
        private final OrderService next;

        MetricOrderService(OrderService next) {
            this.next = next;
        }

        public String place(String id) {
            System.out.println("[metric] begin");
            try {
                return next.place(id);
            } finally {
                System.out.println("[metric] end");
            }
        }
    }

    public static void main(String[] args) {
        OrderService core = new CoreOrderService();

        String a = TraceFunctions.around(() -> core.place("A"));
        System.out.println(a);

        OrderService collaborator =
                new AuditedOrderService(core, new ConsoleAudit());
        System.out.println(collaborator.place("B"));

        OrderService components = new MetricOrderService(
                new AuditedOrderService(core, new ConsoleAudit()));
        System.out.println(components.place("C"));

        OrderService observed = (OrderService) Proxy.newProxyInstance(
                OrderService.class.getClassLoader(),
                new Class<?>[]{OrderService.class},
                (proxy, method, actualArgs) -> {
                    System.out.println("[crosscut] before " + method.getName());
                    try {
                        return method.invoke(core, actualArgs);
                    } catch (InvocationTargetException error) {
                        throw error.getCause();
                    } finally {
                        System.out.println("[crosscut] after " + method.getName());
                    }
                });
        System.out.println(observed.place("D"));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 CompareApproaches.java
java CompareApproaches
~~~

Expected output:

~~~text
[trace] start
[trace] end
created:A
[audit] place:B
created:B
[metric] begin
[audit] place:C
[metric] end
created:C
[crosscut] before place
[crosscut] after place
created:D
~~~

**Reading the output section by section:**

1. **A:** the call site chooses **TraceFunctions.around** and passes the action in. The core does not log, yet where the function is used is still decided by the caller.
2. **B:** **AuditedOrderService** has collaborator **Audit** passed into its constructor; the wrapper itself calls the collaborator when the operation begins. In a real application, the collaborator could sit directly in the business class if it represents a domain event.
3. **C:** two components are composed: **MetricOrderService → AuditedOrderService → CoreOrderService**. Outer wrapping order determines log order.
4. **D:** the call to **observed.place** goes through the JDK proxy, so the interceptor runs before/after calling **core.place**. If **core.place** is called directly, this proxy's interceptor does not run. Here, the JDK dynamic proxy works via the **OrderService** interface.

This example is an experiment distinguishing **where policy is placed**, not a performance benchmark. The simple output lines here do not represent production implementations of auditing, timing, or security.

## 7. Comparison Table of Design Characteristics

| Criterion | Shared function | Collaborating object | Composition / component | AOP |
|---|---|---|---|---|
| **Where behavior is declared** | Function, helper, wrapper function | Interface and implementation object | Independent component/wrapper | Aspect/advice |
| **Where application scope is determined** | Each call site | Where the object actively calls the collaborator | Assembly path / pipeline configuration | Pointcut + supported join points |
| **Presence in business code** | Explicit calls | Explicit dependencies and calls | Can be hidden from core, visible at assembly | Usually no direct call inside core |
| **Degree of automatic application** | Low; must call | Low to medium; depends on structure | Along paths routed through components | High within pointcut/weaving scope |
| **Changing shared policy** | Easy to change function body, harder to change call sites | Easy to change implementation, changing emission sites can take work | Change/reorder wrappers at assembly site | Change advice/pointcut centrally, though impact must be checked |
| **Flow traceability** | Direct | Direct through interface | Through component chain | Needs original code, configuration, and pointcuts |
| **Unit testing** | Function and caller | Fake collaborator, interactions | Each component + integration chain | Aspect separately + real weaving/interception tests |
| **Risk of missing application** | Forgetting to call at a new site | Forgetting to emit event | Shortcut bypassing wrapper | Pointcut mismatch, un-woven class, proxy-bypass call |
| **Typical strengths** | Simple reuse | Domain contracts and testability | Flexible structure, clear ordering | Policies spanning many execution points |
| **Characteristic risks** | Repeated calls; tangling | Spreading dependencies | Complex wrapper chains | Implicit dependencies; overly broad pointcuts; advice ordering |

Cells in the table reflect common tendencies, not laws. For example, composition can still become hard to trace when configuration is overly dynamic; AOP can still be very clear when pointcuts, scope, and effects are well named and tested.

## 8. Which Scenario Suits Which Approach?

### Scenario A — Standardizing a calculation used in multiple places

Multiple screens all need to normalize order codes or compute rounding rules. Choose a **shared function** (or a dedicated calculation object if it has state/dependencies). This is a **reusable algorithm**, not necessarily an execution-level cross-cutting concern; putting it into advice obscures where the calculation is invoked and may alter semantics.

### Scenario B — Completing a transaction must emit a domain event

When an order transitions from **processing** to **completed**, business logic must emit an event containing order ID, approver, timestamp, and reason. Choose a **collaborating object**, or an event-publishing component with a clear interface. The event is tied to a **meaningful state transition**, not merely a method name. An "after method finishes" advice does not prove state committed successfully; if the method returns while other work can still fail, the advice attachment point is wrong.

### Scenario C — A service needs a validation, transformation, and measurement pipeline

There is a stable entry gate where steps can be ordered and toggled by configuration. Choose **composition** with Decorators/middleware/pipelines. Testing differences between orders is intuitive: placing access control before or after caching can yield different semantics.

### Scenario D — Monitoring hundreds of operations across modules

You want to measure execution duration of all marked operations; recording policies do not alter business decisions. If the environment supports suitable join points, **AOP** can reduce scattering. Pointcuts should rely on a stable contract, such as a purpose-declaring annotation or a clearly defined API group. Test that new operations actually match and trigger advice.

### Scenario E — Access control or transactions affecting correctness

An interception mechanism at a boundary can serve as a consistent policy-enforcement layer. However, you must still specify exact **trust boundaries**, unintercepted paths, exceptions, async calls, and failure behavior. Permission rules for specific actions, data validity, and domain invariants usually belong where they are owned. A pointcut named after a class does not by itself guarantee security.

## 9. Deeper Differences as a Project Grows

### 9.1. Coupling level: explicit vs. implicit dependencies

With a collaborator, the constructor shows the class depends on **Audit**. With composition, the assembly point shows the metrics layer wraps the business layer. With AOP, the reverse dependency can exist in **runtime configuration**, even though core code never calls the aspect.

That reduces coupling inside *core source code*, yet does not eliminate dependence on ordering, method names, annotations, loaders, or weaving mechanisms. Describe it accurately as **shifting where coupling is declared**: from direct calls to an aspect-application contract.

### 9.2. Coverage level: boundary interception vs. internal execution points

Consider one method calling another method on the same object:

~~~java
void outer() {
    inner();
}

void inner() {
    // Work to monitor
}
~~~

If the system intercepts calls only **through an external proxy**, the internal call **inner()** may not go through the proxy and thus will not trigger inner's interceptor. Another weaving mechanism might observe inner's execution, yet that must be verified against the join-point kinds it supports. Likewise, private, static, or final methods, constructors, or field accesses can be supported differently across mechanisms.

**Lesson:** never design a policy assuming that having AOP intercepts all paths. Specify concrete **supported join points, actual call-receiving objects, transformed class scope, and application mechanism**.

### 9.3. Layering multiple behaviors

Suppose there are two concerns: timing and retries. If timing wraps outside retries, results can cover all attempts. If retries wrap outside timing, each attempt can be recorded separately. The same pair of behaviors in different wrapping orders produces different data.

~~~text
Timer(Retry(Core))  → one duration covering the entire retry sequence
Retry(Timer(Core))  → one duration per individual attempt
~~~

This holds when wrappers/advice behave according to the diagram above; actual results depend on how they are implemented and coordinated. In AOP, when multiple aspects match the same join point, precedence must be defined and tested for the mechanism in use. Never rely on incidental order.

### 9.4. Outcomes, exceptions, and atomicity

An **after** block running does not mean the operation succeeded. Distinguish at least three situations:

- Completed normally and returned a result.
- Threw an exception.
- Returned at the observation boundary while asynchronous work continues.

Measurement should usually use **finally** to close spans. Success auditing should often be recorded only once business results are confirmed. Around advice must also propagate the original exception and result properly to callers, avoiding swallowing errors or accidentally changing error types.

If advice opens transactions, rolls back, retries, or sends messages, it affects correctness rather than mere observation. Clearly define commit timing, repeatability, idempotency, and failure conditions. These requirements are not guaranteed by AOP syntax.

### 9.5. Performance cost and diagnosability

Each approach has different costs: direct function calls, interface calls, wrapper chains, reflective interceptors, or woven code. Cost depends on mechanism, JVM optimizations, number of advice layers, logging I/O volume, call frequency, and actual configuration. There is no basis to assume by default that "AOP is always slow" or "AOP is free."

Practical benchmark: writing a log over network or disk usually has a far larger performance impact than a method call; only measurements under representative workload give the answer. When diagnosing issues, remember that stack traces and debuggers may show proxies, interceptors, or woven code, making runtime paths differ from what appears in business classes.

### 9.6. Data transparency and safety boundaries

Advice inspecting arguments and return values can accidentally log passwords, tokens, identifiers, or sensitive data. Choose which data types may be collected and how to mask/encrypt them per actual policy. If advice holds shared state, consider concurrency, reentrancy, thread-bound context storage, and propagating context across asynchronous tasks.

Do not assume thread-attached data follows into another thread. With async processing, observation around the task-creation call can finish before the actual work completes; monitoring points must match the task lifecycle.

## 10. Combining Approaches Without Overlapping Responsibilities

Approaches are not mutually exclusive. An architecture can assign roles:

~~~text
Application boundary
   → Aspect observing timing/tracing at supported join points
   → Component orchestrating requests
       → Domain service
           → Collaborator Audit: records meaningful domain events
           → Shared functions: data normalization and pure calculations
       → Decorator/pipeline: configurable caching or transformation
~~~

Example responsibilities:

- **Pure functions:** format validation, tax calculation, consistent data transformations.
- **Collaborators:** emitting "order approved" notifications, looking up policies actively requested by the domain model.
- **Components:** assembling execution paths into ordered steps, caches, adapters, or middleware.
- **Aspects:** timing at stable boundaries, call counters, technical logs under shared policy.

If both a timing wrapper and a timing aspect measure the same event, **double counting** easily occurs. Each concern should have one owner, a list of application boundaries, and unified metric/log names. When combined, end-to-end tests must verify **exactly one** recording per desired event.

## 11. Designing Maintainable Pointcuts

A broad pointcut like "all methods across the entire application" can accidentally apply to performance-sensitive paths or APIs that should not be observed. Conversely, name-pattern pointcuts easily miss renamed classes.

Clarify:

1. **Intent:** are you selecting by architectural boundary, marker metadata, or technical signature?
2. **Scope:** which join-point kinds are included; are there exceptions to exclude?
3. **Stability:** when renaming/refactoring, how should the join-point set change?
4. **Inter-aspect relations:** precedence, overlapping advice, and error behavior.
5. **Verification:** are there tests proving intended join points are included and out-of-scope join points are excluded?

An annotation marking intent can be clearer than naming conventions in many cases, yet annotations carry no "magic": an AOP mechanism must actually read it and apply advice, and one annotation should not carry unrelated policies.

## 12. Testing: Verify Both Base Functionality and Application Mechanism

| Test type | What to prove |
|---|---|
| **Shared function** | Return values, exceptions, side effects, and action invocation count. |
| **Collaborator** | When called/not called, correct arguments, reaction to collaborator failure. |
| **Composition** | Layers delegate properly; pipeline order; whether paths outside the pipeline are blocked as required. |
| **AOP unit-level** | Advice logic and selectors per expressions supported by the model; behavior on results/exceptions. |
| **AOP integration-level** | Actual weaving/interception happens on intended classes and calls; no false matches; multiple aspects have right order. |

With AOP, calling the advice handler method directly and seeing it work **is not enough**. Integration tests must traverse the real execution path used by the application to catch missing weaving, bypassed proxies, non-matching pointcuts, or double advice execution. Conversely, core business tests should verify business correctness even when observability systems are replaced with suitable test doubles.

Add control cases: successful calls, thrown exceptions, nested calls, two aspects matching together, renamed methods, async processing, and direct paths bypassing interceptors (if the mechanism has that limit).

## 13. Common Misconceptions and Design Mistakes

**"AOP is just a way to write utility functions."** Wrong at the model level: utility functions need explicit call sites; AOP has pointcuts and weaving/interception to apply behavior at matching join points.

**"Extracting a concern to a collaborator completely solves cross-cutting."** That only separates executing the behavior; calls and rules for where to call can still remain scattered.

**"Using AOP removes the need for component architecture."** AOP does not define domain boundaries, object responsibilities, API contracts, or module structure. Systems with aspects still need sound foundational design.

**"Aspects guarantee they cannot be bypassed."** False if pointcuts mismatch, weaving coverage is incomplete, calls go directly to target objects, or join-point kinds are unsupported.

**"Logging after a function finishes means the transaction succeeded."** Not always true; method return, async completion, and business commit can occur at different times.

**"Advice is the right place for all business rules."** If a policy must understand domain invariants, state-transition conditions, or business event data, hiding it in pointcuts can make the system hard to explain and verify.

**"More aspects always mean less code."** Overlapping aspects add overhead in reading, debugging, ordering, performance, and maintenance. The goal is clear responsibility separation, not maximizing aspect count.

## 14. Decision Questions Before Choosing a Solution

Answer in sequence:

1. **Is this a reusable algorithm, a domain event, a pipeline stage, or a cross-cutting policy?** The answer determines the behavior's natural declaration site.
2. **Must the behavior appear at specific call sites or at every join point in a known set?** Specific sites suit functions/collaborators; broad, stable sets are AOP candidates.
3. **Who owns the application timing?** Business logic owns state transitions; composition owns pipelines; pointcuts own technical observation scope.
4. **Can coverage and ordering be proven?** If call paths, weaving, and precedence cannot be verified, hiding behavior behind aspects introduces risk.
5. **Should failure of the concern fail the business operation?** If so, define exception contracts, retries, atomicity, and state.
6. **Where will maintainers look for the cause?** Ensure documentation, debugging tools, and tests surface real application points.

**Practical rule:** start from clear responsibility boundaries. Use functions for reusable calculations, collaborators for behaviors actively invoked by business logic, composition for assembled steps, and AOP for cross-cutting policies with a clear application set, deterministic tool support, and coverage tests. When combining approaches, document who owns each concern.

## 15. Self-Check Application Skills

**Exercise 1.** Five operations all call the same code-normalization algorithm. Should a pointcut be created solely to run this algorithm? Explain where the algorithm is called and who chooses when it applies.

**Exercise 2.** A service is both wrapped in a timing Decorator and matched by a timing pointcut. What bug can happen to metrics, and how do you fix it by clarifying concern ownership?

**Exercise 3.** An advice logs success when a method returns, yet that method only starts a background task. Is "returning normally" enough to prove the task succeeded? Where must observation move?

**Exercise 4.** In the Java 17 example, if **observed.place("D")** is replaced with **core.place("D")**, will the two crosscut lines appear? Explain based on the path through the proxy.

**Suggested answers:** (1) usually use a function/collaborator because it is a calculation with an explicitly meaningful call; (2) metrics may double-count, requiring one unified measurement boundary; (3) no, you must observe the actual completion time of the task; (4) no, because the call bypassed the proxy object.

---

**Principle conclusion:** AOP stands out by describing a policy and **the set of join points** where it applies; shared functions centralize algorithms, collaborating objects centralize responsibilities, and composition centralizes assembly structure. AOP's value lies in reducing scattered technical calls across well-defined boundaries. The trade-off is actively managing implicit dependencies, pointcut scope, advice order, and verifying interception/weaving.
