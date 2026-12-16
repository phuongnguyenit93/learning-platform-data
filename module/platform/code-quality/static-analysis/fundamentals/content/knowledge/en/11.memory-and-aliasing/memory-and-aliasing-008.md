# Objects Escaping Scope and Their Impact on Reasoning

When writing Java, we often create an object inside a method and assume it is used only there:

~~~java
static int calculate() {
    Cell cell = new Cell(5);
    cell.value = 8;
    return cell.value;
}
~~~

In the example above, if `Cell` is a simple data class, the object is not returned and is not placed anywhere else that retains a reference to it, reasoning is straightforward: after the assignment, `cell.value` equals `8`. Matters change, however, if the method **returns the object**, **assigns the reference to a field that can outlive the call**, **passes the object to a call with unknown effects**, or **captures it inside a stored callback**.

Those situations relate to **escape analysis**: determining where an object or reference can become accessible outside the scope under consideration. Escape analysis results combine with **alias/points-to analysis** (analyzing which references may point to the same object) to decide whether an assignment can affect values read elsewhere.

This lesson belongs to the **Memory and Aliasing** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. Its goal is to understand how escape affects data-flow reasoning, the heap, interprocedural analysis, nullness/taint/resource warnings, and why the same code snippet can produce different results across Java tools in IDEs, builds, and CI.

## 1. First: A Reference Variable Is Not an Object

Java distinguishes a **reference variable** from an **object on the heap in the language model**. Two variables can hold the same reference value:

~~~java
final class Cell {
    int value;

    Cell(int value) {
        this.value = value;
    }
}

static int aliasExample() {
    Cell first = new Cell(5);
    Cell second = first;

    second.value = 10;
    return first.value; // 10
}
~~~

Here `first` and `second` **alias** each other: both point to the object created by `new Cell(5)`. Assigning `second.value = 10` mutates the field of the **shared object**, so `first.value` is also `10`.

~~~mermaid
flowchart TD
    F["Variable first"] --> O["Object Cell#1"]
    S["Variable second"] --> O
    O --> V["field value = 10"]
~~~

A reference assignment has two forms with different meanings:

~~~java
Cell a = new Cell(1);
Cell b = a;

b.value = 2;     // Mutates shared object: a.value becomes 2
b = new Cell(3); // Changes only variable b: a still points to the old object
~~~

Java **passes arguments by value**. When passing a reference into a method, the reference value is copied. The method can mutate fields of the shared object, yet reassigning its own parameter does not switch the caller's reference variable to a different object.

## 2. What Does Escape Mean?

An object **escapes the analysis scope** when it can be accessed by a context outside that scope via a reference or a path through other objects.

When the scope is **a method**, common situations include:

- The object is **returned** to the caller.
- A reference is written into a **field** of an object accessible from outside.
- A reference is written into a **static field** with broader lifetime and visibility.
- The object is passed to a **callee** that may retain or publish it.
- The object is **captured** in a lambda/callback that gets stored or sent to another component.
- A reference is placed into a container structure (array, collection, object graph), and **the container escapes**.
- A `Throwable` object can escape via a `throw` path to an exception handler in a caller.

**Very important point:** A local variable **going out of scope** does not mean the object it pointed to **is destroyed**. If the object is still referenced elsewhere, it remains accessible after the method finishes.

### The Chosen Escape Scope Affects Conclusions

| Consideration level | Question | Example |
| --- | --- | --- |
| **No method escape** | Does anything outside the current call receive the object? | The object is created, read, and discarded solely inside the method. |
| **Method escape** | Can the caller or elsewhere continue holding the object? | `return cell;` |
| **Thread escape** | Can the object be accessed by another thread? | Written to shared state read by another thread; passed via a task running on another thread. |
| **Transitive escape** | Can the object be accessed through an escaped object graph? | Returning a `List<Cell>` containing `cell`. |

**Method escape is not automatically thread escape.** A method returning an object to a caller on the same thread causes the object to escape the method, yet does not prove cross-thread access. Conversely, an object captured by a task executing on another thread can escape thread scope.

## 3. Four Intuitive Examples of Escape

### 3.1. Non-Escaping Object

~~~java
static int localOnly() {
    Cell cell = new Cell(2);
    cell.value += 3;
    return cell.value; // Returns int, does not return Cell reference
}
~~~

The result is `5`. The `Cell` object is not returned or written anywhere that keeps a reference to it; in this snippet's model, it does not escape the method.

Returning an **integer value read from a field** differs from returning a **reference to the object holding the field**.

### 3.2. Escaping via Return Value

~~~java
static Cell makeCell() {
    Cell cell = new Cell(2);
    return cell;
}

static void caller() {
    Cell received = makeCell();
    received.value = 99;
}
~~~

`cell` is a local variable of `makeCell`, yet the `Cell` object is still held and mutated by the caller after `makeCell` returns. Thus the object **method-escapes** `makeCell`.

### 3.3. Escaping via a Static Field

~~~java
final class Registry {
    static Cell latest;

    static void publish() {
        Cell cell = new Cell(7);
        latest = cell;
    }
}
~~~

The `Cell` object becomes accessible elsewhere via `Registry.latest`. This is a form of publishing a reference into broader-scoped state (*publication*).

However, **writing a static field does not prove two threads access it concurrently**. It creates a channel by which the object *may* be accessed more broadly; concluding a race also requires considering timing and actual thread activity.

### 3.4. Transitive Escape via a Collection

~~~java
static java.util.List<Cell> createCells() {
    Cell cell = new Cell(4);
    java.util.List<Cell> result = new java.util.ArrayList<>();
    result.add(cell);
    return result;
}
~~~

`cell` is not returned directly. However, `result` holds a reference to `cell`, and `result` itself is returned. The caller can use `result.get(0)` to retrieve `cell`. Thus `cell` **escapes transitively**.

~~~mermaid
flowchart LR
    C["Caller receives result"] --> L["List result"]
    L --> O["Cell#1"]
    O --> V["value = 4"]
~~~

Not every case of adding an object to a collection causes it to escape. If the collection remains strictly local and leaks no references outside, its elements may also still be regarded as not escaping the method scope.

## 4. Why Does Escape Change Data-Flow Reasoning?

When an object does not escape and all relevant calls are clearly modeled, the analyzer can obtain strong evidence about its fields:

~~~java
static int exactValue() {
    Cell cell = new Cell(1);
    Cell alias = cell;
    alias.value = 6;
    return cell.value; // 6
}
~~~

The analyzer must know `alias` points to the same object as `cell`. Then, if it proves no other operation alters `value`, it can conclude `cell.value == 6`.

However, if the reference is passed through a call with unknown effects:

~~~java
static int afterCallback(java.util.function.Consumer<Cell> action) {
    Cell cell = new Cell(1);
    action.accept(cell); // Callee can read, write fields, or store the reference
    return cell.value;
}
~~~

Suppose `action` is non-`null`. Two valid calls:

~~~java
int a = afterCallback(c -> {});            // 1
int b = afterCallback(c -> c.value = 9);  // 9
~~~

Without knowing the concrete `action` object or the code inside `accept`, **one cannot conclude the return value is always 1**. The callee may mutate the field right inside the call; it may even store the reference into a longer-lived structure.

Therefore, a **conservative** analysis may mark `cell.value` after the call as **unknown** or a wider set of values, depending on the abstract domain.

**Distinguish two events:**

1. **Escape:** the object can be accessed from outside the analyzed scope.
2. **Mutation:** an operation actually modifies the object's state.

Escape **does not by itself cause mutation**. If a method merely does `return cell` with no modifications before a read point, an analyzer can still infer exact values. What forces facts to widen is the **possibility of unknown effects or other write paths**.

## 5. Points-To Analysis: Which Objects Can Be Affected?

**Points-to analysis** approximates the set of objects or allocation sites each reference variable may point to. Example:

~~~java
static int choose(boolean flag) {
    Cell a = new Cell(1);   // O1
    Cell b = new Cell(2);   // O2
    Cell target = flag ? a : b;

    target.value = 7;
    return a.value;
}
~~~

Depending on `flag`:

- If `flag == true`, `target` aliases `a`; assigning `target.value = 7` makes `a.value == 7`.
- If `flag == false`, `target` aliases `b`; assigning makes only `b.value == 7`, while `a.value == 1`.

The method's result is `7` or `1` depending on the parameter, **not** always `7`.

An abstract points-to graph:

~~~mermaid
flowchart TD
    A["a"] --> O1["O1: new Cell(1)"]
    B["b"] --> O2["O2: new Cell(2)"]
    T["target"] --> O1
    T --> O2
~~~

At the assignment point, `pointsTo(target) = {O1, O2}` when both branches are merged. The analyzer cannot assume `O1` alone is written on all paths. Depending on path sensitivity, it must apply updates to each possible target object.

### May-Alias and Must-Alias

| Relation | Meaning | Example |
| --- | --- | --- |
| **Must-alias** | Two references definitely point to the same object at the considered point | `Cell b = a;` with no reassignment |
| **May-alias** | At least one valid path makes them point to the same object | `target = flag ? a : b;` |
| **No-alias** | Evidence shows the two references cannot point to the same object | Two independently allocated objects not merged by propagation |

In interprocedural analysis, parameters can also alias each other:

~~~java
static void setBoth(Cell a, Cell b) {
    a.value = 1;
    b.value = 2;
}
~~~

If the caller passes the **same object** for `a` and `b`, the final value is `2` because the second assignment overwrites the first. If two distinct objects are passed, `a.value == 1` and `b.value == 2`. One must not infer from **two parameter names** that two independent objects always exist.

## 6. Strong Update and Weak Update

An important engineering decision in heap analysis is distinguishing **strong update** and **weak update**.

- **Strong update:** discards the old state of an abstract memory location and replaces it with the new state when sufficient evidence shows the write targets **that exact location**.
- **Weak update:** retains both old and new possibilities when the write may touch multiple locations or the model does not know the exact target object.

With a simple value-set domain:

~~~text
Before write:  O1.value ∈ {1}
Definitely write O1.value = 7
After strong update: O1.value ∈ {7}

Before write:  O1.value ∈ {1}
Write may target O1 or O2
After weak update for O1: O1.value ∈ {1, 7}
~~~

In `choose(flag)`, if the analyzer does not split the two branches, `target.value = 7` is a **may-write** on `O1` and `O2`. For `O1`, the conservative result is `{1, 7}`, not solely `{7}`.

**Do not equate "object does not escape" with "strong update is always allowed."** Safe strong updates also require evidence of **uniqueness of the abstract location and aliasing possibilities**, including whether a single allocation site can represent multiple concrete objects in a loop or across multiple calls.

Conversely, an object that has escaped may still be eligible for a strong update at a program point if the analysis accurately proves the written location and rules out interfering factors. Escape is a signal affecting precision, **not the sole replacement rule**.

## 7. Escape and Interprocedural Analysis

A method call can **retain** a reference, **mutate a field**, or **return an alias** to the caller.

~~~java
final class Holder {
    private Cell saved;

    void save(Cell cell) {
        this.saved = cell;
    }

    Cell get() {
        return saved;
    }
}
~~~

When called:

~~~java
Holder holder = new Holder();
Cell local = new Cell(3);
holder.save(local);
Cell again = holder.get();
again.value = 11;
// local.value is also 11
~~~

`local` has escaped the scope of the `save` call if `holder` can be accessed afterward. `again` and `local` reference the same object, so a later write in the caller can affect all aliases.

A useful interprocedural analyzer typically needs **method summaries**:

| Callee effect | Information to record |
| --- | --- |
| Does it retain the reference? | Is the parameter written into a field, static field, or callback? |
| Does it modify the heap? | Which fields may be written, and on which objects? |
| Does it return an alias or a fresh object? | Can the return value be the same object as a parameter? |
| Does it throw exceptions? | Which paths skip code following the call? |
| Does it invoke callbacks? | Which objects does the callback receive, and can it retain or mutate them? |

An ideal summary might state that `Holder.save(cell)` writes reference `cell` into `this.saved`, and `Holder.get()` returns an alias of `this.saved`. When summaries and method bodies are missing, the tool may have to assume broader effects, depending on its goals and soundness policy.

### Passing to a Callee Is Not Necessarily Escape

~~~java
static int inspect(Cell cell) {
    return cell.value; // Read-only
}

static int useLocally() {
    Cell cell = new Cell(5);
    return inspect(cell);
}
~~~

If the tool sees the body of `inspect` and proves it does not store the reference, merely **passing an argument** does not make `cell` escape `useLocally`. This changes if `inspect` is an out-of-scope call or a callback that might retain references.

Thus the claim "whenever an object is passed as an argument, it escapes" is **overly strong**.

## 8. Escape via Lambdas, Callbacks, and Other Threads

### 8.1. Capturing in a Lambda

~~~java
static Runnable createTask() {
    Cell cell = new Cell(1);

    return () -> {
        System.out.println(cell.value);
    };
}
~~~

The lambda captures the `cell` reference. `createTask` returns a `Runnable` carrying behavior that can read `cell` later, so the `Cell` object **escapes transitively through the closure/lambda**.

Notable point: the local variable `cell` obeys the *effectively final* rule because the reference is never reassigned; yet the `Cell` object itself remains mutable. A caller can keep the `Runnable` alive longer than the lifetime of the `createTask` invocation.

### 8.2. An Executor Can Make an Object Accessible from Another Thread

~~~java
static void submit(java.util.concurrent.Executor executor) {
    Cell cell = new Cell(1);

    executor.execute(() -> System.out.println(cell.value));
    cell.value = 2;
}
~~~

The object is captured and passed to `executor.execute`. Actual execution depends on the implementation: some executors run inline on the calling thread, some run on another thread, and some reject tasks. **One must not assume with certainty that callbacks always run asynchronously.**

If the task does run on another thread, **thread escape**, *happens-before* relationships, synchronization, and data-race possibilities must be examined. In the example with `cell.value = 2` after submitting, there is insufficient basis to guarantee every print will observe `2`.

### 8.3. `Thread.start` and Object Publication

~~~java
static void startWorker() {
    Cell cell = new Cell(1);

    Thread worker = new Thread(() -> System.out.println(cell.value));
    worker.start();

    cell.value = 2;
}
~~~

`Thread.start()` creates an execution path on another thread. Capturing `cell` enables it to be read from the new thread. Java Memory Model rules establish a *happens-before* relationship from actions prior to `start()` to the new thread; the write `cell.value = 2` **after** `start()` is not automatically ordered before the other thread's read. Proper synchronization is needed if a deterministic value is required.

**Thread escape is not automatic proof of a race**. Concluding a race also requires conflicting accesses, synchronization order, and concurrency feasibility. A shared object that is only read immutably or properly synchronized can be safe.

## 9. `this` Escaping from a Constructor

Escape can happen even while an object has **not yet finished initializing**.

~~~java
final class EarlyPublish {
    static EarlyPublish shared;
    int ready;

    EarlyPublish() {
        shared = this; // Publishes reference before constructor finishes
        ready = 42;
    }
}
~~~

After `shared = this`, another component has a path to obtain a reference to the object. If another thread reads `shared` and `ready` without appropriate synchronization, it can observe incomplete state or unexpected behavior.

This pattern is commonly called **this-escape**. It is a signal to inspect initialization design and **safe publication**, not proof that the program definitely fails on every run. Visibility order of writes depends on synchronization and the Java Memory Model.

Another variant is calling an overridable instance method from a constructor: in certain situations, a subclass can observe the object before subclass initialization completes. That relates to dispatch and initialization, though one should not assume every internal call in a constructor escapes the reference externally.

## 10. How Does Escape Affect Nullness, Taint, and Resources?

### 10.1. Nullness After a Call with Unknown Effects

~~~java
static void process(Cell cell,
                    java.util.function.Consumer<Cell> action) {
    cell.value = 1;
    action.accept(cell);
    int result = cell.value;
}
~~~

Considering only the `int value` field, there is no `null` issue on this field; however, value analysis **cannot assume `result == 1`** when `action` may modify `cell.value`.

With a reference field:

~~~java
final class Record {
    String name;
}

static int nameLength(Record record,
                      java.util.function.Consumer<Record> hook) {
    record.name = "guest";
    hook.accept(record);
    return record.name.length();
}
~~~

If `hook` can set `record.name = null`, `nameLength` can throw an NPE after `hook` returns. Conversely, if `hook`'s contract/behavior is proved not to modify `name`, the warning at `length()` can be eliminated.

### 10.2. Taint Through a Retained Object

~~~java
final class RequestData {
    String query;
}

static void registerRequest(Service service, String userInput) {
    RequestData data = new RequestData();
    data.query = userInput;
    service.retain(data);
}
~~~

`Service` is a hypothetical application type with a `retain` method. If `userInput` can come from an untrusted request and `retain` stores `data` for later use, **tainted** information must follow the relation:

~~~text
userInput → data.query → service retains data → later read → sink
~~~

If an analysis tracks `userInput` only within `registerRequest` and discards facts when the method exits, it can **miss** the path to the sink. However, an object holding untrusted input **does not automatically** prove SQL injection: there must be a dangerous sink call, a data-flow path, and corresponding source/sink rules.

### 10.3. Resources and Ownership

~~~java
static java.io.InputStream openStream(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.newInputStream(path);
}
~~~

The resource reference is returned to the caller; responsibility for closing the resource is typically transferred to the receiving code by API contract. A resource-leak rule **should not** automatically treat every `return stream` as a leak in the callee when the API clearly assigns closing responsibility to the caller.

Conversely, if a method opens a stream and stores it into a field or callback, the tool needs to track **who owns** it and **which paths close** the resource, including exceptions. Only escape analysis combined with *typestate* (`OPEN`, `CLOSED`, `MAYBE_OPEN`) and control-flow analysis can draw sound conclusions.

## 11. How Does Escape Analysis in a Compiler Differ from Bug Analysis?

The term **escape analysis** also frequently appears when discussing JVM JIT compilers and performance optimizations.

A compiler may prove an object does not escape and use that fact to consider:

- **Scalar replacement:** replacing an intermediate object with individual values when observable semantics can be preserved.
- **Allocation elimination:** eliminating unnecessary physical allocations after optimization.
- **Lock optimization:** optimizing synchronization operations under proved-safe conditions.

**Do not infer that a non-escaping Java object is guaranteed to be stack-allocated.** Physical allocation placement and optimizations are implementation/JIT details depending on the program, JVM version, profiling, and runtime conditions. Java still defines objects and references according to language semantics, even though the VM may optimize how they are implemented.

| Goal | Primary question | Example benefit |
| --- | --- | --- |
| **Static bug-finding analysis** | Who can access/modify the object at this point? | Identifies NPEs, taint, leaked resources, or false positives |
| **Interprocedural/heap analysis** | How do references flow through fields, returns, callbacks, and threads? | Builds summaries, points-to graphs, and effect analysis |
| **Compiler/JIT optimization** | Can allocations/copies/locks be eliminated while preserving behavior? | Reduces runtime cost when proved safe |

The two uses of escape are related, yet conclusions from a bug-finding tool must not be used to assert that a particular JVM performed a specific optimization.

## 12. Why Does Escape Analysis Usually Give Only an Approximation?

Tools do not always have complete code or runtime state:

- **Interfaces and polymorphism:** `action.accept(cell)` can dispatch to many implementations.
- **Reflection, dynamic proxies, and dependency injection:** objects can be stored or accessed via paths hard to see in the call graph.
- **Native code and libraries without bodies:** lacking summaries for field writes or object retention.
- **Collections and complex heaps:** multiple objects may reside in the same structure, accessed via different aliases.
- **Callbacks and asynchrony:** objects may be used later or on different threads.
- **Loops:** one allocation site can correspond to many distinct concrete objects; site-based merging can create false aliases.
- **Concurrency and shared mutable state:** state can change between points if accesses from other threads are allowed.
- **Resource limits:** context-sensitive, path-sensitive, and detailed heap analysis increases time/memory usage.

A conservative **may-escape** analysis may mark an object as *may escape* when it cannot prove the object stays local. This reduces the risk of missing effects, yet makes proving exact field values harder, thereby increasing **false positives**.

Conversely, assuming an external call does not retain a reference when it actually keeps one can cause the tool to **miss** data paths or field mutations in later uses.

## 13. Example Comparing Two Modeling Approaches

Consider:

~~~java
static int readAfterHook(java.util.function.Consumer<Cell> hook) {
    Cell cell = new Cell(5);
    hook.accept(cell);
    return cell.value;
}
~~~

Suppose `hook` is validly supplied by the caller and throws no exceptions on the normal paths analyzed.

**Approach A — Accurate summary available:** The tool knows at the specific call site that `hook` only reads `cell.value`, retains no reference, and writes no fields. The result can be determined to be `5`.

**Approach B — Callee unknown:** The tool does not know whether `hook` can mutate or retain `cell`. It must add possibilities to the model, so it must not assert `cell.value == 5` after `accept`.

Both approaches can rely on the exact same intraprocedural CFG. The difference lies in **call modeling, points-to/aliasing, and heap effects**.

| State at `return` | With read-only hook model | Unknown hook implementation |
| --- | --- | --- |
| Is `cell` definitely created in the method? | Yes | Yes |
| Is `cell` written via `hook`? | No, per summary | Possibly |
| Is `cell` retained by `hook`? | No, per summary | Possibly |
| Is `cell.value` definitely `5`? | Yes | Insufficient evidence |
| Appropriate analysis action | Keep exact value | Use conservative approximation; inspect targets/summaries further |

This illustrates why higher context sensitivity or adding library models can improve finding quality without changing the inspected code itself.

## 14. Workflow for Reading Warnings Related to Object Escape

When an IDE, build, or CI tool warns of a risk on a field or at a call:

1. **Identify the concrete/abstract object mentioned:** where is it allocated, and which variables point to it?
2. **Sketch simple points-to/aliases:** do any other variables, parameters, fields, or collection elements point to the object?
3. **Locate escape points:** returns, field/static writes, passing to callees that may retain it, callback captures, thread publication, or returned object graphs.
4. **Separate escape from mutation:** is there evidence the object is **modified**, or only that it **may be accessed** elsewhere?
5. **Check summaries/call graph:** does the tool know all implementations of callbacks/interfaces, and does it model heap effects accurately?
6. **Inspect normal and exceptional flows:** can the resource or object be used after `return`, `throw`, or cleanup branches?
7. **Assess precision:** does the warning rely on must-alias or only may-alias; was a strong update replaced by a weak update?
8. **Compare environments:** do Java version, classpath, libraries, frameworks, analyzer version, and model configuration match between IDE and CI?
9. **Verify and fix:** use tests or tracing to check execution paths, fix contracts/ownership or state flow; suppress a finding only with sound justification.

A conclusion that an "object escapes" **is not** a bug report by itself. It only states that a reference or object graph may be accessed from outside the scope, thereby changing what the analyzer can prove.

## 15. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "When a local variable leaves scope, the object disappears too." | The object may still be held via a return, field, collection, or callback. |
| "Returning `cell.value` also makes `cell` escape." | Returning an `int` passes only an integer value; it does not return the `Cell` reference. |
| "Passing an object to a method definitely makes it escape." | If the callee only reads and retains no reference, the object may still not escape. |
| "Method escape means thread escape." | A caller on the same thread can hold the object; evidence of cross-thread access is required. |
| "If an object escapes, its fields have definitely changed." | Escape is only accessibility; mutation is a separate event. |
| "If an object does not escape, all writes are strong updates." | May-alias, uniqueness, and abstraction precision still matter. |
| "Two parameter variables always point to two different objects." | The caller can pass the same instance for both. |
| "Callbacks always run asynchronously." | Depends on the API/executor; may run synchronously or be rejected. |
| "Escape analysis means allocating objects on the stack." | That is not a guarantee of the Java language or every JVM. |
| "No warning means no dangerous escape path." | The tool may lack models, classpath, callbacks, or exception paths. |

## 16. Self-Check Exercises with Answers

### Exercise 1: Reference Returned Outside

~~~java
static Cell build() {
    Cell c = new Cell(3);
    return c;
}
~~~

**Question:** `c` is a local variable. Does the object escape the method?

**Answer:** Yes. The caller receives a reference to the object via `return c` and can use it after `build` finishes.

### Exercise 2: Object Graph

~~~java
static java.util.List<Cell> makeList() {
    Cell c = new Cell(4);
    var items = new java.util.ArrayList<Cell>();
    items.add(c);
    return items;
}
~~~

**Question:** Does `c` escape even without directly executing `return c`?

**Answer:** Yes. The caller receives `items` and can access `c` through the collection element. This is transitive escape.

### Exercise 3: Aliasing and Writes

~~~java
Cell a = new Cell(1);
Cell b = a;
b.value = 5;
int x = a.value;
~~~

**Question:** What is `x`?

**Answer:** `5`. `a` and `b` must-alias the same object; the write through `b` is observed when reading through `a`.

### Exercise 4: May-Alias

~~~java
Cell a = new Cell(1);
Cell b = new Cell(2);
Cell selected = flag ? a : b;
selected.value = 9;
return a.value;
~~~

**Question:** What can the result be?

**Answer:** `9` if `flag` is true, `1` if `flag` is false. A path-insensitive analysis may have to retain the set `{1, 9}` for `a.value`.

### Exercise 5: Hook with Unknown Effects

~~~java
Cell c = new Cell(2);
action.accept(c);
int after = c.value;
~~~

**Question:** Without knowing the implementation of `action`, can we prove `after == 2`?

**Answer:** No, unless an appropriate contract or summary exists. The callback may modify `c.value` or have other side effects.

### Exercise 6: Method Escape or Thread Escape?

~~~java
static Cell newItem() {
    return new Cell(7);
}
Cell item = newItem();
System.out.println(item.value);
~~~

**Question:** Is there evidence that `Cell` escapes the thread?

**Answer:** No. The object escapes `newItem` via return, yet the snippet does not pass the reference to another thread.

### Exercise 7: Runnable Capture

~~~java
static Runnable task() {
    Cell c = new Cell(7);
    return () -> System.out.println(c.value);
}
~~~

**Question:** Does `c` escape?

**Answer:** Yes. The returned `Runnable` retains behavior reading the object and can be invoked after its creating method finishes. From this example alone, which thread runs the `Runnable` is not yet known.

### Exercise 8: Distinguishing Escape Analysis from NPE

**Question:** An analyzer reports that `record` may escape into `Service.retain`. Can we immediately conclude `record.name.length()` will throw an NPE?

**Answer:** No. One must prove `name` can equal `null` on a path reaching the use site. Escape can make reasoning harder, yet is not proof that the field became `null`.

### Exercise 9: Resource Management

**Question:** A method opens an `InputStream` and returns the stream to the caller. Is this definitely a leak?

**Answer:** No. Returning the object may be an ownership-transfer contract; one must examine the caller, API documentation, and resource-closing paths, including exceptions.

## 17. Key Takeaways

**Escape analysis** indicates whether an object can be accessed outside the analyzed scope; **alias/points-to analysis** indicates which variables and memory locations may point to the same object. Together, the two analyses help determine the impact of assignments, choose strong vs. weak updates, model call effects, and maintain heap state as objects travel through returns, fields, collections, callbacks, or threads.

Escape **differs** from mutation, method escape **differs** from thread escape, and neither **automatically** determines whether a warning is true or false. Reliable reasoning additionally requires the CFG, data flow, library summaries, branch conditions, exceptions, and Java Memory Model semantics when sharing occurs across threads.

When encountering a Java finding in an IDE, build, or CI, ask: **"Where can this object go, who can hold or mutate it, and does the tool have strong enough evidence to assert which values a field still holds at the use site?"** That is the foundation for checking nullness, taint, resources, and recognizing false positives in static analysis.
