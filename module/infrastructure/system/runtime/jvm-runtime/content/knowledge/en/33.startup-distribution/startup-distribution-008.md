# Operating System, CPU, and Native Library Compatibility

A Java application can run the same bytecode across multiple operating systems, yet that does not mean the entire application is automatically compatible with every environment. When an application uses JNI, the Foreign Function and Memory API (FFM), framework native libraries, agents, compression codecs, database drivers, or system software, execution also depends on the operating system, CPU architecture, ABI, dynamic linker, and installed native libraries.

A JAR file can be CPU-independent in its bytecode while still bundling or loading a native library compiled solely for Linux x86-64. Running that same JAR on Windows ARM64 may fail because the matching binary is missing, the executable format is wrong, the ABI mismatches, or native dependencies are absent. A binary matching the architecture can also fail to run if it expects a different version of glibc, libstdc++, or OpenSSL than the target environment provides.

For reliable deployment, treat compatibility as a matrix covering JDK vendor/version, OS/version, CPU architecture and feature set, ABI/runtime, native libraries, container base image, and library loading mechanisms. This lesson guides you through identifying the actual runtime environment, inspecting binaries and dependencies, troubleshooting native loading failures, designing cross-platform packaging, and building pre-release verification tests.

## 1. Java Portability and the Limits of Bytecode Portability

Java bytecode is designed to run on any JVM compatible with the class file version and APIs the application uses. Bytecode does not directly contain x86-64 or AArch64 machine code. The JVM can interpret or JIT-compile bytecode into machine instructions suited to the current CPU.

This provides a strong layer of portability:

- The same JAR can run on Linux, Windows, and macOS given a compatible JDK/JRE.
- The same bytecode can be JIT-compiled for different CPU architectures.
- The JVM provides standard APIs that hide many OS differences.
- A single build can be deployed across many compatible Java environments.

However, portability is bounded whenever the application relies on details outside the JVM.

### 1.1. Sources of Platform Dependency

| Component | Why is it platform-dependent? | Examples |
|---|---|---|
| JNI library | Contains machine code and follows the OS/CPU ABI | `libcodec.so`, `codec.dll`, `libcodec.dylib` |
| FFM downcall | Calls native functions per ABI calling convention and layout | C libraries using structs, pointers, `size_t` |
| Native agent | Loaded into the JVM process in the OS's executable format | profiler agents, monitoring agents |
| Auxiliary executable | JVM spawns external programs via `ProcessBuilder` | `ffmpeg`, `git`, shell commands |
| File system | Paths, permissions, case sensitivity, and locking differ | `/opt/app` vs. `C:\app` |
| System library | Native binaries link against specific runtime libraries | glibc, musl, libstdc++, OpenSSL |
| CPU instructions | Binaries may require specific instruction sets | AVX2, AVX-512, NEON |
| OS services | OS APIs and I/O mechanisms differ | epoll, kqueue, IOCP |

A pure Java application can be substantially more portable than one with native dependencies. When evaluating compatibility, inventory both direct dependencies and native dependencies loaded indirectly by frameworks.

### 1.2. A JAR Is Not Necessarily a Portable Artifact

A JAR may contain:
- Java class files.
- Platform-independent resources.
- Native binaries for one or more OS/CPU targets.
- Installation scripts or launchers.
- Configuration selecting libraries by OS/architecture.

If a JAR bundles only one native binary, it is compatible only with the environment combinations that binary supports. If it bundles multiple binaries, the loader code must pick the right artifact for the OS and architecture while handling cases where no matching build exists.

## 2. Identifying the Actual Runtime Environment

Before debugging native loading, record the environment of the exact JVM process. Do not infer the OS or CPU from a developer machine or from a container image name.

### 2.1. Collecting Information from Java

You can log the following system properties on application startup:

~~~java
public final class RuntimeEnvironment {
    public static void print() {
        String[] keys = {
            "java.version",
            "java.runtime.version",
            "java.vendor",
            "java.vm.name",
            "java.vm.version",
            "os.name",
            "os.version",
            "os.arch",
            "sun.arch.data.model",
            "file.separator",
            "path.separator",
            "line.separator",
            "java.library.path"
        };

        for (String key : keys) {
            System.out.println(
                key + "=" + System.getProperty(key, "<not available>")
            );
        }
    }
}
~~~

Not every property is a standard API with identical guarantees across all vendors. For instance, `os.arch` usually reflects the architecture name reported by the JVM rather than the full CPU feature list. Combine with OS tools when verifying ABIs or instruction sets.

### 2.2. Collecting Information from the JVM Process

Useful commands:

~~~shell
java -version
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
jcmd <pid> VM.system_properties
~~~

Information to record:
- JDK vendor and build.
- Java feature version and runtime patch version.
- JVM implementation.
- Flags affecting container, CPU, or native access.
- System properties.
- PID, command line, and startup timestamp.

A host with multiple JDKs installed may run the application using a different runtime than `java` in an interactive terminal. Inspect the actual executable invoked by the service manager, container entrypoint, or process supervisor.

### 2.3. Collecting Information from the Operating System

Linux:

~~~shell
uname -a
uname -m
getconf LONG_BIT
cat /etc/os-release
lscpu
~~~

macOS:

~~~shell
uname -a
uname -m
sw_vers
sysctl -a | grep machdep.cpu
~~~

Windows PowerShell:

~~~powershell
[System.Runtime.InteropServices.RuntimeInformation]::OSDescription
[System.Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture
[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
Get-CimInstance Win32_OperatingSystem
Get-CimInstance Win32_Processor
~~~

Tools and fields may vary by distribution or permissions. Inside containers, `uname` can reflect the host kernel while userland libraries come from the container image. Record the host kernel, container userland, and process architecture.

## 3. Operating Systems: Binary Formats, Loaders, and Runtimes

Operating systems use different executable and dynamic library formats.

| Operating system | Executable / library format | Dynamic loader or related mechanism |
|---|---|---|
| Linux | ELF, shared objects typically ending in `.so` | ELF interpreter and dynamic linker/loader |
| Windows | PE/COFF, dynamic libraries typically `.dll` | Windows loader |
| macOS | Mach-O, dynamic libraries typically `.dylib` | `dyld` |

A file extension does not prove a binary has the right format or architecture. A file named `libfoo.so` can still be an ELF binary for AArch64 while the JVM process runs x86-64.

### 3.1. Linux

Linux native libraries are typically ELF shared objects. The dynamic linker resolves dependencies via `SONAME`, `RPATH`/`RUNPATH`, loader cache, and configured paths.

Items to verify:
- ELF class: 32-bit or 64-bit.
- Machine architecture: x86-64, AArch64, ARM, RISC-V, or another architecture.
- Dynamic dependencies.
- Required symbol versions.
- glibc or musl compatibility.
- `RPATH`/`RUNPATH` and library search paths.
- Permissions and mount options.

Tools:
~~~shell
file libnative.so
readelf -h libnative.so
readelf -d libnative.so
readelf --version-info libnative.so
ldd libnative.so
~~~

Note: never run `ldd` on an untrusted binary. Depending on the implementation, `ldd` may trigger execution of the binary's loader or code. For untrusted artifacts, prefer `file` and `readelf` for static inspection; use `ldd` only on trusted binaries in controlled environments.

### 3.2. Windows

Windows native libraries are typically DLLs in PE format. Loading can fail due to:
- Wrong machine type (x64, ARM64, x86).
- Missing dependent DLLs.
- Missing Visual C++ Redistributable or corresponding runtime.
- DLL search path lacking the required directory.
- Incompatible export/import symbol versions.
- Access permissions, policies, or endpoint protection.

Tools:
~~~powershell
dumpbin /headers native.dll
dumpbin /dependents native.dll
where.exe native.dll
Get-Process -Id <pid>
~~~

`dumpbin` is part of the Visual Studio toolset. If unavailable, use a compatible PE analysis tool. Process Monitor can help trace DLL lookup failures and paths attempted by the loader.

### 3.3. macOS

macOS native libraries typically use Mach-O. Inspect:
~~~shell
file libnative.dylib
otool -L libnative.dylib
otool -hv libnative.dylib
lipo -info libnative.dylib
codesign -dv --verbose=4 libnative.dylib
~~~

Apple Silicon typically runs ARM64; Intel Macs use x86-64. Some universal binaries contain multiple architecture slices. An x86-64-only binary can run via Rosetta on supported environments, yet do not assume Rosetta is available in production or containers.

Code signing, notarization, hardened runtime, and library validation policies can affect code loading. Check signing policies for both the application and libraries.

## 4. CPU Architecture and Instruction Sets

The CPU architecture determines the baseline instruction set and native calling conventions. Common architectures:
- x86-64 / AMD64.
- AArch64 / ARM64.
- x86 32-bit.
- ARM 32-bit.
- RISC-V 64-bit.

The JVM can run bytecode on architectures supported by its build. However, native libraries must provide binaries matching the process's exact architecture and ABI.

### 4.1. OS Architecture vs. Process Architecture

A 64-bit OS can support 32-bit processes in certain configurations. Therefore, OS architecture and process architecture are not guaranteed to match.

Fields to distinguish:
- Host CPU architecture.
- Kernel architecture.
- Userland architecture.
- JVM process architecture.
- Native library architecture.

A JNI library must match the JVM's process architecture. A 32-bit JVM cannot load a 64-bit native library merely because the OS is 64-bit.

### 4.2. CPU Feature Flags

Even within x86-64, CPUs can support different instruction subsets:
- SSE2, SSE4.x.
- AVX, AVX2.
- AVX-512 subsets.
- AES-NI.
- BMI, FMA.

ARM64 can have differing feature extensions such as crypto, SVE, or platform-specific extensions.

A native binary compiled targeting too new a CPU can hit `Illegal instruction` when running on an older CPU. This is not a Java bytecode error; the process executed an instruction unsupported by the CPU.

On Linux you can check:

~~~shell
lscpu
grep -m1 -E 'flags|Features' /proc/cpuinfo
~~~

On macOS:
~~~shell
sysctl -a | grep machdep.cpu
~~~

On Windows, use vendor utilities or system APIs to inspect feature sets. Do not rely solely on model names; VMs, hypervisors, and cloud instances may expose a different feature set than the physical host.

### 4.3. JIT and CPU Feature Detection

HotSpot JIT can choose code generation based on CPU features observed at runtime. The JVM can optimize certain operations with vector instructions or intrinsics when hardware supports them.

This differs from pre-built native libraries:
- JIT code is emitted according to runtime CPU feature detection and JVM implementation.
- Native libraries are typically compiled ahead of time for a target architecture/feature baseline.
- A binary using overly new instructions can crash before Java code has a chance to handle anything.
- Some libraries bundle multiple implementations and use runtime dispatch.

Do not disable JIT to work around `Illegal instruction` from a JNI library if evidence shows the fault lies in native code. Check the instruction pointer, module, and stack in the crash report.

### 4.4. Choosing a CPU Baseline When Building Native Code

Use a target baseline compatible with the lowest common denominator CPU the product commits to support. Avoid compiling entire libraries with native machine flags if the artifact must run across multiple CPU generations.

Some build toolchains support:
- Specific target architectures.
- CPU baselines.
- Runtime dispatch for optimized implementations.
- Splitting object files by feature set.
- Feature checks before calling specialized code paths.

Review compiler and CPU vendor documentation when selecting baselines. Exact flag names depend on GCC, Clang, MSVC, and the toolchain.

## 5. ABI, Calling Conventions, and Data Layout

The ABI (Application Binary Interface) specifies how native components interact at the binary level:
- Calling conventions and how arguments/return values are passed.
- Register usage and stack alignment.
- Type sizes, alignment, and layout.
- Name mangling.
- Symbol visibility and linking.
- Exception/unwinding conventions.
- C++ runtime compatibility.

Two libraries with the same CPU architecture but incompatible ABIs can still fail to link or misbehave at runtime.

### 5.1. 32-Bit and 64-Bit Data Models

Systems can use different data models such as LP64 or LLP64.

Common examples:
- 64-bit Unix-like systems typically use LP64: `long` and pointers are 64-bit.
- 64-bit Windows typically uses LLP64: `long` remains 32-bit while pointers are 64-bit.

Never assume C `long` has the same size on every 64-bit OS. This is especially critical when mapping C types in JNI or FFM.

### 5.2. C Types and Java Types Do Not Always Map Directly

Examples:
- C `int` is typically 32-bit on common ABIs, though verify the ABI.
- C `long` size depends on the data model.
- `size_t` matches pointer width.
- `void*` is a pointer.
- C `struct`s include padding and alignment.
- `enum` representation depends on compiler/ABI.
- C strings are byte sequences with encoding conventions defined by the API.

In FFM, use `ValueLayout` and `MemoryLayout` matching the ABI rather than assuming sizes. In JNI, use proper JNI types and never cast pointers to Java `int` on 64-bit processes.

### 5.3. Calling Conventions

The calling convention specifies whether arguments pass via registers or the stack, who preserves registers, and how results return. FFM's `Linker` requires a `FunctionDescriptor` and `Linker.Option` matching the platform's native ABI.

Do not call a native function with a descriptor guessed from the function name alone. Determine:
- Exact prototype.
- Return type.
- Argument types.
- Variadic vs. fixed-arity.
- Struct layout.
- Alignment.
- Calling convention/ABI.
- Pointer ownership and lifetime.

A mismatched descriptor can cause crashes, stack corruption, or corrupted data rather than a clean Java exception.

## 6. System Libraries and Runtime Dependencies

Native libraries frequently depend on other libraries. A shared object may exist on disk yet still fail to load due to missing transitive dependencies.

### 6.1. Linux: glibc and musl

Linux distributions may use glibc or musl libc. For example, many Debian/Ubuntu images use glibc; Alpine Linux typically uses musl.

A binary built against glibc may not run directly on Alpine without an appropriate compatibility layer. Conversely, a binary built for musl may be incompatible with a glibc environment if it relies on specific semantics or symbols.

Beyond libc, dependencies may include:
- `libstdc++`.
- `libgcc_s`.
- OpenSSL/`libcrypto`.
- `zlib`.
- `libstdc++` symbol versions.
- `libgcc` ABI.
- Graphics, database, or media libraries.

Inspect dynamic dependencies and symbol versions. Never solve missing libraries by copying a random `.so` file into an image, as that can cause ABI conflicts or broken dependency chains.

### 6.2. Windows Runtime Dependencies

Native DLLs may depend on:
- Visual C++ runtime.
- Universal C Runtime.
- Windows API version.
- Vendor-supplied DLLs.
- Side-by-side assemblies or manifests.

Package the proper DLLs and redistributables per license/vendor guidance. Do not copy system DLLs from a developer workstation to production to patch missing dependencies.

### 6.3. macOS Frameworks and Deployment Targets

macOS binaries may require:
- A minimum macOS version.
- Specific system frameworks.
- Matching architecture slices.
- Code signing and hardened runtime policies.
- Matching library paths or install names.

A binary built on a newer macOS release may inadvertently depend on APIs absent on older macOS releases. Configure the deployment target and test on the baseline OS.

## 7. JNI: Loading and Binding Native Libraries

JNI allows Java to invoke native code. A JNI library must be built for the JVM's exact OS, architecture, process bitness, and ABI.

### 7.1. System.loadLibrary and System.load

Example:

~~~java
public final class NativeCodec {
    static {
        System.loadLibrary("codec");
    }

    public static native byte[] compress(byte[] input);
}
~~~

`System.loadLibrary` takes a logical library name. The JVM locates the library according to platform naming conventions and `java.library.path`/loader behavior.

`System.load` takes an absolute path to the native library file:

~~~java
System.load("/opt/app/native/libcodec.so");
~~~

Paths, separators, and naming conventions vary across OSes. Never hard-code `.so` when the application must run on Windows or macOS.

### 7.2. java.library.path

You can inspect it:

~~~java
System.out.println(System.getProperty("java.library.path"));
~~~

Search paths can be influenced by startup flags and platform loader behavior. Do not mutate `java.library.path` after libraries have loaded and expect all loader caches to update.

Place native libraries in a clear location, set proper permissions, and prefer absolute paths if packaging requires them. Avoid placing native libraries in directories writable by untrusted users.

### 7.3. UnsatisfiedLinkError Failures

Examples:
- `no codec in java.library.path`.
- `wrong ELF class`.
- `Can't load AMD 64-bit .dll on a IA 32-bit platform`.
- `undefined symbol`.
- `dependent shared library not found`.
- `symbol lookup error`.

Each error can originate from a different layer:
1. File not found.
2. File found, but wrong format/architecture.
3. Loader found the binary, but a dependency is missing.
4. Dependency exists, but symbol/version mismatches.
5. Library loaded, but JNI method binding mismatches.
6. Library loaded, but native function fails during execution.

Do not handle every `UnsatisfiedLinkError` by adding directories to `java.library.path`. Read the full message and pinpoint which loader step failed.

### 7.4. JNI Libraries and Class Loader Lifecycles

Loaded native libraries are tied to class loader and JVM semantics. Some JVMs restrict loading the same native library across multiple class loaders to avoid conflicting native state.

In plugin/hot-reload environments:
- Avoid letting multiple plugin generations attempt incompatible loads of the same binary.
- Define a clear owner for the native library.
- Manage callbacks and global references.
- Do not assume unloading a class loader immediately unloads the native library.
- Check JDK and vendor limitations.

If a library holds global state, native singletons, or callbacks, design its lifecycle more carefully than an ordinary Java class.

## 8. FFM: ABI and Native Access Across JDKs

The Foreign Function and Memory API enables Java to interact with native memory and invoke native functions via `Linker`/`SymbolLookup`. FFM was finalized in JDK 22 under JEP 454.

### 8.1. FFM Still Depends on OS/CPU/ABI

FFM eliminates the need to write JNI glue code, yet it does not make native APIs automatically portable. The application still must:
- Select the right native library for OS/architecture.
- Match the C ABI.
- Describe the exact `FunctionDescriptor`.
- Use matching `MemoryLayout` and alignment.
- Manage pointer lifetimes.
- Handle native error conventions.
- Ensure native dependencies exist.

An incorrect downcall descriptor can cause memory corruption or crashes.

### 8.2. Linker and Canonical Layouts

`Linker` provides ABI details and canonical layouts for the platform. Use layouts from `Linker`/`ValueLayout` instead of assuming pointers or C `long` have identical sizes on every OS.

Conceptual example:

~~~java
Linker linker = Linker.nativeLinker();
var addressLayout = linker.canonicalLayouts().get("void*");
var sizeTLayout = linker.canonicalLayouts().get("size_t");
~~~

Layout names and usage depend on the specific JDK API. Consult API documentation for the target JDK. Do not hard-code pointer or `size_t` sizes if code must run across multiple architectures.

### 8.3. Native Access Restrictions

Since JDK 22, FFM is a finalized API. JDK 24 further modifies native access warnings and restrictions for JNI per JEP 472. Applications must review native access configuration for the JDK they run on.

For code on the classpath, you may need to enable native access for the unnamed module:

~~~shell
java --enable-native-access=ALL-UNNAMED -jar app.jar
~~~

For named modules, grant access only to modules that require it. Do not grant broader native access than needed. Warning/denial modes may evolve across releases; check JDK documentation and startup warnings on the exact runtime.

### 8.4. JNI and FFM Do Not Replace ABI Testing

Whether using JNI or FFM, test on every OS/CPU/ABI combination. FFM lets you express native layouts in Java and reduces boilerplate, yet it cannot fix a native library built for the wrong architecture or missing dependencies.

## 9. Container Images and Userland Compatibility

Containers package userland libraries and application dependencies while still sharing the host kernel. Therefore, containers are not completely independent of the host OS/kernel.

### 9.1. Base Images Affect Native Compatibility

Examples:
- Debian/Ubuntu images typically use glibc.
- Alpine images typically use musl.
- Distroless images strip shells/tools while keeping needed runtime libraries.
- Custom images may omit dependencies required by native libraries.

Choose base images based on native dependencies, not solely image size. A smaller image might lack the `libc` or runtime a library requires.

### 9.2. Multi-Architecture Images

Container registries can store manifest lists/indexes pointing to per-architecture images, such as `linux/amd64` and `linux/arm64`.

Inspect:
~~~shell
docker buildx imagetools inspect <image>
docker image inspect <image>
~~~

Ensure the image contains the right JDK and native binaries for the target architecture. A multi-arch Java base image does not automatically make a native JAR dependency multi-arch. If the application JAR contains only `libfoo.so` for amd64, running the arm64 image still fails.

### 9.3. Building Native Binaries in Compatible Environments

Native binaries should be built in a toolchain with explicit targets:
- Target OS.
- CPU architecture.
- ABI/libc baseline.
- Compiler version.
- C/C++ runtime.
- Minimum OS version.
- CPU feature baseline.

Cross-compilation can be used, provided binaries are tested on the real target runtime or a suitable emulator. A successful build does not prove a library loads in the production image.

### 9.4. Do Not Rely on Accidental Host Libraries

An image may run on a developer's machine because the host happens to expose libraries via bind mounts or shared paths. The production image may lack those dependencies.

Test the final container image in a clean environment:
- Without mounting host libraries beyond explicit requirements.
- Using the exact runtime user and permissions.
- Using the exact entrypoint.
- Checking loader paths.
- Checking OS release and `libc`.
- Testing startup and actually calling native functions, not merely loading classes.

## 10. OS Differences Beyond Native Binaries

Even when native libraries are compatible, application behavior can still differ due to OS APIs and filesystems.

### 10.1. Paths and Filenames

Common differences:
- Path separators: `/` vs. `\`.
- Path list separators: `:` vs. `;`.
- Case sensitivity differences.
- Reserved filenames on Windows.
- Symlink and permission semantics.
- File locking and rename behavior.
- Unicode normalization on some filesystems.
- Maximum path length per environment.

Use `java.nio.file.Path` and `Files` rather than manual string concatenation for paths. Never assume paths can always be joined with forward slashes.

### 10.2. Process Execution

`ProcessBuilder` executes OS executables and arguments. Shell commands are not portable:
- `bash`/`sh` on Linux.
- PowerShell/`cmd` on Windows.
- `zsh` or other shells on macOS.

Do not concatenate a single command string assuming every OS parses it identically. Pass executable and arguments separately to `ProcessBuilder`; if a shell is truly needed, select the platform-appropriate shell and handle quoting intentionally.

### 10.3. Signals, Sockets, and I/O

OS differences can affect:
- Signal handling.
- Socket options.
- `epoll` on Linux.
- `kqueue` on BSD/macOS.
- IOCP on Windows.
- File descriptor/handle limits.
- Unix domain sockets.
- File watcher behavior.

The JDK generally provides portable APIs, though underlying implementations and tuning differ. When frameworks use native transports (e.g., native event loops), provide fallbacks or per-OS/architecture artifacts.

### 10.4. TLS and Cryptography

TLS behavior can depend on:
- JDK security providers.
- Native crypto libraries.
- OS certificate stores.
- OpenSSL version.
- Cipher availability.
- FIPS mode or policies.
- System clock and trust store.

An application that launches yet fails TLS connections may hit an incompatibility at the security provider/certificate layer rather than native library loading. Capture the exception chain, provider list, and TLS debug logs in a controlled environment.

## 11. Native Dependencies in Frameworks and Agents

Many applications do not write JNI directly yet still load native code through:
- Netty native transports.
- Compression libraries.
- Database drivers.
- Image/video processing libraries.
- Cryptography providers.
- Machine learning runtimes.
- Profiler/monitoring agents.
- Container security agents.

### 11.1. Identifying Indirect Native Dependencies

Do not search source code solely for `System.loadLibrary`. Inspect:
- Build tool dependency trees.
- JAR contents and native resource paths.
- Framework startup logs.
- Loaded modules/shared libraries of the process.
- Native agent command-line flags.
- SBOM or dependency inventories.

Some libraries extract native binaries into a temporary directory before loading. When a container filesystem is read-only or `noexec`, extraction/loading can fail even if the binary matches the architecture.

### 11.2. Temporary Directories and Permissions

Check:
- `java.io.tmpdir`.
- Whether the directory exists.
- Whether the process user has write permission.
- Whether the mount is read-only.
- Whether `noexec` blocks loading executable mappings.
- Whether sufficient disk quota remains.
- Whether security policies block file extraction.

Do not open permissions across the entire filesystem to fix errors. Grant minimal permissions solely to the directory the application needs.

### 11.3. Java Agents and Native Agents

Java agents use the Instrumentation API and typically operate at bytecode level, yet agents can still pull in native libraries. Native JVMTI agents are typically loaded via appropriate agent flags and must match the OS/CPU/JDK.

A profiler working on a laptop is not guaranteed to run inside a production image. Verify:
- Agent binary architecture.
- JDK version support.
- JVMTI compatibility.
- Native dependencies.
- Container permissions/capabilities.
- `ptrace`/security restrictions if required by the tool.

## 12. Diagnosing Native Loading Failures by Layer

When startup throws `UnsatisfiedLinkError` or the process crashes in native code, step through layers systematically to isolate the exact failure point.

### 12.1. Step 1: Confirm Runtime Identity

Collect:
- JDK vendor/version/build.
- OS release and kernel.
- Process architecture and bitness.
- Container image/base image.
- JVM flags and `java.library.path`.
- User, working directory, and mount permissions.

Do not substitute build-machine output for the production process.

### 12.2. Step 2: Confirm Binary Format and Architecture

Linux:
~~~shell
file libnative.so
readelf -h libnative.so
~~~

macOS:
~~~shell
file libnative.dylib
lipo -info libnative.dylib
~~~

Windows:
~~~powershell
dumpbin /headers native.dll
~~~

If the architecture or binary format is wrong, replace it with the right artifact. Adding paths cannot fix a machine-type mismatch.

### 12.3. Step 3: Check the Dependency Chain

Linux:
~~~shell
readelf -d libnative.so
readelf --version-info libnative.so
ldd libnative.so
~~~

macOS:
~~~shell
otool -L libnative.dylib
~~~

Windows:
~~~powershell
dumpbin /dependents native.dll
~~~

Identify which dependency is missing or which symbol version mismatches. Inspect transitive dependencies too.

### 12.4. Step 4: Observe the Dynamic Loader

On Linux you can enable diagnostics in a controlled run:

~~~shell
LD_DEBUG=libs java -jar app.jar
~~~

You can use `strace` to trace file lookups and syscalls if permitted:

~~~shell
strace -f -e trace=openat,access,execve java -jar app.jar
~~~

macOS provides `dyld` diagnostic variables, though restricted by security policy and SIP depending on the environment. Windows can use Process Monitor to inspect DLL search attempts.

Never leave loader tracing enabled permanently in production, as logs can become huge and expose internal paths.

### 12.5. Step 5: Distinguish Load Failures from Native Crashes

- `UnsatisfiedLinkError`: library or symbol could not be resolved by JNI/loader mechanisms.
- `NoClassDefFoundError`: a Java class/resource dependency may be missing, though sometimes seen in wrapper code around native loading.
- `SIGSEGV` / `EXCEPTION_ACCESS_VIOLATION`: likely a native memory access bug.
- `Illegal instruction`: CPU lacks the instruction or the binary picked the wrong feature path.
- `hs_err_pid` log: provides native stack, problematic frame, loaded libraries, and JVM environment when HotSpot writes a fatal error report.

If the process crashes after the library loads successfully, investigate native code, ABI, pointer lifetime, thread safety, and CPU instructions; do not stop at inspecting `java.library.path`.

## 13. Testing the Compatibility Matrix

An application should explicitly publish supported combinations rather than claiming broadly that it runs on Java 21.

### 13.1. Minimal Matrix

| Dimension | Example values to verify |
|---|---|
| JDK | Vendor, feature version, patch/build |
| OS | Linux distro/release, Windows version, macOS version |
| CPU | x86-64, AArch64; feature baseline |
| Process bitness | 64-bit, or 32-bit if still supported |
| `libc`/runtime | glibc version, musl, Windows runtime, macOS deployment target |
| Native dependencies | Version, architecture, ABI, checksum |
| Container | Base image, manifest platform, runtime configuration |
| Security | Native access flags, code signing, filesystem permissions |
| Workload | Startup, native function execution, concurrency, shutdown |

You do not need to test every imaginable combination. Choose baselines and committed supported combinations, plus high-risk environments like Alpine/musl, ARM64, or read-only containers.

### 13.2. Test Stages

1. **Build test:** confirm the toolchain produces artifacts for target architectures.
2. **Static inspection:** check format, machine type, dynamic dependencies, and symbol versions.
3. **Load test:** boot the JVM and load native libraries.
4. **Functional test:** call native functions with representative inputs.
5. **Stress test:** concurrency, memory ownership, error paths, and long-running calls.
6. **Shutdown test:** release resources, callbacks, and native threads.
7. **Container test:** run the final image with realistic user/permissions/limits.
8. **Compatibility test:** run on each supported OS/JDK/CPU baseline.

Loading successfully does not prove a library is right. An ABI mismatch may corrupt data only when invoking a specific function or passing a specific struct.

### 13.3. Test Negative Paths Too

Verify:
- Matching native binary absent.
- Wrong-architecture binary.
- Missing dependency.
- Permission denied.
- Read-only/`noexec` temporary directory.
- Native function returning an error code.
- Native function raising a signal/crash on invalid input.
- Shutdown while a native call is in progress.
- Multiple class loaders or multiple threads accessing the library concurrently.

Negative tests catch compatibility failures in CI rather than production.

## 14. Designing Cross-Platform Packaging

Several packaging strategies exist:

### 14.1. One Artifact per OS/Architecture

Examples:
- `app-linux-x86_64.tar.gz`.
- `app-linux-aarch64.tar.gz`.
- `app-windows-x86_64.zip`.
- `app-macos-aarch64.tar.gz`.

The advantage is explicit, controllable native dependencies. The drawback is a higher artifact count.

### 14.2. One JAR Containing Multiple Native Variants

A JAR might contain:
~~~text
META-INF/native/linux-x86_64/libcodec.so
META-INF/native/linux-aarch64/libcodec.so
META-INF/native/windows-x86_64/codec.dll
META-INF/native/macos-aarch64/libcodec.dylib
~~~

The loader selects the variant based on OS/architecture, extracts it into a temp or cache directory, verifies checksums, and loads the library.

Requirements to handle:
- Accurate OS/architecture mapping.
- Process bitness.
- Cache directory and permissions.
- Atomic extraction.
- File locking when multiple processes start concurrently.
- Version/checksum checks to avoid loading stale libraries.
- Read-only/`noexec` containers.
- Never extracting binaries from untrusted sources.

### 14.3. Multi-Arch Container Images

Build a separate image for each architecture and publish a manifest list/index. Each image must contain:
- Architecture-matched JDK.
- ABI-matched native libraries.
- Compatible base image.
- Identical entrypoint and permissions.
- Smoke tests on the corresponding architecture.

Never alter manifest metadata alone while leaving an amd64 binary inside an arm64 image.

### 14.4. SBOM and Provenance

Native dependencies must be inventoried with versions and licenses. An SBOM should include:
- Java dependencies.
- Native shared libraries.
- OS packages.
- Compiler/runtime libraries.
- Agent binaries.
- Architecture and source provenance.
- Checksums or artifact digests.

When upgrading a native library version, test compatibility and security across all committed targets.

## 15. Security When Loading Native Code

Native libraries run inside the process with the application's privileges and can access memory directly. Bad pointers or native bugs can corrupt the entire JVM process.

Principles:
- Load binaries only from trusted, integrity-verified sources.
- Use native library directories non-writable by untrusted users.
- Avoid library paths containing the current working directory or uncontrolled writable directories.
- Pin versions and checksums.
- Manage code signing/notarization on platforms requiring it.
- Restrict native access by module and JDK policy.
- Never pass pointers or buffers after their lifetime has ended.
- Update native dependencies per security advisories.
- Isolate high-risk native workloads into separate processes when isolation is needed.

JNI and FFM do not sandbox native code. A native library can crash the JVM, read/write invalid memory, or execute system operations under process privileges.

## 16. Example Scenarios and Resolutions

### 16.1. UnsatisfiedLinkError on Alpine Linux

Symptoms:
- JAR runs on Ubuntu.
- Same JAR on Alpine reports failure loading native library.
- The `.so` file exists and matches x86-64.

Hypotheses:
- Binary was built against glibc while the image uses musl.
- Transitive dependency or symbol version is missing.

Checks:
1. `file` and `readelf -h` to confirm ELF architecture.
2. `readelf -d` and `--version-info` to inspect dependencies/symbol versions.
3. Determine the image's `libc`.
4. Use an artifact built for musl or pick a compatible base image.
5. Run functional tests inside the final image.

### 16.2. Illegal Instruction on an Older ARM/CPU Node

Symptoms:
- Native function runs on newer nodes yet crashes on older nodes.
- `hs_err_pid` log shows the problematic frame inside the native library.
- CPU lacks a feature used by the binary.

Hypotheses:
- Binary was compiled with too recent a CPU baseline or runtime dispatch chose the wrong implementation.

Resolutions:
- Rebuild with a supported baseline.
- Use runtime feature detection.
- Test on the lowest committed baseline CPU.
- Do not merely bump the JDK version if the instruction resides in the native library.

### 16.3. DLL Load Failure on Windows

Symptoms:
- Java throws `UnsatisfiedLinkError`.
- Primary DLL exists yet the loader reports module not found.

Hypotheses:
- A dependent DLL is missing.
- Wrong architecture or missing Visual C++ runtime.
- Incorrect search path.

Resolutions:
- Run `dumpbin /dependents`.
- Use Process Monitor to inspect DLL lookups.
- Install/package the redistributable per vendor guidance.
- Confirm JVM and DLL share the same process architecture.

### 16.4. Native Agent Runs on Laptop but Fails in Container

Symptoms:
- Agent loads on developer machine.
- In container, agent cannot find dependencies or cannot write temporary files.
- Image runs non-root with a read-only filesystem.

Hypotheses:
- Missing runtime packages.
- Non-writable temporary directory.
- Agent requires native capabilities/`ptrace` blocked by policy.
- Wrong binary architecture.

Resolutions:
- Inspect dependency chain and agent docs.
- Mount a dedicated writable temp volume with least privilege.
- Verify required security capabilities.
- Use an agent build supporting the corresponding OS/CPU/JDK.

## 17. Pre-Release Checklist

### Runtime Identity
- [ ] JDK vendor, feature version, and patch/build confirmed.
- [ ] OS release and kernel baseline recorded.
- [ ] JVM process architecture and bitness verified.
- [ ] Container userland/`libc` confirmed.

### Native Artifacts
- [ ] Each library matches binary format and architecture.
- [ ] ABI/calling convention/data layout verified.
- [ ] Dynamic dependencies and symbol versions complete.
- [ ] CPU feature baseline compatible.
- [ ] Checksums, version, and provenance recorded.

### Packaging and Loading
- [ ] Library path and temporary directory configured correctly.
- [ ] Write/execute permissions align with container security.
- [ ] No reliance on accidental host libraries.
- [ ] Multi-arch images bundle matching native artifacts.
- [ ] Native access flags/module policies match the JDK.

### Runtime Validation
- [ ] Startup/load smoke tests pass.
- [ ] Native function functional tests pass.
- [ ] Stress/concurrency tests pass.
- [ ] Error paths and shutdown cleanup verified.
- [ ] Crash logs and diagnostics are collectible.

### Operations
- [ ] Compatibility matrix published.
- [ ] SBOM includes native dependencies.
- [ ] Monitoring records runtime identity.
- [ ] Rollback artifacts available.
- [ ] Production image tested in a clean environment.

## 18. Key Takeaways

- Portable Java bytecode does not mean an entire application with native dependencies is portable.
- JNI, FFM, native agents, and auxiliary executables depend on OS, CPU, ABI, and runtime libraries.
- Accurately identify the process's JDK vendor/build, OS, kernel, userland, process architecture, and bitness.
- Linux ELF/`.so`, Windows PE/DLL, and macOS Mach-O/`.dylib` have distinct loader and dependency semantics.
- CPU architecture alone is insufficient; native binaries may also require instruction sets such as AVX2 or ARM extensions.
- JIT code generation adapts to runtime CPU features, unlike pre-built native binaries.
- The ABI governs calling conventions, data layouts, alignment, symbols, and runtime compatibility.
- C `long`, `size_t`, and pointers do not share identical sizes across every data model; use ABI-accurate layouts in FFM/JNI.
- glibc and musl cannot be treated as interchangeable equivalents for every native binary.
- Inspect dependency chains with `file`/`readelf`/`otool`/`dumpbin` and OS-appropriate dynamic loader diagnostics.
- `UnsatisfiedLinkError` can stem from a missing file, wrong architecture, missing dependency, or symbol mismatch.
- JEP 454 finalized FFM in JDK 22; JEP 472 changes native access warnings for JNI in JDK 24.
- Container images must include matching native dependencies; a multi-arch Java image does not automatically make native JAR dependencies multi-arch.
- Test on the final image with the actual user, permissions, `libc`, and CPU baseline.
- Passing a load test is not enough; exercise functions, stress, error paths, and shutdown.
- Native code runs with process privileges and can crash the JVM; load only trusted artifacts with provenance and checksums.
- Publish a compatibility matrix by JDK/OS/CPU/ABI/native dependency combinations rather than making generic claims.

When a Java application fails to run in a new environment, separate the bytecode layer from the native layer. Identify the runtime identity, inspect binary formats and architectures, verify ABI and dependency chains, and exercise native functions inside the final image. A compatibility matrix tested across supported baselines surfaces loader, CPU instruction, and native runtime errors before release.

## References

- Java Native Interface Specification: https://docs.oracle.com/en/java/javase/24/docs/specs/jni/
- Foreign Function and Memory API: https://docs.oracle.com/en/java/javase/24/core/foreign-function-and-memory-api.html
- JEP 454 — Foreign Function and Memory API: https://openjdk.org/jeps/454
- JEP 472 — Prepare to Restrict the Use of JNI: https://openjdk.org/jeps/472
- Linux ELF documentation: https://man7.org/linux/man-pages/man5/elf.5.html
- Linux dynamic linker documentation: https://man7.org/linux/man-pages/man8/ld.so.8.html
- Docker multi-platform builds: https://docs.docker.com/build/building/multi-platform/
- Microsoft DLL search order: https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-search-order
- Apple universal binaries: https://developer.apple.com/documentation/apple-silicon/building-a-universal-macos-binary
