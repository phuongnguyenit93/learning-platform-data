# Examples of False Warnings or Missed Bugs Due to Imprecise Memory Models

## Learning Objectives

After this lesson, you will be able to:

- Explain the difference between a **reference variable** and a **heap object** in Java, and recognize when two references can point to the same object (*aliasing*).
- Distinguish **may-alias**, **must-alias**, **points-to sets**, and the possibility of two distinct objects being merged into one abstract object.
- Use Java examples to demonstrate **false positives** when a memory model over-approximates too broadly, and **false negatives** when a tool misses aliasing or performs unsound memory updates.
- Explain the impact of **field sensitivity**, **array/index sensitivity**, **flow sensitivity**, **context sensitivity**, and **strong/weak updates** on warnings.
- Recognize interprocedural cases, escaping heap state (*escape*), resources, security data flows, and concurrency that complicate memory reasoning.
- Inspect a warning in an IDE, build, or CI by constructing an **object graph, feasible paths, pre/post-operation states, and a reproducing case**, rather than relying solely on the rule name.

This lesson belongs to the **Memory and Aliasing** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module introduces static analysis of Java source code and bytecode: control flow, data flow, abstract interpretation, bug and security detection, distinguishing false positives from real bugs, and integrating tools into IDEs, builds, and CI.

**Key message:** A tool can accurately track `if` paths and assignments to local variables yet still emit false warnings or miss bugs if it models **referenced objects** inaccurately. The memory model is the bridge between syntax like `a.field` and actual object state on the heap.

## 1. Foundations: References Differ from Objects

Consider a simple class:

```java
final class Box {
    String text;

    Box(String text) {
        this.text = text;
    }
}
```

Two variables can point to the same object:

```java
static String sameObject() {
    Box a = new Box("ready");
    Box b = a;
    b.text = "changed";
    return a.text; // "changed"
}
```

Reference graph after `Box b = a`:

```text
     variable a ----+
                    |
                    v
                 [Box #1]
                    |
                    +--- text = "ready"
                    ^
                    |
     variable b ----+
```

`b.text = "changed"` modifies a **field on the shared object**, so `a.text` also reads the new value. This is **aliasing**: two references pointing to the same object identity.

Conversely:

```java
static String differentObjects() {
    Box a = new Box("first");
    Box b = new Box("second");
    a.text = null;
    return b.text; // "second"
}
```

Each execution of `new Box(...)` creates a separate object. Modifying `a.text` does not change `b.text` when `a` and `b` point to **two distinct objects**.

### Reassigning a Reference Is Not Mutating an Object

```java
Box a = new Box("old");
Box b = a;
a = new Box("new");
String value = b.text; // "old"
```

`a = new Box("new")` **changes which object variable `a` points to**, rather than overwriting the old object. `b` still points to the original object. An analyzer that conflates "variable value" with "object field" might wrongly infer `b.text` changes along with `a`.

In Java, `a == b` on two object references (when types allow comparison) checks **reference identity**, not whether contents are equal under `equals`.

## 2. Three Layers of Information: Variables, Abstract Objects, and Fields

Conceptually, an analyzer can manage:

1. **Variable environment** `Env`: which object or `null` can each local variable currently point to?
2. **Abstract heap graph** `Heap^\#`: which objects/memory locations are modeled?
3. **Field states**: which abstract objects have field `text` equal to `null`, NON_NULL, or UNKNOWN?

In Java, one notation is:

\[
\mathrm{Pt}(v)\subseteq H^\#\cup\{\mathrm{null}\},
\]

where `Pt(v)` is the **points-to set** of reference `v`, and `H^\#` is the set of abstract object identifiers.

Example:

```text
Pt(a) = {H1}
Pt(b) = {H1, H2}

Heap[H1, text] = NON_NULL
Heap[H2, text] = MAYBE_NULL
```

From this one can infer `b.text` **may** equal `null` if `b` actually points to an object in `H2`. Yet the conclusion still depends on whether the **abstract model properly covers runtime objects and branch relations**.

| Term | Meaning |
|---|---|
| **May-alias** | Two references **may** point to the same object in at least one feasible state. |
| **Must-alias** | Two references **definitely** point to the same object across all feasible states considered. |
| **No-alias / disjoint** | Two references definitely do not point to the same object across the states considered. |
| **Points-to over-approximation** | Abstract target sets may contain extra possibilities so no real object is missed. |
| **Heap abstraction** | Multiple runtime objects may be represented by **one** abstract object. |

**Crucial note:** `Pt(a)\cap Pt(b)\ne\varnothing` under a conservative points-to model usually suffices only to say **aliasing is possible**, not to prove definite aliasing. Even when `Pt(a)=Pt(b)=\{H\}`, `H` may represent **multiple distinct runtime objects**, so one must not automatically infer `a == b`.

## 3. False Positive: Two Distinct Real Objects Merged into One Abstract Object

An analysis commonly uses **allocation-site abstraction**: objects created from the same `new` site may be merged under one abstract identifier. This is a useful approximation, yet can lose distinction.

Self-contained example:

```java
final class Box {
    String text;
    Box(String text) { this.text = text; }
}

final class FactoryExample {
    static Box make() {
        return new Box("ready"); // Same new site.
    }

    static int safe() {
        Box left = make();
        Box right = make();
        left.text = null;
        return right.text.length(); // 5, no NPE.
    }
}
```

The two calls to `make()` execute `new Box("ready")` **twice**, creating **two separate runtime objects**. `left.text = null` modifies only the first object; `right.text` remains `"ready"`. Thus `FactoryExample.safe()` returns `5` in this sequential execution.

However, if the analyzer maps both objects to one abstract site `H_make`:

```text
     runtime                         abstract heap

 left -> Box #1                       left --+
             text = null                    |
                                            v
 right -> Box #2                      [H_make]
             text = "ready"                 ^
                                            |
                                      right-+
```

When writing `left.text = null`, a conservative analyzer knows `H_make` **may contain the written object and other objects**. Using a **weak update** properly, field `H_make.text` can become MAYBE_NULL. When reading `right.text.length()`, it cannot rule out null and emits a warning:

```text
Possible NullPointerException: right.text may be null.
```

This is a **false positive** for the given example, because every actual execution creates two separate objects and `right.text` is untouched.

**Root cause of discrepancy:** two distinct runtime heap objects were **merged**, leading to a **spurious alias possibility**. A conservative warning may be **sound** with respect to the analysis domain yet **imprecise**.

### Ways to Improve

- Use **call-context** or **object-sensitive** analysis to distinguish allocations tied to callers.
- Use **model object cloning** or allocation-site combined with context when cost permits.
- Refine when two `new` executions are proved to create distinct objects.
- Keep warnings phrased as "possible" when evidence is insufficient, rather than asserting a definite NPE.

Not every points-to tool produces the exact same result on this example. Concrete warnings depend on how the tool creates abstract objects and updates the heap.

## 4. False Negative: Missing a Real Alias Loses a Field Update

The opposite, more dangerous case:

```java
final class Box {
    String text;
    Box(String text) { this.text = text; }
}

final class AliasExample {
    static int actualCrash() {
        Box first = new Box("ready");
        Box second = first;
        first.text = null;
        return second.text.length(); // NullPointerException.
    }
}
```

Actual execution path:

```text
first  --+
         v
       [Box #1] --text--> "ready"
         ^
second -+

first.text = null
       [Box #1] --text--> null

second.text.length() -> NullPointerException
```

The assignment `second = first` creates a **must-alias** in this simple execution, because both variables hold the same reference and neither is reassigned. Any write to `first.text` must be reflected when querying `second.text`.

If an analyzer wrongly assumes `first` and `second` are two independent objects, it may keep:

```text
first.text  = NULL
second.text = NON_NULL    // Wrong because the alias was lost.
```

And miss the NPE warning. That is a **false negative** caused by a memory model that is **unsound** on the analyzed path.

### Symmetric Lesson

| Flaw in the model | Common consequence |
|---|---|
| Merging **too many** potential point-to targets | Increases false-warning risk (*false positive*) |
| Ignoring a **real** alias relationship | May miss data flows, side effects, and bugs (*false negative*) |
| Using an overly strong write on targets only **possibly** pointed to | May wrongly drop dangerous states (*false negative*) |
| Merging the heap too broadly while retaining all possibilities | Reduces precision, not necessarily soundness |

**Do not conclude:** "a false warning always proves the tool has a bug" or "no warning proves the program is safe." Always examine the **exact rule, scope, and model assumptions**.

## 5. Field Sensitivity: Merging Two Differently Named Fields Causes False Warnings

Consider an object with two independent fields:

```java
final class Record {
    String primary;
    String backup;

    Record() {
        primary = null;
        backup = "safe";
    }
}

final class FieldExample {
    static int safeBackup() {
        Record record = new Record();
        return record.backup.length(); // 4.
    }
}
```

A **field-sensitive** model tracks each field:

```text
Heap[record, primary] = NULL
Heap[record, backup]  = NON_NULL
```

It can prove `record.backup.length()` is null-safe in the example.

Conversely, a **field-insensitive** model may merge states across multiple reference fields into a single shared cell:

```text
Heap[record, all-reference-fields] = MAYBE_NULL
```

The shared abstract cell must contain both the null possibility of `primary` and the non-null value of `backup`, so the tool may report an NPE at `backup.length()`. This is a **false positive** if the result stems solely from merging fields; `backup` is actually always `"safe"` here.

### False Negative When Unsoundly Overwriting a Shared Cell

```java
static int trulyUnsafe() {
    Record record = new Record();
    record.backup = "still safe";
    return record.primary.length(); // NullPointerException.
}
```

If a field-insensitive model treats writing `backup` as a **strong update** writing NON_NULL to the entire shared field cell, it may wrongly infer `primary` is also NON_NULL and **miss the NPE**. Such a strong update is unsound because writing `backup` does not modify `primary`.

However, **field-insensitivity does not automatically mean unsoundness**: a conservative design using possibility merging and weak updates can remain sound, at the cost of more warnings.

## 6. Array/Index Sensitivity: Different Elements Are Not the Same Location

Array elements are distinct memory locations, yet a simple tool may merge all elements of an array into one **summary cell**.

```java
static int safeArray() {
    String[] words = new String[2];
    words[0] = null;
    words[1] = "ok";
    return words[1].length(); // 2.
}
```

Index-sensitive model:

```text
Array[words, 0] = NULL
Array[words, 1] = NON_NULL
```

Index-insensitive model:

```text
Array[words, *] = MAYBE_NULL
```

In the second model, reading `words[1]` may be treated as potentially null even though the code explicitly assigned the constant `"ok"` right before. An NPE warning at `words[1].length()` due to losing index information is a **false positive**.

### Case with a Real Bug

```java
static int unsafeArray() {
    String[] words = new String[2];
    words[0] = null;
    words[1] = "ok";
    return words[0].length(); // NullPointerException.
}
```

If a tool uses a NON_NULL write at `words[1]` to **clear** the null possibility in the summary cell of the entire array, it may fail to report the bug at `words[0]`—a **false negative**.

**More realistically:** with non-constant indices like `words[index]`, the tool must combine index value-range facts with corresponding elements. Beyond nullness, there is `ArrayIndexOutOfBoundsException` if `index < 0` or `index >= words.length`. Distinguish the **element model** from **bounds analysis**: they are two distinct sources of warnings.

## 7. Strong Update and Weak Update: When Can Old Values Be Discarded?

A **strong update** allows completely replacing the abstract state of the written location:

\[
H^\#[\ell] \leftarrow v^\#.
\]

It is safe only when the tool knows the operation updates **exact one concrete memory location needing description** across relevant states, not a summary cell representing multiple locations of which only some are modified.

A **weak update** preserves both old values and values that may be written:

\[
H^\#[\ell] \leftarrow H^\#[\ell]\sqcup v^\#.
\]

In the nullness domain:

```text
NULL join NON_NULL = MAYBE_NULL
```

### Example Where the Write Target Is Uncertain

```java
final class Box {
    String text;
    Box(String value) { text = value; }
}

static int mayAlias(boolean same) {
    Box a = new Box(null);
    Box b = same ? a : new Box("ready");
    b.text = "fixed";
    return a.text.length();
}
```

Consider the two paths:

| `same` | `b` points to | Does `b.text="fixed"` modify `a`? | Outcome |
|---|---|---|---|
| `true` | Same object as `a` | Yes | `a.text.length()` returns 5 |
| `false` | Fresh object distinct from `a` | No | Throws `NullPointerException` |

If the tool knows only that `b` **may alias `a`**, yet **strong-updates `a.text` to NON_NULL** after `b.text="fixed"`, it eliminates the `same==false` branch and can create a **false negative**. A proper analysis can either:

- keep the two branches separate (**path-sensitive**), or
- use an appropriate weak update to preserve `a.text=MAYBE_NULL` at the branch merge point.

### Safety Condition for Strong Update

A points-to set containing exact **one abstract object** is insufficient to allow a strong update if that object is a **summary node** representing multiple runtime objects. The tool needs extra evidence such as **unique identity**, precise allocation modeling, and valid alias relationships within the analyzed scope.

This is one of the most important points when evaluating memory-model soundness: **overly aggressive overwriting is more dangerous than conservative warnings**, because it can erase the possibility of real bugs.

## 8. Flow Sensitivity and Path Sensitivity: Same Heap, Different Points in Time

**Flow-sensitive analysis** distinguishes states **before and after statements**. **Flow-insensitive analysis** typically merges statement information across the entire scope without maintaining detailed state ordering.

```java
static int initializedLater() {
    Box box = new Box(null);
    box.text = "ready";
    return box.text.length(); // 5.
}
```

A flow-sensitive analysis can describe:

```text
After new Box(null):       box.text = NULL
After box.text="ready":    box.text = NON_NULL
Before box.text.length():  box.text = NON_NULL
```

A conservative flow-insensitive analysis may retain both NULL and NON_NULL in the summary for `box.text` and warn at `length()`, even though the program clearly assigns a safe value before reading.

**Path sensitivity**, in turn, distinguishes **which branches are taken**. Example:

```java
static int guarded(boolean enabled) {
    Box box = new Box(null);
    if (enabled) {
        box.text = "ready";
    }
    if (enabled) {
        return box.text.length();
    }
    return 0;
}
```

The `enabled==true` path assigns `"ready"` before reading; the `enabled==false` path does not read. The code is NPE-safe on `box.text`. If the tool merges states after the first `if` and fails to preserve the **correlation between the two checks of `enabled`**, it may permit an infeasible path—"did not assign yet still entered the second `if`"—and emit a **false positive**.

A CFG does not automatically prune infeasible paths; analysis may need to record path conditions or sufficiently strong relational abstractions to preserve correlation.

## 9. Context Sensitivity and the Same Allocation Site Across Multiple Calls

Return to the factory:

```java
static Box makeBox() {
    return new Box("ready");
}

static int independent() {
    Box first = makeBox();
    Box second = makeBox();
    first.text = null;
    return second.text.length();
}
```

A model tracking only the allocation site `new Box("ready")` inside `makeBox()` may fail to distinguish the two calls. **Context-sensitive** or **object-sensitive analysis** can sometimes keep heap objects tied to call contexts separate.

However, **context sensitivity does not automatically distinguish every execution of the same call site**. If the same `makeBox()` call executes across multiple loop iterations, a single static context can still represent multiple runtime objects. When evaluating tools, ask about **context flavor**, **context depth**, and **heap summarization method**, rather than relying solely on a "context-sensitive" label.

### False Negative Due to Interprocedural Summary Omitting Heap Updates

```java
static void clear(Box target) {
    target.text = null;
}

static int missedEffect() {
    Box value = new Box("ready");
    clear(value);
    return value.text.length(); // NullPointerException.
}
```

If the summary of `clear` states only "returns `void`" without **recording that it can modify `target.text`**, the caller may keep the pre-call NON_NULL value and miss the bug.

An adequate interprocedural summary for this example must record:

```text
clear(target):
    may-write field target.text
    postcondition: target.text == null
    normal return: void
```

When callee bodies or reliable summaries are unavailable, a conservative analyzer must not assume an out-of-scope call has **no side effects** on objects accessible to the callee.

## 10. Escape Analysis, Constructors, and Externally Shared Objects

An object **escapes** when a reference to it can leave the analyzed scope, for instance:

- returned from a method;
- stored in another object's field or a `static` variable;
- passed to a call that may retain the reference;
- sent to a callback, thread, or another component.

Example:

```java
final class Holder {
    final Box box;

    Holder() {
        box = new Box("initialized");
    }

    int size() {
        return box.text.length();
    }
}
```

If the tool **does not track the constructor** or treats `box` in all instances as potentially uninitialized, it may warn of an NPE at `box.text.length()`. For a `Holder` successfully constructed according to this exact code, `box` and `box.text` are initially non-null.

However, before closing the warning as a false positive, check whether out-of-model mechanisms such as reflection, unsafe allocation, special serialization, or updates to sub-object fields can break the invariant. Here `box` is `final`, yet **`box.text` is not final** and can change to `null` if a reference to `box` is exposed through other code. Tools must distinguish **reference immutability** from **immutability of the referenced object**.

### An Escape Example Breaking the Assumption "Only This Caller Knows the Object"

```java
final class Registry {
    static Box shared;

    static void publish(Box value) {
        shared = value;
    }
}

static int afterPublish() {
    Box local = new Box("ready");
    Registry.publish(local);
    return local.text.length();
}
```

Calling `publish` makes the object accessible through `Registry.shared`. In a single-threaded run with no intervening code, the example still returns `5`. Yet if the program has other call paths or threads that can mutate `Registry.shared.text` before the read, **assuming no external aliases to `local`** is no longer valid.

**Escape does not automatically prove a bug or data race.** It indicates that assumptions about **exclusive ownership, isolation, and update scope** need closer examination.

## 11. Concurrency and the Java Memory Model: Check-Then-Act May Be Insufficient

Heap analysis in multithreaded programs must additionally account for **execution schedules**, **read/write visibility**, and **happens-before relationships** under the Java Memory Model.

Example:

```java
final class SharedLabel {
    volatile String value = "ready";

    int lengthIfPresent() {
        if (value != null) {
            return value.length();
        }
        return 0;
    }

    void clear() {
        value = null;
    }
}
```

The two reads of `value` in `lengthIfPresent()` are **two separate operations**. One thread can read NON_NULL in `if`, then another thread calls `clear()`, and the next read gets `null`, causing `length()` to throw `NullPointerException`. `volatile` establishes visibility and memory ordering semantics under the JMM, yet **does not turn a check-then-use pair into an atomic operation**.

A change specifically for this issue:

```java
int lengthIfPresent() {
    String snapshot = value;
    return snapshot == null ? 0 : snapshot.length();
}
```

The variable `snapshot` holds **a single local reference**. Because `String` objects are immutable, another thread reassigning `value` does not turn `snapshot` into `null`. This fix prevents the NPE caused by checking and re-reading the field in this situation.

Do not overgeneralize "capturing a reference once is safe for every object": for objects with **mutable content**, another thread can still mutate internal state, so synchronization or immutable design may be required.

### False Positives and False Negatives from Ignoring Concurrency

- If the application actually has **only one thread** accessing and no unexpected callbacks, a tool modeling concurrent writes at every point may over-warn.
- If the application is **multithreaded** yet the tool assumes a single thread and ignores updates from other threads, it can miss real bugs.

Before concluding, check whether the tool's scope and rules **support concurrency** or analyze the heap strictly within a single thread.

## 12. Resource Tracking: Aliasing Can Falsely Trigger Resource Leak Warnings

Some analyzers track **OPEN/CLOSED** state of resource objects across aliases.

```java
final class TrackedResource implements AutoCloseable {
    boolean closed;

    @Override
    public void close() {
        closed = true;
    }
}

static boolean closedThroughAlias() {
    TrackedResource original = new TrackedResource();
    TrackedResource anotherName = original;
    anotherName.close();
    return original.closed; // true.
}
```

After `anotherName = original`, both names point to the same object. Calling `anotherName.close()` updates the object's state so `original.closed` is `true`. If a tool tracks resources **by individual variable name** while ignoring aliases, it may mark `original` as unclosed and produce a **false positive** leak warning.

> `TrackedResource` is only an object illustrating state, not an actual OS resource. Assessing leaks of files, sockets, or connections also requires modeling **ownership and closing obligations**.

### Missing an Unclosed Resource When Wrongly Merging Two Objects

```java
static boolean oneRemainsOpen() {
    TrackedResource first = new TrackedResource();
    TrackedResource second = new TrackedResource();
    second.close();
    return first.closed; // false.
}
```

If an analyzer merges both allocations into one abstract object, and then **strong-updates CLOSED for both** when `second.close()` is called, it may wrongly conclude `first` is also closed. That is a form of **false negative** on resource state if closing the second object is treated as fulfilling the obligation to close the first.

In real code, use `try-with-resources` when appropriate to express ownership and closing clearly:

```java
try (java.io.InputStream input =
         new java.io.ByteArrayInputStream(new byte[] {1, 2, 3})) {
    int firstByte = input.read();
    System.out.println(firstByte);
}
```

Resource analysis must inspect both normal and exceptional paths and understand `close()` semantics; it cannot merely count occurrences of the keyword `close`.

## 13. Taint and Security: Data Flowing Through Aliases to Sinks

From a security standpoint, losing alias relationships can cause tools to **lose track of untrusted data**.

```java
final class QueryData {
    String id;
}

static void unsafeLookup(
        String untrustedId,
        java.sql.Connection connection
) throws java.sql.SQLException {
    QueryData first = new QueryData();
    QueryData alias = first;

    alias.id = untrustedId; // Untrusted data written via alias.
    String sql = "SELECT name FROM users WHERE id = '" + first.id + "'";

    try (java.sql.Statement statement = connection.createStatement();
         java.sql.ResultSet results = statement.executeQuery(sql)) {
        while (results.next()) {
            System.out.println(results.getString(1));
        }
    }
}
```

Suppose `untrustedId` receives a value from an HTTP request or an untrusted external source. Because `alias == first`, writing `alias.id = untrustedId` causes `first.id` to also contain untrusted data. String concatenation into SQL creates **SQL injection** risk when the query executes.

**A false negative can happen** if the tool propagates the *tainted* label only through `alias.id`, failing to recognize that `first.id` is the **same heap location**. It might mark `sql` as safe even though data traveled from source to sink.

Conversely, if a tool treats two completely distinct objects as **may-alias** when they actually do not, it can propagate taint to unrelated objects and generate a **false positive**.

### Proper Fix with JDBC

```java
static void safeLookup(
        String untrustedId,
        java.sql.Connection connection
) throws java.sql.SQLException {
    String sql = "SELECT name FROM users WHERE id = ?";

    try (java.sql.PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setString(1, untrustedId);
        try (java.sql.ResultSet results = statement.executeQuery()) {
            while (results.next()) {
                System.out.println(results.getString(1));
            }
        }
    }
}
```

`PreparedStatement` with properly bound parameters separates **data values** from **SQL syntax** in this example. However, for static analysis to recognize the fix as safe, the tool must have an appropriate **JDBC/sink library model**. Do not assume every concatenation or library call acts as a sanitizer.

## 14. Collections, Maps, and Library Contracts: Having Data Does Not Mean Non-Null

Not every warning around memory structures is an alias-analysis flaw. Some warnings are **true** because the API contract permits unexpected states.

```java
static int mapValueLength(java.util.Map<String, String> values) {
    if (values.containsKey("name")) {
        return values.get("name").length();
    }
    return 0;
}
```

`containsKey("name") == true` does not prove `get("name") != null` for `Map` implementations that permit null values, such as `HashMap`:

```java
java.util.Map<String, String> values = new java.util.HashMap<>();
values.put("name", null);
mapValueLength(values); // NullPointerException.
```

Therefore, an NPE warning at `values.get("name").length()` **is not a false positive merely because `containsKey` was checked**. One must know the map implementation, value contract, and whether concurrent modifications occur.

On the other hand, for a list unmodified between two operations, `!list.isEmpty()` can be a useful guard before `list.get(0)`. If a callee can remove elements or another thread mutates the structure between check and read, that argument no longer suffices. Tools need models of **side effects**, collection aliasing, and concurrency assumptions.

## 15. Source vs. Bytecode: How Memory Representations Can Differ

Java static analysis can start from **source AST** or **JVM bytecode**. Both representation levels require heap reasoning:

| Analysis level | Commonly observed information | Modeling risks |
|---|---|---|
| **Java source** | Variable names, field expressions, classes/interfaces, generics, branches, annotations | Missing library source, generated code, or dynamic call targets |
| **JVM bytecode** | `getfield`, `putfield`, `getstatic`, `putstatic`, array ops, `invoke*`, local slots | A source variable does not always map to one stable slot; types and structure are compiler-lowered |
| **IR/SSA** | Intermediate definitions/values, CFG, merges, and abstract heap ops | Easy to confuse updating an SSA variable with updating a heap object without a memory model |

In SSA, local variables are defined once by IR convention, yet **object fields remain mutable memory state**. Converting locals to SSA alone does not solve aliasing between `a.text` and `b.text`.

A bytecode analyzer may resolve calls or field accesses differently from a source-level tool, depending on classpath and models, yet **both face aliasing, allocation-site merging, and side effects**.

### Interprocedural Calls and External Libraries

Example:

```java
static int afterUnknownCall(Box value, java.util.function.Consumer<Box> action) {
    action.accept(value);
    return value.text.length();
}
```

With an unknown `action`, `accept(value)` can alter `value.text`. If the tool assumes the call has no effect, it may **miss a bug**. If it conservatively treats `value.text` as potentially anything, it may warn of an NPE **even though the concrete caller supplies a consumer that does not mutate the object**.

A **context-sensitive** analysis or accurate summary of the consumer can reduce discrepancies; reflection, native code, dynamic proxies, and framework callbacks make memory boundaries harder to observe.

## 16. Synthesis Problem: Identifying Two Warnings and Two Kinds of Discrepancy

Consider this example (using `Box` from section 1):

```java
static int analyze(boolean copy) {
    Box first = new Box("ok");
    Box second = copy ? first : new Box("new");

    first.text = null;

    if (copy) {
        return second.text.length();
    }
    return second.text.length();
}
```

The two `return` branches look identical, yet **aliasing differs**:

| `copy` | `second` | Does `first.text=null` affect `second`? | Outcome |
|---|---|---|---|
| `true` | Same object as `first` | Yes | `NullPointerException` |
| `false` | Separate `new Box("new")` object | No | Returns 3 |

Now evaluate two tool conclusions:

**Conclusion A:** "`second.text.length()` definitely causes an NPE on all paths." Wrong for `copy=false` because the second object has `"new"`. This is an overly strong conclusion; if reported as "**possible** NPE at statement," understand that **there is a real buggy path**, so it is not a false positive.

**Conclusion B:** "`second.text.length()` is always safe because `second` was initialized with a non-null string." Wrong for `copy=true` because `second` aliases `first` and receives the effect of the null write. If the tool omits the warning entirely due to that assumption, it can be a **false negative**.

Key point when evaluating alerts: **a warning on a line is not automatically a false positive simply because one input runs safely**. To refute a "possible" warning, one must prove **no real path exists** causing the bug within the stated scope.

## 17. Workflow for Investigating Alias/Heap Warnings in IDEs and CI

When encountering a warning at `target.field.method()`, follow these steps:

1. **Identify target objects:** which runtime objects can `target` reference? Can it be `null`?
2. **Draw a small reference graph:** which variables, fields, array elements, collections, and parameters can hold the same reference?
3. **Inspect all relevant writes:** `obj.field=...`, object-mutating calls, array or collection operations, callbacks, concurrent writes.
4. **Distinguish reference assignment from object write:** `a=b`, `a=new ...`, and `a.field=...` have different effects.
5. **Determine model sensitivity:** field-sensitive, array-sensitive, flow-sensitive, path-sensitive, context-sensitive, and allocation-site abstraction.
6. **Check strong/weak updates:** did the tool discard old values on a truly unique location, or wrongly discard values across multiple objects?
7. **Check boundaries:** how are callees, constructors, frameworks, JNI, reflection, and external data modeled?
8. **Analyze concurrency:** do other threads mutate the object, and what are `volatile`, locks, and happens-before relations?
9. **Reproduce and classify:** write a Java/JUnit case for the suspect path, comparing runtime execution against the rule's exact claim.
10. **Fix per contract:** add null checks, ensure resource ownership, use parameterized queries, or clarify ownership/immutability. Do not edit code merely to silence warnings.

### Diagnostic Report Template

```text
Rule / location:     POSSIBLE_NULL_DEREFERENCE / Target.method
Scope:               method, module, analyzed callees
Concrete objects:    Are A and B the same object or different objects?
Aliasing:            may-alias / must-alias / no-alias
Heap cell:           site/context + field/index
Write:               which operation can modify that memory cell?
Read:                which memory cell does the warned line read?
Model:               field/index/flow/context sensitivity; strong/weak
Path:                branch conditions and calls that occurred
Counterexample:      data, heap state, JVM environment
Observation:         exception/value when actually run
Conclusion:          real bug / false positive / insufficient evidence
Action:              fix code, improve model, or record justified suppression
```

In the **IDE**, tools typically give fast warnings using limited models. In **build/CI**, analysis may additionally process bytecode, update method summaries, and trace callers/heaps deeper. Record **rule, tool version, classpath, configuration, and reproducing case** when a warning changes between two environments; differing results may come from scope and precision, not necessarily code changes.

## 18. Self-Check Exercises

The snippets below are conceptually independent. For `Box`, use the declaration from section 1; assume sequential execution unless threads are mentioned. Distinguish **real runtime bugs** from **warnings due to overly conservative models**.

### Exercise A — Definite Alias

```java
static int a() {
    Box first = new Box("ok");
    Box second = first;
    first.text = null;
    return second.text.length();
}
```

Question: Is there an NPE? What kind of flaw might a tool exhibit if it ignores `second=first`?

### Exercise B — Independence of Two Objects

```java
static int b() {
    Box first = new Box("one");
    Box second = new Box("two");
    first.text = null;
    return second.text.length();
}
```

Question: What is the actual result? If a tool merges both objects and reports "possible NPE," what is that?

### Exercise C — Loss of Field Precision

```java
static int c() {
    Record r = new Record();
    return r.backup.length();
}
```

Given `primary=null` and `backup="safe"`. How can a field-insensitive model go wrong?

### Exercise D — Arrays

```java
static int d() {
    String[] data = new String[2];
    data[0] = null;
    data[1] = "yes";
    return data[1].length();
}
```

Question: What is the actual result, and why might a model merging all indices warn falsely?

### Exercise E — May-Alias Requiring Weak Update

```java
static int e(boolean same) {
    Box a = new Box(null);
    Box b = same ? a : new Box("ok");
    b.text = "fixed";
    return a.text.length();
}
```

Question: Which input causes a bug? Why is unconditionally strong-updating `a.text=NON_NULL` unsound?

### Exercise F — Two Calls to the Same Factory

```java
static Box make() {
    return new Box("ready");
}

static int f() {
    Box x = make();
    Box y = make();
    x.text = null;
    return y.text.length();
}
```

Question: Does one allocation site represent **a single runtime object** in this example?

### Exercise G — Check-Then-Use Across Two Threads

A `volatile String label` is checked with `if (label != null)` and then `label.length()` is called. Another thread may set `label=null` between the two reads. Does `volatile` make the check and use atomic? State a fix for the `String` case.

### Exercise H — Resource Through Alias

```java
static boolean h() {
    TrackedResource a = new TrackedResource();
    TrackedResource b = a;
    b.close();
    return a.closed;
}
```

Question: What is the result, and what false warning occurs if a tool tracks resource closing solely by variable name?

### Exercise I — SQL Warning Across Fields

`QueryData a = new QueryData(); QueryData b = a; b.id = rawInput;`. Later `a.id` is concatenated into SQL and passed to `executeQuery`. If `rawInput` is untrusted data, why can ignoring aliasing cause a false negative?

### Exercise J — Reading the Exact Meaning of a Warning

A method takes input `flag`; `flag=true` causes an NPE, whereas `flag=false` runs safely. The tool reports **"possible NPE"** on the shared line. Testing only `flag=false` shows no error. Is that enough to conclude the warning is a false positive?

### Answers and Explanations

| Exercise | Answer |
|---|---|
| **A** | **NPE occurs**: `first` and `second` point to the same `Box`. Dropping the alias can produce a **false negative**. |
| **B** | Returns **3** because `"two".length()==3`. Treating two separate objects as one and reporting possible NPE is a **false positive** in this example. |
| **C** | `backup` is actually non-null so it returns **4**; if merged with `primary=null`, the model may over-warn NPE at `backup.length()`. |
| **D** | Returns **3**; merging element 0 and element 1 produces MAYBE_NULL at element 1, leading to a false warning. |
| **E** | `same=false` causes an NPE because `a.text` remains null; `same=true` returns 5. An unconditional strong update wrongly deletes the `same=false` branch. |
| **F** | **No**. Two `new` executions on the same line allocate **two separate runtime objects**; a single abstract site may represent both. |
| **G** | **No**. `volatile` does not combine two reads into one operation. Using `String snapshot=label;` and then checking and reading `snapshot` avoids NPEs from the field being reassigned between reads. |
| **H** | Returns **true**. If the analyzer fails to recognize `b` and `a` alias, it may falsely warn that `a` was not closed. |
| **I** | Writing through `b.id` actually mutates `a.id`; losing the alias can lose the taint label before the SQL sink, causing the analyzer to miss SQL injection risk. |
| **J** | **Not yet**. "Possible" requires only **one buggy path**. If `flag=true` truly causes an NPE, the warning is valid even though another path is safe. |

## 19. Summary: How to Reason Properly Before Calling a Warning False

When encountering a memory issue, ask yourself:

- **Which variable holds the reference, which runtime object is created, and which field is mutated?**
- **Are two names must-aliases, may-aliases, or proved no-aliases?**
- **Is one abstract object identifier representing multiple runtime objects?**
- **Does the tool distinguish fields and array indices?**
- **Does it remember write/read order and path conditions properly?**
- **Is a strong update genuinely valid, or is a weak update needed?**
- **Can a callee, constructor, callback, or another thread modify the heap?**
- **Does the warning say "may fail" or "definitely fails"? Has a reproducing path been found?**
- **Does a conclusion valid within one method still hold when considering the module, libraries, and entire program?**

**Key takeaway:** **false positives** often appear when the memory model **over-approximates**—for example, merging distinct objects, fields, or elements, or losing correlation across branches. **False negatives** can appear when the model **misses real aliases, side effects, or writes**, or when a strong update drops dangerous states. Quality reading of Java warnings requires comparing **CFG paths, heap reference relations, and memory-update semantics**, then confirming with a concrete test run aligned with the analysis scope.
