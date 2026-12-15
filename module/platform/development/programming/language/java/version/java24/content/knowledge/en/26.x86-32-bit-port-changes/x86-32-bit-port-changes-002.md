# JEP 501: Deprecate for Removal for the Remaining 32-bit x86 Port

## 1. Why does JEP 501 matter when learning Java 24 today?

**JEP 501 — Deprecate the 32-bit x86 Port for Removal** is a change to the **execution platform and HotSpot build capability**, not a Java syntax feature or developer API. This JEP was targeted to **JDK 24**, marking the **remaining Linux x86 32-bit port** as *deprecated for removal*: the port's source code and build configuration still exist in JDK 24, but notice has been given that they will be removed.

The essential update when rereading Java 24 documentation in 2026 is: what JEP 501 stated "will be removed" **became reality in JDK 25**. **JEP 503 — Remove the 32-bit x86 Port** removed the **source code and build support for the HotSpot x86 32-bit port** starting in JDK 25. Therefore, on **JDK 25 LTS, 26, and 27**, learners must no longer be instructed to build or run an **official HotSpot x86 32-bit port** as if it were still maintained.

Within the scope of the `JAVA_VERSION_JAVA24` module, this lesson serves to **understand the change in JDK 24, distinguish deprecated from removed, and plan current upgrades**. If a project involves Java applications, 32-bit JNI/DLLs, or legacy industrial systems, understanding the exact scope of the "32-bit x86 port" helps prevent wrong deployment decisions.

### Learning objectives

After this lesson, you can:

1. Distinguish **32/64-bit CPU**, **32/64-bit OS**, **32/64-bit JVM**, **Java bytecode**, **native binary**, and **HotSpot port**.
2. State the exact timeline JEP 449 → JEP 479, JEP 501 → JEP 503.
3. Explain why **JDK 24 still had the Linux x86 32-bit port in deprecated status**, whereas **JDK 25–27 removed that port**.
4. Distinguish the specialized x86 32-bit HotSpot port from the **Zero VM** (architecture-agnostic interpreter) that some builds may still provide.
5. Inventory whether an application has true 32-bit dependencies or merely uses bytecode JARs that can run on a 64-bit JVM.
6. Identify **JNI, ABI, DLL/SO, memory model, container image, and driver** risks when moving to 64-bit.
7. Create a Java program to inspect runtime/architecture, build a CI matrix, and create a migration plan with rollback.
8. Avoid applying **historical JDK 24 build options** to JDK 25–27 or proposing unsupported runtimes.

## 2. Exact status across JDK releases

| Version | JEP | What actually happened | Current meaning |
| --- | --- | --- | --- |
| **JDK 21** | [JEP 449](https://openjdk.org/jeps/449) | Marked the **Windows x86 32-bit port** for removal. | Historical context for Windows 32-bit; should not be treated as a port guaranteed in newer JDKs. |
| **JDK 24** | [JEP 479](https://openjdk.org/jeps/479) | **Removed the Windows x86 32-bit port** from OpenJDK source/build system. | Do not use official OpenJDK 24 to build HotSpot Windows x86 32-bit. |
| **JDK 24** | **[JEP 501](https://openjdk.org/jeps/501)** | **Deprecated for removal for the Linux x86 32-bit port** — the last remaining x86 32-bit port in OpenJDK. | Observe/plan migration; the feature **is not yet deleted in JDK 24**. |
| **JDK 25 LTS** | **[JEP 503](https://openjdk.org/jeps/503)** | **Removed the Linux x86 32-bit HotSpot port** and related build support. | No way to re-enable the HotSpot x86 32-bit port with a JVM flag. |
| **JDK 26** | Continuing JEP 503 | The x86 32-bit port was already removed in the previous JDK. | Choose a supported platform, typically **x86-64** or **AArch64**, rather than waiting for the x86 32-bit port to return. |
| **JDK 27** | Continuing JEP 503 | Removal status remains in effect. | Verify support by **JDK vendor, OS, and architecture**; do not treat JDK 24 deprecated guidance as current status. |

**Reference date: 29/11/2026.** JEP 501 is a **JDK 24** lesson, while **development/deployment decisions today must account for JEP 503 already executed in JDK 25**.

Reading along the timeline:

```mermaid
flowchart LR
    A["JDK 21\nJEP 449\nWindows x86-32: deprecated"] --> B["JDK 24\nJEP 479\nWindows x86-32: removed"]
    B --> C["JDK 24\nJEP 501\nLinux x86-32: deprecated"]
    C --> D["JDK 25 LTS\nJEP 503\nLinux x86-32: removed"]
    D --> E["JDK 26–27\nNo official HotSpot x86-32 port remaining"]
    E --> F["Solution: x86-64 / other platform;\nZero depending on build"]
```

### 2.1. How does "deprecated for removal" differ from "removed"?

**Deprecated for removal** in the context of a port means:

- The project announces **long-term maintenance is no longer guaranteed**.
- Users and distribution maintainers need to **migrate**.
- Source code/build logic for the port may still exist in the **marked release**.
- Continuing to use that port carries support, security update, and new-feature compatibility risks.

**Removed** means:

- The port's source code/build support is **eliminated from upstream OpenJDK**.
- It cannot be solved by passing a flag to the `java` launcher.
- There is no reason to expect HotSpot x86 32-bit binaries from upstream JDK 25–27 builds.
- Custom builds, forks, or older maintenance branches must be evaluated **separately** for provenance, security, and support; they are not a restored upstream port.

**Do not confuse:** "Deprecated for removal" in JDK 24 is **not the same** as a compile warning for a Java method annotated with `@Deprecated`. JEP 501 primarily changes **build capability and platform support**.

## 3. What is an x86 32-bit port?

A **JDK port** is the collection of code, build configuration, runtime, and OS/CPU dependencies that enable the JVM to run on a platform. For HotSpot, that work can include:

- Machine code and calling conventions for the CPU.
- Architecture-appropriate interpreter/JIT backends.
- Stack, register, safepoint, thread scheduling, and signal handler support.
- Atomic instructions, memory barriers, and GC.
- JNI/native calling conventions and runtime linking.
- Testing on the corresponding OS/ABI/toolchain.

**x86 32-bit**, also called **IA-32**, `i386`, `i686`, or `x86-32` depending on context, uses a 32-bit ABI/process. **x86-64** is commonly identified as `amd64` or `x86_64` on many systems. These are two **distinct** targets, even though an x86-64 CPU can usually support running 32-bit code when the OS provides a suitable compatibility layer.

### 3.1. Six layers to distinguish

| Layer | Example | Determined by `javac --release`? |
| --- | --- | --- |
| **CPU architecture** | x86 32-bit, x86-64, AArch64 | **No.** Hardware. |
| **OS kernel/userland** | Linux i386, Linux x86-64, Windows x64 | **No.** Operating system and runtime libraries. |
| **JVM executable** | HotSpot 64-Bit Server VM, Zero VM | **No.** Binary built by the JDK vendor. |
| **Java class files** | Bytecode class version matching `--release 24`/`25` | **Yes** at the bytecode/API level, **not CPU architecture**. |
| **Native libraries** | 32-bit/64-bit `.so`, `.dll`, `.dylib` | **No.** Built by C/C++/Rust/native toolchains. |
| **Deployment image** | `linux/amd64` container or a special 32-bit image | **No.** Determined by platform/manifest and packaged runtime. |

An ordinary Java SE JAR is **not a "32-bit JAR" or "64-bit JAR"** merely because it was compiled on a 32-bit machine. **Java bytecode is designed to be architecture-independent**, though the ability to **run** also depends on JDK version, Java APIs, a sufficiently supported runtime, and accompanying native libraries.

For example, a JAR built with `javac --release 24` can run on a **compatible JDK 24+** on Linux x86-64 or AArch64, provided APIs, classpath, modules, flags, and dependencies align. It **cannot** be turned into HotSpot x86 32-bit on JDK 27 by changing `--release`.

### 3.2. "32-bit" does not tell the whole story of Java execution capability

Some specific configurations:

- **x86 32-bit CPU + x86 32-bit OS**: cannot run an x86-64 JVM. With JDK 25+, you must consider **32-bit Zero if a build supports it** or an alternative environment/device.
- **x86-64 CPU + 32-bit OS**: the hardware has 64-bit capability, but the current userland/OS cannot natively run a 64-bit JVM; usually you must **upgrade/install an x86-64 OS** first.
- **x86-64 CPU + x86-64 OS**: recommended path for current JDKs; check that DLL/SO/JNI libraries are 64-bit.
- **Windows x64 running a 32-bit program via WOW64**: does not mean a 64-bit JVM can **load a 32-bit DLL in the same process**.
- **ARM32** is a **different architecture from x86-32**; JEP 503 does not declare the removal of every 32-bit port across all architectures. Specific support for ARM32 or other architectures depends on the project/vendor.

**Ability to run a program** and **performance/production readiness** are two separate questions that must be tested independently.

## 4. Why did OpenJDK stop maintaining HotSpot x86 32-bit?

For years, maintaining a separate 32-bit port incurred high engineering costs relative to declining usage:

1. **CPU instruction/register model** differs from x86-64, leading to separate JIT, interpreter, calling convention, and assembly code.
2. **Garbage collectors and memory model** must be tested on the 32-bit architecture, including pointer width, atomic operations, and memory layout.
3. **New JDK features** like virtual threads, FFM, and Vector API have different platform/backend requirements; keeping a rarely used port can slow development progress.
4. **32-bit operating systems and toolchains** are increasingly unsupported in modern production environments.
5. **Larger CI matrix** and difficulty keeping enough maintainers, testing, and security/backport coverage for a seldom-used port.

This is an **OpenJDK resource allocation and platform support decision**, **not** proof that 32-bit CPUs suddenly became theoretically incapable of executing Java bytecode.

Other Java 24 features in the learning module — such as **Stream Gatherers**, **Class-File API**, **virtual threads** improvements, **AOT class loading**, or **ML-KEM** — have standardization statuses **independent** of the port issue. Still, **their execution capability and performance level depend on a supported JVM/OS/CPU**. For example, a feature being final does not imply it is equally optimized across every VM type on every architecture.

## 5. Position of Zero VM after JEP 503

The easiest point to misunderstand: **JEP 503 removes the specialized HotSpot x86 32-bit port; it does not eliminate all ability to execute Java on x86 32-bit CPUs.**

OpenJDK also has the **Zero interpreter / Zero VM**, an **architecture-agnostic** implementation that interprets bytecode instead of using a per-CPU specialized JIT backend. According to JEP 501/503, after removing the x86 32-bit ports, **Zero** is the remaining path in OpenJDK to run Java on x86 32-bit machines **when an appropriate build exists**.

| Criterion | Old HotSpot x86 32-bit port | Zero VM x86 32-bit |
| --- | --- | --- |
| Upstream status from JDK 25 | **Removed** (JEP 503). | Interpreter mechanism can be built/maintained on suitable platforms. |
| Execution backend | Specialized port for x86 32-bit, with JVM/JIT/platform-specific components. | **Bytecode interpretation**, without an equivalent HotSpot x86 32-bit JIT backend. |
| Purpose | High-performance JVM for 32-bit x86 in earlier JDKs. | Execution/portability testing on architectures lacking a HotSpot port. |
| Performance | Optimizable via the port's JIT and intrinsics. | **Typically significantly slower** on CPU-bound workloads than a JIT JVM; must measure. |
| Availability | Cannot be built from upstream JDK 25–27 using old flags. | **Depends on build, distro, OS/ABI, and vendor**; do not assume availability. |
| Special features | Subject to the port's limitations prior to removal. | Some JIT optimizations, intrinsics, or VM features do not work/optimize like HotSpot JIT. |

**Do not present Zero as a "direct, equally fast upgrade with always-available official binaries".** In real deployments, verify the build, security update policy, and measure latency/throughput/CPU/GC/memory on the target hardware.

### 5.1. Is `-Xint` on a 64-bit JVM the same as 32-bit Zero?

**No.** `-Xint` instructs the current JVM to run only in interpreted mode, but **does not change the architecture of the JVM executable**.

```bash
# Only changes the execution mode of the running JVM; does not turn x64 into x86-32.
java -Xint -version
```

If `java` is a 64-bit JVM, it **remains a 64-bit process** even when run with `-Xint`. That command does not bring support for a 32-bit OS or enable loading 32-bit native libraries.

### 5.2. When to consider Zero?

Consider it only if you **truly cannot replace x86 32-bit hardware** or need to temporarily run a limited Java workload during transition; and simultaneously you must have:

- A vendor or build process able to provide a **compatible Zero runtime** that is maintained with security patches.
- No JIT performance demands that Zero cannot meet within CPU/latency budgets.
- Tested Java dependencies, native binaries, and required GC/runtime services.
- 32-bit process memory limits that fit the application's live set.
- A long-term replacement plan and a schedule to retire reliance on legacy hardware.

For new products, **prioritize 64-bit** rather than designing around a rare Zero build.

## 6. Checking which architecture a JVM uses

**Do not look only at the CPU.** Inside an x86-64 machine or container, **the JVM, JDK launcher, and native libraries may come from a different architecture**. During an audit, record CPU/OS, JVM, JARs, and native binaries.

### 6.1. Cross-platform Java commands

```bash
java -version
java -XshowSettings:properties -version
javac -version
```

In the output, pay attention to:

- **`java.version` and `java.vendor`**: runtime version and provider.
- **`os.name` and `os.arch`**: OS name, architecture identifier reported by the JVM; values may be `x86`, `i386`, `amd64`, `x86_64`, `aarch64` depending on platform.
- **`java.vm.name`**: VM name (e.g., HotSpot Server, OpenJDK Zero).
- **`java.home`**: which runtime image is being used.
- **`sun.arch.data.model`**: many HotSpot builds report `32`/`64`, but this is a **system property not part of the stable Java SE contract**; applications should not hard-depend on it.

**`os.arch=amd64` does not mean Java source code was compiled "for AMD"**; it is the runtime architecture, not the bytecode.

### 6.2. Standalone Java example: `RuntimeArchitectureProbe.java`

Create a file in your practice environment:

```java
public final class RuntimeArchitectureProbe {
    private static void print(String key) {
        String value = System.getProperty(key, "(not exposed)");
        System.out.println(key + " = " + value);
    }

    public static void main(String[] args) {
        System.out.println("Runtime JDK = " + Runtime.version());
        print("java.vendor");
        print("java.vm.name");
        print("java.vm.info");
        print("java.home");
        print("os.name");
        print("os.arch");
        print("sun.arch.data.model");

        System.out.println("Available processors = "
                + Runtime.getRuntime().availableProcessors());
        System.out.println("Max heap bytes = "
                + Runtime.getRuntime().maxMemory());
    }
}
```

Run with a JDK supporting the program:

```bash
javac --release 24 RuntimeArchitectureProbe.java
java RuntimeArchitectureProbe
```

On JDK 25–27, this program **does not require preview**; `--release 24` here only specifies the **API/bytecode baseline** for the example and **does not select a CPU architecture**.

Output might look like (**illustrative, not an executed result**):

```text
Runtime JDK = 27+...
java.vendor = ...
java.vm.name = OpenJDK 64-Bit Server VM
java.vm.info = mixed mode, sharing
java.home = ...
os.name = Linux
os.arch = amd64
sun.arch.data.model = 64
Available processors = ...
Max heap bytes = ...
```

**Do not hardcode the string `OpenJDK 64-Bit Server VM`** as a safety check: VM names/`os.arch` can vary by vendor. Use these values for **observation**; in operations, verify against the actual binary architecture.

### 6.3. Linux: checking OS, kernel, and executable

```bash
uname -m
getconf LONG_BIT

# Verify the ELF binary of the Java launcher actually being invoked:
command -v java
file "$(readlink -f "$(command -v java)")"
```

- `uname -m` indicates the architecture reported by the kernel, **not enough to prove JVM bitness**.
- `getconf LONG_BIT` measures the data model of the environment/libc in which the command runs, **not proving the Java process uses the same bitness**.
- `file` on the symlink-resolved launcher shows ELF class/architecture; the JVM may also use separate shared libraries, so deep checks must inspect the actual VM binary.
- In **containers**, run commands **inside the image/runtime container**; the host may differ.

When JNI shared libraries exist:

```bash
file libsensor.so
file libcodec.so
```

A 64-bit JVM requires native libraries with **the same matching process ABI/bitness**. For instance, an `ELF 32-bit` library cannot be loaded directly into an `ELF 64-bit` Linux JVM process.

### 6.4. Windows: checking runtime and DLLs

In PowerShell:

```powershell
where.exe java
java -version
java -XshowSettings:properties -version
(Get-CimInstance Win32_OperatingSystem).OSArchitecture
```

These commands respectively show where the Java launcher can be found, VM reporting, and **OS bitness**. If the application uses DLL/JNI, use a tool like `dumpbin /headers` (Visual Studio Build Tools) or a trustworthy PE analysis tool to check **Machine = x86/x64/ARM64** of the DLL.

**Windows x64 supports running some 32-bit applications in separate processes**, but does not allow **an x64 JVM process to directly load an x86 DLL**. That distinction is a critical technical barrier in migration.

## 7. What still runs when moving from a 32-bit to a 64-bit JVM

For typical Java SE applications, many artifacts **remain unchanged**:

- Class files/`.jar` containing program bytecode with no native dependencies.
- Primitive `int` operations remain 32-bit and `long` remains 64-bit per the Java language.
- `String`, collections, concurrency, Streams, IO, and JDBC under standard APIs keep the same logical semantics.
- Class-File API and final/preview/incubator Java features are determined by **JDK version**, not the bitness of the JAR file.
- Code that makes no assumptions about memory addresses/field offsets/hardware alignment is generally easier to migrate.

However, **that does not mean testing is unnecessary**. Speed, footprint, GC, reference width, direct memory, native memory, and shared-library loading can differ.

### 7.1. Why can heap/object footprint change?

HotSpot on 64-bit has different object references and internal pointer representations than a 32-bit process. Many 64-bit HotSpot builds use **compressed oops** and **compact object headers** to reduce footprint; starting in JDK 27, compact headers are enabled by default per **JEP 534**. Still, no fixed ratio can predict whether RAM will increase or decrease.

Things that must be measured:

1. **Live heap bytes** and allocation rate under representative workloads.
2. **Shallow object sizes, field padding, arrays**, and compressed-reference behavior when there are many small objects.
3. **RSS/committed heap/direct memory** relative to RAM and container cgroups.
4. GC pause/throughput, native thread stacks, and thread counts.
5. Data characteristics: whether the app encodes pointer sizes into file/network formats.

**Do not arbitrarily pass `-XX:-UseCompressedOops` or tweak object alignment** to "mimic 32-bit" in production. Doing so can increase RAM usage and cause regressions.

### 7.2. `int` and `long` do not change size when JVM bitness changes

```java
public final class PrimitiveWidthsDemo {
    public static void main(String[] args) {
        System.out.println("int bits = " + Integer.SIZE);
        System.out.println("long bits = " + Long.SIZE);
        System.out.println("char bits = " + Character.SIZE);
    }
}
```

Output on any compliant Java JVM, regardless of bitness:

```text
int bits = 32
long bits = 64
char bits = 16
```

**Java primitive sizes do not depend on CPU architecture.** What can change are **pointer/address length, native structs, object headers, alignment, and how machine code is JIT-compiled**.

## 8. The biggest risk: JNI, C ABI, and 32-bit native libraries

A Java application may look like "pure Java", yet still use native code via JNI, JNA, FFM, image-processing libraries, device drivers, cryptography libraries, codecs, or proprietary binaries.

### 8.1. A JVM cannot load native binaries of a different bitness

```text
Case A — compatible:
  Linux x86-64 JVM (64-bit)
       |
       +--> libdevice.so (ELF 64-bit x86-64)  [loadable if ABI/deps are valid]

Case B — incompatible:
  Linux x86-64 JVM (64-bit)
       |
       +--> libdevice.so (ELF 32-bit x86)     [CANNOT be loaded directly]

Case C — same host, separated processes:
  x86-64 JVM (64-bit) --IPC/network--> x86-32 Helper (32-bit)
                                          |
                                          +--> libdevice.so (ELF 32-bit)
```

In Case B, you may encounter errors like `UnsatisfiedLinkError` or a message about wrong ELF class/ABI. **Cannot be fixed with `--add-opens`, `--enable-preview`, or `-Djava.library.path`** when the root cause is an architecture mismatch.

Priority solutions:

1. **Obtain a 64-bit native library** supported by the vendor for the exact OS/architecture.
2. **Rebuild C/C++/Rust code for 64-bit** with the matching compiler, ABI, and dependencies.
3. If the library can be modified: **audit pointer arithmetic, native struct layout, integer casts, alignment, and callback signatures**.
4. If no 64-bit lib exists: **isolate the device/driver into a 32-bit process** on a supported system and communicate over controlled IPC/network.
5. Evaluate **replacing the device, SDK, or communication protocol** to avoid getting permanently stuck on an old JVM/OS.

### 8.2. Errors commonly arising when recompiling C/JNI

| Error | Typical Cause | Fix |
| --- | --- | --- |
| Passing `void*` into `int` in C | 64-bit pointer gets truncated to 32-bit. | Use native pointer type, or `uintptr_t` when numeric representation is needed; do not cast with bit loss. |
| Storing a pointer in Java `int` | Java `int` is always 32-bit and cannot hold a 64-bit address. | If the API truly must retain a native handle, use `long`/`jlong` with verified conversion; better yet, an opaque handle managed by the library. |
| Incorrect `struct` layout across two ABIs | Alignment/padding and native type sizes differ. | Define an explicit wire format, use fixed-width field types, verify `sizeof`/`offsetof` in native tests. |
| Assuming C `long` is always 64-bit | Linux LP64 and Windows LLP64 differ. | Use `stdint.h` (`int32_t`, `int64_t`, `uintptr_t`) according to actual data. |
| Wrong JNI symbol/signature | Java method and native binary do not match ABI. | Use `javac -h`; check exported symbols/calling conventions. |
| Driver only has x86 `.dll` or i386 `.so` | No native binary compatible with x64 JVM. | Vendor 64-bit SDK, rebuild, or split process. |
| Wrong native struct layout when using FFM | Declared `MemoryLayout` does not match target ABI. | Run integration tests on real OS/architecture; use ABI-aware layouts. |
| Runtime tries `java.library.path` pointing to 32-bit lib | Finds the file, yet the file itself cannot load. | Check bitness with `file`/PE tools and replace the binary. |
| Data files storing raw pointers/endianness | Legacy format tied to process/ABI. | Migrate to a versioned schema with explicit integer widths and byte order. |

**Do not store raw process memory addresses in databases/JSON as stable identifiers.** Even on the same architecture, ASLR, GC, process restarts, and native allocations change addresses.

### 8.3. Native access restrictions remain a separate topic

On JDK 24+, **JEP 472** provides a mechanism to grant permission for restricted JNI/FFM operations via `--enable-native-access`. This is **not** a fix for loading a 32-bit native binary into a 64-bit JVM. An application may simultaneously encounter:

- JNI native access warnings because a module has not been granted permission.
- `UnsatisfiedLinkError` due to incompatible binary/ABI.
- Runtime errors because a library has not been updated for a newer JDK.

Inspect and fix **each cause individually** rather than lumping everything together as "JEP 501 broke JNI".

## 9. Why can't JDK 24 build flags restore the port on JDK 25?

When JEP 501 was implemented in **JDK 24**, a maintainer building OpenJDK on Linux x86 32-bit could see a message from `configure`:

```text
configure: error: The 32-bit x86 port is deprecated
and may be removed in a future release.
```

During the **JDK 24** stage, the option:

```bash
# ONLY FOR UNDERSTANDING HISTORICAL JDK 24 BUILDS.
# NOT recommended for new systems; DO NOT use with JDK 25+.
bash ./configure --enable-deprecated-ports=yes
```

allowed the builder to **acknowledge acceptance of the deprecated port risk** to continue configuring a source tree that still contained the port. It did not make the port stable, nor did it automatically yield a supported production environment.

**Never instruct using `--enable-deprecated-ports=yes` to rebuild HotSpot x86 32-bit from OpenJDK 25/26/27:** JEP 503 **already deleted the port's code/support**, so the JDK 24 configure flag **cannot regenerate** removed components.

Also do not confuse the **`bash ./configure` flag when building the JDK from source** with a **`java` runtime flag**. Someone simply running JARs in production normally **has no reason to use configure**.

### 9.1. Ineffective workarounds

| Proposed Trick | Why It Is Wrong |
| --- | --- |
| `java -d32` or `java -d64` on newer JDKs | Not a valid current option to switch architecture; must install a **JDK executable of the right architecture**. |
| `javac --release 24` then running JAR on JDK 27 x86-32 JVM | `--release` selects bytecode/API target; it **does not create a JVM port**. |
| `-Xint` to emulate 32-bit Zero VM | Only switches execution mode of the current VM; **does not change bitness**. |
| `--enable-deprecated-ports=yes` on JDK 25 | Upstream port was already removed under JEP 503. |
| `--enable-native-access=ALL-UNNAMED` to load x86 DLL into x64 JVM | Native access permission does not fix ABI/bitness mismatch. |
| Running a `linux/386` Docker container on an x64 host expecting Java 27 HotSpot x86-32 | Containers do not supply a removed JVM port; a corresponding image/binary is still required. |
| Downloading an x86-32 JDK from an unclear source | Supply chain risk, lack of patches, and no compatibility guarantee. |

Do not work around a **platform no longer supported upstream** by suppressing warnings or forcing 64-bit JIT flags.

## 10. Recommended migration roadmap: prioritize 64-bit, Zero only as a special option

### 10.1. Step 1 — inventory assets

List:

- Devices/servers: true x86 32-bit CPU or x86-64 CPU running a 32-bit OS?
- JDK/JRE: vendor, version, patch level, `java -version`, and `java.vm.name`.
- Runtime architecture: `os.arch`, ELF/PE binaries, OS, and container image.
- Application: Java classes/JARs, libraries, plugins, service dependencies.
- Native dependencies: DLL/SO, JNI/JNA/FFM, drivers, device SDKs, custom C libraries.
- Operational constraints: uptime, RAM, CPU, device protocols, non-migratable data.
- Security constraints: OS EOL, ability to receive security updates, and device access permissions.

### 10.2. Step 2 — classify cases

| Current System | Priority Direction | Notes |
| --- | --- | --- |
| x86-64 CPU, 32-bit OS, pure Java app | Install/upgrade to **64-bit OS + supported JDK**. | Most Java bytecode can be kept; test persistence, GC, startup, RAM. |
| 64-bit CPU/OS, but 32-bit JDK/JNI | Replace with **64-bit JDK + 64-bit native libraries**. | Audit native ABI, file paths, SDK licensing, startup. |
| Legacy x86 32-bit CPU, app requires regular JDK updates | **Replace hardware/virtualize on 64-bit infrastructure** when feasible. | Check drivers/devices and integration layer latency. |
| Cannot upgrade hardware, SDK is 32-bit only | **Isolate a 32-bit helper** with a clear network/IPC protocol; main Java service runs 64-bit. | Needs a security patch plan for the helper; avoid indefinite dependence. |
| Cannot replace hardware and workload is small | Consider **vendor-supported x86 32-bit Zero VM** as a temporary solution. | Benchmark in reality; verify JDK version/security fixes and native dependencies. |
| New app/no 32-bit constraints | Use **JDK 25 LTS or newer supported JDK on 64-bit**. | Do not design dependencies on the removed x86 32-bit port. |

**Do not recommend "just staying on JDK 24" as a long-term solution**: JDK 24 is non-LTS and JEP 501 already deprecated the port; patch availability and support longevity are lower than maintained alternatives. If keeping an older runtime temporarily during transition, set a deadline, formal risk acceptance, and proper network segmentation/access controls.

### 10.3. Step 3 — run a proof of concept

Instead of changing the entire system at once:

1. Select a **representative service/device** covering all dependency types.
2. Run on a **supported x86-64 JDK**; verify Java version/API compatibility.
3. Upgrade/rebuild required native libraries.
4. Run integration tests against real hardware or high-fidelity mocks.
5. Measure request latency, CPU, RAM, GC pauses, startup, and network/IPC overhead.
6. Test fault recovery, power cycles, process restarts, and rollback.
7. Once the POC passes criteria, roll out across environment groups with canary.

**A Java 24→25/27 upgrade may bring additional JDK changes** such as AOT, Security Manager, native-access warnings, or compact headers. To isolate root causes of incidents, track both **JDK version** and **runtime architecture** instead of attributing every regression to JEP 503.

## 11. Isolating 32-bit drivers from the 64-bit Java process

In many industrial systems, it is the **device driver or SDK** that forces keeping a 32-bit process, not Java business logic. One strategy is to split the proprietary functionality into a **helper service**:

```mermaid
flowchart LR
    A["Java 25+/27 x86-64\nApp / API / business logic"] -->|"IPC / HTTP / gRPC\nversioned schema"| B["32-bit helper process\nsupported infrastructure"]
    B -->|"32-bit Native ABI"| C["Legacy SDK / device driver"]
    B --> D["Logs, health checks,\nsecurity updates"]
    A --> E["TLS / authorization / retry\nobservability"]
```

### 11.1. Minimum requirements for the helper

- **Explicit data protocol**: specify integer widths, endianness, string encoding, and version; never pass raw pointers/struct memory as serialization.
- **Authentication and authorization** for IPC/network; do not expose device endpoints to public networks.
- **Timeouts, retries, and idempotency** to avoid executing control/write commands twice when connections drop.
- **Clear process lifecycle**: start/stop, watchdog/health checks, restart policy, and logging.
- **Maintenance and security fixes**: if the helper must run on an older OS, plan isolation/access restrictions.
- **Measure IPC latency**. For slow device I/O, overhead may be acceptable; for hard real-time control loops, a networked helper may be unsuitable.
- **Future replaceability**: keep the IPC interface independent of 32-bit details so the helper can be replaced with a modern driver when ready.

A 32-bit helper **does not necessarily have to run Java**. If the SDK only provides an x86 32-bit C library, a 32-bit C/C++ helper may be easier to package than finding a maintained x86 32-bit JVM.

### 11.2. When should you not split processes?

If strict latency requirements, complex direct memory sharing, or a proprietary driver that cannot serve multiple clients apply, splitting via IPC can alter semantics. In those cases, discuss with the device vendor and operations team: **upgrading the SDK/driver/hardware** may be safer and more economical than building an intermediary protocol.

## 12. CI/CD and containers: don't test only on a developer laptop

An application building cleanly with `javac` does not mean the image runs on every architecture.

### 12.1. Recommended test matrix

| Item | Linux x86-64 | Windows x64 | Linux AArch64 | Legacy x86 32-bit |
| --- | --- | --- | --- | --- |
| **JDK 25+/27 from supported vendor** | Check | Check | Check | **Do not expect upstream HotSpot x86 32-bit**; Zero only if vendor supplies |
| **Java unit tests** | Yes | Yes if supported | Yes if supported | Only when a viable, maintained runtime exists |
| **JNI/native libraries** | ELF 64-bit x86-64 | x64 DLL | ELF AArch64 | Separate x86 32-bit binary |
| **Device integration** | Yes if device supported | Yes if device supported | Yes if device supported | Test helper/Zero when present |
| **Performance** | JIT/GC baseline | JIT/GC baseline | JIT/GC baseline | Zero may be slower; test budgets |
| **Security/update policy** | Apply | Apply | Apply | Evaluate EOL/vulnerabilities separately |

### 12.2. Artifact architecture and manifest

Distinguish:

- **Pure Java `app.jar`**: typically shared across architectures with compatible JDK/APIs.
- **`app-native-linux-amd64`, `libcodec.so`, `.dll`**: OS/ABI-specific binaries, **not** shared.
- **`jlink` runtime image**: built for a **specific platform**; do not treat as portable like a JAR.
- **OCI container image**: architecture is defined by manifest/image layers; `linux/amd64` **differs from** `linux/386` and `linux/arm64`.
- **Native Image or AOT artifacts**: must be evaluated per tool and platform; **do not extrapolate from bytecode portability**.

Docker diagnostic commands (when Docker is available):

```bash
# Inspect OS/architecture declared in the image.
docker image inspect my-java-image:tag

# After the container starts, verify the JVM INSIDE:
docker exec my-java-container java -version
docker exec my-java-container java -XshowSettings:properties -version
```

Do not run `docker build --platform linux/386` and assume "I now have JDK 27 HotSpot 32-bit": building an image and a **JVM port** are two different things. Use only runtime images with **actual vendor support**, security updates, and the right architecture.

### 12.3. Documenting the compatibility matrix

For every application release, record:

1. `java -version` and **JDK vendor/build** for CI, staging, and production.
2. `os.name`/`os.arch`, runtime bitness (if determinable), and image digest.
3. List of native libraries and the architecture of each file.
4. Java classfile version, minimum supported JDK, and JVM startup flags.
5. Test results for each supported OS/architecture.
6. Performance: startup, p95/p99, CPU, RAM/RSS, GC, and throughput.
7. Vendor/EOL policy for OS, hardware, drivers, and JDK.

A release is not validated just because it "passes `java -version`". **Integration smoke tests, native linkage tests, and real workloads** are required.

## 13. Common misconceptions and how to handle them

| Misconception / Symptom | Accurate Explanation |
| --- | --- |
| "JEP 501 already removed 32-bit x86 in JDK 24." | **False.** JEP 501 **deprecated** the Linux x86 32-bit port in JDK 24; **JEP 503** **removed** it in JDK 25. |
| "JEP 479 and JEP 501 are the same thing." | **False.** JEP 479 removed **Windows** x86 32-bit; JEP 501 deprecated the remaining **Linux** x86 32-bit. |
| "JDK 25 LTS still has the HotSpot x86 32-bit port." | **False** for upstream OpenJDK; JEP 503 removed source/build support. |
| "All 32-bit CPUs are banned from running Java." | No. JEP 503 is the x86-32 port; **Zero** is the remaining path in OpenJDK with compatible builds; other architectures must be assessed separately. |
| "Zero is a JVM with the same JIT performance as the HotSpot x86 port." | No. The Zero interpreter lacks an equivalent HotSpot x86-32 JIT backend; workloads must be measured. |
| "`-Xint` turns a 64-bit JVM into 32-bit Zero." | No. It only selects interpreter mode **of the currently running JVM**. |
| "`javac --release 24` produces an x86 32-bit JAR." | No. `--release` controls bytecode/API level; native architecture belongs to the JVM. |
| "A 64-bit JVM can load a 32-bit DLL/.so in the same process." | Cannot load directly due to ABI/bitness mismatch. |
| "As long as the CPU supports x86-64, 64-bit Java runs on a 32-bit OS." | No. OS/userland and runtime must support 64-bit processes. |
| "Adding `--enable-deprecated-ports=yes` will save JDK 27." | No. That flag was a **JDK 24 source build** workaround; the upstream port was removed in JDK 25. |
| "Java 32-bit integers will become 64-bit after migration." | No. `Integer.SIZE=32` and `Long.SIZE=64` in Java do not depend on JVM bitness. |
| "An x86-64 JDK definitely uses exactly twice the RAM." | No. Object layouts, compressed references, GC, and workload determine memory usage. |
| "If a JNI lib throws `UnsatisfiedLinkError`, add `--enable-native-access`." | Does not fix wrong **ELF/PE architecture**, missing paths, or symbol/ABI errors. |
| "A `linux/386` container will recreate a removed HotSpot port." | No. A genuinely vendor-supported runtime binary is required. |
| "Keeping non-LTS JDK 24 forever is a maintenance solution." | Not sustainable; evaluate patch policy and plan migration to a supported runtime. |
| "With Java 27, every feature speeds up equally on Zero." | No. Feature availability and performance must be tested on the specific VM/port. |

## 14. Verification exercises and knowledge checklist

### 14.1. Exercises

1. Order milestones **JEP 449**, **JEP 479**, **JEP 501**, **JEP 503** chronologically. Explain why JDK 24 both "removed Windows" and "deprecated Linux".
2. State the differences among **port**, **JVM build**, **Java bytecode**, **OS architecture**, and **native library** with a practical example.
3. Run `RuntimeArchitectureProbe` on a supported JVM; record `java.vm.name`, `os.arch`, and comment on the `sun.arch.data.model` property.
4. Compile `PrimitiveWidthsDemo` and explain why `Integer.SIZE` does not change when switching between 32/64-bit JVMs.
5. In a Linux test environment, run `file` on the `java` executable and two `.so` files of different architectures; explain which case can load.
6. Design a migration for an x86-64 CPU with a 32-bit OS: what steps must be taken **before** installing 64-bit Java 25?
7. Design a migration when an industrial machine only has an unsupported **x86 DLL**: compare vendor 64-bit SDK, a 32-bit helper over IPC, and hardware replacement.
8. Explain why **`-Xint` and Zero VM are not the same**, even though both can execute interpreted bytecode.
9. Explain why **`--enable-deprecated-ports=yes`** cannot restore HotSpot x86-32 from upstream JDK 25.
10. Design a CI matrix for a pure Java JAR and a JNI lib on Linux x86-64, Windows x64, and Linux AArch64; specify which artifacts cannot be shared.
11. Write a memory/GC measurement checklist to detect regressions when moving from a 32-bit JVM to a 64-bit JVM; do not predict RAM percentages by guessing.
12. Read the changelog of a target JDK vendor and cite real evidence of whether a **Zero build** exists, its support window, and its security patch policy.
13. Propose a **versioned wire protocol** for a 32-bit helper, specifying how to handle timeouts, auth, endianness, and idempotency.
14. Write a rollback runbook when a device fails to connect after deploying x86-64 Java, prioritizing data safety and avoiding indefinite reuse of unsupported binaries.

### 14.2. Checklist before claiming an application "supports the new JDK"

- [ ] Know that **JEP 501 (JDK 24) only deprecated Linux x86 32-bit**; **JEP 503 (JDK 25) removed it**.
- [ ] Do not expect an upstream **HotSpot x86 32-bit port** in JDK 25–27.
- [ ] Do not assume `Zero` is always available or has equivalent JIT performance.
- [ ] Verify actual **CPU/OS/JVM/native library/container** architectures.
- [ ] Check Java classfile/API compatibility by JDK version, separate from architecture.
- [ ] List all JNI/JNA/FFM native dependencies, SDK drivers, and binary architectures.
- [ ] Have supported **64-bit** native builds or a helper/hardware replacement plan.
- [ ] Test logic, concurrency, GC, performance, and hardware integration.
- [ ] Ensure **64-bit OS/runtime** on target infrastructure, not just a 64-bit-capable CPU.
- [ ] Do not use historical JDK 24 build flags in new deployments.
- [ ] Have policies for support, patches, security reviews, canary rollout, and rollback.
- [ ] Maintain a compatibility matrix by **JDK vendor/build, OS, architecture, and artifact version**.

## 15. Official references and conclusion

### 15.1. Reference sources

- [OpenJDK JEP 501 — Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501): topic of this lesson, **JDK 24** and rationale for deprecating the remaining Linux x86 32-bit port.
- [OpenJDK JEP 503 — Remove the 32-bit x86 Port](https://openjdk.org/jeps/503): **JDK 25** removed the remaining x86 32-bit port.
- [OpenJDK JEP 449 — Deprecate the Windows 32-bit x86 Port for Removal](https://openjdk.org/jeps/449): **JDK 21** deprecated the Windows port.
- [OpenJDK JEP 479 — Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479): **JDK 24** removed the Windows port.
- [Oracle — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24): confirms in JDK 24 **Linux x86 32-bit was the sole remaining port** and was deprecated; mentions Zero after removal.
- [Inside Java — JEP 501 targeted to JDK 24](https://inside.java/2024/12/06/jep501-target-jdk24/): when JEP 501 was targeted to JDK 24.
- [Inside Java — JEP 503 targeted to JDK 25](https://inside.java/2025/04/21/jep503-target-jdk25/): confirms removal in JDK 25.
- [Red Hat — Release Notes for Eclipse Temurin 25, Removed Windows and Linux 32-bit x86 ports](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features): confirms **JEP 503 removed** and **Zero as the only path** on x86 32-bit.
- [Oracle — JDK 27 Installation Guide](https://docs.oracle.com/en/java/javase/27/install/index.html): platform/install prerequisites when using newer runtimes.
- [Oracle — JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html): overview of migration workflow and API/compatibility checks.
- [Oracle — Preparing for Migration, JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html): maintaining tests, JDK dependencies, `jdeps`, and migration strategy.
- [OpenJDK Build Instructions](https://openjdk.org/groups/build/doc/building.html): platform and build configuration; read **for the exact JDK branch** because documentation may not yet reflect removal.
- [OpenJDK Zero Project](https://openjdk.org/projects/zero/): context on the architecture-agnostic interpreter VM.
- [OpenJDK JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): notes when JNI/FFM native linkage changes across platforms.
- [OpenJDK JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): native-access flags **do not** solve 32/64-bit binary issues.
- [OpenJDK JEP 534 — Compact Object Headers by Default](https://openjdk.org/jeps/534): another example of memory layout changes in current JDKs requiring measurement when upgrading to 64-bit.

### 15.2. Conclusion

**Remember:** **JEP 501 in JDK 24 only deprecated for removal the Linux x86 32-bit port**, after **JEP 479** already removed the Windows x86 32-bit port in the same JDK 24 release. **JEP 503 removed the Linux x86 32-bit HotSpot port from OpenJDK starting in JDK 25**, so **JDK 25–27 no longer have that HotSpot port**. **Zero VM** is an interpreter-based execution path that may remain available for x86 32-bit when **an actual build and support exist**, not an equivalent JIT solution or default choice. For systems needing long-term updates, prioritize a **JDK on a supported 64-bit OS/CPU**, verify JNI/DLL/SO/ABI and bytecode portability, and run integration tests on the real runtime; do not use the historical JDK 24 build flag `--enable-deprecated-ports=yes` to restore a removed port on JDK 25+.
