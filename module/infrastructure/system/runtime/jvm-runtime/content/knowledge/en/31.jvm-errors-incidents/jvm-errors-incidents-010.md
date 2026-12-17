# Core Dumps, Native Libraries, and Information Needed for Deep Analysis

## 1. When Are Core Dumps and Native Analysis Needed?

A Java application can fail in many ways: Java-code exceptions, OutOfMemoryError, OS process termination, or JVM/native code crashes. Each leaves behind different evidence.

A core dump records process memory state and partial process context at crash time or upon explicit dump request. It enables debuggers to analyze:
- Native stacks of all threads.
- Program counters, registers, and signals/exceptions at failure time.
- Loaded shared libraries.
- Native heap and memory mappings.
- Runtime/JVM state when appropriate debuggers and symbols are available.

HotSpot also typically writes a fatal error log, usually named hs_err_pid<pid>.log. This file summarizes the error type, failing thread, problematic frame, native stack, JVM flags, runtime version, and process details.

Core dumps and fatal error logs complement each other. Logs are easier to read and smaller; core dumps hold deeper data but are large, sensitive, and require exact matching symbols.

Not every Java error requires a core dump. A typical NullPointerException or validation exception is not a native crash. OutOfMemoryError: Java heap space generally needs GC logs, heap metrics, and a heap dump; a core dump does not replace a heap dump.

## 2. Distinguishing Java Exceptions, OOME, and Fatal Native Crashes

| Incident type | Examples | Priority evidence |
|---|---|---|
| Java exception | NullPointerException, IllegalStateException | Application logs, stack trace, request/context |
| Java heap OOME | OutOfMemoryError: Java heap space | GC log, heap metrics, heap dump |
| Metaspace/code cache OOME | OutOfMemoryError: Metaspace, code cache exhaustion | Memory pools, class loader stats, compiler/code cache |
| Native allocation failure | Native allocation or unable to create native thread | OS limits, RSS, NMT, thread count, native allocator |
| Fatal JVM/native crash | SIGSEGV, SIGBUS, SIGILL, SIGABRT, or Windows access violation | hs_err log, core/minidump, debugger, native symbols |
| OS/container kill | OOM-kill, service manager termination | Kernel/container events, exit status, cgroup metrics |

A Java exception is usually handled by the runtime and does not end the process. A fatal native crash can prevent the JVM from writing application logs or flushing buffers.

Nor does OOME necessarily create a core dump. For heap OOME, you can enable heap dumps:

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure/dumps
~~~

This is a heap dump containing the Java object graph. It differs from an OS process core dump.

## 3. Clues Inside Fatal Error Logs

### 3.1. Problematic Frame

Fatal error logs typically include a section describing the signal/exception and problematic frame. That frame can belong to:
- JVM runtime or compiler.
- Application JNI/native libraries.
- System libraries or drivers.
- Native agents/profilers.
- JIT-compiled code.

A frame inside a native library does not automatically prove that library contains the bug. Memory may have been corrupted earlier, crashing only when the library reads the bad memory. Inspect the full native stack, registers, failure timing, and operation history.

### 3.2. Current Thread and Native Stack

The log may identify the current thread, Java thread name, native thread ID, state, and native stack. For JNI crashes, stacks can traverse multiple layers:
- Java method calling a native method.
- JNI entry point.
- C/C++ functions inside the library.
- Allocator, runtime, or system calls.

The top frame method name only shows where the error was detected. Root cause may sit in an earlier frame or another thread that corrupted data.

### 3.3. JVM Arguments and Environment

Fatal error logs usually record JVM version, command line, selected flags, OS/CPU, and memory info. Keep the log intact as evidence to identify the exact build and configuration.

Environment details may be incomplete or redacted. Supplement with deployment revisions, container image digests, environment variables relevant to native libraries, and command lines from your deployment system if available.

### 3.4. Fatal Error Log Path

Location and filename can be configured:

~~~bash
-XX:ErrorFile=/secure/logs/hs_err_pid%p.log
~~~

The %p placeholder is replaced with the process ID on supported HotSpot builds. Check write permissions, disk capacity, and rotation for the path. If the JVM cannot write the file due to full disks or crashing too early, the file may be incomplete or missing.

## 4. Preserving Evidence Immediately After a Crash

Before restarting or redeploying, if operational procedures permit, preserve:
- Original hs_err_pid log.
- Core dump or Windows minidump.
- Application logs, GC logs, and rotated log files.
- JFR recordings saved on disk.
- Container/pod events, exit codes, and restart counts.
- JVM command line, flags, JDK vendor/version/build.
- Application build/commit/image digest.
- List of native libraries and versions/build IDs.
- Host kernel/OS version, architecture, and CPU.
- Crash timestamp, timezone, and clock offset if known.

Do not copy only the core file. Keep the executable and native libraries matching the crash time, or at least record build IDs and where to retrieve exact binaries. If a new deploy overwrites old libraries, symbols may no longer align.

Generate checksums to ensure artifacts remain unchanged during transfer:

~~~bash
sha256sum hs_err_pid*.log core*
~~~

PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -Path .\*
~~~

Record checksums, file sizes, timestamps, hosts, and collector identity in a manifest.

## 5. Core Dumps on Linux

### 5.1. Check Whether the Process Is Permitted to Write Core Dumps

Shell core file size limits can block dump creation:

~~~bash
ulimit -c
ulimit -c unlimited
~~~

This changes the limit in the current shell and child processes launched afterward. It does not change limits on an already-running JVM.

For a running process, inspect limits:

~~~bash
cat /proc/<pid>/limits
~~~

prlimit can view or adjust process limits if permissions and policy allow. Adjusting production processes must follow operational procedures.

### 5.2. Check core_pattern

Linux controls where cores are stored or which program receives them via:

~~~bash
cat /proc/sys/kernel/core_pattern
~~~

If the value is a path, cores are written to files matching that pattern. If it begins with a pipe, the kernel streams core data to a handler such as systemd-coredump. Consequently, you will not always find a file named core in the working directory.

Some environments further restrict cores via systemd units, container runtimes, security policies, or filesystem quotas.

### 5.3. systemd-coredump

On hosts using systemd-coredump, list and view metadata:

~~~bash
coredumpctl list
coredumpctl info <PID>
~~~

Export a core to a file for analysis:

~~~bash
coredumpctl dump <PID> --output=core.<PID>
~~~

Exact option names may vary by systemd version; check coredumpctl --help on the host. Cores may be size-capped or deleted under retention policies. If later analysis is needed, export and checksum while the artifact still exists.

### 5.4. Configuring Cores for systemd Services

For services managed by systemd, core limits can be set via LimitCORE in the unit or override:

~~~ini
[Service]
LimitCORE=infinity
~~~

After updating the unit, reload the manager and restart the service per deployment procedures so the configuration takes effect. Do not assume this change applies to the currently running process.

### 5.5. Core Dumps in Containers

Containers share the host kernel. Core creation depends on:
- Process/container core limits.
- kernel.core_pattern and host coredump handlers.
- Namespaces and filesystem access permissions.
- Container security profiles/capabilities.
- Writable volumes, disk quotas, and runtime policies.
- PID namespaces and container-to-host PID mapping.

A container lacking a core file in its local filesystem does not prove the kernel failed to create a dump. Check host coredump handlers, container events, and PID mappings.

## 6. Intentional Core Dumps and Operational Impact

### 6.1. Core Dumps After Crashes

On supported HotSpot builds, this flag controls core creation on fatal JVM errors:

~~~bash
-XX:+CreateCoredumpOnCrash
~~~

Verify the flag on the exact JDK vendor/version and OS policy. Core generation can still fail if core limit is 0, filesystems lack space, or handlers discard artifacts.

### 6.2. Sending Signals or Taking Live Dumps

Never send SIGSEGV/SIGABRT arbitrarily to "test" core dumps in production. Signals can terminate the process and disrupt service.

Tools like gcore can capture memory of a running process:

~~~bash
gcore -o /secure/dumps/java <pid>
~~~

Attaching debuggers or gcore typically pauses/freezes the process for a period and can create massive files. Use only with planning, authorization, disk headroom, and acceptance of impact.

If the goal is inspecting thread states or heap objects, thread dumps/JFR/heap dumps are more suitable and usually have different data scopes.

## 7. Analyzing Core Dumps with GDB

### 7.1. Open the Exact Executable and Core

Use the exact Java executable matching the crashed process:

~~~bash
gdb -q /path/to/exact-jdk/bin/java /path/to/core.<PID>
~~~

Do not open a core with an arbitrary java binary from PATH. Different builds misalign addresses, symbols, internal layouts, and stack interpretations.

### 7.2. Initial Investigation Commands

In GDB:

~~~gdb
set pagination off
info files
info threads
thread apply all bt
info sharedlibrary
~~~

These inspect executable/core details, thread lists, backtraces for all threads, and loaded shared libraries.

For deeper context:

~~~gdb
thread <N>
bt full
info registers
x/i $pc
disassemble
~~~

bt full can display local values or sensitive data. Restrict access and use caution before pasting output into tickets or shared logs.

### 7.3. Locate the Crashing Thread and Frame

Match the thread recorded in hs_err with the thread in GDB. Inspect program counter, registers, signal, and native stack.

A stack ending inside memcpy, malloc/free, or system functions may simply be where corruption surfaced, not where it originated. Look at application/native library frames higher up and other threads performing related operations.

### 7.4. Inspect Shared Libraries and Symbols

~~~gdb
info sharedlibrary
~~~

GDB must locate the exact shared libraries. If a library was replaced after deployment, restore the matching binary from the crashed build's image/artifact.

Without symbols, backtraces may show only raw addresses or incomplete function names. Do not extrapolate from a symbol-less stack.

## 8. Using Matching Build Symbols and Debug Information

### 8.1. Why Symbols Must Match

Debug symbols map machine-code addresses to functions, source files, lines, and variables. Mismatched symbols can:
- Display wrong function/line names.
- Fail to decode frames.
- Print nonsense variable values.
- Prevent debuggers from locating sources or shared libraries.

Match architecture, build ID or binary identity, compiler options, and library version.

### 8.2. Checking Build IDs on Linux

For ELF binaries or shared libraries:

~~~bash
readelf -n /path/to/libexample.so
readelf -n /path/to/java
~~~

Record the build ID and match it against the corresponding artifact/debuginfo. Separate debug packages or split .debug files may be required.

### 8.3. Symbol Sources

Retain:
- Exact JDK build and corresponding debuginfo.
- Native library binaries with build IDs.
- Debug symbols/PDBs or .debug files.
- Source revisions and compiler versions.
- Build flags, ABI, and architecture.
- Container image digests or package versions.

Never pull a newer library version merely because the filename matches and use its symbols to read an old core.

## 9. Using jhsdb to Inspect JVM State in Cores

GDB focuses on native process state. For HotSpot, the Serviceability Agent can inspect certain JVM structures from cores when JDK and core are compatible.

Example on JDKs shipping jhsdb:

~~~bash
jhsdb jstack --exe /path/to/exact-jdk/bin/java --core /path/to/core.<PID>
~~~

You can also view a heap summary:

~~~bash
jhsdb jmap --heap --exe /path/to/exact-jdk/bin/java --core /path/to/core.<PID>
~~~

Command names, options, and support vary by JDK. Cores require matching executables and intact structures. Not every crash type or build allows Serviceability Agent to read state cleanly.

Do not confuse:
- jcmd requires a live, attachable JVM process.
- jhsdb can analyze cores offline as supported by the JDK.
- GDB reads native process/core state.
- Heap dumps are separate HPROF files, not process core dumps.

## 10. How Are Native Libraries Loaded?

### 10.1. Java Calling Native Code via JNI

Applications invoke native code via JNI, typically using System.loadLibrary or System.load. Libraries may depend on:
- JDK/JVM native interfaces.
- C/C++ native runtimes.
- OpenSSL, compression, database drivers, or multimedia libraries.
- GPU/accelerator runtimes.
- System libraries and vendor drivers.

A Java method calling JNI can traverse multiple shared libraries. Crashes can occur in direct libraries or deep transitive dependencies.

### 10.2. How the Dynamic Linker Finds Libraries

On Linux, the dynamic loader locates shared libraries using RPATH/RUNPATH, loader caches, environment variables like LD_LIBRARY_PATH, and system rules. Exact search order depends on binary and loader.

Inspect ELF dependencies:

~~~bash
readelf -d /path/to/libexample.so
readelf -Ws /path/to/libexample.so
~~~

Inspect the loader cache:

~~~bash
ldconfig -p
~~~

ldd is helpful on trusted binaries, but should not be run on untrusted executables because some loader implementations can execute code during dependency inspection. Prefer readelf for static inspection of untrusted artifacts.

### 10.3. Windows DLLs

On Windows, the loader searches the application directory, system locations, configured search paths, and side-by-side/dependency mechanisms. PATH or DLL loading order can cause the JVM to load the wrong version.

Inspect dependencies with appropriate tools such as dumpbin /DEPENDENTS or PE analyzers. Record the actual loaded DLL path, not just the filename.

### 10.4. Same Filename, Different Binary

Two files both named libcrypto.so or native.dll can differ in ABI, version, build options, or symbols. A library loaded from an unexpected directory can cause crashes only on one host/container.

Record actual path, version, build ID/hash, and dependency chain. Check differences across local, staging, and production.

## 11. Common JNI/Native Bugs That Cause Crashes

### 11.1. Improper JNI Reference Usage

JNI local references have lifetimes scoped to the native call/frame and thread. Do not retain local references after the native method returns or pass them arbitrarily across threads.

Global references can live longer, but must be freed with DeleteGlobalRef. Forgetting to delete global references retains objects and class loaders long-term.

### 11.2. Improper JNIEnv Usage

JNIEnv is an interface bound to the current thread. Never store a JNIEnv pointer and use it from another thread.

Native-created threads must attach to the JVM before calling JNI, and detach when finished if attached as required. Improper thread lifecycles cause runtime errors or resource leaks.

### 11.3. Accessing Memory After Release

Functions like GetStringUTFChars, GetByteArrayElements, or GetPrimitiveArrayCritical have matching release contracts. Never continue reading/writing pointers after releasing them.

Do not hold critical pointers too long or perform blocking operations inside critical sections where disallowed by JNI contracts; doing so can block GC or corrupt runtime invariants.

### 11.4. Buffer Overruns, Use-After-Free, and Double Free

Native code can write past buffer bounds, dereference freed pointers, double-free, or pass wrong sizes. These bugs corrupt allocator metadata and may crash only during a later allocation/free operation.

When a crash stack ends inside the allocator, inspect prior native allocation/free paths. Use sanitizers or native allocator diagnostics on test builds to pinpoint when memory corruption occurs.

### 11.5. Exceptions and ABI Boundaries

Never let C++ exceptions cross a JNI boundary. Catch native exceptions and translate them into Java exceptions using appropriate JNI APIs.

Verify JNI method signatures, calling conventions, struct layouts, pointer widths, alignment, compiler ABIs, and architectures. ABI mismatches skew data reads or corrupt stacks/registers.

### 11.6. Thread Safety and Callbacks

Native libraries may maintain non-thread-safe global state, callbacks, or singletons. High concurrency can trigger race conditions that appear only when multiple Java threads invoke the API simultaneously.

Create controlled concurrent reproductions, capture JFR/thread dumps, and run sanitizers in test environments when possible.

## 12. Analyzing Cores on Windows

### 12.1. Minidumps and Full User Dumps

Windows Error Reporting (WER) can be configured to store local application dumps. ProcDump can also capture dumps by process or exception.

Example capturing a full dump of a running process:

~~~powershell
procdump -ma <pid> C:\SecureDumps\java-full.dmp
~~~

Example waiting for an unhandled exception using ProcDump syntax for your version:

~~~powershell
procdump -ma -e -w java.exe C:\SecureDumps
~~~

Check ProcDump help and host policies before running. Full dumps can be very large and contain sensitive data.

### 12.2. Analyzing with WinDbg

Open the dump with matching executable/symbols. Common commands:

~~~text
!analyze -v
.ecxr
k
~* kb
lm
~~~

- !analyze -v: analyzes exception/crash context.
- .ecxr: switches to the exception context if present in the dump.
- k: prints current thread stack.
- ~* kb: prints stacks for all threads.
- lm: lists loaded modules.

Exact syntax and results depend on dump type and WinDbg version. Minidumps may lack sufficient memory to analyze every frame.

### 12.3. PDBs and Symbol Paths

PDBs must match the binary build. Configure symbol paths to internal symbol servers/artifacts and confirm WinDbg loads the exact PDB. Symbol mismatches produce missing stacks or wrong source lines.

Keep executable, DLLs, PDBs, application build, and JDK build under one manifest.

## 13. Reproducing and Isolating Native Bugs

Once you have the core and symbols, build a controlled reproduction:
1. Confirm exact JDK, OS, architecture, and native library version.
2. Identify the Java entry point leading to the native method.
3. Fix input, concurrency, and duration.
4. Reduce the case to the smallest possible native call.
5. Test the same binary on an equivalent runtime.
6. Test sanitizer/debug builds in a test environment.
7. Compare stacks and signals across crashes.
8. Change only one dependency or build option per run.

Never run a suspected binary in production just to see if it crashes again. Build an isolated environment and preserve original artifacts.

## 14. Tools for Detecting Native Bugs in Test Environments

### 14.1. AddressSanitizer and UndefinedBehaviorSanitizer

If native libraries can be built from source, AddressSanitizer (ASan) detects many out-of-bounds, use-after-free, and double-free bugs. UndefinedBehaviorSanitizer (UBSan) catches various forms of undefined behavior.

Native libraries must be compiled with appropriate compiler flags and run in a test environment. ASan is not always compatible with every JVM/build/production setup; consult toolchain and runtime documentation.

### 14.2. LeakSanitizer and Native Allocation Tools

LeakSanitizer or allocator profilers help locate unfreed allocations. Valgrind/Memcheck detects invalid reads/writes and leaks, though usually with high overhead.

Choose native allocation tools based on allocator, OS, compiler, and instrumentation capability. Do not treat one tool's output as absolute proof if the runtime or dependency is only partially instrumented.

### 14.3. NMT Has Limitations

Native Memory Tracking monitors certain HotSpot-managed allocation categories. It does not replace profilers for third-party malloc/new calls.

If RSS climbs while NMT stays flat, inspect native libraries, direct buffers, mappings, and allocators. If NMT's Thread/Class/Code/GC categories grow, cross-check with JMX and runtime activity.

## 15. Core Dumps and Sensitive Data

Core/minidumps can contain nearly all process memory, including:
- Plaintext passwords, tokens, cookies, and private keys if resident in memory.
- Request/response payloads, sessions, and customer data.
- SQL, queries, and file contents.
- TLS/session state and native buffers.
- Internal addresses, paths, environment variables, and configurations.

Handle core dumps as sensitive data:
- Store in restricted-access directories.
- Encrypt at rest/in transit per policy.
- Grant access only to investigators who need it.
- Never post in public chats or unprotected tickets.
- Maintain checksums and audit trails.
- Delete per retention policy once completed.

When sharing stack traces, share verified and redacted excerpts rather than the entire core.

## 16. Fatal JVM/Native Crash Investigation Checklist

- [ ] Record incident ID, time, timezone, host/container, and PID.
- [ ] Save the original hs_err_pid log.
- [ ] Save the core/minidump if present and permitted.
- [ ] Record exit code, signal/exception, and restart count.
- [ ] Save JDK vendor/version/build, command line, and JVM flags.
- [ ] Save application revision and container image digest.
- [ ] Identify the exact Java executable build.
- [ ] Save native library paths, versions, hashes/build IDs, and dependencies.
- [ ] Save debug symbols/PDBs matching the binaries.
- [ ] Check core limits, core_pattern, or WER policies.
- [ ] Cross-reference problematic frame, native stack, and thread.
- [ ] Use GDB/WinDbg and Serviceability Agent as appropriate.
- [ ] Audit JNI references, JNIEnv, pointer lifetimes, ABI, and thread safety.
- [ ] Reproduce in a controlled test environment.
- [ ] Protect dumps as sensitive data, record checksums, and enforce retention.

## 17. Core/Native Crash Report Template

~~~text
Incident ID:
Crash timestamp / timezone:
Host / container / PID:
Application build / image digest:
JDK vendor/version/build:
OS / kernel / architecture:
JVM command line / flags:

Failure type:
  Java exception / OOME / fatal VM crash / OS kill
Signal or exception code:
Exit status:
hs_err log:
Core/minidump:
Core size / checksum:

Problematic frame:
Current thread / native thread ID:
Native stack:
Loaded native libraries:
Library paths / versions / build IDs:
Debug symbols/PDB:
JDK executable and symbols:

Recent deployment/configuration changes:
GC log / JFR / application log:
Reproduction steps:
Sanitizer/native profiler results:
Suspected cause:
Evidence supporting cause:
Evidence against cause:
Mitigation / rollback:
Next action:
Artifact access and retention:
~~~

Distinguish observations from conclusions. For example, "crashed in libexample.so" is an observation; "libexample.so caused a use-after-free" requires additional stack, symbol, or sanitizer evidence.

## 18. Key Takeaways

Core dumps capture process state at crash time; hs_err logs summarize fatal JVM errors. Both artifacts are especially valuable when faults lie in JNI, native libraries, JVM internals, or memory corruption. They differ from heap dumps used to inspect the Java object graph.

On Linux, check core limits, core_pattern, and systemd-coredump; in containers, check host handlers, namespaces, and PID mappings. On Windows, WER/ProcDump produce minidumps or full dumps, and WinDbg inspects exceptions, stacks, and modules. Always use executables, native libraries, and debug symbols that match the exact crashed build.

During analysis, start from signal/exception, problematic frame, current thread, native stack, and shared libraries. Next, inspect JNI reference/ENV lifecycles, pointer lifetimes, buffer bounds, ABI, and thread safety. Use sanitizers or native profilers in test environments to catch memory corruption.

Core/minidumps can contain secrets and user data in memory. Protect access permissions, checksums, and retention as sensitive artifacts. Never conclude root cause solely from the top frame; combine debugger evidence with build identity, timeline, and controlled reproduction.