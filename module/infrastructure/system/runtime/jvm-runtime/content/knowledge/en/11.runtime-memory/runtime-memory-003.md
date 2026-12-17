# Program Counter and Per-Thread Execution State

## 1. Why Does Each Thread Need Its Own Program Counter?

A Java process can execute multiple threads concurrently. Each thread may be executing a different method, at a different position within a method, or waiting on a condition to proceed. The JVM needs to track each thread's execution position so it knows where to resume a thread, which method is currently active, and which instruction will be processed next.

That information is modeled by the **program counter (PC) register**. According to the JVM Specification, each JVM thread has its own PC register. When a thread is executing a non-native Java method, the PC register represents the address of the JVM instruction currently being executed. If the current method is native, the value of the JVM's PC register is specified as undefined.

The key point is that the PC belongs to each thread's private state. Two threads can execute the same method simultaneously at two different execution positions. If there were only a single shared PC for the entire JVM, one thread would overwrite another thread's position and the JVM could not correctly resume a thread after switching execution.

Four concepts commonly lumped together under the term "program counter" must be distinguished:

- **JVM PC register:** the private runtime data area per JVM thread in the specification model.
- **Bytecode index (BCI):** the positional offset within a method's bytecode array; Java tools often use BCI to describe logical instruction position.
- **Native program counter:** the currently executing machine instruction location inside compiled native code or native libraries.
- **CPU instruction pointer:** a hardware register on the CPU, such as RIP on x86-64 or PC on ARM.

These concepts are related but not identical. The JVM may interpret bytecode or run JIT-generated machine code; how the execution position is represented internally depends on the implementation.

## 2. The PC Register in the JVM Runtime Model

### 2.1. Specification-level definition

The JVMS describes the PC register as a private runtime data area for each JVM thread. At any point, a JVM thread executes the code of a single current method. If that method is not native, the PC register contains the address of the JVM instruction currently being executed. If the method is native, the value of the PC register is undefined by the specification.

This yields a straightforward model:

- Each thread has a current execution position.
- That position is tied to the method the thread is currently executing.
- When a thread invokes another method, the invoked method becomes the current method.
- The state of the calling method is saved in its corresponding frame so the thread can return after the called method completes.

The PC register is not a Java variable that an application can directly read or assign. Java provides no standard API to obtain the address of the currently executing instruction. Diagnostic tools usually represent this position indirectly via method, line number, bytecode index, stack frames, or native stacks.

### 2.2. The PC register is per-thread private data

Suppose two threads call the same method:

```java
static void processOrder(Order order) {
    validate(order);
    calculateTotal(order);
    persist(order);
}
```

At the same point in time:

- Thread order-101 may be inside `calculateTotal`.
- Thread order-102 may be waiting inside `persist`.
- Thread order-103 may be executing `validate`.

Each thread has its own stack and PC, even though they execute the same class's bytecode. Threads can share the heap, objects, and method code, yet their execution positions remain independent.

```mermaid
flowchart TB
    subgraph JVM["A JVM process"]
      subgraph T1["JVM thread: order-101"]
        P1["Private PC: calculateTotal"]
        S1["Private stack: processOrder → calculateTotal"]
      end
      subgraph T2["JVM thread: order-102"]
        P2["Private PC: persist / waiting on I/O"]
        S2["Private stack: processOrder → persist"]
      end
      subgraph T3["JVM thread: order-103"]
        P3["Private PC: validate"]
        S3["Private stack: processOrder → validate"]
      end
      H["Shared heap and objects"]
      C["Shared class metadata / method code"]
    end
    T1 --> H
    T2 --> H
    T3 --> H
    T1 --> C
    T2 --> C
    T3 --> C
```

The diagram highlights the division of state: stacks and PCs belong to individual threads; the heap and class metadata are shared in the runtime model. Synchronization is still required whenever multiple threads concurrently read or mutate shared objects.

### 2.3. The PC register is not the state of the entire thread

The PC answers the question "where in execution is the thread?". It does not completely answer questions such as:

- Is the thread running on a CPU or waiting to be scheduled onto a CPU?
- Is the thread waiting on a monitor, condition, I/O, or timer?
- Does the thread hold any locks?
- How much CPU is the thread consuming?
- Is the thread waiting for another thread to finish?

Those details require combining `Thread.State`, thread dumps, lock information, JFR, and operating system metrics.

## 3. Relationship Between the PC Register and JVM Stack Frames

### 3.1. Each method invocation creates its own execution state

A thread's JVM stack stores frames corresponding to active method invocations. When a method is invoked, its frame is created; when the method exits normally or via an exception, the frame is popped from the stack according to execution rules.

A frame typically contains:

- **Local variables:** parameters and local variables of the method.
- **Operand stack:** where bytecode pops, pushes, and manipulates intermediate values.
- **Reference to runtime constant pool:** supports dynamic linking and operations requiring class symbol/constant information.

Each thread has its own JVM stack. When method A calls method B, B's frame sits on top of A's frame. B becomes the current method; when B returns, the thread resumes at the position after the call site in A.

### 3.2. How do the PC and frames work together?

The PC only describes the thread's current execution position, whereas frames retain the state needed for the active method and preceding caller methods.

For example:

```java
static int calculate(int quantity, int unitPrice) {
    int subtotal = multiply(quantity, unitPrice);
    return applyTax(subtotal);
}

static int multiply(int left, int right) {
    return left * right;
}

static int applyTax(int subtotal) {
    return subtotal + subtotal / 10;
}
```

When `calculate` calls `multiply`:

1. `calculate`'s frame retains its local variables and necessary state.
2. The JVM creates a frame for `multiply`.
3. The thread's PC represents the execution position inside the current method `multiply`.
4. When `multiply` returns, its frame terminates.
5. The thread resumes at the position following the call to `multiply` inside `calculate`.

When `calculate` calls `applyTax`, another frame is used for that method. The PC again represents the corresponding current execution position.

The PC register is not a list of all positions of every method in the call stack. Caller frames retain their own state; stack-walking tools combine frames, method metadata, and runtime info to reconstruct the call path.

### 3.3. A stack frame is not the same as a heap object

A frame belongs to the thread's stack and has a lifetime tied to the method invocation. Objects created with the `new` operator are typically managed on the heap and can be referenced by multiple threads.

For example:

```java
static void handle() {
    Request request = new Request();
    process(request);
}
```

The local variable `request` is a reference within the method's frame state. The `Request` object is an object managed on the heap under the Java model. If the method ends but the reference has been stored in a shared structure, the object can continue to live on.

The JIT may optimize allocations using escape analysis and scalar replacement, so not every `new` expression produces a physical heap allocation in the final machine code. However, that optimization does not change the semantic model of the program.

## 4. From Bytecode Index to the Currently Executing Instruction

### 4.1. Where is a method's bytecode stored?

After compilation, a Java method is represented by bytecode inside a class file. A method with a bytecode body (not abstract or native) has a `Code` attribute containing the bytecode array, max stack, max locals, exception table, and related information.

You can inspect bytecode using:

```bash
javac Counter.java
javap -c -l Counter
```

Example source:

```java
public final class Counter {
    public int next(int current) {
        int result = current + 1;
        return result;
    }
}
```

Illustrative bytecode might look like:

```text
public int next(int);
  Code:
     0: iload_1
     1: iconst_1
     2: iadd
     3: istore_2
     4: iload_2
     5: ireturn
```

The numbers 0, 1, 2... are bytecode indices (BCI), i.e., offsets inside the method's bytecode array. BCI helps tools describe a logical position within a method. It is not a physical CPU memory address.

### 4.2. BCI is not a line number

A single source line can correspond to multiple bytecode instructions. Conversely, the compiler may optimize or rearrange code, making source-line mapping non-trivial.

A class file may contain a `LineNumberTable` to map BCI back to source line numbers. If compiled without debug metadata or if source no longer matches the running class file, line numbers may be `-1`, inaccurate, or absent.

| Concept | Unit / meaning | Example |
|---|---|---|
| Source line | Line in a `.java` file | Line 42 |
| BCI | Offset in the method's bytecode array | BCI 5 |
| Native PC | Machine instruction address in compiled code area | Address in code cache |
| CPU instruction pointer | Machine instruction location of native thread on CPU | RIP or PC |

Do not rely on line numbers in a stack trace to deduce the exact bytecode instruction or native address currently running.

### 4.3. Observing logical position with StackWalker

Since Java 9, `StackWalker` provides an API to traverse the current Java stack. `StackFrame` can provide class name, method name, file, line number, and bytecode index when the runtime has the relevant information.

```java
import java.lang.StackWalker;

public final class StackLocation {
    private static final StackWalker WALKER =
        StackWalker.getInstance(StackWalker.Option.RETAIN_CLASS_REFERENCE);

    public static void printCurrentStack() {
        WALKER.walk(frames -> {
            frames.limit(12).forEach(frame -> System.out.printf(
                "%s.%s bci=%d line=%d%n",
                frame.getClassName(),
                frame.getMethodName(),
                frame.getByteCodeIndex(),
                frame.getLineNumber()
            ));
            return null;
        });
    }
}
```

`getByteCodeIndex()` returns the logical bytecode position according to stack frame information provided by the JVM; it is not the native PC or a CPU register. For frames without an applicable bytecode position, the value may be undefined. Avoid calling `StackWalker` repeatedly on hot paths because stack walking incurs overhead.

## 5. Native Code and JIT Alter How the PC Is Represented

### 5.1. Interpreter

When the JVM interprets bytecode, the interpreter executes JVM instructions sequentially. The implementation must maintain state to track the current bytecode instruction and corresponding frame state.

At the specification level, the PC register represents the JVM instruction position. How the interpreter stores that position—for example in a machine register, frame structure, or internal state—depends on the implementation.

### 5.2. JIT-compiled code

When a method becomes sufficiently hot, the JIT compiler can compile its bytecode into machine code. The CPU then executes native instructions in the compiled code region rather than having the interpreter dispatch each bytecode.

While compiled code is running:

- The CPU instruction pointer points to the current machine instruction.
- The JVM needs metadata to map machine code addresses back to the Java method, BCI, and appropriate Java state.
- Stack walkers, profilers, and debuggers use that metadata to display the logical call stack.
- A single compiled method may contain code from multiple Java methods due to inlining.

Thus, the "PC of a JVM thread" at the specification level must not be conflated with a simple CPU address that an application can read directly. On HotSpot, diagnostic tools can combine the native PC, code cache metadata, and debug scopes to infer the Java location.

### 5.3. Inlining and multiple logical frames in one physical frame

Suppose:

```java
static int outer(int value) {
    return inner(value) + 1;
}

static int inner(int value) {
    return value * 2;
}
```

The JIT may inline `inner` into `outer`. The CPU executes an optimized region of machine code; there is not necessarily a separate physical frame for `inner`. Nevertheless, the JVM can retain metadata so that stack traces or profilers display the logical frame of `inner`.

This explains why a Java stack trace can list a method that does not exist as an independent physical frame at the moment of observation. A stack trace shows the logical call path reconstructed by the runtime, not a raw snapshot of the CPU stack.

### 5.4. Deoptimization restores Java state

If a JIT optimization assumption ceases to hold, the JVM can deoptimize compiled code or an active activation. The runtime uses metadata to restore the logical method, BCI, local state, operand stack, and needed objects.

Deoptimization does not mean the method restarts from the beginning. The JVM restores state at the appropriate point to continue under Java semantics. After deoptimization, a stack walker can observe reconstructed interpreter frames.

Consequently, the logical position shown by a stack trace can remain consistent from a program standpoint even when physical execution transitions from compiled code to the interpreter or another compiled version.

## 6. The PC Register and Thread.State

### 6.1. What does Thread.State describe?

Java provides `Thread.State` to represent a thread's lifecycle or waiting state. The values include:

| State | Meaning |
|---|---|
| NEW | Thread has been created, but `start()` has not yet been called |
| RUNNABLE | Thread is executing in the JVM or ready/waiting for an OS resource such as CPU |
| BLOCKED | Thread is waiting to acquire an intrinsic monitor lock |
| WAITING | Thread is waiting indefinitely for another thread to perform an action |
| TIMED_WAITING | Thread is waiting for a bounded period of time |
| TERMINATED | Thread has completed execution |

`Thread.State` does not reveal the exact instruction pointer. A `RUNNABLE` thread might be actively running on a CPU or waiting for the scheduler to allocate CPU time. Thus, this state alone is insufficient to conclude whether a thread is consuming CPU.

### 6.2. PC when a thread is blocked or waiting

A thread does not need to be actively running on a CPU to have a logical execution position. When a thread calls `Object.wait()`, `Thread.sleep()`, `Thread.join()`, or `LockSupport.park()`, it can transition into a waiting state.

For example:

```java
synchronized (lock) {
    lock.wait();
}
```

While the thread is waiting inside `wait()`, it does not advance through bytecode after the call until notified or interrupted and it reacquires the monitor per `Object.wait()` rules. Its logical position on the stack can still be shown by tools as being inside the waiting method.

A thread that is `BLOCKED` waiting for an intrinsic monitor typically appears at a method entering a `synchronized` block/method or attempting to acquire a monitor. A thread waiting on a `ReentrantLock` may be parked via library mechanisms and is typically shown as `WAITING`, not necessarily `BLOCKED`.

### 6.3. RUNNABLE does not mean executing on a core

`RUNNABLE` is a broad Java state. It does not distinguish clearly among:

- Currently executing on a CPU.
- Ready but waiting for the scheduler.
- Inside certain native operations or OS resource waits where the JVM still reports `RUNNABLE`.

If you need to determine whether a thread is consuming CPU, compare per-thread CPU time, inspect JFR, or use OS tools. A stack trace only tells you the logical position captured at sample time; it is not a CPU utilization measurement.

## 7. How Do Thread Dumps Reveal Execution Position?

### 7.1. Capturing a thread dump

With HotSpot, you can use:

```bash
jcmd <pid> Thread.print -l
```

Or:

```bash
jstack -l <pid>
```

A thread dump typically contains:

- Thread name and thread ID.
- Java state such as `RUNNABLE`, `WAITING`, `TIMED_WAITING`, `BLOCKED`.
- The thread's Java stack trace.
- Monitors/locks awaited or held within what the tool supports.
- Some native or runtime details depending on the JVM.

The topmost stack frame is usually the closest Java location observed by the stack walker. However, a thread dump is not an instruction-by-instruction log and usually does not show the raw CPU PC for every thread.

### 7.2. Reading the stack to understand the logical PC

Example abbreviated thread dump:

```text
"worker-17" #42 prio=5 os_prio=0 tid=0x... nid=0x... waiting on condition
   java.lang.Thread.State: WAITING (parking)
        at jdk.internal.misc.Unsafe.park(Native Method)
        at java.util.concurrent.locks.LockSupport.park(LockSupport.java:...)
        at java.util.concurrent.CountDownLatch.await(CountDownLatch.java:...)
        at com.acme.Worker.awaitSignal(Worker.java:58)
        at com.acme.Worker.run(Worker.java:31)
```

We can infer:

- The thread is waiting, not continuously spinning in computation.
- The stack shows the call path leading to `CountDownLatch.await`.
- The closest application code location is `Worker.awaitSignal`.
- We need to locate the other thread responsible for counting down the latch or releasing the wait condition.

From a single dump alone, you cannot deduce how long the thread has been waiting, how much CPU it consumed beforehand, or the exact CPU PC address.

### 7.3. Taking multiple snapshots

A thread dump is an instantaneous snapshot. For intermittent incidents or suspected deadlocks, take multiple dumps spaced over a short interval:

```bash
jcmd <pid> Thread.print -l > thread-1.txt
jcmd <pid> Thread.print -l > thread-2.txt
jcmd <pid> Thread.print -l > thread-3.txt
```

Compare:

- Does the thread keep the exact same stack across multiple snapshots?
- Does the stack position advance?
- Is the thread continuously waiting on the same monitor/condition?
- Does the lock owner change?
- Are multiple threads blocked by the same dependency?

An unchanged stack may represent a valid wait, or it may indicate a deadlock or a stuck task. Inspect lock state, timing, application logs, and related threads before concluding.

## 8. Observing Stack and State via Java APIs

### 8.1. Thread.getState() and Thread.getStackTrace()

You can retrieve a thread's state and stack:

```java
static void inspect(Thread thread) {
    System.out.println("Thread: " + thread.getName());
    System.out.println("State: " + thread.getState());

    for (StackTraceElement frame : thread.getStackTrace()) {
        System.out.printf(
            "  %s.%s(%s:%d)%n",
            frame.getClassName(),
            frame.getMethodName(),
            frame.getFileName(),
            frame.getLineNumber()
        );
    }
}
```

`getState()` returns the state at the moment of the call; the thread may transition immediately afterward. `getStackTrace()` returns a Java stack snapshot and does not provide a raw PC. An empty stack can appear if the thread has not started or has already terminated.

### 8.2. StackWalker and BCI

For the current thread, `StackWalker` allows accessing finer details of logical Java frames:

```java
StackWalker walker = StackWalker.getInstance();

walker.walk(frames -> {
    frames.forEach(frame -> System.out.printf(
        "%s.%s bci=%d line=%d%n",
        frame.getClassName(),
        frame.getMethodName(),
        frame.getByteCodeIndex(),
        frame.getLineNumber()
    ));
    return null;
});
```

BCI is an offset within the method's bytecode, not a native PC. When a method is JIT-compiled or inlined, the runtime can use metadata to supply the logical frame and corresponding bytecode position.

### 8.3. Why do Java APIs not expose raw PC addresses?

Native addresses depend on CPU architecture, JVM implementation, code cache, compiler, and when code is relocated or replaced. If an application relied on such addresses, it would easily break across JDK, CPU, or runtime configuration changes.

Java APIs favor more stable concepts like method, class, line number, stack frame, and thread state. Specialized native/profiler tools can collect instruction pointers or native stacks when given appropriate permissions and support, but that is not a portable Java API.

## 9. Java Flight Recorder and Profiling Execution Position

### 9.1. Execution sampling

Java Flight Recorder (JFR) can collect thread stack samples while the application runs. Execution samples help identify which methods frequently appear on stacks during sampling, aiding analysis of CPU hot paths and thread activity.

Start a recording on HotSpot:

```bash
jcmd <pid> JFR.start name=thread-study settings=profile duration=60s filename=thread-study.jfr
```

After the recording completes, view the summary:

```bash
jfr summary thread-study.jfr
```

Print execution samples:

```bash
jfr print --events jdk.ExecutionSample thread-study.jfr
```

Event names and fields may differ by JDK version and recording configuration. Check the recording's metadata or event settings before assuming an event is available.

### 9.2. Samples are not traces of every instruction

Execution sampling samples periodically or via profiler mechanisms. It does not record every bytecode or native instruction executed by a thread.

A method not appearing in samples does not mean it never ran. The method may have run too briefly between samples, or stacks may not have been collected at that moment.

JFR is suited to answering questions such as:

- Which methods account for the most CPU samples?
- Which threads are frequently in waiting or blocked states?
- Is there lock contention or abnormal thread scheduling?
- Do GC, allocation, and compilation activity coincide with performance degradation?

JFR is not a tool to fetch a single PC address and deduce a thread's entire execution history.

### 9.3. CPU time and wall-clock time

CPU time measures how long a thread actually consumed CPU. Wall-clock time measures elapsed time. A thread with long wall-clock time but low CPU time typically spent most of its time waiting on I/O, locks, timers, or another thread.

When investigating:

- High wall time and high CPU time can suggest heavy computation or tight loops.
- High wall time but low CPU time can suggest waiting, blocking, or I/O.
- Both should be correlated with stack samples and thread states.

Do not use a single `RUNNABLE` snapshot to conclude a thread is CPU-busy. Measure CPU time or use JFR/OS profilers.

## 10. Platform Threads and Virtual Threads

### 10.1. Platform threads

A platform thread typically maps to an OS-managed thread for most of its execution lifecycle. The JVM thread has its own stack and state; the OS scheduler decides when the native thread runs on a CPU.

During an OS context switch, the operating system saves and restores CPU register context, including the native thread's instruction pointer. This is hardware/OS state, distinct from the abstract PC register model of the JVMS.

### 10.2. Virtual threads

A virtual thread is a JVM-managed Java thread that can be mounted onto a carrier platform thread to execute and unmounted when waiting in runtime-supported scenarios.

This introduces two layers of state:

- **Virtual thread:** the state and logical call stack of the Java task.
- **Carrier thread:** the platform thread executing the virtual thread during a given interval.

When a virtual thread unmounts, it does not continue occupying the carrier thread while waiting. When remounted, the runtime resumes the task from its saved state. Therefore, the carrier's native CPU PC is not a fixed address representing the virtual thread's entire lifecycle.

A virtual thread is still a Java `Thread` and has its own logical state. However, how the runtime stores stacks, mounts/unmounts, and represents them in thread dumps depends on the JDK version. When diagnosing applications using virtual threads, use virtual-thread-aware tools and distinguish virtual thread names/IDs from carrier threads.

### 10.3. Do not assume one Java thread always equals one OS thread

For platform threads, the relationship is usually close to one-to-one in modern HotSpot. For virtual threads, many Java threads can take turns running on a smaller pool of carrier threads.

Therefore:

- The number of Java threads does not necessarily equal the number of OS threads.
- A carrier's CPU register context does not represent all waiting virtual threads.
- Thread dumps and profilers need to distinguish virtual threads from carriers.
- A waiting virtual thread does not necessarily hold an OS thread for the duration of its wait.

## 11. Workflow When Suspecting a Thread Is Stuck or Executing at the Wrong Position

When a thread appears to make no progress, proceed in order:

1. **Identify the thread:** record name, ID, platform/virtual type, and observation timestamp.
2. **Read Thread.State:** distinguish `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`, and `TERMINATED`.
3. **Capture a thread dump:** use `jcmd` with `Thread.print -l` or an appropriate JVM tool.
4. **Locate the first application frame:** find the method and line number owned by application code.
5. **Check locks and dependencies:** inspect monitor owners, conditions, latches, queues, sockets, or pending I/O.
6. **Take multiple snapshots:** determine whether the stack progresses or remains stuck at the same location.
7. **Measure CPU time:** compare CPU time against wall-clock time to distinguish computation from waiting.
8. **Use JFR:** check execution samples, thread parks, monitor contention, I/O, GC, and compilation if needed.
9. **Correlate BCI/lines:** if bytecode positions are needed, use `StackWalker` or appropriate metadata; do not confuse BCI with native PC.
10. **Inspect the OS layer when needed:** for native crashes, threads stuck in native calls, or scheduler issues, collect native stacks and OS metrics with matching tools.

An investigation conclusion should clearly state which data is a snapshot, which is sampled, capture timestamps, and tool limitations. Never deduce a root cause from a single isolated stack frame.

## 12. Hands-on Observation of Per-Thread Private State

The following example creates one thread performing computation and one waiting on a `CountDownLatch`. The main thread captures the state and stack of both.

```java
import java.util.concurrent.CountDownLatch;

public final class ProgramCounterDemo {
    private static volatile boolean stop;
    private static volatile long checksum;

    private static void cpuWork() {
        long value = 0;
        while (!stop) {
            value += 31;
        }
        checksum = value;
    }

    private static void waitingWork(CountDownLatch release)
            throws InterruptedException {
        release.await();
    }

    private static void inspect(Thread thread) {
        System.out.println();
        System.out.println("Thread: " + thread.getName());
        System.out.println("State: " + thread.getState());

        for (StackTraceElement frame : thread.getStackTrace()) {
            System.out.printf(
                "  %s.%s(%s:%d)%n",
                frame.getClassName(),
                frame.getMethodName(),
                frame.getFileName(),
                frame.getLineNumber()
            );
        }
    }

    public static void main(String[] args) throws Exception {
        CountDownLatch release = new CountDownLatch(1);

        Thread cpu = new Thread(
            ProgramCounterDemo::cpuWork,
            "worker-cpu"
        );
        Thread waiting = new Thread(
            () -> {
                try {
                    waitingWork(release);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            },
            "worker-waiting"
        );

        cpu.start();
        waiting.start();

        Thread.sleep(200);

        inspect(cpu);
        inspect(waiting);

        stop = true;
        release.countDown();

        cpu.join();
        waiting.join();

        System.out.println();
        System.out.println("Checksum: " + checksum);
    }
}
```

Compile and run:

```bash
javac ProgramCounterDemo.java
java ProgramCounterDemo
```

Exact output may vary depending on the scheduler and capture timing. Typically you will observe:

- `worker-cpu` in `RUNNABLE` state, with `cpuWork` on its stack.
- `worker-waiting` in `WAITING` state, with `CountDownLatch.await` and `waitingWork` on its stack.
- The main thread having its own stack at method `inspect` when invoking the stack API.

This example does not read the raw PC register. It demonstrates how each thread has its own call path and state, while Java APIs only provide logical stack snapshots and state at the moment of invocation.

## 13. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| The JVM has only one PC for the entire process | Each JVM thread has its own PC register in the JVMS model. |
| The PC register is a Java field that can be read directly | Java provides no standard API to read the raw PC register. |
| BCI is a CPU address | BCI is an offset inside a method's bytecode array. |
| Line numbers pinpoint an exact instruction | One source line may map to multiple bytecode instructions or lack line metadata. |
| RUNNABLE means executing on a CPU | RUNNABLE includes both executing threads and threads waiting to be scheduled onto a CPU. |
| WAITING means no PC exists | The thread still has logical execution state and a stack; it is simply waiting rather than advancing. |
| Thread dumps display every native instruction | Thread dumps primarily show logical Java stacks and partial native info depending on the runtime. |
| One stack frame always equals one physical frame | JIT inlining can merge multiple logical methods into one compiled frame. |
| JFR records every instruction | Execution sampling is statistical sampling, not a complete instruction trace. |
| Every Java thread is always bound to an OS thread | Virtual threads can mount/unmount on carrier platform threads. |

## 14. Key Takeaways

Each JVM thread has its own PC register to model its current execution position. For non-native Java methods, the PC represents the JVM instruction position; for native methods, the JVM PC register value is undefined. BCI, native PC, and CPU instruction pointer are related concepts at different units and abstraction layers.

The PC works together with the JVM stack and frames to maintain method state. When a method calls another method, the new frame becomes the current frame; when the method returns, the thread resumes at the appropriate position in the caller. Threads share the heap and method code, yet possess private stacks, states, and execution positions.

When investigating, combine `Thread.State`, thread dumps, `StackWalker`, JFR, and OS data. Stack traces indicate the logical call path, BCI describes bytecode location, JFR supplies time-based samples, and only CPU profilers or native debuggers can inspect native instruction pointers in supported environments. Never rely on a single `RUNNABLE` state or a single stack snapshot to conclude a thread's entire execution behavior.
