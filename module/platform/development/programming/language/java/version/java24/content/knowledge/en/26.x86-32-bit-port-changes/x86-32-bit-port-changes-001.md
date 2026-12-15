# JEP 479: Remove the Windows 32-bit x86 Port

> **Chapter: 32-bit Platform Changes — Java 24.** **JEP 479 — Remove the Windows 32-bit x86 Port** was implemented in **JDK 24 (03/2025)**. OpenJDK **removes the platform-specific source code and build support for Windows x86 32-bit**, after this port was **deprecated for removal in JDK 21 by JEP 449**. This is a **JDK/HotSpot platform support decision**, not a Java syntax change, not a preview feature, and **does not require / cannot be restored using `--enable-preview`**. **Windows x64 still has JDK 24+**; pure Java bytecode does not automatically become "32-bit only" or "64-bit only". As of **29/11/2026**, the appropriate deployment direction is to **use a 64-bit OS, JDK, and native libraries with compatible architectures**, prioritizing a JDK release that still receives updates such as **JDK 25 LTS**, and not retaining build methods for the removed Windows x86-32 port.

## 1. What exactly does JEP 479 remove?

A **port** in OpenJDK terminology is the **JVM/JDK implementation for a specific combination of operating system and CPU architecture**. For JEP 479:

- **OS:** Windows.
- **CPU/ABI:** x86 **32-bit**, also called *x86-32*, *IA-32*, or *i386/i586* in some toolchains.
- **Affected components:** source code, platform-specific handling branches in HotSpot, and the **JDK build process** intended to produce a Windows x86-32 build.
- **Change from JDK 24:** the OpenJDK project **no longer has an official Windows x86-32 port to build** from current source releases.
- **Not in scope for removal:** JDK for Windows **x86-64/AMD64**, Java bytecode, standard Java SE APIs, Windows 64-bit applications, and most architecture-neutral Java code.

**Do not equate upstream port removal with Windows blocking all x86 32-bit programs.** A compatible Windows 64-bit system can run Windows x86 32-bit applications through the OS compatibility mechanism. However, that **does not create a JDK 24 x86-32**, nor does it allow an x86 DLL to run inside a **64-bit JVM**.

| Question | Correct Answer |
| --- | --- |
| Can JDK 24 still build Windows x86 32-bit per OpenJDK upstream? | **No**, JEP 479 removed source/build support |
| Can JDK 24 run on Windows x64? | **Yes**, with the corresponding x64 JDK binary and a vendor-supported OS |
| Does JDK 24 automatically block Java programs that previously ran on a 32-bit JVM? | **Not necessarily**; you must check bytecode version, APIs, JNI/native dependencies, and OS |
| Is it still possible to use an already installed old 32-bit JRE? | Technically possible in a suitable environment, but **it is not JDK 24** and carries maintenance/security risks |
| Can you download a Java 24 Windows x86-32 build from every vendor? | **Do not expect it**; upstream removed the port, and a custom vendor fork, if any exists, is not evidence of official OpenJDK support |
| Is there a `-XX:...` flag or `--enable-preview` to re-enable the port? | **No**; a port is a **binary/build target**, not a runtime feature |

## 2. From deprecation to removal: exact milestones

The history of Windows x86 32-bit and Linux x86 32-bit is **not completely identical**. This is an important point when reading Java 24 and Java 25 release notes.

| Version | JEP | Scope | Status |
| --- | --- | --- | --- |
| **JDK 21 (09/2023)** | **JEP 449** | **Windows x86-32** | **Deprecated for removal**; older builds had a mechanism to accept the deprecated port |
| **JDK 24 (03/2025)** | **JEP 479** | **Windows x86-32** | **Removed** source code and build support |
| **JDK 24 (03/2025)** | **JEP 501** | **Remaining x86-32 port, primarily Linux x86-32** | **Deprecated for removal**, not yet removed in JDK 24 itself |
| **JDK 25 (09/2025)** | **JEP 503** | **Remaining Linux x86-32/optimized x86-32 port** | **Removed** source code and build support |
| **JDK 25–27** | Continuing JEP 479/503 | Optimized Windows/Linux x86-32 in OpenJDK upstream | **Does not return**; must choose a still-supported architecture/port |

**Key points to remember when reading Java 24 specifically:**

- JEP 479 = **removed the Windows x86-32 port**.
- JEP 501 = **only deprecated the remaining x86-32 port**, concerning Linux x86-32.
- JEP 503 in Java 25 = **the subsequent removal step** for the remaining 32-bit x86 port.

Therefore, the statement "**Java 24 removes all x86 32-bit ports on all OSes**" is **incorrect**. Conversely, the guidance "**Java 25 still has an official Linux x86-32 optimized HotSpot port**" is also no longer true.

### Status of the Zero port after JDK 25

After JEP 503, OpenJDK describes the **Zero port** — an execution path with **low architecture dependency and without traditional JIT compilers like C1/C2** — as the remaining option to **be able to run Java on x86 32-bit CPUs** in suitable builds.

**Do not infer from this that:**

- Vendor-supported JDK 25+/Windows x86 32-bit Zero packages are readily available.
- Zero is a **performance-equivalent replacement** for the HotSpot optimized Server VM.
- Zero suffices for every application needing JNI, JIT-dependent tooling, or low-latency throughput.
- A community-built 32-bit JDK implies an **SLA and security updates**.

**Practical priority:** migrate workloads to a **64-bit OS/JVM**; Zero is only a conditional option for special technical needs and requires self-verification of vendor, platform, and performance.

## 3. Why did OpenJDK drop the Windows 32-bit port?

JEP 449 and JEP 479 reflect the costs of maintaining a runtime with a dwindling user base:

1. **Platform-dependent HotSpot code** must be updated whenever the JIT/compiler, GC, threading, stack, calling convention, or build chain changes.
2. **Each target requires building, testing, and regression testing**, even when the code path may not be used in modern production.
3. Some new features require specialized native/JVM support. For example, during the deprecation phase, implementing **virtual threads on Windows x86-32** had to use an alternative path based on **kernel threads**, which did not deliver the expected benefits of Loom.
4. Removing rarely used code branches helps **simplify maintenance and release engineering**, avoiding prolonging complex fallbacks.
5. The **64-bit Windows OS and hardware** ecosystem has become the primary choice for new JDKs.

**It is not a goal of JEP 479** to make every Java program run faster by a specific percentage, change the class-file format, or remove Java APIs. Reducing native code and build tests makes JDK maintenance easier; **it is not an application throughput benchmark**.

## 4. Distinguishing CPU, OS, JVM, and native libraries

A sound migration decision requires identifying **four layers** rather than just looking at the word "Windows":

| Layer | 32-bit Example | 64-bit Example | Why must you know? |
| --- | --- | --- | --- |
| **CPU architecture/capability** | IA-32-only CPU | x86-64 (AMD64), ARM64 CPU | Determines the instruction set that can execute |
| **OS installation** | Windows x86 32-bit | Windows x64 or ARM64 | Determines supported process architectures |
| **Java runtime binary** | `java.exe` x86 32-bit from an old JDK | `java.exe` x64 or ARM64 from a supported JDK | Determines JVM, address space, native ABI |
| **JNI/JNA/FFM native binaries** | `native.dll` x86 32-bit | `native.dll` x64 or ARM64 | Must be compatible with the **JVM process that actually loads it** |

### Easily confused cases

- **x86-64 CPU + Windows 32-bit**: Having a 64-bit CPU **is not enough**; a 32-bit OS **cannot run a Windows x64 JDK** normally. You must upgrade the OS to a compatible 64-bit version or move to another machine.
- **Windows x64 + legacy x86 EXE app**: The OS can run a 32-bit EXE, but if the EXE wants to **load a 64-bit JVM into the same process**, that is not possible. If the EXE only **spawns `java.exe` as a separate process**, you can use an x64 JDK and communicate via IPC/network.
- **Windows x64 + x64 JDK + x86 JNI DLL**: Loading the DLL in the JVM will **fail**. You must find/build a matching 64-bit DLL.
- **Windows ARM64 + ARM64 JDK**: Requires the right ARM64 runtime and corresponding native modules/installers; do not assume every x64 binary can replace ARM64 without vendor/OS testing.
- **Java code with no native code**: Usually easier to migrate because Java bytecode is not tied to PE architecture, though it still must satisfy **JDK release compatibility, modules/APIs, and behavior changes**.

```mermaid
flowchart TD
    A["Java app currently running 32-bit?"] --> B{"Target OS supports 64-bit JVM?"}
    B -->|No| C["Upgrade OS/hardware or migrate workload"]
    B -->|Yes| D["Choose matching Windows x64/ARM64 JDK"]
    D --> E{"Has JNI/JNA/native libs or custom launcher?"}
    E -->|No| F["Run bytecode with new runtime and test"]
    E -->|Yes| G["Inventory and replace native binaries with matching ABI"]
    G --> H["Check installer/jpackage/jlink"]
    H --> F
    F --> I["CI, regression, performance, security"]
```

## 5. What is **not** removed by JEP 479

**Not removed:**

- **Java SE language**, `int`/`long` types, memory model, or JVM bytecode.
- **Ability to compile Java applications for Windows x64**, Linux x64, macOS, and other vendor-supported targets.
- Ability of some Windows 64-bit systems to run **x86 32-bit software** under OS compatibility mechanisms.
- Other **32-bit ports** simply because they share the number "32" — for instance, 32-bit ARM is a different architecture and must be checked separately.
- Systems that already have an **older Java 8/11/17/21 runtime** on disk, insofar as the physical files still exist. However, an older runtime may be past end-of-support or lack patches if it is an unmaintained release.

**Removed / no longer guaranteed:**

- Building a **Windows x86 32-bit OpenJDK 24** using the official upstream code/build system.
- Applying **JDK 21–23 Windows x86 32-bit** JDK build guides verbatim to JDK 24+.
- Hoping `--enable-deprecated-ports=yes` or `--with-target-bits=32` **recreates the removed source port**.
- Treating a **community/vendor Windows 32-bit fork**, if one exists, as the default upgrade path with the same guarantees as a 64-bit JDK.

## 6. "Write once" Java bytecode and the limits of binary compatibility

Java source such as:

```java
public final class Greeting {
    public static void main(String[] args) {
        System.out.println("Hello from Java");
    }
}
```

can be **compiled and run on multiple architectures** if a suitable Java runtime is chosen. However, distinguish between:

- **Bytecode compatibility**: class files from a newer Java version generally **do not run on an older runtime** because the `class file major version` exceeds the supported level.
- **Native binary compatibility**: DLL/EXE/JVM images are compiled for a specific **CPU architecture + OS ABI**.
- **API compatibility**: calls to APIs introduced only in a newer JDK cannot be restored via `--release` or by copying DLLs.
- **Behavior compatibility**: charsets, locales, security providers, container ergonomics, and module policies can change across JDKs.

For example, on **JDK 25**:

```sh
# Source that does not use newer APIs can still target Java 17:
javac --release 17 Greeting.java
java Greeting
```

`--release 17` controls the **language/API/class-file target** at compile time. It **does not create a Windows 32-bit JVM** and **does not turn an x86 DLL into x64**. Running Java 17 classes on a newer JDK still requires a JVM binary for the right platform.

### Why retest even if you only have pure Java?

- Some dependencies contain hidden native code inside (compression, crypto providers, database drivers, GUI).
- A newer runtime may remove APIs or change defaults.
- Deployment scripts might hardcode `Program Files (x86)`, old `jre` names, or launcher paths.
- Pointer sizes, memory footprint, and GC ergonomics of a 64-bit JVM are **not identical** to a 32-bit JVM.
- Java code that uses `sun.misc.Unsafe`/reflection on native addresses/offsets may carry incompatible assumptions.

## 7. Windows diagnostics: checking OS, JVM, paths, and DLLs

During migration, **do not check solely by device name**. A machine with a 64-bit CPU may still have a 32-bit OS installed, or `PATH` might point to an older JVM different from the one the service actually uses.

### 7.1. PowerShell on Windows

```powershell
# Running Windows edition and OS architecture:
Get-CimInstance Win32_OperatingSystem |
    Select-Object Caption, Version, OSArchitecture

# The java.exe that the shell finds via PATH:
Get-Command java | Select-Object Source

# If multiple java.exe files exist on PATH:
where.exe java

# Version and VM architecture shown in JVM output:
java --version
java -XshowSettings:properties -version

# For the exact JDK configured for the service via JAVA_HOME:
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\java.exe" -XshowSettings:properties -version
```

In the properties section, you may observe:

```text
os.name = Windows ...
os.arch = amd64
java.home = ...
java.vm.name = ... 64-Bit Server VM
```

This is an **illustrative output** for an x64 JVM, not the exact output of every JDK. On other builds, names like `x86_64`, `aarch64`, or `arm64` may appear. Always read the output of the **actual JVM binary being used**.

**Do not treat `$env:PROCESSOR_ARCHITECTURE` alone as absolute truth.** If PowerShell is a 32-bit process running under WOW64, this variable may describe the architecture of the **shell process**, not the maximum architecture of the OS/CPU or of another JVM.

### 7.2. Command Prompt

```bat
where java
java --version
java -XshowSettings:properties -version

rem If JAVA_HOME already points to the target JDK:
"%JAVA_HOME%\bin\java.exe" --version
```

These commands help detect cases where a machine has both an **old 32-bit Java** and a **new x64 JDK** installed, yet `PATH` or a service wrapper still selects the old JVM.

### 7.3. Inspecting PE/DLL files when Visual Studio Build Tools are available

In the **Developer Command Prompt**, the `dumpbin` command is available:

```bat
dumpbin /headers "%JAVA_HOME%\bin\java.exe" | findstr /I "machine"
dumpbin /headers "C:\app\native\bridge.dll" | findstr /I "machine"
```

Some common machine values:

| PE machine | Common meaning |
| --- | --- |
| `14C` or `x86` | Windows 32-bit x86 |
| `8664` or `x64` | Windows x86-64/AMD64 |
| `AA64` or `ARM64` | Windows ARM64 |

**The `dumpbin` tool is not installed with the JDK**; it belongs to Visual Studio/Build Tools. Do not require every Java pipeline to have this tool preinstalled. An equivalent trustworthy PE-inspection tool can be used.

**You must check the entire native dependency chain**: an x64 DLL can fail to load if it in turn depends on a DLL that lacks the right ABI, path, or version.

## 8. Java 24 example: reporting platform details from the running JVM

You do not need native libraries to **inspect** JVM properties. Create the file **`RuntimePlatformReport.java`**:

```java
public final class RuntimePlatformReport {
    private static void print(String label, String property) {
        String value = System.getProperty(property, "(not exposed)");
        System.out.printf("%-24s: %s%n", label, value);
    }

    public static void main(String[] args) {
        print("Java version", "java.version");
        print("Java vendor", "java.vendor");
        print("Java VM name", "java.vm.name");
        print("Java home", "java.home");
        print("OS name", "os.name");
        print("OS version", "os.version");
        print("JVM architecture", "os.arch");

        // HotSpot typically has this property; it is not part of the Java SE API contract.
        print("VM data model", "sun.arch.data.model");

        long pid = ProcessHandle.current().pid();
        System.out.println("Current PID              : " + pid);
        System.out.println("Java int bytes           : " + Integer.BYTES);
        System.out.println("Java long bytes          : " + Long.BYTES);
    }
}
```

Compile and run with **JDK 24**:

```powershell
& "$env:JAVA_HOME\bin\javac.exe" --release 24 RuntimePlatformReport.java
& "$env:JAVA_HOME\bin\java.exe" RuntimePlatformReport
```

**How to interpret the output:**

- `os.arch` usually describes the **architecture used by the JVM binary**, not proof that JNI DLLs already match that architecture.
- `sun.arch.data.model` may be `32` or `64` on some HotSpot builds, but it is an **implementation-specific property**, not guaranteed across all VMs.
- `Integer.BYTES == 4` and `Long.BYTES == 8` **on both 32-bit and 64-bit JVMs**: these are Java type sizes, **not** native pointer sizes.
- If `java.home` and the service path do not match expectations, fix the **launcher/`JAVA_HOME`/`PATH`** before investigating further.
- Do not use the Java report output as a substitute for confirming **OS architecture**, **PE machine type of JNI DLLs**, and the JDK version management setup.

### Why doesn't the code throw an error immediately upon seeing `os.arch = x86`?

A program may be running on an **older runtime** or a custom build. Printing the report is **diagnostic**, not a claim that "every running x86 JVM has already been blocked by JEP 479". This lesson only asserts that **OpenJDK 24 has no upstream Windows x86-32 port**, while legacy situations require an inventory.

## 9. The biggest challenge in 32 → 64-bit migration: JNI, JNA, FFM, and native launchers

For pure Java code, most bytecode can be independent of CPU ISA. However, when the JVM loads machine code via **JNI**, **JNA**, a native agent, a database client DLL, or another library, **the binary architecture must be compatible with the JVM process**.

### 9.1. An x86 DLL cannot be loaded into an x64 JVM

A Java program:

```java
public final class LegacyBridge {
    static {
        System.loadLibrary("legacybridge");
    }

    public static native int compute(int input);

    public static void main(String[] args) {
        System.out.println(compute(123));
    }
}
```

When run with an **x64 JDK**, the JVM will search for and load the **corresponding x64 `legacybridge.dll`**. If the library only exists as x86 32-bit, you may encounter `UnsatisfiedLinkError`, a message from the Windows loader, or an error due to missing DLL dependencies. **An architecture mismatch cannot be fixed with `--enable-preview` or by increasing the heap**.

### 9.2. Process for handling legacy DLLs

1. Find all DLLs/JNI agents being loaded, including native libraries bundled inside JARs.
2. Identify the **source/build system** and license of the DLL.
3. Produce an **x64 build** (or ARM64 if the target runtime is ARM64), using the proper tools and calling convention.
4. Check that all dependent DLLs also have **compatible architectures and runtime redistributables**.
5. If using `java.library.path` or `System.load(...)`, update to the right directory/path for the 64-bit build.
6. Test loading and calling functions via **integration tests**, not merely checking that the file exists.
7. Run **error paths**, multi-thread tests, and memory-leak tests on the target architecture.

### 9.3. Checking C/C++ types when pointer width increases

Native code that uses `jint` to store an address, or casts `void*` to `int`, can work accidentally on 32-bit and suffer **bit truncation** when moved to 64-bit.

| Element | In Java | In native code |
| --- | --- | --- |
| `int`/`jint` | **32-bit** | Remains 32-bit; not a container for pointers |
| `long`/`jlong` | **64-bit** | Can store numeric IDs, though a clear contract is still required |
| `void*`, `uintptr_t` | Not a Java primitive | ABI-dependent pointer width |
| `size_t`, `ptrdiff_t` | No direct 1:1 equivalent | Width varies with process architecture |
| C struct alignment/padding | May be hidden behind JNI/FFM | Layout must be updated to match the x64/ARM64 ABI |
| C calling convention | Not present in Java source | Depends on OS/CPU/compiler/ABI |

**Incorrect** example in C:

```c
/* Antipattern example, do not use. */
int handle = (int)native_pointer;
```

If an application needs to represent a native handle, use an **opaque handle abstraction** and a lifetime-management structure; if only FFM memory is needed, consider `MemorySegment` instead of passing raw addresses through Java. Do not assume changing every `int` to `long` suffices to fix the entire ABI — alignment, ownership, races, and data structures also matter.

### 9.4. FFM API and native access restrictions

The **Foreign Function & Memory API (JEP 454)** has been **final since JDK 22**, providing `MemorySegment`, `Arena`, and explicit layouts instead of manually managing memory via raw addresses. When replacing JNI/Unsafe, FFM can support several suitable migration paths.

However:

- FFM **does not turn a 32-bit native library into 64-bit**.
- When using **native function downcalls** or restricted operations, you must follow the **JDK native access policy** (JEP 472 in Java 24 and later releases).
- Struct layouts, endianness, alignment, calling conventions, and resource lifetimes **must still be handled correctly**.
- Do not deploy FFM code that only compiles on newer JDKs onto older Java systems without upgrading the runtime.

### 9.5. When a legacy x86 EXE must be retained

If a legacy EXE **must run as x86 32-bit** on Windows x64, while the Java side requires JDK 25 x64:

- **Do not** embed an x64 JVM into the **same x86 process**.
- Split them into **two processes**: x86 EXE ↔ x64 Java service/JVM.
- Communicate over **HTTP/gRPC, named pipes, sockets, a message queue, or suitable IPC**.
- Design authentication, timeouts, retries, message schemas, error handling, and channel security yourself.
- If the legacy application is currently running on a **Windows 32-bit OS**, you must first upgrade the OS/hardware or move the service to a Windows x64 machine.

**This is an architectural approach**, not a JVM flag. It fits when a proprietary vendor no longer provides x64 DLLs but the functionality can be isolated into a separate service.

## 10. Building OpenJDK: why options to "save the 32-bit port" are outdated instructions

In **JDK 21**, when Windows x86-32 was newly **deprecated for removal**, the build configuration tooling had a warning/error check and the **`--enable-deprecated-ports=yes`** option to continue building that port **as long as the JDK still contained the port's source code**.

Older build pages may also show:

```sh
# HISTORICAL EXAMPLE ONLY - DO NOT USE TO BUILD JDK 24 WINDOWS x86-32
bash configure --enable-deprecated-ports=yes
bash configure --with-target-bits=32
```

**On OpenJDK 24+**, JEP 479 **already removed the code and build support for Windows x86-32**. Therefore:

- `--enable-deprecated-ports=yes` **cannot restore deleted source code**.
- `--with-target-bits=32` in old build documentation **does not recreate a Windows x86-32 JDK** on branches where it was removed.
- Compiling with Microsoft Visual C++ x86 tools **cannot produce a 32-bit JVM on its own** when the platform-specific HotSpot parts do not exist.
- Backporting a port from an older branch yourself is a fork project with very high maintenance/security testing costs, **not a recommended upgrade path**.

### Distinguishing the `WIN32` macro name from architecture

In C/C++ programming on Windows, `_WIN32` can be defined **even when compiling Windows 64-bit applications**. This macro name **does not prove the output is 32-bit**.

Use compiler target info, PE headers, or an appropriate macro like `_WIN64` when you truly need to distinguish architecture. Avoid migration logic like "delete every line containing `WIN32` in native code" — many Win32 API calls are still supported on Windows x64.

## 11. `jlink` and `jpackage`: runtimes and installers must match the architecture

Java packaging tools only produce outputs matching the **compatible JDK/target modules**; they do not automatically convert a Windows x64 JDK into a Windows x86-32 runtime.

### `jlink` on Windows x64

If using an x64 JDK with `jlink`:

```powershell
# Use the exact binary in JAVA_HOME.
& "$env:JAVA_HOME\bin\jlink.exe" `
    --add-modules java.base,java.logging `
    --output .\runtime-x64

& ".\runtime-x64\bin\java.exe" --version
& ".\runtime-x64\bin\java.exe" --list-modules
```

The output is a runtime image based on the **Windows x64 JDK in use**, with the selected module graph. It **is not a Windows x86-32 image**, regardless of how the directory is named.

**Relation to JEP 493:** Java 24 includes **Linking Run-Time Images without JMODs (JEP 493)**, allowing some JDK distributions to be built in linkable runtime mode. However, JEP 493 **does not restore the Windows 32-bit port** removed by JEP 479. Whether module sources are present and which CPU ABIs are supported are **two independent matters**.

### `jpackage` on Windows x64

With a valid `app.jar` containing an entrypoint in the `dist` folder, and a runtime image already created successfully:

```powershell
& "$env:JAVA_HOME\bin\jpackage.exe" `
    --type app-image `
    --name Demo64 `
    --input .\dist `
    --main-jar app.jar `
    --runtime-image .\runtime-x64 `
    --dest .\out
```

This is a **command template**, not a build executed in this lesson. The application image/launcher depends on the architecture of the bundled runtime. If creating `--type exe` or `--type msi` installers, the corresponding Windows installer toolchain is also needed; check the JDK documentation and supported WiX version before use.

**Common pitfalls:**

- Old x86 installers hardcoding `C:\Program Files (x86)\Java\...`.
- Service wrappers or custom launchers that only know how to locate a 32-bit JVM DLL.
- JNI DLLs copied into the installer without separating x64/x86.
- Launching via `java.exe` in `PATH` instead of the packaged runtime image.
- In CI, the build succeeds, but the artifact is tested on a different JVM than the runtime actually distributed.
- `jpackage` packages the right 64-bit runtime, yet the application invokes an auxiliary native `.exe` that only supports 32-bit or has separate requirements.

**Verify the actual output** by running `bin\java.exe --version`, inspecting PE machine types, and exercising business paths that make native calls.

## 12. Migration decision scenarios

| Current Situation | Priority Handling | Limits to State Clearly |
| --- | --- | --- |
| Pure Java app, Windows x64 machine | Pick a maintained x64 JDK; test and repackage | Review API/module changes across Java versions |
| Windows x64, but service accidentally calls old 32-bit JRE | Fix `JAVA_HOME`, launcher, service config, and `PATH` | Verify the right JDK in every environment |
| Windows 32-bit OS on x64 CPU | Upgrade OS to 64-bit if hardware/licensing permit, or migrate the service | Cannot simply install an x64 JDK onto an x86 32-bit OS |
| Machine with a CPU that **only** supports 32-bit x86 | Migrate workload to a 64-bit machine or redesign the system | Upstream OpenJDK 25+ has no optimized x86-32 port; Zero is not a drop-in |
| x64 JVM, but x86 DLL/JNI | Build/download x64 DLL and dependencies | Cannot load an x86 DLL into an x64 JVM |
| Launcher app written in x86 C++ embedding the JVM | Upgrade/rebuild launcher for x64 or split Java into a separate process/service | Cannot mix two process architectures in the same address space |
| App has JAR plus platform-specific native libraries | Use artifact classifiers/packaging per OS + arch; test load paths too | Do not package x86 DLLs by mistake |
| Building JDK from source to create Windows x86-32 | Switch build target to supported x64/ARM64 | JDK 21 deprecated-port flags do not help on JDK 24+ |
| Running JDK 21 x86-32 that still works | Plan early migration to a supported target | Do not assume all JDK 21 x86-32 binaries still receive patches |
| Running Linux x86-32 | See JEP 501 (deprecated in JDK 24), JEP 503 (removed in JDK 25); prefer x86-64 | Only use Zero when an explicit build and support policy exist |

## 13. Upgrade roadmap for Windows 32-bit dependent applications

```mermaid
flowchart TD
    A["Inventory: OS + CPU + JVM + native libs + launcher"] --> B["Classify pure Java / with native"]
    B --> C["Choose supported 64-bit OS and JDK"]
    C --> D["Upgrade/rebuild DLLs, drivers, x64 launcher"]
    D --> E["javac --release, jdeps, update dependencies"]
    E --> F["jlink / jpackage for target architecture"]
    F --> G["Smoke test exact runtime artifact"]
    G --> H["Functional + concurrency + load + security tests"]
    H --> I{"Meets requirements?"}
    I -->|Yes| J["Canary rollout + provenance/SBOM + monitoring"]
    I -->|No| K["Fix bugs and re-run tests"]
    K --> D
```

### Step 1 — Complete inventory

Collect:

- OS edition/version and **OSArchitecture**.
- CPU hardware and **64-bit capability**.
- `JAVA_HOME`, `PATH`, and the exact `java.exe`/`javac.exe`/service wrapper used.
- Dependency JARs, class-file target, plugin builds, GUI/framework.
- Native DLLs, JNI, JNA, FFM, database clients, hardware vendor SDKs, Java agents.
- CI/CD environment and `jlink`/`jpackage` packaging tools.
- Network protocol or IPC between 32-bit and 64-bit components (if process separation is needed).
- JDK/vendor update policies and legacy configuration retention requirements.

**Do not conclude an app is "pure Java" just because the main source contains no C**: many JNI libraries ship inside JARs and only extract the DLL when a code path is invoked.

### Step 2 — Choose target architecture and JDK

On Windows x64, choose an **x64 JDK distribution with active support and patches**; on Windows ARM64, choose an appropriate runtime certified by the vendor for that environment. The target must match the CPU, OS, containers, and native dependencies.

**Do not keep non-LTS JDK 24 as the default production choice** just because it was the first release with JEP 479. JDK 25 LTS or subsequent vendor-updated releases carry the same removal of the Windows x86-32 port.

### Step 3 — Audit Java code and dependencies

- Compile source with the appropriate target (for example `--release 17` if Java 17 runtime compatibility is needed).
- Run `jdeps` to inspect module dependencies.
- Review changes specific to the target JDK such as encapsulation, security defaults, and removed APIs.
- Use `jdeps --jdk-internals` to find libraries depending on internal APIs.
- For Unsafe/native offsets, evaluate moving to VarHandle or FFM where appropriate.
- Audit JNI signatures and data structures with differing pointer widths.

Dependency probing example:

```powershell
& "$env:JAVA_HOME\bin\jdeps.exe" --print-module-deps .\app.jar
& "$env:JAVA_HOME\bin\jdeps.exe" --jdk-internals .\app.jar
```

`jdeps` only sees what can be analyzed **statically**; it does not find all reflection, dynamic classloading, or native dependencies loaded dynamically at runtime.

### Step 4 — Package the right runtime

- `jlink`: select a module graph sufficient for the app and a runtime image matching OS/arch.
- `jpackage`: generate an application image/installer with the right runtime and launcher.
- Verify DLLs, JDK toolchain, service wrappers, environment variables, and file paths.
- Record **vendor/patch, checksums, and module graph** to produce reproducible artifacts.

### Step 5 — Run on the target environment

Test using the **exact final artifact**, not just `java -cp app.jar` on a developer machine.

- Startup/shutdown, logging, TLS, network, and DB connections.
- GUI/printing/USB/hardware integration for desktop apps.
- JNI/JNA/FFM: library loading, function calls, exception/cleanup paths.
- Workload, memory, CPU, p95/p99 latency, and GC behavior.
- Restart/recovery, Windows service permissions, and security policies.
- Installer upgrade/rollback, native architecture, and data backward compatibility.

### Step 6 — Safe rollout and updates

- Canary or staged deployment when environments permit.
- Maintain rollback to a **supported artifact** with a clear security policy; do not turn an end-of-life 32-bit runtime into a permanent fallback.
- Monitor JDK security patches and **rebuild custom runtime images** when using `jlink`.
- Document ABI/architecture decisions to prevent regressions on future dependency upgrades.

## 14. Common errors and real causes

| Symptom | Likely Problem Class | Action |
| --- | --- | --- |
| Cannot find JDK 24 for Windows x86 32-bit | **JEP 479 removed the upstream port** | Choose 64-bit Windows/JDK; do not look for a flag to re-enable it |
| `bash configure` errors out on Windows x86-32 target | Build target removed since JDK 24 | Change target architecture; do not use `--enable-deprecated-ports=yes` |
| x64 JVM won't run on Windows x86 OS | OS cannot execute x64 programs | Upgrade OS/hardware or migrate service |
| `java --version` shows 32-bit JVM despite x64 machine | `PATH`, service wrapper, or `JAVA_HOME` still points to old runtime | Inspect paths and effective final configuration |
| `UnsatisfiedLinkError` when loading `.dll` | Wrong PE machine, missing transitive DLL, or wrong search path | Check native library architecture and dependencies |
| x86 EXE cannot embed x64 JVM | Two bitnesses cannot share the same process address space | Upgrade/rebuild launcher or split into service/IPC |
| `UnsupportedClassVersionError` | Java class file was compiled for a **newer runtime than the current JVM** | Use the matching runtime version or compile with the right `--release` |
| `NoSuchMethodError`/`NoClassDefFoundError` on JDK upgrade | API/bytecode/module/library incompatibility | Check migration guide and dependencies; do not blame JEP 479 by default |
| JNI corrupts data when moving to x64 | Native pointer truncation, layout/padding, calling convention, race | Audit C/C++ code, test with x64 compiler and native diagnostics |
| `jlink` runs, yet installer still uses old x86 JRE | Launcher or installer does not use the newly generated runtime image | Check output artifact, environment, and startup mechanism |
| Startup succeeds, but API p99 increases | GC/heap ergonomics, memory footprint, JIT, and load changed | Benchmark on identical hardware and workload; collect CPU/heap/GC |
| Windows x64 package runs on dev, fails on server | OS version, runtime DLLs, service permissions, or native dependencies | Run smoke/integration tests on the target OS |

**Do not treat `NoSuchMethodError` as proof that "the port was removed".** JEP 479 changes the **ability to build/run on an OS/CPU target**; `NoSuchMethodError` relates to **binary/API linkage** inside an already-started runtime.

### 32-bit native DLL on a 64-bit JVM: why don't flags help?

`java.library.path` only guides **where to search for libraries**; it does not convert PE machine types. `--add-opens` only concerns Java module deep-reflection permissions. `--enable-native-access` concerns restricted native access permissions. **No flag substitutes for having the proper x64 or ARM64 DLL**.

## 15. Test matrix for closing a migration project

| Test | Environment | Pass Criteria |
| --- | --- | --- |
| Confirm OS architecture | Target Windows via CIM/OS inventory | OS is capable of running a 64-bit JDK |
| Confirm CPU/ISA | Target hardware | Correct CPU architecture for chosen JDK |
| Confirm running JVM | `java --version` + `os.arch` + path | Correct vendor/version/patch and x64/ARM64 |
| Confirm PE machine | `java.exe`, launcher, JNI DLLs | Binaries loaded **in the same process** have compatible ABI |
| Compile source | `javac --release` for target version | No accidental use of APIs only in newer releases |
| Classpath/module graph | `jdeps` and runtime launch | Complete modules/dependencies, no linkage errors |
| Native library loading | Tests invoking JNI/JNA/FFM | No `UnsatisfiedLinkError`, no crashes |
| Native data contract | Passing structs, pointers/handles, buffers | No truncation/overflow, correct alignment |
| Native failure paths | I/O errors, timeouts, resource cleanup | No memory leaks or use-after-free |
| Multi-threaded access | Concurrent execution on new ABI | Proper atomicity, visibility, and lifecycle |
| Java heap & GC | Same input, heap policy | Footprint/throughput/p99 meet SLO |
| `jlink` runtime image | Run `bin\java.exe` from output | Image matches OS/arch, complete module graph |
| `jpackage` app image | Install/run exact artifact | Launcher uses the bundled runtime |
| Service startup | Windows Service/task scheduler if any | Unaffected by PATH/permissions |
| Windows x64 + legacy x86 EXE | If keeping a separate 32-bit component | IPC communication works, no in-process x64 JVM load |
| CI/CD release | Windows x64 runner, package checksum/SBOM | Reproducible artifact with provenance |
| Other OS/arch (if supported) | Windows ARM64 or Linux x64 | Built/tested with separate vendor/runtime |
| Security update | From patched JDK | Rebuild and smoke/load tests pass |

**Do not run only a pure Java unit test and declare success if the application contains native code.** ABI bugs often surface only on real hardware/OS or along rarely triggered code paths.

### Metrics to keep as a baseline

- JVM version/vendor/patch, OS version, and process architecture.
- Startup time and service recovery time.
- Peak RSS, Java heap committed/used, and native memory footprint.
- CPU, throughput, and p95/p99 latency under representative workload.
- GC pauses and allocation stalls (if any).
- Count of native library load failures or Windows loader errors.
- Size of runtime image, installer, and native dependencies.

**Do not assume a 64-bit JVM is faster than 32-bit on every workload**: 64-bit has a larger address space and may use different ISA/registers, but pointer width, compressed references, and GC/JIT ergonomics also have an impact. Each system must be benchmarked.

## 16. Distinguishing Java 24 changes with easily confused names

| Feature/JEP | Subject | How does it relate to JEP 479? |
| --- | --- | --- |
| **JEP 479 — Remove Windows 32-bit x86 Port** | **Build/source/HotSpot port** for Windows x86-32 | Main topic, removed since JDK 24 |
| **JEP 501 — Deprecate 32-bit x86 Port** | Remaining 32-bit x86 port (Linux) | **Only deprecated** in JDK 24; Linux port not yet removed in this release |
| **JEP 503 — Remove 32-bit x86 Port** | Linux x86-32 optimized port | **Removed in JDK 25** |
| **JEP 493 — Link Runtime Images without JMODs** | Changes how `jlink` obtains JDK modules from the runtime image | **Does not recreate** the Windows x86-32 target |
| **JEP 484 — Class-File API** | Reading/generating/transforming class files | Final in Java 24; bytecode is not native DLLs |
| **JEP 491 — Synchronize Virtual Threads without Pinning** | Virtual thread scheduler/carrier in the JVM | Separate JVM improvement; Windows x86-32 used to burden Loom implementation |
| **JEP 475 — Late Barrier Expansion for G1** | C2 JIT/compiler and GC barriers | Cannot be used to "rescue" a removed x86-32 port |
| **JEP 454 — FFM API (JDK 22)** | Standard Java API for native memory/function access | Useful when migrating native/Unsafe code; **does not convert 32 → 64-bit DLLs** |

**Takeaway for the Java 24 module:** distinguish between a **final API** (e.g., Class-File API), a **JDK/runtime-dependent feature** (e.g., AOT), a **HotSpot change** (G1/Loom), and a **port removed from source/build** (JEP 479). Not every Java change has a flag to toggle or can be fixed by a `javac` command.

## 17. Common misconceptions

| Claim | Accurate Conclusion |
| --- | --- |
| "Java 24 no longer runs on Windows." | **False**: **64-bit** Windows remains a primary target |
| "Java 24 removes all 32-bit `int` types." | **False**: `int` in Java remains a 32-bit type |
| "JEP 479 removes Linux x86-32 at the same time in JDK 24." | **False**: JEP 501 only deprecates it; JEP 503 removes it in JDK 25 |
| "A Java JAR always runs everywhere without testing." | **False**: Java version, APIs, JNI, and target runtime still matter |
| "With a 64-bit CPU, you can install an x64 JDK on Windows 32-bit." | **False**: the OS must be capable of running 64-bit processes |
| "Windows x64 has WOW64, so there is a JDK 24 x86-32." | **False**: OS emulation does not restore a removed JDK port |
| "An x86 DLL can be loaded into an x64 JVM via `java.library.path`." | **False**: PE machine/ABI must match |
| "`javac --release 17` creates a Windows x86 32-bit Java binary." | **False**: it only adjusts the class-file/API target |
| "`--enable-deprecated-ports=yes` fixes JDK 24 configure." | **False**: that was only an old workaround while the source port still existed |
| "`--with-target-bits=32` suffices to build a new Windows 32-bit JDK yourself." | **False** for upstream JDK 24+ |
| "Zero is an equivalent optimized HotSpot x86-32." | **False**: Zero has different characteristics and is not a production drop-in |
| "The `_WIN32` macro name means the binary is only 32-bit." | **False**: the macro can be defined in Windows x64 builds |
| "Pure Java applications are completely unaffected when upgrading JDKs." | **Not always true**: API/version/dependencies must still be checked |
| "Swapping the JDK is enough; no need to update the service wrapper." | **False** if the launcher/DLL/installer still relies on 32-bit |
| "JEP 479 is a preview feature requiring `--enable-preview`." | **False**: it is the removal of a platform port |

## 18. Review questions

**Question 1: What did JEP 479 remove in JDK 24?**

It **removed OpenJDK source code and build support for Windows 32-bit x86**. It did not remove the Java language or the Windows x64 JDK.

**Question 2: Since when was Windows x86 32-bit deprecated?**

Since **JDK 21 via JEP 449**; then removed in JDK 24 via **JEP 479**.

**Question 3: Did JEP 479 immediately remove Linux x86 32-bit in JDK 24?**

No. **JEP 501 deprecated it in JDK 24**, and then **JEP 503 removed it in JDK 25**.

**Question 4: Why can a Java JAR that previously ran on Windows 32-bit run again on JDK 25 Windows x64?**

Because Java bytecode is architecture-independent, **provided** the version/APIs/dependencies are compatible. Native components must be migrated to x64 and the OS must be able to run an x64 JVM.

**Question 5: Can an x86 DLL still be used inside an x64 JVM?**

It cannot be **loaded directly in the same process**. You must have a corresponding x64/ARM64 DLL or isolate the functionality into a separate process over IPC.

**Question 6: Does `--enable-deprecated-ports=yes` restore the Windows x86 32-bit port in JDK 24?**

No. That flag was meaningful when **the port was only deprecated**; **JEP 479 deleted the implementation**.

**Question 7: How does `javac --release 17` relate to x86/x64?**

Not directly. It controls the **Java language/API/class-file target**; it does not turn the JDK/JNI into 32-bit.

**Question 8: What should be used to confirm JVM architecture?**

Inspect `java --version`, `java -XshowSettings:properties -version`, `os.arch`, the actual JVM path, and check the PE machine type of native binaries when needed.

## 19. Decision checklist before moving to production

- [ ] Confirm JEP 479 **removed Windows x86-32 in JDK 24**; do not call it a preview feature.
- [ ] Distinguish JEP 449 (deprecated Windows in JDK 21), JEP 501 (deprecated Linux in JDK 24), and JEP 503 (removed Linux in JDK 25).
- [ ] Do not rely on old build flags like `--enable-deprecated-ports=yes` to produce a Windows x86-32 JDK 24+.
- [ ] Confirm CPU, Windows OS, **and JVM process** are all compatible with the 64-bit target.
- [ ] Check `JAVA_HOME`, `PATH`, service wrapper, and runtime bundled in the installer.
- [ ] Know every native library, Java agent, driver SDK, and the architecture of each DLL.
- [ ] Ensure all DLLs loaded into the x64 JVM have a **compatible ABI**, including transitive dependencies.
- [ ] Audit pointer width, `size_t`, struct layout, and calling conventions in JNI/C++.
- [ ] If an x86 EXE must remain, confirm process separation/IPC is feasible instead of embedding an x64 JVM.
- [ ] Check Java version/class-file target and API dependencies with `javac --release`/`jdeps` where appropriate.
- [ ] Build the runtime image/installer with `jlink`/`jpackage` from the right JDK and target architecture.
- [ ] Run smoke tests **on the actual artifact**, including native code paths.
- [ ] Collect throughput, p99, heap, and memory footprint metrics to compare 32→64-bit.
- [ ] Do not treat the Zero port as a performance-equivalent replacement for an optimized JVM on 32-bit x86.
- [ ] Use a JDK/vendor **still receiving security patches** and store checksums/provenance.
- [ ] Have a staged deployment, rollback, and re-test plan after JDK updates.

**Conclusion:** **JEP 479 removes a specific target platform from OpenJDK 24: Windows x86 32-bit**; it does not remove Java bytecode or Windows 64-bit. The appropriate upgrade path today is to **choose a supported 64-bit Windows/JDK, audit native dependencies, test on the right architecture, and repackage artifacts**. Do not try to use flags from the JDK 21 build process or keep an unpatched 32-bit JVM to avoid migrating.

## Official references

- [JEP 479 — Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479) — scope of source/build removal in JDK 24.
- [JEP 449 — Deprecate the Windows 32-bit x86 Port for Removal](https://openjdk.org/jeps/449) — deprecation status since JDK 21, historical build constraints.
- [JEP 501 — Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501) — Linux 32-bit x86 port deprecated in JDK 24.
- [JEP 503 — Remove the 32-bit x86 Port](https://openjdk.org/jeps/503) — step removing the remaining 32-bit x86 port in JDK 25.
- [Oracle — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24) — explains JEP 479 and 501 in the same Java 24 release.
- [Oracle — Java 24 Release Announcement](https://www.oracle.com/news/announcement/oracle-releases-java-24-2025-03-18/) — list of JEPs related to build/source changes.
- [Oracle Java 24 — Windows Installation](https://docs.oracle.com/en/java/javase/24/install/installation-jdk-microsoft-windows-platforms.html) — JDK installation guide for Windows 64-bit, e.g., x64 installer.
- [Red Hat — Release Notes for Eclipse Temurin 25](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features) — confirms both Windows and Linux x86-32 source/build ports removed, Zero port status.
- [OpenJDK — JEP 479 Implementation Changeset](https://git.openjdk.org/jdk/commit/79345bbbae2564f9f523859d1227a1784293b20f) — code changes integrated to remove the Windows x86-32 port.
- [OpenJDK JDK 24u — Build Instructions](https://github.com/openjdk/jdk24u/blob/master/doc/building.md) — build guide with some legacy 32-bit content; must be read according to current JEP status.
- [Oracle — Frequently Asked Questions About the Java HotSpot VM](https://www.oracle.com/java/technologies/hotspotfaq.html) — cannot load 32-bit native code in a 64-bit VM; some questions are historical.
- [Oracle Java 24 — Preparing for Migration](https://docs.oracle.com/en/java/javase/24/migrate/preparing-migration.html) — upgrading dependencies, running apps, `jdeps`, and testing.
- [Oracle Java 24 — jdeps Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html) — analyzing module references and internal APIs.
- [Oracle Java 24 — jlink Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html) — building custom runtime images.
- [Oracle Java 24 — jpackage Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jpackage.html) — packaging applications with launcher/runtime.
- [JEP 493 — Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493) — another JDK build capability; does not restore the x86-32 port.
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454) — standard API helping replace unsafe native memory operations.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — reference for JDK lines still receiving updates and support.
