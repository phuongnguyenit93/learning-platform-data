# Patterns Requiring Data or State Tracking Across Multiple Statements

A Java bug may appear on **one line**, yet its root cause lies **many lines earlier**. For example, `input.trim()` throws a `NullPointerException` only if the data reaching `input` can be `null`; a call to `executeQuery(sql)` is only a SQL injection concern if untrusted data has been concatenated into the SQL statement; and an unclosed stream at the end of a method should be reported as a leak only if the method **owns** that stream.

These bug patterns cannot be reliably identified by searching for a single keyword or syntactic construct. The analyzer must **track the creation, propagation, modification, and termination of data or state across multiple statements, multiple branches, and sometimes multiple methods**.

This lesson belongs to the **Rules and Bug Patterns** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. Its focus is how static analysis rules use **control-flow graphs (CFGs), data-flow analysis, abstract interpretation, points-to/alias analysis, and call graphs** to identify bug patterns in Java source code or bytecode; it also explains why a warning can be a false positive and how to integrate results into the IDE, build, and CI.

## Learning Objectives

After this lesson, you can:

1. Distinguish **syntax-local rules** from **rules requiring data or state tracking across multiple statements**.
2. Read and construct an **analysis trace** from the point where data or state is created to the bug location (*source → propagation → sink* or *acquire → use → release*).
3. Manually compute **nullness, taint, resource, lock**, and array-index states along true/false/exception edges.
4. Understand the components of a rule: **fact initialization, transfer, guard, join, kill, sink, and violation reporting condition**.
5. Recognize the impact of **aliasing, field writes, method calls, loops, infeasible branches, and analysis limits**.
6. Classify true warnings, false positives, false negatives, or **insufficient information**; know which evidence to check in the IDE, build, and CI.

## 1. Why Inspecting a Single Statement Is Not Enough

Consider two code snippets:

```java
static int directFailure() {
    String text = null;
    return text.length();
}

static int guarded(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

Both contain the call `text.length()`. If a rule only checks that the receiver has **type `String` and is dereferenced**, it cannot tell them apart:

- In `directFailure`, the local variable `text` has been assigned `null`, so `text.length()` **definitely throws a `NullPointerException`** if control reaches the statement.
- In `guarded`, every path reaching `text.length()` has passed through the `text != null` edge, so that dereference **does not throw an NPE due to `text` being null**.

The difference lies in the **state flow** preceding the final statement, not in the syntax of `length()`.

### 1.1. Two Common Categories of Rules

| Rule category | Examples | Required evidence |
|---|---|---|
| **Local syntactic patterns** | Disallow `System.out.println` in production code by convention; variable names not following standards | AST, symbol, syntactic location, possibly with small local context |
| **Data-flow patterns** | Potential null dereference; untrusted input reaching a sink | Fact source, assignments, conditions, calls, paths |
| **Resource-state patterns** | Stream opened but not closed on an exit path | Resource creation, ownership, close, return, throw, exception |
| **Protocol-state patterns** (*typestate*) | Reading after close, using a transaction in an invalid state | Object state and operation ordering |
| **Multi-variable patterns** | `index` may exceed `array.length`; `x < y` contradicts a precondition | Relationships among values, guards, and operations |
| **Interprocedural patterns** | Input passed through wrappers/utilities to a dangerous sink | Call graph, summaries, alias/heap, data through parameters and return values |

A rule may combine multiple categories. For instance, "SQL injection" requires **taint propagation**, knowing **how the SQL is constructed**, and understanding **sink APIs**; a regex looking for `executeQuery` is not enough to identify the vulnerability.

### 1.2. Bugs Typically Involve Three Stages

1. **Creating the fault condition:** a null value appears; untrusted input is read; a resource is opened; a lock is acquired.
2. **Propagating or modifying the condition:** variable assignment, field write, branch merge, parameter passing, returning a result, calling a sanitizer, closing a resource.
3. **Contract-violating use:** dereference, SQL sink, exiting a method while still owning an unclosed resource, mismatched unlock, or using a closed resource.

Condition 3 justifies a warning only if steps 1–2 show a **feasible execution path** reaching it with the hazardous state still uneliminated.

## 2. Foundational Model: Program Points, States, and Transfers

Analysis across multiple statements requires storing **abstract state** at program points (*program points*), typically at the entry/exit of basic blocks or before/after instructions.

For example, for nullness:

```text
NULL         : definitely null
NON_NULL     : definitely non-null
MAYBE_NULL   : both possibilities are still retained
⊥            : no feasible state at this point
```

For each statement, the analyzer applies an **abstract transfer function** `F#`:

\[
OUT[B]=F_B^\#(IN[B]).
\]

When multiple control paths reach a block, incoming states are merged using a `join` operator appropriate to the domain:

\[
IN[B]=\bigsqcup_{P\in pred(B)}
        \operatorname{edgeAssume}^\#(OUT[P], P\to B).
\]

Where:

- `IN[B]`: state at the entry of block `B`.
- `OUT[B]`: state after applying the statements of the block.
- `edgeAssume#`: refines state according to the true/false edge condition or exception condition.
- `⊔` (*join*): combines possibilities arriving from predecessors.

### 2.1. A Simple Nullness Trace

```java
static int readLength(String raw, boolean useFallback) {
    String candidate = raw;

    if (useFallback) {
        candidate = "default";
    }

    return candidate.length();
}
```

Suppose `raw` may be null and `useFallback` is unknown:

| Point | Fact of `candidate` | Reason |
|---|---|---|
| After `candidate = raw` | `MAYBE_NULL` | `raw` may be null |
| Branch `useFallback == true` | `NON_NULL` | String literal assignment |
| Branch `useFallback == false` | `MAYBE_NULL` | Does not modify `candidate` |
| Merge point | `MAYBE_NULL` | `join(NON_NULL, MAYBE_NULL)` |
| `candidate.length()` | Possible NPE | Path exists with `useFallback=false`, `raw=null` |

In this example there is a real NPE-triggering input: `readLength(null, false)`. If the logic is changed to always normalize `null` before calling `length()`, the analyzer must update the state so it does not retain a fault possibility that has been eliminated.

**Important:** if the domain uses an over-approximation (*over-approximation*), `MAYBE_NULL` describes the **possibility** of null, which by itself does not prove that a real runtime path triggers a bug. To determine a false positive, one must check whether the path inferred by the tool is feasible.

## 3. Tracing Across the CFG: One Line Can Be Safe on One Branch and Hazardous on Another

Consider the following snippet:

```java
static int example(String input, int mode) {
    String selected = input;

    if (mode == 1) {
        selected = "safe";
    }

    if (selected == null) {
        return 0;
    }

    return selected.length();
}
```

Simplified CFG:

```text
           [selected = input]
                   |
              [mode == 1?]
               /       \
             true      false
              |          |
   [selected = "safe"]    |
              \          /
               [join J1]
                   |
           [selected == null?]
             /          \
           true         false
            |             |
        [return 0]  [selected.length()]
```

At `J1`, `selected` may be null. However, the false edge of `selected == null` eliminates null: at `length()`, `selected` is **definitely non-null** (the local variable is not reassigned between the guard and the read).

If a tool merely merges states at `J1` without **applying the guard on the subsequent edge**, it may report a false positive. If the tool applies the guard, yet an unusual call or a field could change between the check and the use, the conclusion differs.

### 3.1. The "Kill Fact" Rule When a Variable Is Modified

A fact does not always remain valid forever:

```java
static int changedAfterCheck(String value, String replacement) {
    if (value == null) {
        return 0;
    }

    value = replacement;
    return value.length(); // Possible NPE if replacement == null.
}
```

After the guard, `value` is temporarily `NON_NULL`. However, `value = replacement` **kills the old fact** and sets the nullness of `value` to that of `replacement`. An analyzer that does not update state upon assignment will get this wrong.

An accurate detection pattern must track **reaching definitions** (*reaching definition*) or value versions in SSA, rather than assuming every variable bearing the same name always holds the same value.

## 4. Pattern 1 — Null Dereference Must Be Inferred from Paths

Nullness analysis typically tracks the following operations:

- Fact generation: `x = null`, `new Object()`, returns from APIs with nullable/non-null contracts.
- Propagation: `y = x`, caller → callee parameters, callee → caller returns.
- Refinement: `x == null`, `x != null`, `Objects.requireNonNull(x)` when the call completes normally.
- Kill: reassigning `x` or updating an object/field on which the fact depends.
- Sink: `x.method()`, `x.field`, array access, unboxing, instance access through null.

### 4.1. Local Receiver After a Guard

```java
static int safe(String s) {
    if (s == null) {
        return 0;
    }
    return s.length();
}
```

No statement modifies `s` between the guard and the dereference, so the receiver can be proven non-null. **The nullness of `s`** is a sufficient fact to rule out an NPE at `s.length()`.

### 4.2. Fields Can Change via Aliases or Other Threads

```java
final class Holder {
    String current;

    int lengthAfterCallback(Runnable callback) {
        if (current == null) {
            return 0;
        }
        callback.run();
        return current.length();
    }
}
```

`callback.run()` is an arbitrary call that may modify `current` through a reference to `Holder`, or another thread may modify the field if not properly synchronized. Thus, the fact `current != null` from the earlier read **does not automatically remain true** at the later read.

If you need to keep the reference stable within a method, a local snapshot can be used:

```java
int lengthWithSnapshot(Runnable callback) {
    String snapshot = current;
    if (snapshot == null) {
        return 0;
    }
    callback.run();
    return snapshot.length();
}
```

In this example, `snapshot` is a local reference that is not reassigned; modifying `current` does not make it null. However, if **the snapshot object is mutable**, its internal properties can still change via aliases. One must distinguish **the reference value** from **the object state**.

## 5. Pattern 2 — Taint Travels from Source to Sink Across Multiple Variables

Taint analysis tracks data from an **untrusted source** (*source*) to a **sensitive usage point** (*sink*), across assignments, string concatenations, fields, collections, and calls.

An illustrative trace with JDBC:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class AccountQueries {
    static int countByOwner(Connection connection, String userSuppliedOwner)
            throws SQLException {
        String owner = userSuppliedOwner;
        String sql = "SELECT id FROM accounts WHERE owner = '" + owner + "'";

        int count = 0;
        try (Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                count++;
            }
        }
        return count;
    }
}
```

Suppose `userSuppliedOwner` receives an untrusted value from an HTTP request or external source. Data flow:

```text
userSuppliedOwner  [TAINTED source]
        |
        v
owner = userSuppliedOwner
        |
        v
sql = SQL literal + owner + "'"
        |
        v
statement.executeQuery(sql)  [SQL execution sink]
```

If external data can alter the syntax of the SQL statement, this is a **SQL injection risk pattern**. A sound rule must understand that `executeQuery` receives a SQL string **constructed from external values**, rather than flagging every call to `executeQuery`.

### 5.1. Fixes That Alter the Data Path

Use parameterized queries for **values**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SafeAccountQueries {
    static int countByOwner(Connection connection, String userSuppliedOwner)
            throws SQLException {
        String sql = "SELECT id FROM accounts WHERE owner = ?";
        int count = 0;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, userSuppliedOwner);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    count++;
                }
            }
        }
        return count;
    }
}
```

The data still flows from the request into JDBC, but `setString` passes it as a **parameter value** instead of concatenating it as SQL syntax into the fixed query string. Static analyzers can recognize parameterized APIs as a distinct path from dynamic query concatenation.

**Limitation:** JDBC placeholders are normally for **values**; they cannot arbitrarily replace table names, column names, or entire SQL structures. If a program takes a table name directly from input, it needs selection from an **allowlist** or an appropriate fixed-query design.

### 5.2. Sanitizers Must Match the Sink

Not every function named `sanitize` should be assumed to clear taint. An HTML sanitizer may be inappropriate for handling SQL parameters or filesystem paths. One must model **source, propagation, sanitizer/validator, sink, and usage context**.

Taint analysis that tracks only a single `TAINTED` flag can produce false positives when the caller has in fact constrained the path to safe values. Conversely, an analyzer that ignores reflection, native calls, or field writes may miss real data flows, leading to false negatives.

## 6. Pattern 3 — Resource Leaks Require Lifecycle Tracking

Resource leak is a **typestate** pattern: the analyzer cares whether an object has been created, is still open, has been closed, or has had its ownership transferred.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourceExample {
    static int firstByte(Path path) throws IOException {
        InputStream in = Files.newInputStream(path);
        int first = in.read();  // If read() throws, close() does not run.
        in.close();
        return first;
    }
}
```

Suppose `Files.newInputStream` succeeds and returns a stream owned by this method. If `in.read()` throws `IOException`, control exits the method **before** `in.close()`, leaving a path that still retains a close obligation.

An analysis state may be:

```text
Before open:                UNACQUIRED
open() succeeds:            OPEN + OWNED_BY_CURRENT_METHOD
read() completes:           OPEN
close() completes:          CLOSED
read() throws IOException:  OPEN at exceptional exit
```

These states are an **illustrative model**, not a default Java enum. If `close()` itself throws an exception, proving that the resource has been released requires knowing the implementation's contract.

### 6.1. Fixing with try-with-resources

```java
static int safeFirstByte(Path path) throws IOException {
    try (InputStream in = Files.newInputStream(path)) {
        return in.read();
    }
}
```

`try-with-resources` guarantees that Java **calls `close()` when leaving the block** once the resource has been successfully created and declared in the header, even if `read()` throws an exception. It does not guarantee that `close()` on every resource type will never fail; closing exceptions may be handled according to suppressed exception rules.

### 6.2. Ownership Determines Whether a Leak Should Be Reported

```java
static InputStream openForCaller(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

Not calling `close()` before `return` **is not automatically a leak** if the API contract states that "the caller receives ownership and must close the stream." Conversely, if a caller receives an owned resource and discards the return value, that path carries a leak risk.

A rule must distinguish:

| Event | Impact on obligation |
|---|---|
| Resource successfully created and owned by current method | Creates obligation to close or transfer ownership |
| Calling `close()` on the exact object, completing per contract | May terminate the obligation |
| Returning resource to caller under an ownership-transfer contract | Transfers obligation to caller |
| Passing resource to an API that takes ownership per contract | Obligation moves to callee |
| Passing resource to an API that only borrows (*borrow*) | Obligation stays with owner |
| Exiting along an exceptional edge while resource is still owned/open | Potential violation of obligation |
| Setting reference to `null` without close/transfer | May lose the handle; does not close the object |

## 7. Pattern 4 — Using a Resource Out of Order (Typestate)

Not every bug is "failing to close." Some bug patterns require tracking **order of operations**:

```java
static int readAfterClose(InputStream in) throws IOException {
    in.close();
    return in.read(); // May violate contract after close.
}
```

Calling `read()` after `close()` may fail under the contract of many stream types; exact behavior depends on the implementation. For a well-defined typestate API, one can model a state machine:

```text
     [OPEN] --close() succeeds--> [CLOSED]
        |                            |
      read() OK                  read() invalid
        |
      [OPEN]
```

A rule must know which methods cause **state transitions**, which only **read state**, and which **require preconditions**. For example, a transaction may require `commit()` only while the transaction is active; a parser may require `next()` before `getCurrent()`. Not every API with similar names shares the same contract.

### 7.1. Double Close Is Not Always a Bug

```java
in.close();
in.close();
```

Some `Closeable` implementations allow repeated calls to `close()` harmlessly, whereas some resources or APIs have stricter rules. **Do not flag every double-close as a definite bug** without checking the specific class's contract.

Typestate states should be based on the **API-specific contract**, not merely method names like `open/close/read`.

## 8. Pattern 5 — Lock/Unlock Pairs Must Hold on Every Path

Locks are a form of synchronization state. A common pattern is holding a lock while an exit path fails to release it.

```java
import java.util.concurrent.locks.ReentrantLock;

final class LockExample {
    private final ReentrantLock lock = new ReentrantLock();

    void unsafe(boolean abort) {
        lock.lock();
        if (abort) {
            return;         // Lock is not released on this path.
        }
        update();
        lock.unlock();       // If update() throws, never reaches here.
    }

    void update() {
        // Illustrative business operation.
    }
}
```

On the `abort == true` path, `unsafe` returns while the thread still holds one lock acquisition. If `update()` throws an exception, the lock is likewise not released by this method. A static analyzer must track **acquire/release counts or ownership state**, along with `return`/`throw` paths.

### 8.1. Fixing with finally

```java
void safer(boolean abort) {
    lock.lock();
    try {
        if (abort) {
            return;
        }
        update();
    } finally {
        lock.unlock();
    }
}
```

If `lock.lock()` has returned normally, `finally` executes upon leaving `try` via normal completion, `return`, or exception. This pattern makes the release contract explicit.

**Note:** lock forms that can fail to acquire, such as `tryLock()` returning `false` or mechanisms that may throw before acquiring, must handle the **acquired state accurately**; `unlock()` must not be called if the thread does not own the lock. Additionally, `lock()`/`unlock()` calls on different objects do not form a valid pair. **Points-to/alias analysis** is needed to prove that the operations target the same lock.

## 9. Pattern 6 — Array Indices and Relationships Between Variables

Array bounds is a **multi-value** pattern: a valid index must satisfy `0 ≤ index < array.length`. Knowing only that `index` is non-negative is not enough.

```java
static int last(int[] values) {
    if (values == null || values.length == 0) {
        return -1;
    }

    int length = values.length;
    int index = length - 1;
    return values[index];
}
```

Path proof:

1. After the guard, `values != null` and `values.length > 0`.
2. `length` is the length of the **exact same array** being used, and no statement reassigns `values`.
3. `index = length - 1`, so `0 ≤ index < length`.
4. Accessing `values[index]` does not throw `ArrayIndexOutOfBoundsException` due to `index` in this code.

An analyzer that stores two independent intervals for `length` and `index` may fail to preserve the **relationship `index = length - 1`**, leading to a false positive at the access. Relational domains, SSA/symbolic reasoning, or specialized bounds rules can help.

### 9.1. Check and Use Must Reference the Same Source

```java
static int riskyArray(java.util.function.Supplier<int[]> supplier) {
    int[] checked = supplier.get();

    if (checked == null || checked.length == 0) {
        return -1;
    }

    int[] used = supplier.get();
    return used[checked.length - 1];
}
```

The second call to `supplier.get()` may return null or a different array with a smaller length. The guard on `checked` **does not protect** `used`. A rule that only looks structurally for "there was an array check earlier" without tracking the **identity of the data used** will miss the bug.

## 10. Pattern 7 — Ignored Validation or Authorization

A check may be called yet its **result does not affect** control flow:

```java
final class DocumentAccess {
    static boolean canRead(String role) {
        return "READER".equals(role) || "ADMIN".equals(role);
    }

    static void unsafe(String role) {
        canRead(role);
        showDocument();
    }

    static void safer(String role) {
        if (!canRead(role)) {
            throw new SecurityException("Forbidden");
        }
        showDocument();
    }

    static void showDocument() {
        // Illustrative sensitive operation.
    }
}
```

In `unsafe`, even if `canRead(role)` returns `false`, `showDocument()` is still called provided the check completes normally. An **ignored return value** rule can detect misuse of the result; an **authorization data-flow** rule can check whether a corresponding guard dominates (*dominate*) paths to the sensitive action.

### 10.1. "Using the Result" Is Not Necessarily Correct

```java
boolean result = DocumentAccess.canRead(role);
System.out.println(result);
DocumentAccess.showDocument();
```

Here the caller reads the boolean, so a rule banning only **ignored returns** may stay silent. Yet the check value **does not gate** the sensitive sink. To verify an authorization contract, the rule must see that all paths reaching `showDocument()` satisfy the permission condition, not merely that the boolean was stored or logged.

Similarly, `validate(userInput); use(userInput);` is not automatically safe just because `validate` is called. One must know whether that API **throws on invalid input**, **returns a boolean**, **returns a normalized copy**, or **mutates the object in place**. Different contracts require different transfer functions.

## 11. Aliasing and Field Mutation Complicate the Analysis Trace

Two different references can point to **the same object**. Tracking state by **variable name** without heap modeling loses precision.

```java
final class Cell {
    String value;
}

static void change(Cell arg) {
    arg.value = null;
}

static int unsafe(Cell first) {
    Cell second = first;

    if (first.value == null) {
        return 0;
    }

    change(second);
    return first.value.length();
}
```

In an execution where `first` is non-null and `first.value` is initially non-null:

1. `second = first` causes both locals to point to the same `Cell`.
2. The guard proves field `value` is non-null at the check point.
3. `change(second)` writes `arg.value = null` on that very object.
4. The subsequent read of `first.value` is null; `length()` throws NPE.

**Note:** if `first == null`, reading `first.value` in the guard already throws NPE before entering the branch; that is a separate error path. To specifically exercise the path above, pass a non-null `Cell` whose `value` field is initially non-null.

### 11.1. Must-Alias, May-Alias, and Strong/Weak Updates

A points-to analyzer can distinguish:

- **Must-alias:** definitely the same object at the current program point; a field write on the object can perform a strong update (*strong update*) if the abstraction uniquely identifies the heap location.
- **May-alias:** possibly the same object on some paths; a write may require a **weak update** across multiple abstract objects, preserving both old and new values.
- **No alias:** evidence that the objects are distinct; a write through this reference does not alter the other object's fields.

Intersecting points-to sets **do not prove** there exists a runtime path where two variables definitely alias. Moreover, an allocation-site summary may represent **multiple concrete objects**, so a singleton abstract target is not by itself enough for must-alias or strong updates.

A rule may report a false positive when it retains the possibility that `first.value` was overwritten even though aliasing is infeasible in practice; or a false negative if it ignores the effect of `change(second)`.

### 11.2. Java Parameters Are Passed by Value

Reassigning a callee's reference parameter does not reassign the caller's local variable:

```java
static void rebind(Cell arg) {
    arg = new Cell();
    arg.value = "new";
}
```

`rebind(first)` does not change the caller's `first` reference. Unlike `arg.value = "new"` on the shared object, `arg = new Cell()` only changes the **local parameter variable**. Interprocedural analysis must distinguish **heap mutation** from **reference rebinding**.

## 12. Across Multiple Methods: Call Graphs and Method Summaries

In real programs, the data source and the bug site may be separated by several methods:

```java
final class Pipeline {
    static String fetch(String input) {
        return input;
    }

    static String transform(String value) {
        return fetch(value);
    }

    static int consume(String value) {
        return value.length();
    }

    static int run(String requestValue) {
        String intermediate = transform(requestValue);
        return consume(intermediate);
    }
}
```

If `requestValue` can be null, there is an NPE path at `consume`. The corresponding call graph is:

```text
Pipeline.run
   ├──> Pipeline.transform
   │       └──> Pipeline.fetch
   └──> Pipeline.consume
               └──> String.length
```

To propagate the `MAYBE_NULL` fact to the sink, the analyzer must know:

1. From `run`, parameter `requestValue` is passed into the call to `transform`.
2. `transform` calls `fetch`, and both return the input reference on normal paths.
3. The return value is assigned to `intermediate`.
4. `consume` dereferences parameter `value`.

### 12.1. Method Summaries

Rather than re-analyzing the entire callee at every call site, an analyzer can use a **summary**:

```text
fetch(input):
    normal_return.reference = input.reference

transform(value):
    normal_return.reference = value.reference

consume(value):
    requires: value != null to avoid NPE at length()
    normal_return: length >= 0 (if completes normally)
```

Summaries should separate **normal paths** and **exceptional paths** when needed. For mutable objects, a summary can describe which fields are written, which resources are closed, and which tainted data is preserved or transformed.

### 12.2. Dynamic Dispatch Expands the Target Set

If a caller has `processor.process(input)` with an interface-typed receiver, the call may execute multiple implementations. The analyzer must consider feasible callees according to **CHA/RTA/points-to/call graph** and combine their effects.

One implementation may return null while another never returns null. Without proving which implementation the receiver holds, post-call state generally must retain `MAYBE_NULL`. Mixing callees that are **infeasible at the call site** can produce false positives. Conversely, missing an implementation due to incomplete classpath, callbacks, or reflection can cause false negatives.

## 13. Loops and Fixed Points: State Remaining After Multiple Iterations

It is not always possible to enumerate every loop iteration. Analyzers typically compute a stable state (*fixed point* or *post-fixpoint* under a widening policy).

```java
static int countToLimit() {
    int i = 0;
    while (i < 3) {
        i++;
    }
    return i;
}
```

At the loop head, `i` takes values `0,1,2,3`. An interval state can converge to `[0,3]` when transfer is sufficiently precise. Early widening may yield a broad interval like `[0,+∞]` in the mathematical integer domain, then filter at the exit edge to retain `[3,+∞]`. The result still **covers the real value `3`** while including spurious values.

For bug-reporting rules:

- **Convergence** means the analysis state has stabilized under the algorithm; it does not mean every abstract possibility occurs at runtime.
- **Widening** can ensure quick termination but discards bounding conditions.
- **Narrowing** or relational domains can improve precision but do not guarantee perfection.

If a resource-leak rule needs to know whether a resource is opened and closed inside a loop, it must track **state-transition order** and distinguish separate allocations; merging all objects from the same allocation site can cause false warnings.

## 14. Distinguishing May, Must, and Feasible Execution Paths

A static rule can produce several kinds of conclusions:

| Conclusion type | Meaning | Example |
|---|---|---|
| **May be null** | Abstract value still permits null | May emit a dereference warning |
| **Must be null** | All modeled feasible states are null | Can prove dereference will throw if the statement executes |
| **May reach sink** | Data can flow to sink along a path retained by the analyzer | Requires verifying real path and sink contract |
| **Must be closed** | Resource is validly closed/ownership-transferred on all considered exit paths | Can rule out leak under the contract |
| **May remain open** | At least one abstract possibility remains open at exit | Could be a real leak or a spurious path due to approximation |

For **sound over-approximating analysis** (within the supported model), proving that the hazardous state **is absent** from the over-approximation is evidence ruling out that class of bug. Conversely, if a hazardous state **appears in the over-approximation**, it is only a **possibility under the model**; a real path may exist or it may be an approximation artifact.

A warning should be evaluated at the **exact program point**, under **exact guard conditions**, with the **right variable/object and exception paths**. One should not conclude a bug merely because a source and a sink appear in the same method.

## 15. Designing a Multi-Statement Tracking Rule

A good rule specification must state clearly **what creates the hazardous state**, **which statements change the state**, and **when to report**.

### 15.1. Rule Design Table

| Component | Nullness | Taint | Resource ownership |
|---|---|---|---|
| **Domain** | `NULL/NON_NULL/MAYBE_NULL` | `TAINTED/UNTAINTED/UNKNOWN` per policy | `OPEN/CLOSED/TRANSFERRED/UNKNOWN` |
| **Source** | `x=null`, nullable return | External input, untrusted data | `open()` creates resource |
| **Propagation** | `y=x`, parameters/return | Assignments, string concatenation, fields, calls | Reference aliases, ownership transfer |
| **Guard/refinement** | `x != null`, `requireNonNull` | Contract-valid validator/sanitizer | Checking acquire/ownership conditions |
| **State change** | Reassigning `x`, field write | Sanitize, overwrite, join | `close()`, transfer, re-open |
| **Sink/violation** | Dereference when possibly null | Tainted data at sensitive sink | Exit while still owned/open; use after close |
| **Common false positives** | Missing path-sensitive guard | Spurious call edges, unmodeled sanitizer | Missing alias/ownership/exception summary |

These domains are **illustrative** descriptions only. In taint analysis, `UNTAINTED` may have a meaning defined relative to a **specific source/sink and policy**; there is no single "cleaned" flag that safely applies to every context.

### 15.2. Pseudocode for a Nullness Rule

```text
Initialize method-entry state from parameter contracts.

Traverse CFG via worklist:
    On "x = null"          -> state[x] = NULL
    On "x = new T()"       -> state[x] = NON_NULL if allocation completes
    On "x = y"             -> state[x] = state[y]
    On "x = call(...)"     -> apply return/exception summary
    True edge of x != null -> assume x = NON_NULL
    False edge of x != null-> assume x = NULL
    At join                -> merge states per nullness domain
    On dereference of x    -> if MAYBE_NULL/NULL remains, consider warning

After each transfer:
    Handle exceptional edges and relevant field/heap side effects.

Iterate until the analysis solution stabilizes per the algorithm.
```

It is **not enough** to track variable names in a global table: one must distinguish same-named symbols across scopes, versions before/after assignment, and same-named fields on different objects.

### 15.3. Justifying with a Data-Flow Trace

A high-quality warning should carry an explanatory trace:

```text
Source      RequestHandler.java: userInput receives external data
Propagation Helper.java:        temp = userInput
Propagation QueryBuilder.java:  sql = prefix + temp
Sink        Database.java:      statement.executeQuery(sql)

Path conditions:
    authPassed == true
    useRawQuery == true

Unresolved assumptions:
    QueryBuilder.sanitize() lacks a verified summary
```

This is an **illustrative trace**, not the output of a specific tool. A trace is useful because the reviewer can check:

- Is the source truly untrusted?
- Does the value remain the same across assignments and calls?
- Do guards render the path to the sink **infeasible**?
- Is there a contract-compliant sanitizer?
- Are there ignored exception edges or callbacks?

## 16. Analysis Sensitivity and Reasons False Positives Occur

A rule must balance **precision**, **coverage**, and **cost**. Key axes:

| Sensitivity axis | What information is preserved? | If missing, may cause |
|---|---|---|
| **Flow-sensitive** | Statement order and pre/post-statement state | Retaining stale facts after reassignment |
| **Path-sensitive** | Conditions of different branches | Reporting hazards on infeasible branches |
| **Context-sensitive** | Distinguishing calls to the same callee from different callers | Mixing safe and unsafe inputs |
| **Object-/field-sensitive** | Separating states across distinct objects/fields | Propagating taint or close to unrelated objects |
| **Relational** | Constraints like `index < length`, `x == y` | Inability to prove multi-variable conditions |
| **Exception-sensitive** | Normal/throw/catch/finally paths | Missing unreleased leaks/locks on exceptions |

Example:

```java
static int impossibleBranch(int n) {
    int x = n;
    int y = x;
    if (x != y) {
        throw new IllegalStateException("unreachable");
    }
    return x;
}
```

If the analyzer stores only independent intervals for `x` and `y` without preserving the relation `x == y`, it may fail to rule out the throwing branch. That is a **potential false positive from low precision**, even after the analysis has converged.

### 16.1. No Warnings Still Does Not Guarantee Safety

An analyzer may report no issues because:

- The rule is disabled or does not support the sink/API type in use.
- The file, module, class, or source set is outside scope.
- Analysis timed out, failed to parse, lacked classpath, or produced an incomplete report.
- Reflection, dynamic dispatch, aliasing, native code, or callbacks are unmodeled.
- Certain libraries have overly optimistic summaries.
- The rule uses under-approximation to report only strongly evidenced cases and accepts misses.

Therefore, **0 findings differs from a complete check**, and even a completed scan does not prove a program free of all bug classes.

## 17. From Source Code to Bytecode: Data Traces Do Not Disappear

Java analysis tools may operate on AST, JVM bytecode, or normalized IR. Representations differ, yet they must preserve **value definitions, use sites, and relevant control paths**.

| Representation | What does the tool observe? | Precision requirements |
|---|---|---|
| **AST + semantic model** | `if`, `try`, assignments, call expressions, symbols | Evaluation order, names/scopes, annotations, and types |
| **JVM bytecode** | `aload/astore`, `getfield/putfield`, `invoke*`, `if*`, `athrow`, exception table | Operand stack, local slots, dispatch, exceptions, and unboxing |
| **CFG** | Basic blocks and true/false/normal/exception edges | Distinguishing paths to sinks |
| **SSA/IR** | Def–use, variable versions, `phi`, memory load/store | Not confusing old and new values, preserving heap aliases |
| **Interprocedural summary** | Parameters, returns, side effects, call edges | Propagating facts across callees in the right context |

Java example:

```java
static int length(String original, String replacement) {
    String x = original;
    x = replacement;
    return x.length();
}
```

Using SSA, the two assignments can be represented by two values, e.g., `x1=original`, `x2=replacement`. The `length` call reads `x2`; the nullness fact of `x1` **is no longer directly relevant**. In bytecode, the compiler may reuse a local slot, so the analyzer must maintain **state by program point and time**, rather than assuming a slot holds one fixed value throughout.

### 17.1. Side Effects and Evaluation Order

```java
static int safeAtThatTime(String value) {
    return value != null ? value.length() : 0;
}
```

The branch calling `length()` executes only when `value != null`; a nullness rule must preserve the corresponding condition. However, if the same statement contains calls with side effects, the analyzer must follow **Java evaluation order** and update heap state before the next use.

An instance call can throw `NullPointerException` right upon receiver use; integer division can throw `ArithmeticException`; and `try-with-resources` introduces resource-closing edges on both normal and exceptional paths. Omitting these edges leaves the trace missing state.

## 18. Reading Real Warnings in the IDE, Build, and CI

A multi-statement tracking warning should be investigated methodically, not just by staring at the final red squiggle.

1. **Identify the rule and sink:** is the reported bug nullness, taint, resource, lock, or bounds? What property does the rule require?
2. **Find the fact source:** where does `null` originate, where does input come from, where is the resource opened, where is the lock acquired?
3. **Read the trace in order:** which assignments propagate the fact, which methods mutate the heap, which branches refine state?
4. **Verify execution feasibility:** can the conditions from source to sink hold simultaneously? Does a `return`/`throw` branch block the path?
5. **Check aliases and call graph:** do references point to the same object, which callees can actually run, are summaries complete?
6. **Confirm Java semantics:** overflow, NaN, unboxing, short-circuiting, exceptions, and the Java Memory Model if concurrency is involved.
7. **Distinguish may/must conclusions:** is there a real hazardous path or merely a possibility retained by a wide abstraction?
8. **Check build data:** do IDE and CI use the same JDK, classpath, source sets, bytecode, annotations, and rule version?
9. **Check completeness:** did the task actually run, were there timeouts/skips/internal errors, does the report match the required commit and scope?
10. **Take action:** fix logic when the bug is feasible; improve contracts, summaries, or configuration when information is missing; suppress only with a documented reason.

### 18.1. Illustrative Triage Table

| Warning | Real-bug signal | Possible false-positive cause | How to check |
|---|---|---|---|
| Possible NPE | Receiver has a path to sink with null value | Missed guard, lost context, confusing local with field | Inspect CFG and nearest reaching definition |
| SQL injection | Untrusted input concatenated into SQL statement | Misidentifying parameterized API or unmodeled validator | Inspect query construction and sink |
| Resource leak | Owned resource still open on exit path | Tool unaware of ownership transfer or close via alias | Inspect `try-with-resources` and summaries |
| Lock not released | Successful acquire then `return/throw` before unlock | Rule confuses branches or misses close protocol | Track same lock object and `finally` |
| Array out of bounds | Index has path with out-of-bounds value | Domain fails to preserve `index=length-1` | Verify guard and variable relationships |
| Unchecked validation | Check result does not block sensitive operation | Rule unaware validator throws on failure | Read contract and paths to sink |

### 18.2. Tests Do Not Replace Proving All Paths

A unit test helps reproduce a specific bug, for example:

```java
// Testing reasoning example, no test framework needed:
readLength(null, false); // Can reproduce NPE.
readLength(null, true);  // Returns the length of "default".
```

Yet a single passing run of `readLength("abc", true)` does not prove the method safe for **all** inputs. Static analysis can retain many untested paths, though it can also introduce spurious paths. Conclusions should rest on **contracts, feasibility conditions, and models**.

## 19. Self-Check Exercises

### Exercise 1 — Tracking Nullness

```java
static int evaluate(String a, String b) {
    if (a == null) {
        return 0;
    }
    a = b;
    return a.length();
}
```

What fact is obtained after the guard? Which statement invalidates that fact? For what input does an NPE actually occur?

### Exercise 2 — Taint Analysis

```java
static String buildQuery(String external) {
    String copied = external;
    return "SELECT * FROM users WHERE name = '" + copied + "'";
}
```

If a caller passes this string into `Statement.executeQuery`, identify the source, propagation, sink, and fix direction so external input is not concatenated into SQL syntax.

### Exercise 3 — Resource on an Exceptional Path

```java
static int read(Path path) throws IOException {
    InputStream in = Files.newInputStream(path);
    int value = in.read();
    in.close();
    return value;
}
```

Which path leaves the owned resource open? Write an appropriate fix. Assume `java.nio.file.*` and `java.io.*` imports are available.

### Exercise 4 — Acquire/Release Pair

```java
lock.lock();
if (cancelled) {
    return;
}
lock.unlock();
```

Assuming `lock` is a `ReentrantLock` and `lock.lock()` completed normally, why is `cancelled=true` a bug path? How does `finally` help?

### Exercise 5 — References to the Same Object

```java
Cell a = new Cell();
a.value = "ok";
Cell b = a;
change(b);
int n = a.value.length();
```

Suppose `change(Cell arg)` sets `arg.value = null`. Why might an analyzer that tracks only local variable `a` without modeling the heap miss the NPE?

### Exercise 6 — Bounds and Relationships

Given `length = array.length`, `length > 0`, `index = length - 1`, and `array` is not reassigned. Can `array[index]` be proven valid? Why might two independent intervals be insufficient?

### Exercise 7 — May and Must

An analyzer reports `resource MAY_OPEN_AT_EXIT`. Does that prove the resource definitely leaks on every run? What condition is required to prove `MUST_CLOSED_AT_EXIT`?

### Exercise 8 — Infeasible Branch

```java
static int onlyPositive(int x) {
    if (x <= 0) {
        return 0;
    }
    if (x < 0) {
        throw new IllegalStateException();
    }
    return x;
}
```

Is the edge to `throw` feasible? If a tool still emits a warning there, what information might it have lost?

### Exercise 9 — Interprocedural

```java
static String echo(String s) { return s; }
static int consume(String s) { return s.length(); }
static int run(String input) { return consume(echo(input)); }
```

Which facts must method summaries store to report a possible NPE in `consume` when `input` can be null?

### Exercise 10 — Classifying Scan Results

A report states **0 findings**, but the taint rule timed out on two classes and the `gateway` source set was unexpectedly skipped. Can one conclude that source-to-sink flows across the entire project are safe? What is the proper gate status?

### Suggested Answers

- **Exercise 1:** After the `a != null` branch, `a` is `NON_NULL`. `a = b` replaces `a`'s value and nullness with `b`'s. Input `a="x"`, `b=null` reaches `length()` with null and triggers NPE.
- **Exercise 2:** Source is `external`; propagation through `copied` and concatenation into the SQL string; sink is `Statement.executeQuery` in the caller. Use fixed SQL with placeholders and `PreparedStatement.setString` to bind the value.
- **Exercise 3:** If `read()` throws `IOException` after opening the stream successfully, `close()` does not run. Fix with `try (InputStream in = Files.newInputStream(path)) { return in.read(); }`.
- **Exercise 4:** A `return` path bypasses unlock; placing `try { ... } finally { lock.unlock(); }` **after successful acquisition** ensures the lock is released on block-exit paths.
- **Exercise 5:** `a` and `b` point to the same `Cell`. `change(b)` writes null to the shared object's field; subsequently reading `a.value` also yields null, causing NPE.
- **Exercise 6:** Yes; from `length>0` and `index=length-1` it follows that `0≤index<length`. Two independent intervals do not preserve the `index=length-1` relation and may include spurious value pairs.
- **Exercise 7:** No. `MAY_OPEN_AT_EXIT` may stem from a spurious path or an actual unclosed case. Proving `MUST_CLOSED_AT_EXIT` requires all modeled feasible exit paths to end in a closed state or valid contract-compliant ownership transfer.
- **Exercise 8:** No. Reaching the second `if (x<0)` requires passing the `x>0` branch of the first guard, so the second condition is always false. The tool may have ignored control flow or failed to refine intervals at guards.
- **Exercise 9:** `echo` returns the exact parameter reference on normal paths; `consume` dereferences its parameter and can NPE when null. Summaries propagating nullness across return and call edges suffice for the warning.
- **Exercise 10:** No. The analysis is missing rules and scope; the quality gate should be `INCOMPLETE/UNKNOWN` despite 0 findings, and the list of timeouts/skipped items should be recorded for resolution.

## 20. Practical Checklist and Summary

When designing or reading a rule that tracks across multiple statements, verify:

- [ ] **Rule condition:** What exact condition at the sink/exit constitutes a violation, beyond just a method name or syntactic shape?
- [ ] **Fact source:** Where does the hazardous information originate; does it match the data type/state the rule targets?
- [ ] **Propagation:** How do facts flow through local assignments, fields, aliases, arrays, collections, parameters, and returns?
- [ ] **Guard/refinement:** Do true/false conditions eliminate the bug path, or are they lost at joins or widening?
- [ ] **Kill/side effects:** Do variable reassignments, heap mutations, or calls invalidate earlier facts?
- [ ] **Exceptional flow:** Do `throw`, `finally`, or throwing calls change resource-closing or lock-releasing paths?
- [ ] **Context/callee:** Are there dynamic dispatches, reflection, or missing summaries?
- [ ] **May/must:** Does the rule report a possible hazard or prove a violation on all paths?
- [ ] **Model assumptions:** Do Java semantics, overflow, aliasing, concurrency, ownership, and contracts align?
- [ ] **Scan completeness:** Were required files/rules/modules analyzed completely without unexpected timeouts or skips?
- [ ] **Triage evidence:** Does the trace from source to sink/exit provide sufficient detail to confirm or refute the warning?

**Takeaway:** bug patterns requiring multi-statement tracking are problems of **state moving through a program**. Statements generate facts, assignments and calls propagate facts, guards narrow facts, mutations can kill facts, joins merge possibilities, and sinks/exits check obligations or preconditions. A Java static analyzer must combine **CFG, data-flow, abstract interpretation, alias/heap modeling, and interprocedural summaries** to report with justification. When encountering a warning, trace **source → state transitions → path conditions → sink**, distinguish real possibilities from false positives, and verify that analysis completed before concluding the code is clean.
