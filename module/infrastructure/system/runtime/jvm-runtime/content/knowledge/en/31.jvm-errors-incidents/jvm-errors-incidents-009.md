# Fatal Errors, hs_err_pid, and Locating the Failing Thread and Frame

## Lesson Objectives

When a JVM terminates abnormally, application logs often show only that the process stopped or a request failed. Finding root cause requires reading traces at the JVM and OS levels. On HotSpot, a fatal error usually produces a report named `hs_err_pid<PID>.log`. This report records the error type, faulting instruction address, involved thread, stack frames, registers, JVM state, startup arguments, and system details. If the OS is appropriately configured, a core dump or process dump may also be generated for deeper inspection.

Crucially, do not conclude root cause solely from the first line or the problematic frame label. That frame indicates where the JVM detected the error, whereas the fault may originate from a native library, JNI misuse, earlier corrupted data, a JIT/JVM bug, a driver, or hardware. Similarly, the thread recorded as current thread is generally the thread active when the fatal error was detected; it is not necessarily where data was originally corrupted.

This lesson guides reading an hs_err log systematically, identifying which thread and frames to investigate, mapping machine addresses to exact binary/symbol versions, and combining the report with core dumps, JFR, GC logs, and OS evidence. You will learn how to preserve evidence and write conclusions with an appropriate confidence level.

After this lesson, you will be able to:

- Distinguish Java exceptions, Java OutOfMemoryError, process exits, and fatal JVM/native errors.
- Locate hs_err_pid logs and understand the role of the ErrorFile option.
- Read signals/exceptions, problematic frames, current thread, native/Java frames, and registers.
- Distinguish Java thread ID, native thread ID, thread name, and OS TID.
- Recognize common frame markers and the limits of inferring from a single frame.
- Map the program counter to shared library, build ID, symbol, and source line.
- Distinguish errors in application native code, JNI, JVM, JIT, GC, and the OS environment.
- Understand when core dumps are needed and how to use debuggers or jhsdb.
- Align hs_err with JFR, GC logs, application logs, and OS events on a timeline.
- Design a workflow to investigate, reproduce, and report fatal incidents.

## 1. How Do Fatal Errors Differ from Java Exceptions?

### 1.1. Java Exceptions

Java exceptions are the language's error-control mechanism. Examples:

- NullPointerException.
- IllegalStateException.
- IOException.
- ClassCastException.
- Application-defined exceptions.

If an exception goes unhandled, the thread may terminate after the JVM prints the stack trace. Typically, an uncaught exception in one thread does not crash the entire JVM process.

### 1.2. Java OutOfMemoryError

OutOfMemoryError is an Error in the Java runtime. Examples:

- Java heap space.
- Metaspace.
- Direct buffer memory.
- Unable to create native thread.

This is a severe application/runtime-level error, but it is not automatically synonymous with a fatal JVM crash. The process may keep running, or the application may lose serving capacity.

Options such as `-XX:+ExitOnOutOfMemoryError` or `-XX:+CrashOnOutOfMemoryError` can alter behavior when OOME occurs. Consult exact JDK documentation and process configuration.

### 1.3. Fatal JVM Errors

A fatal error prevents the JVM from continuing safely. Common causes include:

- Native code accessing an invalid memory address.
- JNI code violating contracts or corrupting heap/native state.
- Bugs in the JVM or JIT compiler.
- Runtime errors while handling GC, class loading, or thread state.
- Illegal CPU instructions or hardware faults.
- Assertions or internal VM errors.
- Native libraries, drivers, or agents interfering with the process.

HotSpot usually tries to write a fatal error report before the process exits. This report is typically named hs_err_pid<PID>.log.

### 1.4. A Process Can Die Without an hs_err

Not every process termination generates an hs_err log. Examples:

- OS OOM killer sends SIGKILL.
- Administrator or orchestrator kills the process.
- Container is forcibly terminated.
- Machine resets or loses power.
- JVM lacks the ability to write a file.
- Crash happens before the JVM initializes its error-reporting mechanism.
- Process is killed by an uncatchable signal such as SIGKILL.

The absence of hs_err does not prove the JVM encountered no error. Check exit codes, container events, system journals, Windows Event Viewer, or core dump policies.

### 1.5. Quick Comparison

| Scenario | Common indicators | Can the whole JVM continue? |
|---|---|---|
| Caught exception | Application handles the error | Yes |
| Uncaught exception | Stack trace and thread terminates | Usually yes |
| OutOfMemoryError | Java stack trace, possibly OOME handler | Possibly |
| Fatal JVM/native error | hs_err, signal/exception, process termination | Usually no |
| SIGKILL/OOM killer | OS-initiated exit, possibly no hs_err | No |
| Native library abort | Signal/abort, possibly hs_err and core | Usually no |

## 2. Where Is the hs_err_pid Log Created?

### 2.1. Default Filename

On HotSpot, the fatal error report is usually named:

~~~text
hs_err_pid<PID>.log
~~~

If no alternate path is configured, the JVM typically tries writing the file in the process's working directory. The working directory is the current directory of the process, not necessarily the directory containing the JAR or the directory where a terminal was open.

If it cannot create the file at the default path, the JVM may try a temporary directory per runtime/platform rules. Therefore, check stderr, service logs, the container filesystem, and temp directories rather than looking only next to the JAR.

### 2.2. Specifying ErrorFile

You can specify the path with:

~~~bash
-XX:ErrorFile=/var/log/my-service/hs_err_pid%p.log
~~~

Common placeholders:

- %p: process ID.
- %t: timestamp.

Example:

~~~bash
-XX:ErrorFile=/var/log/my-service/hs_err_pid%p_%t.log
~~~

The directory must exist or be creatable by the process. The JVM user must have write permissions. In containers, the volume must be mounted and have free disk space.

### 2.3. Windows

On Windows you can use:

~~~text
-XX:ErrorFile=C:\service-diagnostics\hs_err_pid%p.log
~~~

Verify the service account has write access to the directory. Paths containing spaces must be properly quoted in the service wrapper or command line.

### 2.4. Do Not Confuse ErrorFile with a Core Dump

ErrorFile is a text report generated by the JVM. A core dump is a snapshot of process memory/registers/threads created by the OS or runtime dump mechanism.

The two artifacts serve different purposes:

- hs_err helps identify signal, thread, frames, and VM state.
- Core dumps let debuggers inspect registers, memory, native stacks, and all threads at dump time.

Having an hs_err does not guarantee a core dump exists; having a core dump does not guarantee hs_err finished writing completely.

### 2.5. Preserving the Original File

When an hs_err is found:

1. Copy the original file to a restricted-access investigation area.
2. Record time, hostname/container, PID, and process start time.
3. Record file size and checksum to preserve chain of custody.
4. Do not edit the original file directly.
5. Create excerpts or separate notes when sharing.

The report can contain command lines, environment details, internal paths, thread names, and sensitive runtime data.

## 3. Common Structure of an hs_err Log

Contents and section order vary by JDK, OS, and error type. A report may include these sections:

| Section | Question answered |
|---|---|
| Fatal error header | Which error/signal was detected? |
| Problematic frame | Which frame or module was the PC in? |
| Current thread | Which thread was active when the error was detected? |
| Native frames | What was the native/VM stack at failure time? |
| Java frames | What was the associated Java call path? |
| Registers | What were register values and PC/SP/BP at failure time? |
| Stack information | Stack bounds, stack slots, and memory mappings? |
| Process/VM state | What state was the JVM in? |
| Heap/GC information | What heap and collector details existed at failure time? |
| VM arguments | Which flags started the JVM? |
| Environment | What OS, CPU, libraries, and environment were present? |
| Loaded libraries | Which binaries/native libraries were loaded? |
| Core dump information | Was a core dump written or requested? |

Not every file includes all sections. Some sections may be omitted if the crash corrupted the stack or the JVM could not finish error reporting.

### 3.1. Reading Top to Bottom

Start by focusing in order:

1. Fatal error type and signal/exception.
2. Problematic frame.
3. Current thread and thread state.
4. Native frames and Java frames.
5. Registers and program counter.
6. Process/VM state.
7. VM arguments and environment.
8. Loaded libraries and core dump status.

Do not start by reading hundreds of lines of library mappings before knowing which frame or thread you are looking for.

## 4. Understanding Signals and Exception Codes

### 4.1. Linux/Unix Signals

Signals that can appear in fatal error reports:

| Signal | General meaning | What to inspect |
|---|---|---|
| SIGSEGV | Invalid memory access | Null/invalid pointer, use-after-free, corruption |
| SIGBUS | Memory/bus access fault | Alignment, mapped file, hardware, or OS condition |
| SIGILL | Illegal instruction | CPU features, corrupted code, binary compatibility |
| SIGFPE | Arithmetic exception or floating-point trap | Native arithmetic, compiler/runtime behavior |
| SIGABRT | Process intentionally aborted | Assertions, aborts in libraries, internal fatal paths |

A signal is only the event category. For instance, SIGSEGV does not by itself pinpoint which library has a bug; it only tells you the process hit a memory access fault.

### 4.2. Windows Exception Codes

A common code is:

~~~text
EXCEPTION_ACCESS_VIOLATION (0xc0000005)
~~~

This code indicates an invalid memory access. Debuggers can show read/write/execute access type and the target address.

Other errors can involve illegal instructions or stack overflow. Inspect the exception code, fault address, and context in a Windows dump/debugger.

### 4.3. A Signal Is Not Root Cause

A native library might write through a bad pointer earlier, and the process only crashes on a later dereference. The thread and frame at crash time show where the consequence surfaced, not necessarily where corruption occurred.

Therefore, inspect the call path, ownership/lifetime of native memory, and operation history prior to the crash.

## 5. What Is the Problematic Frame?

### 5.1. Role of the Problematic Frame

The problematic frame typically indicates the frame directly associated with the program counter or instruction recorded when the fatal error occurred.

Illustrative example:

~~~text
# Problematic frame:
# C  [libimagecodec.so+0x18a40]  decode_block+0x70
~~~

This shows the PC was in native library libimagecodec.so at the displayed offset. It does not prove that library caused the bug itself; the library may have received a corrupted pointer or invalid data from its caller.

### 5.2. Common Frame Markers

HotSpot can use symbols to classify frames. Common markers include:

- C: native C/C++ frame.
- j: interpreted Java frame.
- J: compiled Java frame.
- V: VM/internal frame or frame belonging to VM code per runtime display.

Formatting can vary by version and tool. Read the legend in the file or corresponding JDK documentation; do not treat this list as exhaustive across all builds.

### 5.3. Frame in libjvm

If the problematic frame points into libjvm or VM code, possibilities include:

- A JVM/JIT/GC bug.
- Corrupted state caused earlier by JNI/native libraries.
- Invalid assumptions from an agent or instrumentation.
- Binary mismatch or a bug triggered only by a specific workload.
- Hardware/OS issues affecting memory/code execution.

Do not jump straight to "JDK bug." You need exact JDK build, core dump, reproduction, and stack context.

### 5.4. Frame in a Third-Party Library

If the frame points into libfoo.so, a DLL, or a dylib:

- Record the exact path and version.
- Determine binary build ID/hash.
- Inspect corresponding symbols and source.
- Identify whether the library was called from Java/JNI or a dedicated native thread.
- Check ownership, lifetime, and thread-safety of data crossing the boundary.
- Reproduce with a different library version in a controlled test if available.

### 5.5. Frame Is a Compiled Java Method

If the frame is a JIT-compiled Java method, examine further:

- The Java method/class displayed.
- Compile ID or compilation metadata if present.
- JDK build and compiler tier.
- Deoptimization/compilation events prior to the crash.
- Whether native calls, unsafe operations, off-heap access, or agent instrumentation lie on the call path.

A compiled Java frame does not by itself prove a JIT bug. It may simply be the caller at fault time.

## 6. Identifying the Failing Thread

### 6.1. Current Thread

hs_err usually includes a Current thread section, for example:

~~~text
Current thread (0x000001f4a1234000):
  JavaThread "http-worker-17" [_thread_in_native,
  id=18432, stack(0x000000a1b2c00000,0x000000a1b2d00000)]
~~~

This is an illustrative example, not a fixed format. This entry may provide:

- Internal thread address.
- Java thread name.
- Thread state.
- OS/native thread ID.
- Stack address bounds.

Current thread is typically the thread being handled when the fatal error was detected. If the error happened on the VM thread or a GC worker, the thread name reflects that runtime worker rather than a request thread.

### 6.2. Java Thread ID vs. Native Thread ID

Do not confuse these identifiers:

- **Java Thread ID:** ID exposed by the Java runtime/API.
- **Native thread ID (nid):** thread identifier at the OS or native runtime level.
- **Internal thread pointer/address:** address of HotSpot's internal thread structure.
- **PID:** JVM process ID.
- **TID:** thread ID as displayed by OS/tools.

In hs_err, the id field may be the OS thread ID formatted by the runtime. Do not assume it equals Thread.getId() or ThreadMXBean ID.

### 6.3. Converting Identifiers

On Linux, nid may be displayed in hexadecimal. For example, nid=0x47f0 corresponds to decimal 18416. Convert accurately before matching against top -H, pidstat, or /proc.

Do not match solely by thread name string, as multiple pools may reuse names.

### 6.4. Thread States

Common states in HotSpot may include:

- _thread_in_Java.
- _thread_in_native.
- _thread_in_vm.
- _thread_blocked.
- _thread_new or similar states.

Exact names depend on the runtime. This state indicates how the JVM classified the thread at recording time; it is not the full Java Thread.State or OS scheduler state.

For example, _thread_in_native indicates the thread was across the native code boundary. It does not prove native code is the root cause; inspect native frames and caller Java frames.

### 6.5. If Current Thread Is a GC Worker

If the current thread has a GC-related name, check:

- Which GC phase was active.
- GC logs/JFR events near the crash timestamp.
- Collector and worker count.
- Heap occupancy and reserve/evacuation state.
- Whether prior JNI/native corruption occurred.
- Whether the crash reproduces with the same JDK/collector.

A GC thread surfacing the fault may occur because GC traversed an object graph corrupted earlier.

### 6.6. If Current Thread Is the VM Thread

The VM thread handles internal operations such as safepoint coordination and VM operations. If crashing on the VM thread:

- Check VM state and active operation.
- Correlate safepoint/GC/class unloading events.
- Check recent native agents or JNI calls.
- Check exact JDK build and known issues.

Do not conclude the VM thread originated the bug simply because it was the current thread.

## 7. Reading Native Frames and Java Frames

### 7.1. Native Frames

Native frames can reveal:

- Native libraries and symbols.
- Offsets inside binaries.
- Caller chains.
- Boundaries between JVM, JNI, and external libraries.

Illustrative example:

~~~text
Native frames:
C  [libcodec.so+0x18a40]  decode_block+0x70
C  [libcodec.so+0x19420]  decode_image+0x110
C  [libjvm.so+0x7c1234]  Java_com_example_Codec_decode
j  com.example.Codec.decode0([B)I+0
J  com.example.ImageService.render(ImageService.java:82)
~~~

Stack formats and frame markers may vary. The goal is tracing the caller chain from the fault frame back to the Java entry point.

### 7.2. Java Frames

Java frames can display:

- Class and method.
- Bytecode/interpreted or compiled state.
- Source line if debug/source metadata is available.
- Inlined logical frames depending on runtime/tools.

If source lines are absent, it does not mean the method does not exist; debug metadata may be missing or binaries mismatched.

### 7.3. Native Boundary

JNI methods transition from Java into native code. When a fault occurs inside native code, Java frames below help locate the caller. Determine:

- Which Java method called JNI.
- What data was passed to the native function.
- Buffer sizes and lifetimes.
- Thread ownership.
- Whether pointers were retained after the JNI call returned.
- Whether JNI local/global reference rules were violated.

### 7.4. Incomplete Stacks

Stacks may be corrupted or truncated. Some native frames fail to unwind cleanly without unwind metadata or symbols. If the stack lacks callers, use a core dump and debugger to inspect further.

## 8. Registers and Program Counter

### 8.1. Program Counter (PC)

The PC is the address of the executing instruction or the instruction associated with the fault. It links the problematic frame to a binary/module.

Example:

~~~text
Registers:
RIP=0x00007f1234568a40
RSP=0x00007f1200abc000
RBP=0x00007f1200abc080
~~~

On other architectures, register names may be PC, LR, SP, FP, or platform-specific names. Do not hard-code x86-64 register names.

### 8.2. Fault Address

Some reports log the memory address accessed by the faulting instruction. That address may be null, unmapped, or lack access permissions.

Compare PC and fault address:

- PC: where the instruction resides.
- Fault address: memory location accessed that triggered the fault.

The two addresses play different roles. The fault address is not the address of the frame.

### 8.3. Disassembly

With exact binaries and symbols, disassemble instructions around the PC. Check:

- Whether the instruction is a load/store or branch.
- Which register holds the pointer.
- Whether the pointer is null or invalid.
- Whether the access offset makes sense for the struct/array layout.
- Whether the binary matches the process build ID.

Never use a different binary version to interpret a PC offset.

### 8.4. Stack Slots and Memory Mappings

hs_err can record stack bounds, top of stack, or mapping info. This helps debuggers verify stack validity and identify which region owns an address.

Do not read raw stack dumps as guaranteed source-level data; stacks can hold pointers, primitives, stale values, or corrupted data.

## 9. Linking the Problematic Frame to Binaries and Source

### 9.1. Identifying the Exact Library

Record completely:

- Library path.
- Library version.
- File size and timestamp.
- Build ID or hash.
- Architecture.
- Runtime search path if needed.
- Package/container image digest.

Matching filenames do not guarantee matching binaries. An updated library keeping the same filename can have different layouts/offsets.

### 9.2. Symbol Resolution

On Linux, with debug symbols and matching address/offset:

~~~bash
addr2line -Cfipe libcodec.so 0x18a40
~~~

Or use the equivalent toolchain symbol utility. Verify the offset is a relative module offset rather than an absolute process address.

On Windows, matching PDBs for the exact build may be needed. On macOS, matching dSYMs may be needed. Symbols from a different build can return wrong source lines.

### 9.3. Build IDs and Symbol Servers

Preserve native library build IDs/hashes. If binaries are stripped, retrieve debug packages or symbol artifacts from the exact CI/release pipeline build.

Never pair a PDB/dSYM merely because module names match.

### 9.4. JDK Symbols

If the problematic frame lies in libjvm, you need the exact JDK vendor/build and corresponding debug symbol package. Even a patch release difference can shift offsets and layouts.

Record java -version, VM version, vendor, runtime image, and package/build metadata.

## 10. Distinguishing Cause Categories

### 10.1. JNI Misuse

Signs may include:

- Problematic frame inside a native library invoked via JNI.
- Java frames showing the corresponding native method.
- Crash occurring with specific inputs or concurrency.
- Native pointers/references retained past valid lifetimes.
- Unchecked buffer sizes or lifetimes.

Check JNI references, array/string access/release pairs, direct buffer addresses, thread attachment, and ownership.

### 10.2. Native Memory Corruption

An out-of-bounds write can corrupt objects or metadata, crashing only later in an unrelated frame.

Signs:

- Crash location varies across runs.
- Problematic frame is unstable.
- Crash surfaces inside GC, JIT, or a VM operation.
- Core dump reveals invalid pointers/metadata.
- Native sanitizers or allocator checks catch the bug earlier.

Use AddressSanitizer/UndefinedBehaviorSanitizer or native debugging on test builds when possible. Do not enable heavy instrumentation in production without evaluation.

### 10.3. JVM/JIT Bug

Signs may include:

- Repeated crashes in the same method and JDK build.
- Frame belongs to compiled code or libjvm.
- Abnormal deoptimization/compilation event patterns.
- Issue appears only under one compiler tier or flag set.
- Small, deterministic reproduction exists.

Collect exact JDK build, flags, JFR, hs_err, and core dump. Test on a different JDK patch in a test environment to check for regressions, without changing production until a plan is in place.

### 10.4. GC-Related Failures

If the crash happens in a GC worker or GC phase:

- Read GC logs before the crash.
- Check collector and flags.
- Inspect heap occupancy, reserves, evacuation failures, and reference processing.
- Check whether native code improperly held pointers to objects/arrays across JNI.
- Look for signs of prior heap corruption.

GC may be where corruption is detected, not necessarily where it was created.

### 10.5. Native Libraries/Drivers

Check version, ABI compatibility, architecture, thread safety, allocator ownership, lifecycle, and known issues. Native drivers can be invoked from thread pools or private native threads.

### 10.6. OS, CPU, and Hardware

Check system logs, machine check events, kernel messages, memory errors, CPU feature flags, container limits, and filesystems. SIGBUS or SIGILL can sometimes relate to mappings, binary compatibility, or hardware conditions.

## 11. Core Dumps: When and Why Are They Needed?

### 11.1. Role of a Core Dump

A core dump captures process state at crash time via OS mechanisms. It can contain:

- Memory mappings.
- Thread contexts and registers.
- Native stacks.
- Heap/native memory pages.
- Loaded module information.
- Signal/exception context.

Core dumps let debuggers inspect all threads and memory beyond what text hs_err can display.

### 11.2. Size and Security

Core dumps can be huge, sometimes approaching the process's memory footprint. They can contain secrets and user data.

Before enabling:

- Check disk capacity and quotas.
- Check core size limits.
- Check core dump destination/pattern.
- Define retention and access controls.
- Define transfer/encryption rules.
- Test in staging.

### 11.3. Linux Core Dumps

Common inspection commands:

~~~bash
ulimit -c
cat /proc/sys/kernel/core_pattern
~~~

On systems using systemd-coredump:

~~~bash
coredumpctl list
coredumpctl info <PID>
~~~

Exact configuration depends on distribution, systemd, container runtime, and permissions. Core dumps may be disabled or stored by an external service.

### 11.4. Windows Dumps

Windows can write process dumps via Windows Error Reporting LocalDumps, ProcDump, or debugging tools. Specify dump type, destination, quota, and organizational policy.

Do not assume Windows will create a dump merely because hs_err exists.

### 11.5. Core Dump and hs_err Must Match the Same Process

Cross-check PID, process start time, timestamp, executable, JDK build, and signal. PIDs can be reused; never match core and hs_err solely by PID filename.

## 12. Analyzing Core Dumps with Debuggers

### 12.1. GDB on Linux

Example:

~~~bash
gdb /path/to/java /path/to/core
~~~

Useful commands:

~~~gdb
info threads
thread apply all bt
thread <N>
bt
info registers
x/i $pc
info sharedlibrary
~~~

These list threads, print backtraces, inspect registers, examine the instruction at PC, and list loaded libraries. Exact executable, shared libraries, and symbols are required for meaningful output.

### 12.2. LLDB

Example opening a core:

~~~bash
lldb /path/to/java -c /path/to/core
~~~

Common commands:

~~~text
thread list
thread backtrace all
thread select <index>
register read
disassemble --pc
image list
~~~

Exact commands and core readability depend on OS, LLDB version, and dump format.

### 12.3. jhsdb

The JDK may provide jhsdb to inspect cores or attach to live processes. Example:

~~~bash
jhsdb jstack --exe /path/to/java --core /path/to/core
jhsdb jmap --exe /path/to/java --core /path/to/core
~~~

Additional subcommands such as clhsdb can be useful. Syntax and platform support vary by JDK; check jhsdb --help and subcommand help.

### 12.4. Do Not Run Arbitrary Tools on Sensitive Cores

Cores contain raw memory data. Analyze only on authorized machines/volumes, restrict permissions, and never upload to public services without approval.

## 13. Correlating hs_err with JFR, GC Logs, and Application Logs

### 13.1. Building a Timeline

Record:

- Wall-clock timestamp in hs_err.
- JVM uptime.
- PID and process start time.
- JFR recording start/end.
- GC log timestamps/uptime.
- Application request/error timestamps.
- OS event timestamps.
- Container restart/termination events.

Use both wall-clock and uptime because clocks can drift or adjust.

### 13.2. JFR Before Crash

If a recording was enabled beforehand, JFR can provide:

- Execution samples.
- Compilation/deoptimization events.
- GC phases.
- Thread lifecycles and parks.
- Monitor contention.
- Allocation samples.
- File/socket I/O events depending on settings.

Some configurations dump recordings on exit or retain them on disk. Check JFR start options and retention before incidents. Do not assume recordings are always flushed intact after a fatal crash.

### 13.3. GC Logs

Read events near crash time:

- Collection cause.
- Pause/phase durations.
- Heap before/after.
- Concurrent phases.
- Evacuation failures or warnings if any.
- Safepoint timing.

A GC event right before a crash is temporal correlation; it does not prove GC caused the crash.

### 13.4. Application Logs

Look for:

- Last request or message.
- Input size/type.
- Active native operations.
- Deployment/configuration changes.
- Retry storms or traffic spikes.
- Shutdown/restart signals.
- Thread/task identity if logs include correlation IDs.

Do not assume the last log line was the failing operation; buffered logging may not have flushed or thread log ordering may vary.

### 13.5. OS/Container Logs

Check:

- OOM killer.
- Container termination reason.
- Signal delivery.
- Disk full.
- Native library load failures.
- Kernel memory/hardware errors.
- CPU throttling or resource limits.
- Process supervisor restarts.

If the process received SIGKILL, hs_err may be absent because the JVM had no chance to run its error handler.

## 14. Fatal Incident Investigation Workflow

### Step 1: Preserve Evidence

Collect hs_err, core dump if present, application logs, GC logs, JFR, and OS/container events. Do not modify original files.

### Step 2: Verify Identity

Record hostname/container, PID, process start time, JDK vendor/version, executable path, architecture, and deployment image digest.

### Step 3: Read Fatal Header

Record signal/exception, fault address, problematic frame, and timestamp. Distinguish fatal VM errors from Java exceptions/OOME.

### Step 4: Identify Current Thread

Record thread name, native ID, state, stack bounds, and thread role. Cross-reference OS TID if needed.

### Step 5: Trace the Stack

Read native frames and Java frames. Locate the JNI/native boundary, caller, library path, and source line. Check frame markers using the runtime's legend.

### Step 6: Verify Binaries and Symbols

Obtain exact JDK/native library builds. Match build ID/hash, symbols, and architecture. Never use symbols from a different build.

### Step 7: Align Timeline

Place the hs_err timestamp alongside JFR, GC logs, application logs, and OS events. Distinguish pre-crash causes from merely coincident events.

### Step 8: Categorize Hypotheses

Examples:

- JNI/native memory misuse.
- Third-party library/driver bug.
- JVM/JIT/GC bug.
- Native allocator issue.
- OS/hardware/binary compatibility.
- Process killed externally.

Each hypothesis needs supporting evidence and noted missing data.

### Step 9: Analyze Core If Available

Use a debugger with exact executable, libraries, and symbols. Inspect all threads, registers, PC, native backtraces, and memory around the fault address.

### Step 10: Controlled Reproduction

Use equivalent input, concurrency, and runtime in staging. Change one variable at a time: JDK patch, library version, collector, compiler mode, or native feature.

### Step 11: Conclude and Mitigate Risk

Document confidence level, impact scope, mitigation, and remaining evidence needed. Do not apply workarounds that reduce crash frequency while masking underlying memory corruption without evaluation.

## 15. Example: Crash Inside a Native Codec

Suppose hs_err shows:

~~~text
SIGSEGV
Problematic frame:
C  [libcodec.so+0x18a40] decode_block+0x70

Current thread:
JavaThread "image-worker-12" [_thread_in_native, nid=0x47f0]

Native frames:
C  [libcodec.so+0x18a40] decode_block+0x70
C  [libcodec.so+0x19420] decode_image+0x110
C  [libjvm.so+0x...] Java_com_example_Codec_decode
j  com.example.Codec.decode0([B)I
J  com.example.ImageService.render(ImageService.java:82)
~~~

Workflow:

1. Confirm exact version/build of libcodec.so.
2. Convert nid 0x47f0 to OS TID to locate the thread in core or OS logs.
3. Resolve offset 0x18a40 with matching build debug symbols.
4. Inspect fault address and instruction at PC.
5. Check byte arrays/direct buffers passed into JNI.
6. Check whether the library retains pointers after the JNI method returns.
7. Check input size, bounds, and concurrent access.
8. Reproduce with similar input in staging.

An appropriate initial conclusion is that the fault was detected inside the native codec on thread image-worker-12. Evidence is not yet sufficient to conclude the codec corrupted memory itself; the pointer may already have been invalid before decode_block accessed it.

## 16. Example: Problematic Frame Inside libjvm

Suppose:

~~~text
SIGSEGV
Problematic frame:
V  [libjvm.so+0x7c1234]
Current thread:
JavaThread "GC Thread#2" [_thread_in_vm, nid=0x2a10]
~~~

Steps:

1. Record exact JDK vendor/build and architecture.
2. Obtain core dump and matching libjvm symbols.
3. Read GC logs/JFR events near crash time.
4. Inspect collector, heap size, and flags.
5. Check thread dump/core for signs of heap/object metadata corruption.
6. Check JNI/native libraries that executed beforehand.
7. Reproduce on the same JDK and test another patch in a test environment.

Frames in libjvm and GC workers are crucial clues, yet they can still simply be where the JVM detected earlier corruption.

## 17. Example: Process Disappears Without hs_err

Suppose the orchestrator reports container exit code 137 with no hs_err found.

The process likely received SIGKILL, often from the OOM killer or forced termination. Investigate:

1. Check container last state and termination reason.
2. Inspect cgroup memory.current, memory.max, and memory.events.
3. Check kernel/system logs and OOM killer records.
4. Cross-check RSS, heap, NMT, and native memory metrics prior to exit.
5. Check restart/termination policies.
6. Check for any core dump; SIGKILL typically gives the JVM no chance to write hs_err.

Exit code 137 commonly corresponds to SIGKILL in container conventions, though runtime/orchestrator specifics must be confirmed. Do not conclude OOM from code 137 alone.

## 18. Common Misinterpretations

| Misconception | Correct understanding |
|---|---|
| Problematic frame is guaranteed root cause | It is typically where the fault was detected |
| Current thread is always the thread that corrupted data | It is the thread active when the error was detected |
| Frame in libjvm proves a JVM bug | Native corruption can surface inside VM code |
| Frame in a native library proves that library caused the bug | Caller may have passed a corrupted pointer/data |
| SIGSEGV is always a null pointer | Could be use-after-free, buffer overrun, or invalid mapping |
| Having hs_err guarantees having a core dump | The two artifacts use separate generation mechanisms |
| No hs_err means no crash occurred | SIGKILL, OOM killer, or file-write failures may skip report creation |
| Thread id in hs_err equals Thread.getId() | Native ID and Java thread ID are different |
| PID alone is enough to match artifacts | PIDs can be reused |
| Stacks are always complete | Corruption or missing symbols can leave stacks incomplete |
| A GC event right before crash proves GC caused it | Needs causal evidence and core/stack analysis |
| Binaries with the same name are the same build | Require build ID/hash and exact symbols |
| Exit code 137 is always OOM | Could be SIGKILL from another cause |

## 19. Fatal Incident Report Template

A useful report can follow this structure:

~~~text
Incident:
- Service / version:
- Host / container:
- PID / process start time:
- JDK vendor / full version:
- OS / architecture:
- Timestamp / JVM uptime:

Fatal error:
- Signal / exception:
- Fault address:
- Problematic frame:
- Current thread name:
- Native thread ID:
- Thread state:

Stack analysis:
- Native frames:
- Java frames:
- JNI/native boundary:
- Library path / version / build ID:
- PC offset / resolved symbol:

Correlated evidence:
- hs_err path:
- Core dump path:
- JFR recording:
- GC log:
- Application log:
- OS/container events:

Hypotheses:
- Supported by evidence:
- Not yet verified:
- Missing evidence:

Impact and mitigation:
- Affected instances:
- User impact:
- Temporary mitigation:
- Reproduction status:
- Next validation:
~~~

Clearly separate direct observations, hypotheses, and reproduced conclusions.

## 20. Checklist for Reading hs_err and Locating Frames

- Have the original hs_err and its checksum been preserved?
- Have the exact PID, process start time, and container been confirmed?
- Have JDK vendor/version/build been recorded?
- Have signal/exception code and fault address been identified?
- Has the problematic frame been read alongside module path and offset?
- Have current thread name, native ID, and state been recorded?
- Have native frames and Java frames been traced?
- Was native ID distinguished from Java thread ID?
- Do binaries and symbols match build ID/hash?
- Was PC distinguished from fault address?
- Were registers/disassembly inspected when needed?
- Was any core dump matched to the exact process?
- Are JFR/GC/application/OS logs aligned on the same timeline?
- Were SIGKILL/OOM killer/container termination checked?
- Does each JNI/native/JVM/GC/OS hypothesis have dedicated evidence?
- Does the conclusion state limitations and confidence levels?
- Are artifacts protected since they may contain secrets?

## Key Takeaways

hs_err_pid is a vital report when HotSpot encounters a fatal JVM/native error, yet it does not by itself pinpoint root cause. Read signal/exception, problematic frame, current thread, native/Java frames, and registers; distinguish PC from fault address, Java thread ID from native TID, and command durations from crash timestamps. The problematic frame is usually where the fault was detected; corruption may have started in an earlier operation. Use exact JDK/library binaries and symbols to resolve offsets, and align the report with core dumps, JFR, GC logs, application logs, and OS/container events on a single timeline. Core dumps let debuggers inspect additional threads, registers, and memory, though they can be very large and contain secrets. If the process is killed by SIGKILL or the OOM killer, hs_err may not be created. Strong conclusions separate observations from hypotheses, cite specific threads/frames and evidence, and propose controlled reproduction or further measurement to confirm root cause.