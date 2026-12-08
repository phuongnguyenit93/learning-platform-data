# Learning Path from Concepts to Mechanisms and Applications of AOP

## What Will You Learn?

Aspect-Oriented Programming (**AOP**) is a way of organizing behaviors that tend to appear at multiple execution points in a program into separate modules, commonly called **aspects**. To use it properly, learn in sequence: **why AOP is needed → how AOP describes intervention points → how the interception mechanism works → writing and testing → deciding when to apply**. Knowing a tool's syntax without understanding this chain easily leads to overly broad pointcuts, hidden behavior, or wrong assumptions about which calls are actually processed.

After this lesson, you will be able to:

1. Recognize *cross-cutting concerns*, *scattering* (a policy's code dispersed across places), and *tangling* (policy code intertwined with business logic).
2. Accurately explain **join point**, **pointcut**, **advice**, **aspect**, **target**, and **weaving**, as well as limits depending on each AOP mechanism.
3. Read an execution flow with before/after/around advice; determine what happens when a method returns or throws an error.
4. Distinguish interface-based proxies, class-based proxies, and code weaving; practice a runnable Java 17 demonstration.
5. Design and test a cross-cutting policy from selection scope to ordering, exceptions, cost, and operational risks.
6. Choose AOP for suitable problems and reject AOP when rules need explicit representation in the business model.

This lesson treats **AOP as a general programming technique**, independent of specific products or libraries. Notations labeled *pseudocode* are solely for explaining concepts; actual pointcut syntax and join-point sets depend on the implementation mechanism.

## 1. Learning Map: Moving from Problem to Solution

| Stage | Question to answer | Outcome to prove yourself |
| --- | --- | --- |
| **0. Foundations** | How do interfaces, method calls, decorators, reflection, and exceptions work? | Explain call stacks, method contracts, and an ordinary wrapper. |
| **1. Problem identification** | Why does the same policy appear across multiple features? | Distinguish scattering/tangling from business logic that must stay explicit. |
| **2. Master the AOP model** | What does a pointcut select, what does advice do, what does an aspect hold? | Explain join point, pointcut, advice, target, and weaving. |
| **3. Design application points** | What scope must match, what must be excluded, and what is the advice contract? | Write positive/negative cases and success/error path diagrams. |
| **4. Understand combination** | Which calls actually pass through advice? | Compare proxies with weaving; point out covered vs. bypassed paths. |
| **5. Java practice** | How do you add a policy without modifying core logic? | Run the Java demo, verifying markers, exceptions, and application scope. |
| **6. Advanced** | What about multiple advice, recursion, errors, asynchrony, and performance? | Predict ordering, preserve semantics, and test edge cases. |
| **7. Application** | When to use AOP, when to choose another design? | Propose a policy, mechanism, test matrix, and alternatives. |

**How to study:** Do not advance a stage merely because you memorized definitions. Each stage has an exit question or test; if you cannot explain an edge case, revisit the relevant stage.

## 2. Stage 0 — Foundations Needed Before Looking at AOP

AOP does not replace object-oriented knowledge or Java execution mechanics. In particular, understand:

- **Objects and interfaces:** A caller may hold an interface while behind it sits a real object or a *wrapper* object. The outcome depends on which object receives the call.
- **Decorator:** An object implementing the same interface, acting before/after and delegating to the original object. This is an accessible example of adding behavior at boundaries, even without a pointcut system.
- **Call stack:** A method can return normally, throw an exception, or call other methods; execution order and cleanup determine semantics.
- **Reflection and dynamic dispatch:** Java can look up and invoke methods at runtime, yet you must understand method types, target objects, and exception wrapping.
- **Method contracts:** Inputs, outputs, exceptions, side effects, and success conditions matter more than writing fewer lines of code.

**Self-test:** If `x.transfer()` calls `this.validate()`, identify which object receives each call. If `x` is replaced with a wrapper, are you sure the internal call also goes through the wrapper? Answers must rely on the actual object diagram, not method names.

## 3. Stage 1 — See the Problem Before Proposing an Aspect

Imagine an application with operations such as `send()`, `importData()`, and `calculate()`. Every operation needs to record duration, correlation ID, and error status. Copying the same handling block into each function creates two kinds of difficulty:

- **Scattering:** The same metric-recording policy sits in many locations; changing format requires editing many spots and is easy to miss.
- **Tangling:** A data-import function interleaves core logic with logging, timing, and statistics; readers struggle to see what is business logic.

A design can separate this group of behaviors into an independent module, then define **the set of execution points to apply**. That is the core motivation for considering AOP.

Yet not every repeated piece of code is a cross-cutting concern suited to an aspect. For instance, "orders exceeding the limit must be approved" may appear across multiple processing flows, yet that is a **business decision**; it belongs visibly in a domain policy or workflow because it directly affects correctness and may depend on data context.

### How to identify an AOP candidate

Write it as a sentence: "At **points X**, whenever **event Y** occurs, enforce **policy Z** with **contract H**."

A sensible example:

> At marked storage-operation call points, when each operation starts/ends, record call count and success/failure status; measurement must not alter stored data and must not expose sensitive arguments.

If X, Y, Z, and H cannot be defined clearly, conditions may not yet suffice to design a safe aspect.

**Stage 1 output:** List at least three places sharing the same technical policy and one clear exception that **must not** be covered. These will serve as pointcut test data in later stages.

## 4. Stage 2 — Conceptual Model: Which Component Owns Which Responsibility?

| Concept | Answers the question | Notes |
| --- | --- | --- |
| **Concern** | What problem must be solved? | A cross-cutting concern may be latency monitoring, auditing, or a shared technical policy. |
| **Aspect** | Where is the cross-cutting policy packaged? | Can combine advice logic with point-selection expressions and related configuration. |
| **Target** | What is the original business code/object? | Target logic still carries the feature's primary responsibility. |
| **Join point** | What observable or interceptable point exists in the execution flow? | E.g., a method *execution*; some mechanisms also support *call*, field access, constructor, etc. |
| **Pointcut** | Which set of join points is selected? | Can match by signature, type, package, marker, context, etc., depending on the tool. |
| **Advice** | When a selected point occurs, what behavior runs and when? | Can be before, after, around, and return/throw variants. |
| **Weaving** | How is advice combined with running code? | Can occur at compile time, load time, or runtime depending on technique. |
| **Introduction / inter-type declaration** | Does it extend a type's structure or capabilities? | Available only in certain AOP technologies; an advanced topic, not a mandatory feature. |

### A sample timeline

Suppose a join point is executing `AccountService.transfer(...)`. An observational advice can produce the flow:

```text
Caller
   |
   v
[Before advice] -> [Execute transfer] -> [After returning advice]
                                   |
                                   +-> if thrown: [After throwing advice]
   |
   v
Caller receives value or exception
```

This is a **conceptual diagram** and does not yet describe multiple-aspect ordering or cleanup. "After/finally" style advice is generally interpreted as running when the join point exits via either path; advice strictly for *returning* and strictly for *throwing* have distinct trigger conditions. Advice type names, exact ordering, and ability to alter exceptions depend on the tool.

### Distinguishing "interceptable points" from "selected points"

Suppose a program has 100 method executions. An AOP mechanism supporting method execution treats each as a potential join point. A pointcut selects only 15 points meeting its criteria. Advice runs only at points that are genuinely selected **and traverse a valid interception path**.

Do not conflate:

- "The tool can intercept methods" with "every method is intercepted."
- "A pointcut expression matches the signature" with "every runtime call path is guaranteed to run advice."
- "Execution join point" with "method-call join point." In technologies distinguishing `call` and `execution`, they are two different locations with two different semantics.

**Stage 2 output:** Looking at an aspect, you must be able to describe **which points it selects**, **what behavior runs**, **when it occurs**, and **what mechanism combines it**.

## 5. Stage 3 — Designing Pointcuts and Advice Before Writing Code

### 5.1. A pointcut is a scope contract

A good pointcut needs both an **included set** and an **excluded set**. Criteria pseudocode:

```text
select join point if:
    it is execution of a public operation at the storage boundary
    AND it is marked as requiring measurement
    AND it does not belong to measurement code itself
```

Different technologies express rules using signature expressions, annotations/markers, type hierarchies, runtime objects, or configuration code. The example notation above **is not a pointcut expression usable verbatim in any library**.

Evaluate a pointcut using four questions: does it select enough desired points, does it accidentally match wrong places, can refactoring silently alter the matched set, and is there a way to test this scope? A very broad pointcut can cause technical logic to appear in areas never examined.

### 5.2. Advice answers what happens at selected points

| Behavior kind | How to understand it | Suitable example |
| --- | --- | --- |
| **Before** | Prior to join-point execution. | Start collecting traces; check technical preconditions without changing business logic. |
| **After returning** | After execution finishes normally. | Increment success counter once a return value exists. |
| **After throwing** | When the join point ends with an exception. | Record error type while preserving the original exception. |
| **After / finally** | Cleanup or recording regardless of normal return or error. | Close measurement context. |
| **Around** | Wraps execution; can decide how or whether to continue depending on mechanism. | Measure overall duration; wrap an idempotent action with controlled retries. |

With around advice, the concept of **proceed** is typically continuing into the inner part of the processing chain, which may include subsequent advice and the target. An implementation may skip calling it, call it once, or call it multiple times; each choice affects the program's contract.

Pseudocode example:

```text
around operation:
    start = monotonicClock()
    try:
        return proceed()         // transfer control inward
    finally:
        recordDuration(monotonicClock() - start)
```

The purpose of `finally` is to measure error paths too. When measuring latency, use an appropriate **monotonic** time source rather than wall-clock time, which can be adjusted during execution. If the recording call inside `finally` also throws an error, it can mask the original error; you must decide the policy for recording failures.

### 5.3. The contract matters more than advice running successfully

Before enabling an advice, write down:

- **Inputs:** Does it read or mutate arguments? Is there sensitive data to exclude from logs?
- **Outputs:** Does it alter return values? Is the "success" condition method return or durable commit?
- **Exceptions:** Are exception types/causes preserved? If logging fails, what happens to the main method?
- **Side effects:** Could retries run it multiple times? Must a call execute strictly once or is there an idempotency mechanism?
- **Context:** Where are metadata, correlation IDs, transactions, or thread contexts created and cleared?

**Stage 3 output:** Describe the pointcut using verifiable criteria, draw the success/error path, and explain why the advice does not alter contracts beyond the published policy.

## 6. Stage 4 — Execution Mechanisms: From Configuration to Bytecode and Calls

A common mistake when learning AOP is thinking that merely writing an aspect causes every call matching its name to automatically run advice. In reality, you must understand **call paths** and **how intercepting code is inserted**.

### 6.1. Interface-based proxies

The caller holds a reference to a proxy object implementing the same interface as the target. When the caller invokes a method **through the proxy**, the proxy runs the handler/advice and then delegates to the target.

```text
client -> proxy [advice] -> target.method(...)
                  ^                 |
                  +---- result/error+
```

The advantage is adding behavior at runtime, easy to understand from a wrapper perspective. Limitation: a call going directly to the target bypasses the proxy; internal calls via `this` inside the target usually bypass the proxy as well. With interface-based proxies, only interface methods exposed through the proxy are intercepted. These are limits **of the corresponding proxy model**.

### 6.2. Class-based proxies

Some mechanisms generate subclasses or equivalent objects to intercept methods. Scope differs from interface proxies; behavior with `final`, `private`, constructors, subclassability, and dispatch depends on the implementation. Do not infer that a class-based mechanism intercepts **every** method of **every** object.

### 6.3. Weaving into code

Another approach combines aspect behavior with class code, which can happen at:

- **Compile-time:** when compiling source/bytecode.
- **Post-compile/binary weaving:** on already compiled bytecode prior to loading or distribution.
- **Load-time:** when classes are loaded into the runtime.
- **Runtime transformation:** when the environment supports modifying/transforming code at an appropriate runtime point.

These timings are **technical possibilities**, not a guarantee that every tool supports all of them. Weaving can offer a wider join-point set than simple proxies, while adding build, class-loading, observability-tooling, and compatibility requirements.

### 6.4. Mechanism comparison table

| Criterion | Interface-based proxy | Class-based proxy | Bytecode weaving |
| --- | --- | --- | --- |
| Where calls are intercepted | Through the actual proxy reference. | Through dispatch points interceptable by the proxy class. | At points where logic is woven into bytecode. |
| Strengths | Clear interface contract; demonstrable with JDK. | Usable in some scenarios without interfaces. | Can support a broader range of join-point kinds. |
| What to check | Direct target calls, self-invocation, non-interface methods. | Override rules, `final`, `private`, constructors, proxying eligibility. | Weaving order, classloader, build, bytecode compatibility, debugging tools. |
| What to prove | Does the call path pass through the proxy? | Is the method intercepted by the exact mechanism? | Is running bytecode woven and does the pointcut match? |

**Stage 4 output:** For a concrete call, draw `caller → [proxy/weaving?] → target`, rather than concluding solely from method names or annotations.

## 7. Stage 5 — Java 17 Practice: Simulating AOP with a Dynamic Proxy

The following example uses a **JDK dynamic proxy** to clarify the relationship between selected points and advice. An `@Observed` marker is placed on an **interface** method; the handler prints observations only when the marker is present. We intentionally keep business rules in the target. This is a **mechanism-level AOP illustration**, not a full AOP engine, and it does not provide a general pointcut language.

Create `AopLearningPath.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AopLearningPath {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Observed { }

    interface PaymentService {
        @Observed
        String pay(String reference);
        String health();
    }

    static final class DefaultPaymentService implements PaymentService {
        @Override
        public String pay(String reference) {
            if (reference == null || reference.isBlank()) {
                throw new IllegalArgumentException("reference required");
            }
            System.out.println("BUSINESS pay " + reference);
            return "PAID " + reference;
        }

        @Override
        public String health() {
            System.out.println("BUSINESS health");
            return "UP";
        }
    }

    static PaymentService observed(PaymentService target) {
        return (PaymentService) Proxy.newProxyInstance(
                PaymentService.class.getClassLoader(),
                new Class<?>[] { PaymentService.class },
                (proxy, method, args) -> invoke(target, method, args)
        );
    }

    static Object invoke(PaymentService target, Method method, Object[] args)
            throws Throwable {
        boolean selected = method.isAnnotationPresent(Observed.class);
        if (selected) {
            System.out.println("ADVICE before " + method.getName());
        }
        try {
            Object result = method.invoke(target, args);
            if (selected) {
                System.out.println("ADVICE success " + method.getName());
            }
            return result;
        } catch (InvocationTargetException ex) {
            if (selected) {
                System.out.println("ADVICE failure " + method.getName());
            }
            throw ex.getCause();
        }
    }

    public static void main(String[] args) {
        PaymentService target = new DefaultPaymentService();
        PaymentService proxied = observed(target);

        System.out.println("RESULT " + proxied.pay("P-17"));
        System.out.println("RESULT " + proxied.health());

        try {
            proxied.pay("");
        } catch (IllegalArgumentException ex) {
            System.out.println("CALLER caught " + ex.getMessage());
        }
    }
}
```

Run on JDK 17 or newer:

```bash
javac AopLearningPath.java
java AopLearningPath
```

Expected output, in exact order:

```text
ADVICE before pay
BUSINESS pay P-17
ADVICE success pay
RESULT PAID P-17
BUSINESS health
RESULT UP
ADVICE before pay
ADVICE failure pay
CALLER caught reference required
```

### Reading the program component by component

1. **Target:** `DefaultPaymentService` implements `pay` and `health`. The rule that `reference` must not be blank is business logic, so it lives in the target.
2. **Illustrative join point:** interface method invocation through `proxied`; the concrete interception capability comes from the dynamic proxy.
3. **Illustrative pointcut:** the condition `method.isAnnotationPresent(Observed.class)`. In the example, only `pay` carries the marker on the **interface method**, so `health` emits no advice events.
4. **Illustrative advice:** the `ADVICE before/success/failure` lines. The handler still invokes the target for `health`, yet prints no advice on the unselected point.
5. **Combination mechanism:** the object returned from `Proxy.newProxyInstance` routes calls through the handler. There is no bytecode weaving into the target in this example.
6. **Exceptions:** `Method.invoke` wraps the target method's exception in `InvocationTargetException`; `throw ex.getCause()` forwards the original error to the caller. Real implementations also need clear policies for errors raised by advice itself.

**Control experiments:**

- Change `proxied.pay("P-17")` to `target.pay("P-17")`: business logic still runs, yet no `ADVICE ...` lines appear for that call because it bypassed the proxy.
- Remove `@Observed` from `PaymentService.pay`: the handler still forwards the call, yet the selection rule does not match, so no `ADVICE ...` lines print.
- Call `proxied.health()`: no advice runs, proving **points that must be excluded** are tested too.
- Put the marker **only** on the implementation method without changing how annotations are looked up: the `method` received by a dynamic proxy is the interface method, so `isAnnotationPresent` on `method` does not automatically detect markers on the implementation. This illustrates the difference between **where metadata lives** and **where a pointcut actually inspects**.

### Why is this still not a full AOP engine?

The handler here intercepts only interface calls, uses a Java predicate to select methods, and logs synchronously. A general-purpose AOP system can also support pointcut expressions, multiple ordered advice, join points beyond methods, weaving, context binding, and lifecycle management. Therefore, do not use this demo's results to generalize limits or capabilities to **every** AOP mechanism.

**Stage 5 output:** Run the example accurately, explain every output line, and correctly predict output when changing any one of three factors: call path, marker, or error-throwing scenario.

## 8. Stage 6 — Advanced Learning: When an Aspect Is No Longer Simple

### 8.1. Multiple advice and nested ordering

Suppose advice A and B are both around advice at the same join point. One possible order is:

```text
A.before
  B.before
    target
  B.after
A.after
```

If B runs outside A, observed order changes. Different AOP mechanisms have rules for *precedence/order* and tie-breakers. Never rely on random order or accidental order of appearance in code.

In particular, **timing** outside a retry layer measures all attempts combined, whereas inside a retry layer it can measure each attempt; both are valid for different purposes. Similarly, auditing "success" before commit does not carry the same meaning as auditing after data is durably persisted.

### 8.2. Reentrancy, recursion, and self-calls

An aspect can accidentally call a method that also matches its own pointcut, creating a loop:

```text
advice -> logger -> method selected by pointcut -> advice -> ...
```

Solutions can include pointcuts excluding instrumentation modules/methods, or designing the observation layer so it never re-triggers itself. "Currently executing" flag tricks also carry risks if context is not cleared properly. With recursion or self-invocation, first verify **the interception mechanism**: simple proxies and bytecode weaving behave differently.

### 8.3. Around advice can alter semantics

An around advice calling `proceed()` twice can produce two side effects. Thus, **retries cannot be added arbitrarily** to payments, transfers, notifications, or state updates. You must classify retryable errors, bound attempts, use backoff, set an overall timeout, ensure idempotency, and guarantee timely termination.

If advice alters arguments, return values, or exceptions, it is extending the contract. This can be reasonable at a published technical boundary, yet dangerous if business-code readers are unaware. For most observational advice, the safer design is not modifying results or masking original errors.

### 8.4. Resources, exceptions, and errors inside advice itself

Distinguish at least three kinds of failure:

1. **Target failure:** Should advice record it and let the error pass through, or translate it into a clearly contracted error type?
2. **Advice failure itself:** If logging/metrics fail, should business logic continue? For mandatory auditing, failing open may violate requirements.
3. **Weaving/configuration failure:** An aspect fails to apply where required, or applies too broadly; this is a scope bug that may throw no exception at all.

If advice opens resources, clean them up on every exit path. If advice logs raw inputs/outputs, control personal data and secrets. A "shared aspect" can amplify a small bug across many features.

### 8.5. Concurrency and asynchronous execution

Do not assume *after a method returns* equals *after the actual work completes*. A method returning an object representing a future result may return immediately while work runs later. Advice around that call observes only **the task-submission/registration phase**, unless the mechanism is specifically designed to observe asynchronous completion.

Thread-bound data (such as `ThreadLocal`) does not automatically become business context across all execution threads. Offloading work to executors, callbacks, or async runtimes may require dedicated context propagation, cleanup, and testing strategies. This is a constraint to examine in observability and tracing design.

### 8.6. Performance and blast radius

Every intercepted point can incur proxy dispatch, matching/binding, timing, allocation, serialization, or I/O. The largest impact often comes from logging and external system calls, not necessarily the advice dispatch itself. Benchmark when needed, measure under near-real load, and avoid attaching heavy advice to hot paths.

A broad pointcut also means a **broad deployment blast radius**: one small change can change behavior across many functional flows simultaneously. Scope testing and traceability for "why did advice run here?" are maintenance requirements, not decoration.

### 8.7. Model extensibility

Some technologies support *introduction/inter-type declarations*, *join-point context binding*, *annotation matching*, or *per-object/per-control-flow aspect lifecycles*. These are advanced tools, but should be studied only after mastering pointcut, advice, and weaving correctness. They increase expressiveness while raising cognitive load and testing requirements.

**Stage 6 output:** Given two aspects, draw before/after ordering; given a target or advice error, identify what the caller receives; given an async task, distinguish how "call completion" differs from "work completion."

## 9. Stage 7 — Turning Knowledge into Verified Application

### 9.1. Capstone exercise: timing and error tracking for I/O operations

**Problem statement:** A marked group of I/O methods needs call counts, duration, and failure counts collected. Business logic must not change; unmarked methods must not be measured. Do not log sensitive data.

Follow these steps:

1. **Identify concern:** A unified observability policy; not a policy deciding data validity.
2. **Identify target:** Business-serving I/O methods.
3. **Define pointcut:** Clearly mark points to measure and exclusions, especially internal instrumentation code.
4. **Design advice:** Before the call, record start time; on completion, measure latency and increment success or failure counter; the original exception must reach the caller.
5. **Choose mechanism:** Proxies if calls pass through suitable interface boundaries; consider weaving if runtime points bypassing proxies must be intercepted and build/class-loading can be managed.
6. **Establish semantics:** If a method returns a future/handle, does the metric represent task-creation latency or task-completion duration? Choose and name clearly.
7. **Test:** Include selected, unselected, target throwing error, direct target call, internal call, multiple aspects, and async cases if applicable.
8. **Measure and review:** Benchmark before/after, control sampling/cardinality, check for data leaks, and document scope.
9. **Monitored rollout:** Watch error rates, latency, and log/metric volume after the change.

### 9.2. Technique selection matrix

| Need | Reasonable starting point | When is AOP worth considering? |
| --- | --- | --- |
| Timing many independent methods | Boundary instrumentation, decorators, or shared helpers. | Many stable join points share one policy and need consistent application. |
| Attaching trace IDs to inbound handling | Interceptors or wrappers at ingress boundaries, propagating context intentionally. | Need to extend to specific execution points with proven context and scope. |
| Durable audit recording | Audit flow design, transactions/outbox matching contract. | AOP can only help attach hooks if durability semantics and coverage are verified. |
| Per-data-object authorization | Authorization decision layer and explicit business invariants. | Can supplement a technical boundary check; never the sole guard when bypass paths exist. |
| Caching pure function results | Memoization/decorators with clear keys and invalidation rules. | Many points share identical cache semantics and methods have no dangerous side effects. |
| Orchestrating multi-step business flows | Domain services, state machines, workflows/orchestrators. | Usually avoid using AOP to hide state or compensation decisions. |
| Retrying network operations | Client/boundary retries with idempotency, timeouts, and backoff. | Only when pointcuts match the exact retryable operation set and contracts are tested. |

Choose tools from **behavior-preservation requirements**, not from a desire to apply a programming paradigm.

### 9.3. Scope and behavior test suite

For any aspect ready for use, include at minimum:

| Case | Expectation |
| --- | --- |
| Point inside pointcut | Advice runs the exact number of times, type, and published order. |
| Point outside pointcut | No advice side effects. |
| Target returns normally | Caller receives exact value; success advice handles per design. |
| Target throws exception | Exception reaches caller per contract; cleanup runs. |
| Advice itself fails | Continue/abort behavior is defined and tested. |
| Direct target call or self-call | Intercepted/unintercepted outcome matches actual mechanism; no guessing. |
| Multiple aspects | Ordering and outcome semantics are verified. |
| Concurrency or async | Context and "completion" events are measured at the right milestone. |
| Signature/package/marker refactoring | Selected point set does not shift unexpectedly. |

**Stage 7 output:** A complete practice deliverable needs a policy description, mechanism plan, test-case table, and explanation of why business contracts are not violated.

## 10. Common Misconceptions and How to Correct Yourself

**"AOP is a tool for automatically adding logs."** Logging is only one application. The core of AOP is modeling and combining a behavior across many join points via selection rules.

**"Adding a marker guarantees advice runs."** A marker is only selectable data. An AOP mechanism must actually be active, the point must be selected, and execution must traverse interception.

**"Proxies always catch every call to the target."** False for common proxy models if calls bypass the proxy or occur internally within the target. Redraw actual call paths.

**"Before/after cannot affect business logic."** Advice can throw errors, consume resources, mutate context, or delay processing. Around advice can even skip or repeat the target.

**"AOP is always slow."** Overhead depends on mechanism, advice body, and trigger frequency; decide by measuring. Synchronous logging on a hot path can cost far more than intermediary dispatch.

**"Less duplicated code means better design."** Only if the policy is truly uniform, scope is controlled, and maintainers can trace it. Hiding business rules inside advice reduces clarity.

**"Testing the target directly is enough."** Target unit tests do not prove weaving, matching, precedence, or propagation. Integration tests through the real execution mechanism are needed, plus negative tests verifying unselected points.

## 11. End-of-Path Self-Assessment

Answer before viewing hints:

1. A program has 20 methods all recording latency. Under what conditions is this an AOP opportunity?
2. A pointcut selects by marker. How do you prove a method without the marker is **not** affected by advice?
3. Why can `target.foo()` and `proxy.foo()` exhibit different advice behavior?
4. If `around` accidentally invokes business logic twice, which operations are especially dangerous?
5. A method returns a future immediately, while the task runs five more seconds. Has "after returning" measured the full task duration?
6. When adding AOP to access control, how do you avoid mistakenly assuming every access path is protected?
7. Two pieces of advice have order A outside B vs. B outside A. Why can audit/latency results differ?

**Reference hints:**

1. When the same observability policy has consistent meaning, the selection set is clear, tests exist, and overhead is acceptable.
2. Add negative tests invoking that exact point through the real AOP mechanism, asserting no side effects; check whether markers are looked up on interfaces or implementations.
3. Proxies intercept only calls passing through them; direct target calls are not necessarily intercepted.
4. Payments, money transfers, non-idempotent writes, and event/notification emissions with side effects.
5. No, if advice wraps only the future-creating call; instrumentation at future completion is needed when the goal is measuring the full task.
6. Model authorization checks at trust boundaries and business invariants; test access paths rather than treating pointcuts as the sole defense.
7. Outer advice observes a different time span and state than inner advice; the definition of "success" can also differ before/after commit or retry.

## 12. How to Proceed After This Lesson

If you **cannot yet distinguish join point/pointcut/advice**, revisit Stage 2 and write three examples of your own. If you **cannot predict the Java output**, revisit Stages 4–5 to inspect proxies and actual call paths. If you **run the demo correctly yet do not know how to design systems**, study Stages 6–7 further: exceptions, advice ordering, async context, scope, and benchmarking.

Someone who has mastered AOP can explain both **where advice will run, where it will not run, and why**. That is the key transition from memorizing terminology to understanding mechanisms and applying them with control.
