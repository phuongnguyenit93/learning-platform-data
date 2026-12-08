# AOP Model Capabilities Depend on Language and Tooling

## 1. What to Understand First

**Aspect-Oriented Programming (AOP)** is a model for organizing behaviors that span many parts of a program into **aspects**, combining those behaviors at selected **execution points**. Concepts such as *join point*, *pointcut*, *advice*, *aspect*, and *weaving* help describe the goal. However, **there is no guarantee that every programming language or every AOP tool implements the exact same model completely**.

For instance, two tools that both allow "running code before a method" can differ fundamentally:

- One tool only intervenes when **callers invoke through a proxy**; a raw object called directly will not be intercepted.
- Another tool weaves behavior into **method bytecode**, so it can observe execution paths a proxy cannot see.
- One tool only supports **method execution**; another may additionally support **method call**, field access, constructors, or exception handling.
- One tool accepts static pointcuts at build time; another selects points using runtime information.
- One tool lets advice only observe; another allows modifying arguments, results, exceptions, or deciding whether to proceed to the target.

These are differences in **actual capabilities**, not merely differences in API names. To predict program behavior accurately, examine the exact language, tool, version, weaving time, configuration, and call paths.

**Lesson objective:** After studying, you will be able to analyze any AOP mechanism using a consistent set of questions: what points it observes, how it selects points, what advice can do, how it weaves code, where its limits lie, and how we prove actual runtime behavior.

## 2. Three Layers Determining AOP Capabilities

### 2.1. Programming Language Layer

Language characteristics establish the foundation for intervention:

- **Types and dispatch:** Interfaces, inheritance, virtual dispatch, static methods, private/final members, extension methods, overloads, and generics decide where a wrapper layer can act.
- **Reflection and metadata:** Can signatures, annotations, runtime types, or arguments be obtained? Do annotations persist at runtime or only during compilation?
- **Extension mechanisms:** Does the language have decorators, macros, metaprogramming, compile-time transforms, dynamic proxies, or code/bytecode manipulation APIs?
- **Error model:** Are exceptions, error-representing return types, cancellation, and cleanup observable or modifiable by advice?
- **Concurrency:** Threads, coroutines, async tasks, callbacks, event loops, and context propagation directly affect the meaning of before/after a join point.
- **Runtime and compiled code:** Bytecode can be transformed differently from native binaries or optimized/inlined code. A hook at source level does not necessarily exist identically at runtime.

The fact that a language permits a technique **does not mean a specific tool implements that technique**. For example, Java has annotations and reflection, yet declaring an annotation by itself does not run advice.

### 2.2. AOP Tool or Framework Layer

The tool defines the **join-point model**: the set of selectable execution points and selection forms. It also determines advice types, context passing, precedence, ability to instantiate aspects per object or control flow, and the weaving mechanism.

Do not extrapolate from a general concept to a concrete feature:

- "Has pointcuts" does not imply "can select every field access."
- "Has around advice" does not automatically guarantee modifying arguments or proceeding multiple times.
- "Has markers/annotations" does not guarantee the matcher checks the exact place the marker was declared.
- "Has proxies" does not mean "intercepts internal self-calls."
- "Has weaving" does not guarantee compatibility with all bytecode or every class-loading environment.

Look up capabilities in **the exact implementation being used**, then confirm with small experiments.

### 2.3. Configuration and Runtime Environment Layer

Even the same tool can behave differently depending on configuration:

- Has the aspect been registered and enabled in the right module?
- Do target classes pass through the configured classloader/transformer?
- Is the running artifact the one woven with the right version?
- Does the runtime allow instrumentation, module opening, or accessing needed metadata?
- Is the proxy handed to callers, or do callers still hold direct references to targets?
- Are advice ordering, instantiation mechanism, and aspect state specified?

Therefore, a claim "AOP supports X" is reliable only when completed as: **"Tool T, with configuration C and environment R, supports X at points Y, with limitation Z."**

## 3. Capability Map Across AOP Model Components

| Component | Capability question | Common differences |
| --- | --- | --- |
| **Join point** | Which events can be intervened at? | Method execution, method call, constructor, field get/set, exception handler, or only calls via wrapper. |
| **Pointcut** | What information selects those events? | Signature, name, package, type, marker, runtime object, control-flow context, or custom predicate. |
| **Advice** | When does it run and how deeply can it intervene? | Before, after-returning, after-throwing, finally, around; pure observation or allowed to alter contracts. |
| **Join-point context** | What does advice see? | Method name, target, caller, arguments, result, exception, metadata, runtime context. |
| **Weaving** | Where is behavior wired into the program? | Runtime proxy, source transform, build-time bytecode transform, load-time, runtime instrumentation. |
| **Aspect lifecycle** | How many instances exist, how long does state live? | Singleton, per target, per thread/context, or custom lifecycle models. |
| **Precedence** | If multiple aspects match the same point, in what order do they run? | Explicitly declared order, tool default, or unspecified order. |
| **Introduction** | Can types/interfaces/members be extended? | Some tools can introduce behaviors/members; many simple proxy mechanisms cannot. |
| **Tooling** | Can intervened code be debugged/inspected/verified? | Differs in source maps, bytecode inspection, match logging, traces, and compiler integration. |

Two tools may look equivalent on the row "Advice: before" yet differ completely on the row "Join point: field access." When evaluating AOP, compare **concrete capability rows**, not product labels.

## 4. Join-Point Model: The Most Fundamental Difference

### 4.1. Method Execution and Method Call Are Not Identical

Consider illustrative code:

```java
class ReportService {
    void generate() {
        save();
    }
    void save() {
        // save report
    }
}
```

- **Execution join point** of `save()`: the event when the body of `save` executes.
- **Call join point** of `save()`: the code point calling `save()`, here located inside `generate()`.

Some languages/tools distinguish the two kinds; some provide only one kind or a different abstraction. If advice attaches on the **caller** side, semantics and match count can differ from advice attached on the **callee** side. For instance, many places calling the same `save()` produce multiple *call* points, whereas an *execution* definition points to where the method runs.

Never write pointcut rules assuming the two events are the same.

### 4.2. Not Every Mechanism Sees Fields, Constructors, and Exception Handlers

Some join-point models can represent:

- Reading or writing a field.
- Object creation and/or constructor execution.
- Class initialization.
- Catching exceptions at a handler.
- Advice execution or other specialized events.

However, a **dynamic proxy implementing only method interfaces** does not automatically intercept `object.field = value`, `object.field` reads, constructor calls, or statements inside the target's method bodies. If an application needs those point kinds, look for a mechanism supporting them, and also evaluate the risks of code transformation.

### 4.3. Points Optimized Away or Existing Differently

Dynamic languages may allow replacing object attributes or wrapping functions at runtime, yet closures, built-in/native functions, module scopes, or binding rules can cause some call paths to bypass wrappers. Compiled languages can involve inlining, generic specialization, native code, and binary-transformation constraints.

Thus, the right question is not "does this language have AOP?", but **"For the needed execution point, where can this tool place a hook and what evidence confirms the hook triggers?"**

## 5. Pointcuts: Syntax, Expressiveness, and Evaluation Timing

A pointcut can use several categories of criteria:

| Criterion | Conceptual example | What to verify |
| --- | --- | --- |
| Static signature/type | Select `public` methods on an interface. | Does it recognize overloads, generic bridges, inherited methods? |
| Namespace/package/module | Select a group of operations in a module. | Can it exclude the module containing logging/advice itself to avoid recursion? |
| Metadata | Select methods annotated with `@Observed`. | Does metadata have runtime retention? Placed on interface or implementation? Inherited? |
| Runtime object | Select calls on objects of a subtype. | Does the tool support runtime type binding or check only static signatures? |
| Arguments/context | Select calls only in a certain context. | Can arguments be retrieved properly; is predicate evaluated before or after transforms? |
| Control flow | Select events occurring within the scope of an original call. | Are control-flow pointcuts and corresponding thread/async semantics supported? |

**Pseudocode** illustration, not syntax guaranteed by any engine:

```text
pointcut:
    execution(public method in package "storage")
    AND hasMarker("Observed")
    AND NOT insidePackage("instrumentation")
```

In a tool with only wrapper APIs, you must implement predicates yourself to select methods passing through wrappers. In a tool with a pointcut language, an equivalent expression can be declared if all needed matchers are available.

**Static and dynamic:** Parts of a condition may be resolved at build/weave time, whereas a condition depending on object instance or arguments must be checked at runtime. This split affects optimization potential, per-call overhead, and how expressions are read.

**Coverage:** Distinguish "the rule selects the right list of methods" from "every call to those methods goes through the hook." Especially in proxy models, accurate matching is still insufficient if call paths bypass the proxy.

## 6. Advice: Same Names, Different Intervention Powers

Familiar advice types include:

1. **Before:** runs before the selected point.
2. **After returning:** runs when that point returns normally.
3. **After throwing:** runs when that point exits via a matching error/exception.
4. **After/finally:** cleans up on exit through both success and error paths.
5. **Around:** wraps execution, typically providing a way to proceed into the inner part.

Some tools do not have all five types under those exact names; they may only provide wrappers/around and expect users to implement before, after, and error handling manually.

### 6.1. `proceed` Is a Capability to Investigate

In the around model, the operation often called `proceed` transfers control to the inner layer of the advice/target chain. Check carefully:

- Must it be called once, or can it be called zero/many times?
- May arguments be changed when forwarding?
- Can the return value be modified or replaced?
- Are exceptions propagated intact or wrapped?
- If advice itself fails, what error type does the caller observe?

Pseudocode example:

```text
around():
    started = monotonicClock()
    try:
        return proceed()
    finally:
        reportDuration(monotonicClock() - started)
```

This is a conceptual description. Function names, how results/exceptions are obtained, parameter passing, and `finally` semantics depend on the tool/language. Duration is measured accurately only when the hook wraps the exact **work span needing measurement**.

### 6.2. Why Does "Calling Multiple Times" Matter?

If retry advice retries by forwarding twice, an invoice-creation operation could create **two invoices**. That an AOP technique can do this does not mean it is business-correct. Permit retries only when idempotency, total timeout, retryable error classes, and deduplication are defined.

### 6.3. Non-Uniform Context Binding

Some APIs expose arguments, method name, receiver, caller, annotations, return value, and exception; other APIs provide only a callable to proceed. Data collected at **call** time can differ from data at **execution** time. Only rely on context fields whose support is contractually provided by the tool.

## 7. Weaving: Same Aspect, Different Execution Paths

### 7.1. Wrapping Calls via Proxy or Decorator

Diagram:

```text
client -> proxy/wrapper -> [advice] -> target.method()
client -----------------------------> target.method()
                                  (bypasses proxy)
```

This mechanism fits when object boundaries are clear and callers receive proxies instead of targets. With JDK dynamic proxies, proxies implement **interfaces**; the callback handler observes calls issued through the proxy. It does not edit the original class, does not automatically replace all references to the target, and does not automatically intercept `this.otherMethod()` calls inside the target.

Class-based proxies have a different scope because they usually depend on subclassing/overriding; `final`, `private`, and constructors must be examined specifically per mechanism.

### 7.2. Weaving into Source or Bytecode

A weaving tool can integrate advice into code at compile time, post-compile, at class-load time, or via a runtime instrumentation mechanism. Different timings lead to different build/test/deploy/debug workflows.

Verification questions:

- Which source/bytecode files were woven?
- Which modules and classloaders fall within scope?
- Can classes be loaded before the agent/transformer activates?
- Are optimized code, generated code, and dependencies inside the supported area?
- Is there a way to inspect bytecode or verify the list of actually selected join points?
- Does upgrading JDK/compiler/tool versions change the supported point set?

Do not assume automatic weaving is "stronger in every aspect." It can offer a wider join-point scope, yet build cost, debugging difficulty, bytecode compatibility requirements, and risk of modifying many modules are also higher.

### 7.3. Metadata Does Not Execute by Itself

Annotations/attributes are merely information. To produce behavior, there must be **a component reading metadata**, selecting interception points, and attaching advice. In Java, standard annotation processing mainly processes information during compilation and can generate files; it **does not by default rewrite the body of every method**. Doing that requires an appropriate transformation or weaving mechanism.

## 8. Comparing Technical Families

The table below is a **technical classification**, not a promise that every library in a family supports every property.

| Implementation family | Typically visible points | Mechanism | Notable limits |
| --- | --- | --- | --- |
| **Explicit wrapper/decorator** | Calls through wrapper. | Object calls another object with before/after logic. | Applies only where wrapper is explicitly used. |
| **Interface-based dynamic proxy** | Calls to interface methods through proxy. | Runtime creates proxy object and handler. | Direct target and self-calls do not automatically pass through handler; depends on interfaces. |
| **Class proxy/subclass** | Calls dispatchable through overridden/intercepted methods. | Representative class or subclass. | Depends on overriding, visibility, finality, construction, and runtime class generation. |
| **Source/AST transformation** | Source constructs recognizable by the tool. | Transforms program before/near compile time. | Compiler, syntax, and build-pipeline constraints. |
| **Bytecode weaving** | Join points expressible in bytecode and supported by tool. | Edits bytecode before or during loading/execution. | Bytecode format compatibility, classloaders, agent/build, and debugging. |
| **Runtime instrumentation** | Runtime points the instrumenter can intervene at. | Runtime transformer/hook. | Availability of instrumentation APIs; subject to permissions, startup, and class-loading constraints. |
| **Language-level decorator/macro/metaprogramming** | Functions, methods, or language constructs supporting wrapping/transform. | Built-in extension/semantics of language or library. | Coverage bounded by binding, call semantics, and implementation accessibility. |

**Be careful with the word "AOP":** A hand-written decorator or proxy can realize part of the AOP idea without becoming a full pointcut/weaving system. Conversely, a compiler tool may support join points rarely seen in proxies while not allowing arbitrary runtime behavior changes.

## 9. Java 17 Example — Proving One Capability and One Limit of JDK Dynamic Proxy

The program uses standard Java: interface `TaskApi`, target `TaskService`, `@Tracked` annotation on an interface method, and `InvocationHandler`. The handler only runs advice for calls to methods carrying the marker. This implementation illustrates a **tiny pointcut as a Java predicate** and **before/after** on proxied method invocations. It is **not** a general AOP engine.

Create file **`AopCapabilityDemo.java`**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AopCapabilityDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Tracked { }

    interface TaskApi {
        @Tracked
        String run(String id);
        String status();
    }

    static final class TaskService implements TaskApi {
        @Override
        public String run(String id) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("id required");
            }
            System.out.println("TARGET run " + id);
            return "DONE " + id;
        }

        @Override
        public String status() {
            System.out.println("TARGET status");
            return "READY";
        }
    }

    static TaskApi monitored(TaskApi target) {
        return (TaskApi) Proxy.newProxyInstance(
                TaskApi.class.getClassLoader(),
                new Class<?>[] { TaskApi.class },
                (proxy, method, args) -> invoke(target, method, args)
        );
    }

    static Object invoke(TaskApi target, Method method, Object[] args)
            throws Throwable {
        boolean selected = method.isAnnotationPresent(Tracked.class);
        if (selected) {
            System.out.println("ADVICE before " + method.getName());
        }
        try {
            Object result = method.invoke(target, args);
            if (selected) {
                System.out.println("ADVICE returning " + method.getName());
            }
            return result;
        } catch (InvocationTargetException ex) {
            if (selected) {
                System.out.println("ADVICE throwing " + method.getName());
            }
            throw ex.getCause();
        }
    }

    public static void main(String[] args) {
        TaskApi target = new TaskService();
        TaskApi proxy = monitored(target);

        System.out.println("CALLER " + proxy.run("T-17"));
        System.out.println("CALLER " + proxy.status());

        try {
            proxy.run("");
        } catch (IllegalArgumentException ex) {
            System.out.println("CALLER error " + ex.getMessage());
        }

        System.out.println("CALLER " + target.run("DIRECT"));
    }
}
```

Compile/run with JDK 17 or newer:

```bash
javac AopCapabilityDemo.java
java AopCapabilityDemo
```

Standard output:

```text
ADVICE before run
TARGET run T-17
ADVICE returning run
CALLER DONE T-17
TARGET status
CALLER READY
ADVICE before run
ADVICE throwing run
CALLER error id required
TARGET run DIRECT
CALLER DONE DIRECT
```

### What the Program **Actually** Proves

1. **Method interception at the interface boundary:** `proxy.run(...)` passes through the handler. This is a capability of objects created by `Proxy.newProxyInstance`.
2. **Metadata-based point selection:** The handler receives the `Method` from the interface call and checks `@Tracked`. `status()` still goes through the handler yet does not trigger the `ADVICE` lines.
3. **Success/error path observation:** When `run` returns normally, the handler prints `returning`; when the target throws `IllegalArgumentException`, reflective invocation wraps it in `InvocationTargetException`; the handler unwraps the cause and prints `throwing`, while the caller receives the original error.
4. **Direct calls bypass the mechanism:** `target.run("DIRECT")` runs business logic with no `ADVICE`. This proves call path matters more than whether an interface method has an annotation.
5. **Marker sits on the interface:** Moving the annotation solely to the implementation causes `method.isAnnotationPresent(Tracked.class)` in the example not to find the annotation on the implementation method automatically. Which point gets selected depends on how the matcher is written.

### What the Example **Does Not** Prove

- Does not prove interception of constructors, field access, `private` methods, or internal calls on `this`.
- Does not prove capabilities of class proxies or bytecode weaving.
- Has no pointcut DSL, general `proceed`, complete join-point context, aspect precedence, or varied lifecycles.
- Does not provide durable auditing, security, safe retries, or cross-async tracing.
- Does not prove overhead is large or small; measure on the corresponding workload.

**Useful exercise:** Add a method without the marker, call it through the proxy and verify no advice prints; add the marker to the interface method and call again; try calling the target directly. From these three checks, write a **positive/negative matrix** for your exact call path.

## 10. Differences in Types, Inheritance, and Metadata

### 10.1. Visibility, Finality, and Inheritance

With mechanisms that create subclasses to override methods, methods that cannot be overridden cannot be intercepted via ordinary overriding. With interface proxies, scope is methods expressible on the implemented interfaces. With bytecode weaving, the interceptable point set can differ; **never apply one implementation family's rules to another family**.

In Java, a call can hit an inherited method, an overridden method, a compiler-generated bridge method, or another overload. Where metadata is attached, which `Method` object the matcher inspects, and which body the JVM dispatches to are separate questions.

### 10.2. Annotation Retention and Declaration Location

A marker used for runtime pointcut selection is useful only if required metadata remains readable at runtime or was processed earlier by the tool. In Java, `RetentionPolicy.RUNTIME` lets reflection APIs read annotations at runtime; `SOURCE` and `CLASS` have different meanings. Annotating a method on an interface **does not guarantee** it automatically appears as an annotation on the implementation when reflection inspects another object. A tool may build a smarter matcher, yet that is a **tool decision**.

### 10.3. Generics and Bridge Methods

The compiler can generate *bridge* methods to preserve dispatch after type erasure. A matcher relying on raw signatures might see a method different from the source signature a developer imagines. Tools typically have dedicated strategies for handling bridge, synthetic, inherited, and overridden methods. When interception scope is critical, test real generics and inheritance scenarios instead of inheritance-free examples only.

## 11. Multiple Aspects: Ordering, Scope, and State

### 11.1. Advice Order Can Change Meaning

Two around-style advice definitions can nest:

```text
A.before
    B.before
        target()
    B.after
A.after
```

If A/B are swapped, timing advice may include or exclude another advice's work. With retry, measuring outside the retry loop gives **total duration**, while measuring inside can give **per-attempt duration**. With auditing or transactions, ordering can decide whether "success" is logged before or after an operation commits.

Ordering must be confirmed via the tool's *precedence/order* feature and test cases, not left to accidental ordering in configuration.

### 11.2. Aspect Lifecycles Can Differ

One model provides singleton aspects sharing state across all calls; another supports instances per target or per control flow. Mutable state in singleton aspects must be protected against races. Per-object aspects have different lifecycle rules, usable only when explicitly supported by the tool.

Terms like *per-object* and *per-control-flow* describe **options available in some technologies**, not mandatory parts of every AOP system.

### 11.3. Aspects Can Cause Recursion/Reentrancy

Suppose advice logs via a method that itself lies inside the pointcut set. Logging can trigger advice again, causing unintended recursion. Selection boundaries and excluding instrumentation modules matter more than renaming advice. If a tool supports control-flow selection expressions, also understand nesting semantics and asynchronous tasks.

## 12. Async, Exceptions, and Runtime Context: Where Models Are Misunderstood

### 12.1. "After Returning" Differs from "Work Completed"

A method may return a `Future`, promise, or handle very quickly and finish work later. After-returning advice on the call **only knows the call returned the handle**, unless the tool provides hooks aligned with task-completion semantics.

To measure total duration or final errors, observe task completion rather than merely handle creation time. On coroutines/event loops, suspend/resume moments may also require dedicated hooks.

### 12.2. Thread-Local Context Does Not Automatically Follow Every Task

Many systems store correlation IDs, trace context, or auth data per thread. If work switches to another thread or callback, context may not automatically travel along. An AOP engine with method hooks does not guarantee propagating context across schedulers. Inspect the concurrency model, propagation policy, cleanup, and cancellation paths.

### 12.3. Exceptions Can Be Wrapped or Changed in Type

Java reflective invocation can wrap target exceptions in `InvocationTargetException`, as shown above. Wrappers, coroutines, or tasks also have distinct error representations. Advice intending to "preserve errors" must handle the exact abstraction without swallowing errors or inadvertently turning errors into success.

If advice itself throws an exception inside `finally`, it can mask the original exception. For logging/metrics, decide fail-open vs. fail-closed based on the contract; for mandatory auditing or authorization checks, this decision directly impacts correctness and requires explicit design.

## 13. Verifying Tool Capabilities with a Matrix, Not Slogans

A rigorous AOP verification has **two dimensions**: join-point kind and call path. For example:

| Test | Question to prove |
| --- | --- |
| Selected method via proxy | Does advice run once, in the right order? |
| Unselected method via proxy | Does advice truly not run? |
| Direct call to target | Is the handler bypassed as expected? |
| Target calls another method on itself | Does self-invocation cross the hook per the chosen mechanism? |
| Overloaded/overridden/inherited method | Does matcher resolve the right signature and metadata? |
| Private/final/static method | Does that point belong to the actual join-point model? |
| Constructor or field access | Does the mechanism support this join-point kind? |
| Target throws exception | Which advice runs; does caller get original or transformed error? |
| Multiple aspects match together | Is ordering fixed and faithful to the contract? |
| Asynchronous task | Is advice observing invocation or actual completion events? |
| Different runtime/classloader | Is the hook truly installed in the artifact being deployed? |
| High load or recursion | Does advice cause overhead, infinite loops, context leaks, or data exposure? |

Not every row has to be "yes." A sound design may **intentionally not support** certain points. The goal of testing is matching the **declared contract**, not forcing a small mechanism to do everything.

### Mechanism Selection Checklist

Before adopting an AOP tool into a project, answer in sequence:

1. **What policy needs separating?** Is it genuinely shared technical behavior, or a business decision that should stay explicit?
2. **Which join-point kinds are needed?** Method execution/call, constructors, field access, error handling, or async task completion?
3. **What must pointcuts express?** Signatures, markers, runtime types, arguments, control-flow context?
4. **What authority does advice have?** Observation only, modifying input/output, retrying, blocking, or creating side effects?
5. **Where does weaving sit?** Interface wrapper, class proxy, build tool, classloader, or runtime agent?
6. **Which limits matter?** Self-calls, method visibility, modules/classloaders, reflection, generic bridges, native runtimes?
7. **What about ordering and state?** Are precedence, lifecycle, concurrency, exceptions, and cleanup covered by a contract?
8. **Can it be proved?** Positive tests, negative tests, integration tests across real pipelines, and appropriate benchmarks?

If the solution only needs wrapping a few objects, decorators/interface proxies may be enough and easy to control. If deeper interception points are required, evaluate specific weaving capabilities alongside testing, build, and maintenance costs. If a policy alters business decisions, an explicit domain policy or workflow may be preferable to an aspect.

## 14. Advanced Analysis Scenarios

### Scenario A — Timing Data Persistence Through an Interface

**Requirement:** Every call to the storage interface through the application layer must record latency without modifying return values. **Approach:** Use a wrapper/proxy if call paths are controlled and non-wrapper paths are excluded. **What to prove:** All callers use the wrapped object, exceptions are preserved, and overhead is acceptable.

### Scenario B — Need to Intervene When Writing a Field

**Requirement:** Check a state-change event immediately when a field write occurs. **Limitation:** Standard interface dynamic proxies cannot intercept direct field writes. **Approach:** Best may be redesigning to explicit setters/domain methods; if field-access AOP is needed, use a tool supporting that join point and test on actual bytecode. Do not deduce capability from the keyword "AOP."

### Scenario C — Wanting an Aspect to Guard Every Data Access Path

**Requirement:** No unauthorized access may get through. **Risk:** A branch calling the target directly, a method not matching the pointcut, or an unwoven module can bypass the policy. **Approach:** Place permission checks at trusted boundaries and domain invariants; AOP may add technical checks at proven points, yet must not be assumed the sole defense layer.

### Scenario D — Timing an Asynchronous Job

**Requirement:** Measure from task submission until the task actually completes. **Limitation:** Advice wrapping a `Future`-returning method may measure only task creation/scheduling time. **Approach:** Observe task/future completion via an appropriate abstraction; separately define timeout, cancellation, exceptions, and context propagation.

### Scenario E — Targeting Many Methods Sharing a Marker

**Requirement:** Attach a policy to methods declaring a marker. **What to check:** Marker on interface vs. implementation, retention, annotation-lookup mechanism, inherited/overridden methods, and name/signature changes after refactoring. If the matcher fails to locate metadata properly, the aspect may not run even though source appears thoroughly annotated.

## 15. Common Misconceptions

**"The definition of AOP includes field join points, so my AOP tool must have them too."** False: the join-point set is part of a tool's capabilities.

**"Adding an annotation is enough for a method to be intervened."** False: annotations are just metadata; you need a matcher and a behavior-combination mechanism.

**"Proxies intercept every method with the same name."** False: examine call paths, interface/class proxies, visibility, dispatch, and method selection.

**"Weaving means everything is intervened."** False: weaving still has supported point sets, artifact/classloader scopes, and specific configurations.

**"After a method returns means the async job is done."** False for methods returning handles to future work, unless a dedicated completion hook exists.

**"If direct target tests pass, advice will also run right."** False: testing AOP requires using the real mechanism, covering both selected and excluded cases.

**"An aspect worked in a demo so it is safe for the whole app."** False: multiple aspects, side effects, concurrency, exceptions, error handling, and runtime cost must be verified separately.

## 16. Self-Assessment Questions

1. Two tools both have before advice, yet only one can intercept constructors. Which component of the AOP model accounts for this difference?
2. Why can calling `method.isAnnotationPresent` on an interface `Method` give a different result when the marker is placed only on the implementation?
3. A `TaskService` is wrapped in a proxy, yet another place still keeps `new TaskService()` and calls it directly. What happens to the proxy's advice?
4. Why is it necessary to distinguish method call from method execution when writing pointcuts?
5. An around advice measures a `Future`-returning method at 2 ms, while the job takes 5 seconds. What does the 2 ms measurement reflect?
6. A tool supports bytecode weaving. Can you conclude with certainty that it intercepts every field read and every constructor? Why?
7. If advice logs via a method selected by its own pointcut, what risk arises?
8. Which tests are needed before declaring that a policy sufficiently covers all intended execution points?

**Suggested answers:** (1) The join-point model. (2) Runtime matchers receive a specific `Method`; metadata does not automatically transfer from implementation methods to interface methods or vice versa. (3) Direct calls bypass the proxy. (4) They are two event/hook-placement kinds with different semantics. (5) Task invocation/scheduling time, not necessarily completion time. (6) No; verify join-point kinds, bytecode scope, versions, and configuration. (7) Reentrant/recursive advice may loop infinitely. (8) Positive/negative paths, direct calls, self-calls, errors, multiple aspects, async, weaving config, and benchmarks per requirements.

## Conclusion

The AOP model provides a **shared conceptual language** for discussing concerns, aspects, join points, pointcuts, advice, and weaving. Yet **execution capability** does not come from definitions alone; it emerges from the intersection of language traits, tool techniques, and runtime environment. Understanding these limits helps you choose the right technique, control impact scope, and avoid projecting onto a small proxy capabilities that exist only in another weaving tool. Before trusting that an aspect will run, identify **which points are supported, which call paths pass through the hook, which matcher is used, and which tests prove it**.