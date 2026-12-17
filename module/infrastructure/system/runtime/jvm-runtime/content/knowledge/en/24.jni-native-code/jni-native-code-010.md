# Diagnosing Integration Issues Using JVM Tools Alongside OS Tools

When a Java application calls native code through JNI or uses third-party native libraries, the failure domain is no longer confined to the Java heap or Java stack traces. A request may hang in a system call, a thread may stall on a native lock, the process may crash from an invalid pointer access, or a container may run out of memory even though the heap is not full. Finding the root cause requires combining JVM evidence with OS-level process, thread, memory, and I/O state.

Each tool reveals only part of an incident. Thread dumps show Java stacks and thread states; JFR records activity over time; GC logs describe collection cycles; Native Memory Tracking categorizes part of HotSpot's native memory. OS tools reveal CPU usage, native threads, system calls, mappings, file descriptors, and kernel state. Core dumps paired with symbols enable crash analysis down to native instructions.

This lesson belongs to the JNI and native code section of the `RUNTIME_JVM_RUNTIME` module. The content builds an investigation workflow for four symptom categories: JVM crashes, hung or waiting threads, abnormal CPU/latency, and memory pressure. The focus is on preserving evidence, correlating PID/TID and timestamps, tracing from Java stacks to native stacks, and verifying hypotheses with the right tools.

## Objectives

After this lesson, you will be able to:

- Classify incidents across the Java layer, JNI boundary, native library, JVM, or operating system.
- Collect thread dumps, GC logs, JFR, heap information, and NMT from the right JVM.
- Read HotSpot fatal error logs and identify problematic frames.
- Collect core dumps or process dumps to analyze native crashes.
- Use Linux tools such as `ps`, `top`, `pidstat`, `pmap`, `strace`, `lsof`, and `perf`.
- Use Windows tools such as ProcDump, WinDbg, Process Explorer, and Performance Monitor.
- Correlate Java threads with native threads using PID, `nid`/TID, and timestamps.
- Distinguish Java heap OOME, native allocation failures, and container/OS OOM kills.
- Check common JNI bugs such as invalid references, buffer lifetimes, thread attach/detach, and pending exceptions.
- Write an incident report containing timelines, evidence, hypotheses, and limits of conclusions.

## 1. Incident Model at the Java and Native Boundary

A JVM process spans multiple operational layers:

~~~text
Java Application
      |
      v
Java libraries / frameworks
      |
      v
JNI boundary
      |
      v
Native library / C or C++ code
      |
      v
Operating system / kernel
      |
      v
CPU, memory, files, sockets, devices

JVM runtime spans across:
threads, heap, GC, JIT, code cache, class loading,
native memory, signal handling, and safepoints
~~~

A fault can originate in one layer and surface in another. For instance, Java passes a native address whose lifetime has expired; the bug surfaces only when C++ dereferences the pointer. The JVM writes the fatal error log, while the root cause lies in the native library or wrapper. Conversely, native code can wait indefinitely on a mutex, making a Java thread look stuck even though the JVM itself remains healthy.

### 1.1. Symptom Categories

| Symptom | JVM Evidence to Collect | OS/Native Evidence to Collect |
|---|---|---|
| JVM process crash | `hs_err` log, command line, JDK version, JFR if intact | Core dump, native backtrace, signal, library mappings |
| Hung requests | Multiple thread dumps, JFR, thread states | `strace`/system calls, socket/file states, OS thread status |
| High CPU | Thread dumps, JFR execution samples, compiler/GC events | `top -H`, `pidstat`, `perf`, scheduler/throttling |
| Growing memory | Heap info, histogram, heap dump, NMT | RSS, `smaps`, `pmap`, cgroup counters, native allocator |
| Slow I/O | Thread dumps, JFR socket/file events | `strace`, `lsof`, `ss`, disk/network metrics |
| Repeated JNI exceptions or crashes | Java stacks, `-Xcheck:jni`, logs | Native symbols, core dump, debugger |

Do not start by running every tool at once. Pick tools according to the symptom and collect less intrusive evidence first.

### 1.2. Scoping the Process

Before investigating, record:

- Service name and instance/container.
- Host PID or namespace PID of the JVM.
- JDK vendor, version, VM name, and architecture.
- Image digest or application build/commit.
- Loaded native libraries and their versions.
- Incident start time and timezone.
- Load, error rate, latency, and recent deployment changes.

PIDs can differ between host and container namespaces. When correlating with OS tools, verify the exact PID visible to each tool.

## 2. Preserving Evidence Before Analysis

Some incidents occur only once. Before restarting or deleting a container, preserve volatile data:

- Standard output/error and application logs.
- JVM fatal error logs.
- GC logs and safepoint logs.
- Active JFR recordings or dumped files.
- Thread dumps if the process is still responsive.
- Container/Pod status and events.
- Core dumps or process dumps if available.
- Executable, JAR, and native library versions.
- JVM command line, effective flags, and OS limits.

### 2.1. Recording Consistent Timestamps

To correlate evidence, use UTC or a consistent timezone. Record both wall-clock times and relative uptime from process start where available. JFR, GC logs, application logs, and OS traces may use different timestamp formats.

During analysis:

1. Identify when requests started slowing down.
2. Locate GC pauses, safepoints, native calls, or OS events near that time.
3. Correlate PID and TID/`nid`.
4. Verify whether an event occurred before or after the symptom.

Time correlation guides investigation, though it does not by itself prove causality.

### 2.2. Core Dumps and Sensitive Data

Core dumps and process dumps can contain heap objects, tokens, credentials, request payloads, and native data. Store them in access-restricted locations, set appropriate retention, and avoid sharing full dumps over unauthorized channels. When sharing is needed, prefer extracting backtraces or sanitized summaries.

### 2.3. Writing an Evidence Manifest

Example evidence manifest:

~~~text
Incident: INC-2026-001
Service/build: <service and commit>
JVM: <vendor, version, VM name>
OS/container: <kernel, image, runtime>
PID: <host PID and namespace PID>
Start time: <UTC timestamp>
Symptom window: <start/end>
Native libraries: <names and versions>
JVM options: <relevant flags>
Evidence:
  hs_err: <path or not present>
  core: <path or not present>
  gc log: <path>
  JFR: <path or not captured>
  thread dumps: <paths>
  OS traces: <paths>
Notes: <observations>
~~~

Explicitly note which evidence is absent and why. Never assume a core dump exists just because the JVM crashed.

## 3. Starting from the JVM: Identifying the Right Runtime and Process

On HotSpot, `jcmd` is typically the starting point for runtime diagnostics.

### 3.1. Listing and Identifying Processes

~~~bash
jcmd -l
~~~

Once you have the PID:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> VM.info
~~~

These commands reveal the JDK, command line, effective flags, and VM details. Output and availability depend on the JDK/vendor. Run `jcmd <pid> help` (or `jcmd help`) to verify supported commands.

### 3.2. Collecting Thread Dumps

~~~bash
jcmd <pid> Thread.print -l
~~~

Thread dumps help locate:

- Java threads in `RUNNABLE`, `BLOCKED`, `WAITING`, or `TIMED_WAITING`.
- Java stack frames near JNI calls or native methods.
- Threads holding or waiting on monitors.
- Multiple threads waiting on the same resource.
- Thread pool workers failing to make progress.

If hung threads are suspected, take multiple snapshots spaced appropriately and compare stacks. A single dump does not prove a thread is permanently stuck.

### 3.3. Collecting GC and Heap Information

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

A heap histogram can take time and affect the process depending on how it is captured. Use it only when needed and understand its cost. A heap dump is heavier, requires disk space, and can impact latency; do not take one blindly in every incident.

### 3.4. Collecting JFR

If the JVM is still running:

~~~bash
jcmd <pid> JFR.start name=native-incident settings=profile duration=5m filename=/evidence/native-incident.jfr
~~~

If a recording is already active:

~~~bash
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=native-incident filename=/evidence/native-incident.jfr
~~~

JFR correlates CPU samples, allocations, GC, thread parks, monitor contention, exceptions, and some I/O events depending on JDK/configuration. Not every native event is captured in every profile. Inspect recording metadata before concluding an event did not occur.

## 4. Reading HotSpot Fatal Error Logs

When HotSpot encounters a severe fault from which it cannot safely recover, it attempts to write a fatal error log, typically named `hs_err_pid<PID>.log`. The default location depends on the working directory and write permissions; it can be configured explicitly:

~~~bash
-XX:ErrorFile=/evidence/hs_err_pid%p.log
~~~

A fatal error log can be produced when native code triggers invalid memory accesses, the JVM detects internal errors, or other severe faults occur.

### 4.1. Key Sections to Read

Commonly useful sections:

- Signal or exception: the fault type encountered by the process.
- Problematic frame: the frame identified by the JVM as directly associated with the error.
- Current thread: the thread where the error happened.
- Native frames: native call stack if available.
- Registers: CPU registers at crash time.
- Process memory map or loaded library details.
- Heap, VM arguments, and runtime version.
- OS, CPU, and core dump path if present.

Formatting varies by JDK, OS, and crash type. Read the entire header section of the log before focusing on a single frame.

### 4.2. Problematic Frame

HotSpot uses prefixes to distinguish frame types:

| Common Prefix | General Meaning |
|---|---|
| `C` | Native C/C++ frame |
| `j` | Java interpreted frame |
| `J` | Java JIT-compiled frame |
| `V` | JVM/VM internal frame |

Prefixes and formatting can vary across releases. If the problematic frame is in a native library, inspect the exact binary and symbols of that library. If it is in `libjvm`, do not immediately conclude it is a JVM bug; earlier native code may have corrupted the heap or VM state.

### 4.3. Common Signals on Unix-like Systems

| Signal | Common Meaning | Investigation Direction |
|---|---|---|
| `SIGSEGV` | Invalid memory address access | Null/dangling pointers, buffer overruns, use-after-free |
| `SIGBUS` | Bus/alignment or mapping memory error | File mappings, alignment, truncated memory regions |
| `SIGILL` | Illegal CPU instruction | Binary/CPU feature mismatch, code corruption |
| `SIGFPE` | Arithmetic or floating-point signal | Arithmetic operations, native code, and signal handling |
| `SIGABRT` | Process aborted itself | Assertions, fatal checks, or library aborts |

The signal only describes how the fault was delivered to the process. Inspect the problematic frame, native stack, registers, and corresponding code to find the root cause.

### 4.4. Configuring Fatal Error Logs and Core Dumps

You can specify the log path:

~~~bash
java -XX:ErrorFile=/evidence/hs_err_pid%p.log -jar application.jar
~~~

On some HotSpot builds, the following flag requests creating a core dump on crash:

~~~bash
-XX:+CreateCoredumpOnCrash
~~~

Capability and behavior depend on the OS and JDK. Core dumps also depend on OS configuration, write permissions, file size limits, and volume capacity. On Linux, check `ulimit` and kernel `core_pattern`.

Do not enable large core dumps indiscriminately in production. Plan storage capacity, output locations, and data-protection policies beforehand.

## 5. Analyzing Core Dumps and Native Backtraces

A core dump is a snapshot of process memory at crash time. It can capture registers, stacks, memory mappings, and data needed for a debugger to reconstruct state.

### 5.1. Linux: Preparing Core Dumps

Check core file limits:

~~~bash
ulimit -c
cat /proc/sys/kernel/core_pattern
~~~

In a lab environment, enabling core dumps may require:

~~~bash
ulimit -c unlimited
~~~

This setting applies to the shell and child processes launched from it; it does not alter limits of separate service managers.

On systems using `systemd-coredump`, inspect cores with:

~~~bash
coredumpctl list
coredumpctl info <PID>
~~~

If permitted and properly configured, export a core for analysis:

~~~bash
coredumpctl dump <PID> --output=/evidence/java-core
~~~

Exact commands and permissions depend on the Linux distribution. If the service runs in a container, core dumps may require host configuration and mounting a writable path.

### 5.2. Using `gdb`

Open the core with the matching executable:

~~~bash
gdb /path/to/java /evidence/java-core
~~~

Useful `gdb` commands:

~~~text
info threads
thread apply all bt
thread <n>
bt
info registers
info sharedlibrary
frame <n>
info locals
~~~

Meaning:

- `info threads`: lists native threads in the core.
- `thread apply all bt`: prints backtraces for all threads.
- `bt`: shows the stack of the selected thread.
- `info registers`: inspects CPU registers.
- `info sharedlibrary`: lists loaded shared libraries.
- `info locals`: shows local variables if sufficient symbol/debug info is available.

### 5.3. Exact Executable and Symbols Are Required

Native backtraces are trustworthy only with exact matches for:

- The `java` executable matching the crashed process.
- `libjvm.so` from the same build.
- JNI shared libraries of the exact same versions.
- Symbol/debug packages or unstripped binaries if available.
- Source revision matching the binaries.

If symbols do not match, debuggers can show wrong function names, raw addresses, or incomplete stacks. Never analyze a core dump using `libjvm` from a different JDK and draw conclusions about the running instance.

### 5.4. Java Frames in Core Dumps

`gdb` primarily understands native stacks. To view Java-level state in a compatible HotSpot core dump, you can use the Serviceability Agent via `jhsdb` if the JDK and core match:

~~~bash
jhsdb jstack --exe /path/to/java --core /evidence/java-core
~~~

Other subcommands like `jhsdb clhsdb` or `jhsdb jmap` can assist deeper inspection. Syntax and capabilities depend on the JDK. Run `jhsdb help` to see supported commands on a given runtime.

Not every core dump allows full Java thread or heap reconstruction. Truncated cores, missing symbols, executable mismatches, or metadata corruption from the crash can limit results.

## 6. Operating System Tools on Linux

OS tools show how the JVM process uses resources and interacts with the kernel. Pick tools based on the question being asked.

### 6.1. `ps` and `top`

Inspect the process:

~~~bash
ps -o pid,ppid,stat,etime,%cpu,%mem,rss,vsz,cmd -p <pid>
~~~

Inspect threads:

~~~bash
top -H -p <pid>
~~~

`ps` shows state, elapsed time, RSS, and command line. `top -H` displays individual threads to identify high-CPU TIDs.

### 6.2. `pidstat`

~~~bash
pidstat -p <pid> -t 1
~~~

`pidstat` reports per-thread CPU usage over sampling intervals. Exact flags and packages depend on the distribution.

### 6.3. `/proc` and `pmap`

Process information:

~~~bash
cat /proc/<pid>/status
cat /proc/<pid>/limits
cat /proc/<pid>/maps
cat /proc/<pid>/smaps_rollup
~~~

These files reveal:

- Status and thread count.
- Resource limits.
- Memory mappings and loaded libraries.
- RSS/PSS and mapping summaries on supported kernels.

You can also run:

~~~bash
pmap -x <pid>
~~~

to inspect memory mappings and per-mapping usage. Do not blindly sum all columns if metrics carry different semantics.

### 6.4. `strace`

`strace` records system calls and their durations:

~~~bash
strace -ff -ttT -p <pid> -o /evidence/strace
~~~

Options:

- `-f` follows child threads/processes depending on mode.
- `-tt` prints microsecond timestamps.
- `-T` prints system call duration.
- `-o` writes output to files.

`strace` adds overhead and can alter timing. Use it only for short, targeted windows. When threads appear blocked in `read`, `futex`, `poll`, or `connect`, correlate with Java stacks and socket/file state.

### 6.5. `lsof` and `ss`

Inspect file descriptors:

~~~bash
lsof -p <pid>
~~~

Inspect sockets:

~~~bash
ss -tpn
~~~

These help check for:

- Sockets stuck in `ESTABLISHED`, `CLOSE_WAIT`, or `SYN_SENT`.
- Leaked file descriptors.
- Lingering downstream connections.
- Threads waiting on network I/O while connections make no progress.

Do not look solely at socket counts; correlate remote endpoints, connection age, and application logs.

### 6.6. `perf`

To capture a CPU profile on Linux:

~~~bash
perf top -p <pid>
perf record -g -p <pid> -- sleep 30
perf report
~~~

`perf` reveals which native functions, JVM runtime routines, or libraries consume CPU. To see Java method names and mixed Java/native stacks, configure symbol/JIT integration compatible with your JDK and `perf`. Without symbols, output may show only raw addresses or native function names.

`perf_event_paranoid` settings, container permissions, and kernel configuration can restrict `perf` usage.

## 7. Operating System Tools on Windows

On Windows, combine JVM tools with native/process tools.

### 7.1. Identifying Processes and Threads

PowerShell:

~~~powershell
Get-Process java | Select-Object Id, ProcessName, CPU, WorkingSet64, StartTime
~~~

Task Manager or Process Explorer can show threads, CPU, handles, DLLs, and memory. Process Explorer is helpful for inspecting thread lists and loaded modules.

### 7.2. ProcDump

ProcDump can capture a process dump on crash or under specified triggers. For example, taking a full dump of a PID in a lab:

~~~powershell
procdump -ma <pid> C:\evidence\java-full.dmp
~~~

Exception or hang monitoring modes can be configured per the installed ProcDump version's documentation. Full dumps can be large and contain sensitive data.

### 7.3. WinDbg

Open the dump in WinDbg and inspect:

~~~text
!analyze -v
~* kb
!threads
lm
~~~

Specific extensions and commands depend on the debugger, symbol path, and dump type. WinDbg analyzes native stacks, exceptions, modules, and threads; Java-level inspection may require Serviceability Agent tools or JVM-compatible extensions.

### 7.4. Performance Monitor and Windows Performance Recorder

Performance Monitor can collect CPU, private bytes, working set, handle count, and thread count. Windows Performance Recorder/Analyzer (WPR/WPA) provides timelines of CPU scheduling, disk, file, and network I/O.

Correlate TIDs in JVM dumps with thread IDs in Windows tools. Formatting may differ; note both decimal and hexadecimal values when needed.

## 8. Correlating Java Threads with Native Threads

This step is critical when a Java thread is inside a native method or when an OS CPU profile points to a specific TID.

### 8.1. PID and TID

- PID identifies the JVM process.
- Java thread ID is the identifier in the Java API/runtime.
- `nid` in HotSpot thread dumps is typically the native thread ID displayed in hexadecimal.
- OS tools display TIDs in their own format, typically decimal on Linux.

Do not conflate Java `Thread.getId()`, thread names, `nid`, and OS TIDs. Always verify how the runtime and OS tool format IDs.

### 8.2. Converting `nid`

For example, if a thread dump shows `nid=0x1a2b`, convert hexadecimal `1a2b` to decimal to match TIDs from `top` or `/proc`. Document the conversion in your report to prevent thread mix-ups.

On Linux, you can list threads via:

~~~bash
ls /proc/<pid>/task
~~~

Each subdirectory typically corresponds to a TID in the current process namespace.

### 8.3. Correlating Stacks and CPU

Workflow:

1. Use `top -H` or `pidstat` to find high-CPU TIDs.
2. Convert the TID to the `nid` format used in thread dumps.
3. Locate the corresponding thread entry in the dump.
4. Read the Java stack and native frames if present.
5. Capture JFR execution samples or `perf` profiles to confirm hotspots.
6. Open Java and native source matching the exact build.

If the thread is inside native code, the Java stack may show only a native method wrapper. Core dumps or native profilers are needed to see deeper into C/C++ libraries.

## 9. Diagnosing Common JNI Bugs

JNI creates a boundary between two memory and thread models. A mistake at this boundary can crash the JVM or cause undefined behavior.

### 9.1. Invalid Local/Global References

JNI references are not arbitrary raw pointers. Local references are scoped to a native call or local frame; global references persist until explicitly deleted. Using a reference past its lifetime, deleting twice, or mixing types causes failures.

Check:

- Do local references escape the native method?
- Are global references freed with `DeleteGlobalRef` at the proper time?
- Are references stored in native static/global state and forgotten?
- Are references accessed from the right thread?

In a lab, enable JNI checks:

~~~bash
java -Xcheck:jni -jar application.jar
~~~

This option adds validation and overhead, helping surface certain JNI mistakes earlier. Enable it intentionally in test environments or after evaluating impact.

### 9.2. Pending Exceptions

A JNI function can set a pending Java exception. Native code must check `ExceptionCheck` or handle exceptions per JNI rules. Never keep calling disallowed JNI functions while an exception is pending.

Check pattern:

~~~c
(*env)->CallVoidMethod(env, object, method_id);
if ((*env)->ExceptionCheck(env)) {
    return;
}
~~~

If native code swallows exceptions or continues improperly, errors may surface much later and be hard to trace back to the original call.

### 9.3. Thread Attach/Detach

Threads created by native code do not automatically have a `JNIEnv`. They must attach to the JVM before calling JNI and detach upon exit if attached by native code.

Common errors:

- Using `JNIEnv` from another thread.
- Saving `JNIEnv` and reusing it after a thread exits.
- Attaching the same thread repeatedly without understanding semantics.
- Failing to detach native-created threads at end of lifecycle.
- Calling JNI while the JVM is shutting down.

`JNIEnv` is thread-specific. Never share it across threads.

### 9.4. Buffer Lifetimes and Direct Buffers

Native code may retain addresses of buffers or memory passed from Java. If Java frees or reuses the memory before the native operation finishes, native code may access invalid memory.

Check:

- Is a native pointer used after the Java object ceases to be reachable?
- Is a direct `ByteBuffer` kept alive throughout the native operation?
- Does native code retain a pointer after `ReleaseByteArrayElements`?
- Are release modes such as `0`, `JNI_ABORT`, or `JNI_COMMIT` handled properly?
- Are there integer overflows when computing offsets/lengths?

Never retain pointers obtained from `GetPrimitiveArrayCritical` or `GetByteArrayElements` after releasing them. Follow the JNI contract of each API.

### 9.5. Pinning and Critical Array Hold Duration

`GetPrimitiveArrayCritical` may pin arrays or return pointers depending on implementation. During critical access, native code must follow JNI constraints and must not block long or invoke disallowed JNI functions.

Holding critical sections too long can stall GC or runtime progress. If threads stall in native code and GC pauses spike, audit array hold times and release paths.

### 9.6. Native Memory Leaks

Native code can allocate with `malloc`/`new` or custom allocators without freeing. Java heap dumps will not show those allocations.

Investigate via:

- NMT if allocations pass through HotSpot-instrumented paths.
- RSS/PSS and memory mappings.
- Native allocator profiling or an appropriate heap profiler.
- Code review of allocate/free pairs.
- Tracking creation/destruction counts of native handles.

NMT does not see every allocation managed independently by native libraries. Rising RSS without matching NMT growth is a cue to inspect native allocators and OS mappings.

## 10. Distinguishing Java Heap OOME, Native Allocation Failure, and OS OOM Kill

Different memory failure scenarios:

| Scenario | JVM Signs | OS/Container Signs |
|---|---|---|
| Java heap OOME | `OutOfMemoryError: Java heap space` or similar message; high GC/heap occupancy | Process may survive or exit on its own |
| Metaspace OOME | `OutOfMemoryError` related to Metaspace | Class loading/metaspace metrics rise |
| Direct/native allocation failure | `OOME: Direct buffer memory` or native allocation errors | RSS/native memory may be high |
| Native crash | Fatal error log, signal, and problematic frame | Core dump, native backtrace |
| OS/container OOM kill | Potentially no Java exception or shutdown hook | `OOMKilled`, cgroup `oom_kill`, kernel/runtime events |

Exit code 137 usually indicates `SIGKILL` by shell convention; it does not prove OOM on its own. Verify container state, cgroup counters, and kernel logs.

### 10.1. Heap Dumps Do Not Explain All Memory

Heap dumps help identify Java objects keeping the heap alive. They do not fully cover:

- Native `malloc`/`new` inside libraries.
- Thread stacks.
- Code cache and metaspace in the same way as heap objects.
- Memory-mapped files.
- Internal collector regions.

When RSS is high while heap used is low, combine NMT, cgroups, `smaps`, and native allocator tools.

## 11. Investigating Threads Hung in Native Calls

If a Java thread is inside a native method or system call, a thread dump shows only part of the call chain. Combine with OS tracing:

1. Capture thread dumps and record thread name, `nid`, and Java stack.
2. Use `top -H` or `pidstat` to check whether the thread is burning CPU.
3. Use `strace` or an equivalent tool to see which system call is waiting.
4. Use `lsof`/`ss` to inspect relevant files/sockets.
5. If the native library holds its own locks, use core dumps or a native debugger when needed.
6. Cross-check timeouts, retries, and cancellation in Java code.

A thread in `poll`/`epoll_wait` may be waiting normally on a socket. A thread in `futex` may be waiting on a mutex/condition. Evaluate duration, stacks, and request progress before declaring deadlock.

### 11.1. I/O Timeouts and Cancellation

Native I/O may not respond to `Thread.interrupt` the way some Java APIs do. If a native library exposes its own cancellation API, the application must call that mechanism. Applying a Java-layer timeout does not guarantee the native operation stops if the library lacks cancellation support.

Check:

- Is there a real native timeout, or only a caller-side timeout?
- Can the native call be interrupted?
- Are file descriptors or sockets left open after timeouts?
- Are cleanup threads closing resources properly?
- Are there races when closing handles while a native call is active?

## 12. Investigating High CPU

When process CPU is high, determine whether CPU comes from Java code, JIT, GC, or native libraries.

### 12.1. JVM Evidence

- Multiple thread dump snapshots to spot hot stacks.
- JFR execution samples and native method samples if available.
- GC logs to check if GC workers consume significant CPU.
- Compiler/JIT events if compilation activity is suspected.

### 12.2. OS Evidence

On Linux:

~~~bash
top -H -p <pid>
pidstat -p <pid> -t 1
perf top -p <pid>
~~~

On Windows, use Process Explorer, Performance Monitor, or WPR/WPA to pinpoint hot threads and modules.

### 12.3. Interpreting Results

- One hot TID with stacks repeating inside a native library: investigate native loops or algorithms.
- Multiple hot GC workers concurrently: check allocation rate, live set, and GC pressure.
- One Java worker hot in the same method: check inputs, loops, and algorithmic complexity.
- Low CPU with high latency: check I/O, locks, queues, and throttling.

Do not conclude from a single sample. Repeat profiling across the incident window.

## 13. Investigating Memory Growth

When memory climbs over time, first identify which metric is rising:

- Heap used.
- Heap committed.
- Metaspace.
- Direct buffer pool.
- NMT categories.
- RSS/PSS.
- Cgroup memory.

### 13.1. If Heap Used Is Growing

Use GC logs, histograms, and heap dumps to identify object retention:

~~~bash
jcmd <pid> GC.class_histogram
jcmd <pid> GC.heap_dump /evidence/heap.hprof
~~~

Heap dumps can pause the process and require substantial disk space. Capture them deliberately with sufficient storage.

### 13.2. If Native Memory Is Growing

Enable NMT at startup on the next run:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Then:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory summary.diff
~~~

NMT categorizes parts of HotSpot-managed native memory. If RSS rises without NMT explaining it, check native libraries, direct buffers, `mmap`, and custom allocators.

### 13.3. If Thread Count Is Growing

New threads typically consume native stacks and kernel resources. Check:

- Platform thread count.
- Virtual thread and carrier thread counts.
- Thread creation rate.
- Thread pool lifecycles.
- Thread stack sizes.
- Native-created threads and JNI attach/detach.

On Linux, the directory count under `/proc/<pid>/task` reflects active native threads in the process namespace.

## 14. Complementary Tools and Limitations

| Tool | Purpose | Limitations to Keep in Mind |
|---|---|---|
| `jcmd` | JVM flags, threads, heap, JFR, NMT | Primarily HotSpot; requires attach permissions |
| `jstack` | Thread dumps | Capabilities vary by JDK/vendor |
| `jhsdb` | Core/live process analysis via Serviceability Agent | Requires matching executable/core and symbols |
| JFR/JMC | Timeline, CPU, allocation, GC, thread events | Events depend on JDK and recording settings |
| `gdb`/`lldb` | Native stacks, registers, shared libraries | Requires exact binaries and symbols |
| `strace` | System calls and syscall durations | Overhead, Linux-specific |
| `perf` | CPU profiling and stack sampling | Requires kernel permissions and symbol/JIT support |
| `pmap`/`smaps` | Memory mappings and RSS/PSS | OS/kernel-specific, not a Java object view |
| ProcDump/WinDbg | Process dumps and native analysis on Windows | Requires proper symbols and debugger configuration |
| NMT | Categorizes HotSpot-instrumented native memory | Does not cover all native library allocations |

No single tool replaces all others. Record tool names, versions, and sampling configurations in your report.

## 15. Symptom-Driven Investigation Workflows

### 15.1. JVM Crash

1. Preserve `hs_err` logs, stdout/stderr, and container status.
2. Record JDK, VM version, command line, and native library versions.
3. Inspect signal, problematic frame, and current thread.
4. Locate core dump; if present, analyze with `gdb`/`lldb` and `jhsdb` as appropriate.
5. Verify symbols and binaries match the exact build.
6. Audit JNI call paths, buffer lifetimes, references, and thread lifecycles.
7. Reproduce in a lab environment with `-Xcheck:jni` if appropriate.
8. Verify the fix with an equivalent workload and recording.

### 15.2. Hung Threads or Request Timeouts

1. Capture multiple thread dumps.
2. Find Java threads in native methods or `WAITING`/`BLOCKED`.
3. Correlate `nid` with TID.
4. Use `strace`/`lsof`/`ss` to inspect I/O and file descriptors.
5. Inspect native mutexes or system calls via core/live debugger if needed.
6. Check timeout/cancellation handling in the JNI wrapper.
7. Align stacks and request traces along a timeline.

### 15.3. High CPU

1. Use `top -H`/`pidstat` or Process Explorer to locate hot threads.
2. Correlate TIDs with `nid` in thread dumps.
3. Use JFR/`perf` to locate hot stacks.
4. Separate Java methods, GC workers, JIT, and native functions.
5. Inspect inputs and workloads driving the CPU spike.

### 15.4. Memory Growth

1. Compare heap used, committed, RSS, and cgroup memory.
2. Inspect GC logs and post-GC live set.
3. If heap grows, take histograms/heap dumps.
4. If native memory grows, use NMT and OS mappings.
5. Inspect direct buffers, JNI allocations, thread counts, and native allocators.
6. Distinguish OOME from OS/container OOM kills.

## 16. Incident Example: Java Threads Stuck Inside a Native Library

A service invokes a C++ compression library over JNI. Requests begin timing out, yet heap and GC logs remain normal.

Thread dumps show many request workers in `RUNNABLE` with stacks stopping at:

~~~text
at com.example.compress.NativeCompressor.compress0(Native Method)
at com.example.compress.NativeCompressor.compress(NativeCompressor.java:48)
at com.example.upload.UploadService.store(UploadService.java:121)
~~~

OS tools show the corresponding native TIDs are consuming almost no CPU. `strace` shows several threads waiting on `futex`. A core dump from a lab process yields native backtraces pointing to a mutex inside the compression library.

Analysis workflow:

1. Thread dumps identify the Java call path entering the native method.
2. `nid`/TID correlation maps Java threads to OS threads.
3. CPU metrics show threads are not spinning in compute loops.
4. `strace` shows threads waiting on `futex` rather than sockets.
5. Native backtraces identify the mutex and the function holding/waiting on it.
6. Native source reveals a callback calling back into Java while still holding the mutex; the callback invokes the compressor again and waits on the same lock.
7. This is a lock/reentrancy cycle in native integration, not a GC issue.

Remediation options include avoiding Java callbacks while holding the mutex, or splitting the critical section and defining an explicit lock ordering. After fixing, run concurrency, timeout, and shutdown tests to verify deadlocks are gone and no new races were introduced.

This example illustrates combining JVM and OS evidence. A single `RUNNABLE` line in a thread dump is not enough to conclude a thread is using CPU; correlate with native TIDs and system calls.

## 17. Common Misconceptions

1. **“Every JVM crash is a JVM bug.”** False. JNI or native libraries can corrupt memory and cause faults to surface later inside `libjvm`.
2. **“Heap dumps explain every kind of memory growth.”** False. Heap dumps do not cover all native memory.
3. **“A `RUNNABLE` thread is definitely using CPU.”** False. Native calls may be waiting on the kernel or I/O.
4. **“Java thread ID equals OS TID.”** False. Use `nid`/TID mapping per runtime and OS conventions.
5. **“No `hs_err` means no crash occurred.”** False. The process may have suffered `SIGKILL`/OOM kill or crashed before writing the log.
6. **“Exit code 137 proves OOM.”** False. It usually indicates `SIGKILL`; additional `OOMKilled`/cgroup/kernel evidence is required.
7. **“NMT covers every `malloc` in a JNI library.”** False. Native libraries can allocate outside HotSpot-tracked regions.
8. **“A core dump can always be opened with any `gdb` setup.”** False. Exact executables, libraries, and symbols are required.
9. **“`strace` has no impact on the application.”** False. Syscall tracing adds overhead and can alter timing.
10. **“JFR always records every native event.”** False. Events depend on JDK version and recording settings.
11. **“One thread dump is enough to prove deadlock.”** Not always. You need an owner/waiter cycle or evidence across multiple snapshots and native debuggers.
12. **“JNI pointers remain usable after releasing an array.”** False. Pointers must obey JNI lifetime and release contracts.
13. **“`JNIEnv` can be shared across threads.”** False. `JNIEnv` is tied to the current thread.
14. **“Shutdown hooks run when a process receives `SIGKILL`.”** False. `SIGKILL` cannot be caught or handled by the JVM.

## 18. Checklist for Integrated JVM and OS Diagnostics

- Verified exact PID, namespace, JDK vendor/version, and application build.
- Recorded native library names, versions, and symbol/build IDs if available.
- Preserved `hs_err`, stdout/stderr, GC logs, JFR, and container status.
- Captured thread dumps while the process remained responsive.
- Recorded timestamps and aligned timezones.
- Classified the symptom: crash, hang, CPU, memory, or I/O.
- Correlated Java threads with native TIDs via `nid`.
- Checked process/thread CPU and OS state.
- Checked mappings, RSS/PSS, file descriptors, and sockets as needed.
- Captured core/process dumps when crashes occurred and storage permitted.
- Verified matching executables, libraries, and symbols before debugging.
- Audited JNI references, pending exceptions, buffer lifetimes, and attach/detach.
- Distinguished heap OOME, native allocation failures, and OS OOM kills.
- Documented tools, versions, limits, and missing evidence.
- Built a timeline, hypotheses, and post-fix verification steps.

## Conclusion

Diagnosing integration bugs between the JVM and native code requires combining runtime visibility with operating system visibility. JVM tools reveal Java stacks, GC, heap, flags, and part of native memory; OS tools reveal native threads, system calls, CPU scheduling, memory mappings, file descriptors, and kernel state. For crashes, fatal error logs and core dumps connect problematic frames to native source. For hangs, thread dumps must be correlated with TIDs, system calls, and library locks. For memory growth, heap dumps must be weighed against NMT, RSS, and cgroup counters.

A reliable workflow starts by identifying the exact process and preserving evidence, then classifying symptoms, collecting matching JVM and OS data, correlating PID/TID and timestamps, and validating hypotheses against exact-version source and symbols. This prevents blaming GC or the JVM when root causes reside in JNI or native code, while producing reports that are reproducible and verifiable after a fix.
