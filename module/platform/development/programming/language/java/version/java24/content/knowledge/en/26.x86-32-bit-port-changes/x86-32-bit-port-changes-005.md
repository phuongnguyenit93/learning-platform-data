# Planning Migration to x64 or an Architecture Supported by Your JDK Distribution

> **Chapter:** 32-bit Platform Changes  
> **Module:** `JAVA_VERSION_JAVA24` — explore valuable Java 24 changes when developing on modern JDKs, distinguishing standard capabilities from version, runtime, operating system, and architecture limitations to plan testing/upgrades.  
> **Updated:** 29/11/2026. **JDK 24** introduced [JEP 479](https://openjdk.org/jeps/479), **removing the Windows x86 32-bit port**, and [JEP 501](https://openjdk.org/jeps/501), **deprecating the remaining x86 32-bit port (Linux) for removal**. These are historical milestones: **JDK 25 implemented [JEP 503](https://openjdk.org/jeps/503), completely removing the HotSpot x86 32-bit port and its corresponding build support**. By JDK 27, new deployment plans should not rely on the lost 32-bit HotSpot port; migrate to **x64 (x86-64/AMD64)**, **AArch64/ARM64**, or an architecture **actually certified by the JDK vendor for the target OS**. This is a distribution/deployment requirement, not a Java syntax change or a preview feature.

## 1. Goal: upgrade both the application and the JVM execution platform

A Java program can carry relatively CPU-independent bytecode, yet the **Java Virtual Machine is a native program**. To run a current Java release, you must have a JVM build matching the **CPU instruction set, bitness, operating system, ABI, and runtime dependencies**. If you remain on an x86 32-bit machine/OS/JVM, simply changing `java -version` or `javac --release 27` will **not create an x64 environment**.

Practical scenario: a legacy system uses Windows 32-bit or Linux `i386/i686`, running a Java application alongside JNI libraries and a helper executable. The team wants to upgrade to JDK 25 LTS or JDK 27 to adopt current improvements. A sound plan must answer:

1. Does the current CPU **support x86-64**, or only x86 32-bit?
2. Is the running OS **64-bit** or **32-bit**? Does it have vendor support coverage?
3. Does the intended JDK distribution offer **builds for that exact OS/CPU combination** within the required support lifecycle?
4. Will pure Java code run after the JDK upgrade, and does it use any removed APIs/flags?
5. Which **DLLs/.so/.dylibs, JNI, JNA, FFM, drivers, or native agents** are 32-bit only?
6. Do the build, test, and CI/CD pipelines produce the right **per-architecture artifacts/runtime images**?
7. How will databases, file/data formats, message protocols, and remaining 32-bit clients interact?
8. What are the test criteria, canary plan, rollback plan, and support cutoff date for x86 32-bit machines?

This is a **verified platform migration plan**, not just recompiling the application. The claim "Java bytecode is portable" holds within its proper scope, yet **is insufficient** for systems with native code or bundled runtimes.

### 1.1. Distinguishing CPU, OS, process, and bytecode

| Concept | Example | Do not confuse with |
|---|---|---|
| **CPU architecture** | x86 32-bit, x86-64/AMD64, AArch64/ARM64 | Java version number. |
| **OS bitness / userspace** | Windows x64, Linux x86_64, Linux i686 | CPU alone supporting 64-bit. |
| **JVM binary architecture** | `java` executable in ELF64/PE64/ARM64 format | `.jar` file. |
| **Java bytecode version** | Class file version 65 (Java 21), 68 (Java 24), 69 (Java 25), 71 (Java 27) | x86/ARM machine instructions. |
| **Native dependency ABI** | x86 `foo.dll`, ELF64 x86-64 `libfoo.so`, AArch64 `libfoo.so` | Java package/module name. |
| **JDK distribution support** | Oracle, Temurin, Red Hat, Azul, other vendors | "Upstream OpenJDK used to build it" or CPU "can run it". |

**Note:** class file major versions are listed to aid verification; a class built for Java 24 does not become an "x64" class. Meanwhile, a JNI library is specific **machine code**; an x86 32-bit `.so` file cannot be loaded directly into an x64 JVM.

## 2. Exact timeline: JEP 449 → 479/501 → 503

| JDK Release | OpenJDK Milestone | Practical Consequence |
|---|---|---|
| **JDK 21** | [JEP 449](https://openjdk.org/jeps/449): marked the **Windows 32-bit x86** port for removal. | Must plan to leave the Windows x86 32-bit port; a vendor keeping old builds **does not** guarantee support in new feature releases. |
| **JDK 24** | [JEP 479](https://openjdk.org/jeps/479): **removed source/build support for the Windows 32-bit x86 port**. | Stop relying on the HotSpot Windows x86 32-bit port in upstream JDK 24. |
| **JDK 24** | [JEP 501](https://openjdk.org/jeps/501): **deprecated the remaining x86 32-bit port**, primarily Linux, for removal. | Remaining builds/work tied to Linux x86 32-bit in JDK 24 have a clear expiration; do not use as a long-term platform. |
| **JDK 25** | [JEP 503](https://openjdk.org/jeps/503): **completely removed source and build support for HotSpot's x86 32-bit port**. | **Already removed**, no longer a forecast of "will be dropped". JDK 25 has no upstream HotSpot port for Linux/Windows x86 32-bit. |
| **JDK 26–27** | Inherits post-JEP 503 status. | Choose a JDK binary on an **actually supported** architecture, typically x64 or AArch64 depending on OS/vendor. |

Sources confirming actual removal milestones: [Inside.java, JDK 25 Removed Features](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/), [Red Hat: OpenJDK/Temurin 25 deprecated and unsupported capabilities](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features), and [JEP 503](https://openjdk.org/jeps/503) itself.

**Two easy mistakes to write:**

- "Java 24 already removed all x86 32-bit platforms" — **incorrect**: JEP 479 removed **Windows 32-bit x86**; JEP 501 was a **deprecation** for the remainder. The milestone removing all **HotSpot x86 32-bit** ports is **JDK 25/JEP 503**.
- "Even in JDK 27, HotSpot 32-bit can still be re-enabled with a flag" — **incorrect** for upstream OpenJDK. Source/build support was removed. Any custom vendor JVM build, if one exists, must be separately verified for provenance, patches, licensing, and support.

### 2.1. "The Zero port still exists" is not a default production strategy

After JEP 503, OpenJDK still has the **Zero interpreter port**, which is architecture-independent by design; this is a possible path to run Java on **32-bit-only** x86 CPUs using a **build genuinely supplied/supported by a vendor**.

However, Zero **does not mean** "32-bit HotSpot is still maintained": Zero is an **interpreted** JVM and does not bring the same x86-optimized JIT infrastructure as the old HotSpot port. Assumptions regarding performance, native interop, GC, JVMTI/agents, and binary availability must be checked against the **specific build**. Oracle JDK 27 certifies **only 64-bit JVMs** on its listed OS/CPU combinations; do not infer from the name "OpenJDK" that 32-bit Zero is readily available as a commercial package.

Therefore:

1. **Prioritize moving hardware/OS/JVM to certified 64-bit**.
2. If **hardware cannot be changed**, isolate the workload and consider having the 32-bit device communicate with a remote 64-bit Java service.
3. Evaluate Zero or a vendor fork only as a **special exception under a support contract**, with performance testing and a dedicated lifecycle.
4. If an older JVM must be kept, use a **release still receiving vendor security support** and set a replacement deadline; do not assume Java 24 is a long-term LTS for x86 32-bit.

## 3. Choosing the target architecture: x64, ARM64, or exception cases

There is no blanket answer that "x64 is always better than ARM64". Choose based on existing hardware, OS/JDK vendor support, JNI libraries, performance, operational cost, and maintenance horizon.

| Target Option | When Reasonable | Risks to Check |
|---|---|---|
| **x64 / x86-64 / AMD64** | Windows/Linux servers already have x86-64-capable CPUs; native dependencies have x64 builds; minimizes ISA change. | Must run a **64-bit OS**; old x86 DLLs/.so files must be replaced with x64; check API/ABI and CPU instructions. |
| **AArch64 / ARM64** | Linux ARM64 infrastructure or Apple Silicon macOS supported by the JDK vendor; standardizing on an ARM fleet. | JNI/FFM/native libraries, drivers, compiler toolchains, endianness/layout assumptions, performance under the new ISA. |
| **Remaining on x86 32-bit with Zero/vendor fork** | Fixed hardware where CPU/OS cannot upgrade; a supported/vetted runtime build exists. | No upstream HotSpot x86 32-bit port since JDK 25; requires strict evaluation of speed, security patches, licensing, and tool compatibility. |
| **Separating legacy device from Java service** | Cannot replace the device, yet network/IPC connectivity to a 64-bit server is available. | Protocol, latency, offline behavior, channel security, retries/idempotency, and operational ownership of two components. |

**Recommended policy:** for new backend systems, prioritize **JDK 25 LTS** on x64/ARM64 when a long vendor support lifecycle is needed; **JDK 27** is the latest feature release as of 11/2026 if the project needs newer features and has a fast update cadence. A JDK feature release ≠ support certification for every OS/CPU; verify the specific **release, patch, and architecture**.

### 3.1. Verify vendor support instead of guessing from CPU names

According to [Oracle JDK 27 Certified System Configurations](https://www.oracle.com/java/technologies/javase/products-doc-jdk27certconfig.html), Oracle certifies **64-bit JVMs only**. Clear examples on the list include Windows **x64**, Linux **x64/AArch64** on specific OS distributions, and macOS **AArch64** on listed versions.

**Do not infer** that every Windows ARM64 machine, every 32-bit ARM Linux OS, or every Intel macOS version is certified by **Oracle JDK 27**. Other vendors may have different matrices; verify every tuple:

```text
JDK vendor + JDK feature/update + OS name/version
         + CPU ISA + bitness + build/package
         + support lifecycle + licensing/security updates
```

For instance, a vendor might publish a custom runtime for a platform absent from Oracle's table. That **does not bring back upstream JDK 25 HotSpot x86 32-bit**; treat it as a separate product requiring proof of vendor support and a security patching plan.

## 4. Current-state inventory: hardware, OS, and Java processes

From migration experience, the three most commonly confused layers are **64-bit CPU with 32-bit OS**, **64-bit OS with 32-bit Java process**, and **x64 Java process with an x86 JNI library**. Do not rely solely on a "64-bit" label on the machine.

### 4.1. Linux inspection

```bash
# Kernel/CPU architecture reported by the OS.
uname -m

# Bit width of long integers in the userland where getconf runs (typically 32 or 64).
getconf LONG_BIT

# Operating system and release.
cat /etc/os-release

# Check resolved Java and runtime version.
command -v java
java -version
java -XshowSettings:properties -version 2>&1 |
  grep -E 'os.arch|java.vm.name|java.home|sun.arch.data.model'

# Identify ELF format of the actual Java executable, following symbolic links.
file -L "$(command -v java)"
```

**How to read the results:**

- `uname -m = x86_64` usually indicates the kernel/CPU is running in x64 mode, **not automatically guaranteeing all Java processes are 64-bit**.
- `getconf LONG_BIT = 32` reports the width of the **userland running the command**, not proving the CPU cannot run a 64-bit OS.
- `file -L ...java` shows ELF32/ELF64 for the **resolved executable**. If `java` is only a shell launcher/wrapper, inspect the real executable inside `java.home/bin`.
- `os.arch` and `sun.arch.data.model` are helpful when diagnosing **HotSpot**; property names/aliases can vary by vendor. `sun.arch.data.model` **is not part of the committed Java SE API**. Do not base production readiness on a single string.

On Debian/Ubuntu, you can add:

```bash
dpkg --print-architecture
```

Common results: `i386`, `amd64`, or `arm64`; this is the package/userland architecture rather than a Java vendor's promise to support that OS release.

### 4.2. Windows PowerShell inspection

```powershell
# OS of the machine hosting the current shell.
Get-CimInstance Win32_OperatingSystem | Select-Object OSArchitecture

# Whether the PowerShell process and OS match bitness.
[Environment]::Is64BitOperatingSystem
[Environment]::Is64BitProcess

# Java on PATH; use the exact JVM that the deployment launcher invokes.
Get-Command java | Select-Object Source
java -version
java -XshowSettings:properties -version 2>&1 |
  Select-String 'os.arch|java.vm.name|java.home|sun.arch.data.model'
```

**Attention:** `[Environment]::Is64BitProcess` here checks **PowerShell**, **not the Java process**. A 32-bit PowerShell can run on 64-bit Windows, and conversely the Java executable resolved from PATH might differ from `JAVA_HOME`. Combine OS metadata, Java paths, JVM info, and **native binary architecture**.

### 4.3. Checking the exact JVM in containers/production

Do not draw conclusions from `java -version` on a laptop when the application runs inside a container or service manager:

```bash
# Run on a host/container with JDK tools and sufficient attach permissions.
jcmd -l
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
```

Replace `12345` with the **actual PID**. If the image only has a JRE/custom runtime without `jcmd`, obtain version/architecture from startup logs, image digests, and deployment metadata; do not casually enable attach in production. `VM.command_line` may contain credentials; **redact** before sharing.

## 5. Standard Java example to verify runtime architecture

A check **without using `sun.misc.Unsafe` or HotSpot internals** reads JVM/OS info and the width of the **native address layout** via the standard FFM API (available since JDK 22). Native address width **reflects the process/ABI** of that runtime, not standalone CPU bitness.

File `PlatformAudit.java`:

```java
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

public final class PlatformAudit {
    public static void main(String[] args) {
        Runtime.Version version = Runtime.version();
        String architecture = System.getProperty("os.arch");
        String osName = System.getProperty("os.name");
        String osVersion = System.getProperty("os.version");

        long addressBytes = ValueLayout.ADDRESS.byteSize();
        long addressBits = Math.multiplyExact(addressBytes, 8L);

        System.out.println("JDK version: " + version);
        System.out.println("VM: " + System.getProperty("java.vm.name"));
        System.out.println("OS: " + osName + " " + osVersion);
        System.out.println("os.arch: " + architecture);
        System.out.println("Native address width: " + addressBits + " bits");
        System.out.println("Native byte order: " + ByteOrder.nativeOrder());
        System.out.println("java.home: " + System.getProperty("java.home"));

        if (addressBits != 64) {
            throw new IllegalStateException(
                    "This runtime does not have a 64-bit native address width");
        }
    }
}
```

Compile/run with JDK 24 or newer:

```bash
javac --release 24 PlatformAudit.java
java PlatformAudit
```

Example output **on a 64-bit HotSpot Linux x64**:

```text
JDK version: 27.0.1
VM: OpenJDK 64-Bit Server VM
OS: Linux 6.x
os.arch: amd64
Native address width: 64 bits
Native byte order: LITTLE_ENDIAN
java.home: /opt/jdk-27
```

**Do not snapshot-test the literal example output**: `os.arch`, `java.vm.name`, versions, and paths vary by vendor/OS. `ValueLayout.ADDRESS.byteSize()` is an **FFM-semantic** way to observe the native address size of the ABI where the JVM runs, yet it **does not** replace the certified platforms matrix or prove JNI dependencies have compatible builds.

If software requirements demand **running only on 64-bit**, the check at the end of the example helps **fail fast** on an unsuitable process. If the project must temporarily support 32-bit machines, convert the check into a **diagnostic warning** or deliberate feature-gating rather than blocking startup ahead of the migration deadline.

## 6. Java bytecode is portable, but JVMs and native binaries are not

### 6.1. What usually needs no change in pure Java code

Code using only Java SE APIs, without direct native memory/address access, can usually be **compiled once** with an appropriate bytecode target and run across compatible JDKs on x64 and AArch64:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

public final class PureJavaExample {
    public static void main(String[] args) throws Exception {
        byte[] data = "hello".getBytes(StandardCharsets.UTF_8);
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(data);
        System.out.println(java.util.HexFormat.of().formatHex(digest));
    }
}
```

```bash
# Target JDK compatible with this API/source level.
javac --release 24 PureJavaExample.java
java PureJavaExample
```

This code does not reference CPU instructions directly. **Still**, other prerequisites must hold: a **JDK 24+** runtime (to understand the class-file target), providers/locales/fonts/filesystem paths, dependency versions, and application behavior. You can choose `--release 25`/`27` if using APIs/features from newer releases, though it will no longer run on the corresponding older runtimes.

### 6.2. What requires per-architecture artifacts

```text
app.jar  (Java bytecode, largely CPU-independent)
   │
   ├── Linux x64 JVM ─────── libfoo.so  [ELF64, x86-64]
   │
   ├── Linux ARM64 JVM ───── libfoo.so  [ELF64, AArch64]
   │
   └── Windows x64 JVM ───── foo.dll    [PE64, AMD64]

                  CANNOT load directly:
             foo.dll [PE32, x86] into Windows x64 JVM
             libfoo.so [ELF32, i386] into Linux x64 JVM
```

The Java interface `System.loadLibrary("foo")` looks identical on both architectures, yet the **native loader** must locate the right binary for **OS, CPU ISA, bitness, and ABI**. This applies to JNI, JNA/JNR, FFM native libraries, JVM agents, and helper executables.

### 6.3. Do not use host architecture to select the wrong library

A 64-bit OS can run a **32-bit process** in some compatibility setups; native libraries loaded by that process must still be **32-bit**. A 64-bit JVM **cannot load a 32-bit DLL/SO** merely because the OS provides WoW64 or multilib.

The solution is to **supply a 64-bit native build**, swap the library, or place the 32-bit component in a **separate process** over a well-defined IPC/network protocol. No `-d64` JVM flag turns an x86 DLL into an x64 DLL; some older launchers accepted `-d64`, yet it cannot salvage a removed port.

## 7. Inventory native dependencies before switching JVMs

Do not overlook native components simply because the app is mostly Java. Some native libraries load only inside rarely used features or on specific platforms.

| Dependency Group | Example | Risk when moving x86 32-bit → x64/ARM64 |
|---|---|---|
| **JNI shared libraries** | `System.loadLibrary`, `System.load` | x86 32-bit files are incompatible with 64-bit processes. |
| **JNA / JNR** | Direct DLL/SO bridging | Native access, signatures, word size/struct packing may differ. |
| **FFM downcalls** | `Linker.downcallHandle`, `SymbolLookup.libraryLookup` | Different ABI; sizes/alignments/calling conventions change; restricted native access applies. |
| **APM / JVMTI agent** | `-agentpath`, native profiler | Needs an agent binary compatible with JDK/OS/CPU. |
| **Database native driver** | Vendor ODBC, embedded database engine | Must have a 64-bit driver/embedded engine for the exact OS. |
| **Cryptographic provider/HSM** | PKCS#11 shared libraries | Load native module of matching bitness and architecture, with proper driver/vendor certification. |
| **Media/ML/accelerator** | Codecs, GPU/TPU runtimes, BLAS | Availability/drivers/toolchains may support only one ISA. |
| **System tooling** | Executables invoked via `ProcessBuilder` | OS/CPU-specific binaries; exit codes, paths, permissions differ. |
| **Desktop applications** | JavaFX, embedded browser, printer drivers | Native runtime/renderer, OS UI support, and installer architecture differ. |

### 7.1. Linux inspection commands

```bash
# Classify native libraries; run only on artifacts you trust/are authorized to inspect.
file -L libfoo.so
readelf -h libfoo.so | grep -E 'Class:|Machine:'

# Example output for a matching build:
#   Class:   ELF64
#   Machine: Advanced Micro Devices X86-64

# Inspect native artifacts inside an app bundle, if legitimately extracted.
find native-libs -type f \( -name '*.so' -o -name '*.so.*' \) \
  -exec file {} \;
```

`readelf -h` reports ELF32/ELF64 and machine type; it **does not** prove complete dependencies, symbol ABI, or loadability. If `ldd` is needed, run it only on **trusted binaries** under proper inspection policies: in some cases this tool risks executing binary logic; prefer static inspection on untrusted artifacts.

### 7.2. Windows DLL inspection

When **Visual Studio Developer Command Prompt** or an approved PE inspection tool is available, you can run:

```powershell
# Requires dumpbin.exe from MSVC Build Tools/Visual Studio.
dumpbin /headers .\native\foo.dll |
  Select-String -Pattern "machine"
```

The PE machine type distinguishes **x86/Intel 386** from **x64/AMD64**. If the tool is not installed, use vendor metadata/authorized tooling; **do not execute arbitrary DLLs** just to check bitness. Also inspect transitive native dependencies of the DLL, the corresponding C/C++ compiler runtime, and drivers.

### 7.3. What must be checked at the Java-to-native boundary?

1. **Pointer width**: 32-bit addresses/handles do not fit in `int` fields when moving to 64-bit. Use standard FFM and JNI representations.
2. **C types**: C `long` can differ in width between Windows x64 (LLP64) and Linux x64 (LP64); **Java `long` is always 64-bit**, not C `long`.
3. **Struct alignment/padding**: field sizes and offsets can change; do not carry over `sizeof(struct)` from x86 32-bit.
4. **Calling convention/ABI**: x64/AArch64 have different register/stack rules, especially for function pointers/callbacks.
5. **Byte order**: most common x64 and AArch64 targets are little-endian, yet **do not implicitly hardcode assumptions** when designing storage formats/protocols.
6. **Memory access permissions**: JDK 24+ enforces [JEP 472](https://openjdk.org/jeps/472), where restricted JNI/FFM operations may need `--enable-native-access=<module>`; **this permission does not fix ELF/DLL architecture mismatches**.
7. **Unsafe memory access**: JDK 24+ [JEP 498](https://openjdk.org/jeps/498) warns on `sun.misc.Unsafe` methods deprecated for removal; migrate to FFM/VarHandle without hard-coded x86 32-bit layouts.

## 8. Native memory layout and serialization: where silent bugs happen

### 8.1. Java types are fixed; C pointers are not

| Data | Java language | Native ABI to consider |
|---|---|---|
| `byte` | 8-bit signed | C `char` signedness is implementation-defined. |
| `short` | 16-bit | C `short` is usually 16-bit on target platforms; verify ABI. |
| `int` | 32-bit | C `int` is usually 32-bit on common ABIs; do not assert across all ABIs. |
| `long` | 64-bit | C `long` is 32-bit on Windows x64 (LLP64), 64-bit on Linux x64 (LP64). |
| `boolean` | True/false semantics, array layout JVM-managed | Native `bool`/`jboolean` is not automatically compatible with Java object binary layout. |
| **Pointer/address** | No Java primitive safely holds arbitrary addresses | Typically 4 B on x86 32-bit, 8 B on x64/ARM64; use FFM `ValueLayout.ADDRESS`. |
| **Object header** | No guaranteed object layout in JLS | Do not use raw object offsets. JDK 27 HotSpot even enables **Compact Object Headers** by default, making hard-coding worse. |

### 8.2. FFM example describing a native struct containing an address

When representing a C struct containing a pointer and an integer, **use a layout whose padding/alignment is verified against the ABI**; do not assume two fields always sit adjacently at x86 32-bit offsets.

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;

public final class PointerLayoutAudit {
    public static void main(String[] args) {
        long pointerBytes = ValueLayout.ADDRESS.byteSize();
        long pointerAlign = ValueLayout.ADDRESS.byteAlignment();

        System.out.println("Address bytes: " + pointerBytes);
        System.out.println("Address alignment: " + pointerAlign);
        System.out.println("C int layout bytes: "
                + ValueLayout.JAVA_INT.byteSize());

        // Do not assume C field offsets or struct size here.
        // The ABI may require padding between fields or at the end of the struct.
        MemoryLayout fields = MemoryLayout.structLayout(
                ValueLayout.ADDRESS.withName("next"),
                ValueLayout.JAVA_INT.withName("flags"));
        System.out.println("Illustrative layout bytes: "
                + fields.byteSize());
    }
}
```

**Warning:** `ValueLayout.JAVA_INT` is a Java 32-bit int layout, not the name/size of every C int type, and `MemoryLayout.structLayout` **does not automatically insert all padding required by the native ABI**. This snippet is an observation only, **not a promise that this layout can be passed straight to a C library**. For real native structs, consult the C headers and ABI spec, add explicit padding/alignments, and run platform-specific native integration tests.

### 8.3. Persistence and wire protocols must not depend on bitness

When changing JVM architecture, stored data needs a **stable format**:

- Encode integers with bit widths and byte order **defined by the protocol**, never `sizeof(long)` or raw pointer dumps.
- Never write native addresses or Java object offsets to databases/cross-process messages and reuse them across restarts.
- When using memory-mapped files, verify structure version, alignment, byte order, and transaction recovery.
- Serialized Java objects are not a general solution for long-term interoperable data formats; class versions, dependencies, and security policies still matter.
- Database schemas might have used `INT32` to store native handle IDs; check whether these are pure identifiers or addresses that no longer fit in 32 bits.

**Goal:** files/protocols shared between **old x86 32-bit clients** and **64-bit** services must have specified schemas, versioning, migrations, and compatibility tests — never shared raw in-memory structs.

## 9. Which JDK version and distribution should the project choose?

Do not ask generically "Which JDK has Java 27?" — build a **support matrix**:

| Criterion | Decision Question | Evidence |
|---|---|---|
| **Java release** | Do we need JDK 25 LTS or the JDK 27 feature release? | Support/security update roadmap and APIs used. |
| **CPU/OS** | Are Windows x64, Linux x64, Linux AArch64, or another OS vendor-certified? | Vendor supported platforms/certified configs. |
| **Vendor/build** | Oracle JDK, Temurin, Red Hat build, Azul… which release and update? | Package name, release notes, support agreement, checksum. |
| **Native libraries** | Are x64/ARM64 builds available for all JNI/JNA/FFM/agents? | Vendor matrix, artifact signatures, and integration tests. |
| **Container image** | Does the multi-arch manifest list have the right variant, base OS, and libc? | Image digest/platform inspection, smoke test on real CPU. |
| **Security lifecycle** | Until when does the JDK/OS receive patches? | Vendor support roadmap/terms; do not guess from generic "LTS". |
| **Runtime profile** | Do heap, GC, startup, JIT, AOT, CDS differ from 32-bit? | Load tests, JFR, GC logs, performance baselines. |
| **Rollback** | Can we revert to the old build while still reading new data/schemas? | Rollback tests, compatible data migrations, and incident runbook. |

**Recommendation:** Java 25 is an **LTS** release from 09/2025, suitable if the provider commits to long-term security updates for the project's OS/architecture. JDK 27 is newer (09/2026), yet not automatically the most stable choice for every organization; check lifecycle and real feature needs. Avoid treating Java 24 as a fresh strategy to hold onto Linux x86 32-bit long term since the port was removed in JDK 25.

### 9.1. Verifying binaries and checksums

Once a supported OS/CPU combination is selected:

1. Obtain the runtime from the vendor's **official release channel**.
2. Pin the **exact JDK version/update, architecture, and artifact digest**.
3. Verify checksums/signatures per vendor docs before use.
4. Do not mix `java` from one JDK with `libjvm.so`/DLL from another, and do not copy individual binaries across architectures.
5. Update pipelines when security patches arrive, with tests preventing accidental inclusion of x86 32-bit artifacts in new images.

Sources: [Oracle Java Downloads](https://www.oracle.com/java/technologies/downloads/), [Oracle JDK 27 Certified System Configurations](https://www.oracle.com/java/technologies/javase/products-doc-jdk27certconfig.html), [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html).

## 10. CI/CD: building and testing on the right architecture

### 10.1. Separating JVM targets from binary targets

```text
Source + dependencies
       │
       ├── javac --release 24 ──> Java class/JAR
       │                          (target API/bytecode version)
       │
       ├── compile native C/C++ for Linux x64 ──> libfoo.so [x86-64]
       ├── compile native C/C++ for Linux ARM64 ─> libfoo.so [AArch64]
       └── compile native C/C++ for Windows x64 ─> foo.dll [AMD64]
                                       │
                         package/test for matching platform
```

`javac --release 24` **is not a native cross-compiler**. It selects the Java source/API/bytecode target level. Using JNI and native libraries on another architecture requires the appropriate **native compiler and toolchain**, including transitive DLL/SO dependencies.

### 10.2. What should a pipeline cover?

| Job | Input | PASS Criteria |
|---|---|---|
| **Java build** | Target JDK, source, dependencies | Pure Java tests pass; bytecode target suits target runtime. |
| **Native x64 build** | C/C++, headers, OS-specific tools | Produces x64 DLL/SO with right ABI, symbols, security hardening. |
| **Native ARM64 build** | Cross-compiler or valid ARM64 runner | Produces ARM64 artifact; ELF/PE machine type verified. |
| **Package/runtime image** | Vendor JDK build and matching-architecture libraries | No mixing libraries across ISAs/bitnesses in the same load path. |
| **Smoke on target** | Real x64/ARM64 machine/runner or certified environment | `java -version`, PlatformAudit, and JNI load PASS. |
| **Integration/load** | Data, DB, native drivers, agents, representative traffic | SLA, crash-free, data parity, memory/GC within thresholds. |
| **Security** | SBOM, checksums, vendor policy | Uses supported and patched runtimes/native dependencies. |
| **Release/canary** | Per-OS/arch image digest | Rollout and rollback are verifiable. |

### 10.3. Multi-architecture Docker/OCI

Do not assume every `:latest` image tag "automatically includes x64/ARM64". An OCI image may have a **manifest list** for multiple architectures or only one platform; **native libraries must match each variant**.

Example commands **illustrating workflow only**, not executed in this lesson:

```bash
# Inspect published platforms (if the image exists and you have access).
docker buildx imagetools inspect registry.example.invalid/acme/app:25

# Inspect a specific image already pulled into the local cache.
docker image inspect --format '{{.Os}}/{{.Architecture}}' \
  registry.example.invalid/acme/app:25
```

Example building multiple platforms **only when the Dockerfile and native builds genuinely support them**:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.invalid/acme/app:25 \
  --push .
```

**Do not treat the `--platform` flag as automatic machine-code translation**. If a Dockerfile `COPY`s an x86-64 `libfoo.so` into the ARM64 image, the image still contains a library of the **wrong ISA**, even if the manifest is labeled ARM64. A multi-arch pipeline must fetch/build the right native variant and **run real tests on each target**. If the host supports QEMU/emulation, that is only a test/build aid in certain cases; emulated performance does not represent native production.

### 10.4. Custom runtimes with `jlink` and installers with `jpackage`

A packaged runtime is not merely a set of class files; it also contains the JVM and platform-specific native modules. Therefore:

- **Do not** create an x64 `jlink` image, copy it to ARM64/32-bit, and expect it to run.
- Use the JDK/JMODs/runtime inputs of the **target platform** to generate the runtime image; verify output via `java -version` and execution on the intended OS/CPU.
- Per the [Oracle JDK 27 jpackage command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html), native installer packages **must be created on the platform on which they will run**; the tool **does not support cross-platform installer packaging** in a single step.
- If producing MSIX/MSI, RPM/DEB, DMG, and native plugins, distribute per platform and maintain smoke tests for each type.

Example creating a runtime image on a **Linux x64** machine:

```bash
# Run with a JDK matching the target OS/CPU; standard module example only.
jlink --add-modules java.base,java.logging \
      --output runtime-linux-x64
runtime-linux-x64/bin/java -version
```

This image **is only suitable for the platform/ABI for which it was created**, not a JVM you can carry over to Linux ARM64 or Windows.

## 11. Testing GC, heap, and performance after moving to 64-bit

### 11.1. Memory footprint does not scale by a simple ratio

Replacing a 32-bit JVM with 64-bit can alter:

- object reference size/encoding, alignment, and padding;
- object headers, class metadata, and code cache;
- overhead for native pointers, JNI handles, and structures;
- ability to allocate heaps beyond the old process's 32-bit address space limit;
- JIT strategies, garbage collectors, AOT startup, and memory mapping.

**Do not use a rule of thumb like "64-bit doubles RAM".** HotSpot has **compressed ordinary object pointers** under suitable conditions, and on **JDK 27** it enables **Compact Object Headers by default** per [JEP 534](https://openjdk.org/jeps/534). Both make naive intuition unreliable; you must measure with the exact JDK build/flags/collector and real workload.

### 11.2. Baseline template

```bash
# Run on target JDK/OS/CPU, sizing heap appropriately for container and service.
java -Xms512m -Xmx2g \
  -Xlog:gc*:file=gc.log:uptime,level,tags \
  -XX:StartFlightRecording=filename=upgrade.jfr,dumponexit=true \
  -jar service.jar
```

Collect:

| Metric | Where to Read | Why It Matters |
|---|---|---|
| Startup / readiness | Service health/readiness logs | Catches native library failures, slow JIT/class loading/startup. |
| Peak RSS / container working set | OS/cgroup metrics | Captures off-heap and native overhead outside `-Xmx`. |
| Heap occupancy / allocation | GC logs, JFR, metrics | Observes live set, throughput, and object layout. |
| GC pauses p95/p99 | GC logs/JFR | GC may pick different algorithms/ergonomics across JDKs. |
| Throughput/CPU | Load test/APM | Measures real software rather than JNI call overhead alone. |
| Native crashes | `hs_err_pid*.log`, OS crash reports | Finds ABI/struct/calling-convention/driver mismatches. |
| File/network output parity | Golden vectors, integration tests | Catches silent 32/64-bit data representation bugs. |
| Security + support | Vendor/OS release notes | Prevents landing on a runtime combination without security patches. |

**Do not attribute every difference to "64-bit"** when simultaneously upgrading **JDK 21/24 → 25/27**, changing OS, native drivers, and GC. Build step-by-step baselines, or at least clearly document all changed variables.

## 12. Common errors and how to diagnose them

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| Cannot find JDK 25/27 x86 32-bit from OpenJDK | **JEP 503 removed** HotSpot x86 32-bit in JDK 25. | Choose a supported 64-bit OS/JVM; consider Zero/vendor forks only under special conditions. |
| x86 64-bit CPU, yet x64 Java fails to start | OS/userland is still 32-bit or missing loader/system libraries. | Upgrade to a certified 64-bit OS; check `file`/`uname`/OS version. |
| `wrong ELF class: ELFCLASS32` | 64-bit JVM tried to load an ELF32 native library. | Supply an ELF64 `.so` matching ISA and ABI. |
| `Can't load IA 32-bit .dll on a AMD 64-bit platform` | x64 JVM tried to load an x86 DLL. | Update to x64 DLL and native dependencies; do not use WoW64 to mix in-process. |
| `UnsatisfiedLinkError: no foo in java.library.path` | Library not found; not necessarily bitness. | Check artifact path/loader/permissions and packaging. |
| `UnsatisfiedLinkError` or native symbol lookup failure | Correct ELF/PE bitness, yet wrong ABI/version or transitive library. | Check symbol exports, compiler, vendor driver, OS libc. |
| Crash after `JNIEnv`/native callback | Wrong calling convention, layout/pointer assumptions, or lifetime. | Use standard ABI/JNI types, ASan/Valgrind/native diagnostics if applicable. |
| Int overflow when storing a native handle | Pointer cast into Java `int` or C `int32_t`. | Use appropriate handle/MemorySegment APIs; do not serialize raw addresses. |
| Protocol/DB reads corrupted data after migration | Binary structure depended on pointer size, endianness, alignment. | Define format version, fixed-width types, and golden vectors. |
| `jlink` runtime image runs on wrong platform | Copied an image containing a native JVM from another OS/CPU. | Build the runtime image on/for a valid target. |
| ARM64 Docker image fails despite multiarch tag | Native `.so` is amd64-only or base image mismatches. | Inspect each manifest digest and native artifacts; test on ARM64. |
| `UnsupportedClassVersionError` | Class file compiled for Java **newer** than runtime. | Adjust `javac --release` or upgrade JVM; **not** a 32/64-bit CPU error. |
| Windows x64 cannot run an old OS/process | Installer/service/driver depends on Windows 32-bit. | Upgrade driver or use a separate process/service with a migration protocol. |
| JDK 27 uses different GC/memory than JDK 24 | Default GC/object header changes and various JDK improvements. | Remeasure heap/RSS/GC; do not blame bitness alone. |
| Old build script uses `--with-target-bits=32` | Attempt to build a HotSpot x86 32-bit port removed from upstream JDK 25. | Remove old build logic; stop teaching it as a valid JDK 27 config. |
| Zero interpreter runs slowly/lacks integration | Zero lacks the optimized x86 HotSpot JIT and broad vendor support. | Treat as an exception, measure, and move workloads to 64-bit infrastructure. |

## 13. Reference architecture for devices forced to run 32-bit

If a device/driver must stay on Windows/Linux x86 32-bit due to hardware regulations, isolate the **device-dependent component** from modern Java processing wherever feasible:

```mermaid
flowchart LR
    D["x86 32-bit device/driver"] --> A["Legacy adapter: stable protocol"]
    A -->|"Controlled mTLS/IPC"| S["Java service on x64 or ARM64"]
    S --> B["Database / event stream"]
    S --> O["Metrics, logs, tracing"]
```

**What matters** is not just "the services can talk": you need a versioned protocol with appropriate checksums/signatures, timeouts, idempotency, key rotation, offline queue persistence, retries, and disconnect handling.

| Temporary Option | Acceptable When | Should Not Be Treated As |
|---|---|---|
| **Keep a dedicated 32-bit adapter** | Device/driver exists in 32-bit only; adapter is isolated and security-maintained. | A justification for the entire Java backend to stay 32-bit indefinitely. |
| **Vendor-supported 32-bit Zero JVM** | Current runtime receives real patches/support; light workload and benchmarked. | "32-bit HotSpot still exists in upstream JDK 27". |
| **Vendor-supported legacy JDK** | Contract/security backports and a set replacement milestone exist. | An exemption from upgrading or a reason to ignore known CVEs. |
| **32-bit helper process on 64-bit OS** | OS supports compatibility layer; helper has explicit protocol and ACLs. | Ability to load a 32-bit DLL into an x64 JVM in-process. |
| **Replace hardware/driver** | Budget and validated replacement path exist. | An operation needing no regression tests. |

## 14. Phased migration roadmap

### Phase 0 — Inventory and decision

1. Catalog **machines/VMs/containers/JDKs/vendors/versions** running Java, plus CPU/OS/process bitness.
2. Identify business requirements and the number of still-live 32-bit legacy clients/devices.
3. Obtain the **certified platform matrix** and security support window of the target JDK.
4. Map **native dependencies** (DLL/SO, JNI/JNA/FFM, agents, drivers, helper executables) and owners.
5. Choose one of three paths: **x64**, **AArch64**, or **isolating 32-bit components into a separate process**.

### Phase 1 — Build and restore compatibility

1. Move build agents to 64-bit OS/CPU; install the target JDK release from the vendor.
2. Compile Java with an appropriate `--release`; add tests for preview/version-bound APIs if used.
3. Build/fetch per-platform native artifacts and verify architecture metadata.
4. Replace hard-coded pointers/ints, offsets, alignments, and assumptions in files/protocols.
5. Verify `jlink`/`jpackage` and OCI images match the target platform; never copy native runtimes across OSes.

### Phase 2 — Integration and performance

1. Run unit/integration tests, JNI/FFM/native loads, classloaders, and plugin paths.
2. Check serialization/persistence/wire protocol compatibility with legacy clients.
3. Run load tests covering startup, CPU, heap/RSS, GC, JFR, and p95/p99 latency.
4. Audit native permissions (JEP 472), memory safety and `Unsafe` (JEP 498), and library versions.
5. Run security scanners/SBOM generation on the **exact image architecture** being deployed.

### Phase 3 — Gradual rollout and rollback

1. Deploy canary per architecture/OS cohort with clear metrics/alerts.
2. Observe production-like workloads, including features hitting rare native libs.
3. Include rollback procedures for **JDK, OS image, native libraries, and data schemas**; rehearse beforehand.
4. Ramp traffic/replicas once SLOs pass; freeze legacy builds on an announced schedule.
5. After cutover, remove build jobs for upstream-deleted x86 32-bit targets and track security patches for the new platform.

### 14.1. Decision flowchart

```mermaid
flowchart TD
    A["System running Java on x86 32-bit?"] --> B{"Can CPU and OS upgrade to 64-bit?"}
    B -->|"Yes"| C["Choose x64 or AArch64 supported by JDK vendor"]
    B -->|"No"| D{"Can workload be separated from device?"}
    D -->|"Yes"| E["32-bit legacy adapter + 64-bit Java service"]
    D -->|"No"| F["Vendor/Zero/legacy JDK exception with security support"]
    C --> G["Audit JNI/native binaries + ABI + persistence"]
    E --> G
    F --> H["Document risks, limits, and deadline"]
    G --> I["Build/package per target + integration tests"]
    I --> J["Performance + canary + rollback"]
    J --> K{"Passes SLO and data parity?"}
    K -->|"Yes"| L["Broad rollout and retire legacy"]
    K -->|"No"| M["Fix dependencies/layout/OS/JDK and retry"]
    M --> I
```

## 15. PR review checklist for architecture migration

```text
[ ] Verified JDK24 JEP479/501 and JDK25 JEP503 are the accurate milestones.
[ ] No longer relying on upstream HotSpot x86 32-bit in JDK25+.
[ ] Clearly selected JDK vendor/update, OS/version, CPU/ABI, and support lifecycle.
[ ] Verified CPU has x64, OS is 64-bit, JVM process matches architecture.
[ ] Inventoried all JNI/JNA/FFM/native agents, drivers, helper executables.
[ ] Have DLL/SO/agent binaries for exact x64 or ARM64, no 32/64-bit mixing.
[ ] Tested C ABI, sizeof(long), pointer width, struct padding, and callbacks.
[ ] Not serializing raw pointers or storing native handles as meaningless int32s.
[ ] Built Java API/bytecode target separately from native artifact architecture.
[ ] jlink/jpackage outputs per target, no cross-platform copying.
[ ] Docker/OCI image manifests and native files match each variant's architecture.
[ ] Tested on actual hardware/runners matching production.
[ ] Checked JEP472 native access and JEP498 Unsafe during JDK upgrade.
[ ] Compared startup, heap/RSS, GC, CPU, throughput, p95/p99, and error rate.
[ ] Tested DB/file/protocol data parity between 32-bit clients and 64-bit servers.
[ ] Have canary, security review, SBOM, full rollback, and support owner.
[ ] Have a concrete plan to retire remaining 32-bit components.
```

### 15.1. Rollout acceptance criteria

A migration plan is ready when backed by **evidence**, not merely the claim "Java runs everywhere":

| Condition | Expected Evidence |
|---|---|
| **Runtime matches platform** | Java version, native address width, OS/arch, vendor certification, and image digest. |
| **Native integrations work** | Full DLL/SO/FFM/JNI loading, ABI validation, no native crashes in critical flows. |
| **Data parity** | Golden vectors/DB migrations/protocol compatibility tests PASS. |
| **Security compliance** | OS/JDK/native libs still receive patches, SBOM/vulnerability scans, proper runtime permissions. |
| **SLOs met** | Load test and canary show throughput/latency, memory/GC within required thresholds. |
| **Rollback tested** | Rehearsed rollback for both runtime artifacts and data/feature flags. |
| **Lifecycle governance** | Owner, 32-bit retirement schedule, docs, and future JDK patch upgrade plan. |

## 16. FAQ — common confusions

### 16.1. "Windows x86 32-bit was removed in JDK 24; Linux too?"

**No.** In JDK 24, Windows x86 32-bit was removed under **JEP 479**, while the Linux x86 32-bit port was **deprecated for removal** under **JEP 501**. JDK **25/JEP 503** is the milestone that completely removed source/build support for the remaining HotSpot x86 32-bit port.

### 16.2. "Can an x64 CPU running Linux i386 run an x64 JDK?"

Usually **not directly** if the OS/userland is 32-bit only, even though the CPU supports x86-64. You need a **64-bit OS/runtime** with matching loaders/libraries; plan an OS upgrade, not just swapping the `java` file.

### 16.3. "Does Java source have to be rewritten when going from 32 to 64 bit?"

Pure Java SE code generally **does not need rewriting due to pointer width**, yet API compatibility across Java releases and the runtime environment still needs checking. For **JNI, FFM, JNA, agents, or hard-coded memory layouts**, auditing/rebuilding is required, and occasionally native code or data formats must be modified.

### 16.4. "Does `javac --release 27` build for a 64-bit CPU?"

**No.** It produces Java bytecode targeting Java SE 27, not an x64 executable. JVM/JNI/native images/installers must be selected by architecture in separate release steps.

### 16.5. "JDK 25 is LTS — does that mean 32-bit is still supported?"

**No.** LTS refers to the support lifecycle of the **release and vendor**, not reopening a removed CPU port. **JEP 503 was already applied in JDK 25**. Check vendor-specific builds if you have unusual needs and require proof of support.

### 16.6. "If a 32-bit device cannot be replaced, is Java 27 completely out of reach?"

One technical option may be the **Zero port** with a genuinely supported build/vendor, though performance and support scope differ from HotSpot; do not treat it as the default choice. In many systems, **isolating a 32-bit native adapter from a 64-bit Java service** is the more sustainable long-term strategy.

### 16.7. "Windows x64 has WoW64, so can an x86 DLL load into x64 Java?"

**No.** WoW64 allows a **separate x86 process** to run on Windows x64. It does not allow an x64 JVM to **load an x86 DLL in the same process**. Use an x64 DLL or a separate 32-bit process communicating via IPC.

### 16.8. "Is switching from x64 to ARM64 just changing a Docker tag?"

**No** if native dependencies exist. The image must contain ARM64 builds of the JVM, libraries, drivers, and agents, with accurate ABI/layout. Do not just inspect the manifest; run integration tests on real ARM64.

### 16.9. "Can JDK 27 run Java 24 bytecode?"

**Usually yes** for compatible class files and still-supported APIs, yet that says **nothing** about running **x86 32-bit JNI** or licensing rights for the new JDK. Class file compatibility and binary platform support are two distinct checks.

## 17. Practical exercises

**Exercise 1 — Timeline:** Write out the three changes accurately: JEP 479 (Windows 32-bit x86 removed in JDK 24), JEP 501 (Linux x86 32-bit deprecated in JDK 24), JEP 503 (HotSpot x86 32-bit removed in JDK 25). Why is documentation saying only "will be removed" outdated as of 11/2026?

**Exercise 2 — Host inspection:** A Linux server reports `uname -m = x86_64` yet `getconf LONG_BIT = 32`. Can you conclude it is running x64 Java? Specify the next steps (OS/userland, `file -L java`, JVM properties).

**Exercise 3 — Java vs. native:** Compile `PureJavaExample` with `--release 24`, and explain the difference between Java bytecode and an ELF32 `libfoo.so` library. What changes are needed to use an ELF64 `libfoo.so`?

**Exercise 4 — Runtime audit:** Run `PlatformAudit` on an x64 or AArch64 JDK 25/27. Record native address width, `os.arch`, and VM name. Why is the vendor's certified platform matrix still required?

**Exercise 5 — JNI mismatch:** A Windows x64 JVM service loads an x86 `foo.dll` and hits `UnsatisfiedLinkError`. Plan how to obtain an x64 DLL, check transitive dependencies, ABI, and run a canary load. Why doesn't `-d64` help?

**Exercise 6 — Struct layout:** A binary protocol from an old C app writes a raw struct containing `long` and a pointer. Describe why reading it with Java x64 on Linux/Windows can fail, and design a format using fixed-width integers and a schema version.

**Exercise 7 — OCI image:** A Docker manifest lists `linux/amd64` and `linux/arm64`, yet the Dockerfile copies the same x86-64 `libcodec.so` into both. Point out the flaw and propose a pipeline emitting the right native variant per platform.

**Exercise 8 — Which JDK to pick?:** An enterprise needs long-term security support on Linux x64 servers and wants to use Java 25 LTS. List the evidence needed to select vendor/update, OS support, native artifacts, and JDK patch policy.

**Exercise 9 — Fixed hardware:** A medical/industrial device only supports x86 32-bit and a legacy driver. Design a 32-bit adapter/process communicating with a 64-bit Java service; specify protocol, security, offline, and rollback requirements.

**Exercise 10 — SLO:** After migrating from Java 21 x86 32-bit to Java 27 x64, heap RSS rises while p99 drops. Why can't this shift be attributed solely to bitness? Which JVM/GC/CPU/OS factors will you hold constant or measure separately?

## 18. Summary of current application today

For the lesson "**Planning Migration to x64 or an Architecture Supported by Your JDK Distribution**", the answer in **November 2026** must start from the fact: **JDK 24/JEP 479 removed Windows x86 32-bit; JDK 24/JEP 501 deprecated Linux x86 32-bit; JDK 25/JEP 503 removed the entire remaining HotSpot x86 32-bit port**. Stop teaching `--with-target-bits=32` as a way to build JDK 27 HotSpot, and stop presenting port removal as a future forecast.

The primary choice for modern Java applications is **x64 or AArch64 with official JDK vendor/OS support**, backed by a plan covering JVM inventory, JNI/FFM/native binaries, ABI/data formats, OCI/`jlink`/`jpackage` packaging, performance testing, and rollout/rollback. Keep 32-bit hardware strictly as an **isolated exception**, or evaluate Zero/vendor forks under explicit support conditions and dedicated benchmarks.

**Portable Java bytecode does not mean a portable native runtime.** A migration plan is complete when JDK binary, native libraries, data, security, and SLOs are all **verified on the target architecture**, not merely when `java -version` prints a newer version number.

## 19. Official sources and verification references

1. [OpenJDK — JEP 449: Deprecate the Windows 32-bit x86 Port for Removal](https://openjdk.org/jeps/449) — deprecation milestone in JDK 21.
2. [OpenJDK — JEP 479: Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479) — Windows x86 32-bit removed from source/build support in JDK 24.
3. [OpenJDK — JEP 501: Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501) — warning in JDK 24 for the remainder, primarily Linux x86 32-bit.
4. [OpenJDK — JEP 503: Remove the 32-bit x86 Port](https://openjdk.org/jeps/503) — complete removal of the HotSpot x86 32-bit port starting in JDK 25.
5. [Inside.java — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24) — explaining JEP 479/501 in JDK 24.
6. [Inside.java — What's New in JDK 25 in 2 Minutes](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/) — confirming JEP 503 landed in JDK 25.
7. [Red Hat — OpenJDK/Temurin 25: Deprecated and Unsupported Capabilities](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features) — status of Windows/Linux 32-bit ports and the Zero port.
8. [Oracle — JDK 27 Certified System Configurations](https://www.oracle.com/java/technologies/javase/products-doc-jdk27certconfig.html) — certified OS/CPUs, 64-bit JVMs only.
9. [Oracle — Java Downloads](https://www.oracle.com/java/technologies/downloads/) — JDK 25 LTS, JDK 27, officially distributed architecture packages.
10. [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — vendor support/security update lifecycle framework.
11. [Oracle — Installation of the JDK on Linux (JDK 27)](https://docs.oracle.com/en/java/javase/27/install/installation-jdk-linux-platforms.html) — Linux x64/AArch64 packages and OS requirements.
12. [Oracle — JDK 27 jpackage Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html) — native installers must be built on the target platform; cross-platform packaging is not supported.
13. [Oracle — JDK 27 jlink Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html) — creating custom runtime images from modules.
14. [Oracle — JDK 27 java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XshowSettings`, launcher/runtime diagnostics.
15. [Oracle — ValueLayout API (JDK 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html) — inspecting native address layouts and FFM memory layouts.
16. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — standard native interop since JDK 22.
17. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — JDK 24+ native-access policy.
18. [OpenJDK — JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — migrating away from unsupported memory-layout assumptions.
19. [OpenJDK — JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534) — JDK 27 has a different 64-bit object layout requiring benchmarks on the target release.
20. [Oracle — JDK 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — context on JDK 27 runtime changes.

> **Academic scope note:** Commands, Docker image tags, source files, and metadata in this lesson are illustrative; they must be verified on real systems before deployment. This lesson belongs to the **STEP 4** content authoring stage and does not include running builds, testing native libraries, benchmarking on target hardware, or the **STEP 6** technical Content QA review.
