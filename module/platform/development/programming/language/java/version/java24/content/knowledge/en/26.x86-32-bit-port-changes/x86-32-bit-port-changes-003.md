# Distinguishing Windows x86 Removal from Linux x86 Deprecation in JDK 24

## 1. What does this lesson address?

**Java 24** contains two changes that are easily misread as the exact same event:

- **JEP 479 — Remove the Windows 32-bit x86 Port:** **removed** the **Windows x86 32-bit** port from the OpenJDK 24 source code and build system.
- **JEP 501 — Deprecate the 32-bit x86 Port for Removal:** **marked for removal** the **remaining x86 32-bit port, Linux x86 32-bit**, without **deleting it from JDK 24 yet**.

This is a topic in the **32-bit Platform Changes** chapter of the **`JAVA_VERSION_JAVA24`** module. Understanding it accurately matters because **removing a JVM port**, **deprecation warnings**, **ability to run Java bytecode**, **native library architecture**, and **JDK distributor support** are distinct issues.

### Current information (November 2026)

**What happened after Java 24:** **JDK 25 applied JEP 503 — Remove the 32-bit x86 Port**, deleting the source code and build support of the **remaining Linux x86 32-bit port** in mainstream OpenJDK. Therefore, the statement "JDK 24 deprecates Linux x86 32-bit" only describes a **historical Java 24 milestone**, **not the current state of OpenJDK 25–27**.

In the upstream OpenJDK 25+ ecosystem, to run Java on a **32-bit-only x86 CPU**, the remaining option is the architecture-independent **Zero** port, if a suitable build exists; **there is no longer a specialized HotSpot x86 32-bit port**. Some distributors may maintain **custom 32-bit builds** or out-of-tree patches, but this must be verified through the specific vendor's commitments rather than inferred from the name "OpenJDK 25".

> **Scope:** JEPs 479, 501, and 503 concern **x86 32-bit / IA-32**; they do not declare "Java no longer runs on any 32-bit system" and **do not remove Windows/Linux x86-64**. For new systems needing long-term support, choose a supported JDK, such as **JDK 25 LTS on a 64-bit platform**. Java 24 is an older non-LTS release.

## 2. Exact timeline: from JDK 21 to JDK 27

| Version | Windows x86 32-bit | Linux x86 32-bit | JEP and Significance |
| --- | --- | --- | --- |
| **JDK 21** | **Deprecated for removal** | Linux 32-bit port still exists | **JEP 449** specifically deprecates Windows x86-32. |
| **JDK 22–23** | Already warned since JDK 21 | x86-32 port still present upstream | Not yet the removal milestone for Linux x86-32. |
| **JDK 24** | **Removed**: no longer has source/build support | **Deprecated for removal**, port code still present at release time | **JEP 479** removes Windows; **JEP 501** warns on Linux x86-32. |
| **JDK 25** | Already removed since JDK 24 | **Removed** upstream | **JEP 503** removes the remaining x86-32 port. |
| **JDK 26–27** | Not brought back upstream | Not brought back upstream | Main choice is a **64-bit JVM**, or evaluating **Zero/vendor-specific** if forced to stay on x86-32. |

### Why did two JEPs appear together in JDK 24?

**JEP 479** is the stage that **executes the removal** of Windows x86-32 following the warning in JDK 21. **JEP 501** is the stage giving **advance notice** that the remaining Linux x86-32 port will be removed later. The two JEPs have **different targets** and **different levels of change**:

```text
                       JDK 21                    JDK 24              JDK 25
                         │                         │                   │
Windows x86 32-bit       │ JEP 449                 │ JEP 479           │
                         └─ deprecated ────────────┴─ REMOVED ─────────┤
                                                                        │
Linux x86 32-bit                                 JEP 501               │ JEP 503
                                                 deprecated ───────────┴─ REMOVED

Windows x86-64 / Linux x86-64: NOT part of the two removed x86-32 ports.
```

**"Deprecated for removal" does not mean "already removed".** When JDK 24 was released, Linux x86-32 still had its specialized port code even though it was marked as something not to keep relying on. By contrast, Windows x86-32 in JDK 24 **cannot be restored merely by a warning flag** because the implementation was deleted from the main source tree.

## 3. Four conceptual layers that must be distinguished

| Concept | Example | Question to Answer |
| --- | --- | --- |
| **CPU architecture** | x86 32-bit, x86-64/AMD64, AArch64 | Can the CPU execute 64-bit machine code? |
| **Operating system / userland** | Windows 32-bit, Windows 64-bit, Linux i386, Linux x86_64 | Does the OS support 64-bit processes and matching native libraries? |
| **JVM process architecture** | x86 32-bit JVM or x86-64 64-bit JVM | Which architecture was the `java` binary actually built for? |
| **Java bytecode format** | `.class` / `.jar` files, e.g., major version 68 for Java 24 | Is the bytecode compatible with the **Java version** and APIs used? |

### x86-32 differs from x86-64

- **x86-32**, **x86 32-bit**, **IA-32**, **i386/i686**: terms associated with the 32-bit x86 family.
- **x86-64**, **x64**, **AMD64**, **`amd64`**, **`x86_64`**: common names for the 64-bit x86 architecture. **Windows x64 was not removed by JEP 479.**
- **AArch64 / ARM64**: a CPU architecture family **distinct from x86**, though also 64-bit. Not removed by two JEPs that only address x86 32-bit.

On **Windows x64**, the OS can support many legacy 32-bit processes, but that **does not produce an upstream JDK 24 Windows x86-32**. On **Windows 32-bit**, you cannot install a standard x64 JVM and expect it to work: you must upgrade the OS/hardware architecture or select a separately supported vendor/legacy solution.

### Port removal is not a change to the Java Language Specification

`javac` produces **class files**; it does not compile ordinary Java directly into target OS x86 binaries. A `.jar` file using only standard Java SE APIs can run on a Windows x64, Linux x64, or AArch64 JVM **if the runtime version supports the bytecode version and the features the application uses**.

Conversely, when an application bundles **`.dll`**, **`.so`**, native agents, JNI, FFM downcalls, or code using 32-bit address/pointer assumptions, the native portion is **not architecture-neutral**. When migrating from x86-32 to x64, those binaries must be reselected or rebuilt.

## 4. JEP 479: Windows 32-bit x86 was **removed** in JDK 24

### Status before and after

- **JDK 21 — JEP 449:** OpenJDK announced the plan to drop Windows x86-32; building this port became deprecated and required an acknowledgment option if building from source.
- **JDK 24 — JEP 479:** OpenJDK **deleted the source code and build support** for the Windows x86-32 port. This is an **implemented** change, no longer an ignorable warning.

This removal reduces the effort of maintaining platform-specific code, build tools, and the test matrix for a port with dwindling usage. Newer JVM features like virtual threads, FFM, and SIMD can require different implementation branches per architecture; dropping a little-maintained port avoids delaying feature development for modern systems.

### True / false statements

| Statement | Verdict | Explanation |
| --- | --- | --- |
| "Upstream JDK 24 no longer builds Windows x86 32-bit HotSpot." | **True** | JEP 479 deleted the code and build support. |
| "JDK 24 does not run on Windows 64-bit." | **False** | Windows x64 still has matching JDK 24 builds. |
| "`--enable-deprecated-ports=yes` restores Windows x86-32 on JDK 24." | **False** | That build flag mattered while the port still had source code; it does not resurrect deleted code. |
| "Java bytecode programs from Windows x86-32 necessarily require a complete rewrite." | **False** | Pure Java usually migrates cleanly; check JDK/APIs, paths, and native dependencies. |
| "All JDK builds from all vendors permanently ban running 32-bit." | **False** | The JEP applies to upstream; downstream vendors may maintain separate forks. |

### Why shouldn't Windows 32-bit be kept as a new target environment?

As of November 2026, recent OpenJDK releases have already passed these removal milestones; choosing Windows x86-32 for new systems makes it difficult to receive security updates, run CI builds, update C/C++ libraries, and adopt JVM improvements requiring modern CPUs/ABIs. When forced to maintain legacy systems, verify the **actual update contract and support from the vendor**, rather than downloading random 32-bit JDK/binaries of unclear provenance just to get things running temporarily.

## 5. JEP 501: Linux x86 32-bit was only **deprecated** in JDK 24

### How is this different from Windows?

In JDK 24, after removing Windows x86-32, **Linux x86-32 became the last specialized x86 32-bit port** in upstream HotSpot. **JEP 501 did not delete this code immediately**; it marked it for removal and signaled that applications/systems relying on Linux x86-32 needed to plan a platform migration.

For someone **building OpenJDK 24 from source**, configuring Linux x86-32 could report a **deprecated port**; the JEP provided **`--enable-deprecated-ports=yes`** for experimental build scenarios. However, **this flag does not guarantee the build will succeed, does not guarantee correctness/performance, and does not provide long-term security maintenance**.

**Treat the build example below strictly as a historical JDK 24 illustration**, not a recommended upgrade procedure:

```bash
# Illustration of a ./configure option on the OpenJDK 24 SOURCE BRANCH.
# Do not run on JDK25+ hoping to restore the removed port.
bash configure --enable-deprecated-ports=yes --with-target-bits=32
```

The command above **is not a `java`/`javac` flag**, does not automatically install a compiler sysroot or 32-bit libraries, and should not be taken as a complete build recipe. To build x86-32 in that historical context, the environment needed matching 32-bit toolchains, headers, and dependencies, which varied by distro.

### Who does "Deprecated for removal" affect?

- **JVM/OpenJDK port maintainers**: know the port will no longer be maintained upstream and must prepare to update build/test scripts.
- **Linux i386/i686 operations teams**: inventory actual 32-bit machines, supported JDK packages, and the risk of getting stuck when upgrading to 25+.
- **Native library authors**: audit 32-bit pointers, ABI, JNI, and `.so` binaries before moving to Linux x64 or AArch64.
- **Pure Java developers**: mostly need not modify source **because of JEP 501 itself**, yet must test platform, performance, OS dependencies, and Java bytecode level.

**Update note:** As of 2026, saying "Linux x86-32 is only deprecated" is **no longer accurate if speaking about JDK 25–27**: JEP 503 completed the removal step in **JDK 25**.

## 6. JEP 503: the **JDK 25** change that must not be overlooked

**JEP 503 – Remove the 32-bit x86 Port** took effect in **JDK 25**, deleting all source code and build support for the remaining specialized x86 32-bit port, including Linux. This defines the practical upgrade path after Java 24:

```text
                         OpenJDK HotSpot port

            Java 24                          Java 25+
     ┌────────────────────┐           ┌────────────────────┐
     │ Windows x86-32     │           │ Windows x86-32     │
     │   REMOVED          │           │   REMOVED          │
     ├────────────────────┤           ├────────────────────┤
     │ Linux x86-32       │           │ Linux x86-32       │
     │   DEPRECATED       │           │   REMOVED          │
     ├────────────────────┤           ├────────────────────┤
     │ Windows/Linux x64  │           │ Windows/Linux x64  │
     │   AVAILABLE        │           │   AVAILABLE        │
     └────────────────────┘           └────────────────────┘

     If only x86-32 CPU exists: check Zero port or vendor-specific build.
```

### What is the Zero port?

**HotSpot Zero** is an implementation of the JVM that is **architecture-neutral at the port level**, requiring no per-architecture machine code/JIT generator like the HotSpot x86-32 port. It can be a path to run Java on x86 32-bit **when a compatible toolchain and build exist**.

However:

- **Zero is an engineering/compatibility option**, not a performance-equivalent replacement for a JIT-optimized HotSpot x64 Server VM.
- It operates primarily via an **interpreter** (without default JIT optimizations like HotSpot x64); many CPU-bound workloads can be significantly slower.
- Whether Zero binary packages exist for a **specific OS, distro, libc, and Java version** is up to the distributor; do not assert every JDK 25 download includes it.
- Assumptions about GC, native calls, Serviceability Agent, JIT-only options, and performance must be retested on the **specific Zero build**.

**Preferred choice:** Whenever possible, upgrade **OS and hardware to x86-64/AArch64** and use a JDK 25 LTS build (or another suitably supported release). Only evaluate Zero or a vendor-managed 32-bit JDK when **the platform cannot be changed**, a clear SLA/update policy exists, and benchmarks are verified.

### JDK vendor exceptions

JEP 503 represents **upstream OpenJDK** policy. A vendor can maintain private patches and deliver 32-bit builds under contract. For example, **Azul Zulu 25 Release Notes** document the conditional availability of **32-bit bundles** for customers. Therefore, two statements must be separated:

1. **True:** upstream OpenJDK 25 no longer has a **specialized HotSpot x86-32 port**.
2. **Insufficient evidence:** "nobody in the world can run any 32-bit JVM on Java 25+".

A custom vendor build **does not mean** upstream JEP 503 was reversed; you must check the **architecture, VM engine, version, security support, license, and maintenance period** of the actual binary.

## 7. Self-checking environment architecture: OS, JVM, application

Do not draw conclusions just because a machine is advertised as "Intel" or "Windows 64-bit". Check **both the operating system and the Java process**.

### 7.1. Terminal checks

**General for any environment with a JDK:**

```bash
java -version
javac -version
java -XshowSettings:properties -version
```

In the output, look for:

- `java.version`: the running JDK (24, 25, 26...), which may differ from the JDK selected in the IDE.
- `java.vendor`: distributor, helping identify support policies.
- `java.vm.name`: e.g., `OpenJDK 64-Bit Server VM`, or **Zero** on specialized builds.
- `os.arch`: typically `amd64`/`x86_64` for x64, `x86`/`i386` for x86 32-bit. **Do not rely on this string alone to conclude OS/JVM bitness**.
- `sun.arch.data.model`: may show `32`/`64` on HotSpot. This **is not a standard Java SE system property** and may not exist on other VMs.

**Linux:**

```bash
uname -m
getconf LONG_BIT
command -v java
java -version
```

`uname -m` reflects kernel/host architecture; `getconf LONG_BIT` reflects the userspace environment of the `getconf` command, **not necessarily matching the `java` binary architecture**. When analyzing native compatibility, inspect the **exact `java` executable and dependent `.so` files** with the OS's ELF inspection tool or package manager.

**Windows PowerShell:**

```powershell
Get-Command java
java -version
java -XshowSettings:properties -version
Get-CimInstance Win32_OperatingSystem | Select-Object OSArchitecture
```

`Get-CimInstance` provides **OS** architecture info, without guaranteeing the JVM pointed to by `PATH` shares that architecture. If multiple JDKs exist, invoke `java` using the **full path of the target JDK** and verify again.

### 7.2. Self-contained Java program: runtime information inventory

Create the file **`PortDiagnostics.java`**:

```java
public class PortDiagnostics {
    private static void print(String property) {
        System.out.printf("%-22s : %s%n",
                property, System.getProperty(property, "(not exposed)"));
    }

    public static void main(String[] args) {
        System.out.println("Runtime/platform diagnostics");
        print("java.version");
        print("java.vendor");
        print("java.vm.name");
        print("java.vm.version");
        print("os.name");
        print("os.arch");
        print("sun.arch.data.model");

        String model = System.getProperty("sun.arch.data.model");
        if ("32".equals(model)) {
            System.out.println("HotSpot reports a 32-bit data model.");
        } else if ("64".equals(model)) {
            System.out.println("HotSpot reports a 64-bit data model.");
        } else {
            System.out.println("Data model not exposed; inspect JVM binary.");
        }
    }
}
```

**Compile and run with JDK 24** on a **supported architecture**, such as Windows x64 or Linux x64:

```bash
javac --release 24 PortDiagnostics.java
java PortDiagnostics
```

Example **illustrative output** when using an x64 JVM:

```text
Runtime/platform diagnostics
java.version           : 24.0.2
java.vendor            : Eclipse Adoptium
java.vm.name           : OpenJDK 64-Bit Server VM
java.vm.version        : ...
os.name                : Linux
os.arch                : amd64
sun.arch.data.model    : 64
HotSpot reports a 64-bit data model.
```

Actual version/vendor **may differ**. No preview/incubator flags are needed to run this program.

**Limitations of the check:** `sun.arch.data.model` is an implementation detail; `os.arch` may reflect the architecture name reported by the VM. Combine this with binary metadata, vendor packages, and native code loading ability. **Do not assume that a JAR checking itself and printing `64` guarantees all native libraries are 64-bit.**

## 8. Impact on bytecode, JAR/WAR, and backward execution

### Pure Java can still share artifacts

A Java program without embedded native code or architecture-specific APIs can usually be **compiled once into a `.jar`** and run on Windows x64, Linux x64, and AArch64 with a sufficiently new JDK. Bytecode files **do not contain Windows 32-bit HotSpot machine code**.

```bash
# On a JDK24 compiler, emit bytecode targeting Java 24:
javac --release 24 PortDiagnostics.java

# Run on JDK24+ runtimes supporting the right OS/architecture:
java PortDiagnostics
```

**`--release 24` determines the Java API/class file version target**; it **does not** require `java` to be a 32-bit JVM. Java 24 bytecode uses **class file major version 68**; **Java 25 = 69**. A class compiled for Java 25 **cannot run on a Java 24 JVM** if the JVM does not support major version 69, even when both JVMs are x64.

### Items that are not automatically portable

| Application Component | Automatically portable x86-32 → x64? | What must be done |
| --- | --- | --- |
| `.class`, pure Java `.jar` | **Usually yes**, given matching bytecode/API/runtime | Test on target OS, JDK, and configuration. |
| JNI `.dll` on Windows x86-32 | **No** | Obtain **Windows x64** binary with matching ABI, rebuild, and test. |
| JNI `.so` on Linux i386 | **No** | Need `.so` for Linux x86_64/AArch64 matching target ABI. |
| Native agent `-agentpath`/`-agentlib` | **No** | Pick a build compatible with new JVM, architecture, and native access policy. |
| FFM `Linker`/`SymbolLookup` | **Not guaranteed** | Check pointer width, struct layout, calling convention, ABI, and target library. |
| `jlink` custom runtime / `jpackage` app image | **No** | Build new images using JDK and toolchain for target platform. |
| Code using `sun.misc.Unsafe`/memory offsets | **High risk** | Migrate to FFM/`VarHandle`; remove pointer-size assumptions. |

### Common errors when mixing architectures

```text
java.lang.UnsatisfiedLinkError: ... wrong ELF class: ELFCLASS32

java.lang.UnsatisfiedLinkError: ... wrong ELF class: ELFCLASS64

java.lang.UnsatisfiedLinkError: ... Can't load IA 32-bit .dll
on a AMD 64-bit platform
```

These are **illustrative error strings**; actual wording is determined by OS/JVM/vendor. When encountered, verify the **architecture of the Java process itself** and the native library being loaded. **Do not** try to fix them with `--add-opens`, `--enable-preview`, or changing class file bytecode versions: those are **machine code/ABI** errors, not module encapsulation or Java language issues.

## 9. Checking impacts on FFM, Virtual Threads, and Vector API

Removing the x86-32 port helps OpenJDK cut down on platform-specific fallbacks, yet **one cannot conclude a Java 24 feature always brings identical benefits across every CPU**.

### Foreign Function & Memory API (FFM)

FFM has been **final since Java 22 (JEP 454)**. Java 24 provides `Arena`, `MemorySegment`, and `Linker` APIs to work with native memory and functions. When migrating from Linux x86-32 to x64:

- Check `ValueLayout.ADDRESS.byteSize()` against the target JVM's layout; do not hard-code 4 bytes.
- Verify `MemoryLayout.structLayout(...)` matches the target C ABI, including **padding/alignment**.
- Grant native access per JEP 472 policy when calling **restricted** FFM operations; native access permission **does not fix** ABI errors.
- Test actual libraries with boundary values, pointers, callbacks, and native loading failures.

### Virtual threads

Java 24 improves `synchronized` when running virtual threads (JEP 491), but this capability **does not resurrect a Windows x86-32 JVM**. An application's use of Loom does not by itself tell you which CPU/VM is executing. After moving to 64-bit, measure concurrency, I/O, memory, and latency in the target JVM rather than rigidly comparing against an implementation on a removed port.

### Vector API / SIMD

The Vector API in Java 24 is **incubator** (JEP 489) and requires the `jdk.incubator.vector` module; the extent of vectorization support depends on CPU/JIT. `SPECIES_PREFERRED` may choose different lane counts on x86-64 vs. AArch64. **Do not pass `--add-modules` to "fix" a JDK lacking a 32-bit port**; that flag pertains only to incubator modules, not architecture support.

## 10. Upgrade roadmap from remaining x86 32-bit applications

### Step 1 — Inventory the running system

Record at least the following items:

- **OS** and edition/bitness (Windows 32/64-bit, Linux i386/x86_64).
- **CPU** capability for x86-64 (distinct from the currently installed OS).
- **JVM**: Java version, vendor, build, VM name, runtime architecture.
- **Java artifacts**: JAR/WAR, service wrappers, launch scripts, `jlink` images.
- **Native code**: names and architectures of `.dll`/`.so`, JNI/FFM, native agents, and drivers.
- **SLA**: security requirements, JDK releases still receiving updates, window for OS/hardware upgrades.

### Step 2 — Categorize upgrade paths

| Current Condition | Appropriate Path |
| --- | --- |
| Windows x86-32 on hardware with a 64-bit CPU | Upgrade **OS to 64-bit**, install a supported x64 JDK; check drivers/native dependencies. |
| Windows x86-32 on a **32-bit-only CPU** | Formulate a hardware replacement plan; if not yet possible, evaluate a vendor-supported legacy runtime within accepted risk boundaries. |
| Linux i386 on an x86-64 CPU | Upgrade userland/OS to x86-64; standardize on x64 JDK 25 LTS and library packages. |
| Mandatory Linux x86-32 on a 32-bit-only CPU | Review **Zero port** or a downstream JDK with committed support; run real benchmarks, assess feature limits and security updates. |
| Pure Java application, no JNI/FFM | Test deploying the artifact on x64 first; often no source changes are needed solely due to port removal. |
| Application with heavy native dependencies | List ABI/architectures, upgrade libraries, and test every component before canary rollout. |

**Do not choose non-LTS JDK 24 as a long-term answer** simply because Linux x86-32 was only deprecated in JDK 24. That is a historical milestone, not a safe maintenance strategy in late 2026.

### Step 3 — Test on the target JDK before changing source

1. Choose a **still-supported JDK**, such as an official x64 JDK 25 LTS build from an appropriate distributor.
2. Use `java -version` and `PortDiagnostics` to verify JVM/OS.
3. Run **existing Java artifacts** on the new runtime with the same service config and simulated data.
4. If version/API errors arise, **fix only where necessary**, using `jdeps` to check JDK internals and `jdeprscan` when appropriate.
5. If JNI/FFM is present, replace native libraries with matching-architecture builds and verify `--enable-native-access` per JEP 472.
6. Capture GC, CPU, RSS, startup time, throughput, error rate, and tail latency before canary.

### Step 4 — Update build and release

- Select CI runners for **Windows x64, Linux x64**, and AArch64 if the product supports it.
- Distribute **architecture-neutral JARs** separately from **per-OS/CPU native artifacts**.
- Rebuild `jlink`/`jpackage` images; check installers, service wrappers, and OCI container **architecture labels**.
- Do not use old-branch `--with-target-bits=32` or `--enable-deprecated-ports=yes` assuming JDK 25+ will produce HotSpot x86-32.
- Ensure a safe rollback exists if drivers/native libraries or legacy data turn out incompatible.

## 11. Test matrix: separating Java changes from architecture changes

To avoid mixed comparisons, run tests along separate axes:

| Scenario | JVM/OS | Objective |
| --- | --- | --- |
| A — historical baseline | Pre-removal JDK on actual 32-bit Windows/Linux if a supported environment remains | Record functionality and limits of the legacy system; **do not use for new production**. |
| B — Java 24 x64 | JDK 24 Windows/Linux x64 when reproducing JEPs | Confirm Java 24 changes do not depend on the removed x86-32 port. |
| C — target runtime | JDK 25 LTS Windows/Linux x64 | Confirm functionality, performance, security policies, and native libraries. |
| D — alternate architecture | JDK 25+ AArch64 | Test portable code and non-x86 native ABI. |
| E — forced x86-32 retention | Verified **Zero or vendor-specific build** | Assess support scope, performance, security updates; **do not treat as equivalent to x64**. |

Run at least:

1. **Unit/integration tests** and startup/stop flows, shutdown hooks, file/network I/O.
2. **Native loading tests**, FFM callbacks/JNI, drivers, agents, embedded libraries.
3. **Serialization/file format compatibility** and data migrations.
4. **Performance**: CPU, memory, GC, p95/p99 latency, startup; under identical load and comparable machine conditions.
5. **Deployment checks**: Docker/OCI architecture, native library dependencies, and runtime images.
6. **Security/support checks**: JDK security updates, OS lifecycle, signing/patching of native binaries.

**Do not invent numbers like "x64 is N times faster than x86-32"**. When changing CPU/OS/JDK simultaneously, multiple variables shift. Benchmark the exact target workloads and configurations.

## 12. Common errors and misunderstandings

| Symptom / Claim | Real Cause | How to Handle |
| --- | --- | --- |
| "Windows x86-32 was only deprecated in JDK 24." | **False**: JEP 479 **removed** the Windows port in JDK 24. | Distinguish JEP 449 (JDK 21) from JEP 479 (JDK 24). |
| "Linux x86-32 was removed immediately in Java 24." | **False**: JEP 501 **deprecates** the Linux port in JDK 24. | Clear up the confusion; note JEP 503 **JDK 25** removed it. |
| "Linux x86-32 still has specialized upstream support on JDK 27." | **False**: JEP 503 completed in JDK 25. | Move to 64-bit or evaluate Zero/vendor fork. |
| "Windows x64 was also removed because it says x86." | Confusing IA-32 with AMD64/x86-64. | Verify the JDK build is **Windows x64**. |
| "Just setting `--enable-deprecated-ports=yes` gives JDK 24 Windows x86-32." | The source port was already deleted. | Cannot be re-enabled by configuration; upgrade OS/architecture or use a vendor path. |
| "Using `javac --release 24` generates a Windows 32-bit binary." | `--release` only selects the Java API/class file target. | Use the proper JVM/runtime image for the target architecture; distribute native files separately. |
| "`java.version` is 25, so it must be 64-bit." | A vendor may offer a specialized 32-bit Java 25 build. | Check `java.vm.name`, binary architecture, and vendor support. |
| "`os.arch=amd64` suffices to prove every JNI library is compatible." | A library could still be x86-32. | Inspect ELF/PE binaries and architectures of both `java` and native libs. |
| `UnsatisfiedLinkError` with `ELFCLASS32` | Using a Linux 32-bit `.so` inside a 64-bit JVM. | Replace with an `.so` of matching ABI/architecture. |
| `UnsupportedClassVersionError` after JDK upgrade/downgrade | Running JVM does not support the `.class` version. | Check major version, `--release`, and toolchain; do not blame JEP 479. |
| "Zero VM is always as fast as HotSpot x64." | Zero lacks the same JIT/platform optimizations. | Use only after benchmarking and constraint evaluation. |
| "JEP 501 bans all 32-bit Java platforms." | The JEP targets **32-bit x86**, not all architectures broadly. | Read the exact JEP scope and vendor supported-platform list. |

## 13. Practical exercises and comprehension check

### Exercise 1 — Classify the right JEP

A team running **Windows x86 32-bit** on JDK 21 wants to upgrade to JDK 24 while continuing to self-build a HotSpot Windows x86-32. Can they simply add `--enable-deprecated-ports=yes`?

**Answer:** **No.** JDK 21 already deprecated the Windows port under **JEP 449**; JDK 24 **JEP 479 deleted the implementation**. A deprecated-build flag cannot restore code that no longer exists.

### Exercise 2 — Linux in JDK 24

A 2025 document states "Linux x86-32 in Java 24 still exists but is deprecated". True or false?

**Answer:** **True for JDK 24** under **JEP 501**, but **outdated if asserting JDK 25+ status** because **JEP 503** removed that port.

### Exercise 3 — Reading an environment report

A machine returns:

```text
os.name = Windows 11
os.arch = amd64
java.vm.name = OpenJDK 64-Bit Server VM
sun.arch.data.model = 64
```

**Question:** Is it affected by "no longer having the Windows x86-32 port"?

**Answer:** **Not directly**. The machine is using a Windows x64 JVM, not the removed Windows x86 32-bit port. Other JDK changes and native libraries still need checking.

### Exercise 4 — Two different error types

After moving an app to JDK 25 x64, one module reports `UnsupportedClassVersionError`, while another reports `wrong ELF class: ELFCLASS32`. Do they share the same cause?

**Answer:** **No**. The first relates to **class file version / JDK runtime**; the second relates to a **32-bit native ELF loaded into a 64-bit process**. Their fixes differ.

### Exercise 5 — Keeping a 32-bit-only CPU device

An industrial Linux device only has an i686 CPU and cannot undergo a hardware upgrade. Can Zero on JDK 25 be treated as a drop-in replacement for HotSpot x86-32?

**Answer:** You may **evaluate Zero** if a suitable build exists, but **do not treat it as equivalent** in performance, native/JIT/GC support, and maintenance. Vendor SLA, real measurements, and system safety policies are required.

### Pre-deployment checklist

- [ ] Distinguish **JDK 21 JEP 449**, **JDK 24 JEP 479/501**, and **JDK 25 JEP 503**.
- [ ] Remember **Windows x86-32 removed in JDK 24**, **Linux x86-32 deprecated in JDK 24, removed in JDK 25**.
- [ ] Do not confuse **x86-32** with **x86-64/amd64/x64**.
- [ ] Verify **JDK version, vendor, OS, and JVM bitness**, without relying on a single system property.
- [ ] Keep **Java bytecode portability** separate from **native binary ABI compatibility**.
- [ ] Rebuild `.dll`/`.so`/native agents/jlink images for the target OS and architecture.
- [ ] Do not use JDK 24 deprecated-port configuration flags as a JDK 25+ deployment path.
- [ ] If x86-32 is mandatory, verify Zero/vendor build and **actual security updates**.
- [ ] Run integration tests, native tests, p95/p99/GC, deployment, and rollback on x64.
- [ ] Prioritize a **supported** JDK; do not stay on non-LTS JDK 24 just to cling to the Linux x86-32 port.

## Official and currently applicable references

1. [OpenJDK — JEP 449: Deprecate the Windows 32-bit x86 Port for Removal](https://openjdk.org/jeps/449): milestone deprecating **Windows x86-32 in JDK 21**.
2. [OpenJDK — JEP 479: Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479): deletes source code and build support for **Windows x86-32 in JDK 24**.
3. [OpenJDK — JEP 501: Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501): marks **Linux x86-32** — the remaining x86-32 port — in **JDK 24**.
4. [OpenJDK — JEP 503: Remove the 32-bit x86 Port](https://openjdk.org/jeps/503): removes the remaining x86-32 port starting in **JDK 25**.
5. [Oracle — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24): confirms both **JEP 479** and **JEP 501** in the same Java 24 release.
6. [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): describes Java 24 source/build changes and platform limits.
7. [OpenJDK — Building the JDK (JDK 24 Updates branch)](https://github.com/openjdk/jdk24u/blob/master/doc/building.md): historical x86-32 build context; do not use as guidance for JDK 25+ branches.
8. [Inside Java — What's New in Java 25 in 2 Minutes](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/): confirms **JEP 503** shipped in Java 25.
9. [Red Hat — OpenJDK 25: Deprecated and Unsupported Capabilities](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features): Windows/Linux x86-32 removal and Zero option when 32-bit CPUs remain.
10. [Oracle — JDK 24 Installation Guide for Windows](https://docs.oracle.com/en/java/javase/24/install/installation-jdk-microsoft-windows-platforms.html) and [Linux](https://docs.oracle.com/en/java/javase/24/install/installation-jdk-linux-platforms.html): distributed 64-bit binaries.
11. [Azul — Azul Zulu 25 Release Notes](https://docs.azul.com/core/pdfs/25-ga/azul-zulu-ca-release-notes-25-ga-rev1.0.pdf): example of a distributor offering specialized 32-bit services despite upstream JEP 503 port removal.
