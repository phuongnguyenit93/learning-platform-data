# Ownership, Resource Lifecycles, and Limitations Under Aliasing

## Learning Objectives

In Java, the garbage collector (*GC*) reclaims the memory of objects that are no longer reachable. However, that does not replace **timely closing of resources with dedicated lifecycles**, such as files, sockets, database connections, or lock-holding resources. A common bug arises when multiple references point to the same resource object (**aliasing**): one method assumes it owns the resource, another method also closes it, or nobody takes responsibility for closing it.

For static analysis of Java source code and bytecode, detecting resource leaks is not merely counting `close()` statements. Tools must answer **who owns the resource, which branches it can traverse, through which references it may be closed, and whether it escapes the analyzed scope**.

After this lesson, you will be able to:

- Distinguish **GC-managed heap memory** from **resources requiring explicit release**, along with the roles of `AutoCloseable` and `try-with-resources`.
- Explain **ownership**, **borrowing**, and **ownership transfer** as API contracts in Java.
- Identify **may-alias**, **must-alias**, and **points-to sets**, and analyze how aliasing affects resource closing and heap state updates.
- Trace the `OPEN → CLOSED` lifecycle, early exit paths, exceptions, wrappers, and resources returned from methods.
- Read *resource leak*, *use after close*, and *double close* warnings, distinguishing real bugs from *false positives* due to missing ownership or alias facts.
- Apply API conventions, tests, and static analysis in Java project IDEs, builds, and CI.

This lesson belongs to the **Memory and Aliasing** chapter of the module on static analysis of Java source code and bytecode. Ownership concepts are used to **describe contracts and reason**; standard Java does not have a mandatory language-level ownership checker like some languages designed for that purpose.

## 1. GC Manages Memory, Yet Does Not Replace Resource Management

Consider two scenarios:

```java
String text = new String("hello");
text = null;
```

Once the string object is no longer reachable, the GC can reclaim its memory when appropriate. Java programmers do not manually `free` memory as in C.

Conversely:

```java
InputStream in = Files.newInputStream(path);
int first = in.read();
// Missing close() or try-with-resources.
```

`Files.newInputStream` typically opens an underlying I/O resource. Even if the `in` reference is no longer used, there is **no guarantee** the resource will be released promptly by the GC. Hardware handles, file descriptors, sockets, or server-side state may remain held. Therefore, the stream usage contract requires closing when finished.

### 1.1. Three Things Easily Conflated

| Concept | Unit discussed | Who/what handles it? | Risk when confused |
| --- | --- | --- | --- |
| **Managed heap memory** | Java objects | GC reclaims unreachable objects via runtime mechanisms | Thinking GC also closes all resources promptly |
| **Off-heap or logical resources** | File handles, sockets, database connections, locks, transactions... | APIs and lifecycle contracts, often with `close`/`release`/`commit` or `rollback` | Exhausting pools/handles, hanging transactions, data loss |
| **References/aliases** | Variables, fields, or array elements pointing to an object | Java semantics and points-to analysis | Counting variables instead of counting resources; closing the wrong object or dropping responsibility |

An object can be GC-managed **and simultaneously represent a closable resource**. `AutoCloseable` allows expressing the close action, yet the interface does not automatically ensure every object is closed: consuming code must still fulfill the contract.

### 1.2. `close()` Does Not Mean "Destroy the Object"

For a resource object, `close()` is an **operation defined by the API contract**. After closing, the Java object may still exist on the heap and still have references pointing to it. Not every method on it is forbidden after `close()`; that depends on the API. Some I/O operations throw `IOException` or `IllegalStateException`, whereas some objects have a `close` with negligible effect.

In other words:

- **Losing a reference** does not automatically guarantee the resource was closed.
- **Closing a resource** does not mean the Java object disappears immediately.
- **Having `close()`** is not enough to assume the operation behaves identically across all classes.

## 2. Ownership Is a Contract of Responsibility

The **owner** of a resource is the component responsible for **ending that resource's lifecycle** per the contract. Ownership in the examples below is a design and analysis convention, not a property automatically proved by the compiler for every Java program.

Three common relationship kinds:

| Relationship | Responsibility | Example |
| --- | --- | --- |
| **Owns** | This party must close/release when the valid lifecycle ends | A method opens an `InputStream` itself and uses it within its scope |
| **Borrows** | Permitted to use within allowed scope, **does not close unilaterally** unless the contract assigns that duty | A function reads a few bytes from a stream managed by the caller |
| **Transfers** | Closing responsibility passes to the receiving component; the giver does not keep using it against the contract | A factory opens a stream and returns it to the caller |

Example of transferring ownership to the caller:

```java
static InputStream openReport(Path path) throws IOException {
    return Files.newInputStream(path);  // Caller is responsible for closing.
}

static void showFirstByte(Path path) throws IOException {
    try (InputStream stream = openReport(path)) {
        System.out.println(stream.read());
    }
}
```

`openReport` **must not** close the stream before returning, if the API promises the caller receives a usable stream. The caller receives ownership and uses `try-with-resources` to close it.

In real APIs, this policy should be clearly documented in Javadoc, API naming, return types, or ownership-supporting annotations/frameworks. There is no single universal ownership annotation that all Java compilers and analyzers understand identically out of the box.

### 2.1. Ownership Is Not Necessarily Tied to "Who Created the Variable"

```java
InputStream resource = openReport(path);
InputStream otherName = resource;
```

Here there are **two variables** yet only **one stream object**, so two owners do not magically appear just because two references exist. The owner may be the current method; `otherName` is simply an alias within that same scope.

Conversely, a method can **receive** a stream from a caller yet be assigned closing responsibility by contract. One should not infer "parameters are always borrowed" or "if I didn't directly call `new` on the stream, I don't have to close it."

### 2.2. State-Based Lifecycle Thinking

For a closable resource, an analyzer can use conceptual states:

- **`OPEN`**: the resource is open and usage contracts must be obeyed.
- **`CLOSED`**: the close operation succeeded according to the model.
- **`TRANSFERRED`**: closing responsibility passed outside the current scope.
- **`UNKNOWN`**: insufficient information to determine whether the resource is closed, open, or transferred.

A simple diagram:

```mermaid
flowchart TD
    A["Acquire/receive resource"] --> B{"Ownership contract?"}
    B -->|"Owns"| O["OPEN — current scope owns"]
    B -->|"Borrows"| L["BORROWED — caller/other owner manages"]
    O -->|"close succeeds"| C["CLOSED"]
    O -->|"validly returned/handed off"| T["TRANSFERRED"]
    O -->|"leaves scope while still owned/open"| W["Potential resource leak"]
    L -->|"finished using"| R["Control returns to owner"]
    T --> N["New owner responsible for close"]
```

This is a **reasoning model**, not the exact state machine of every `AutoCloseable` implementation. A `close` call can throw an exception; APIs may specify different states after a failed close. Analyzers must reflect concrete contracts.

## 3. Aliasing: Multiple References, One Object

In Java, reference-type variables hold **references to objects**, without automatically copying the object when assigning one variable to another.

```java
final class Box {
    int value;
}

Box first = new Box();
Box second = first;   // second is an alias of first.
second.value = 42;

System.out.println(first.value);  // Prints 42.
System.out.println(first == second); // true
```

`first` and `second` point to the **same object**. Assigning `second.value = 42` changes the state of the object that `first` also observes.

The same happens with resources:

```java
InputStream primary = Files.newInputStream(path);
InputStream alias = primary;

alias.close();
// primary is still a Java reference, yet the shared stream is closed.
```

This is why resource lifecycles cannot be analyzed by tracking individual **variable names** alone. Closed state belongs to the **object/resource pointed to by the reference**, not solely the reference name on which `close` was invoked.

### 3.1. Must-Alias, May-Alias, and No-Alias

| Relation | Meaning | Example |
| --- | --- | --- |
| **Must-alias** | Two reference expressions **definitely** refer to the same object at the considered point (under the model) | `b = a` with no reassignment before the point considered |
| **May-alias** | Two expressions **may** point to the same object, depending on path | `chosen = flag ? a : b`; `a` and `b` may differ |
| **No-alias** | Two expressions **cannot** point to the same object within the analyzed scope | Two separately allocated objects with no assignment making references coincide |

Do not equate `equals` with aliasing. Two objects can have equal contents under `equals` yet be **two distinct objects**. The `==` operator on two references checks reference identity at runtime; it is also not a complete method for resolving static aliasing when values are unknown.

### 3.2. Points-To Sets Are the Static Analysis Model

A **points-to analysis** tool usually attaches to each variable a set of abstract objects it may point to.

```java
InputStream a = Files.newInputStream(pathA);
InputStream b = Files.newInputStream(pathB);
InputStream selected;

if (useA) {
    selected = a;
} else {
    selected = b;
}
selected.close();
```

Call the allocation site for `a` `hA` and for `b` `hB`. At the point after the `if`:

```text
Pts(a)        = {hA}
Pts(b)        = {hB}
Pts(selected) = {hA, hB}
```

The statement `selected.close()` can close resource **hA or hB**, not both in a single execution. The **unchosen** resource remains open unless handled on another path. If the method owns both, closing only `selected` is **not enough**.

**Note:** points-to sets are represented using abstract objects (typically tied to allocation sites and possibly contexts), not necessarily one unique object per dynamic allocation. This also creates precision limits.

### 3.3. Aliasing Changes Over Time

```java
Box a = new Box();
Box b = a;          // a and b must-alias.
b = new Box();      // b switches to another object.
b.value = 5;        // Does not change a.value.
```

An alias conclusion is valid only at the **analyzed program point and context**. After reassigning `b`, may/must-alias relationships must be updated.

## 4. Bug Example: Closing Through an Alias and Continuing to Use

```java
static int readTwice(Path path) throws IOException {
    InputStream stream = Files.newInputStream(path);
    InputStream shared = stream;

    int first = shared.read();
    shared.close();

    int second = stream.read(); // Reading after the shared resource was closed.
    return first + second;
}
```

`stream` and `shared` point to the same stream. After `shared.close()`, `stream.read()` must not be treated as reading from an open stream merely because variable name `stream` never appeared in a `close` call.

For standard file streams, reading after close typically throws `IOException`. However, **not every `InputStream` class has identical use-after-close behavior**; confirming the exact exception requires inspecting the implementation.

### 4.1. Why Is "Closing Twice" Not Always Like "Double Freeing Memory"?

```java
InputStream a = Files.newInputStream(path);
InputStream b = a;

a.close();
b.close();
```

Some APIs permit calling `close` repeatedly with no further effect; some APIs may not support it or may trigger specific effects. For instance, Java's `Closeable` contract specifies that closing an already-closed stream **has no effect**, yet this rule should not be generalized to every `AutoCloseable` and every custom resource component.

In Java, the issue is more often **unclear closing responsibility**, **premature closing before use**, or **side effects of close**, rather than a "heap double free" in the manual memory management sense.

### 4.2. Fixing by Ownership Lifecycle

If a method opens and uses a resource itself, the clear pattern is **one owner, one lifecycle scope**:

```java
static int readTwoBytes(Path path) throws IOException {
    try (InputStream stream = Files.newInputStream(path)) {
        int first = stream.read();
        int second = stream.read();

        return first + second;
    }
}
```

`try-with-resources` closes `stream` when leaving the block, including normal `return` and typical exceptions inside the block. If the stream lacks two bytes, `read()` may return `-1`; this example illustrates lifecycle only, not a full specification for reading two bytes reliably.

## 5. Try-With-Resources: Scope-Based Lifecycle Management

Since Java 7, `try-with-resources` allows declaring resources implementing `AutoCloseable` to be closed automatically upon exiting the `try` block.

```java
static long countBytes(Path path) throws IOException {
    try (InputStream stream = Files.newInputStream(path)) {
        long count = 0;
        while (stream.read() != -1) {
            count++;
        }
        return count;
    }
}
```

Both normal completion and early `return` route execution through the resource-closing mechanism. If reading throws `IOException`, Java still attempts to call `close()` per `try-with-resources` rules.

### 5.1. Why Is It Better Than Manual Closing?

Bug-prone snippet:

```java
static String load(Path path) throws IOException {
    InputStream stream = Files.newInputStream(path);
    byte[] bytes = stream.readAllBytes();
    stream.close();
    return new String(bytes, StandardCharsets.UTF_8);
}
```

If `readAllBytes()` throws an exception, `stream.close()` is skipped. Safer version:

```java
static String load(Path path) throws IOException {
    try (InputStream stream = Files.newInputStream(path)) {
        byte[] bytes = stream.readAllBytes();
        return new String(bytes, StandardCharsets.UTF_8);
    }
}
```

The example uses `InputStream.readAllBytes()`, available since Java 9. If a project targets an older Java version, a different read approach is needed; the `try-with-resources` principle remains the same.

### 5.2. Exceptions in the Body and During Resource Closing

An important characteristic of Java:

- If the `try` body throws an exception and `close()` also throws, the **exception from the body** is normally the **primary exception**.
- The exception thrown from `close()` is recorded as a **suppressed exception**, retrievable via `Throwable.getSuppressed()`.
- When multiple resources are declared in `try-with-resources`, they are closed in **reverse order of successful initialization**.

```java
try (InputStream first = Files.newInputStream(path1);
     InputStream second = Files.newInputStream(path2)) {

    process(first, second);
}
// second is closed before first.
```

If initializing the second resource fails after the first succeeded, Java still attempts to close the first resource. Do not assume "writing it inside `try`" guarantees closing succeeds under all conditions: exact behavior depends on the outcome of `close`, yet this construct prevents a vast number of early-exit leaks.

### 5.3. Java 9 Permits Reusing Effectively Final Variables

An already-declared resource can be used if the variable is `final` or *effectively final*:

```java
InputStream stream = Files.newInputStream(path);
try (stream) {
    consume(stream);
}
```

This is **Java 9+** syntax. When using it, understand the contract that `try` will close **the exact object the variable points to**. If the resource is borrowed and the caller still needs it afterward, passing a borrowed parameter into `try (stream)` usually violates ownership responsibility.

## 6. Borrowing Resources: Do Not Close What the Caller Still Needs

Suppose a method only wants to count bytes from an already-supplied stream:

```java
static long countRemainingBytes(InputStream stream) throws IOException {
    long count = 0;
    while (stream.read() != -1) {
        count++;
    }
    return count;
}
```

This method **does not close** `stream`, under the assumed contract: the parameter is **borrowed**. The caller owns lifecycle management.

```java
try (InputStream stream = Files.newInputStream(path)) {
    long count = countRemainingBytes(stream);
    // If desired, the caller can still use stream within the same lifecycle.
}
```

If the borrowed method is changed to:

```java
static long countRemainingBytes(InputStream stream) throws IOException {
    try (stream) {  // Java 9+: also closes the stream supplied by caller.
        return stream.transferTo(OutputStream.nullOutputStream());
    }
}
```

then responsibility has changed: this method **will close** the supplied stream. This is not an equivalent refactoring of the original borrowed API. Incidentally, `OutputStream.nullOutputStream()` is a Java 11+ API, while `InputStream.transferTo` arrived in Java 9; this snippet exists solely to show the ownership difference, not as an optimization guide for counting bytes.

### 6.1. Ownership Contracts Must Be Clear at API Boundaries

An API accepting an `InputStream` should answer these questions:

- Does the method **have the right to close** the stream?
- If the method throws an exception, who closes the stream?
- After the method returns, can the caller keep using the stream?
- Does the method store the reference in a field or pass it to another thread?
- Can the stream be closed by a wrapper the method creates?

Do not rely on the assumption "a method taking a parameter automatically borrows it." If an API intentionally **takes ownership**, document the contract explicitly, e.g., "method always closes supplied stream, including on failure."

### 6.2. Factories Returning Resources: Ownership Transfer

```java
static BufferedReader openReader(Path path) throws IOException {
    return Files.newBufferedReader(path, StandardCharsets.UTF_8);
}

static String firstLine(Path path) throws IOException {
    try (BufferedReader reader = openReader(path)) {
        return reader.readLine();
    }
}
```

The factory creates and **transfers** closing responsibility to the caller. An analyzer seeing `openReader` exit via `return` must not immediately conclude a leak: the resource **escaped intentionally**. To confirm system-wide safety, ownership must continue to be tracked in the caller.

## 7. Wrappers: Which Object Is Closed, and Does It Close the Underlying Resource?

Java frequently builds **wrapper chains** around a resource:

```java
static String readHeader(Path path) throws IOException {
    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(
                    Files.newInputStream(path),
                    StandardCharsets.UTF_8))) {
        return reader.readLine();
    }
}
```

In this standard example, closing `BufferedReader` closes the underlying `InputStreamReader`, which closes the wrapped `InputStream`. Therefore, a `try-with-resources` managing the **outermost wrapper** is valid under the contracts of these Java classes.

### 7.1. Do Not Assume Every Wrapper Shares the Same Policy

Some wrappers are designed to:

- **Own** and close the inner resource.
- **Borrow** the inner resource and not close it.
- Allow configuring a "leave open" policy.
- Retain the resource for use in a callback or another thread.

For example, if a method builds a new wrapper around a **borrowed** stream, closing the wrapper may accidentally close the caller's resource too. Check the wrapper class's contract rather than looking only at `new Wrapper(stream)`.

### 7.2. Two Aliases Are Not Two Independent Resources

```java
InputStream stream = Files.newInputStream(path);
BufferedInputStream buffered = new BufferedInputStream(stream);
```

Here there are two Java objects (the underlying stream and the wrapper), yet there is a **dependent ownership/closing relation** between them. Closing `buffered` normally closes the underlying stream. An analyzer that simply counts "two `AutoCloseable` objects, one `close` call" may report a false leak if it fails to model the link between wrapper and original resource.

With custom wrappers, the tool may not know `close` propagates. This is a realistic scenario requiring a **library model**, contract, or manual verification when evaluating warnings.

## 8. Exception Paths and Method Exits Determine Whether a Leak Occurs

Consider:

```java
static String firstLine(Path path, boolean skip) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);

    if (skip) {
        return "skipped"; // Opened yet not closed.
    }

    String line = reader.readLine();
    reader.close();
    return line;
}
```

There are at least two risks:

1. **`skip == true` branch:** returns without closing the resource.
2. **Exception from `readLine()`:** skips `close()` and exits the method.

Solution:

```java
static String firstLine(Path path, boolean skip) throws IOException {
    if (skip) {
        return "skipped"; // No resource opened yet.
    }

    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

This shows why one must inspect the **CFG and exception paths**, not just count occurrences of the identifier `close` in a method.

### 8.1. Exit Points That Must Be Analyzed

| Exit point | Risk | Information analyzer needs |
| --- | --- | --- |
| Normal block exit | Resource open and unclosed | Resource state at end of scope |
| Early `return` | Skips subsequent `close` line | Paths to each `return` |
| `throw` or throwing API | Skips manual cleanup | Exceptional CFG and exception-throwing contracts |
| Passing resource out via `return` | Misread as leak in factory | Is ownership transferred? |
| Assigning to field / collection | Lifetime outlives current scope | Escape/aliasing; who takes final responsibility? |
| Passing to thread/callback | Owner may belong to another task | Handoff timing, concurrency, and lifetime |

Do not mark a "leak" merely because a resource is still open right before `return`: if `return` **returns the resource itself to a caller taking ownership**, closing responsibility has transferred. Conversely, if returning a `String` containing no resource and there is no intentional retention effect, an abandoned resource is likely a bug.

## 9. Escape and Long Lifetimes: Resources Outliving Their Creation Scope

A resource **escapes** when a reference to it leaves the local analysis scope, e.g., via return value, field, callback, thread, or collection.

```java
final class Holder implements AutoCloseable {
    private final InputStream stream;

    Holder(Path path) throws IOException {
        this.stream = Files.newInputStream(path);
    }

    int nextByte() throws IOException {
        return stream.read();
    }

    @Override
    public void close() throws IOException {
        stream.close();
    }
}
```

Here `Holder` **owns** `stream` as a resource component of the object. The constructor opens the resource, and the holder's `close` method closes it. The caller should manage the holder:

```java
try (Holder holder = new Holder(path)) {
    System.out.println(holder.nextByte());
}
```

If an analyzer inspects only the constructor and finds no `stream.close()` there, immediately reporting a leak can be wrong: the lifecycle was **transferred to the `Holder` object**. Yet if the caller fails to close the holder, leak risk still exists.

### 9.1. Escape Does Not Prove Safety

```java
static InputStream leakedLater(Path path) throws IOException {
    InputStream stream = Files.newInputStream(path);
    GlobalCache.add(stream); // Reference escapes to a global collection.
    return stream;
}
```

Having multiple aliases or escaping the resource **does not automatically ensure** a clear owner exists. One must know who closes the stream last, when it is evicted from the collection, and whether other consumers are still reading.

In interprocedural analysis, helpful summaries might record:

```text
openReport:
  returns: OPEN resource
  ownership: transfers to caller

Holder.close:
  effect: closes field stream

countRemainingBytes:
  parameter: borrowed stream
  effect: advances stream position; does not close
```

These are **illustrative contracts**, not annotation syntax directly recognized by the Java compiler.

## 10. Heap Alias Analysis: Strong Update and Weak Update

At a point with multiple potential point-to targets, the analyzer must decide how to update state.

Suppose:

```java
InputStream a = Files.newInputStream(pathA);
InputStream b = Files.newInputStream(pathB);
InputStream selected = useA ? a : b;

selected.close();
```

With points-to set:

```text
Pts(selected) = {hA, hB}
```

Because `selected` may be `hA` **or** `hB`, after `close`:

- Analyzing the `useA == true` path: `hA` may be CLOSED, while `hB` stays OPEN.
- Analyzing the `useA == false` path: `hB` may be CLOSED, while `hA` stays OPEN.
- After **merging** the two paths, each object's state may be `{OPEN, CLOSED}`, rather than asserting both are CLOSED.

That is why updating an object's state through a reference with **multiple possible alias targets** usually requires a **weak update** if paths are not kept separate. A **strong update** is valid only when the tool knows the exact target location and has sufficient assumptions regarding observability, aliasing, and operation semantics.

### 10.1. Illustrating the Abstract State Domain

| Abstract object | Before `selected.close()` | After the call, if branches merged |
| --- | --- | --- |
| `hA` | `OPEN` | `MAYBE_OPEN_OR_CLOSED` |
| `hB` | `OPEN` | `MAYBE_OPEN_OR_CLOSED` |

If the analyzer updates both `hA` and `hB` to definitely `CLOSED`, it can miss a leak of the unchosen resource. Conversely, if it treats both as definitely `OPEN`, it can falsely warn despite a real close having occurred.

The analysis becomes more precise when combining **path conditions** with points-to sets; however, analysis cost increases.

### 10.2. Ownership Analysis Also Needs State at Use Points

Example:

```java
InputStream stream = Files.newInputStream(path);
InputStream alias = stream;
alias.close();
stream.read();
```

If the analysis tracks state per **object**, `close` through `alias` makes `stream` reference a CLOSED resource, leading to a use-after-close warning. If it tracks only by variable name, the analyzer can **miss** the affected path.

Conversely, when two references only **may-alias**, a use-after-close warning is only a **risk** for some paths; not every `read` call will definitely fail.

## 11. CFG-Based and Interprocedural Lifecycle Analysis

An analyzer searching for resource leaks can use **typestate**: attaching a state to each resource object and propagating it across statements, branches, and calls.

Example abstract transitions:

```text
acquire()      : UNALLOCATED → OPEN
read(resource) : requires OPEN per API contract
close(resource): OPEN → CLOSED, or uncertain state if close fails
transfer(res)  : OPEN owned-here → OPEN owned-elsewhere
return/throw   : check OPEN resources still belonging to current scope
```

These transitions are only a mental framework. A real analyzer needs to distinguish **may-close**, **must-close**, ownership transfer, close failure possibilities, control-flow scope, and libraries.

### 11.1. When Two Branches Converge

```java
InputStream stream = Files.newInputStream(path);
if (shouldClose) {
    stream.close();
}
use(stream);
```

After `if`, the state of `stream` may be:

- `CLOSED` if the `shouldClose` branch ran and closing succeeded.
- `OPEN` if the branch did not run.

A **may** analysis merges both possibilities into `MAYBE_OPEN_OR_CLOSED`. When `use(stream)` requires an open stream, the analyzer can report **possible use-after-close**. This is a reasonable warning if both branches are feasible and `use` does not accept a closed object.

Moreover, if `shouldClose == false` and there is no subsequent cleanup, we also have a **possible leak** on the unclosed path. One location can involve **two distinct issues**: reading after close and failing to close on the other path.

### 11.2. Between Caller and Callee, Who Closes?

```java
static void send(InputStream stream) throws IOException {
    transmit(stream);
}

static void caller(Path path) throws IOException {
    try (InputStream stream = Files.newInputStream(path)) {
        send(stream);
    }
}
```

If `send` only borrows the stream, this is a sound design. However, if `transmit` closes the stream, the caller can see the object closed before `try` ends. An intraprocedural-only analysis does not know the effect of `transmit`; analyzing accurately requires **library summaries** or descending into called method bodies.

Summary details may include:

- Which parameters are **read**, **written**, **closed**, or **escaped**.
- Whether the return value **aliases** any parameter.
- Whether a new resource is created and ownership transferred to the caller.
- Which exception types may escape, along with resource states on each path.
- Which call sites hold ownership and whether contracts are preserved across branches.

### 11.3. Aliasing and Loops May Require Fixed-Point Iteration

If resources are stored in arrays, collections, or object graphs, loops can modify multiple references and states. Analyzers propagate facts through the CFG and merge at join points; when **back edges** exist, they usually iterate to a **fixed point**.

Convergence means only that the abstract description **no longer changes** under the designed equations. It does not prove the ownership, alias, or library models are complete.

## 12. Boundaries of Static Analysis Under Aliasing

Alias and ownership analysis is challenging because objects can pass through parameters, fields, collections, polymorphism, reflection, and multiple threads.

| Limitation | Impact on conclusions | Example |
| --- | --- | --- |
| **Overly broad points-to** | Many spurious aliases → conservative use-after-close/leak warnings | `selected` treated as able to point to both streams |
| **Missing points-to targets** | Misses real aliases → *false negative* | Resource reference via unmodeled reflection |
| **Unknown ownership transfer** | Factory returning a resource flagged as leak even though caller closes | `return Files.newInputStream(path)` |
| **Unknown wrapper ownership** | Warns inner resource unclosed even though wrapper closes it | `BufferedReader` wrapping `InputStreamReader` |
| **Missing exceptional CFG** | Misses leak when `read` throws an exception | `close` appears only on normal path |
| **Missing library/callback model** | Unknown whether call closes, retains reference, or transfers ownership | Custom API taking a stream |
| **Failure to track escape** | Reports leak early or misses long-term responsibility | Stream stored into a field or returned |
| **Concurrency / other threads** | Close and use ordering misanalyzed | Thread A closes while thread B reads |
| **Depth / interprocedural limits** | Misses path to `close` or leak point | Deep helper call chains |
| **Differences in `AutoCloseable` contracts** | Misreasoning about repeated close, exceptions, or state | Custom class's `close` has special effects |

### 12.1. False Positive: Reporting a Leak Even Though Ownership Transferred

```java
static InputStream create(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

If a tool sees only an OPEN resource at `return`, it may warn. Yet under a factory **ownership-transfer** contract, the resource is not lost here. One must check **whether the caller closes it**.

The right conclusion is not "returning a stream is always safe": if the caller forgets to close it, the leak exists in the caller. Evidence must follow responsibility boundaries.

### 12.2. False Positive: Two Aliases Yet One Resource

```java
InputStream a = Files.newInputStream(path);
InputStream b = a;
b.close();
```

If an analyzer naively tracks variable names and demands `a.close()`, it can falsely warn even though `b.close()` operated on the same object. Accurate points-to analysis for must-alias avoids this warning.

### 12.3. False Negative: "Saw `close`" Yet Missed a Path

```java
InputStream in = Files.newInputStream(path);
if (useImmediately) {
    in.close();
}
return 42;
```

There is a `close` statement in the method, yet the `useImmediately == false` branch exits with the resource still open. A tool that checks only for the presence of `close` without CFG analysis can miss it.

### 12.4. An Undetermined Result Is Not Proof of Safety

If analysis stops due to timeout or does not model callbacks, reports should state the limitation. **UNKNOWN / incomplete** must not be turned into "no leak" without basis. Conversely, one should not assume every warning is a real bug when the call graph has many spurious edges.

## 13. Concurrency: Ownership Is Not Just One Variable at One Time

Suppose a stream is shared between two tasks:

```java
InputStream stream = Files.newInputStream(path);

// Pseudocode: task A reads from stream; task B also holds reference and may close.
startReaderTask(stream);
startClosingTask(stream);
```

If both tasks run concurrently, `close` from one task may happen while the other task is still reading. Without a constraint on **when usage and closing occur**, knowing merely that "`close` happens eventually" is insufficient.

For shared objects, proper design may require:

- One **exclusive owner** responsible for lifecycle.
- A **handoff** rule or synchronization once the last consumer finishes.
- Preventing borrowers from closing the resource without permission.
- Coordinating via `Future`, `join`, callbacks, or appropriate mechanisms to ensure tasks finish using before closing.

One should not assume `volatile` or `synchronized` alone solves every ownership protocol. They guarantee only specific parts of memory/synchronization ordering depending on how they are used.

**Analysis limit:** tracking cross-thread aliases, happens-before order, and resource state under contention is harder than intraprocedural analysis. Some Java tools do not check this kind of lifecycle protocol or warn on only a subset of cases.

## 14. Testing Lifecycle Rather Than Only Return Values

A method can return correct data while leaving a resource open. When designing tests, besides business results, include ways to verify the **resource was actually closed** per contract.

A mock `AutoCloseable` object can be used to observe closing:

```java
final class TrackingResource implements AutoCloseable {
    boolean closed;

    int read() {
        if (closed) {
            throw new IllegalStateException("already closed");
        }
        return 7;
    }

    @Override
    public void close() {
        closed = true;
    }
}

static int consumeAndClose(TrackingResource resource) {
    try (resource) { // Java 9+; method takes ownership per contract.
        return resource.read();
    }
}
```

JUnit 5 test:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ResourceTest {
    @Test
    void closesOwnedResource() {
        TrackingResource resource = new TrackingResource();

        assertEquals(7, consumeAndClose(resource));
        assertTrue(resource.closed);
        assertThrows(IllegalStateException.class, resource::read);
    }
}
```

This test **verifies only the behavior of `TrackingResource` and `consumeAndClose` under the mock model**. It does not prove every `AutoCloseable` implementation works identically, or that no leaks exist across all branches in the application. To test exception paths, add cases where operations inside the block throw exceptions and verify cleanup still runs.

### 14.1. Cases Worth Having

| Test case | Question |
| --- | --- |
| Normal path | Is the resource closed after finishing use? |
| Early `return` | Is an opened resource abandoned? |
| Exception in body | Does cleanup occur? |
| Two aliases | Does closing through one alias change the shared resource's state? |
| Borrowed parameter | Does the function accidentally close the caller's resource? |
| Factory returning resource | Does the caller receive and properly close the resource? |
| Wrapper | Does closing the wrapper close the underlying resource per contract? |
| Use after close | Are any operations performed on a CLOSED resource? |
| Concurrent closing | Is the resource closed while another task is still using it? |

Combining tests with static analysis helps uncover branches tests haven't hit, while tests can confirm certain warnings with real runtime behavior.

## 15. Using IDEs, Builds, and CI to Check Ownership

Resource lifecycle analysis may appear under various names such as *resource leak*, *unclosed stream*, *unsatisfied obligation*, *use after close*, or *double close*. Rule names, detection capabilities, and soundness levels vary by tool and version.

### 15.1. IDE and Review

When seeing a warning:

1. Locate the resource **acquire** site, e.g., `newInputStream`, `getConnection`, `open`.
2. Determine the owner from the **API contract**, not from variable names.
3. Trace **every path** after acquire: normal, `return`, exception, callback.
4. Verify whether `close` genuinely applies to the **same object** via aliasing/points-to.
5. Check whether ownership **transfers** through `return`, fields, wrappers, or other calls.
6. When fixing, prefer clarifying responsibility and using `try-with-resources` where appropriate; do not automatically wrap every borrowed resource in a closing `try`.
7. If confirming a false positive, record the basis and suppress only in a narrow scope.

### 15.2. Build and CI in Java

Source analyzers may rely on AST/CFG; bytecode analyzers like SpotBugs require `.class` files after compilation. Some resource rules may rely on interprocedural analysis and library models, yet do not assume every analyzer understands ownership transfer or wrappers identically.

Example Maven command:

```bash
mvn -B clean verify
```

This runs plugins/goals configured in the lifecycle; it **does not automatically enable** every resource rule or alias analysis capability. Appropriate analyzers, versions/configurations, and check thresholds must be declared in `pom.xml` or the pipeline, and similarly for Gradle.

A helpful CI report should provide:

- Rule ID, tool version, and acquire/close locations.
- CFG/call path where the resource may be abandoned or misused.
- Contracted ownership obligation kind: owned, borrowed, transferred, or unknown.
- Whether library models, points-to, or exceptional paths are missing.
- Post-investigation classification: real bug, justified false positive, or inconclusive.

**No warnings** means only that the tool reported no issues within the executed rules and models; it is not proof that the entire application has no resource leaks.

## 16. Practice Exercises

### Exercise 1 — Two Names, One Resource

```java
InputStream x = Files.newInputStream(path);
InputStream y = x;
y.close();
```

**Question:** How many stream objects are opened? Do `x` and `y` must-alias? Must `x.close()` also be called?

**Suggested answer:** One stream object is opened. `x` and `y` point to the same stream at the point considered. If `close` through `y` completed per contract, a second call is unnecessary merely because reference `x` still exists; repeated close behavior depends on the specific API.

### Exercise 2 — Choosing One of Two Streams

```java
InputStream a = Files.newInputStream(pathA);
InputStream b = Files.newInputStream(pathB);
InputStream selected = flag ? a : b;
selected.close();
```

**Question:** Does the last statement close both resources? If the method owns both `a` and `b`, what responsibility remains?

**Suggested answer:** A single execution closes only the selected stream; the remaining stream stays open unless cleaned up elsewhere. If the method owns both, it must ensure both are closed on every path, e.g., using two resources in `try-with-resources`.

### Exercise 3 — Borrowed or Transferred?

```java
static void inspect(InputStream stream) throws IOException {
    System.out.println(stream.read());
}
```

**Question:** If the contract states `stream` is borrowed, should the method call `close` itself? Who is responsible?

**Suggested answer:** It should not close under a borrowed contract; the caller/owner is responsible for lifecycle management. The method may read and advance the stream position, so that effect should also be documented if important.

### Exercise 4 — Exception Path

```java
InputStream in = Files.newInputStream(path);
int value = in.read();
in.close();
return value;
```

**Question:** Is there a path causing a leak? Propose a fix.

**Suggested answer:** If `read()` throws `IOException`, `close()` does not run. Use:

```java
try (InputStream in = Files.newInputStream(path)) {
    return in.read();
}
```

### Exercise 5 — Does the Wrapper Have the Right to Close?

A method receives a borrowed `InputStream`, creates a `BufferedInputStream` wrapping the stream, and closes the wrapper before returning.

**Question:** Can the caller still use the stream? Why should the contract be checked?

**Suggested answer:** `BufferedInputStream.close()` closes the underlying stream per the standard contract, so the caller cannot assume it can keep reading the stream as if still open. Redesign the API or select a wrapper supporting a leave-open policy if available; do not wrap a borrowed stream and close the wrapper if that violates ownership.

### Exercise 6 — Classifying a False Positive

```java
static InputStream open(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

The analyzer reports "resource leak at return."

**Question:** Can we immediately conclude this is a leak? What must be checked?

**Suggested answer:** Not yet. If the API transfers ownership to the caller and the caller closes the stream, the factory does not lose the resource. Check the contract and where the caller receives and closes it. If nobody closes it, the leak may exist outside the factory.

### Exercise 7 — Use-After-Close by Branch

```java
InputStream stream = Files.newInputStream(path);
if (cancel) {
    stream.close();
}
int result = stream.read();
```

**Question:** Should the analyzer warn definite or possible use-after-close? What other risk exists?

**Suggested answer:** If both branches are feasible, the risk is **possible use-after-close** when `cancel == true`; when `cancel == false`, the stream can stay open and is unclosed in the current snippet. Restructure the lifecycle, e.g., place reading inside `try-with-resources` and handle the cancel branch per contract.

### Exercise 8 — Aliasing Through a Field

```java
final class Service {
    private InputStream current;

    void set(InputStream stream) {
        current = stream;
    }
}
```

**Question:** Is seeing `current = stream` enough to tell who closes it? Which API questions must be answered?

**Suggested answer:** Insufficient. One must know whether `set` takes ownership or keeps only a borrowed alias, which close method exists, whether replacing `current` must close the old resource, and whether the caller may continue using/closing the stream. Ownership ambiguity easily causes leaks or premature closing.

## 17. Points to Remember

1. **GC reclaims memory, without guaranteeing prompt release of all resources.** APIs like files, sockets, and database connections usually require explicit lifecycle management.
2. **Ownership is contractual closing responsibility**, not automatically attached to each variable name. Distinguish owner, borrower, and ownership transfer.
3. **Aliasing** means multiple references can point to the same object. `close` via one alias changes the state of the **shared object**, not just the variable executing the call.
4. **Must-alias** means definitely the same object; **may-alias** means possibly the same object. Points-to analysis typically uses sets of abstract allocation sites to approximate this relationship.
5. **Try-with-resources** closes resources upon block exit or exceptions; do not use it to unilaterally close resources that an API only borrowed.
6. **Wrappers, fields, returns, and threads** can move closing responsibility beyond the resource creation scope. Escape is neither automatically a leak nor automatically safe.
7. **Exception paths and control-flow branches** decide leaks and use-after-close. One cannot merely count `close` statements; CFG, typestate, and alias/ownership facts are required.
8. **Imprecise aliasing** can produce false positives or false negatives. Library models, virtual dispatch, reflection, concurrency, and analysis limits are major sources of uncertainty.
9. **Conclusions must have clear scope and contracts:** which object, which owner, which path, which model. "No leak seen" is not proof that the entire system is leak-free.

An effective practice is following the chain **acquire → identify owner → track aliases/escape → use → close or transfer → check all exit paths**. Once each step is established, you can read Java static analysis warnings with solid grounding and design APIs with clear lifecycle responsibilities, rather than merely inserting `close()` wherever a tool flags an error.
