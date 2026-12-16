# Call Graphs and Targets That May Execute

When reading the Java statement `processor.process(input)`, we know the program contains a **method call**, but we do not necessarily know **which class's method** will run at execution time. If `processor` has an interface type, it may refer to multiple classes implementing that interface. In larger programs, the concrete class may also be chosen by dependency injection, factories, callbacks, or reflection.

A **call graph** helps a static analyzer model that relationship: from a given **call site**, which **possible callees/targets** can be invoked? This is the foundation of **interprocedural analysis**, enabling checks for nullness, taint, resource bugs, and exception paths across multiple methods rather than inspecting each function in isolation.

This lesson belongs to the **Interprocedural Analysis** chapter in the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It focuses on the meaning of call graph edges, how Java selects call targets, algorithms for building call graphs from source code or JVM bytecode, approximation limits, and how to read warnings in IDE, build, and CI.

## Learning Objectives

After this lesson, you can:

1. Define **caller**, **callee**, **call site**, **entry point**, **reachable method**, and graph edges.
2. Distinguish call targets determined statically from targets that depend on the receiver's runtime type; recognize `invokestatic`, `invokespecial`, `invokevirtual`, `invokeinterface`, and `invokedynamic` in JVM bytecode.
3. Draw a call graph with multiple implementations of an interface and distinguish **edges that may execute** from **edges that must execute**.
4. Explain the approximation levels of **Class Hierarchy Analysis (CHA)**, **Rapid Type Analysis (RTA)**, and **points-to analysis**.
5. Understand why missing entry points, dependencies, reflection, callbacks, or dynamic loading can leave targets missing from the graph, whereas overly broad analysis introduces spurious paths.
6. Use the call graph together with CFGs and data-flow analysis to investigate a Java warning across multiple methods.

## 1. What Is a Call Graph?

In its basic form, a call graph is a directed graph `G = (V, E)`, where:

- **Vertices `V`:** the methods considered by the analyzer, usually identified by owning class and method signature.
- **Edges `A → B`:** there is at least one call site inside method `A` that the analyzer believes **may transfer control to** method `B`.
- **Call site:** the specific location inside `A` causing the edge, such as the line `service.execute(request)`.
- **Entry point:** a starting point that the tool assumes can be invoked by the system, such as `main`, test methods, HTTP handlers, or framework callbacks.
- **Reachability:** a method lies in the subgraph reachable from the chosen entry points along the edges constructed by the analyzer.

Example:

```java
class Calculator {
    static int twice(int n) {
        return multiply(n, 2);
    }

    static int multiply(int a, int b) {
        return a * b;
    }

    static void run() {
        System.out.println(twice(4));
    }
}
```

If `run` is the entry point under consideration, we can visualize:

```text
Calculator.run()
  ├──> Calculator.twice(int)
  │       └──> Calculator.multiply(int,int)
  └──> java.io.PrintStream.println(int)
```

Method `run` calls `twice` and `println`; `twice` calls `multiply`. The path from `run` to `multiply` is **not a direct call edge**, though `multiply` is **indirectly reachable** from `run`.

### 1.1. An Edge Is a Possibility, Not an Observed Event

The same program might not invoke any method at a call site during a specific execution, due to an `if` branch, an exception, a loop with zero iterations, or early termination.

```java
static void maybeRun(boolean enabled) {
    if (enabled) {
        doWork();
    }
}
```

The call graph may contain `maybeRun → doWork` even though `doWork` **does not run** when `enabled == false`. A static graph also does not reveal call counts, call ordering, concrete inputs, or whether the call completes normally.

**Separate three questions:**

| Question | Appropriate mechanism | Meaning |
|---|---|---|
| Which methods **can be targets** of the call site? | Call graph, dynamic dispatch resolution | Set of candidate callees |
| Does control flow **reach the call site**? | CFG, path-sensitive analysis | Reachability of the call site |
| Does that call **occur in a specific run**? | Execution semantics; tracing or testing with concrete inputs | Actual runtime event |

A call graph is typically a **conservative approximation** of call targets: it may include targets that are never actually selected. Never treat every edge as a call guaranteed to occur.

### 1.2. Per-Method Graph or Per-Call-Site Graph?

The simplest form uses `Method` vertices and `caller → callee` edges. Yet two different call sites inside the same method can have **different target sets**:

```java
static void serve(Task first, Task second) {
    first.execute();   // Call site S1
    second.execute();  // Call site S2
}
```

Storing edges without call sites can lose crucial information: `S1` might invoke only one implementation while `S2` invokes another. Practical analyzers usually record **(caller, call site, target)** relations; the result can be projected onto a method-level graph for readability.

In **context-sensitive** analysis, a single method can also be split into multiple nodes sharing the same source code under different **calling contexts**. This separates data paths that would otherwise be conflated in a call graph with one node per method.

## 2. How Does Java Decide Which Method Is Called?

Distinguish **compile-time name and signature resolution** from **runtime implementation selection**. Two snippets with the same method name but different parameters, or the same signature across inherited classes, do not necessarily resolve targets the same way.

| Java case | Example | Key target-selection behavior |
|---|---|---|
| `static` method | `Math.abs(n)` | Bound to the resolved static method; no dynamic dispatch on an object |
| Constructor | `new Worker()` | Constructor of the specified class and its initialization chain |
| `super` call | `super.render()` | Does not dispatch like a normal virtual call on the runtime type of `this` |
| `private` method | `this.helper()` inside class | Cannot be overridden in Java's virtual dispatch sense |
| Overridable instance method | `animal.speak()` | Target depends on runtime class of the receiver |
| Interface call | `service.execute()` | Actual implementation depends on the receiver object |
| Lambda/method reference | `callback.run()` | May involve a functional object generated via `invokedynamic` and a target via an interface |
| Reflection/proxy | `method.invoke(target)` | Actual target depends on metadata and runtime objects; usually needs extra modeling |

### 2.1. Overloading and Overriding Are Not the Same

**Overloading** selects a method by static types, name, and parameter list at compile time (within Java's overload resolution rules):

```java
class Printer {
    static void print(Object x) { System.out.println("Object"); }
    static void print(String x) { System.out.println("String"); }

    static void example() {
        Object value = "hello";
        print(value);             // Selects print(Object), not print(String).
    }
}
```

**Overriding** lets a subclass replace the implementation of an overridable instance method; the target depends on the runtime type:

```java
class Animal {
    String speak() { return "animal"; }
}

class Dog extends Animal {
    @Override String speak() { return "dog"; }
}

class Example {
    static String say(Animal a) {
        return a.speak(); // If a is a Dog, calls Dog.speak().
    }
}
```

If `a == null`, an instance call can throw `NullPointerException` instead of running either implementation. The call graph describes **method targets if dispatch occurs**; exception analysis and reachability must be handled separately.

### 2.2. Role of JVM Bytecode

When inspecting with `javap -c`, the following instructions help identify invocation kinds:

| Bytecode | Typical meaning | Impact on call graph construction |
|---|---|---|
| `invokestatic` | Call a static method | Target identified via constant pool and resolution; may still trigger class initialization |
| `invokespecial` | Constructors, `super` calls, and certain special calls | Follows specific resolution rules; typically has a concrete target per JVM semantics |
| `invokevirtual` | Instance method call on a class | May dispatch to subclass overrides |
| `invokeinterface` | Call through an interface | Target set depends on implementations that can appear as the receiver |
| `invokedynamic` | Call site linked via a bootstrap method | Used for various mechanisms including lambdas/method references; opcode alone cannot identify a single callee |

These instructions do not list all methods that might run at runtime. For example, `invokeinterface TextProcessor.process` in bytecode contains the interface method name/signature; the analyzer must still determine which receiver classes can arrive and their corresponding implementations. `invokedynamic` calls further depend on the bootstrap method and linkage mechanism.

**Warning about calls with side effects:** for ordinary instance calls, Java evaluates the receiver expression and arguments in specified order; if an exception occurs during evaluation, the callee might never be entered. Never conclude from a call graph edge that "every side effect inside the callee has occurred."

## 3. Running Example: One Call Site, Three Candidates

The following snippet can be placed in `Example.java`; the types are package-private so multiple files are not needed:

```java
interface TextProcessor {
    String process(String input);
}

final class RawProcessor implements TextProcessor {
    @Override
    public String process(String input) {
        return input.trim(); // May throw NPE if input == null.
    }
}

final class DefensiveProcessor implements TextProcessor {
    @Override
    public String process(String input) {
        return input == null ? "" : input.trim();
    }
}

final class LegacyProcessor implements TextProcessor {
    @Override
    public String process(String input) {
        return input.toUpperCase(java.util.Locale.ROOT);
    }
}

final class Example {
    static String run(boolean defensive, String input) {
        TextProcessor processor =
            defensive ? new DefensiveProcessor() : new RawProcessor();

        return processor.process(input); // Call site S.
    }
}
```

At call site `S`, the **static type** of `processor` is `TextProcessor`. Depending on `defensive`:

- If `defensive == true`, the actual receiver is `DefensiveProcessor` and the callee is `DefensiveProcessor.process(String)`.
- If `defensive == false`, the actual receiver is `RawProcessor` and the callee is `RawProcessor.process(String)`.
- `LegacyProcessor` implements the same interface but is **never instantiated** in `run`. Looking only at interface/implementation relationships might still include it in the target set; more precise object-flow analysis can exclude it in this context.

### 3.1. Targets Across Individual Runs

| Input `defensive` | Input `input` | Invoked target | Result / exception |
|---|---|---|---|
| `true` | `null` | `DefensiveProcessor.process` | Returns `""` |
| `true` | `" a "` | `DefensiveProcessor.process` | Returns `"a"` |
| `false` | `null` | `RawProcessor.process` | Throws `NullPointerException` at `trim()` |
| `false` | `" a "` | `RawProcessor.process` | Returns `"a"` |

The table describes behavior for **paths through `run` in this snippet**, not every possible call to `TextProcessor.process` in an extensible application. It also assumes object allocation completes normally.

### 3.2. Representing Possible Target Sets

A graph based on **all known classes implementing the interface** may look like:

```text
                    Example.run(boolean,String)
                           call site S
                       /        |         \
                      v         v          v
                 RawProcessor  Defensive   LegacyProcessor
                   .process     .process      .process
```

This reflects **type-hierarchy candidates**, not necessarily the final graph of every algorithm. If an analyzer proves the receiver at `S` is only created in the two branches of the `?:` operator, the graph can be narrower:

```text
                    Example.run(boolean,String)
                           call site S
                         /           \
                        v             v
                  RawProcessor   DefensiveProcessor
                    .process         .process
```

There is no edge to `LegacyProcessor.process` in this narrower graph because no path in `run` allocates a `LegacyProcessor` object. However, if the analyzer follows an open-world model or treats `processor` as potentially replaced by a framework/external value, different assumptions are required.

### 3.3. Having Two Edges Does Not Mean Both Callees Run Together

In **a single call** to `Example.run`, the `?:` operator chooses only one branch and constructs one processor. There is only **one** `process` call in the method. Thus, no single invocation executes both `RawProcessor.process` and `DefensiveProcessor.process` at `S`.

A graph with **two may-call edges** means: **there exists an input** selecting one target and **there exists another input** selecting the other. It does not claim both targets execute within a single run.

This distinction is especially important for security warnings: if an analyzer merges results across callees without tracking the `defensive` condition, it may report a hazard in every context even though only the `false` branch reaches `RawProcessor`.

## 4. Algorithms for Determining Target Sets: CHA, RTA, and Points-To

Constructing a call graph is the problem of **resolving call sites**. No single algorithm is always both fast and maximally precise. Three common families of techniques are:

### 4.1. Class Hierarchy Analysis (CHA)

**CHA** uses the class/interface hierarchy and method signatures. For a virtual or interface call site, it finds implementations whose dispatch is compatible with the **receiver type** and known hierarchy information.

For `processor.process(input)`, if the analyzed class set contains `RawProcessor`, `DefensiveProcessor`, and `LegacyProcessor` implementing `TextProcessor`, pure type-hierarchy CHA may keep **all three**.

**Strengths:** relatively fast, straightforward to implement, needs no tracking of object assignments. **Limitations:** can add many infeasible edges because a type-compatible class may have no instances ever reaching the call site.

### 4.2. Rapid Type Analysis (RTA)

**RTA** combines the type hierarchy with information on **which classes are instantiated** in the program region reachable from entry points. Allocated classes enable dispatch to their implementations.

In the example, if the entry point is only `Example.run`, no allocation creates `LegacyProcessor` in reachable methods, so a standard RTA can eliminate `LegacyProcessor.process`. However, whole-program RTA does not necessarily distinguish **which object flows to which call site**: a class allocated in an unrelated method can still widen candidate targets unnecessarily.

**Limitation to note:** RTA assumes the models of entry points, allocations, and analyzed classes are complete. Reflection, dynamic class loading, framework allocations, or native code can cause inspecting only `new` instructions in known code to **miss** classes that actually appear at runtime.

### 4.3. Points-To Analysis

**Points-to analysis** infers which **abstract objects** a variable/reference or heap location **may point to**. The analyzer may associate objects with allocation sites, contexts, or another suitable abstraction.

At call site `S` in the example:

```text
pointsTo(processor, S) =
    { allocation@new DefensiveProcessor(),
      allocation@new RawProcessor() }

dispatch each abstract object through TextProcessor.process
    -> DefensiveProcessor.process(String)
    -> RawProcessor.process(String)
```

If points-to is precise enough, it excludes `LegacyProcessor` even if that class is instantiated elsewhere, provided its instances never flow to `S`. Beyond call graph construction, points-to also supports **alias**, field/heap, and interprocedural data-flow analysis.

**Cost:** the number of abstract objects, call sites, and contexts can become huge; to reduce time and memory, tools may fall back to context-insensitive models or merge allocation sites, increasing false positives.

### 4.4. Comparison on the Same Example

| Technique | Information used | Typical target set at `S` | Risk of extra edges |
|---|---|---|---|
| CHA | Declared type `TextProcessor` and class hierarchy | `Raw`, `Defensive`, `Legacy` | High when many implementations exist |
| RTA | CHA plus set of classes instantiated in reachable code | `Raw`, `Defensive` in closed-world example | May still over-approximate by not tracking object flow per call site |
| Points-to | Abstract objects able to reach receiver at `S` | `Raw`, `Defensive` | Depends on alias, context, flow, heap abstraction |
| Additional path/context-sensitive analysis | Branch conditions, caller context, receiver kind per path | Can know exact target for `defensive = true/false` | Usually fewer extra edges, at higher cost |

These are **illustrative outcomes under stated assumptions** about entry points and class sets. Not every tool labeled "CHA", "RTA", or "points-to" uses identical rules for interfaces, default methods, reflection, or external libraries.

## 5. Call Graph Construction Is an Iterative Computation

A call graph is not always determined in a single pass. With RTA, the set of reachable methods determines **which allocations can occur**, and newly discovered allocations determine **virtual call targets**, which in turn make more methods reachable.

Conceptual flow:

```text
1. Start with the entry point set.
2. Traverse currently reachable methods.
3. Record classes instantiated inside those methods.
4. Determine possible callees at each call site:
   - static/special: resolve according to their respective rules;
   - virtual/interface: use hierarchy and known class/points-to sets.
5. Add edges to newly discovered callees and mark them reachable.
6. Repeat while new allocations, edges, or reachable methods are found.
```

This process can reach a **fixed point on the edge and reachable-method sets**. However, convergence only means graph construction finished **under the current model**. If the model omits an entry point, library, or reflective allocation, "no new edges" does not prove no other runtime target exists.

In general call graphs, a call chain can form **recursion**:

```java
static int factorial(int n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}
```

The call graph has an edge from `factorial` to `factorial` itself. When multiple methods call each other cyclically, we get a **strongly connected component** (SCC). An interprocedural analyzer typically solves summaries or iterates states across an SCC; a self-edge alone says nothing about execution depth or whether the program terminates.

## 6. Entry Points and Program-Scope Assumptions

A call graph is meaningful relative to its **entry point set**. For a directly launched Java application, `public static void main(String[] args)` is a natural starting point; yet many Java systems do not operate that way.

| Environment | Entry points or callbacks that may need modeling |
|---|---|
| CLI application | `main` and methods invoked from it |
| JUnit | Test methods, lifecycle methods, extensions/callbacks |
| Web framework | Controllers/handlers, filters, interceptors, lifecycle hooks |
| Dependency injection | Factories/providers, constructor injection, proxies, bean lifecycles |
| Schedulers, consumers | Jobs, message listeners, callbacks registered with frameworks |
| Reusable library | Public API callable by external programs |

When analyzing a **library** using only a nonexistent `main`, many public methods may appear unreachable. An empty or tiny call graph in that case indicates **missing analysis roots**, not evidence that the library is unused.

Distinguish two assumptions:

- **Closed-world:** the analyzer knows all classes, entry points, and object-creation mechanisms possible within the studied scope. This strengthens CHA/RTA/points-to, but requires justification.
- **Open-world:** external code can supply subclasses, implementations, callbacks, dynamic loading, or calls to public APIs. The analyzer must be more conservative or treat results as valid only for the known portion of the world.

**A result stating "no path to this method" holds only within the graph's entry points and assumptions.** Never use it to decide an endpoint, authorization check, or security handler can never run without knowing the runtime framework.

## 7. Java Mechanisms That Make Target Resolution Harder

### 7.1. Reflection

```java
Class<?> type = Class.forName(configuredClassName);
Object instance = type.getDeclaredConstructor().newInstance();
java.lang.reflect.Method method =
    type.getMethod("execute", String.class);
method.invoke(instance, "data");
```

This is an **illustrative snippet** inside a method that defines `configuredClassName` and handles or declares the reflection checked exceptions; it is not a standalone compilable Java class. The actual target depends on the value of `configuredClassName`, available classes, and runtime access rules. If an analyzer only searches for direct `invokevirtual`/`invokeinterface` instructions targeting `execute`, it may **not see** the method invoked via reflection.

This can be improved via **constant propagation** for class/method names, reflection API models, framework configurations, or lists of loadable classes. When names come from unknown runtime data, a fully exact graph is generally infeasible.

### 7.2. Lambdas and Method References

```java
Runnable task = () -> System.out.println("run");
task.run();
```

At the source level, a lambda contains a body of code; in JVM bytecode, common Java compilers may use `invokedynamic` and lambda linkage mechanisms. A call graph wishing to connect `task.run()` to the lambda body must understand **bootstrap/linkage and the generated functional object**. One cannot conclude "no call to the lambda body" just because no `invokestatic` points directly from `task.run` to the method holding the lambda's code.

### 7.3. Dependency Injection and Dynamic Proxies

```java
interface PaymentService {
    void charge(int amount);
}

final class Checkout {
    private final PaymentService payments;

    Checkout(PaymentService payments) {
        this.payments = payments;
    }

    void complete() {
        payments.charge(100);
    }
}
```

The constructor does not state which `PaymentService` implementation the framework will supply at runtime. Dependency injection configuration may select a concrete class or a proxy; the proxy may invoke interceptors before reaching the implementation. Explaining the payment execution path requires inspecting **the source of injected objects** and **callback/proxy chains**; scanning only `Checkout`'s bytecode is insufficient.

### 7.4. Native Methods, ServiceLoader, and Generated Code

JNI/native calls, `ServiceLoader`, build-time generated code, annotation processing, bytecode weaving, or dynamically defined classes can add call edges or objects absent from the scanned source. An analyzer may use specific models, manual assumptions, or mark unresolved call sites as **unknown**. Never treat `unknown` as "has no callee."

## 8. How Call Graphs Differ from CFGs and Data-Flow Graphs

The three graphs are often used together, each answering a distinct question:

| Model | Key nodes/edges | Primary question |
|---|---|---|
| **CFG (control-flow graph)** | Basic blocks / true, false, normal, exception edges | Inside **one method**, which statements can execute next? |
| **Call graph** | Callers/call sites / possible callees | At this call, **which methods** may receive control? |
| **Data-flow / def–use graph** | Definitions, uses, values/heap abstractions | Through which steps does **data or state** propagate? |

During interprocedural analysis, tools link these kinds of information:

```text
Caller CFG:
    [read input] -> [call site p.process(input)] -> [use result]
                            |
                            | call graph edges
                            v
         +------------------+------------------+
         |                                     |
CFG of RawProcessor.process        CFG of DefensiveProcessor.process
    [input.trim()]                    [input == null ? ...]
         |                                     |
         +---------- data-flow summary --------+
                            |
                            v
                    State at caller
```

The call graph identifies **which callees to inspect**; each callee's CFG captures paths and exceptions; data-flow analysis supplies **values/states** entering, leaving, and traversing the heap. Having an accurate call graph without tracking state per branch can still produce false warnings.

### 8.1. Interprocedural Summaries

A **method summary** condenses a callee's impact on properties the caller cares about, for example:

- Input conditions: whether parameters may be null, what ranges values can take.
- Output conditions: whether the return value may be null, relations between return and inputs.
- **Side effects**: fields/heap, resources, or tainted data that may be modified.
- Exceptions: normal and throwing paths, and side effects committed before throwing.

In the `TextProcessor` example:

- `DefensiveProcessor.process(null)` returns `""`.
- `RawProcessor.process(null)` throws `NullPointerException`.

If the caller passes an `input` of unknown nullness and `defensive` is unknown, the combined summary must keep both the **return path** and the **NPE path**. If the analyzer proves `defensive == true`, it can use only `DefensiveProcessor`'s summary to avoid a false warning.

### 8.2. Context Analysis

Suppose the same method `check(String)` is called from two places: the first passes a definitely non-null string, and the second passes a potentially null request parameter. A **context-insensitive** analysis may merge both states inside `check` and propagate a warning back to both callers. A **context-sensitive** analysis keeps call contexts separate, reducing confusion.

**Having multiple targets in the graph** and **merging multiple contexts in one callee** are two distinct sources of imprecision. Changing only the call graph construction algorithm will not necessarily eliminate all data-flow false positives.

## 9. Applications: Tracing Null Bugs and Taint Flow Through the Call Graph

### 9.1. Null Dereference Between Caller and Callee

```java
static String normalize(String s) {
    return s.trim();
}

static int lengthOf(String raw) {
    String cleaned = normalize(raw);
    return cleaned.length();
}
```

This example has an **unambiguous static target**: `lengthOf → normalize`. If `raw == null`, `normalize` throws NPE at `trim()`; `cleaned.length()` in the caller **does not run** on that path. An accurate report must pinpoint where the NPE occurs and the call path `lengthOf → normalize`, rather than claiming every dereference in the caller executes.

With a guard added:

```java
static int safeLengthOf(String raw) {
    if (raw == null) {
        return 0;
    }
    String cleaned = normalize(raw);
    return cleaned.length();
}
```

By the contract of `String.trim()`, when `raw` is non-null, `normalize(raw)` returns a non-null string; hence the dereferences in this snippet are safe. To prove this, the analyzer must **propagate non-null state across the call edge**, understand the summary of `normalize`, and transfer the state back to the caller.

### 9.2. Taint Reaching a Dangerous Sink

```java
interface QueryText {
    String build(String raw);
}

final class PassThrough implements QueryText {
    public String build(String raw) {
        return raw;
    }
}

final class FixedText implements QueryText {
    public String build(String raw) {
        return "fixed";
    }
}

static void submit(QueryText builder, String requestParam) {
    String value = builder.build(requestParam);
    sendToSensitiveSink(value);
}
```

`sendToSensitiveSink` is an illustrative API representing a sink with a specific policy; it is not defined here because the example focuses on the data path. If `requestParam` is marked **tainted**, target `PassThrough.build` passes the input straight to the sink, whereas `FixedText.build` returns a constant not derived from the input. When `builder` is not precisely known, the call graph may contain both targets, so may-taint data-flow analysis should preserve the possibility of a risky path.

However, **having an edge to `PassThrough` does not prove an exploit is guaranteed**. One must also check feasible receivers, input taint status, how `sendToSensitiveSink` uses the data, context constraints, and any guards/sanitizers along the path.

### 9.3. Risks of False Positives and False Negatives

- **False positive:** CHA includes an implementation whose instances never reach the call site; the analyzer traces a taint path through it and emits an infeasible warning.
- **False negative:** the analyzer misses a reflective call to an actually dangerous implementation; due to the missing call graph edge, the source-to-sink path disappears.
- **Interprocedural precision loss:** the graph has the right targets, yet the analyzer merges contexts/branches and fails to prove a protecting condition.
- **Missing summaries:** library or native callees lack side-effect/exception models; the tool may return unknown, warn conservatively, or skip according to policy.

For security bugs, **missing edges can be more dangerous than extra edges**: extra edges increase false warnings, whereas missing edges can hide real hazardous data flows.

## 10. How to Read Call Graphs and Investigate Warnings in IDE/Build/CI

When facing warnings like "possible null dereference in callee," "tainted data reaches sink," or "unsafe API reached from entry," clarify the following steps:

1. **Identify the call site:** which caller method and source line/bytecode instruction triggers the call? How many call sites call a method with the same name?
2. **Check the dispatch kind:** is it static, special, virtual, interface, lambda, or reflection? Identical method names can belong to **different classes and signatures**.
3. **Determine the target set:** which callees did the analyzer include in the graph? Why do they match types or points-to sets? Are there **implementations that cannot be the receiver**?
4. **Check entry points:** how is the caller reached? If it is a controller, test, callback, or library public API, is the framework modeled?
5. **Inspect path conditions:** do `if`/short-circuit guards, null values, exceptions, or early returns prevent reaching the call site? Does a constraining condition rule out a target?
6. **Trace data flow:** through which method summaries do inputs, aliases, return values, heap effects, and sanitizers pass?
7. **Verify the environment:** do source sets, Java version, classpath, compiled classes, generated code, dependencies, and rule configurations match across IDE, build, and CI?
8. **Cross-check evidence:** does the warning have a **feasible** call path and data path? If yes, fix the issue; if not, pinpoint the approximation cause and record evidence when suppressing.

### 10.1. Inspecting Bytecode with the JDK

For `Example.java` from Section 3, you can run in a project with a compatible JDK:

```bash
javac -g Example.java
javap -c -p Example
javap -c -p RawProcessor
```

In `Example.run`, `processor.process(input)` typically compiles to `invokeinterface TextProcessor.process`; the bytecode at the **call site itself** does not list all implementations. The analyzer must use class hierarchies, allocations, or points-to to infer the target set.

For real programs, specify the classpath/module path and the exact artifacts analyzed. Without complete `.class`/`.jar` files, target resolution may be inaccurate or results restricted.

### 10.2. A Useful Table When Triaging

| Fact to record | Example |
|---|---|
| Entry point | `Example.run(boolean,String)` |
| Call site | `S: processor.process(input)` |
| Receiver static type | `TextProcessor` |
| Target set used by analyzer | `RawProcessor.process`, `DefensiveProcessor.process`, possibly `LegacyProcessor.process` |
| Branch condition | `defensive == false` to enter `RawProcessor` in this example |
| Checked property | Receiver of `trim()` may be null |
| Possible source of noise | CHA extra targets; lack of path/context sensitivity |
| Reproduction condition | Call `run(false, null)` |
| Model limitations | Entry points, reflection, dependencies, callbacks, class loaders |

Recording details this way enables clear discussion between code review and pipeline operations teams instead of merely saying "the tool has a huge call graph."

## 11. Self-Check Exercises

### Exercise 1 — Drawing a Call Graph with an Interface

```java
interface Sender { void send(); }

class EmailSender implements Sender {
    public void send() {}
}
class LogSender implements Sender {
    public void send() {}
}

static void deliver(Sender sender) {
    sender.send();
}
```

If `deliver` receives a `Sender` of unknown concrete class, which targets may CHA consider when both classes are in the program? If callers always pass `new EmailSender()` and points-to is sufficiently precise, how can the target set change?

### Exercise 2 — Overloading and Overriding

```java
class Base {
    void m(Object x) {}
    void m(String x) {}
}
class Child extends Base {
    @Override void m(Object x) {}
}
static void test(Base b) {
    Object value = "text";
    b.m(value);
}
```

Which overload does Java select at compile time? If `b` has runtime type `Child`, which implementation executes? If `b` is an actual `Base`, which implementation executes?

### Exercise 3 — Distinguishing Edges from Execution Runs

A call site has two edges `A → B` and `A → C` in the call graph. Can we conclude a single call to `A` will run both `B` and `C`? Give one reason why neither callee might run in a concrete execution.

### Exercise 4 — CHA vs. RTA

In `Example.run`, `LegacyProcessor` is declared but never instantiated. Why might CHA still add `LegacyProcessor.process`? Why might RTA drop that target in a closed program? When should RTA's conclusion be treated cautiously?

### Exercise 5 — Call Graph Missing Callbacks

A tool scanning a Java service picks only `main` as an entry point and is unaware of handlers invoked by a web framework. The call graph does not show an HTTP request handler method. Can the missing edge prove the endpoint can never be invoked? What should you check?

### Exercise 6 — Interprocedural Analysis

In `safeLengthOf` from Section 9, what state must the analyzer carry from caller into `normalize`, and what must it know about the return value to eliminate the null warning? Why is knowing only the edge `safeLengthOf → normalize` insufficient?

### Suggested Answers

- **Exercise 1:** CHA may retain both `EmailSender.send` and `LogSender.send`. If points-to at the call site proves the receiver is created only by `new EmailSender()`, the target is `EmailSender.send`.
- **Exercise 2:** The selected overload is `m(Object)` because `value` has static type `Object`. With receiver `Child`, Java dispatches to `Child.m(Object)`; with receiver `Base`, it calls `Base.m(Object)`.
- **Exercise 3:** No. Two edges may represent mutually exclusive runtime choices. If the call site sits in an unexecuted branch or evaluating the receiver/arguments throws an exception, neither callee is actually invoked.
- **Exercise 4:** CHA looks only at type/interface compatibility. RTA considers classes allocated in reachable code and thus can drop `LegacyProcessor`. Reflection, dynamic class loading, dependency injection, unknown entry points, or open-world conditions can make the observed allocation set incomplete.
- **Exercise 5:** No. Inspect framework-defined entry points/callbacks, router configuration, dependencies, registrations, and how the tool models frameworks.
- **Exercise 6:** The caller knows `raw != null` on the call branch. The callee needs to carry/preserve that state and have a summary stating `trim()` returns a non-null string when the receiver is non-null and finishes normally. A call graph only identifies callees; it does not carry nullness proof by itself.

## 12. Takeaways

**A call graph answers "from this call site, which methods can receive control?"**, not "all of those targets definitely run." Dynamic dispatch over classes/interfaces, multiple implementations, reflection, and callbacks require **approximating** target sets. CHA is typically fast but broad; RTA uses allocations in reachable code; points-to tracks which objects can reach a receiver; context/path sensitivity can further prune spurious call paths.

To detect bugs and security risks, **combine the call graph with CFGs, data flow, summaries, and exception models**. Even a converged graph can contain infeasible edges or miss edges due to unmodeled environments. When reading Java warnings in IDE, build, or CI, verify entry points, call sites, receiver types, target sets, path conditions, and classpath before deciding between a real bug and a false positive.
