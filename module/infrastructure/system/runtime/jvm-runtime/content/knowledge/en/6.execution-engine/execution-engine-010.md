# Inspecting Frame Information with javap, StackWalker, and Diagnostic Tools

When a Java application fails, hangs, or has a slow method, stack frames show which methods the execution flow is passing through. Each frame is tied to a method invocation and provides the context for the JVM to continue running: local variables, the operand stack, and the method's linking metadata. Reading frames accurately helps trace call paths, pinpoint failure sites, identify contested locks, and connect runtime data back to bytecode.

Three perspectives complement each other:

- **javap** reads method structures and metadata in class files, helping you understand which local slots, operand stack depth, and bytecode offsets a frame requires.
- **StackWalker** inspects the current thread's call stack from inside the program.
- **Thread dumps, JFR, and JDK diagnostic tools** observe stacks across multiple threads or recorded stack traces while the application runs.

These tools answer different questions. javap does not read live frames in a running process; StackWalker does not read a frame's local variables; thread dumps and JFR provide runtime snapshots or execution samples.

## 1. What Is a Stack Frame?

In the JVM model, each method call creates a new frame for the executing thread. The frame exists for the duration of that method's execution and is removed when the method completes normally or exits due to an exception not handled in that method.

A frame has three key parts:

1. **Local variable array:** stores the method's parameters and local variables.
2. **Operand stack:** where instructions fetch operands and place intermediate results.
3. **Link to runtime constant pool:** provides the information needed to resolve symbolic references of the current class.

Each thread has its own execution flow and JVM stack. When method A calls method B, B's frame sits above A's frame. When B returns, B's frame is removed and execution continues in A.

~~~mermaid
flowchart TB
    subgraph T["Call stack of one thread"]
      direction TB
      F3["Frame: Repository.find()"]
      F2["Frame: Service.load()"]
      F1["Frame: Controller.handle()"]
      F0["Frame: Thread.run()"]
      F3 --- F2
      F2 --- F1
      F1 --- F0
    end
    X["Currently executing method"] --> F3
~~~

The diagram shows the call relationship: the top frame is the method currently running or waiting to complete; frames underneath are callers waiting for their callees to return.

Distinguish a **JVM stack frame** from a physical CPU or native thread stack frame. The JVM specification describes frames as an abstract model. JVMs implement them in their own ways; JIT can inline methods, optimize variables, or restructure machine code. Thus, do not assume every Java frame always corresponds to an independent native memory region with a fixed layout.

For native methods, how execution state is stored and managed depends on the JVM implementation. Thread dumps can show both Java frames and native frames to aid investigation of calls crossing JNI boundaries or native libraries.

## 2. Reading Static Frame Information with javap

javap does not display a running process's call stack. It disassembles class files to show a method's bytecode, local slot count, operand stack depth, and metadata usable for interpreting a frame when that method executes.

Create an example:

~~~java
package com.example;

public class OrderService {
    private int tax(int amount) {
        return amount / 10;
    }

    public int calculate(int amount) {
        int total = amount + tax(amount);
        return total;
    }
}
~~~

Compile and retain debug information:

~~~shell
javac -g -d build/classes src/com/example/OrderService.java
~~~

Inspect the class:

~~~shell
javap -classpath build/classes -c -p -l -s -v com.example.OrderService
~~~

Common options:

| Option | Information |
|---|---|
| -c | Bytecode instructions of each method |
| -p | Includes private methods and fields |
| -l | LineNumberTable and LocalVariableTable if present |
| -s | Field and method descriptors |
| -v | Constant pool, Code attribute, exception table, StackMapTable, and other metadata |

Inside a method's Code section, you may see:

~~~text
public int calculate(int);
  descriptor: (I)I
  Code:
    stack=2, locals=3, args_size=2
       0: aload_0
       1: iload_1
       2: aload_0
       3: iload_1
       4: invokespecial #...  // tax:(I)I
       7: iadd
       8: istore_2
       9: iload_2
      10: ireturn
    LineNumberTable:
      line 9: 0
      line 10: 8
    LocalVariableTable:
      Start  Length  Slot  Name
          0      11     0  this
          0      11     1  amount
          9       2     2  total
~~~

This is an abbreviated illustrative output. Offsets, lengths, and instruction ordering by the compiler can vary by JDK version or compilation flags.

### 2.1. Understanding max_stack, max_locals, and args_size

- max_stack is the maximum operand stack depth required by the method.
- max_locals is the number of slots in the local variable array.
- args_size reflects parameter slot count, including this in instance methods.

In the example, calculate(int amount) is an instance method:

| Slot | Content |
|---:|---|
| 0 | this |
| 1 | amount |
| 2 | total once stored |

Hence the example output needs locals=3 to hold three slots. When reading real output, rely on the locals value emitted by the compiler. long and double types occupy two slots in the local variable array; slots can be reused by the compiler for variables whose live ranges do not overlap.

### 2.2. Reading LineNumberTable and LocalVariableTable

LineNumberTable maps bytecode offsets (BCI) to source line numbers. For example, line 10: 8 means the instruction at offset 8 maps to line 10 per compiler-recorded metadata.

LocalVariableTable provides variable names, descriptors, slots, and offset ranges where variables are active. This table is present only when the class file was compiled with appropriate debug information. If the table is absent, the JVM still uses local slots; tools simply cannot retrieve source variable names from the class file.

One Java line can compile into multiple instructions. Multiple instructions can also map to the same line. Therefore, line numbers in a stack trace serve as a locator clue, not proof that only a single instruction executed on that line.

### 2.3. Connecting a Frame to Its Bytecode Index

A running frame has a corresponding bytecode position in the method. StackWalker.StackFrame.getByteCodeIndex() can provide the frame's BCI. Matching the BCI against javap -c helps identify the instruction near the execution point; cross-referencing LineNumberTable locates the source line.

Matching is accurate only when inspecting the exact class file version loaded by the process. If a JAR was replaced after process startup, if a class loader loaded another version, or if an agent instrumented the class, the file on disk may not match the bytecode in memory.

## 3. Observing the Current Call Stack with StackWalker

StackWalker was introduced in Java 9. This API lets Java code inspect the current thread's stack trace without constructing an exception to capture the stack.

Example printing frames of the calling thread:

~~~java
import java.lang.StackWalker;

public final class StackInspector {
    private static final StackWalker WALKER = StackWalker.getInstance();

    private StackInspector() {}

    public static void printCurrentStack() {
        WALKER.walk(frames -> {
            frames.limit(20).forEach(frame ->
                System.out.printf(
                    "%s.%s (%s:%d, bci=%d)%n",
                    frame.getClassName(),
                    frame.getMethodName(),
                    frame.getFileName(),
                    frame.getLineNumber(),
                    frame.getByteCodeIndex()
                )
            );
            return null;
        });
    }
}
~~~

walk takes a function processing a stream of StackFrame objects. This stream is valid only inside the walk callback; consume it within the callback and do not save the stream for later use. Use limit to cap frame count when only the nearest callers are needed, reducing the cost of walking deep stacks.

Useful methods on StackFrame:

| Method | Meaning |
|---|---|
| getClassName() | Name of the class declaring the method |
| getMethodName() | Method name |
| getFileName() | Source file name if available |
| getLineNumber() | Source line number if determinable; may be negative if unavailable |
| getByteCodeIndex() | Bytecode offset of the frame; may be unavailable for some frames |
| isNativeMethod() | Indicates whether the frame represents a native method |
| toStackTraceElement() | Converts to a StackTraceElement |

getDescriptor() was added in Java 10 and is helpful for distinguishing overloads with the same name. getDeclaringClass() requires creating StackWalker with the RETAIN_CLASS_REFERENCE option.

~~~java
import java.lang.StackWalker;
import java.util.Set;

public final class DetailedStackInspector {
    private static final StackWalker WALKER =
        StackWalker.getInstance(Set.of(StackWalker.Option.RETAIN_CLASS_REFERENCE));

    public static void printFrames() {
        WALKER.walk(frames -> {
            frames.limit(15).forEach(frame -> {
                Class<?> declaringClass = frame.getDeclaringClass();

                System.out.printf(
                    "%s.%s%s | module=%s | line=%d | bci=%d%n",
                    declaringClass.getName(),
                    frame.getMethodName(),
                    frame.getDescriptor(),
                    declaringClass.getModule().getName(),
                    frame.getLineNumber(),
                    frame.getByteCodeIndex()
                );
            });
            return null;
        });
    }
}
~~~

The second example uses getDescriptor(), thus requiring JDK 10 or later. The base StackWalker API has been available since JDK 9.

### 3.1. Choosing Which Frames to Display

By default, StackWalker hides certain internal frames, such as reflection-related frames or JVM hidden frames. You can adjust this with options:

| Option | Effect |
|---|---|
| RETAIN_CLASS_REFERENCE | Allows retrieving the Class object from a frame via getDeclaringClass() |
| SHOW_REFLECT_FRAMES | Additionally shows reflection frames |
| SHOW_HIDDEN_FRAMES | Shows hidden frames normally filtered by default |

Example:

~~~java
StackWalker walker = StackWalker.getInstance(
    Set.of(StackWalker.Option.SHOW_REFLECT_FRAMES)
);
~~~

Enable internal frames only when investigations need to inspect call paths through reflection or runtime internals. Otherwise, they lengthen the stack and obscure business call paths.

### 3.2. Getting the Immediate Caller

When a utility needs to know which class called it, you can skip the utility's own frame:

~~~java
private static final StackWalker WALKER = StackWalker.getInstance();

static String findCallerClassName() {
    return WALKER.walk(frames ->
        frames.skip(1)
              .findFirst()
              .map(StackWalker.StackFrame::getClassName)
              .orElse("<unknown>")
    );
}
~~~

In the example, the first frame is the method containing the walk call; skip(1) skips that method to obtain the caller. If wrapper methods or helpers are added, adjust the skip count to match the actual call path. Do not rely on a hardcoded frame offset as a stable contract across code versions.

StackWalker.getCallerClass() can also be used in certain scenarios to get the direct caller, though it imposes invocation constraints and does not replace stack walking when multiple frames are needed.

### 3.3. Limitations of StackWalker

StackWalker inspects the stack of the calling thread. The API does not allow:

- Reading local variable values in each frame.
- Reading a frame's operand stack.
- Modifying the instruction pointer or mutating active frames.
- Directly walking the stack of another thread.
- Recovering exact native frame details or optimized-away state.

To inspect local variable values and step through execution, use a debugger via JDWP/JDI. To observe other threads, use thread dumps, JFR, or appropriate thread management APIs.

## 4. Comparing StackWalker, Throwable, and Thread.getStackTrace

Multiple Java APIs can return stack traces, with different scopes and overhead.

| Mechanism | Scope | Characteristics |
|---|---|---|
| StackWalker | Current thread | Walks frames as a stream; can limit frame count and choose options |
| new Throwable().getStackTrace() | Stack at Throwable construction time | Creates a Throwable object and retrieves a StackTraceElement array |
| Thread.currentThread().getStackTrace() | Current thread | Returns a StackTraceElement array |
| Thread.getAllStackTraces() | Multiple threads | Captures stack snapshots of threads supported by the API |

Example using Throwable:

~~~java
StackTraceElement[] trace = new Throwable("diagnostic").getStackTrace();

for (StackTraceElement frame : trace) {
    System.out.printf(
        "%s.%s (%s:%d)%n",
        frame.getClassName(),
        frame.getMethodName(),
        frame.getFileName(),
        frame.getLineNumber()
    );
}
~~~

Throwable is usually appropriate when an exception is genuinely part of error handling. Do not continuously construct exceptions on hot paths just to grab stack traces, since stack capture carries overhead.

StackWalker fits selective inspection, such as retrieving only the caller or top few frames. Thread dumps fit investigating the state of many threads concurrently.

## 5. Reading Thread Dumps to Analyze Frames Across Many Threads

A thread dump is a point-in-time snapshot of thread states. It typically includes thread names, thread states, stack frames, monitor or lock information, and other runtime details.

On HotSpot, you can take a thread dump with:

~~~shell
jcmd <pid> Thread.print
~~~

Include lock information:

~~~shell
jcmd <pid> Thread.print -l
~~~

Or:

~~~shell
jstack -l <pid>
~~~

jcmd is usually a convenient choice to request diagnostics from a running HotSpot process. The tool requires appropriate process access permissions; use a matching JDK and an account with permissions compatible with the target process.

Illustrative thread dump snippet:

~~~text
"worker-3" #42 prio=5 os_prio=0 tid=0x... nid=0x... waiting on condition
   java.lang.Thread.State: WAITING (parking)
        at jdk.internal.misc.Unsafe.park(Native Method)
        at java.util.concurrent.locks.LockSupport.park(LockSupport.java:...)
        at java.util.concurrent.locks.AbstractQueuedSynchronizer.acquire(...)
        at java.util.concurrent.ThreadPoolExecutor.getTask(...)
        at java.util.concurrent.ThreadPoolExecutor.runWorker(...)
        at java.util.concurrent.ThreadPoolExecutor$Worker.run(...)
        at java.lang.Thread.run(...)
~~~

Read from top to bottom: top frames show where the thread is stopped or waiting; lower frames are callers. Here, the worker is waiting to pull a task from a thread pool. A WAITING (parking) state does not automatically indicate an error; idle workers normally wait for tasks this way.

### 5.1. Thread States to Distinguish

| State | Common practical meaning |
|---|---|
| RUNNABLE | Executing in the JVM or waiting for OS resources like CPU; some native/I/O operations can also appear in this state |
| BLOCKED | Waiting to acquire a monitor lock to enter a synchronized block/method |
| WAITING | Waiting for another thread to perform an action, without a timeout |
| TIMED_WAITING | Waiting with a timeout, such as sleep, timed wait, or timed park |
| TERMINATED | Thread has finished; thread dumps normally focus on live threads |

Do not conclude a thread is hung merely from seeing WAITING or TIMED_WAITING. Inspect the waiting method, associated lock or condition, and the state of other threads.

### 5.2. Finding Deadlocks and Lock Contention

When a thread is in BLOCKED state, inspect the top frame leading into the synchronized region and the monitor it is waiting on. In thread dumps with lock information, look for waiting to lock and locked lines.

A deadlock typically forms a cycle:

- Thread A holds lock L1 and waits for L2.
- Thread B holds lock L2 and waits for L1.

HotSpot can detect and print a Found one Java-level deadlock section. If a dump does not clearly show a cycle yet, take multiple thread dumps spaced briefly apart to see whether states change.

You can also inspect programmatically using ThreadMXBean:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class ThreadDiagnostics {
    public static void inspect() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        ThreadInfo[] infos = bean.dumpAllThreads(true, true);
        for (ThreadInfo info : infos) {
            if (info != null) {
                System.out.println(info);
            }
        }

        long[] deadlocked = bean.findDeadlockedThreads();
        if (deadlocked != null) {
            System.out.println("Deadlocked thread ids:");
            for (long id : deadlocked) {
                System.out.println(id);
            }
        }
    }
}
~~~

dumpAllThreads(true, true) additionally requests monitor and ownable synchronizer details if supported by the JVM. Taking dumps incurs cost and permissions may be restricted; do not invoke it continuously inside request-handling paths.

ThreadMXBean is a JVM thread management facility. Support and observability for virtual threads may vary by JDK version and API; when an application uses many virtual threads, verify that the target JDK's dump/JFR tools can display them.

## 6. Using Java Flight Recorder to Observe Stacks Over Time

A thread dump is a single-instant snapshot. If an issue occurs transiently or you need to see which methods consume CPU over a window of time, Java Flight Recorder (JFR) can provide a sequence of events with stack traces.

JFR can record event types such as:

- Execution samples: stack samples of executing threads.
- Thread park and monitor contention: lock wait or contention times.
- Allocation samples: sampled allocation activity.
- Exception events: exception events per recording configuration.
- GC and safepoint events: relevant runtime activity.

Example starting a 60-second recording:

~~~shell
jcmd <pid> JFR.start name=frame-diagnosis settings=profile duration=60s filename=frame-diagnosis.jfr
~~~

Once the recording finishes:

~~~shell
jfr summary frame-diagnosis.jfr
jfr print --events jdk.ExecutionSample frame-diagnosis.jfr
~~~

Specific events and options depend on JDK version and recording settings. Check available events with the jfr tool from the exact JDK. JFR is generally designed for low overhead, though duration and settings should still be chosen carefully for production.

Execution samples are sampled data, not an exhaustive list of every method invocation. A method appearing frequently in samples may consume substantial CPU time or lie on a hot execution path, yet exact invocation counts cannot be inferred from sample counts alone.

JFR helps answer:

- Which threads spend significant time in a call path?
- Which methods appear frequently in execution samples?
- Are there abnormal monitor wait or park durations?
- Which stacks are associated with allocation or exception events?
- During which time window did the issue occur?

## 7. Combining All Three Perspectives When Investigating a Method

Suppose an OrderService.calculate() API becomes slow in production under high load. You can investigate in sequence:

1. **Identify the actual class file:** locate the exact JAR, build version, and relevant class loader.
2. **Use javap:** inspect calculate() with javap -c -l -p -v; check instructions, descriptors, BCIs, line numbers, and method calls.
3. **Use StackWalker:** add selective diagnostics in the current thread to log call paths when a condition is met.
4. **Capture thread dumps:** when the API slows down or stalls, run jcmd <pid> Thread.print -l to see whether threads are running, waiting, or blocked.
5. **Record JFR:** if the issue is hard to catch in a snapshot, capture a short recording with execution samples and lock events.
6. **Correlate timing and frames:** connect method names, classes, line numbers, and call paths across data sources.
7. **Test hypotheses:** determine whether the bottleneck is CPU, locks, I/O, pool exhaustion, or slow dependencies before changing code.

Example correlation table:

| Source | Information obtained | Question to answer |
|---|---|---|
| javap -c -l -v | BCI, instructions, line table, local slots | How did the compiler represent the method? |
| StackWalker | Class, method, descriptor, line, BCI of current thread | What is the current call path? |
| Thread dump | Stacks and states of many threads | Are threads running, waiting, or contending on locks? |
| JFR | Stack samples and events over time | Which call paths consume time or experience contention? |
| JDI Debugger | Local variable values and frame state when paused | What was the exact data at the failure point? |

No single tool replaces all others. Combining them avoids over-interpreting a single snapshot or stack trace line.

## 8. Distinguishing Java Frames, Native Frames, and Optimized Frames

A stack trace does not always show every machine-level execution detail.

- **Java frame:** represents a running Java method or one along the call path.
- **Native frame:** represents a native call or code outside Java bytecode.
- **Reflection/hidden frame:** may be filtered in standard stacks; StackWalker has options to display them when needed.
- **JIT-related frame:** methods can be inlined or optimized; the JVM can reconstruct logical frame information for exceptions, stack traces, or deoptimization.

JIT can inline a small method into its caller. Thus, the logical stack exposed by the JVM can contain an inlined method even without a separate corresponding native call. Conversely, some internal frames may be hidden for readability.

When analyzing a stack trace, treat it as the call-path representation the JVM provides at observation time. If you need to investigate native code or JIT compilation, combine JFR, compilation logs, and appropriate profilers; javap describes only class-file bytecode.

## 9. Common Mistakes When Reading Frames and Diagnostic Tools

| Misconception | Accurate understanding |
|---|---|
| javap shows running frames | javap reads class files; runtime frames require StackWalker or diagnostic tools |
| BCI is a source line number | BCI is the instruction offset within a method; use LineNumberTable to map it |
| LocalVariableTable always exists | This metadata can be absent if not compiled with debug info |
| StackWalker can read local variables | StackWalker provides only frame metadata, not local variable values |
| Every WAITING thread is hung | Idle workers or threads waiting on conditions normally sit in WAITING state |
| A single thread dump proves a deadlock | Multiple snapshots and lock-relationship analysis may be required |
| Execution samples equal method call counts | Samples are time-based samples, not exact invocation counters |
| Stack traces always reflect every native call | JIT, inlining, hidden frames, and native boundaries make representations differ from source call graphs |

## 10. Practice Workflow

You can practice using a program with multiple call layers:

~~~java
public class FrameDemo {
    static void repository() {
        StackInspector.printCurrentStack();
    }

    static void service() {
        repository();
    }

    public static void main(String[] args) {
        service();
    }
}
~~~

Steps:

1. Compile the program with javac -g.
2. Run javap -c -l -p -v on FrameDemo and StackInspector.
3. Record descriptors, BCIs, and LineNumberTable entries for the methods.
4. Run the program and observe the stack printed by StackWalker.
5. Add a worker thread waiting in an executor and take a thread dump with jcmd.
6. Create a short JFR recording and inspect execution samples.
7. Cross-reference class/method names and line numbers across javap output, StackWalker, thread dumps, and JFR.

When comparing, ensure all tools examine the same build. If running from a JAR, pass the exact JAR on the classpath; if using custom class loaders, verify the actual class source. Record the JDK version and capture timestamps to avoid mixing data from different runs.

## 11. Key Takeaways

- A frame is the context of a method invocation, containing a local variable array, operand stack, and link to the runtime constant pool.
- javap -c -l -v inspects bytecode, BCI, the Code attribute, and metadata needed to understand frames.
- StackWalker inspects the current thread's stack; the stream must be consumed inside the callback and can be depth-limited.
- RETAIN_CLASS_REFERENCE, SHOW_REFLECT_FRAMES, and SHOW_HIDDEN_FRAMES control which frame details are retained or displayed.
- Thread dumps show states and call stacks across many threads; jcmd <pid> Thread.print -l is a useful command on HotSpot.
- JFR captures stack samples and runtime events over time, helpful when a single snapshot is insufficient.
- To inspect local variable values, use a debugger/JDI; StackWalker and javap do not provide that data.
- Always verify matching artifacts, JDKs, class loaders, and capture timestamps before drawing conclusions.

When a method fails or slows down unexpectedly, use javap to understand its bytecode and metadata, StackWalker to inspect the local call path, and thread dumps or JFR to determine what is happening across the process's threads. Combining these views turns stack frames into actionable evidence for runtime diagnostics.
