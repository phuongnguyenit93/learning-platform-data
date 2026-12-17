# Searching for Exception Handlers and Unwinding the Stack Across Multiple Calls

When an exception occurs in Java, the JVM must locate where that exception can be handled. The search begins in the currently executing method. If the current method lacks a matching `catch`, the JVM ends that invocation, pops its frame from the stack, and continues searching in the method that called it. This repeats until a handler is found or the exception escapes the thread.

This process is called **stack unwinding**. It explains why an exception raised deep in a call chain can still be caught in an upper method, why instructions following the failing call do not execute, and how `finally` or try-with-resources perform cleanup before the exception continues propagating.

This lesson belongs to the **Execution Engine** chapter of the RUNTIME_JVM_RUNTIME module. The focus is on how the JVM searches for exception handlers in bytecode, transfers control when a handler is found, and unwinds frames one by one when no matching handler is found.

After this lesson, you will be able to:

- Read the exception table structure in a class file and identify protected bytecode ranges.
- Explain how the JVM selects a handler based on instruction offset, exception type, and entry order.
- Trace an exception propagating across multiple methods and determine which frames are popped.
- Distinguish cases where a handler lies in the current frame from cases requiring frame unwinding.
- Explain the role of `finally`, try-with-resources, and suppressed exceptions during unwinding.
- Use `javap -c -v` and stack traces to analyze a call path involving an exception.

## 1. Where Can Exceptions Originate?

Exceptions do not only occur when source code calls `throw`. The JVM can detect an error while executing a bytecode instruction and throw the corresponding exception.

```java
static int divide(int value, int divisor) {
    return value / divisor;
}

static String upper(String value) {
    return value.toUpperCase();
}

static int first(int[] values) {
    return values[0];
}
```

Possible scenarios:

- `value / divisor` with `divisor == 0` when both are integers can trigger `ArithmeticException`.
- Calling `toUpperCase()` when `value == null` triggers `NullPointerException`.
- Reading `values[0]` on an empty array triggers `ArrayIndexOutOfBoundsException`; if `values == null`, it triggers `NullPointerException`.
- `throw new IllegalStateException(...)` explicitly throws an exception object.

In bytecode, the `athrow` instruction throws the `Throwable` object currently on the operand stack. For certain other operations, the JVM can raise an implicit exception without an explicit `athrow` instruction at the failure site. Both kinds participate in the same exception handler lookup mechanism.

### Exception Type Hierarchy Affects Catching

`catch` only handles exceptions whose type is compatible with the declared type. Example:

```java
try {
    runTask();
} catch (IllegalArgumentException ex) {
    // Only handles IllegalArgumentException and its subtypes.
} catch (RuntimeException ex) {
    // Handles RuntimeException and subtypes not caught above.
} catch (Exception ex) {
    // Handles remaining Exceptions.
}
```

`Error` is also a branch under `Throwable`, not under `Exception`. Therefore, `catch (Exception ex)` does not catch `OutOfMemoryError` or `StackOverflowError`; `catch (Throwable ex)` can catch both branches. Being able to catch an exception does not mean the application can always safely recover from it.

## 2. The Exception Table in a Class File

The compiler translates Java `try`/`catch` constructs into bytecode and metadata so the JVM knows which instruction regions are protected and which handlers can process exceptions. This metadata resides in the method's `Code` attribute as an **exception table**.

Each entry has four main fields:

| Field | Meaning |
|---|---|
| `start_pc` | Bytecode offset where the protected range starts, inclusive. |
| `end_pc` | Bytecode offset where the protected range ends; this offset is excluded from the range. |
| `handler_pc` | Bytecode offset where the handler begins executing. |
| `catch_type` | Constant pool index of the exception type to catch; a value of `0` means catch any exception type. |

An entry applies when the bytecode offset causing the exception falls in the interval:

\[
start\_pc \le pc < end\_pc
\]

and the exception type is compatible with `catch_type`. When `catch_type = 0`, the type condition always matches.

Illustrative example of an entry:

```text
Exception table:
  from    to  target  type
     0     9      14  Class java/lang/IllegalStateException
```

The entry above protects instructions at offsets `0` through `8`; if an exception compatible with `IllegalStateException` occurs in that range, the JVM jumps to offset `14`. Offsets are illustrative; read actual offsets from the class file under analysis.

### 2.1. Entry Order Matters

The JVM evaluates exception table entries in order of appearance. The first handler whose protected range contains the faulting offset and whose `catch_type` matches is selected. The compiler orders entries to preserve the semantics of `catch` blocks, nested `try` blocks, and compiler-generated handling paths.

Consequently, `catch` order in source code matters. For example, `catch (RuntimeException)` must come after `catch (IllegalArgumentException)` because the latter is a subclass of the former. The Java compiler rejects an ordering that makes a `catch` branch unreachable.

### 2.2. `catch_type = 0` and Catch-All Handlers

A value of `catch_type = 0` does not reference a specific class; it represents a handler catching all exceptions. The compiler can use this entry type to implement certain `finally` cleanup paths or equivalent logic. When a catch-all handler runs, its bytecode typically completes the cleanup and then rethrows the held exception.

Do not confuse a catch-all entry with `catch (Exception ex)`: `Exception` does not catch objects in the `Error` branch, whereas an exception table catch-all can catch any exception object dispatched to handlers by the JVM mechanism.

## 3. How Does the JVM Search for a Handler in the Current Frame?

When a bytecode instruction raises an exception, the JVM inspects the currently running method's exception table. Conceptually, the process proceeds as follows:

1. Identify the bytecode offset where the exception occurred in the current method.
2. Scan entries in the exception table in order.
3. Check whether the offset lies within `[start_pc, end_pc)`.
4. Check whether the exception object's type is compatible with `catch_type` or if the entry has `catch_type = 0`.
5. If a matching entry is found, transfer control to `handler_pc`.
6. If no matching entry exists, terminate the current frame and search for a handler in the caller frame.

When transferring to a handler in the same frame, the JVM clears the frame's current operand stack and pushes the exception object onto the operand stack. The handler starts with the exception object on top of the stack. The frame's local variables still belong to the active invocation and can be used by the handler according to generated bytecode.

```mermaid
flowchart TD
    A[Bytecode raises exception] --> B[Search current frame's exception table]
    B --> C{Matching entry found?}
    C -->|Yes| D[Clear frame's operand stack]
    D --> E[Push Throwable onto operand stack]
    E --> F[Jump to handler_pc]
    C -->|No| G[Pop current frame]
    G --> H[Search handler at call site in caller]
    H --> I{Caller has matching handler?}
    I -->|Yes| D
    I -->|No| G
```

If a matching handler lies in the current frame, that frame is not popped. The method resumes execution from the handler. Only when no handler is found in the current frame does the JVM pop that frame.

## 4. Stack Unwinding Across Multiple Calls

Suppose the call chain is `main()` → `service()` → `repository()` → `parse()`. An exception originating in `parse()` can be caught in any method above it, provided that method's exception table has a protected range covering the call site to the child method and a matching catch type.

```java
static void parse() {
    throw new IllegalStateException("invalid record");
}

static void repository() {
    parse();
}

static void service() {
    repository();
}

public static void main(String[] args) {
    try {
        service();
    } catch (IllegalStateException ex) {
        System.out.println("Handled: " + ex.getMessage());
    }
}
```

At the moment `parse()` throws the exception, the logical stack looks like:

```text
Top of stack
┌──────────────────────────────┐
│ parse()                      │  throws IllegalStateException
├──────────────────────────────┤
│ repository()                 │  waiting for parse to return
├──────────────────────────────┤
│ service()                    │  waiting for repository to return
├──────────────────────────────┤
│ main()                       │  waiting for service to return
└──────────────────────────────┘
Bottom of stack
```

Handler lookup process:

1. **In `parse()`:** The JVM checks `parse`'s exception table. No matching handler exists, so the `parse` frame is popped.
2. **In `repository()`:** The JVM checks the offset of the `invoke*` instruction that called `parse()`. Because that instruction does not lie in a `try` with a matching handler, the `repository` frame is popped.
3. **In `service()`:** The JVM checks the call instruction to `repository()`. With no matching handler, the `service` frame is popped.
4. **In `main()`:** The call to `service()` lies inside a `try` with `catch (IllegalStateException)`. The handler is chosen, the `main` frame remains alive, and it executes the `catch` block.

Once the handler in `main` is selected, the thread's stack no longer contains the `parse`, `repository`, and `service` frames of the terminated calls. The exception object is placed onto `main`'s operand stack for the handler to process.

### 4.1. Why Can a Caller Catch Exceptions from a Callee?

The key point is that when a callee fails to handle an exception, the JVM looks up the caller's handler at the **call instruction invoking the callee**. Thus, a `try` region surrounding a call in the caller protects against exceptions originating inside the called method.

Example:

```java
try {
    repository();
    continueWork();
} catch (IllegalStateException ex) {
    recover();
}
```

If `repository()` throws an uncaught `IllegalStateException`, `continueWork()` does not run. The JVM searches the caller's handlers at the bytecode invoking `repository()`, finds the call within the protected range, and transfers to `catch`.

### 4.2. A Handler in an Intermediate Method Stops Further Unwinding

If `repository()` has a matching `catch`, the exception is handled in that frame:

```java
static void repository() {
    try {
        parse();
    } catch (IllegalStateException ex) {
        System.out.println("Repository handled it");
    }
}
```

In this case, the JVM pops the `parse` frame, but preserves the `repository` frame. The handler in `repository` runs; once the handler finishes and the method continues or returns normally, the caller no longer sees the original exception. If the handler throws a new exception or rethrows the old one, a new handler search begins.

## 5. Exception Handled in the Current Frame

Distinguish two scenarios:

| Scenario | Current frame | Operand stack when handler starts |
|---|---|---|
| Matching handler exists in current frame | Preserved | Cleared, then receives the exception object on top of the stack. |
| No matching handler in current frame | Popped from stack | No handler in that frame; JVM searches in caller. |

Example with a local handler:

```java
static int calculate(String input) {
    try {
        return Integer.parseInt(input);
    } catch (NumberFormatException ex) {
        return -1;
    }
}
```

When `parseInt` throws `NumberFormatException`, `Integer.parseInt`'s frame has no matching handler and is popped. The JVM searches for a handler in `calculate`'s frame at the `parseInt` call site. The `catch` handler matches, so `calculate`'s frame remains; the JVM clears the frame's operand stack, pushes `NumberFormatException`, and jumps to the handler. `calculate` returns `-1`.

If the handler in `calculate` rethrows the exception:

```java
catch (NumberFormatException ex) {
    logFailure(ex);
    throw ex;
}
```

the `calculate` frame raises the exception again at the `athrow` offset. The JVM searches that frame's exception table again; finding no other matching handler, `calculate`'s frame is popped and the exception continues to the caller.

## 6. How Does `finally` Participate in Unwinding?

Java guarantees that a `finally` block executes when control leaves `try` via normal or abrupt completion paths, except when the process/thread terminates in a way that prevents further code execution. However, the JVM has no dedicated opcode named `finally`.

The compiler converts `try`/`finally` constructs into bytecode. Depending on compiler and class-file version, cleanup code may be duplicated along return/throw paths or protected by an exception handler, often using a catch-all entry to run cleanup and then rethrow the exception.

Example:

```java
static void writeRecord() {
    try {
        persist();
    } finally {
        releaseLock();
    }
}
```

If `persist()` throws an exception and there is no matching `catch` in `writeRecord`, compiler-generated bytecode executes `releaseLock()` on the exception path before continuing to throw the exception. Thus, when reading bytecode, you may see an exception table entry with catch-all and an `athrow` instruction after the cleanup section.

### 6.1. Exceptions Thrown Inside `finally`

If `finally` itself throws an exception, the new exception can replace the exception propagating from `try`:

```java
try {
    throw new IllegalStateException("primary");
} finally {
    throw new IllegalArgumentException("cleanup");
}
```

In this example, `IllegalArgumentException` from `finally` becomes the escaping exception; the original `IllegalStateException` is not automatically preserved as a suppressed exception. This can lose the original root cause if cleanup code throws a new error.

A `return` inside `finally` can also discard a pending exception or overwrite a return value from `try`. Therefore, avoid `return` or throwing uncontrolled exceptions inside `finally` when doing so could hide the original failure.

## 7. Try-with-resources and Suppressed Exceptions

Try-with-resources is designed to close resources automatically. The compiler translates this construct into bytecode calling `close()` on resources when exiting the block, even when the `try` body throws an exception.

```java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    return reader.readLine();
}
```

If the `try` body throws an exception and `close()` also throws an exception, the exception from the `try` body is kept as the primary exception; the error while closing the resource is attached as a **suppressed exception**. This differs from a custom `finally` block throwing a new exception, which can replace the pending exception.

You can inspect suppressed exceptions via:

```java
for (Throwable suppressed : primary.getSuppressed()) {
    suppressed.printStackTrace();
}
```

When analyzing stack traces, check the `Suppressed:` section as well. A failure closing a file or socket may not be the primary exception yet still provides important evidence about resource state.

With multiple resources in a single try-with-resources statement, they are closed in reverse order of initialization. If initializing one resource fails after earlier resources have already been created, the already-created resources are still closed according to language rules.

## 8. Reading the Exception Table with `javap`

`javap -c -v` displays a method's bytecode and exception table. Example:

```bash
javac ExceptionFlow.java
javap -c -v ExceptionFlow
```

With code:

```java
static void execute() {
    try {
        stepOne();
        stepTwo();
    } catch (IllegalStateException ex) {
        recover(ex);
    }
}
```

The output may show something similar to:

```text
Exception table:
  from    to  target  type
     0     8      11  Class java/lang/IllegalStateException
```

Reading the columns:

- `from`: bytecode offset starting the `try` region.
- `to`: ending offset, excluding the instruction at that offset.
- `target`: starting offset of the handler.
- `type`: exception type to catch; `any` or an entry with `catch_type = 0` represents catch-all in the corresponding display format.

To know which instructions are protected, compare the offsets in the exception table with the bytecode listing above it. If an `invoke*` instruction lies in the protected range, exceptions uncaught in the callee can be handled by this handler.

### 8.1. Reading Handlers with Multiple `catch` Blocks

```java
try {
    perform();
} catch (FileNotFoundException ex) {
    handleMissing(ex);
} catch (IOException ex) {
    handleIo(ex);
} catch (RuntimeException ex) {
    handleRuntime(ex);
}
```

The compiler may emit multiple entries sharing the same protected range but differing in `catch_type` and `handler_pc`. The JVM evaluates them in exception table order; once an entry matches, subsequent handlers are not considered for that same dispatch. This is how bytecode preserves Java source catch ordering.

## 9. How Are Stack Traces and Stack Unwinding Related?

A stack trace describes the logical call chain at the moment the stack trace was recorded for a `Throwable` or when a tool captured the stack. It helps identify which method called which and the mapped source locations.

Example:

```text
java.lang.IllegalStateException: invalid record
    at app.Parser.parse(Parser.java:42)
    at app.Repository.load(Repository.java:18)
    at app.Service.refresh(Service.java:31)
    at app.Main.main(Main.java:12)
```

Read from top to bottom: the exception was created/thrown in `Parser.parse`, called by `Repository.load`, followed by `Service.refresh` and `Main.main`.

However, a stack trace is not a detailed log of every frame-popping operation. Normally, `Throwable` captures the stack when constructed; afterwards the exception may be retained, rethrown, or passed through other methods. Stack traces can be modified by `fillInStackTrace`, `setStackTrace`, stack-trace-optimizing constructors, or runtime tools. JIT can also inline methods while the runtime reconstructs logical frames.

Therefore:

- Stack traces help locate where an exception was created and the logical call path.
- Exception tables help determine which handler can catch an exception at a bytecode offset.
- Thread dumps show thread stacks at capture time.
- No single tool is a complete log of every past unwinding step.

## 10. When No Handler Is Found

If the JVM unwinds all relevant frames without finding a matching handler, the exception becomes the thread's *uncaught exception*. The JVM invokes the thread's `UncaughtExceptionHandler` if configured; otherwise, the default handler typically prints the stack trace to the error stream. The thread terminates.

If an uncaught exception occurs in `main`, the main thread terminates. That does not necessarily terminate the entire JVM immediately: the JVM can continue running while other non-daemon threads remain active. When no non-daemon threads remain, the JVM can exit according to process lifecycle rules.

An uncaught exception in a worker thread also is not automatically thrown into the thread that called `start()` or submitted the task. With executors, task exceptions may be captured in a `Future` and observed when calling `get()`, depending on how the task was submitted and executed.

## 11. Practice Lab: Tracing Handlers Across Three Frames

Create `ExceptionFlow.java`:

```java
public class ExceptionFlow {
    static void parse() {
        throw new IllegalStateException("bad input");
    }

    static void repository() {
        parse();
    }

    static void service() {
        repository();
    }

    public static void main(String[] args) {
        try {
            service();
            System.out.println("after service");
        } catch (IllegalStateException ex) {
            System.out.println("caught: " + ex.getMessage());
        }
    }
}
```

Compile and run:

```bash
javac ExceptionFlow.java
java ExceptionFlow
```

Expected output:

```text
caught: bad input
```

The line `after service` is not printed because the `service()` call ended abruptly.

Next, inspect bytecode:

```bash
javap -c -v ExceptionFlow
```

Follow these steps:

1. Locate the `parse` method and identify the `athrow` instruction.
2. Inspect the exception tables of `parse`, `repository`, and `service`; these methods have no handler for `IllegalStateException`.
3. Locate `main`'s exception table and identify the protected range containing the call to `service()`.
4. Note `handler_pc` and match it against the `catch` block bytecode.
5. Modify `repository()` to add `catch (IllegalStateException ex)`, rerun, and observe that `repository`'s frame is preserved when its handler runs.
6. Inside `repository`'s handler, try `throw ex;` and see how the exception resumes unwinding toward `service` and `main`.

### Results Table

| Origin / inspection point | Matching handler? | Outcome |
|---|---|---|
| `parse()` | No | `parse` frame is popped. |
| Call to `parse()` inside `repository()` | No in initial example | `repository` frame is popped. |
| Call to `repository()` inside `service()` | No | `service` frame is popped. |
| Call to `service()` inside `main()` | Yes | `main` frame is retained and jumps to `catch`. |

## 12. Workflow for Analyzing an Exception in Real Applications

When an error is caught far from where it originated, follow this sequence:

1. **Identify type and origin.** Read the exception type, message, and top frames of the stack trace. Determine whether it was explicitly thrown or raised by a runtime operation.
2. **Trace the caller chain.** Read the stack trace from the originating method up through callers to see where the exception could be handled.
3. **Inspect source code and `try` regions.** Check whether the callee invocation lies inside a caller's `try`, whether `catch` types match, and whether nested handlers exist.
4. **Cross-reference bytecode if needed.** Use `javap -c -v` to inspect offsets, the exception table, `handler_pc`, `catch_type`, and actual invocation instructions.
5. **Check `finally` and resource cleanup.** Verify whether cleanup ran before the exception escaped; inspect suppressed exceptions if try-with-resources was used.
6. **Identify which frame resumes.** Which frame's handler was selected? Which frames were popped? Did any handler or `finally` throw a new exception?
7. **Check thread impact.** If no handler caught it, check the `UncaughtExceptionHandler`, worker thread state, and impact on executors or the process.

## 13. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Exceptions are only searched within the method that threw them. | If no handler exists, the JVM continues searching callers and pops frames sequentially. |
| A caller's `try` cannot catch exceptions thrown inside a callee. | The caller can catch them if the callee call site lies within the protected region and the exception type matches. |
| When an exception occurs, the current frame is always popped. | If a matching handler exists in the current frame, the frame is preserved and resumes at the handler. |
| `catch (Exception)` catches every exception. | It does not catch types in the `Error` branch; `catch (Throwable)` covers both branches. |
| The JVM runs `finally` as a hidden part of stack unwinding. | The compiler generates cleanup bytecode and handlers/control paths to execute `finally` semantics. |
| `catch_type = 0` is identical to `catch (Exception)`. | `catch_type = 0` is a catch-all in the exception table, broader than `Exception`. |
| `end_pc` is included in the protected region. | `end_pc` is an exclusive upper bound; the region is `[start_pc, end_pc)`. |
| Stack traces record every exact frame-unwinding step. | A stack trace is a snapshot of the logical call path when captured, not an unwind log. |
| An uncaught exception in `main` always terminates the entire JVM immediately. | The main thread terminates; the JVM may keep running if other non-daemon threads remain active. |

## 14. Self-Check

**Scenario 1:** `deep()` throws `IllegalArgumentException`; `middle()` has no `catch`; `top()` calls `middle()` inside a `try` with `catch (IllegalArgumentException)`. Which frames are popped?

**Hint:** The `deep` and `middle` frames are popped; the `top` frame is preserved and transfers to the handler.

**Scenario 2:** `middle()` has `catch (RuntimeException)` around the call to `deep()`, and `deep()` throws `IllegalArgumentException`. What happens?

**Hint:** The handler in `middle` matches because `IllegalArgumentException` is a subtype of `RuntimeException`; `middle`'s frame is not popped.

**Scenario 3:** An exception table entry has `start_pc = 10`, `end_pc = 20`. Is the bytecode instruction at offset 20 protected?

**Hint:** No. `end_pc` is an exclusive bound; the protected region spans offsets 10 through 19.

**Scenario 4:** A `try` body throws exception A, and `finally` throws exception B. Which exception escapes?

**Hint:** B typically replaces A under standard `finally` semantics; A does not automatically become a suppressed exception.

**Scenario 5:** A try-with-resources body throws A and `close()` throws B. How do you inspect B?

**Hint:** A is the primary exception, and B is attached to the suppressed exceptions list, readable via `getSuppressed()`.

**Scenario 6:** What does `catch_type = 0` mean?

**Hint:** An exception table entry catching all exception types, commonly used by the compiler for certain cleanup paths.

## Conclusion

The JVM locates an exception handler by inspecting the current frame's exception table, matching bytecode offset and exception type. If a handler is found, the JVM preserves the frame, clears the operand stack, and passes the exception object to the handler. If none is found, the JVM pops the frame and looks up a handler at the call site in the caller. Repeating this forms stack unwinding. Understanding exception tables, handler ordering, `finally`, and suppressed exceptions helps you trace failures across methods, pinpoint where they are handled, and explain what happens to a thread's stack.
