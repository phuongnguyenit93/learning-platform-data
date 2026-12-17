# Bytecode for synchronized, Exceptions, and finally Blocks

The `synchronized`, `try/catch`, and `try/finally` constructs in Java are language-level syntax, yet the JVM executes them through metadata and bytecode in the class file. When reading `javap` output, we must recognize three primary mechanisms: the `ACC_SYNCHRONIZED` method flag, `monitorenter`/`monitorexit` instructions to manage monitors for synchronized blocks, and the exception table to route exceptions to handlers.

Compilers typically emit additional branches and handlers to ensure monitors are released and `finally` code executes along valid exit paths. Understanding this representation helps analyze deadlocks, synchronization bugs, exception flow, and cleanup behavior when a method returns or throws an exception.

## 1. Looking from Java Code Down to the Class File

Let us start with a simple class:

```java
public final class Counter {
    private int value;

    public synchronized int increment() {
        return ++value;
    }

    public int read() {
        synchronized (this) {
            return value;
        }
    }
}
```

Both methods use the monitor associated with the current object, yet their class file representations differ:

- `increment()` is a synchronized method. The `ACC_SYNCHRONIZED` flag is set in the method's access flags. The method body does not necessarily contain `monitorenter` or `monitorexit` opcodes.
- `read()` contains a synchronized block. The compiler emits `monitorenter` and `monitorexit` instructions, along with an exception handler to ensure the monitor is released if the block body terminates abnormally.

This is a key distinction when viewing bytecode: seeing the `synchronized` keyword in source code does not mean you will always see `monitorenter` in the method's `Code` section.

## 2. Monitors and Synchronized Methods

### 2.1 What Is a Monitor?

Every Java object can be used as a monitor to coordinate access rights across threads. When a thread enters a synchronized region on a monitor, it must own that monitor. If another thread currently owns the same monitor, the new thread must wait until the monitor is released.

Monitors are **reentrant**: a thread currently owning a monitor can re-enter another synchronized region using the same monitor. The JVM tracks the corresponding entry count; the monitor is only fully released once the thread exits the matching number of synchronization levels.

```java
public synchronized void outer() {
    inner();
}

public synchronized void inner() {
    // The same thread can re-enter the monitor of this.
}
```

In the example above, `outer()` and `inner()` both lock on the same `this` object. Calling `inner()` does not cause the thread to self-deadlock because monitors support reentrancy.

### 2.2 Instance Synchronized Methods

An instance method declared `synchronized` locks the monitor of the receiving instance, i.e., `this`:

```java
public synchronized void add(int amount) {
    value += amount;
}
```

Behaviorally, you can picture the JVM acting as follows:

1. Before the method body runs, the JVM acquires the monitor of the receiving object.
2. If another thread owns the monitor, the current thread waits.
3. Once the monitor is acquired, the method body executes.
4. When the method completes normally or terminates via an exception, the JVM releases the monitor.

This behavior is guaranteed by the JVM for synchronized methods. The compiler does not need to insert `monitorenter`/`monitorexit` pairs into the method body to represent this locking.

### 2.3 Static Synchronized Methods

For static methods, there is no `this` instance. The locked monitor is the `Class` object representing the class declaring the method:

```java
public static synchronized void reload() {
    // Locks Counter.class.
}
```

At the Java level, you can think of the monitor as `Counter.class`. A static synchronized method and an instance synchronized method do not automatically exclude one another, because they lock on two different objects: the class mirror and an instance.

Two distinct instances also have distinct monitors. Therefore, calling `a.add(1)` and `b.add(1)` on two instances `a` and `b` is not synchronized across calls merely because the method is declared `synchronized`.

### 2.4 Identifying `ACC_SYNCHRONIZED`

Compile the class and inspect method details:

```bash
javac -g Counter.java
javap -c -v -p Counter
```

In `javap -v` output, the `increment` method may appear with access flags like:

```text
public synchronized int increment();
  descriptor: ()I
  flags: (0x0021) ACC_PUBLIC, ACC_SYNCHRONIZED
```

The bit value of `ACC_SYNCHRONIZED` is `0x0020` in the method's access flags. When reading a class file, check the method's flags section rather than looking solely for opcodes inside `Code`.

## 3. Synchronized Blocks: `monitorenter` and `monitorexit`

### 3.1 Difference from Synchronized Methods

Synchronized blocks allow selecting the exact object to lock and narrowing the protected code section:

```java
public int read() {
    synchronized (this) {
        return value;
    }
}
```

Unlike synchronized methods, synchronized blocks are typically represented by the compiler in bytecode:

- `monitorenter`: requests acquisition of the monitor for the object on the operand stack.
- `monitorexit`: releases one level of monitor ownership for the object on the operand stack.

The lock expression is evaluated once, and the monitor reference is usually stored in a local variable so the compiler can reuse it upon exiting the block, including along exception paths.

### 3.2 Illustrative Bytecode

Given the code:

```java
static void update(Object lock) {
    synchronized (lock) {
        doWork();
    }
}
```

Bytecode generated by `javac` has the conceptual structure below (offsets and local variable indices can vary by compiler version):

```text
aload_0             // Push lock onto the operand stack
dup                 // Keep a copy to save the reference
astore_1            // Store the monitor in a local variable
monitorenter        // Acquire monitor

invokestatic doWork // Execute block body

aload_1
monitorexit         // Release monitor on normal exit
goto end

handler:
astore_2            // Save thrown exception
aload_1
monitorexit         // Release monitor on abnormal exit path
aload_2
athrow              // Rethrow original exception

end:
return
```

Notably, there are two paths reaching `monitorexit`: a normal path and a handler path. If the monitor were released only at the end of the block body, an exception could cause the thread to exit the block without releasing the lock, leaving other threads waiting indefinitely. The compiler generates the handler to cover abnormal exit paths.

### 3.3 The Exception Table Assists Monitor Release

In a class file, a method's `Code` attribute can contain an exception table. For the synchronized block above, `javap -c -v` may display a condensed structure similar to:

```text
Exception table:
   from    to  target type
       4     9    12   any
```

The offsets in this example are illustrative only. An exception table entry has four fields:

| Field | Meaning |
|---|---|
| `start_pc` | Starting offset of the protected region, inclusive. |
| `end_pc` | Ending offset of the protected region, exclusive. |
| `handler_pc` | Offset of the first instruction of the exception handler. |
| `catch_type` | Constant pool index of the exception type to catch; `0` denotes a handler catching every exception type. |

In `javap` output, a handler with `catch_type = 0` is normally displayed as `any`. For synchronized blocks, this kind of handler lets the compiler catch any exception arising in the protected region, release the monitor, and rethrow the exception.

`monitorexit` must apply to a monitor currently owned by the executing thread. If bytecode attempts to release a monitor not owned by the thread, the JVM can throw `IllegalMonitorStateException`. The Java compiler and verifier work together so valid bytecode conforms to the required synchronization structure.

### 3.4 Exceptions Escaping a Synchronized Block

```java
Object lock = new Object();

try {
    synchronized (lock) {
        throw new IllegalStateException("failed");
    }
} catch (IllegalStateException e) {
    // By this point, the monitor of lock has already been released.
}
```

An exception thrown inside the block body passes through the compiler-generated handler. The handler executes `monitorexit`, and then `athrow` rethrows the exception. Consequently, a `catch` placed outside the synchronized block runs after the monitor has been released.

If the `catch` is placed inside the synchronized block, the monitor remains held while that `catch` executes; the monitor is only released once control flow leaves the block.

## 4. Exceptions in Bytecode

### 4.1 Explicit Exceptions and JVM-Raised Exceptions

Java can throw exceptions via `throw`, yet many bytecode instructions can also raise exceptions during execution. For example:

| Situation | Example Instruction or Operation | Typical Exception |
|---|---|---|
| Direct throw | `athrow` | The exception object thrown by the program. |
| Method call on a null reference | `invokevirtual`, `invokeinterface` | `NullPointerException`. |
| Integer division by zero | `idiv`, `irem` | `ArithmeticException`. |
| Out-of-bounds array access | `iaload`, `aastore`, and related array instructions | `ArrayIndexOutOfBoundsException`. |
| Invalid reference cast | `checkcast` | `ClassCastException`. |
| Creating an instance from an invalid or uninitializable class | `new` and related initialization sequence | Can raise linkage or initialization errors. |

Some errors like `NullPointerException` are raised by the JVM when executing an instruction; other exceptions can be created and thrown from Java code. When passing through the exception table, both are handled by the JVM's exception mechanism.

### 4.2 `athrow` and Exception Control Flow

Example:

```java
static void validate(int age) {
    if (age < 0) {
        throw new IllegalArgumentException("age must be non-negative");
    }
}
```

In bytecode, the compiler constructs the exception object, places the reference on the operand stack, and uses `athrow` to throw it:

```text
new           java/lang/IllegalArgumentException
dup
ldc           "age must be non-negative"
invokespecial IllegalArgumentException.<init>
athrow
```

When `athrow` executes, the JVM searches for a matching exception handler in the current method based on the instruction location and exception type. If no matching handler exists, the current frame is unwound and the JVM continues searching for a handler in the calling method. This continues until a handler is found or the exception exits the thread as an uncaught exception.

### 4.3 Catch Handlers Receive the Exception via the Operand Stack

When the JVM transfers control to an exception handler, the handler's operand stack is initialized with a reference to the thrown exception. The compiler normally stores that reference into a local variable with `astore`:

```java
try {
    perform();
} catch (IOException e) {
    log(e);
}
```

Handler bytecode may begin similarly to:

```text
astore_1            // Store exception reference in local variable e
aload_1
invokestatic log
```

The exception table can contain multiple entries for a region of code, such as `catch (FileNotFoundException)` followed by `catch (IOException)`. The order of entries in the table matters: the JVM evaluates handlers in exception table order and picks the first matching handler. The Java compiler also checks catch rules to prevent a broad catch from preceding a specific catch and making the later catch unreachable.

### 4.4 `Code` Attribute and StackMapTable

The `Code` attribute does not contain only opcode sequences. It also contains:

- `max_stack`: maximum required depth of the operand stack.
- `max_locals`: number of local variable slots required.
- `code_length` and the bytecode array.
- The exception table.
- Nested attributes, such as `LineNumberTable`, `LocalVariableTable`, and `StackMapTable`.

`StackMapTable` supplies stack map frames for the verifier to validate type states at control points such as branches and exception handlers. It helps the JVM verify bytecode without re-inferring all paths from scratch in every case.

## 5. How Are `finally` Blocks Represented?

### 5.1 Semantics of `finally`

`finally` is a cleanup block executed by Java when control flow leaves a `try` or `catch` block, whether exiting normally or via certain forms of abrupt completion:

- Reaching the end of a `try` or `catch` block.
- Executing `return`.
- Throwing an exception.
- Executing `break` or `continue` that exits the `try` region.

Example:

```java
static int calculate(boolean fail) {
    try {
        if (fail) {
            throw new IllegalStateException("calculation failed");
        }
        return 42;
    } finally {
        audit();
    }
}
```

`audit()` must run before the method returns `42` or before the exception propagates to the caller.

### 5.2 Compilers Typically Duplicate `finally` Code Along Exit Paths

The JVM has no dedicated opcode named `finally`. Compilers typically convert `finally` into ordinary bytecode and a catch-all exception handler to cover exception-throwing paths.

For the `calculate` example, a simplified structure can be pictured as:

```text
try_body:
    ... check fail ...
    ... create and throw exception if fail ...
    bipush 42
    istore result
    invokestatic audit       // finally on normal return path
    iload result
    ireturn

exception_handler:
    astore exception
    invokestatic audit       // finally on exception path
    aload exception
    athrow
```

Actual bytecode may contain multiple copies of the cleanup block for `return`, `break`, or `continue` paths; compilers can also organize handlers differently. Offsets and local variable counts depend on compiler version, optimization level, and method structure.

### 5.3 Exception Table for Abrupt `finally` Paths

The compiler can generate an exception table entry covering the `try` body with `catch_type = 0` (`any` handler). The handler saves the exception, executes the `finally` code, and then uses `athrow` to rethrow the original exception.

This explains why `javap -c -v` may display an `any` handler even when source code has no `catch (Throwable)`. That handler can be an internal compiler-generated structure implementing `finally`, rather than a catch block written by the developer.

### 5.4 `finally` Can Alter Return Values or Exceptions

If `finally` completes normally, the pending result or exception continues. If `finally` itself executes `return` or throws a new exception, the earlier completion result can be superseded:

```java
static int example() {
    try {
        return 1;
    } finally {
        return 2;
    }
}
```

The method above returns `2`. The `return` in `finally` replaces the pending `return 1`. Similarly, an exception thrown from `finally` can mask an exception being thrown from `try`. This is why you should avoid `return`, `break`, or `continue` inside `finally` and prevent cleanup code from throwing unhandled exceptions.

### 5.5 `finally` Does Not Run Under Every Process Termination Mode

`finally` is a Java control-flow mechanism, not an operating system hook. The JVM cannot guarantee it runs when:

- The program calls `Runtime.getRuntime().halt(...)`.
- The process is forcibly terminated by the operating system, such as `SIGKILL` on Unix/Linux.
- The JVM crashes, power is lost, or the execution environment stops abruptly.

`System.exit(...)` initiates JVM shutdown; it does not make active frames unwind through `finally` like a normal return. Shutdown hooks may run during an orderly shutdown, but that is a different mechanism from `finally`.

### 5.6 Difference from try-with-resources

Try-with-resources also closes resources automatically upon exiting a block, yet it has its own exception handling rules:

```java
try (var input = Files.newInputStream(path)) {
    read(input);
}
```

The compiler emits bytecode calling `close()` along appropriate exit paths. If the `try` body throws an exception and `close()` also throws an exception, the exception from the `try` body remains the primary exception; the closing error is attached as a suppressed exception, inspectable via `getSuppressed()`. With a plain `finally`, a new exception thrown from `finally` can replace the propagating exception. This is one reason to prefer try-with-resources for resources implementing `AutoCloseable`.

## 6. Combining synchronized, Exceptions, and finally

A synchronized block can contain `try/finally`, and the compiler must ensure both the monitor and cleanup are handled on appropriate exit paths.

```java
static void update(Object lock) {
    synchronized (lock) {
        try {
            updateState();
        } finally {
            recordAttempt();
        }
    }
}
```

Semantically:

1. The thread acquires `lock`'s monitor before entering the synchronized block body.
2. `updateState()` runs.
3. `recordAttempt()` runs when `try` completes normally or abruptly.
4. As control flow leaves the synchronized block, the monitor is released.
5. If an exception is still propagating, it continues to outer handlers after the monitor has been released.

Compilers may nest exception handlers or emit cleanup branches to ensure the inner `finally` runs before the synchronized block's `monitorexit`. Do not rely on a fixed opcode sequence; inspect the actual exception table and bytecode emitted by the compiler in use.

If `recordAttempt()` throws an exception, that exception can replace an exception propagating from `updateState()`. Even so, the synchronized block's monitor cleanup mechanism must still handle leaving the block and releasing the monitor.

A synchronized method with `finally` follows similar semantics, except method monitor release is managed by the JVM via `ACC_SYNCHRONIZED`; the compiler does not need to emit `monitorexit` for the method's implicit monitor.

## 7. How to Read Bytecode with javap

### 7.1 Compile and View Complete Information

Create a Java file containing a synchronized method, a synchronized block, `try/catch`, and `finally`, then run:

```bash
javac -g Example.java
javap -c -v -p Example
```

Useful options:

| Option | Effect |
|---|---|
| `-c` | Prints bytecode for each method. |
| `-v` | Prints details such as the constant pool, flags, exception table, StackMapTable, and attributes. |
| `-p` | Displays private members as well. |
| `-l` | Displays line number and local variable tables if the class file contains them. |

### 7.2 Checklist When Reading Output

For synchronized methods:

- Locate the method name and `flags`.
- Confirm `ACC_SYNCHRONIZED` is present.
- Determine whether the method is instance or static to know whether the monitor is `this` or the class mirror.
- Do not conclude a method is not synchronized merely because `Code` lacks `monitorenter`.

For synchronized blocks:

- Locate `monitorenter` and `monitorexit` instructions.
- Check which local variable holds the monitor reference.
- Look for an `any` exception table entry to see the monitor-release path upon exceptions.
- Check whether `return`, `goto`, or `athrow` branches pass through cleanup.

For `try/catch/finally`:

- Read exception table entries in order.
- Compare `start_pc`, `end_pc`, and `handler_pc` to determine protected code regions.
- Locate `astore` at the start of the handler and `athrow` if the exception is rethrown.
- Look for repeated cleanup bytecode segments prior to `ireturn`, `areturn`, `return`, `athrow`, or exit branches.
- Read `StackMapTable` when you need to understand how the verifier checks stack and local variable states at handlers.

### 7.3 Do Not Confuse Compiler Bytecode with JIT Machine Code

`javap` reads the class file structure and bytecode stored in `.class`. It does not display JIT machine code currently executing in the Code Cache. If you need to investigate JIT compilation, profiling, or runtime optimizations, use tools such as Java Flight Recorder, JVM compilation logs, or an appropriate profiler.

## 8. Common Errors and Issues

| Symptom | Related Mechanism | Investigation Direction |
|---|---|---|
| Thread waits a long time at a `synchronized` region | Monitor is owned by another thread. | Inspect thread dumps, the contended monitor, and the lock-holding thread's stack trace. |
| `IllegalMonitorStateException` | Thread attempted `monitorexit` or a monitor operation without owning the monitor. | Inspect manual synchronization code, transformed bytecode, or low-level monitor APIs. |
| Deadlock across multiple threads | Threads hold monitors and wait on other monitors in a cycle. | Use thread dumps, find lock-wait cycles, and standardize lock acquisition order. |
| Exception escapes block yet other threads keep waiting | Possible improper monitor cleanup in custom bytecode or native code. | Check exception table and `monitorenter`/`monitorexit` pairs; for valid Java source, the compiler emits cleanup automatically. |
| Unexpected return value | `finally` contains `return` or throws a new exception. | Check all exit paths of `finally`; remove control flow that overwrites results. |
| Original exception is lost | Exception in `finally` masks the propagating exception. | Preserve the original exception, log cleanup errors, or use try-with-resources where appropriate. |
| `javap` does not show `monitorenter` for a synchronized method | Method uses the `ACC_SYNCHRONIZED` flag. | Inspect method access flags with `javap -v`. |

## 9. Key Takeaways

- Synchronized instance methods lock `this`'s monitor; static synchronized methods lock the corresponding `Class` object's monitor.
- Synchronized methods are normally marked with `ACC_SYNCHRONIZED`; monitor acquisition and release are performed by the JVM at method entry and exit.
- Synchronized blocks are typically represented by `monitorenter` and `monitorexit`. Compilers generate handlers to release the monitor when the block terminates abruptly.
- The exception table defines protected bytecode regions, handler locations, and caught exception types. `catch_type = 0` is a catch-all handler, typically shown as `any` in `javap`.
- `athrow` throws an exception; the JVM searches for a matching handler and unwinds stack frames if no handler exists in the current method.
- The JVM has no dedicated opcode for `finally`. Compilers typically emit cleanup bytecode on normal exit paths and a catch-all handler for exception paths.
- `finally` can overwrite a pending return value or exception if it returns or throws a new exception itself.
- `finally` and shutdown hooks are distinct mechanisms; neither is guaranteed to run if a process is forcibly killed.
- Use `javap -c -v -p` to read opcodes, access flags, the exception table, and `StackMapTable` of actual class files.

When analyzing a synchronization or exception bug, trace each control path in bytecode: where the monitor is acquired, where it is released, which region the exception handler protects, and whether cleanup runs before or after an exception continues propagating. That is how you connect Java syntax to the actual behavior executed by the JVM.
