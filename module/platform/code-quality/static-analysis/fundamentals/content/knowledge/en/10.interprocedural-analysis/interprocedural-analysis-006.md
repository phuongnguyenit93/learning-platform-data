# Polymorphic Calls, Callbacks, Lambdas, and Overridden Methods

In Java static analysis, you cannot inspect each method in isolation and assume every call `x.execute()` leads to a single method body. An interface-typed variable can point to multiple implementing classes; a lambda can be created in one place and invoked in another; a callback can run after the registering method has already returned. Tools must connect call sites to **possible call targets** and propagate facts across method boundaries.

This lesson belongs to the **Interprocedural Analysis** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. Its goal is to explain *polymorphic dispatch*, *overriding*, callbacks, lambdas, and method references in Java source and bytecode analysis. These mechanisms underlie control-flow analysis, data-flow analysis, abstract interpretation, bug detection, and security risk detection, while explaining many warnings and false positives in IDE, build, and CI.

## 1. What Does the Call Graph Connect?

A **CFG** (*Control-Flow Graph*) represents execution paths **inside** a method. A **call graph** represents which methods **may** call which methods. **Interprocedural analysis** combines the call graph with CFGs and data states to reason across multiple method bodies.

~~~java
final class MathService {
    static int twice(int value) {
        return value * 2;
    }

    static int compute(int input) {
        int doubled = twice(input);
        return doubled + 1;
    }
}
~~~

Simple call graph:

~~~mermaid
flowchart LR
    C["MathService.compute(int)"] --> T["MathService.twice(int)"]
~~~

At `twice(input)`, the **caller** is `compute`, the **callee** is `twice`, and the line containing the call is the **call site**. The state of argument `input` passes to parameter `value`, while the return value of `twice` flows back to `doubled`. An analysis aiming to determine what `compute` returns may need to cross this call.

| Term | Meaning | Example |
| --- | --- | --- |
| **Caller** | Method performing the call | `MathService.compute` |
| **Callee** | Method that may be called | `MathService.twice` |
| **Call site** | Specific call location | `twice(input)` |
| **Call edge** | Edge caller → callee | `compute → twice` |
| **Actual argument** | Value passed at the call site | `input` |
| **Formal parameter** | Receiving parameter in the callee | `value` |
| **Return flow** | Value flow back to the caller | Result `value * 2` assigned to `doubled` |

A call graph in static analysis is generally an **approximation of the set of calls that may occur**, not a log of executed calls. It can contain edges that never occur in production, or miss edges when the tool does not fully model the runtime/framework.

## 2. How Does Overriding Differ from Overloading?

Two Java concepts often confused yet affecting analysis differently:

- **Overriding:** a subclass or interface-implementing class supplies its own implementation of an overridable instance method. When called through a superclass/interface reference, the target can depend on the receiver's **runtime** type.
- **Overloading:** multiple methods share a name with different parameter lists. Overload signature selection is resolved at **compile time** using declared types and overload rules, not re-selected at runtime based on argument classes.
- **Static method hiding:** a `static` method in a subclass can hide a superclass `static` method, yet that is not dynamic overriding.

~~~java
class Formatter {
    String format(String value) {
        return "base:" + value;
    }

    String format(int value) {         // Overloading
        return "number:" + value;
    }
}

class UpperFormatter extends Formatter {
    @Override
    String format(String value) {      // Overriding
        return value.toUpperCase();
    }
}

class Example {
    static String run() {
        Formatter f = new UpperFormatter();
        return f.format("hello");
    }
}
~~~

The compiler selects signature `format(String)` because argument `"hello"` is a `String`. At runtime, `f` points to `UpperFormatter`, so `UpperFormatter.format(String)` executes and the result is `"HELLO"`.

**Verification rule:** static types dictate which methods *are legal to call* and which signature is selected; the receiver's runtime type can decide *which method body executes* for polymorphic calls.

### Not Every Call Uses Dynamic Dispatch

| Form | Example | How is the target determined? |
| --- | --- | --- |
| Ordinary instance method | `f.format("x")` | Can dispatch to an overriding method on the runtime class |
| Interface call | `policy.normalize(x)` | May have multiple implementations |
| `static` method | `Math.abs(x)` | Not overridden by runtime type |
| Constructor | `new UpperFormatter()` | Constructors are not overridden |
| `private` method | Call to a private method | Cannot be overridden by subclasses |
| `final` method | Call to a final instance method | Has no valid overriding implementation |
| `super` call | `super.format("x")` | Uses a special invocation mechanism to the appropriate superclass implementation |

Fields in Java likewise lack dynamic overriding dispatch like instance methods. During analysis, never equate field hiding with method overriding.

## 3. Core Example: One Call Site, Multiple Callees

Consider an interface and two implementations:

~~~java
interface NamePolicy {
    String normalize(String raw);
}

final class DefaultPolicy implements NamePolicy {
    @Override
    public String normalize(String raw) {
        return raw == null ? "guest" : raw.trim();
    }
}

final class StrictPolicy implements NamePolicy {
    @Override
    public String normalize(String raw) {
        return raw.trim();
    }
}

final class NameService {
    static int length(String input, NamePolicy policy) {
        String normalized = policy.normalize(input);
        return normalized.length();
    }
}
~~~

At call site `policy.normalize(input)`, the static type of `policy` is `NamePolicy`, yet the receiver may be `DefaultPolicy` or `StrictPolicy`. Without further constraints, the callee set may include:

~~~text
DefaultPolicy.normalize(String)
StrictPolicy.normalize(String)
~~~

~~~mermaid
flowchart TD
    CALL["NameService.length(input, policy)"] --> DISP{"policy.normalize(input)"}
    DISP --> DEF["DefaultPolicy.normalize"]
    DISP --> STRICT["StrictPolicy.normalize"]
    DEF --> RET["Return value to normalized"]
    STRICT --> RET
    RET --> USE["normalized.length()"]
~~~

The diagram includes return arrows to **illustrate result flow**; a pure call graph typically contains only edges from caller to callee. Interprocedural data-flow analysis adds parameter, return, and exception connections.

### Same API, Two Behaviors

~~~java
int a = NameService.length(null, new DefaultPolicy()); // Returns 5
int b = NameService.length(null, new StrictPolicy());  // Throws NPE
~~~

In the first case, `DefaultPolicy.normalize(null)` returns `"guest"`, so `a == 5`. In the second case, `StrictPolicy.normalize(null)` calls `raw.trim()` when `raw == null`, throwing `NullPointerException` **inside the callee**. `normalized.length()` in the caller never executes along that error path.

This is why tools must identify the right **implementations** before drawing conclusions about values and exception possibilities.

### Three Distinct Locations That Can Fail

| Location | Analysis question | Consequence if answer is "may be null" |
| --- | --- | --- |
| Receiver `policy` at call site | Can `policy` be null? | NPE immediately when invoking `policy.normalize(...)` |
| `raw` inside `StrictPolicy` | Can the parameter received from `input` be null? | NPE at `raw.trim()` |
| `normalized` after normal return | Can the callee return null? | NPE at `normalized.length()` |

Both implementations in this example **return non-null on normal completion**, yet the interface does not guarantee every future implementation will do so. If a plugin can supply another implementation returning `null`, that possibility must be modeled under open-scope analysis.

Never confuse **the callee throwing an exception before returning** with **the callee returning null and causing an error in the caller**.

## 4. How Do Tools Determine the Callee Set?

Just because an interface has multiple implementations does not mean all of them can reach every call site. Target analysis must define scope and evidence.

### Class Hierarchy Analysis (CHA)

**CHA** uses the class/interface hierarchy and implementations compatible with the invoked signature. It is relatively easy to apply, yet can add targets **never instantiated or unreachable in the real program**.

For example, if `StrictPolicy` is on the classpath while the application actually instantiates only `DefaultPolicy`, CHA may still include `StrictPolicy.normalize` in some call sites' callee sets. This can cause nullness analysis to over-warn.

### Rapid Type Analysis (RTA)

**RTA** relies on the type hierarchy together with the set of classes **instantiated in reachable code**. If within a closed analysis scope only `new DefaultPolicy()` appears, RTA can narrow the target set accordingly.

However, if the application uses reflection, plugins, DI, or dynamic class loading, not seeing `new StrictPolicy()` in the current source **does not prove** a `StrictPolicy` instance cannot exist at runtime. RTA requires assumptions about entry points and analysis scope.

### Points-To / Alias Analysis

**Points-to** analysis computes the set of allocation sites or abstract objects a reference may point to:

~~~java
NamePolicy policy;
if (strict) {
    policy = new StrictPolicy();
} else {
    policy = new DefaultPolicy();
}
NameService.length(input, policy);
~~~

At the call site, `policy` may point to instances of either class. If the analysis has proof that `strict == false` along the studied path, the target set narrows to `DefaultPolicy`.

When references pass through fields, collections, factories, or multiple methods, tools must also track **alias** relations and heap state to identify which implementations may be used.

| Approach | Primary info | Trade-off |
| --- | --- | --- |
| CHA | Inheritance/interface tree | Fast, may produce many extra edges |
| RTA | Types instantiated in reachable code | Narrower when closed-world scope is complete |
| Points-to | Objects/allocation sites a reference may point to | More precise in many cases, higher cost |
| Context-sensitive | Specific calling contexts | Reduces merging facts from distinct callers |
| Path-sensitive | Branch conditions per path | Narrows targets/facts, easily increases state count |

Methods can be **combined**. An analyzer may update the call graph to a fixed point: newly reachable methods reveal more instantiated classes, and new classes expose additional virtual targets.

## 5. Callbacks: Registered in One Place, Executed in Another

A **callback** is behavior passed to another component so that component can invoke it upon specified events or conditions. In Java, a callback can be an interface instance, anonymous class, lambda, or method reference.

Self-contained example:

~~~java
import java.util.ArrayList;
import java.util.List;

@FunctionalInterface
interface MessageHandler {
    void onMessage(String text);
}

final class EventBus {
    private final List<MessageHandler> handlers = new ArrayList<>();

    void subscribe(MessageHandler handler) {
        handlers.add(handler);
    }

    void publish(String text) {
        for (MessageHandler handler : handlers) {
            handler.onMessage(text);
        }
    }
}

final class Client {
    static void register(EventBus bus) {
        bus.subscribe(message -> {
            System.out.println(message.trim());
        });
    }
}
~~~

A usage sequence:

~~~java
EventBus bus = new EventBus();
Client.register(bus); // Registers only, does not call trim()
bus.publish(null);    // Invokes callback; trim() on null throws NPE
~~~

`Client.register` creates a lambda and passes it to `EventBus.subscribe`. The lambda body runs only when `EventBus.publish` iterates `handlers` and calls `handler.onMessage(text)`.

~~~mermaid
flowchart TD
    R["Client.register(bus)"] --> S["EventBus.subscribe(callback)"]
    S --> STORE["Store callback in handlers"]
    P["EventBus.publish(text)"] --> LOOP["Iterate handlers"]
    LOOP --> INVOKE["handler.onMessage(text)"]
    INVOKE --> L["Lambda body in Client.register"]
    L --> TRIM["message.trim()"]
~~~

Key point: **where a callback is registered is not where the callback executes**. To detect the NPE here, the call graph and data-flow analysis must connect `publish(null) → handler.onMessage(null) → lambda → trim()`.

Following only `register → subscribe` without modeling the `onMessage` invocation misses the bug path. In real frameworks, the code triggering the callback may live in a library, container, or generated code whose bodies the tool does not have.

### Timing and Invocation Count of Callbacks

| Question | Depends on |
| --- | --- |
| Does the callback run immediately? | Synchronous callback API, event registration, or scheduling |
| Is the callback guaranteed to be invoked? | Events, registration state, cancellation, or rejection |
| Can the callback run multiple times? | Subscription design, event loops, retries |
| Which thread runs the callback? | Framework, executor, and threading contracts |
| Where do callback arguments come from? | Events, HTTP, files, task results, or internal data |

Never assume every callback runs exactly once, synchronously, or on the same thread. Mismodeling invocation timing can produce false positives or miss shared-state bugs.

## 6. Lambdas and Functional Interfaces

A **lambda expression** supplies the implementation for the functional method of a **functional interface** per Java rules.

~~~java
import java.util.function.Function;

Function<String, Integer> length = text -> text.length();
int n = length.apply("Java"); // n = 4
~~~

`text -> text.length()` creates a function value. Calling `length.apply("Java")` triggers the lambda body. If `length.apply(null)` is called, the lambda dereferences `text == null` and can throw NPE.

When building a call graph, the tool must connect `Function.apply` on that specific functional object to the lambda behavior it carries, rather than stopping at the interface name `Function`.

### Method References

A **method reference** uses an existing method as the implementation for a functional interface:

~~~java
import java.util.function.Function;

Function<String, String> clean = String::trim;
String result = clean.apply("  Java  "); // "Java"
~~~

`String::trim` here is an **unbound-receiver** instance method reference. The argument to `apply` becomes the receiver of `trim()`. Calling `clean.apply(null)` causes `trim()` to throw NPE.

Other method reference kinds include static methods such as `Integer::parseInt`, instance methods on a bound receiver, or constructor references such as `ArrayList::new`. Analysis must resolve the target and corresponding argument/receiver binding.

### Lambdas and Anonymous Classes Are Not Completely Identical

~~~java
MessageHandler handler = new MessageHandler() {
    @Override
    public void onMessage(String msg) {
        System.out.println(msg.trim());
    }
};
~~~

Comparable lambda form in purpose:

~~~java
MessageHandler handler = msg -> System.out.println(msg.trim());
~~~

Both create behavior callable via `onMessage`, yet one must not assume identical semantic details. The scope of `this`, name capture rules, object identity details, and bytecode representation can differ. Tools must follow Java semantics rather than merely scanning for a `lambda` keyword.

## 7. Capture Does Not Mean Immutable

A lambda can capture `final` or **effectively final** local variables:

~~~java
String prefix = "event:";
MessageHandler handler = msg -> System.out.println(prefix + msg);
~~~

Here `prefix` is not reassigned. However, if a lambda captures a reference to a **mutable object**, the object's contents can still change:

~~~java
StringBuilder builder = new StringBuilder("A");
Runnable task = () -> System.out.println(builder.toString());
builder.append("B");
task.run(); // Prints "AB"
~~~

Local variable `builder` keeps the same reference; the internal state of the `StringBuilder` object changes. Interprocedural analysis must consider **aliasing** and **heap effects** when reasoning about data read by a lambda.

If a callback runs on another thread, shared data is also subject to synchronization and the Java Memory Model. A single-threaded CFG cannot prove every read sees the same state.

## 8. Lambdas via Stream and Executor

### Stream: Intermediate Operations Are Typically Lazy

~~~java
import java.util.List;

List<String> names = List.of(" An ", " Binh ");
var pipeline = names.stream().map(s -> s.trim());
List<String> cleaned = pipeline.toList();
~~~

`map(s -> s.trim())` is an **intermediate** operation in the Stream API and is normally evaluated **lazily**. The terminal operation `toList()` triggers pipeline evaluation according to the applicable contract.

`Stream.toList()` was added in Java 16; older Java projects may use `collect(Collectors.toList())`. Behavior per lambda also depends on the terminal operation, short-circuiting, valid optimizations, and parallel execution mode. Therefore, never assume every lambda registered in a pipeline executes for every element.

### Executor: Callbacks May Run at Another Time or on Another Thread

~~~java
import java.util.concurrent.Executor;

static void schedule(Executor executor, String value) {
    executor.execute(() -> System.out.println(value.trim()));
}
~~~

A `Runnable` is passed to `Executor.execute`. Depending on the implementation, the task may run immediately, on another thread, or be rejected per contract. The `Executor` interface itself does not mandate that every implementation is asynchronous.

If `value` is `null`, the NPE occurs **when the Runnable body actually runs**. A tool ignoring callbacks can miss the bug; a tool assuming the wrong execution order can emit infeasible warnings.

| Code pattern | When does the behavior execute? |
| --- | --- |
| `policy.normalize(x)` | When the call site runs and dispatch selects a target |
| `bus.subscribe(handler)` | `subscribe` registers; callback runs when something invokes it |
| `Function f = x -> ...` | When its functional method such as `f.apply(...)` is called |
| `String::trim` | When the method reference is invoked through the functional interface |
| `stream.map(lambda)` | When the pipeline is evaluated per terminal operation and contract |
| `executor.execute(runnable)` | When the executor runs `Runnable.run()`, potentially on another thread |

## 9. Propagating Facts Across Calls

Interprocedural analysis must track multiple data channels:

1. **Actual → formal parameter:** `input` in `NameService.length` passes to `raw` of `normalize`.
2. **Callee → return value:** normal `return` value of `normalize` is assigned to `normalized`.
3. **Object side effects:** callee may mutate fields, arrays, collections, or objects also referenced by the caller.
4. **Exceptions:** callee may not return normally; caller may catch or re-propagate exceptions.
5. **Callback interaction:** calls may occur in another method after a function value is stored or forwarded.

Java passes parameters **by value** (*pass-by-value*). For reference types, the reference value is copied, yet copies can point to the same object. Thus a callee cannot make a caller's local reference variable point to a different object merely by reassigning its parameter, yet it can still mutate the contents of a shared object.

### Method Summaries

To avoid re-analyzing the same callee on every invocation, tools can store a **method summary** capturing preconditions, outcomes, side effects, and exceptions.

Conceptual summary example:

~~~text
DefaultPolicy.normalize(raw):
    - raw may be null
    - on normal return: result is NON_NULL

StrictPolicy.normalize(raw):
    - if raw == null: may throw NullPointerException
    - on normal return: result is NON_NULL
~~~

This summary is derived from the example, not the exact output of a specific tool. Real summaries may be represented as fact-transfer rules, contracts, annotations, or other abstract formulas.

### Context Sensitivity

~~~java
NameService.length("Alice", new StrictPolicy());
NameService.length(null, new StrictPolicy());
~~~

These two call sites have different contexts. A **context-insensitive** analysis merges them and may see parameter `raw = MAYBE_NULL` throughout `StrictPolicy.normalize`, causing an unnecessary warning at the `"Alice"` call. A **context-sensitive** analysis separating caller contexts can yield more precise results.

Costs must be balanced: more contexts, more polymorphic targets, and more branches create more states to compute. Context sensitivity alone will not eliminate all false positives if heap, library, or control-flow models remain insufficient.

## 10. Taint and Security Across Polymorphic Callbacks

A security risk often follows **source → propagation → sink**:

- **Source:** potentially untrusted data origin, such as an HTTP parameter.
- **Propagation:** assignments, parameter passing, callbacks, field writes, returns, or string concatenation.
- **Sink:** sensitive operation, such as executing SQL or OS commands.

The snippet below illustrates a callback registered as a query handler:

~~~java
@FunctionalInterface
interface QueryAction {
    void accept(String value);
}

static void registerSearch(SearchFramework framework,
                           QueryAction action) {
    framework.onSearch(action);
}

// At configuration site:
QueryAction action = value -> {
    String sql = "SELECT * FROM users WHERE name = '" + value + "'";
    statement.executeQuery(sql);
};
registerSearch(framework, action);
~~~

`SearchFramework` and `statement` are application-provided objects; this snippet **illustrates call flow**, not a standalone compilable program.

To report SQL injection with sound evidence, the tool needs to understand:

1. The framework can call `QueryAction.accept` when a search event occurs.
2. `value` may originate from an untrusted source.
3. Untrusted data is concatenated into SQL syntax.
4. `executeQuery` is a query-execution sink according to the API model and receiver type.

If the callback edge is missing, the source-to-sink path **breaks**, causing a false negative. If the tool assumes callbacks always receive untrusted data when the real API guarantees proper transformation, it can emit spurious warnings.

With JDBC, the appropriate fix is normally **PreparedStatement** and placeholders/bound parameters rather than concatenating user values directly into SQL. Neither the presence of an interface nor variable naming suffices to decide whether a path is dangerous.

## 11. How Java Source and Bytecode Represent Calls

Tools reading `.java` files can leverage the AST, lambda syntax, and type resolution. Tools reading `.class` files see JVM instructions, the constant pool, method linkage, and metadata retained after compilation.

| JVM instruction | General meaning | Analysis implication |
| --- | --- | --- |
| `invokevirtual` | Instance call with virtual dispatch | Target may be an override on the runtime receiver |
| `invokeinterface` | Call via an interface | Must consider possible implementations |
| `invokestatic` | Static method call | Target usually determined directly |
| `invokespecial` | Special calls: constructors, `super`, and JVM-specified cases | Does not dispatch like ordinary virtual calls |
| `invokedynamic` | Call site linked via bootstrap method | Common Java compilers use it for lambdas/method references |

**Not every `invokedynamic` is a lambda**, and not all compilers/JDKs are guaranteed to represent lambdas in the exact same form. Analyzers must inspect bootstrap data and appropriately model generated targets.

Compilers may also generate **bridge methods** for generics or covariant return types. Ignoring bridge methods or misresolving their targets can make a bytecode call graph have extra, missing, or mislinked targets. Source origin and line numbers in `.class` files depend on retained debug attributes/metadata.

## 12. Reasons a Call Graph Can Be Incomplete

Several Java/runtime mechanisms can make calls hard to determine from visible code alone:

- **Reflection:** `Class.forName`, `Method.invoke`, and names taken from configuration.
- **Dependency injection:** containers can instantiate implementations, invoke lifecycle hooks, or trigger listeners.
- **ServiceLoader and plugins:** implementations chosen/loaded at runtime.
- **Dynamic proxies and generated code:** calls forwarded through proxies, invocation handlers, or generated classes.
- **Native code:** behavior body may not reside in the analyzed Java source/bytecode.
- **Dynamic class loading:** classes may lie outside the initially scanned class set.
- **Framework callbacks:** framework invokes handlers while the framework's own code is outside the analysis scope.

Under a **closed-world** assumption, the tool treats known classes and entry points as complete. This helps narrow targets, yet is trustworthy only when aligned with deployment reality. Under **open-world**, one must acknowledge classes/implementations can exist outside the observed scope.

For instance, when checking a public library accepting a `NamePolicy` parameter, one cannot assume only the two implementations inside the library source exist. Applications using the library can supply their own implementations.

## 13. False Warnings and Missed Bug Paths

### False Positive from Extra Targets

Suppose in a closed application, it is proved that only `DefaultPolicy` is instantiated and passed to `NameService.length`. If CHA still retains `StrictPolicy.normalize` as a target, an NPE warning from `StrictPolicy`'s branch may be a **false positive**.

To conclude this, inspect classpath, factories, dependency injection, reflection, and all instantiation paths—not just whether a `new StrictPolicy()` line appears in one file.

### False Negative from Missing Targets or Callbacks

Conversely, if a tool sees only `DefaultPolicy` while runtime can load a `StrictPolicy` plugin, it may miss the NPE when `normalize(null)` is called.

Likewise, if a framework receives HTTP input and invokes a callback through an unmodeled mechanism, the taint path to a SQL sink may vanish from the call graph. **Zero findings does not mean absolute safety.**

### Scope of Conclusions

A static analysis result generally states that an execution path leading to a bug **may exist** under the modeled assumptions, not that the bug triggers on every run. Conservative analysis may retain extra targets causing over-warning; pruning targets without proof can cause missed bugs.

Even an exact call graph is not enough: accuracy also depends on data flow, aliasing, exceptions, branch conditions, concurrency, and library models.

## 14. Workflow for Investigating Interprocedural Findings

When an IDE or CI flags an issue at a call or callback:

1. **Find the call site:** which code can invoke the warned location?
2. **Identify static and runtime receiver types:** through which interface or superclass is the call made?
3. **List candidate callees:** which targets do CHA, RTA, points-to, or actual traces indicate?
4. **Trace data across boundaries:** which parameters enter, what returns, which objects does the callee mutate, and which exceptions can be thrown?
5. **Inspect callbacks/lambdas:** where are they registered, when does the API invoke them, how many times, and on which thread?
6. **Cross-check framework and configuration:** do classpath, plugin modules, DI config, JDK, and source/bytecode artifacts match analysis conditions?
7. **Assess feasibility:** do actual input data and receivers reach the reported bug path?
8. **Fix root cause and verify:** run tests, re-analyze, and suppress only with evidence of a false positive.

A trace showing only the sink does not prove every step `source → callback → callee → sink` was accurately modeled. When details are missing, check the rule description, library summaries, and tool analysis limits.

## 15. Misconceptions to Avoid

| Misconception | Correct understanding |
| --- | --- |
| "One call line always has exactly one callee." | A polymorphic call site can correspond to many implementations. |
| "Overloads are selected by the runtime type of arguments." | Overload resolution uses compile-time types; overriding uses runtime dispatch on the receiver. |
| "Registering a callback means it has already run." | Registration typically only stores behavior; actual invocation happens later. |
| "A lambda executes immediately where it is declared." | The lambda body runs when invoked per the functional interface/API contract. |
| "`Effectively final` means the object is immutable." | The reference stays unchanged, yet a mutable object's contents can still change. |
| "`invokeinterface` goes to only one class." | Runtime types possible for the receiver must be analyzed. |
| "Fewer call graph edges always means more accurate." | Fewer edges can reflect proved target pruning, or missed reflection/callbacks. |
| "Finding the callee suffices to detect SQL injection." | Models for sources, propagation, sinks, and protections are required. |
| "Reporting inside one method means the bug lies solely inside that method." | Hazardous state can originate from a caller or callback elsewhere. |

## 16. Self-Check Exercises

### Exercise 1: Overriding or Overloading?

~~~java
class Base {
    String value() { return "base"; }
}
class Child extends Base {
    @Override String value() { return "child"; }
}
Base x = new Child();
System.out.println(x.value());
~~~

**Question:** What is printed?

**Answer:** `"child"`. The receiver's runtime type is `Child`, so the instance call dispatches to the overriding method.

### Exercise 2: Overload Selection

~~~java
class Printer {
    void print(Object x) { System.out.println("Object"); }
    void print(String x) { System.out.println("String"); }
}
Object item = "hello";
new Printer().print(item);
~~~

**Question:** Prints `Object` or `String`?

**Answer:** `Object`. Signature `print(Object)` is selected at compile time from `item`'s declared type `Object`; the runtime string object does not trigger re-selecting the overload.

### Exercise 3: When Is a Callback Invoked?

~~~java
MessageHandler h = msg -> System.out.println(msg.length());
bus.subscribe(h);
bus.publish(null);
~~~

**Question:** Based on `EventBus` described above, does the NPE occur in `subscribe` or `publish`?

**Answer:** In `publish(null)` when it calls `handler.onMessage(null)`; `subscribe` only stores the handler.

### Exercise 4: Method Reference

~~~java
java.util.function.Function<String, String> clean = String::trim;
clean.apply(null);
~~~

**Question:** Is there an NPE risk?

**Answer:** Yes. The `null` argument becomes the receiver of `String.trim()` when `apply` is invoked.

### Exercise 5: Two Contexts

~~~java
NameService.length("Alice", new StrictPolicy());
NameService.length(null, new StrictPolicy());
~~~

**Question:** Why can context-insensitive analysis over-warn at the first call site?

**Answer:** It can merge parameter `raw` into `MAYBE_NULL` across both call sites. In the `"Alice"` context, the parameter is definitely non-null; only the `null` context hits the bug path inside `StrictPolicy.normalize`.

### Exercise 6: Captured Object

~~~java
StringBuilder buffer = new StringBuilder("A");
Runnable task = () -> System.out.println(buffer);
buffer.append("B");
task.run();
~~~

**Question:** Why can this print `AB` when `buffer` is effectively final?

**Answer:** The reference variable is never reassigned, yet the `StringBuilder` object is mutated before the callback runs.

### Exercise 7: Analysis Scope

**Question:** A tool finds no `new StrictPolicy()` in the repo, yet the application can load plugins implementing `NamePolicy`. Can `StrictPolicy` be dropped from all call sites?

**Answer:** No, unless the analysis scope assumption has proof excluding plugin paths. Missing runtime targets can cause false negatives.

## 17. Takeaways

**Interprocedural analysis** must do more than read a call's name: it must identify **possible callee sets**, propagate information across parameters/returns/heap/exceptions, and handle indirect invocations. With **overriding**, instance targets depend on the runtime receiver; with **callbacks, lambdas, and method references**, behavior travels as a function value and may execute at a different place or time.

CHA, RTA, points-to, summaries, and context-sensitive analysis help pinpoint call paths more accurately. Yet reflection, DI, plugins, dynamic proxies, and framework-triggered callbacks may lie outside visible code, so read findings with a clear understanding of model boundaries.

When facing a Java static analysis warning in IDE, build, or CI, ask: **"Which implementations can this call reach, how does data travel through callbacks, and what returns to the caller?"** That forms the basis for separating real bugs, false positives, and missed security risks.
