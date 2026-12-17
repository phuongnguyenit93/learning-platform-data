# Normal Completion vs. Abrupt Completion Due to Exceptions

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish a method completing normally via a return instruction from a method terminating abruptly due to an exception.
- Explain the role of the `ireturn`, `areturn`, `return`, and `athrow` bytecodes.
- Read the exception table in a class file and describe how the JVM locates an exception handler.
- Trace exception propagation across stack frames until a matching `catch` is found or the thread terminates.
- Explain the behavior of `finally`, try-with-resources, and `synchronized` when an exception occurs.
- Use `javap`, stack traces, thread dumps, and Java Flight Recorder to investigate execution failures.

## 1. How Can a Method Finish?

When the JVM executes a method, control flow must eventually leave that method. From the caller's perspective, there are two key outcomes:

- **Normal completion:** the method finishes executing and returns control to the call site. The method may return a value or return no value (`void`).
- **Abrupt completion due to an exception:** during execution, an exception is thrown. If the current method does not handle it, the JVM unwinds the method's frame and continues searching for a handler in the caller.

Simple example:

```java
static int divide(int numerator, int denominator) {
    return numerator / denominator;
}
```

If `denominator` is non-zero, the method returns the result and completes normally. If `denominator` is 0, integer division throws `ArithmeticException`; the method does not reach the `return` instruction along the normal path. The exception is passed to the call site for the JVM to locate a matching handler.

```mermaid
flowchart TD
    A[Start executing method] --> B[Execute instructions]
    B --> C{Method returns normally?}
    C -->|Yes| D[return instruction]
    D --> E[End frame and return result to caller]
    C -->|No, exception occurs| F[athrow or exception raised]
    F --> G{Matching handler in method?}
    G -->|Yes| H[Transfer to exception handler]
    H --> B
    G -->|No| I[Pop frame and propagate exception to caller]
    I --> J{Handler found in caller frame?}
    J -->|Yes| H
    J -->|No| K[Uncaught exception in thread]
```

The diagram focuses on how a method terminates. An exception may be caught within the originating method, in a method higher up the call stack, or go uncaught in that thread.

### 1.1. Distinguishing Java-Level and JVM-Level Terminology

In the Java Language Specification (JLS), a `return` statement is described as completing abruptly with reason `return`, because control flow leaves the current body instead of proceeding to the statement after it. However, viewed from the caller's side, a method ending via `return` is still **normal completion**: the caller receives the result and continues executing.

In this lesson, "normal completion" and "abrupt completion due to an exception" are used according to the outcome of a method invocation for the caller. This distinction helps clarify return bytecodes and exception propagation mechanics.

## 2. Normal Completion: Returning from a Method

### 2.1. Return Instructions

Bytecode provides different return instructions depending on the result type:

| Instruction | Result type | Meaning |
|---|---|---|
| `ireturn` | `int`, `boolean`, `byte`, `short`, `char` | Pops an int-like value from the operand stack and returns it |
| `lreturn` | `long` | Returns a long value |
| `freturn` | `float` | Returns a float value |
| `dreturn` | `double` | Returns a double value |
| `areturn` | Reference | Returns a reference to an object or array |
| `return` | `void` | Terminates the method with no return value |

Example:

```java
static int sum(int a, int b) {
    return a + b;
}

static String greeting(String name) {
    return "Hello, " + name;
}

static void logDone() {
    System.out.println("done");
}
```

The compiler may emit `ireturn` for `sum`, `areturn` for `greeting`, and `return` for `logDone`. Actual bytecode also contains instructions for arithmetic, method calls, or string operations prior to the return instruction.

### 2.2. What Happens When a Method Returns?

When a return instruction is executed:

1. The JVM pops the return value from the operand stack if the method's return type is non-`void`.
2. The current method's frame terminates and is removed from the thread's JVM stack.
3. Control returns to the caller at the instruction following the method invocation instruction.
4. The return value is placed onto the caller's execution state according to operand stack rules.

Example:

```java
static int doubleValue(int value) {
    return value * 2;
}

static void printResult() {
    int result = doubleValue(21);
    System.out.println(result);
}
```

When `doubleValue()` returns `42`, its frame terminates. The thread resumes in `printResult()` and receives the value to store in the `result` variable.

Each thread has its own JVM stack. A frame finishing affects only the stack of the thread executing that method; frames of other threads are unchanged.

### 2.3. Returning Does Not Mean Thread Termination

A method returning only ends that method invocation. The thread continues running the caller's code. Only when the thread's execution flow ends—for example, when the thread's `run()` completes and no further work remains for that thread—does the thread terminate.

Example:

```java
static void task() {
    calculate();
    writeResult();
}
```

When `calculate()` returns, the thread still proceeds to call `writeResult()`. Do not confuse a method finishing with a thread finishing or the JVM stopping.

## 3. Abrupt Completion Due to Exceptions

### 3.1. How Are Exceptions Created?

An exception may be thrown explicitly with `throw` or raised by the JVM when an operation is invalid.

```java
static void validate(int age) {
    if (age < 0) {
        throw new IllegalArgumentException("age must be non-negative");
    }
}
```

Some exceptions commonly raised at runtime:

| Situation | Common exception |
|---|---|
| Calling an instance method via a `null` reference | `NullPointerException` |
| Integer division by zero | `ArithmeticException` |
| Accessing an array out of bounds | `ArrayIndexOutOfBoundsException` |
| Invalid reference cast | `ClassCastException` |
| Misusing an API's state | May raise `IllegalStateException` or an API-specific exception |
| Exhausting heap memory or required allocation resources | `OutOfMemoryError` |
| Recursion or call stack exceeding limit | `StackOverflowError` |

Both `Exception` and `Error` belong to the `Throwable` inheritance hierarchy. Java commonly divides them into:

- `Exception`: conditions an application might want to handle. `RuntimeException` represents unchecked exceptions; other exceptions are typically checked exceptions.
- `Error`: serious issues related to the JVM or execution environment, such as `OutOfMemoryError` and `StackOverflowError`.

The JVM handles throwing and catching `Throwable` objects through a unified exception mechanism. The checked/unchecked distinction is primarily a language and compiler rule: checked exceptions must be declared or caught under Java rules. The JVM does not reject an `athrow` simply because that exception type is not listed in the method's `throws` clause. The `Exceptions` attribute in a class file is descriptive declaration metadata, not a runtime filter preventing other exceptions from propagating.

### 3.2. `throw` in Java and `athrow` in Bytecode

The compiler typically translates `throw expression;` into the `athrow` instruction after evaluating the expression and placing the `Throwable` reference onto the operand stack.

Example:

```java
static void fail() {
    throw new IllegalStateException("invalid state");
}
```

Conceptually, bytecode performs these steps:

1. Create the exception object.
2. Push the object reference onto the operand stack.
3. Execute `athrow`.
4. The JVM begins searching for a matching exception handler.

If the reference passed to `athrow` is `null`, the JVM throws `NullPointerException`. `athrow` does not return like an ordinary method call; if a handler exists, control transfers to the handler, and if not, the exception continues propagating to the caller.

## 4. Exception Table: How Does the JVM Find Handlers?

### 4.1. The Exception Table in the `Code` Attribute

Every method with bytecode typically has a `Code` attribute. Inside `Code`, the exception table describes protected instruction ranges and their corresponding handler locations.

Each entry has the general form:

```text
exception_table_entry {
    u2 start_pc;
    u2 end_pc;
    u2 handler_pc;
    u2 catch_type;
}
```

| Field | Meaning |
|---|---|
| `start_pc` | Offset of the first instruction in the protected range |
| `end_pc` | Ending offset of the protected range; excludes the instruction at this offset |
| `handler_pc` | Offset of the first instruction of the exception handler |
| `catch_type` | Constant pool index to the exception class to catch; a value of 0 indicates a handler catching any exception type |

The protected region is the half-open interval `[start_pc, end_pc)`. If an exception occurs while the PC lies in that range, the JVM checks the entry to see if `catch_type` matches. Entry order matters: the JVM selects the first matching handler in exception table order.

`catch_type = 0` commonly appears in handlers supporting `finally` or cleanup, where the compiler must run cleanup code for any exception before rethrowing the exception outward.

### 4.2. Handler Lookup Procedure Within a Frame

When an exception is thrown in a method, the JVM looks up a handler according to these steps:

1. Identify the offset of the instruction that caused the exception in the current method.
2. Scan the method's exception table in order for an entry whose protected range covers that instruction.
3. Check whether the actual exception type is compatible with `catch_type`. For example, a `catch (Exception e)` handler can catch an object of a subclass such as `IllegalArgumentException`.
4. If a handler is found, the JVM transfers control to `handler_pc`. The frame's operand stack is cleared and the reference to the exception object is pushed onto the stack for the handler to use.
5. If no matching handler exists, the current frame is popped from the stack and the exception is passed to the caller method's frame.

This process repeats until a handler is found or no Java frames remain in the thread to handle the exception.

```mermaid
flowchart TD
    A[Exception occurs in method M] --> B[Search M's exception table]
    B --> C{Entry covers PC and catch type matches?}
    C -->|Yes| D[Jump to handler in M]
    D --> E[Handler processes exception]
    C -->|No| F[Pop frame M from stack]
    F --> G[Search handler in caller]
    G --> H{Caller has matching handler?}
    H -->|Yes| I[Jump to caller's handler]
    I --> E
    H -->|No| J[Continue unwinding stack]
    J --> G
```

Crucially, an exception does not automatically terminate the entire JVM. It is handled first within the executing thread. If a method catches the exception, the thread can continue executing the rest of that method's code.

### 4.3. Order and Types of `catch`

Java allows catching exceptions by superclass or subclass. A handler catching a subclass must appear before a handler catching a superclass if both belong to the same `try` construct:

```java
try {
    process();
} catch (NumberFormatException ex) {
    recoverInput();
} catch (IllegalArgumentException ex) {
    reportInvalidArgument();
} catch (RuntimeException ex) {
    reportUnexpectedRuntimeFailure();
}
```

If `catch (RuntimeException)` were placed before `catch (NumberFormatException)`, the subsequent handler would never be reachable for that subclass and the compiler reports an unreachable catch error. This is a Java language-level check; at the JVM level, handlers are represented by entries in the exception table.

Multi-catch is also represented by the compiler with appropriate handler metadata:

```java
try {
    loadConfiguration();
} catch (IOException | SecurityException ex) {
    useFallbackConfiguration();
}
```

Inside the handler, the exception object is typically stored in variable `ex`. Other local variables and heap state follow normal rules; jumping to a handler does not roll back all program state to what it was before the exception occurred.

## 5. Stack Unwinding: Exception Propagation Across Methods

### 5.1. Multi-Frame Example

```java
static void readFile() throws IOException {
    throw new IOException("cannot read input");
}

static void loadData() throws IOException {
    readFile();
}

static void handleRequest() {
    try {
        loadData();
    } catch (IOException ex) {
        System.err.println("Request failed: " + ex.getMessage());
    }
}
```

Suppose a thread is running `handleRequest()`:

1. `handleRequest()` calls `loadData()`, and the JVM creates a frame for `loadData()`.
2. `loadData()` calls `readFile()`, and the JVM creates a frame for `readFile()`.
3. `readFile()` throws `IOException`. The JVM searches for a handler in the `readFile()` frame; none matches.
4. The JVM pops the `readFile()` frame and searches in `loadData()`'s frame; this method does not catch the exception either.
5. The JVM pops the `loadData()` frame and searches in `handleRequest()`'s frame.
6. The `catch (IOException)` handler matches, so the JVM jumps to the handler. The `handleRequest()` frame stays active and the thread can continue after the `try-catch` block.

Successively removing frames as an exception propagates is called **stack unwinding**. Unwound frames do not continue executing remaining instructions after the throw site, except for compiler-generated cleanup blocks such as `finally` required to satisfy Java semantics.

### 5.2. What Does a Stack Trace Show?

A stack trace shows the call chain associated with an exception. It typically helps identify where the exception was created or where the stack trace was recorded, along with the callers leading to that point.

```text
java.io.IOException: cannot read input
    at com.example.FileService.readFile(FileService.java:18)
    at com.example.DataService.loadData(DataService.java:31)
    at com.example.RequestHandler.handleRequest(RequestHandler.java:52)
```

These lines illustrate an exception unhandled in the two lower methods and propagated up to the caller. A stack trace is not a complete snapshot of all threads or all objects. It describes the call stack attached to the exception at the time the stack trace was recorded.

Normally, `Throwable` records the stack trace when constructed via `fillInStackTrace()`. If the same exception object is rethrown, the original stack trace may remain intact. To mark a new throw location, an application can create a new exception with the old one as its cause or explicitly refresh the stack trace when clearly justified.

### 5.3. Catching and Rethrowing an Exception

A handler may log or add context and then rethrow an exception:

```java
try {
    repository.save(order);
} catch (SQLException ex) {
    logger.error("Cannot save order {}", order.id(), ex);
    throw new OrderPersistenceException("Save order failed", ex);
}
```

Here, the new exception wraps the original exception as `cause`. The stack trace will show the causal chain if printed in full. This is useful for translating low-level errors into domain-meaningful exceptions while preserving the root cause.

If a handler merely logs and ignores the exception, the caller may proceed as if the operation succeeded. Swallow an exception only when the program has a concrete recovery strategy and post-recovery state remains valid.

## 6. `finally`: Cleanup When a Method Completes or Throws an Exception

### 6.1. When Does `finally` Run?

`finally` is used to perform cleanup after `try` and `catch` blocks. In normal Java execution flow, it runs when:

- The `try` block completes normally.
- An exception is caught by `catch`, and the handler finishes.
- An exception is not caught in the method and is about to propagate to the caller.
- A `return`, `break`, or `continue` statement exits the `try` or `catch` region.

Example:

```java
static void read() {
    try {
        openResource();
        processData();
    } catch (IOException ex) {
        logFailure(ex);
    } finally {
        releaseResource();
    }
}
```

`releaseResource()` runs after the `try` or `catch` part, whether `processData()` throws a caught exception or an exception that continues propagating.

Java has no separate bytecode instruction named `finally`. The compiler implements `finally` semantics using appropriate instructions and exception table entries. Depending on code structure and the compiler, cleanup code may be emitted across multiple control paths or use a shared handler.

### 6.2. An Exception in `finally` Can Replace a Pending Exception

If `try` throws exception A and then `finally` throws exception B, exception B becomes the exception escaping outward; exception A is not automatically preserved as a suppressed exception.

```java
static void example() {
    try {
        throw new IllegalStateException("original");
    } finally {
        throw new IllegalArgumentException("cleanup failed");
    }
}
```

The caller observes `IllegalArgumentException("cleanup failed")`. The original exception can be lost from the error propagation path if code does not save it. Therefore, avoid letting normal cleanup throw new exceptions that mask the primary error whenever you can design around it.

### 6.3. A `return` in `finally` Can Also Suppress Exceptions

```java
static int unsafe() {
    try {
        throw new IllegalStateException("failed");
    } finally {
        return 10;
    }
}
```

This method returns `10`; the exception in `try` is discarded by the `return` in `finally`. Similarly, a `return` in `finally` can overwrite the value that `try` or `catch` intended to return.

Another example:

```java
static int value() {
    int result = 1;
    try {
        return result;
    } finally {
        result = 2;
    }
}
```

The method returns `1`, because the primitive value is evaluated and prepared for the return instruction before `finally` runs. Assigning `result = 2` does not alter the already-prepared return value. The rule for references is analogous regarding the evaluated reference value; mutations to the referenced object's state remain observable.

In application code, avoid `return`, `break`, or `continue` inside `finally`. Keep `finally` focused on cleanup and preserve the control outcome of `try`/`catch`.

### 6.4. Limitations of `finally`

`finally` handles exit paths of normal Java execution flow. It does not guarantee cleanup will always execute if the process is terminated abruptly, the JVM crashes, power fails, or code calls `Runtime.halt()`. `System.exit()` also does not perform stack unwinding to execute `finally` blocks of active methods.

For system resources, prefer APIs with explicit lifecycles and try-with-resources rather than relying on finalizers or assuming `finally` runs in every circumstance.

## 7. Try-with-resources and Suppressed Exceptions

### 7.1. Automatic Resource Closing

Try-with-resources automatically calls `close()` on resources implementing `AutoCloseable` when exiting the `try` block, whether the block completes normally or via an exception.

```java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    return reader.readLine();
}
```

The compiler generates closing logic for `reader` equivalent to cleanup in `finally`. With multiple resources, they are closed in reverse order of initialization.

### 7.2. Primary Exception and Suppressed Exceptions

Suppose the `try` body throws exception A and `close()` throws exception B. Exception A remains the primary exception; B is attached to A as a suppressed exception. You can inspect this list using `getSuppressed()`.

```java
final class ResourceExample {
    static final class Resource implements AutoCloseable {
        void perform() throws Exception {
            throw new Exception("body failed");
        }

        @Override
        public void close() throws Exception {
            throw new Exception("close failed");
        }
    }

    static void demonstrate() {
        try (Resource resource = new Resource()) {
            resource.perform(); // Throws exception A
        } // close() throws exception B
        catch (Exception ex) {
            System.err.println("Primary: " + ex);
            for (Throwable suppressed : ex.getSuppressed()) {
                System.err.println("Suppressed: " + suppressed);
            }
        }
    }
}
```

If the `try` body completes normally but `close()` throws an exception, the exception from `close()` becomes the exception propagated outward. If multiple resources close and multiple `close()` calls fail, subsequent exceptions are added to the suppressed list according to try-with-resources rules.

This is a key difference between try-with-resources and a hand-written `finally` block where a cleanup exception can overwrite the original exception.

## 8. Exceptions and Synchronization

### 8.1. `synchronized` Blocks Release Monitors on Exceptions

When a thread enters a `synchronized` block, it must acquire the corresponding monitor. When exiting the block, the monitor is released regardless of whether control leaves normally or due to an exception.

```java
synchronized (lock) {
    updateSharedState();
    validateState(); // May throw an exception
}
```

If `validateState()` throws an exception, the JVM must still ensure the monitor is released when the thread leaves the `synchronized` block. The compiler typically generates logic equivalent to a cleanup handler to execute `monitorexit` on both normal and exceptional paths.

This does not mean object state is automatically rolled back. If `updateSharedState()` modified a field and `validateState()` then failed, the prior change may still persist on the heap. Locks only coordinate concurrent access; they do not provide transactional rollback.

### 8.2. Synchronized Methods

For a synchronized instance method, `this`'s monitor is held throughout the method; for a synchronized static method, the monitor is the corresponding `Class` object. When the method returns or terminates abruptly due to an exception, the JVM releases the monitor automatically.

If an exception is caught inside the method and the method continues executing, the monitor remains held until the method actually ends. Catching an exception does not release the monitor early.

### 8.3. Library Locks Must Be Managed Explicitly

`ReentrantLock` is not automatically unlocked just because a method throws an exception. Applications must place `unlock()` in `finally`:

```java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

This is why `try-finally` remains essential even though the language automatically releases monitors for `synchronized`.

## 9. Uncaught Exceptions and Thread Lifecycle

If an exception escapes a `run()` method or top-level task without a handler, it does not propagate to a parent thread like ordinary call-stack propagation. Each thread has its own call stack.

For platform threads, when an uncaught exception escapes `run()`, the thread terminates and the JVM invokes the appropriate uncaught exception handler. An application can install its own handler:

```java
Thread.setDefaultUncaughtExceptionHandler((thread, error) -> {
    System.err.println("Uncaught in " + thread.getName());
    error.printStackTrace();
});
```

Without a custom handler, default behavior typically prints the stack trace to standard error. A handler does not resume the thread from the instruction where the exception occurred; the thread has ended its execution flow.

With `ExecutorService`, task exceptions are commonly stored in the `Future`. Calling `Future.get()` lets the caller receive an `ExecutionException` wrapping the original exception as its cause. With `CompletableFuture`, failures can be observed via `join()` as a `CompletionException` or through error-handling stages. Therefore, not every exception inside a task surfaces as an uncaught exception on a worker thread.

## 10. Exceptions During Class Initialization

Class initialization can run the static initializer (`<clinit>`). If code inside a static initializer throws an exception, the JVM marks the class as erroneous (initialization failed).

```java
final class Configuration {
    static final String ENDPOINT;

    static {
        if (System.getenv("APP_ENDPOINT") == null) {
            throw new IllegalStateException("APP_ENDPOINT is missing");
        }
        ENDPOINT = System.getenv("APP_ENDPOINT");
    }
}
```

If the initial initialization failure is an exception not inheriting from `Error`, the JVM typically wraps it in `ExceptionInInitializerError`. If the initial failure is already an `Error`, it may be propagated directly. Subsequent active uses of the class after it has been marked erroneous typically fail with `NoClassDefFoundError`.

This is why a configuration failure in a static initializer can appear as a class initialization error the first time and then become `NoClassDefFoundError` on subsequent accesses. When investigating, examine both the cause of the first failure and when the class was initialized.

## 11. Reading Bytecode and the Exception Table with `javap`

`javap -c -v` reveals a method's instructions and exception table. This is the direct way to see how the compiler represented `try-catch`, `finally`, or try-with-resources.

### 11.1. Example to Compile

```java
public class CompletionExample {
    static int parse(String value) {
        try {
            return Integer.parseInt(value);
        } catch (NumberFormatException ex) {
            return -1;
        } finally {
            System.out.println("parse finished");
        }
    }

    static void fail() {
        throw new IllegalStateException("failure");
    }
}
```

Compile and view bytecode:

```bash
javac -g CompletionExample.java
javap -c -v CompletionExample
```

### 11.2. Signs to Look For

In the output, locate these sections:

```text
Exception table:
  from    to  target type
    ...   ...   ...   Class java/lang/NumberFormatException
    ...   ...   ...   any
```

You may also see instructions such as:

```text
ireturn
areturn
return
athrow
```

Offsets and handler counts depend on the compiler. An `any` handler typically corresponds to an entry with `catch_type = 0`, used in cleanup or finally blocks. The compiler may duplicate portions of cleanup across multiple control paths, so do not expect strictly one handler per `try` block.

When reading the output, trace:

1. The offset of the instruction that may throw an exception.
2. The `from` to `to` range covering that instruction.
3. The exception type caught by the handler.
4. The `target` offset where the handler begins.
5. Whether the handler proceeds by returning, rethrowing the exception, or running cleanup before continuing.

## 12. Workflow for Investigating Exceptions in Real Applications

When a request fails or a thread terminates abnormally, investigate in order:

1. **Collect the complete exception:** record exception class, message, stack trace, cause, and suppressed exceptions. Avoid logging only `getMessage()`, as that loses the call stack.
2. **Identify the thread and task:** which request, thread, executor task, or virtual thread was running. Exceptions from a `Future` must be retrieved via `get()` or error-handling stages.
3. **Locate the origin point:** distinguish where the exception was created from where it was caught or wrapped. Read the `Caused by` chain from root cause up to outer wrappers.
4. **Inspect bytecode if needed:** use `javap -c -v` if you suspect handlers, `finally`, bytecode generators, or instrumentation behave unexpectedly.
5. **Verify cleanup and state:** confirm files, sockets, locks, transactions, or other resources were released properly; check whether an exception in `finally` masked the original failure.
6. **Use thread dumps on signs of hanging:** inspect threads waiting on monitors, conditions, or I/O after a failure. An uncaught exception can terminate one task while leaving another thread waiting indefinitely if coordination signals are never emitted.
7. **Use JFR when needing timeline context:** review exception events if enabled, along with CPU, threads, monitor contention, allocations, and GC around the incident time.
8. **Fix and verify:** create a reproducible case, confirm the exception is handled properly, cleanup completes, and threads/tasks reach expected completion or recovery states.

For example, a task updates an order status and throws an exception before emitting a completion signal. You must verify whether partial state was written, whether transactions rolled back, whether locks were released, and whether the caller received the right error. Looking at the stack trace alone is not enough to conclude data was reverted.

## 13. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| When a method returns, the thread terminates | Return only ends that method call; the caller continues on the same thread |
| Every exception terminates the JVM | Exceptions are handled within the thread; only if uncaught at the top level does that thread terminate |
| Checked exceptions are enforced at runtime by the JVM | Checked exception rules are enforced by the compiler; the JVM handles `Throwable` via a general runtime mechanism |
| `throws` is a runtime exception filter | `throws` is a language-level declaration and metadata, not a filter blocking other exceptions from propagating |
| The JVM automatically rolls back state on exception | Stack frames are unwound; changes on the heap or external systems are not automatically undone |
| `finally` can never be skipped | Killing the process, a JVM crash, or `Runtime.halt()` can prevent `finally` from running |
| `finally` always preserves the original exception | A new exception or return inside `finally` can overwrite the pending outcome |
| `synchronized` does not release locks on exceptions | Monitors are released when a thread exits a synchronized block or method, even due to an exception |
| `ReentrantLock` releases automatically like `synchronized` | `unlock()` must be called in `finally` |
| Worker exceptions always go to the uncaught handler | Executors/Futures/CompletableFutures can capture and surface exceptions via task results |

## 14. Post-Lesson Self-Check

1. Which bytecode instruction does a method returning `int` typically use? Which instruction does a `void` method use?
2. When `athrow` executes, which fields in the exception table does the JVM use to locate an exception handler?
3. Why can an exception be thrown in `readFile()`, pass through `loadData()`, and be caught in `handleRequest()`?
4. If `try` throws exception A but `finally` throws exception B, which exception does the caller receive?
5. Why does try-with-resources keep the exception from the body as the primary exception and store errors from `close()` as suppressed exceptions?
6. What happens to a synchronized block's monitor when code inside throws an exception?
7. Why does an uncaught exception in a worker thread not automatically propagate to the thread that submitted the task?
8. Why can the first access to a class throw `ExceptionInInitializerError`, while subsequent accesses encounter `NoClassDefFoundError`?
9. Use `javap -c -v` to identify the exception table and handlers of a method containing `try-catch-finally`.

## Key Takeaways

From the caller's perspective, a method either completes normally via a return instruction or terminates abruptly due to an exception. When `athrow` executes, the JVM searches for a handler in the current method's exception table; if no matching handler exists, the frame is popped from the stack and the exception propagates to the caller. This continues until a handler is found or the exception escapes the thread. `finally`, try-with-resources, and `synchronized` monitor semantics support cleanup across different exit paths, though they do not automatically roll back application state. When investigating, read the full stack trace, causes, and suppressed exceptions; combine `javap -c -v`, thread dumps, and JFR to pinpoint where the error originated, how it propagated, and the state of resources afterward.
