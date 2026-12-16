# Resource Leaks, Lifecycle States, and Out-of-Order Operations

Java code can compile cleanly yet still manage resources improperly: opening a file without closing it, using a stream after closing it, holding a lock when an exception occurs, or performing JDBC operations in the wrong order. Such bugs often cannot be detected merely by searching for keywords like `close()`, `commit()`, or `unlock()`. Static analysis tools must understand **the state of the resource at each program point**, **execution paths**, and **who is responsible for managing the resource**.

This lesson belongs to the **Rules and Bug Patterns** chapter in the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. Through Java examples, we learn how to identify *resource leaks*, *typestate violations*, and *protocol/order violations*. This knowledge helps interpret warnings, identify false positives, and apply source/bytecode analysis in the IDE, build, and CI.

## 1. Three Error Categories to Distinguish

| Error type | Core question | Examples |
| --- | --- | --- |
| **Resource leak** | Is there a path leaving the ownership scope without the resource being properly closed or transferred? | `InputStream` opened and the method executes an early `return`. |
| **Use-after-close** | Is an operation performed on a resource when it is already in a state that no longer permits use? | Calling `read()` on a closed `FileInputStream`. |
| **Wrong order / protocol** | Is a required step skipped or an operation called in the wrong phase? | Calling `unlock()` when not holding the lock; using a `ResultSet` after closing `Statement`. |

Closing too early to prevent a leak can in turn cause **use-after-close**. A sound fix must ensure **the right lifecycle and ownership**, rather than merely inserting a `close()` call.

Resources may be files, sockets, readers, writers, channels, `Connection`, `Statement`, `ResultSet`, locks, transactions, or objects with custom management protocols. Not every resource implements `AutoCloseable`; for example, `java.util.concurrent.locks.Lock` uses `lock()/unlock()`.

## 2. Analyzing a Resource Leak Example

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static int readUnsafe(Path path) throws IOException {
    InputStream in = Files.newInputStream(path);
    int value = in.read();
    in.close();
    return value;
}
~~~

A reader might think the method is safe because `in.close()` appears there. However, `in.read()` can throw `IOException`, causing control flow to exit immediately and **skip `close()`**.

~~~mermaid
flowchart TD
    E([Entry]) --> O["open: newInputStream"]
    O --> R{"read()"}
    R -->|Success| C["close()"]
    R -->|IOException| X["Exceptional exit"]
    C --> N["return value"]
~~~

On the exception path, the resource was opened successfully yet never cleaned up. That is a **potential resource leak** relative to the method's ownership scope.

Safer version:

~~~java
static int readSafely(Path path) throws IOException {
    try (InputStream in = Files.newInputStream(path)) {
        return in.read();
    }
}
~~~

`try-with-resources` attempts to call `close()` when leaving the `try` body, including on `return` and exception paths. **Do not claim that `close()` always succeeds**: closing itself can throw an exception, and the state of a resource after a failed close depends on the API.

### CFG Edges That Must Be Accounted For

A sound analyzer does not follow only sequential lines of code; it must consider:

- Early `return` statements across branches.
- Calls that may `throw` even when the source contains no explicit `throw`.
- `break` and `continue` inside loops.
- `catch`, `finally`, and cleanup calls that can also throw exceptions.
- Normal completion paths versus exceptional exit paths.

If a detector ignores exceptional edges, it can produce **false negatives**: seeing a `close` call yet missing an unclosed exit path.

## 3. Typestate: Modeling Lifecycle States

**Typestate analysis** tracks valid object states rather than just declared types. A simple model for a file stream:

~~~text
UNACQUIRED  --open succeeds--> OPEN
OPEN        --read succeeds--> OPEN
OPEN        --close succeeds--> CLOSED
CLOSED      --read()--> INVALID_USE
OPEN        --exits ownership scope--> POSSIBLE_LEAK
OPEN        --transfers ownership--> TRANSFERRED
~~~

~~~mermaid
flowchart LR
    A["Not acquired"] -->|open| B["OPEN"]
    B -->|read/write| B
    B -->|close| C["CLOSED"]
    C -->|read| D["Invalid state"]
    B -->|exit without cleanup| E["Possible leak"]
    B -->|transfer ownership| F["TRANSFERRED"]
~~~

This is a **pedagogical model**, not the complete state set of `InputStream` or other APIs. For example, a network connection may have `CONNECTING`, `CONNECTED`, and `SHUTDOWN`; a transaction may have active, commit, and rollback phases. A good model must align with the actual API contract.

**TRANSFERRED** means cleanup responsibility has been handed to another component per contract. It does not mean the resource is already closed.

### Conditions Required When Emitting a Finding

| Operation | Fact needed | When to warn? |
| --- | --- | --- |
| `read()` | Could the resource already be `CLOSED`? | When a path reads in an invalid state per the API. |
| `close()` | Which resource is closed; are there aliases? | When violating contract, e.g., wrong owner or invalid close operation. |
| `return` | Is there explicit ownership transfer? | May report leak if exiting scope with unhandled responsibility. |
| Exceptional exit | Which resources are currently owned? | May report leak if still `OPEN`. |
| `commit()` | Which phase is the transaction in? | May report protocol violation if invalid per contract. |

Counting the number of `close()` calls is not enough to infer any conclusion in this table.

## 4. Branching: Having a Close Yet Still Leaking

~~~java
static String load(Path path, boolean skip) throws IOException {
    java.io.BufferedReader reader = Files.newBufferedReader(path);

    if (skip) {
        return "skipped";
    }

    String line = reader.readLine();
    reader.close();
    return line;
}
~~~

| Path | `reader` state on exit | Conclusion |
| --- | --- | --- |
| `skip == true` | `OPEN` | Leak due to early return. |
| `skip == false`, read and close succeed | `CLOSED` | Normal path cleaned up. |
| `readLine()` throws exception | `OPEN` | Leak on exceptional path. |
| `close()` fails | Cleanup completion uncertain | Requires modeling reader's contract. |

Fix by placing all operations after opening the resource inside a `try-with-resources` block:

~~~java
static String loadSafe(Path path, boolean skip) throws IOException {
    try (java.io.BufferedReader reader =
             Files.newBufferedReader(path)) {
        if (skip) {
            return "skipped";
        }
        return reader.readLine();
    }
}
~~~

### Merging States from Two Branches

~~~java
static int maybeClosed(InputStream in, boolean stop) throws IOException {
    if (stop) {
        in.close();
    }
    return in.read();
}
~~~

A forward analysis may assign:

~~~text
Branch stop=true:  CLOSED
Branch stop=false: OPEN
Join:              {OPEN, CLOSED}
~~~

At `in.read()`, the fact set contains `CLOSED`, so there is an **invalid-state usage path** for streams whose contract forbids reading after close.

However, one must not report a **resource leak** in `maybeClosed` simply because an `OPEN` path exists: the method receives `in` from its caller, and the caller may still retain ownership. **Ownership** is a distinct condition from **typestate**.

## 5. Use-After-Close and Ordering Violations

~~~java
static int readAfterClose(Path path) throws IOException {
    InputStream in = Files.newInputStream(path);
    in.close();
    return in.read(); // Invalid for a closed file stream
}
~~~

The state sequence is `UNACQUIRED → OPEN → CLOSED → read()`, meaning `read()` is called when the resource is no longer valid.

The fact that a reference remains in scope **does not prove** the object is still OPEN. If another alias has closed the object, the exact same bug occurs:

~~~java
static int aliasedClose(Path path) throws IOException {
    InputStream first = Files.newInputStream(path);
    InputStream second = first;
    second.close();
    return first.read(); // first and second point to the same object
}
~~~

An analysis that does not track **aliasing/points-to** may miss the warning because the variable name calling `close` differs from the variable name calling `read`.

**Not every double `close()` call is a bug.** Some implementations permit repeated closing (*idempotent*); `AutoCloseable.close()` does not guarantee all resources are idempotent. A double-close rule needs to know the **specific resource type and contract**.

## 6. Initializing Multiple Resources: Missing Close on Partial Failure

~~~java
static int readTwo(Path a, Path b) throws IOException {
    InputStream first = Files.newInputStream(a);
    InputStream second = Files.newInputStream(b);

    try {
        return first.read() + second.read();
    } finally {
        first.close();
        second.close();
    }
}
~~~

This snippet has two weaknesses:

1. If opening `second` throws `IOException`, execution **has not entered `try` yet**: `first` is never closed.
2. If `first.close()` throws an exception in `finally`, `second.close()` may not run.

Use:

~~~java
static int readTwoSafe(Path a, Path b) throws IOException {
    try (InputStream first = Files.newInputStream(a);
         InputStream second = Files.newInputStream(b)) {
        return first.read() + second.read();
    }
}
~~~

`try-with-resources` closes successfully initialized resources in **reverse order** of declaration. If initializing a later resource fails, any previously initialized resource is still cleaned up.

### Primary and Suppressed Exceptions

If the `try` body throws an exception and `close()` also throws, Java preserves the body's exception as the **primary exception**, while recording closing errors in `getSuppressed()`. This prevents losing the root cause when cleanup also fails.

Failed closes still need to be observed and handled according to application requirements; language constructs cannot guarantee that operating-system resources are definitely freed in every situation.

## 7. JDBC Has Dependent Resources

A JDBC query may open multiple objects:

~~~text
Connection
  -> PreparedStatement
       -> ResultSet
~~~

Example:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

static String findName(DataSource source, long id)
        throws SQLException {
    try (Connection connection = source.getConnection();
         PreparedStatement statement = connection.prepareStatement(
             "SELECT name FROM users WHERE id = ?")) {

        statement.setLong(1, id);
        try (ResultSet rows = statement.executeQuery()) {
            return rows.next() ? rows.getString("name") : null;
        }
    }
}
~~~

`ResultSet` is closed before `PreparedStatement`, and `Connection` is closed last. These resources have **ownership/dependency relationships**; if the statement closes while the result set is still in use, lifecycle errors can occur.

Out-of-order example:

~~~java
ResultSet rows;
try (PreparedStatement statement =
         connection.prepareStatement("SELECT name FROM users")) {
    rows = statement.executeQuery();
}
rows.next(); // Associated statement has already been closed
~~~

This fragment assumes `connection` is managed elsewhere. The reference `rows` still exists, yet a `ResultSet` tied to a closed statement no longer has valid state to continue being used under standard JDBC contracts.

**Do not infer cascade ownership solely from the method name `close`.** A JDBC model must understand the relationships among `Connection`, `Statement`, `ResultSet`, and each object's closing rules.

## 8. Transactions: Protocols with Multiple States

Transaction management is not just closing a connection. When auto-commit is disabled, one must determine when updates succeed, when to commit, and how to handle failures.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

static void insertUser(DataSource source, String name)
        throws SQLException {
    try (Connection connection = source.getConnection()) {
        connection.setAutoCommit(false);

        try {
            try (PreparedStatement statement =
                     connection.prepareStatement(
                         "INSERT INTO users(name) VALUES (?)")) {
                statement.setString(1, name);
                statement.executeUpdate();
            }

            connection.commit();
        } catch (SQLException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
~~~

In the example:

- `commit()` is called only after the SQL work completes normally.
- On catching `SQLException`, the code **attempts a rollback** before propagating the exception.
- `rollback()` can also fail, so rollback errors are retained as suppressed exceptions.
- `PreparedStatement` and `Connection` remain managed by `try-with-resources`.

**Illustrative scope:** The code does not cover every `RuntimeException`, recovery when commit fails, connection-pool auto-commit policies, or transaction managers. Production code must follow real contracts; **never assume `Connection.close()` replaces an explicit rollback**.

### Several Transaction Ordering Errors

| Bug pattern | What the tool must know |
| --- | --- |
| `commit` before finishing operations that belong to the same transaction | Transaction boundaries and statement order. |
| Exiting after a SQL failure without rolling back per policy | Transaction state, exception paths, managing framework. |
| `commit` or `rollback` after Connection is no longer valid | Typestate of connection and transaction. |
| SQL operations after connection closed | Object state and aliases. |

In transaction-managed environments, the framework may own commit/rollback. A rule forcing every application method to call `commit` would over-report.

## 9. Locks: Managed by lock/unlock Rather Than close

~~~java
import java.util.concurrent.locks.Lock;

static void updateSafe(Lock lock, Runnable action) {
    lock.lock();
    try {
        action.run();
    } finally {
        lock.unlock();
    }
}
~~~

`finally` ensures an attempt to release lock ownership even when `action.run()` throws an exception.

Buggy pattern:

~~~java
static void updateUnsafe(Lock lock, Runnable action) {
    lock.lock();
    action.run(); // May throw an exception
    lock.unlock();
}
~~~

If `action.run()` throws an exception, `unlock()` is skipped. A detector can treat `lock()` as transitioning to `HELD`, `unlock()` to `RELEASED`, and exiting scope while still `HELD` as a hazard.

With `ReentrantLock`, a thread can hold the lock multiple times; the number of `unlock` calls must match the hold count. If a thread calls `unlock` without owning the lock, `IllegalMonitorStateException` can occur. Thus a binary `HELD/NOT_HELD` model is sometimes insufficient.

**`Lock` is not `AutoCloseable` under the `Lock` interface**. The appropriate pattern here is `try/finally`; one cannot use `try-with-resources` for an arbitrary `Lock` without a wrapper providing that contract.

## 10. Other Phase-Based Protocols

Some APIs enforce operation ordering even when they do not resemble `open/close`:

~~~java
import java.io.IOException;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

static void writeEntry(ZipOutputStream zip) throws IOException {
    zip.putNextEntry(new ZipEntry("notes.txt"));
    zip.write(new byte[] {65, 66});
    zip.closeEntry();
}
~~~

For `ZipOutputStream`, the entry-related sequence is **open entry → write entry data → close entry**. An out-of-order model can represent:

~~~text
CREATED -> ENTRY_OPEN -> ENTRY_CLOSED
~~~

Similar APIs may require `configure → start → stop` or `begin → commit/rollback`. Typestate generalizes from "is the resource still open?" to **"is this operation allowed in the current phase?"**.

There is no single FSM for all APIs: `ResultSet`, `Connection`, locks, archives, and thread pools have distinct semantics. An accurate rule requires **a tailored model for each protocol**.

## 11. Data-Flow Analysis for Typestate Rules

Over a CFG, a tool can store sets of states before and after each basic block:

~~~text
IN[B]  = MERGE(OUT[P] of predecessors P)
OUT[B] = TRANSFER_B(IN[B])
~~~

An illustrative abstract domain:

~~~text
States = {UNACQUIRED, OPEN, CLOSED, TRANSFERRED}
Fact   = a subset of States
~~~

At a branch merge:

~~~text
True branch:  {CLOSED}
False branch: {OPEN}
Join:         {OPEN, CLOSED}
~~~

After the join, `read()` can be warned about if the rule detects **a path** reaching the use where the resource state is `CLOSED`. At the owner's exit, a leak can be reported if the state set contains `OPEN` and ownership has not been transferred.

A simple transfer formulation:

~~~text
open succeeds:   UNACQUIRED -> OPEN
read succeeds:   OPEN -> OPEN
close succeeds:  OPEN -> CLOSED
read when CLOSED: INVALID_USE
~~~

This covers only the **success-path model**. When closing can throw, the tool needs exception edges and post-close-error state details. To prove "all paths close," one must distinguish **may** and **must** properties rather than loosely taking set unions.

## 12. Loops, Worklists, and Fixed Points

An invalid-state usage path may require **at least two loop iterations**:

~~~java
static void readMany(InputStream in, int count)
        throws IOException {
    for (int i = 0; i < count; i++) {
        in.read();
        if (i == 0) {
            in.close();
        }
    }
}
~~~

Suppose `in` is initially open. For `count >= 2`:

1. First iteration `read()` succeeds, then `close()` transitions state to `CLOSED`.
2. The back edge carries fact `CLOSED` to the loop header.
3. Subsequent iteration calls `read()` on the closed resource.

If the analyzer visits the loop body only once without propagating facts along the **back edge**, it can miss the bug. A **worklist** updates nodes whenever `IN/OUT` changes and computes until reaching a **fixed point**. The number of worklist iterations does not correspond to the runtime Java loop trip count.

With a finite typestate domain and a suitable monotone merge operator, fixed-point computation terminates in finitely many steps. Finer models such as lock hold counts or unbounded protocols may require approximations and different convergence strategies.

## 13. Ownership: Where Is the Right Place to Close?

Consider a factory:

~~~java
static InputStream open(Path path) throws IOException {
    return Files.newInputStream(path);
}
~~~

The method **returns the resource to the caller**. That can be a **valid ownership transfer**, not a leak inside `open`:

~~~java
try (InputStream in = open(path)) {
    System.out.println(in.read());
}
~~~

Conversely, a method borrowing a resource:

~~~java
static int firstByte(InputStream borrowed) throws IOException {
    return borrowed.read();
}
~~~

should generally not close `borrowed` because the caller may still use it. A rule saying "any method receiving an `AutoCloseable` must close it" would break API contracts.

| Ownership | Typical responsibility |
| --- | --- |
| **Owned/local** | Method opens and fully uses it; must clean up when done. |
| **Borrowed** | Caller or original owner manages it; callee uses without arbitrarily closing. |
| **Transferred** | Resource or cleanup duty passes to caller or new owner. |
| **Framework-managed** | Pool, container, or transaction manager orchestrates lifecycle. |
| **Shared** | Requires an explicit contract: which reference may close, and when? |

Analysis tools need **interprocedural summaries** to know which helpers close resources, which methods return aliases, and where responsibility transfers. Ecosystem-specific annotations (such as Error Prone's `@MustBeClosed`) can assist compatible checkers, but do not alter JVM runtime behavior.

### Cleanup Through a Helper

~~~java
static void release(InputStream in) throws IOException {
    in.close();
}

static void process(InputStream in) throws IOException {
    int value = in.read();
    release(in);
}
~~~

If a checker does not descend into `release` or lacks a summary, it might assume `in` is not closed. However, **whether `process` is responsible for closing its parameter still depends on the ownership contract**. There is not enough information to automatically conclude leak or safety from `release` alone.

## 14. Aliasing and Interprocedural Analysis

Two variables may point to the same object:

~~~java
InputStream a = Files.newInputStream(path);
InputStream b = a;
b.close();
a.read();
~~~

`a` and `b` **must-alias** in this snippet; calling `close` through `b` affects `a`. With **may-alias** references, a `close` call may affect multiple abstract objects; the tool may need a **weak update** retaining both `OPEN` and `CLOSED` possibilities.

This leads to two sources of inaccuracy:

- **False negatives** when the analyzer misses an alias: unaware that a later-used resource was closed through another reference.
- **False positives** when multiple independent objects are merged into one abstract location and closing one object is attributed to another.

One must balance flow sensitivity, points-to, field sensitivity, and context sensitivity against rule scope and cost. A **summary** can state that `close(resource)` transitions the typestate of the object pointed to by the parameter, whereas a call with unknown effects may need conservative approximation.

## 15. Asynchronous Callbacks: Resource Closed Too Early

~~~java
import java.util.concurrent.Executor;

static void scheduleRead(Executor executor, Path path)
        throws IOException {
    InputStream in = Files.newInputStream(path);

    try (in) { // Java 9+, effectively final variable
        executor.execute(() -> {
            try {
                System.out.println(in.read());
            } catch (IOException e) {
                throw new java.io.UncheckedIOException(e);
            }
        });
    }
}
~~~

With an executor running tasks asynchronously, the method may exit `try` and close `in` **before the callback reads**. If the executor executes the task inline during the call, the ordering differs. The `Executor` interface **does not guarantee** that all implementations are asynchronous or complete before `execute` returns.

Fix by having each task **own the resource it opens and closes**:

~~~java
static void scheduleReadSafe(Executor executor, Path path) {
    executor.execute(() -> {
        try (InputStream in = Files.newInputStream(path)) {
            System.out.println(in.read());
        } catch (IOException e) {
            throw new java.io.UncheckedIOException(e);
        }
    });
}
~~~

This eliminates the situation where an unstarted task accesses a resource already closed by the caller. One still needs to consider executor task rejection, exceptions, and the lifecycle of the executor itself.

To detect callback bugs, an analyzer must model **closure capture**, the escape of `in`, and the execution ordering among `execute`, `close`, and `read`.

## 16. False Positives and False Negatives

### False Positive: Valid Ownership Transfer

A method returns a newly opened resource that is properly managed by the caller; a checker seeing only `open → return` reports a leak at the callee. If the actual contract transfers ownership to the caller, that warning may be spurious.

### False Positive: Framework Cleanup

A resource is returned to a pool via `resourceManager.release(resource)`, yet the checker does not know `release` performs cleanup. Looking solely for direct `resource.close()` calls can over-report.

### False Negative: Missing Exceptional Edges

An analyzer follows only `open → use → close`, ignoring the path where `use` throws an exception. A leak can still occur when the caller leaves the method without closing.

### False Negative: Missing Callback Models

A task reads a resource after the outer method has closed it, but the checker fails to follow `Executor.execute` into the lambda; use-after-close may go unreported.

### UNKNOWN Does Not Mean Safe

When encountering bodyless libraries, reflection, dynamic proxies, or timeouts, a tool may fail to prove the state. **Finding zero issues** does not mean all resources are proven to be properly managed. When an analyzer reports conservatively, warnings may arise that require triage rather than providing a concrete witness.

## 17. Workflow for Reading Findings in the IDE or CI

When receiving a warning for resource leak, use-after-close, missing unlock, or transaction misuse:

1. **Identify the resource type and API contract:** what are the open, use, cleanup operations and valid states?
2. **Identify the owner:** is the resource created locally, borrowed from the caller, or framework-managed?
3. **Trace CFG paths:** `return` branches, exceptional exits, loops, `finally`, cleanup.
4. **Track typestate:** note `OPEN`, `CLOSED`, `MAYBE_CLOSED`, or domain-specific states.
5. **Check aliases:** what other references could close or use the same object?
6. **Check helpers/callbacks:** are summaries, contracts, and call-graph edges available to explain behavior?
7. **Assess feasibility:** does any input or task schedule realize the error path?
8. **Fix at the ownership boundary:** `try-with-resources`, `try/finally`, transaction handling, or redesigning task ownership.
9. **Verify:** re-run analysis and test normal, exceptional, and callback paths as appropriate.
10. **Suppress only with justification:** only after verifying a false positive or specific model limitation.

An illustrative finding:

~~~text
Rule: Potential resource leak
Location: load(), early return
Resource: BufferedReader from Files.newBufferedReader(path)
Path:
    open succeeds -> skip == true -> return
State at owner exit: OPEN
Fix:
    Put acquisition and all returns inside try-with-resources
~~~

This is an instructional format, not the output of a specific analyzer.

### When Integrating into the IDE, Build, and CI

- Standardize **JDK, classpath, analyzer version, rules, and library models** so results remain comparable.
- Do not treat a drop in total warning count as better quality if the change came from timeouts or lost coverage.
- Add ownership contracts and summaries for widely used internal APIs.
- Prioritize warnings with clear traces or path evidence.
- Test file-open failures, read/close errors, callback exceptions, and failed transactions.

## 18. Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| "There is a `close()` at the end of the method, so it cannot leak." | Exceptions or early `return`s can bypass cleanup. |
| "Every method receiving a stream must close it." | It may only borrow it; the caller remains the owner. |
| "Returning a stream is always a leak." | It may be a valid ownership transfer to the caller. |
| "Calling `close()` twice is always wrong." | Depends on the specific resource's contract. |
| "Reference still in scope means the resource is still open." | Another alias may have already closed the same object. |
| "`try-with-resources` prevents all exceptions." | `close` and the body can still throw; suppressed exceptions exist. |
| "Closing a JDBC Connection always makes the transaction right." | Requires a commit/rollback policy and transaction manager awareness. |
| "`unlock()` is present, so a lock cannot be leaked." | It may not execute on exceptional paths. |
| "`Executor.execute` always finishes before returning." | Implementation-dependent; it may execute asynchronously. |
| "Typestate is useful only for files." | It also applies to JDBC, locks, archives, transactions, and many stateful APIs. |

## 19. Self-Check Exercises with Answers

### Exercise 1. Missed Leak Path

~~~java
InputStream in = Files.newInputStream(path);
int value = in.read();
in.close();
return value;
~~~

**Question:** Is there any path where the resource is not closed?

**Answer:** Yes. If `read()` throws `IOException`, `close()` is skipped. Use `try-with-resources` to clean up on both normal and exceptional paths.

### Exercise 2. Early Return

~~~java
BufferedReader r = Files.newBufferedReader(path);
if (skip) return "none";
r.close();
return "done";
~~~

**Answer:** The `skip == true` path exits the method while `r` is still `OPEN`; if the method owns the reader, that is a potential leak.

### Exercise 3. Two Names, One Object

~~~java
InputStream a = Files.newInputStream(path);
InputStream b = a;
b.close();
a.read();
~~~

**Answer:** `a` and `b` must-alias, so `a.read()` runs after the object is closed. For a file stream, this is a use-after-close.

### Exercise 4. Initializing Two Resources

~~~java
InputStream a = Files.newInputStream(p1);
InputStream b = Files.newInputStream(p2);
try {
    use(a, b);
} finally {
    a.close();
    b.close();
}
~~~

**Question:** State two weaknesses.

**Answer:** Opening `b` may throw before entering `try`, leaving `a` unclosed; `a.close()` may throw, preventing `b.close()` from running. Declare both resources in `try-with-resources`.

### Exercise 5. Ownership on Return

~~~java
static InputStream open(Path p) throws IOException {
    return Files.newInputStream(p);
}
~~~

**Answer:** Cannot conclude a leak at the callee; the contract may transfer closing responsibility to the caller. Inspect callers.

### Exercise 6. Locks and Exceptions

~~~java
lock.lock();
action.run();
lock.unlock();
~~~

**Answer:** If `action.run()` throws an exception, `unlock()` does not run. Put `action.run()` in `try` and `unlock()` in `finally`.

### Exercise 7. Back Edge Carrying Typestate

~~~java
for (int i = 0; i < 2; i++) {
    in.read();
    if (i == 0) in.close();
}
~~~

**Answer:** First iteration reads then closes; second iteration reads in the `CLOSED` state. Analysis must propagate state across the back edge and consider additional iterations.

### Exercise 8. Callback Running After Cleanup

~~~java
try (InputStream in = Files.newInputStream(path)) {
    executor.execute(() -> consume(in));
}
~~~

**Answer:** With an asynchronous executor, the resource may be closed before the task uses it. Change ownership and lifetime, e.g., open and close inside the task.

### Exercise 9. JDBC Transaction

**Question:** Does `Connection.close()` always substitute for `rollback()`?

**Answer:** Never assume so; check the JDBC driver, connection pool, and transaction manager, as well as the transaction failure policy.

### Exercise 10. Closing Twice

**Question:** Is every `close(); close();` sequence a bug?

**Answer:** No. The rule needs to know whether `close` is idempotent under the specific resource's contract.

### Exercise 11. Distinguishing Two Error Categories

**Question:** How does a resource still `OPEN` at owner exit differ from calling `read()` when the resource is `CLOSED`?

**Answer:** The first is a **potential leak** if ownership has not been validly transferred; the second is an **invalid typestate / use-after-close** for APIs disallowing reads after close.

### Exercise 12. Helper Cleanup

~~~java
resourceManager.release(resource);
return;
~~~

**Answer:** If the manager is responsible for cleanup, the absence of a direct `resource.close()` does not necessarily mean a leak. `release` and valid ownership must be modeled.

## 20. Takeaways

**Resource leaks**, **use-after-close**, and **out-of-order operations** are three distinct bug-pattern classes, yet all require **lifecycle-state** analysis. A reliable detector must know who owns the resource, how open/use/close operations change typestate, and how those states travel through CFGs, exceptions, loops, aliases, helpers, and callbacks.

`try-with-resources` and `try/finally` help express cleanup responsibility, yet do not replace understanding API contracts, close failures, transaction managers, or asynchronous scheduling. When reading Java findings in the IDE, build, and CI, ask: **"Is there a feasible path leaving the ownership scope while the resource remains open, using an object in an invalid state, or invoking a step before the protocol allows?"** Answering that question helps separate real bugs from false positives and tool-model limits.
