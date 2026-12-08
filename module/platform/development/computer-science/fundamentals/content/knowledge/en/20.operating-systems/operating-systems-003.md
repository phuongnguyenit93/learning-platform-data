# Programs, Processes, Threads, and Execution Lifecycles

When you open a browser, you see one application. Yet the operating system may be managing multiple browser **processes**; inside each process, multiple **threads** may be executing, waiting on the network, updating the UI, or doing other work. One frozen tab does not mean the entire CPU stopped; one thread waiting to read a file does not halt all other threads; and closing a window does not guarantee a background service has terminated.

To understand those situations, you must distinguish three layers:

- **Program:** a collection of instructions, data, and resources describing work to be done; typically stored as an executable file, script, or software package.
- **Process:** an **execution entity** managed by the operating system, with its own context, address space, and resources according to the OS model.
- **Thread:** an **execution control flow** inside a process, with its own CPU/stack state while normally sharing many of the process's resources.

This distinction is not merely for an operating systems course. It explains why one machine can run many programs, why programs can pause and resume, why **race conditions** occur, why resources must be closed on service shutdown, and why an API call that **timed out** may still have been processed by a server process.

Within the **Operating Systems** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module, this lesson connects how computers execute programs with **algorithmic thinking, data structures, complexity, memory, databases, and networking**. Python 3 is used for easily testable examples; OS concepts are explained at a **general abstraction level**, and where POSIX/Linux, Windows, or CPython specifics arise, their scope will be stated clearly.

After this lesson, you can:

1. Accurately compare a **program file, process instance, thread, and asynchronous task**.
2. Explain **creation → ready → running → waiting → terminated** and state transitions.
3. Distinguish **scheduling, context switching, parallelism, and concurrency**.
4. Identify resources that are **per-process**, **shared across threads**, and **external to processes**.
5. Analyze creation, waiting, cancellation, and reaping mechanisms for processes/threads; write safe Python examples.
6. Detect **data races, deadlocks, and starvation**, and select suitable locks, queues, IPC mechanisms, and shutdown rules.
7. Connect execution lifecycles to **servers, workers, networking, databases, deadlines, logging, and testing**.

## 1. A Program Is Not a Process

A program file can sit on disk with **no process currently running it**. Conversely, the same program can be launched **multiple times**, creating multiple running instances.

~~~text
On the filesystem:

    application.exe / app.py / binary
                  |
         +--------+--------+
         |                 |
         v                 v
    Process P1         Process P2
    Own PID            Own PID
    Own memory         Own memory
    P1 resources       P2 resources
         |                 |
    P1 threads         P2 threads
~~~

### 1.1. A Program Is a Description; a Process Is an Execution

Consider a script:

~~~python
# greet.py
name = "Computer Science"
print("Xin chào", name)
~~~

The contents of `greet.py` are the program's **source code**. When a Python interpreter is launched to execute the script, the OS manages a **Python process**, which holds runtime state and carries out the behavior the script describes.

If you open two terminals and run the script twice, there are normally **two distinct Python processes**. They may share bytes from the same program file on disk, yet do not by default share variables in RAM.

### 1.2. A Process Does Not Necessarily Map One-to-One to a Standalone Executable

A process may run an interpreter, language VM, or runtime; the application as script/bytecode is executed by that runtime. In a system, code from many libraries can also be mapped into the process.

Hence the definition **"one process = one .exe file"** is far too narrow. A process is the **OS-managed unit during execution**, not simply a filename.

### 1.3. One Program Can Spawn Multiple Processes

Modern browsers often split components across multiple processes to improve fault isolation and security. A server may spawn multiple worker processes to handle requests. A compiler driver may invoke separate processes to run child tools.

There is no guarantee that **one GUI app = one process** or **one process = one window**.

### 1.4. Unit of Ownership vs. Unit of Execution

A helpful mental model:

> A **process** is typically the boundary for resource ownership and address isolation; a **thread** is typically the execution flow dispatched by the scheduler.

Real operating systems may define tasks, kernel threads, process groups, job objects, lightweight processes, and other structures. This model is a starting point, not an assertion that every OS shares one identical kernel structure.

## 2. What Information Must a Process Maintain?

To run, pause temporarily, and resume, the operating system must manage the **context** of an execution entity and the resources bound to it.

| Information Group | Examples | Role |
| --- | --- | --- |
| Identity | PID, parent–child relationships | Identification and lifecycle management |
| Addresses / memory | Mapped regions, code, data, stack, heap | Executing code and accessing data |
| CPU context | Program counter, registers, architectural state | Resuming execution at the exact point |
| Scheduling info | State, priority, CPU accounting | Selecting which entity runs next |
| I/O resources | File descriptors or handles, sockets, pipes | File, device, and IPC access |
| Permissions / protection | Security identity, privileges, limits | Access control over resources |
| Signals / events | Wait conditions, signals, exit status | Synchronization and exit handling |
| Runtime info | Arguments, environment, startup data | Supplying context to the program |

This is a **functional checklist**, not a claim that every OS uses a single struct with those exact fields.

### 2.1. Process Control Block (PCB)

Textbooks commonly use the term **PCB** for the structure an OS uses to store management state for a process. A textbook PCB diagram may look like:

~~~text
+----------------------------------------+
| Process Control Block (illustrative)   |
|----------------------------------------|
| PID / process relationships            |
| Scheduling state                       |
| Address space metadata                 |
| Open resources                         |
| Accounting and privileges              |
| References to thread/CPU context       |
| Exit / wait status                     |
+----------------------------------------+
~~~

Real systems often split this across **multiple kernel structures and objects**. Never treat a PCB as a **copy containing every byte of process memory**, nor assume threads are always embedded wholly inside the PCB.

### 2.2. A PID Is Only an Identifier Within a Defined Scope

A PID is typically a number referencing a process within an **identifier namespace**. Across operating systems and container environments, PID assignment, lifetimes, and visibility scopes vary.

A PID can be **reused** after the previous process terminates. Therefore, never store only a raw PID long-term in a database as the durable identity of a processing session; to identify a live process safely over time, use handles/session IDs and lifecycle checks.

### 2.3. A Process Is Not Necessarily "Occupying the CPU"

A process may be:

- Running.
- Ready to run, waiting to be chosen.
- Waiting for I/O or an event.
- Terminated, while the OS retains exit status for the parent to reap according to OS rules.

**Existing in the OS process table does not mean executing CPU instructions at this exact instant.**

## 3. What Is a Thread and How Does It Differ from a Process?

A **thread** is an instruction execution stream with its own **current execution point** and **register/stack context**. Threads inside the same process typically share:

- The process's address space.
- Accessible code and data segments.
- Many open resources per OS model.
- Process-level permissions and configuration.

Yet each thread needs private execution state to track **where it currently is executing**.

### 3.1. Diagram of a Process with Two Threads

~~~text
Process P:

 +--------------------------------------------------+
 | Shared address space                             |
 |  Code  Data  Heap  Objects  Mappings ...         |
 |                                                  |
 | Thread T1                     Thread T2          |
 | +--------------------+       +-----------------+ |
 | | PC / registers     |       | PC / registers  | |
 | | Stack T1           |       | Stack T2        | |
 | | Wait state         |       | Wait state      | |
 | +--------------------+       +-----------------+ |
 +--------------------------------------------------+
~~~

Normally **T1's stack and T2's stack occupy separate regions**, yet both still reside inside the same process address space; unsafe code can touch another thread's stack given its address and permissions, lacking the hardware isolation boundary separating two processes.

### 3.2. Why Does Each Thread Have Its Own Stack?

Two threads can call `calculate_score()` simultaneously at different points, nested depths, and local variable bindings.

~~~text
Thread T1                       Thread T2
-----------                     -----------
handle_request(A)               handle_request(B)
  -> parse(A)                      -> parse(B)
  -> grade(A)                      -> grade(B)

PC/stack T1                     PC/stack T2
~~~

With only **one unmanaged shared stack**, two concurrent call chains would overwrite each other's return frames. Each thread needs an independent **call stack**.

### 3.3. Sharing Code Does Not Mean Sharing Every Variable

Multiple threads share **function machine code** while holding distinct **local variables per call invocation** per runtime semantics. However, local variables can hold **references to the same heap object**, producing shared mutable state.

For example, one thread binds a local `course` variable while another thread's local `course` points to the same dictionary. Two separate local variable names do not copy the underlying dictionary.

### 3.4. Local Variables vs. Thread-Local Storage

- **Local variable in a call:** bound to that specific call frame.
- **Thread-local storage (TLS):** a mechanism giving a key/name a **per-thread value** accessible across calls on that thread.
- **Global mutable state:** potentially shared across many threads in the same process.

TLS does not solve everything automatically: objects stored in TLS can still be handed to other threads, and accessing databases or external resources still needs synchronization rules.

### 3.5. Initial Comparison Table

| Question | Different Processes | Threads in the Same Process |
| --- | --- | --- |
| Default address space | Typically isolated | Typically shared |
| Program counter | Each thread of execution has its own PC | Each thread has its own PC |
| Execution stack | Isolated per thread inside each process | Each thread has its own stack |
| Accessing shared heap objects via regular pointers | Not directly via private addresses | Possible via shared references |
| Communication | IPC, networking, configured shared memory | Shared memory, queues, locks... |
| Impact of severe memory access bug | Typically bounded by process isolation | Can crash or corrupt the entire process |
| Creation and switching cost | OS-dependent, typically heavier isolation | OS-dependent, typically lighter than processes |

There is no absolute law that "threads are always faster than processes" or "processes are always safe": outcomes depend on **workload, sharing patterns, isolation needs, and synchronization costs**.

## 4. How Is a Program Launched?

The launch flow spans **multiple layers**:

~~~text
User / service manager / parent process
                     |
                     v
Ask OS to create process or run program
                     |
                     v
Prepare process state / address space
                     |
                     v
Load or map executable + required libraries
                     |
                     v
Set up stack, arguments, environment, entry point
                     |
                     v
Initial thread enters Ready state
                     |
                     v
Scheduler allocates CPU when ready
                     |
                     v
Runtime initializes and runs application code
~~~

This is a **conceptual flow**. Exact steps and how the OS spawns processes, loads shared libraries, and initializes runtimes vary across POSIX, Windows, firmware, and containers.

### 4.1. Code on Disk, State at Runtime

An executable file is not the complete state of a running program. At startup, a process also needs:

- Register state and starting instruction address.
- Stack and initialized writable data.
- Heap / dynamic allocation regions as needed.
- Inherited or newly opened handles/descriptors.
- Environment variables and command-line arguments.
- Permissions and session context.

Two runs of the **exact same unchanged executable** can build completely different runtime states.

### 4.2. The OS Does Not Always Copy the Entire Executable into RAM Immediately

Virtual-memory systems typically **map the file into the address space** and fault in pages on demand. Code and data are loaded as the CPU or runtime accesses them; which pages sit in physical RAM is governed by memory management.

Never equate "process started" with "every byte of the executable was eagerly copied into RAM."

### 4.3. Entry Point vs. `main` Function

In many compiled languages, `main` is the application's entry function while the **binary-level entry point** executes runtime startup code first before calling `main`. With Python, script code is interpreted by the **Python interpreter**, rather than the CPU jumping straight to `print` in a `.py` file as native machine instructions.

### 4.4. Startup Can Fail Too

Process creation can fail because:

- Executable or required dependencies cannot be found.
- Missing execute/read permissions.
- Resource exhaustion or exceeding process/thread limits.
- Invalid environment configuration.
- Failing to load shared libraries or runtime components.

A `start()` call returning does not prove the child application **initialized cleanly and is ready for requests**. Distinguish **created**, **started executing**, **app initialized**, and **ready to serve**.

## 5. Process Lifecycle: Five-State Model

The classic model defines five states:

- **New:** being created/initialized.
- **Ready:** eligible to run, waiting for a CPU.
- **Running:** currently executing on a CPU.
- **Waiting/Blocked:** waiting for I/O or an event before proceeding.
- **Terminated/Exit:** finished execution per execution semantics.

~~~text
                +-------+
                |  NEW  |
                +---+---+
                    |
                    | admitted
                    v
              +-----------+
         +--->|   READY   |<------------------+
         |    +-----+-----+                   |
         |          | dispatch                | I/O or event
         |          v                         | completes
         |    +-----------+             +-----+------+
         +----|  RUNNING  |------------>|  WAITING   |
     preempt  +-----+-----+  wait/I/O   +------------+
                    |
                    | exit / termination
                    v
              +------------+
              | TERMINATED |
              +------------+
~~~

### 5.1. New → Ready

After the OS and runtime initialize required structures, the execution entity enters the **ready queue**. It is not necessarily executing yet, just **eligible to be scheduled**.

### 5.2. Ready → Running

The **scheduler** picks a runnable entity, and the **dispatcher** loads its state onto a CPU. On multicore machines, multiple threads can run genuinely simultaneously.

### 5.3. Running → Ready

When **preempted**—for example, exhausting its time slice or yielding to a higher-priority entity—the thread returns to Ready. It is **not destroyed** or restarted from the beginning.

### 5.4. Running → Waiting

If a thread needs unavailable data—waiting on disk read, incoming packet, lock, or condition—it transitions to **blocked/waiting**. In typical models, a blocked thread **consumes no CPU executing its own instructions** until woken.

Not every "wait" API causes the OS to block the thread: **busy-waiting/polling** keeps executing check instructions on CPU, whereas async mechanisms yield a task without blocking an OS thread.

### 5.5. Waiting → Ready

When I/O or the awaited event completes, the entity usually moves back to **Ready**, not straight to Running in every case. The scheduler still has to assign CPU time.

### 5.6. Running → Terminated

Termination can happen via:

- Returning from the entry point per runtime contract.
- Invoking an exit API.
- An unhandled exception or crash.
- A signal or termination/cancel request.
- System administrative action.

**Terminated** at execution level does not mean all process metadata vanishes instantly; on POSIX, exit status can remain until the parent reaps it.

### 5.7. Real Systems Define Additional States

Actual operating systems distinguish **interruptible/uninterruptible sleep, stopped, suspended, zombie, idle**, and OS-specific sub-states. Thus the five-state diagram is an **introductory model**, not an exact API state list for Windows or Linux.

## 6. Tracing a Lifecycle Through a Network Read Request

Suppose a server handles a request requiring data from another service.

~~~text
Time         Worker Thread Action               Conceptual State
---------    --------------------------------   ----------------------
t0           Placed in CPU ready queue          READY
t1           CPU starts handler                 RUNNING
t2           Sends network request              RUNNING / kernel entry
t3           Waits via blocking network API     WAITING
t4           Response arrives, socket ready     READY
t5           Scheduled on CPU to parse JSON     RUNNING
t6           Writes response, finishes          RUNNING / task completion
~~~

### 6.1. Network Waiting Does Not Automatically Mean 100% CPU

With proper blocking calls, the thread sleeps and frees the CPU for other work. **Wall-clock time** keeps ticking, while **active CPU time spent running instructions for that thread** may remain tiny.

### 6.2. Which Entity Waits?

If a worker process has multiple threads, **one blocked thread** does not necessarily halt the whole process. If a worker has only **one handler thread**, that worker's entire request capacity stalls while waiting.

With an async runtime, a coroutine waiting on a socket **yields to the event loop** so other tasks run without dedicating an OS thread per request.

### 6.3. Becoming Ready Does Not Guarantee Immediate Execution

An arriving packet making a socket readable only returns the thread to **Ready**. If CPUs are busy and the scheduler runs other tasks first, **scheduling latency** adds delay.

### 6.4. Finishing a Request Does Not End the Process

In a long-running server, a **request handler** finishes while the **worker process** stays alive to accept more requests. Distinguish **task/request lifecycle**, **thread lifecycle**, and **process lifecycle**.

## 7. CPU Scheduling: Who Runs and for How Long?

With many ready tasks and finite cores, the OS must pick what runs. **CPU scheduling** affects:

- **Throughput:** jobs completed per unit time.
- **Turnaround time:** time from submission to completion.
- **Waiting time:** time spent ready without CPU, as defined by the model.
- **Response time:** time until first output or start of processing, per metric definition.
- **Fairness:** how equitably competing work gets CPU opportunities.
- **Deadline / latency:** meeting specific timing requirements.

### 7.1. FCFS — First Come, First Served

Suppose three CPU-bound jobs arrive together at time 0:

| Job | Assumed CPU Burst |
| --- | ---: |
| A | 8 |
| B | 3 |
| C | 1 |

Running FCFS in order A, B, C:

~~~text
Time        0           8     11    12
            |---- A ----|-- B --|- C -|
~~~

Waiting times:

- A: 0.
- B: 8.
- C: 11.

Average:

\[
\overline{W}_{FCFS}=\frac{0+8+11}{3}=\frac{19}{3}.
\]

One long job upfront delays short jobs behind it; this illustrates the **convoy effect**.

### 7.2. SJF — Shortest Job First

If burst lengths are **known accurately upfront** and we run C, B, A:

~~~text
Time        0   1     4           12
            |-C-|-- B --|---- A ----|
~~~

Waiting times are 0, 1, 4; average:

\[
\overline{W}_{SJF}=\frac{0+1+4}{3}=\frac{5}{3}.
\]

Assuming all jobs arrive upfront with known bursts, running shortest jobs first minimizes **average waiting time** within that policy class. In real systems, future CPU bursts are rarely **known exactly**, and always favoring short jobs can starve long tasks.

### 7.3. Round Robin

**Round Robin (RR)** divides CPU time into a **quantum**, returning unfinished tasks to the ready queue. With quantum \(q=2\) and A=8, B=3, C=1:

~~~text
0-2   A     (6 left)
2-4   B     (1 left)
4-5   C     (done)
5-7   A     (4 left)
7-8   B     (done)
8-10  A     (2 left)
10-12 A     (done)
~~~

This timeline ignores context-switch overhead and assumes all three arrive at 0. RR improves **responsiveness** for interactive tasks because no single CPU-bound job hogs the CPU indefinitely.

Too small a quantum drives up **context-switch overhead**; too large a quantum degrades RR toward FCFS. No single quantum is optimal for all hardware and workloads.

### 7.4. Priority Scheduling

An OS can select jobs by **priority**, combining multiple queues and dynamic adjustments. Strictly favoring high-priority tasks without guaranteeing progress for lower priorities causes **starvation**.

Mitigations include **aging**, quotas, or fair-share scheduling designs.

### 7.5. Policy Goals Depend on Workload

An interactive UI server needs good response times; a batch pipeline maximizes throughput; a real-time control loop needs **strict deadlines**.

Hence, "best scheduler" is only meaningful after specifying:

1. Input workload model and arrival pattern.
2. CPU/core count.
3. Preemptive vs. non-preemptive rules.
4. Context-switch overhead.
5. Latency, throughput, and fairness goals.

## 8. What Does a Context Switch Actually Change?

When a core stops executing thread T1 and starts T2, the system must ensure **T1 can resume cleanly** next time it is scheduled, and **T2 receives the right execution state**.

~~~text
Before:
 CPU core: T1
 PC = PC1, T1's registers

Scheduling / context switch:
 - save required architectural state of T1
 - select T2
 - restore required state of T2

After:
 CPU core: T2
 PC = PC2, T2's registers
~~~

### 8.1. What Must Be Saved?

Depending on ISA and OS, saving/restoring can include:

- Instruction pointer / program counter.
- Stack pointer.
- General-purpose registers.
- Special flags, SIMD/FPU state.
- Address space and protection references.

The OS does **not** copy a process's **entire heap** on every CPU switch. Most process memory **stays where it lives in managed memory**; only CPU context and needed mapping references switch.

### 8.2. Cross-Process vs. Same-Process Thread Switching

Two threads in the same process share an **address space**, so switching between them can avoid address-space switch work. Switching between processes may update page-table mappings/protections and impact TLBs/caches.

However, **there is no universal constant ratio** guaranteeing one switch type is always faster across all OSes and CPUs. Scheduler rules, CPU affinity, caches, and workloads all matter.

### 8.3. Context Switch vs. User-to-Kernel Mode Switch

A **system call** switches privilege level into the kernel, yet **does not necessarily switch the running thread**. Conversely, switching between two threads is a context switch even when both threads run user code afterward.

Two related yet distinct concepts:

~~~text
System call / privilege transition:
    user mode -> kernel mode -> user mode

Context switch:
    execution entity T1 -> T2
~~~

### 8.4. Why Can Too Many Threads Slow Things Down?

If there are more CPU-bound threads than available cores, they compete for CPU. Adding threads can increase:

- Scheduling and context-switch overhead.
- Stack memory and kernel metadata.
- CPU cache and memory contention.
- Locking and synchronization contention.

Therefore **more threads does not automatically mean faster**; ideal concurrency depends on core count, work nature, and resources.

## 9. Concurrency and Parallelism Are Not the Same

**Concurrency** means multiple tasks overlap or interleave progress over a period of time. **Parallelism** means multiple operations genuinely execute at the exact same instant across distinct execution units.

### 9.1. One Core, Two Threads

~~~text
Time --->
CPU:  [T1][T2][T1][T2][T1][T2]
~~~

Here, **no two threads run CPU instructions simultaneously** at one instant; the scheduler gives the illusion of concurrent progress.

### 9.2. Two Cores, Two Threads

~~~text
Time --->
Core 1: [T1][T1][T1][T1]
Core 2: [T2][T2][T2][T2]
~~~

Two threads can execute with **true parallelism** if the OS and runtime allow it.

### 9.3. Hiding I/O Latency Through Concurrency

If T1 blocks on a network read, the scheduler can run T2. A server can handle many concurrent I/O-bound requests without each request occupying a dedicated CPU.

Yet if every request runs an expensive DB query, raising concurrency too far **overloads the database and increases latency**, rather than endlessly increasing throughput.

### 9.4. Async Does Not Equal Parallel CPU Execution

A single-threaded event loop can multiplex thousands of I/O-waiting coroutines, yet CPU-bound Python work inside that loop still contends for **one execution thread** unless offloaded or run on a separate environment.

Async avoids **wasting OS threads while waiting**; it does not magically turn one CPU core into many.

## 10. Process Creation: POSIX and Windows Models

Process creation differs across OSes. Two widely referenced models:

### 10.1. POSIX: `fork`

In POSIX environments providing `fork()`, a process calls `fork` to spawn a child. Upon success:

- Both **parent and child** resume from the point right after `fork`.
- The return value tells parent and child apart.
- They have distinct PIDs and POSIX resource/inheritance rules.
- The child has its **own logical address space**; mutating variables in the child does not mutate the parent's variables.

On many systems, **copy-on-write (COW)** avoids eagerly duplicating every physical page. That is a **common implementation optimization**, not a reason to imagine "all RAM is copied byte-by-byte instantly."

### 10.2. POSIX: `exec`

The `exec` family **replaces the running program image inside the current process** upon success, rather than spawning a new PID. Thus the classic pattern to launch another program is:

~~~text
Parent process
   |
   +-- fork --> Child process
                   |
                   +-- exec --> runs target program
~~~

A successful `exec` **never returns** to the prior code like a normal function call. Which resources survive `exec` depends on inheritance rules and close-on-exec flags.

### 10.3. Windows: A Different Process Creation Model

On Windows, APIs such as `CreateProcess` **create a new process and start the target executable** directly, rather than following POSIX's `fork + exec` split.

Handle inheritance, arguments, and lifecycle semantics depend on Windows APIs.

### 10.4. Python: Using `subprocess` Safely

Python provides `subprocess` for cross-platform process launching at an appropriate level:

~~~python
import subprocess
import sys

completed = subprocess.run(
    [sys.executable, "-c", "print(2 + 3)"],
    capture_output=True,
    text=True,
    timeout=5,
    check=True,
)

assert completed.stdout.strip() == "5"
assert completed.returncode == 0
~~~

This invokes the **current Python interpreter** on a short snippet, waits for exit, and captures stdout; `timeout=5` is an **API wait bound**, not a millisecond-exact promise including OS process startup overhead.

### 10.5. Never Concatenate Untrusted Strings into Shell Commands

Passing an **argument list** with appropriate APIs avoids many quoting and splitting bugs. If `shell=True` is ever used—especially near user input—you must understand **shell injection semantics** and platform escaping rules.

Never concatenate user strings into a shell command string and treat it as normal, safe process launching.

### 10.6. Starting Is Not Succeeding Initialization

`Popen(...)` returns a process handle once spawned per contract, yet the child app may:

- Exit immediately due to missing configuration.
- Not have opened its listening socket yet.
- Still be loading data.
- Have failed mid-initialization.

To know whether a service is **ready**, implement a **readiness protocol / health check** rather than relying solely on having a PID.

## 11. Termination, Exit Status, and Reaping Children

When a program exits, the OS manages its exit status and cleans up resources per system rules.

### 11.1. Exit Status

Typically a program returns an **exit status** telling its parent or supervisor the outcome.

A common convention:

- `0`: success.
- Non-zero: failure or application-defined status.

However, **specific exit code meanings belong to each program/protocol**, with no universal table of non-zero codes across OSes. On POSIX, raw wait status also encodes **signal-induced termination**; high-level APIs expose fields or translated codes accordingly.

### 11.2. `wait`, `join`, and Collecting Results

When a parent waits for a child process, it uses `wait` or an equivalent API. In Python:

~~~python
import subprocess
import sys

proc = subprocess.Popen(
    [sys.executable, "-c", "print('child ready')"],
    stdout=subprocess.PIPE,
    text=True,
)
stdout, _ = proc.communicate(timeout=5)

assert "child ready" in stdout
assert proc.returncode == 0
~~~

`communicate` drains pipes while waiting, avoiding pipe-buffer deadlocks common when calling raw `wait` on chatty children.

If timeouts can happen, production code needs clear **terminate/kill, cleanup, and reaping** policies so child processes and pipes never leak.

### 11.3. Zombie Processes on POSIX

On many POSIX systems, once a child **terminates** before the parent collects its exit status, the OS keeps a minimal process entry called a **zombie**.

~~~text
Child: Running -> Exit
                   |
                   v
         Exit status awaits parent reaping
                   |
              parent wait()
                   |
                   v
           Kernel reaps child
~~~

A zombie **no longer executes child instructions** and does not hold its entire active memory footprint; the risk is leaking status table entries and PID slots if never reaped.

### 11.4. Orphan Processes Differ from Zombies

An **orphan** is a **still-running** process whose original parent exited or detached; on POSIX, it is typically reparented per OS rules and keeps running.

A **zombie** is an **already terminated** process whose exit status has not been reaped. The two terms are **not synonyms**.

### 11.5. Closing a Window vs. Exiting Processes

A GUI application can spawn **multiple processes**, including background services or workers that continue running after the main window closes. Rely on **application lifecycle rules and OS observation**, not 1-to-1 window assumptions.

## 12. Thread Lifecycle: Start, Wait, Exit

Threads also go through key milestones:

~~~text
Create thread management object
          |
          v
Request thread start
          |
          v
Wait for CPU / execute
          |
          +----> Wait for lock / I/O / condition
          |                |
          |<---------------+
          |
          v
Target function returns / unhandled error / stop signal
          |
          v
Thread terminates; others may join
~~~

### 12.1. Python `threading.Thread` Example

~~~python
import threading

results: list[int] = []
lock = threading.Lock()


def worker(value: int) -> None:
    result = value * value
    with lock:
        results.append(result)


threads = [
    threading.Thread(target=worker, args=(x,))
    for x in (2, 3, 4)
]

for t in threads:
    t.start()

for t in threads:
    t.join()

assert sorted(results) == [4, 9, 16]
~~~

Key observations:

- `Thread(...)` creates the thread object; `start()` begins execution.
- `join()` waits for the **thread to finish**; it neither starts nor kills it.
- Completion order across three threads is **not guaranteed**, hence `sorted(results)`.
- `Lock` protects the shared list per the chosen synchronization contract.

### 12.2. `join` Is Not "Merging Memory"

`join` simply waits for thread termination. Because Python threads in the same process already share objects, there is no separate address copy to "merge."

What `join` gives you is a **happens-before guarantee that the target function finished** per runtime synchronization rules.

### 12.3. Threads Terminating via Exceptions

If an unhandled exception escapes a thread's target function, that thread terminates, yet the **process does not necessarily exit** and the caller of `join()` does not automatically receive the exception as a return value.

With `concurrent.futures.ThreadPoolExecutor`, a `Future` exposes **the result or raised exception** via `result()` per its contract.

### 12.4. Daemon Threads Are Not a Data Cleanup Strategy

Python supports daemon threads. In CPython, the process can exit once only daemon threads remain, terminating those threads abruptly without running application cleanup.

Therefore never rely on daemon threads for **critical writes** assuming they will finish cleanly and flush/close everything. For reliable shutdown, design **stop signals, `join`, and deadlines**.

## 13. CPU-Bound, I/O-Bound, and Choosing an Execution Model

Two broad workload categories:

- **CPU-bound:** spends most time computing on the CPU (compression, heavy math, image processing).
- **I/O-bound:** waits predominantly on storage/network/DBs (fetching files, querying external APIs).

| Model | Suitable For | Tradeoffs / Watchouts |
| --- | --- | --- |
| Single sequential thread | Small scripts, linear pipelines | Waiting blocks other tasks on that thread |
| Multiple OS threads | Blocking I/O, thread-oriented libraries, native tasks | Stack RAM, locks, races, scheduler overhead |
| Multiple processes | CPU parallelism, fault isolation, separate runtimes | IPC/serialization overhead, memory, spawn cost |
| Event loop + coroutines | High-concurrency async I/O | Must avoid blocking the loop with CPU or sync calls |
| Thread/process pools | Bounding and reusing workers | Backpressure, shutdown, timeouts, quotas |

### 13.1. CPython and the Global Interpreter Lock (GIL)

In traditional CPython builds, the **GIL** constrains parallel execution of Python bytecode across multiple threads in one interpreter per version semantics. It does **not** prevent threads from **waiting concurrently on I/O**, nor does it stop native extensions from running in parallel when releasing the GIL.

Some CPython versions/builds support **free-threaded execution** with different synchronization characteristics. Never claim "Python threads can **never** use multiple cores" or "the GIL **automatically makes** all my shared data thread-safe."

Evaluate CPU parallelism against your **actual runtime/build, native libraries, and workload**.

### 13.2. `asyncio` Is Not One Thread per Coroutine

~~~python
import asyncio


async def simulated_io(label: str) -> str:
    await asyncio.sleep(0.01)
    return f"done: {label}"


async def main() -> list[str]:
    return await asyncio.gather(
        simulated_io("A"),
        simulated_io("B"),
    )


if __name__ == "__main__":
    assert asyncio.run(main()) == ["done: A", "done: B"]
~~~

This shows **cooperative concurrency** inside one event loop, using `sleep` to simulate I/O waiting. It creates **zero child processes** and does not make two CPU-bound Python functions run in parallel.

### 13.3. Why Blocking `time.sleep` Inside Async Functions Hurts Performance

Inside a coroutine running on a single-threaded event loop, calling blocking `time.sleep(...)` stalls that thread so no other coroutine on the loop can advance until sleep finishes.

`await asyncio.sleep(...)` **yields control back to the event loop**. For blocking I/O libraries without async support, offload to a thread/executor or use an async-native driver.

### 13.4. Process Pools Have Overhead

Splitting tiny additions across 10,000 processes/tasks slows execution due to:

- Worker startup.
- Argument serialization/deserialization.
- Inter-process communication.
- Scheduling.
- Result synchronization.

**Parallel speedup** only pays off when compute gains exceed overhead within resource limits.

## 14. Address Spaces and Resources: What Is Private vs. Shared?

A key purpose of processes is creating a **protection and resource-management boundary**. Threads inside one process share an **address space**. Still, sharing boundaries have nuances worth separating.

### 14.1. In-Memory Data of Two Processes

Suppose two independent processes run:

~~~python
completed = 0
completed += 1
~~~

Each process holds its own `completed` variable in **its own execution context**. Both end up with `1`, yet process A's variable is **not the same physical RAM byte** as process B's.

If two processes must update **one shared counter**, they need explicit coordination via **shared memory, IPC, a database, or an authoritative service**.

### 14.2. Code and Libraries Can Be Physically Shared

The OS can map **read-only** code pages of the same executable or shared library into multiple processes without duplicating physical RAM per process.

This **preserves logical address-space isolation**: each process keeps separate mappings and protections. Physically sharing read-only code pages never lets Process A overwrite Process B's private data.

### 14.3. What Stack and Heap Mean at Thread Level

- **Stack:** typically holds call frames and control info per runtime conventions.
- **Heap:** typically dynamic object allocation space accessible via references across the process.

Two threads normally have **private stacks** while sharing one or more process heap allocators. Never claim **every local variable lives on the stack**: compilers frequently place values in registers or optimize them out.

### 14.4. Shared File Descriptors and Handles

On POSIX, `fork` lets parent and child **inherit file descriptors** pointing to the same *open file description*; state such as the **file offset** is shared in that case.

~~~text
Parent: FD 3 -----+
                  +----> same open file description
Child:  FD 3 -----+      (e.g., shared offset)
~~~

Do not mistake this for "every data pointer is shared after `fork`." Distinguish **fd numbers**, **open file descriptions**, **file contents**, **private RAM pages**, and descriptor inheritance rules.

On Windows, **handles** and inheritance/duplication have separate contracts. Do not copy POSIX `fork` assumptions verbatim onto Windows.

### 14.5. Threads Can Share I/O State

Two threads can share an open file object or socket per API rules. Writing concurrently to the same stream without ordering can **interleave bytes** or break invariants depending on API buffering.

A multithreaded design must specify clearly:

1. Who **owns** each resource.
2. Who may **read/write**.
3. Which operations need **locks or serialization**.
4. When the resource is **closed**.

### 14.6. Shared Memory Does Not Automatically Imply Consistency

Mapping shared memory lets two processes access the same bytes, yet **provides zero transactions or locks on its own**. Concurrent mutable updates across processes still require cross-process synchronization and proper memory ordering.

## 15. Inter-Process Communication (IPC)

**Inter-Process Communication (IPC)** enables processes to exchange information or coordinate without assuming a shared variable namespace.

| Mechanism | Idea | Best For | What Must Be Handled |
| --- | --- | --- | --- |
| **Pipe** | Byte stream / channel between reader and writer | Connecting processes, unidirectional streams | Closing pipe ends, EOF, backpressure |
| **Message queue** | Sending/receiving structured messages | Distributing work or events | Ordering, size limits, retries, durability |
| **Shared memory** | Shared mapped memory region | Large data with minimal copying | Locks, layout, lifetimes, synchronization |
| **Socket** | Protocol endpoint communication | Same-host or networked IPC | Connections, framing, timeouts, security |
| **File / database** | Shared persistent storage access | Durable shared state | Locking, transactions, consistency |
| **Signal / event** | Event notifications or control triggers | Shutdown, wakeups, signaling | Handler safety, lost/coalesced signals |

### 15.1. Pipes Do Not Preserve Business Messages

For a **byte-stream** pipe, the reader receives raw bytes. If the sender writes:

~~~text
42|CS-101|complete
~~~

the receiver must understand **encoding, delimiters, message lengths, escaping, and EOF**. A single `read` never guarantees returning **one "logical message"** across interfaces.

### 15.2. IPC Differs from Calling a Function in the Same Process

~~~text
Function call:
    function(argument_object)
    typically passes runtime references/values directly

IPC:
    serialize / copy / share buffers
    via kernel, queue, socket, or shared mapping
    receiver parses / reconstructs data
~~~

Across IPC, **object identity** and pointers from the sender lose meaning in the receiver. Address `0x1000` in process A does not identify an object in process B.

### 15.3. Example: Parent Communicating with Child via `stdout`

~~~python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "print('lesson-ready')"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    timeout=5,
    check=True,
)

assert result.stdout.strip() == "lesson-ready"
~~~

Here `stdout` serves as a channel carrying **child output back to parent**. With `check=True`, Python raises `CalledProcessError` if the child exits non-zero.

### 15.4. Backpressure

A producer can emit messages faster than a consumer processes them. Without bounded queues or flow control, queued data grows until **RAM or disk runs out**.

Consider:

- Bounded queues.
- Blocking producers when full.
- Rejecting or throttling new requests.
- Coalescing or shedding droppable work per contract.
- Tracking **queue depth, item age, and processing time**.

Backpressure is not merely an optimization; it is core to worker **lifecycle and overload resilience**.

### 15.5. Safe Serialization

When receiving bytes from another process or the network, never feed **untrusted payloads** into deserializers capable of arbitrary code execution.

For example, Python's `pickle` is unsafe for untrusted inputs; JSON or schema-validated formats with explicit limits suit most APIs better. Even with JSON, always validate **types, size, nesting depth, permissions, and semantics** after parsing.

## 16. Thread Synchronization: Race Conditions, Critical Sections, and Locks

Because threads share objects in memory, code correctness depends not only on **written instructions** but also on **interleaving execution schedules**.

### 16.1. Lost Update

Suppose `count = 0`. Two threads run:

~~~text
read count
compute count + 1
write count
~~~

One possible schedule:

~~~text
T1 reads 0
T2 reads 0
T1 computes 1
T2 computes 1
T1 writes 1
T2 writes 1
~~~

Final value is `1` instead of `2`. This is a **lost update**.

### 16.2. Critical Section

A **critical section** is code manipulating shared resources that requires mutual exclusion / synchronization to preserve invariants.

~~~python
import threading


class SafeCounter:
    def __init__(self) -> None:
        self._value = 0
        self._lock = threading.Lock()

    def increment(self) -> None:
        with self._lock:
            self._value += 1

    def read(self) -> int:
        with self._lock:
            return self._value


counter = SafeCounter()
counter.increment()
assert counter.read() == 1
~~~

For **threads respecting this lock on the same instance**, the lock protects read–modify–write. No local Python lock protects a database row updated across multiple processes or machines.

### 16.3. Race Conditions Extend Beyond Counters

Example:

~~~text
T1: checks seats > 0
T2: checks seats > 0
T1: inserts registration
T2: inserts registration
~~~

Two requests both observe the last available seat and both register. When authoritative state lives in a database, protect invariants with **transactions, conditional updates, constraints, and proper isolation**; locking in one worker's RAM is insufficient.

### 16.4. Mutexes, Semaphores, and Condition Variables

| Tool | Idea | Example |
| --- | --- | --- |
| **Mutex / Lock** | Mutual exclusion on a critical region | Protecting shared in-memory structure |
| **Semaphore** | Counting permits/slots into a region | Limiting concurrent resource users |
| **Condition variable** | Waiting for protected state predicate to change | Consumer waiting for non-empty queue |
| **Event** | Signaling a flag/state change across threads | Shutdown notification |
| **Barrier** | Synchronizing participants at a phase boundary | Waiting for all workers to finish a step |
| **Thread-safe queue** | Exchanging items with built-in sync | Producer–consumer pipelines |

A counting semaphore letting up to \(k\) tasks enter **does not make shared-object mutations atomic** if multiple permitted tasks modify the same state concurrently.

### 16.5. Producer–Consumer with a Queue

~~~python
import queue
import threading

jobs: queue.Queue[int | None] = queue.Queue(maxsize=8)
results: list[int] = []


def consumer() -> None:
    while True:
        item = jobs.get()
        try:
            if item is None:
                return
            results.append(item * item)
        finally:
            jobs.task_done()


t = threading.Thread(target=consumer)
t.start()

for value in (2, 3, 4):
    jobs.put(value)
jobs.put(None)             # Sentinel telling consumer to stop

jobs.join()               # Wait until all items have task_done()
t.join()                  # Wait for the thread to exit

assert results == [4, 9, 16]
~~~

Notes:

- `Queue` provides synchronized thread-safe communication.
- `maxsize=8` caps backlog in this example.
- Sentinel `None` works because **valid jobs are integers**, never `None`.
- `jobs.join()` waits until queued items are marked done via `task_done()`, without proving durable persistence or external success.
- Because there is **one consumer**, `results` appends in delivery order; with multiple consumers, outputs can reorder and need extra synchronization per contract.

### 16.6. Why Avoid Busy-Waiting Loops?

~~~python
# Anti-pattern example: busy wait
while not ready:
    pass
~~~

This loop can **burn CPU** polling a flag. Across threads, plain flags also raise **memory visibility** issues; never treat a raw busy-wait loop as portable or correct synchronization.

Use **events, condition variables, queues, or proper synchronization primitives**.

## 17. Deadlock, Livelock, Starvation, and Priority Inversion

Different "lack of progress" failures must be distinguished accurately.

### 17.1. Deadlock: Circular Waiting

Suppose two locks A and B:

~~~text
Thread T1                     Thread T2
---------                     ---------
holds Lock A                  holds Lock B
waits for Lock B              waits for Lock A
       |                          |
       +------ no progress -------+
~~~

Without cycle breaking or timeouts, both **wait indefinitely**.

### 17.2. Four Classic Conditions

A classic description of four conditions that **must hold simultaneously** for resource deadlock:

1. **Mutual exclusion:** at least one resource cannot be freely shared.
2. **Hold and wait:** tasks hold resources while waiting for others.
3. **No preemption:** held resources cannot be forcibly taken away.
4. **Circular wait:** a cycle of tasks waiting on one another exists.

Breaking one condition by design helps prevent deadlocks within that model. Still, this is a **theoretical framework**, not an automatic detector for all stalls in distributed systems.

### 17.3. Global Lock Ordering

A widely effective rule: **acquire multiple locks in one consistent global order**.

~~~python
import threading

lock_a = threading.Lock()
lock_b = threading.Lock()


def update_both() -> None:
    with lock_a:
        with lock_b:
            # Operation needing both A and B;
            # no real data mutated here.
            pass
~~~

If every path needing both locks always acquires `lock_a` before `lock_b`, the cycle **T1 holds A waiting for B / T2 holds B waiting for A** cannot occur from inverted ordering.

### 17.4. Starvation

A task remains ready yet **never gets scheduled/resources long enough** because higher-priority or favored competitors keep winning—for example, strict priority scheduling starving low-priority jobs indefinitely.

This differs from **deadlock**: under starvation, **other tasks keep making progress**.

### 17.5. Livelock

Two tasks continuously **change actions trying to yield to each other** yet still complete no useful work. They keep executing instructions without **business progress**.

Livelock differs from deadlock in that tasks **are not necessarily blocked**; they may be actively spinning on CPU.

### 17.6. Priority Inversion

A high-priority task needs a resource held by a low-priority task. If medium-priority tasks keep saturating the CPU, the low-priority task never runs to **release the resource**, stalling the high-priority task indefinitely.

Real-time systems may use **priority inheritance** or **priority ceiling** protocols in synchronization primitives to mitigate this. Never assume high priority alone guarantees deadlines.

### 17.7. Timeouts Do Not Guarantee Freedom from Deadlock

Timeouts let a call **bail out** instead of hanging forever, yet if locks remain broken, resources leak, or retries fire immediately, the system degrades into **livelock, starvation, or retry storms**.

Design clearly:

- Lock acquisition/release rules.
- Resource ownership.
- Transaction boundaries.
- Timeouts and cleanup.
- Error codes reflecting actual state.

## 18. Coroutines, Tasks, and Threads: Do Not Confuse Scheduling Layers

The word "task" carries different meanings across OSes and frameworks. In Python `asyncio`, a **Task** schedules a **coroutine** on an event loop; it is **not an OS thread or process**.

### 18.1. Coroutines Yield Cooperatively

~~~python
import asyncio


async def fetch_lesson(index: int) -> str:
    await asyncio.sleep(0.01)
    return f"Lesson-{index}"


async def main() -> list[str]:
    tasks = [
        asyncio.create_task(fetch_lesson(i))
        for i in range(3)
    ]
    return await asyncio.gather(*tasks)


if __name__ == "__main__":
    assert asyncio.run(main()) == [
        "Lesson-0", "Lesson-1", "Lesson-2"
    ]
~~~

Here three tasks **interleave progress on one event loop**. A suitable `await` gives the runtime a chance to switch to another task.

### 18.2. A CPU-Bound Coroutine Stalls the Event Loop

~~~python
async def bad_cpu_work() -> int:
    total = 0
    for i in range(10_000_000):
        total += i
    return total
~~~

There is no `await` inside the loop. Running on a single-threaded event loop, this coroutine monopolizes the loop thread until completion or runtime interruption, starving other tasks.

Replacing `def` with `async def` **never automatically parallelizes CPU work**.

### 18.3. Cancellation Is a Request, Not Instant Termination

An async task can be requested to cancel. The runtime injects cancellation at suspension points. If the task ignores cancellation or already triggered work on an external service, a **cancel request** does not automatically undo remote side effects.

### 18.4. Comparing Four Concepts

| Concept | Scheduled By | Memory | How Stopped / Awaited |
| --- | --- | --- | --- |
| Process | OS and runtime | Typically private address space | `exit`, `wait`, `terminate` per OS |
| OS thread | OS scheduler and runtime | Typically shared process address space | `return`, `join`, signal/event mechanisms |
| Async task / coroutine | Event loop / runtime | Inside process per runtime semantics | `await`, cancellation |
| Queue job | Work queue / orchestrator | Payload/state persisted per system | `ack`, retry, fail, cancel per contract |

One **job** may run sequentially across multiple processes on retries. One **async task** lives briefly inside one process. They are not interchangeable labels for the same entity.

## 19. Long-Running Servers: Startup, Readiness, Running, and Shutdown

A web server does not simply "get created and run forever." Its **operational lifecycle** is richer than the five-state OS process diagram.

~~~text
STARTING
    |
    | load config, initialize resources
    v
INITIALIZING
    |
    | connect dependencies / warm up
    v
READY
    |
    | accept and handle requests
    v
SERVING
    |
    | receive shutdown / deploy signal
    v
DRAINING
    |
    | stop accepting new work, wait for in-flight work
    v
STOPPING
    |
    | close resources, return exit status
    v
STOPPED
~~~

These are **application logical states**, not identical kernel process state names. At the OS level, server threads cycle through **Running, Ready, or Waiting** during any of those phases.

### 19.1. Readiness Differs from Liveness

- **Liveness**: is the process/service alive according to health criteria?
- **Readiness**: should the service **accept new traffic** right now?

For instance, a live process still loading caches may be **live yet not ready**. A service **draining** may stay alive to finish active requests while rejecting new ones.

### 19.2. Never Report Ready Too Early

If a service opens traffic before loading mandatory config or running required migrations, orchestrators send requests into immediate failures. Readiness must verify **true serving prerequisites per contract**, not merely "PID exists."

### 19.3. Draining

During **graceful shutdown**, a service typically:

1. Stops accepting new work or marks itself **not ready**.
2. Finishes in-flight work up to a deadline.
3. Flushes/commits required outputs.
4. Closes connections, workers, and resources.
5. Exits the process.

Not every request can finish before the shutdown deadline. Systems need a clean policy for **unfinished work** so clients or queues detect or retry safely.

### 19.4. Worker Pools and In-Flight Capacity

Suppose a server runs 8 worker threads, each blocking 2 seconds on a network dependency. Thread count alone does not fix throughput: latency, CPU, connection caps, databases, queues, and external limits all interact.

Accepting traffic faster than capacity grows queues indefinitely while the process still looks "alive." Operational design must balance **capacity, backpressure, timeouts, and active concurrency**.

## 20. Stop Requests, Graceful Termination, and Forceful Termination

When stopping a program, distinguish:

- **Stop request:** sending a signal or flag asking the app to shut itself down.
- **Graceful termination:** giving the app time to drain and clean up.
- **Forceful termination:** OS or operator kills the process before cleanup finishes.

### 20.1. POSIX Signals and Applicability Limits

On many POSIX systems:

- `SIGTERM` commonly **requests termination**, allowing handlers to run cleanup.
- `SIGKILL` causes **unconditional termination that cannot be caught or ignored** per POSIX semantics.
- `SIGINT` typically reflects interactive interrupt, e.g., Ctrl+C in a terminal.

Default actions, custom handlers, and signal permissions vary by process and privilege. **Never apply POSIX signal rules verbatim to Windows.**

### 20.2. Do Not Rely on `finally` After Forceful Termination

~~~python
resource = acquire_resource()
try:
    do_work(resource)
finally:
    resource.close()
~~~

This conceptual pattern assumes those functions are defined in real code. `finally` runs when execution **leaves the block normally under language control flow**, not upon **force kills, power loss, or hard native crashes**.

For durable state, **the OS, database, and supervisor** must recover safely even when cleanup callbacks never run.

### 20.3. Stop Event Example for a Thread

~~~python
import threading


def worker(stop_event: threading.Event) -> None:
    while not stop_event.is_set():
        # Wait at most 0.05s or until signaled to stop.
        if stop_event.wait(0.05):
            break
        # Perform one small unit of work here.


stop = threading.Event()
t = threading.Thread(target=worker, args=(stop,))
t.start()

stop.set()
t.join(timeout=2)
assert not t.is_alive()
~~~

This illustrates **cooperative cancellation**: the thread polls the signal and returns cleanly. A thread stuck in an unbounded blocking I/O call without a timeout will not respond promptly to an `Event`.

### 20.4. `join(timeout)` Does Not Kill the Thread

A thread can remain alive after `join(timeout)` returns. Always check **`is_alive()`** and handle timeouts explicitly rather than assuming "waited 2 seconds" means "thread definitely stopped."

### 20.5. Terminating Child Processes with Deadlines

For children launched via `subprocess.Popen`, `terminate`/`kill` semantics depend on platform. Applications should:

1. Define a clear **deadline**.
2. Send a graceful stop request.
3. Wait up to the deadline.
4. Escalate to forceful termination if permitted.
5. **Reap the child process** and close pipes/streams.

Local termination never automatically rolls back **database or network requests** already dispatched by the child.

## 21. Parent–Child, Supervision, and Process Group Lifecycles

In multi-process systems, a parent or supervisor must track:

- Which children remain alive?
- Which exited cleanly vs. failed?
- Should failed workers restart?
- Which in-flight tasks need retries?
- On shutdown, should **individual children**, **process groups**, or the whole service stop?

### 21.1. Process Tree

~~~text
Service manager
       |
       +-- Web server (parent)
               |
               +-- Worker P1
               |
               +-- Worker P2
               |
               +-- Worker P3
~~~

This tree is a common organizational structure, though group-management APIs and policies vary across OSes.

### 21.2. Parent Exiting Before Child

On POSIX, when a parent exits, surviving children can be **reparented** to an appropriate supervisor process per OS rules. Children do not automatically die with the parent.

Hence "killing the parent" **does not guarantee all descendants stopped**. Multi-process trees need process groups, job objects, or supervisors plus safe resource limits.

### 21.3. Supervisors and Restart Policies

Supervisors watch workers and restart crashes. Yet **unbounded restarts with no backoff** create crash loops that waste resources and mask root causes.

Restart policies should consider:

- Transient failure vs. permanent misconfiguration?
- Retry budgets and exponential backoff.
- Startup deadlines and health progress checks.
- Did in-progress tasks already commit?
- Is reprocessing idempotent?

### 21.4. Containers Do Not Replace Process Lifecycles

Containers provide **packaging and isolation boundaries** via OS mechanisms, without collapsing all processes inside into one magical single process. A container can run multiple processes/threads, though operational best practices require clear **PID 1 signal forwarding and child reaping**.

If PID 1 inside a container ignores signals or fails to reap zombies, shutdowns hang or leak state.

### 21.5. Stopping an App Does Not Erase Persistent Data

When all server processes exit, data **committed to a database** is expected to remain intact. In contrast, state kept only in **RAM or non-durable in-memory queues** is lost.

Distinguishing process lifetime from **data lifetime and durability** is fundamental.

## 22. Protection and Execution Privileges

OSes use processes as a primary boundary for **isolation, permissions, and resource limits**.

### 22.1. Virtual Address Spaces

In modern OSes, processes have **separate virtual address spaces**:

~~~text
Process A: VA 0x1000 --> Physical page X
Process B: VA 0x1000 --> Physical page Y
~~~

Two processes can hold the **exact same virtual address** while pointing to distinct physical frames. Explicit shared memory via OS mechanisms maps shared pages under explicit permissions.

### 22.2. Memory Permissions

Pages/regions carry read, write, and execute permissions. Invalid accesses trigger hardware exceptions handled by the OS.

This makes it **unlikely for one process to overwrite another process's private memory via a plain pointer**, unlike threads inside one process sharing one address space without inter-thread hardware walls.

Still, process isolation never stops all failures: shared files, sockets, databases, misconfigured privileges, or kernel bugs can affect multiple processes.

### 22.3. Privileges and Sandboxes

Each process runs with an **identity and set of permissions**. The **least privilege** principle grants only minimal required rights and avoids broad read/write authority.

Merely spawning a separate process does not make untrusted code safe. Restrict filesystem access, networking, resource quotas, syscalls, IPC, and input validation per environment.

### 22.4. Resource Limits

The OS, container runtime, or service manager can cap:

- CPU.
- Memory.
- Open file descriptors/handles.
- Process/thread counts.
- I/O throughput or rates.
- CPU time or task execution limits.

A process can be killed for **exceeding resource limits** without ever executing high-level application error handlers. Systems therefore need **monitoring and external recovery**, not just `try/except`.

## 23. Latency, Queues, and Worker Capacity

Process/thread layout shapes **throughput and latency**, requiring sound analytical models.

### 23.1. CPU Time vs. Wait Time

A single request might break down as:

~~~text
Parse input                  2 ms CPU
Query DB                    80 ms wait/I/O
Validate result              3 ms CPU
Write response               5 ms wait/I/O
~~~

Numbers are **hypothetical illustrations**, not benchmarks of a real service.

Simple observed latency totals ~90 ms while direct application CPU compute is only ~5 ms (excluding other CPUs and overhead). Adding threads or coroutines hides wait time, yet the DB itself may remain the bottleneck.

### 23.2. Little's Law

In a stable system under consistent measurement boundaries:

\[
L=\lambda W,
\]

where:

- \(L\): average number of concurrent jobs in the system.
- \(\lambda\): average throughput (jobs/second).
- \(W\): average time a job spends in the system, including wait time in that scope.

Hypothetical example: at 100 requests/second with 0.2 s average time in system:

\[
L=100\cdot0.2=20.
\]

This **does not dictate running exactly 20 OS threads**: requests may be multiplexed via async, multiple processes, or staged queues; in-system count differs from actively executing CPU count.

### 23.3. Why Overload Inflates Wait Times

As arrival rate approaches or exceeds sustainable service rate, **queues grow**. Without bounded backlogs, queue delays explode even while CPUs and processes stay busy.

Adding workers sometimes boosts throughput; yet if all workers contend on **one locked DB table or a rate-limited external API**, more workers worsen contention.

### 23.4. Amdahl's Law

If a fraction of work must run sequentially, parallel speedup is bounded. In a simplified model with sequential fraction \(s\) and \(p\) processing units:

\[
\mathrm{Speedup}(p)\le
\frac{1}{s+\frac{1-s}{p}}.
\]

For instance, if \(s=0.2\), as \(p\to\infty\), ideal speedup cannot exceed \(1/0.2=5\) under this model.

This excludes communication, synchronization, cache, and I/O overhead, so real speedup can be lower.

### 23.5. Metrics Worth Tracking

A worker service should monitor:

- Active worker counts.
- Queued, in-flight, failed, and completed job counts.
- Queue wait latency and processing duration.
- CPU time, memory, and open descriptor/handle counts.
- Timeout/retry rates.
- Blocked threads and lock contention where tooling supports it.
- Graceful shutdown duration and drained/unprocessed work.

Never look at **"low CPU utilization"** alone and declare the system healthy; workers may be **stalled on DB, network, locks, or queues**.

## 24. Case Study: Multi-Worker Grading System

A learning platform accepts student submissions. Grading an attempt may require:

1. Receiving the request and verifying the student.
2. Recording an **attempt ID**.
3. Enqueuing the grading job.
4. A worker reading the submission and computing scores.
5. Writing results to the database.
6. Notifying / letting the client poll results.

These steps may span **multiple processes, threads, or async tasks**—for example, an API web server, a queue broker, and worker processes computing grades.

### 24.1. Illustrative Architecture

~~~text
                   Learner
                      |
                      v
               HTTP API server
                      |
        authenticate, create attempt_id
                      |
                      v
             Database / outbox
                      |
                      v
                  Job Queue
                /     |     \
               v      v      v
          Worker 1 Worker 2 Worker 3
               \      |      /
                \     |     /
                      v
             Results Database
                      |
                      v
                 Status API
                      |
                      v
                   Learner
~~~

This is a conceptual architecture. Small apps can grade inside the API process; add queues and separate worker processes only when **scale, duration, or fault isolation** justifies the complexity.

### 24.2. Application Job States Differ from OS Process States

For grading, we can define:

~~~text
CREATED -> QUEUED -> PROCESSING -> COMPLETED
                       |
                       +-------> RETRY_PENDING -> QUEUED
                       |
                       +-------> FAILED_FINAL
                       |
                       +-------> CANCELLATION_REQUESTED
~~~

This is a **business state machine** for a job, not kernel process states.

A worker process can be **Running on CPU** while the job is `PROCESSING`, or **Waiting on I/O** while the DB still records the job as `PROCESSING`.

### 24.3. Job State Requires an Authoritative Store

If `status = "PROCESSING"` lives only in one worker's RAM dictionary, crashing loses that state. Recoverable jobs need durable storage (DB or durable queue) and rules for **leases, acks, retries, or reconciliation**.

Never assume **"worker PID is alive"** guarantees the job is healthy and progressing.

### 24.4. Why Idempotency Matters

Suppose a worker computes and **commits results** yet crashes before acking the broker. The broker redelivers the job:

~~~text
Worker P1 grades submission
       |
       v
Commit result to DB
       |
       X  process crashes before ack

Broker redelivers job
       |
       v
Worker P2 re-grades / reconciles
~~~

If re-running **inserts a duplicate result row** or increments attempt counts wrongly, the system breaks invariants. Solid designs use **stable attempt IDs**, uniqueness constraints, and conditional updates so duplicate delivery stays safe.

Never check only "has this worker seen the job in RAM," since a new worker has fresh RAM.

### 24.5. Protecting Business Keys

Conceptual schema:

~~~sql
CREATE TABLE grading_results (
    attempt_id VARCHAR(100) PRIMARY KEY,
    learner_id VARCHAR(100) NOT NULL,
    score INTEGER NOT NULL,
    graded_at TIMESTAMP NOT NULL
);
~~~

This schema illustrates **uniqueness keyed by `attempt_id`**. Real systems add foreign keys, authorization checks, score bounds, transactions, and result versioning.

### 24.6. Mid-Work Worker Shutdown

A clean shutdown flow:

1. Stop pulling new jobs.
2. Let the current job finish up to a deadline.
3. Commit finished results.
4. Ack/mark completion **per queue contract**.
5. Release or allow unfinished jobs to be redelivered.
6. Close connections and exit.

If a worker is **force-killed**, cleanup handlers will not run. The broker/DB must detect **expired leases and reassign work** when supported by the contract.

### 24.7. Distinguishing API Timeout from Job State

A learner invokes the grading endpoint and times out after 3 seconds. If the job actually remains queued/running, never tell the client **"submission definitely failed to register."** A robust design returns an **`attempt_id`** upon acceptance and exposes:

~~~text
GET /attempts/{attempt_id}
~~~

for polling status. Exact HTTP status codes depend on the API contract; the core principle is never conflating **request timeout** with **job failure**.

### 24.8. Invariants Worth Testing

Examples:

- Every `attempt_id` belongs exclusively to the authorized learner per rules.
- One attempt never produces **two conflicting final grades**.
- Workers evaluate against **trusted answer keys**.
- Duplicate job delivery never inflates scores, attempt counters, or charges.
- Once marked `COMPLETED`, results are readable per API contract.
- `FAILED_FINAL` records carry diagnostic reasons without leaking secrets to learners.

### 24.9. Where Does the OS Process Lifecycle Touch This?

- **Create process:** service manager launches workers.
- **Ready:** worker waits for scheduler CPU time.
- **Blocked:** worker waits on message broker or DB.
- **Running:** worker parses and computes scores.
- **Exit:** worker stops gracefully or crashes.
- **Supervisor:** monitors workers and applies restart policies.

Many OS primitives interact directly inside **one everyday business workflow**.

## 25. Observing and Debugging Execution Lifecycles

When a program "hangs," the first job is identifying **which entity is in which state**.

### 25.1. Diagnostic Questions

1. Does the process exist? Is it the original process or a reused PID?
2. Did it finish initializing and become **ready**?
3. How many threads exist?
4. Are threads running on CPU, waiting on I/O, blocked on locks, or idle on a queue?
5. Is CPU saturated or throttled?
6. Have memory or descriptor/handle limits been hit?
7. Are zombie children accumulating, or are workers crash-looping?
8. Is a DB transaction, socket, or lock held/awaited abnormally long?
9. Have deadlines expired while external side effects **may already have committed**?

### 25.2. Common Tools

Depending on OS:

- Linux/Unix-like: `ps`, `top`, `htop`, `pidstat`, `strace`, `lsof`, debuggers, profilers where installed and permitted.
- Windows: Task Manager, Resource Monitor, Process Explorer, Performance Monitor, and native debuggers.
- In-application: thread dumps, distributed traces, structured logs with request IDs, queue metrics, connection-pool stats, task states.

No single tool **automatically explains business semantics**. Low CPU can mean I/O wait; high CPU can mean busy-waiting; OS thread wait states rarely identify **which business job stalled**.

### 25.3. Correlated Logs

An event log entry might look like:

~~~json
{
  "event": "grading_started",
  "attempt_id": "attempt-482",
  "worker_id": "grading-worker-2",
  "pid": 3142,
  "request_id": "req-812"
}
~~~

Values are illustrative. `attempt_id` is a durable business identifier, whereas PID is **ephemeral execution metadata**.

Never log **passwords, access tokens, private learner submissions**, or secrets for debugging convenience. Scope log fields to operational need and access controls.

### 25.4. Thread Dumps and Stack Traces

A thread dump might show:

~~~text
Thread-1: waiting on Lock A
Thread-2: waiting on Lock B
Thread-3: reading socket
~~~

Combine dumps with **lock ownership**, full call stacks, and state history to tell true deadlock apart from normal waiting. One instantaneous snapshot rarely proves a task **will never progress**.

### 25.5. Time-Series Data Over Snapshots

To diagnose rising RAM, leaked sockets, or hanging workers on exit, track metrics **over time**:

- Startup baseline.
- Request/job rate.
- Live process/thread counts.
- Memory and open descriptor counts.
- Shutdown start timestamp.
- Remaining resources seconds after shutdown began.

Single snapshots miss gradual resource leaks.

## 26. Testing Lifecycles: Beyond Testing Pure Compute Functions

Unit-testing a scoring function does not prove a worker process starts, cancels, and recovers cleanly.

### 26.1. Testing Child Processes and Exit Status

~~~python
import subprocess
import sys


def run_child_and_get_status() -> int:
    result = subprocess.run(
        [sys.executable, "-c", "import sys; sys.exit(3)"],
        timeout=5,
        check=False,
    )
    return result.returncode


assert run_child_and_get_status() == 3
~~~

This verifies the parent observes **child exit status** via the API. It does not cover signals, hard crashes, or resource quotas.

### 26.2. Testing Thread Completion

~~~python
import threading

flag = threading.Event()


def mark_done() -> None:
    flag.set()


thread = threading.Thread(target=mark_done)
thread.start()
thread.join(timeout=2)

assert not thread.is_alive()
assert flag.is_set()
~~~

`join(timeout)` does not guarantee the thread finished; always **verify live status after waiting**.

### 26.3. Testing Deadlines

When testing timeouts:

- Use clear bounded deadlines.
- Avoid infinite waits inside tests.
- Reap/clean up surviving workers/children per contract.
- Separate **operation timeout** from **test suite timeout**.
- Avoid brittle tight millisecond assertions sensitive to OS scheduling jitter.

A test expecting a thread to finish in 1 ms becomes **flaky** under scheduler load even when code is correct.

### 26.4. Testing Race Conditions

Running two threads once never proves code is race-free. You should:

- Specify data invariants explicitly.
- Exercise varied interleavings in tests.
- Use stress tests and race detectors where supported.
- Guarantee **correct synchronization/transactions by design**, rather than hoping tests stumble onto bugs.

Passing 10,000 stress iterations **still does not prove** correctness for every possible interleaving.

### 26.5. Testing Graceful Shutdown

Suppose a worker is processing a job when stop arrives:

~~~text
T0: worker is PROCESSING job A
T1: shutdown requested
T2: worker stops pulling new jobs
T3: job A completes and commits
T4: worker acks and closes connections
T5: process exits
~~~

Verify **states of job A and pending jobs** after shutdown. If the worker dies right after T3 before acking, **job A can be redelivered**, so duplicate delivery must also be tested.

### 26.6. Layered Testing

| Test Layer | What It Verifies | What It Does Not Prove Alone |
| --- | --- | --- |
| Unit tests | Scoring logic, job state transitions | Process shutdown, real I/O |
| Integration tests | Queues, DB transactions, workers | All real infrastructure failures |
| Concurrency tests | Races across sampled schedules | All possible interleavings |
| Fault injection | Simulated crashes, timeouts, disconnects | Every real-world failure mode |
| End-to-end tests | API to learner results | Infinite input domains formally |

Each layer supplies distinct evidence of **correctness and resilience**.

## 27. Common Misconceptions

| Wrong Claim | Why It Is Wrong | Better Understanding |
| --- | --- | --- |
| "Programs and processes are the same." | One program file can run multiple times or not at all. | A program is a description; a process is a managed running instance. |
| "An application always has one PID." | Apps can spawn multiple processes. | App boundaries differ from OS process boundaries. |
| "Having a PID means running on CPU." | Processes/threads can be Ready, Waiting, Stopped... | Inspect scheduling states. |
| "Waiting and Ready mean the same thing." | Ready is CPU-eligible; Waiting awaits an event. | Distinguish why a task is not currently executing. |
| "Blocking I/O halts every process on the machine." | Usually only the calling thread blocks. | The OS schedules other ready work. |
| "A context switch copies all RAM." | Saves/restores CPU context and mapping references. | Process memory is not copied on every CPU switch. |
| "Every system call is a context switch." | User/kernel transitions do not always switch threads. | Distinguish privilege switch from entity switch. |
| "Threads always run in parallel." | Single cores interleave; runtimes impose rules. | Concurrency differs from parallelism. |
| "Threads use local variables so races are impossible." | Locals can point to shared heap objects. | Identify what underlying state is actually shared. |
| "The GIL guarantees Python data is thread-safe." | GIL does not replace app invariants; builds also vary. | Use explicit locks/queues/atomics as needed. |
| "More threads is always faster." | Switching, contention, RAM, and GIL create limits. | Measure by CPU-bound/I/O-bound traits and load. |
| "`join(timeout)` kills the thread on timeout." | It only stops waiting; the thread may keep running. | Check `is_alive()` and use cooperative cancellation. |
| "Daemon threads always finish cleanup." | Interpreter exit can cut them off abruptly. | Design explicit shutdown signals and joins. |
| "Async tasks are OS threads." | Coroutines are scheduled by the runtime event loop. | Separate async task, OS thread, and process layers. |
| "`fork` copies all RAM immediately." | Modern OSes typically use COW. | Distinguish logical isolation from physical optimization. |
| "`exec` always creates a new process." | POSIX `exec` replaces the current process image on success. | Distinguish `fork` from `exec`. |
| "When a parent dies, all children die." | Orphans can survive and reparent per OS rules. | Manage process groups/supervisors explicitly. |
| "Orphans and zombies are identical." | Orphans are alive; zombies exited awaiting reaping. | Track state and parent–child relationships. |
| "Child exit instantly wipes all metadata." | POSIX retains exit status until reaped. | Reap children via `wait`/API. |
| "`SIGTERM` and `SIGKILL` clean up identically." | `SIGKILL` cannot be caught for cleanup on POSIX. | Separate graceful vs. forceful termination. |
| "Killing a client rolls back remote calls." | Remote servers may already have committed. | Use idempotency and reconciliation. |
| "One mutex in a web worker protects the DB." | Workers span processes or machines. | Enforce invariants at the authoritative DB/store. |
| "Low CPU means the service is healthy." | Threads may be blocked on DB, locks, or queues. | Monitor latency, backlogs, and dependencies. |
| "A container is a process." | Containers package/isolate environments holding 1+ processes. | Distinguish container lifecycle from process trees. |

### 27.1. A Method for Auditing Claims

When told "this worker is running," ask:

1. Does "running" mean an **OS thread actively on CPU** or just a **claimed job**?
2. Has the process **finished initializing and become ready**?
3. Is the task **waiting on I/O or a lock**?
4. What invariant prevents **duplicate output** upon retry?
5. If killed right now, **which resources and data persist**?

Being able to answer those questions matters far more than reciting five state names from memory.

## 28. Practice Exercises with Guided Solutions

### Exercise 1 — Program or Process?

**Prompt:** One `grade.py` file sits on disk. Two terminals launch Python on it during overlapping windows. How many programs and how many processes exist?

**Guided solution:** There is **one program/script file** being executed, while **two distinct Python processes** run it simultaneously, each with its own context and PID per OS rules.

### Exercise 2 — One Tab, Many Processes

**Prompt:** A browser shows one open window while the OS lists several related PIDs. Is that a bug?

**Guided solution:** Not necessarily. Applications routinely split components across processes for fault isolation, sandboxing, or work separation. Window counts need not match process counts.

### Exercise 3 — Ready vs. Waiting

**Prompt:** Thread T has all needed inputs yet awaits CPU scheduling. What five-state label applies? What if it is blocked waiting on a socket read?

**Guided solution:** The first case is **Ready**; the second is **Waiting/Blocked** when blocking I/O suspends the thread awaiting the event.

### Exercise 4 — I/O Completion

**Prompt:** A thread was Waiting on a file read. When data becomes ready, does it instantly enter Running?

**Guided solution:** Not necessarily. In the five-state model it returns to **Ready**, waiting for the scheduler to assign a CPU core.

### Exercise 5 — Preemption

**Prompt:** A running thread exhausts its time slice before finishing. What transition happens?

**Guided solution:** Normally **Running → Ready**. CPU context is saved by the OS so it can resume cleanly later.

### Exercise 6 — FCFS

**Prompt:** A, B, and C arrive at time 0 with CPU bursts 8, 3, and 1. Under FCFS in order A–B–C, what is the average waiting time?

**Guided solution:** Waiting times are 0, 8, and 11; average \((0+8+11)/3=19/3\).

### Exercise 7 — SJF

**Prompt:** Using the three jobs from Exercise 6 with known bursts run in order C–B–A, what is the average waiting time?

**Guided solution:** 0, 1, 4; average \(5/3\). This assumes known bursts and simultaneous arrival at time 0.

### Exercise 8 — Round Robin

**Prompt:** With A=8, B=3, C=1, quantum 2, and initial order A–B–C, when does C finish?

**Guided solution:** A runs 0–2, B runs 2–4, C runs 4–5, so C finishes at time 5 ignoring switch overhead and I/O.

### Exercise 9 — Thread vs. Process RAM Sharing

**Prompt:** Two threads hold references to the same dictionary. One modifies `dict["count"]`. Can the other see it? What about two separate processes?

**Guided solution:** Threads in the same process can observe updates to shared heap objects, requiring proper synchronization for correctness; two independent processes do not share a RAM dictionary merely by using the same variable name.

### Exercise 10 — Context Switch

**Prompt:** Why does switching from T1 to T2 not copy T1's entire heap elsewhere?

**Guided solution:** The system saves/restores necessary **CPU context and mapping state**; T1's memory stays managed in its address space without copying the heap per switch.

### Exercise 11 — System Call vs. Context Switch

**Prompt:** A thread calls a syscall and returns to user mode without running another thread. Did a privilege transition happen? Did a thread context switch happen?

**Guided solution:** A **user/kernel privilege transition** happened per the syscall mechanism; a **thread context switch** did not necessarily occur.

### Exercise 12 — `fork` and `exec`

**Prompt:** In the classic POSIX model, how do `fork` and `exec` differ?

**Guided solution:** `fork` creates a child process; a successful `exec` replaces the running program image within the calling process. Shells classically spawn a child via `fork` and let the child `exec` the target binary.

### Exercise 13 — Zombie or Orphan?

**Prompt:** A child exited before the parent called `wait`. What POSIX state describes the child? What if the parent exited while the child kept running?

**Guided solution:** An exited child awaiting status reaping is a **zombie**. A running child whose original parent terminated is commonly called an **orphan** and gets reparented.

### Exercise 14 — `join(timeout)`

**Prompt:** `t.join(timeout=1)` returns after one second. Can you assert `t` has stopped?

**Guided solution:** No. Inspect `t.is_alive()` or result signals; `join` with a timeout never terminates the thread itself.

### Exercise 15 — Daemon Threads

**Prompt:** Why shouldn't a background thread writing database records rely solely on `daemon=True` to ensure completion?

**Guided solution:** Daemon threads can be terminated abruptly without running cleanup when the interpreter exits. Design explicit shutdown signals, transaction safety, and commit/reconciliation checks.

### Exercise 16 — Race Condition

**Prompt:** T1 and T2 both read `count=0`, compute `1`, and write `1`. What bug is this?

**Guided solution:** A **lost update** from unsynchronized interleaved read–modify–write operations. Protect with locks or atomic updates at the true sharing boundary.

### Exercise 17 — Deadlock

**Prompt:** T1 holds lock A waiting for B; T2 holds B waiting for A. What progress failure is this?

**Guided solution:** **Deadlock** caused by a circular wait on resources. Prevent this cycle by requiring all code needing both to **acquire A before B**.

### Exercise 18 — Starvation and Livelock

**Prompt:** A low-priority thread is never picked while higher-priority threads run nonstop. Meanwhile, a pair of threads keep backing off for each other without finishing. Name both conditions.

**Guided solution:** The first is **starvation**; the second is **livelock**. Both differ from deadlock's inactive circular waiting.

### Exercise 19 — Semaphore

**Prompt:** A semaphore initialized with 3 permits lets at most how many tasks enter a guarded section simultaneously if each acquires and releases one permit?

**Guided solution:** At most 3. It **does not prevent data races** if all three tasks concurrently mutate the same shared counter without separate data synchronization.

### Exercise 20 — Async and CPU-Bound Code

**Prompt:** An `async def` coroutine runs a long compute loop containing no `await`. Does it automatically execute in parallel with other coroutines?

**Guided solution:** No. On a single-threaded event loop, it blocks other coroutines from progressing. Yield control periodically or offload CPU-bound work where appropriate.

### Exercise 21 — Readiness

**Prompt:** A web process has a live PID yet has not loaded config or bound its endpoints. Should it report ready?

**Guided solution:** Not yet, because it cannot serve requests properly yet. **Liveness** and **readiness** are distinct operational signals.

### Exercise 22 — Graceful Shutdown

**Prompt:** Upon receiving a stop request, what should a worker currently grading an important job do?

**Guided solution:** Stop accepting new work, finish or hand off the active job within a deadline, commit/ack per contract, clean up resources, and exit. Combine with external **retries/idempotency** in case of forced kills.

### Exercise 23 — Crash Between Commit and Ack

**Prompt:** A worker commits a grade yet crashes before acking the queue. The broker redelivers the job. What risk arises?

**Guided solution:** Double-recording scores or inflating attempt counts. Enforce `attempt_id` uniqueness constraints and **idempotent** reconciliation, rather than checking only in-memory worker state.

### Exercise 24 — Virtual Addresses

**Prompt:** Processes A and B both reference virtual address `0x1000`. Are they guaranteed to share the same physical RAM page?

**Guided solution:** No. Virtual address spaces are typically isolated; only explicit shared-memory mappings map a shared physical page.

### Exercise 25 — Little's Law

**Prompt:** A steady-state service handles 50 requests/second with an average 0.4 s residency time. What is the average number of concurrent requests in the system?

**Guided solution:** \(L=\lambda W=50\cdot0.4=20\). Do not infer the service must use 20 OS threads.

### Exercise 26 — Amdahl's Law

**Prompt:** If 10% of a workload cannot be parallelized, what is the maximum theoretical speedup as processor count approaches infinity?

**Guided solution:** With \(s=0.1\), the ceiling is \(1/s=10\) under simplified Amdahl's Law, ignoring overhead.

### Exercise 27 — Blocked vs. CPU Busy

**Prompt:** Web server CPU is only 5%, yet requests take seconds. Should you immediately blame slow scoring algorithms?

**Guided solution:** Not yet. It may be waiting on DB queries, network I/O, locks, queues, or connection caps. Measure CPU time, wall time, wait states, and external dependencies.

### Exercise 28 — Distinguishing Three Lifecycles

**Prompt:** An HTTP request completes, while the worker process remains running and the serving thread is ready for the next request. Is that contradictory?

**Guided solution:** No. The **request lifecycle** ended while **process and thread lifecycles** continue. Each layer has distinct states and termination rules.

## 29. Reasoning Process for Debugging Lifecycle Failures

When debugging reports like "the app hangs," "a task ran twice," or "a process won't shut down," walk through these steps:

**Step 1 — Identify the entity.** Is it a program file, process, thread, async task, or queue job?

**Step 2 — Check its state.** Is it Running, Ready, Waiting, Exited, or simply labeled `PROCESSING` in a DB?

**Step 3 — Identify the wait source.** CPU, I/O, lock, condition variable, network, database, or queue?

**Step 4 — Check ownership.** Who created the entity, who must `join`/`wait`/`reap` it, and who closes its resources?

**Step 5 — Map dependencies.** Which thread holds which lock, which job awaits which reply, which service calls which downstream dependency?

**Step 6 — Inspect sharing boundaries.** Do threads share RAM, do processes share a DB, is shared memory or IPC involved?

**Step 7 — Separate completion milestones.** How do "sent," "received," "committed," "acked," and "response returned" differ here?

**Step 8 — Check deadlines and cancellation.** When timers expire, who stops, what might still be running remotely, and what needs reconciliation?

**Step 9 — Measure with appropriate tools.** Inspect CPU, memory, process tree, thread dumps, lock waits, queue backlogs, and trace IDs.

**Step 10 — Verify invariants with tests.** Test restarts, timeouts, crashes, and concurrency—never only the happy path.

This workflow fits both one-off scripts and multi-user backend services.

## 30. Program – Process – Thread Checklist

~~~text
[ ] I distinguish a program file from a running process instance.
[ ] I do not assume one application equals exactly one process.
[ ] I know which process owns which address space and resources.
[ ] I know which thread owns its PC/stack and which data is shared.
[ ] I distinguish local variables from shared mutable heap objects.
[ ] I understand New, Ready, Running, Waiting, and Terminated.
[ ] I do not confuse Waiting with Ready or actively burning CPU.
[ ] I understand preemption and context switches.
[ ] I distinguish system calls from context switches.
[ ] I understand schedulers balance competing goals and tradeoffs.
[ ] I distinguish concurrency from parallelism.
[ ] I can classify CPU-bound vs. I/O-bound workloads.
[ ] I do not confuse async tasks with OS threads.
[ ] I do not assume the GIL automatically makes data thread-safe.
[ ] I place locks/queues/transactions at true sharing boundaries.
[ ] I recognize deadlock, starvation, livelock, and priority inversion.
[ ] I know suitable IPC tools and wire/framing contracts.
[ ] I enforce queue bounds, worker caps, timeouts, and backpressure.
[ ] I track who spawns, waits on, and reaps child processes.
[ ] I distinguish zombies, orphans, and live processes.
[ ] I check exit statuses, not merely whether a PID once existed.
[ ] I know join(timeout) does not kill a thread.
[ ] I design cooperative stop signals and shutdown deadlines.
[ ] I do not expect finally blocks to run after every force kill.
[ ] I distinguish service liveness from readiness.
[ ] I understand how jobs commit and ack per contract.
[ ] I enforce idempotency wherever queues or clients can retry.
[ ] I never use an in-process mutex as a substitute for DB constraints.
[ ] I monitor threads, processes, queues, and wait causes.
[ ] I test restarts, shutdowns, crashes, and concurrency.
~~~

**Conclusion:** A **program** describes work to be done; a **process** provides an OS-managed execution entity with an address space and resources; a **thread** is an execution flow with private register/stack context sharing process resources. The OS coordinates these entities through **creation, ready queues, running, waiting, wakeups, and termination**, while protecting memory, enforcing permissions, and supporting inter-process communication.

Looking deeper, real applications also manage **request, job, transaction, and service lifecycles**, which do not align 1-to-1 with process or thread lifetimes. Under concurrency, correctness demands **synchronization, clear resource ownership, error handling, bounded cancellation, child reaping, and durable state management**. Knowing **which entity is making progress, which state is shared, and who owns cleanup** forms the bedrock of reliable software on top of operating systems, networks, and databases.