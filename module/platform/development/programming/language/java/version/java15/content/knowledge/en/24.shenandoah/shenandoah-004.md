# Shenandoah Support Across JDK Distributions, Operating Systems, and Architectures

> **Parent topic: Shenandoah · Java 15 context.** Shenandoah is a HotSpot garbage collector aimed at **low pause times** by performing much of its GC work concurrently with the application. **JEP 379 made Shenandoah a production feature in JDK 15**; however, having a feature in OpenJDK source code **does not mean it is present in every JDK binary, every JVM engine, or every OS/CPU combination**. When deploying, the exact question is: **“Can the JDK running inside this exact container/machine start up and actually select Shenandoah?”**

**Version note:** Java 15 is the historical milestone of the feature, not a recommendation to deploy an end-of-life JDK 15. This lesson prioritizes Java 17+ and modern LTS releases, clearly separating baseline Shenandoah from **generational Shenandoah standardized in JDK 25 (JEP 521)**. Do not rely on old experimental options or outdated platform tables.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **Java language/API version**, **JVM implementation**, **JDK distribution/vendor**, **OS**, **CPU architecture**, and **native build configuration**.
2. Explain why the same `java -XX:+UseShenandoahGC` command can succeed on one Temurin/Zulu/Corretto build yet fail on another distribution, even when both report `openjdk version "25..."`.
3. Know the milestones: production Shenandoah in **JDK 15**; mainstream OpenJDK on JDK 17/21/25; generational Shenandoah in **JDK 25**, which may still need **explicit** activation.
4. Interpret OS/architecture support tables accurately: Linux, Windows, macOS, and architecture ports have **different testing levels**, and not every artifact shares the same matrix.
5. Know that **x86_64/amd64** and **AArch64/arm64** are common architectures, while PPC64/RISC-V depend on ports and builds; **OpenJDK 25 removed the 32-bit x86 port (JEP 503)**.
6. Use startup commands and GC logging to prove Shenandoah is actually active rather than guessing from OS name or vendor.
7. Run three Java 17+ programs to verify support in the current runtime, exercise a workload, and probe multiple JDK binaries uniformly.
8. Troubleshoot `Unrecognized VM option`, `Shenandoah GC is not supported on this platform`, JVMs without the GC, PATH vs JAVA_HOME mismatches, multi-arch containers, or `jlink` custom runtimes.
9. Set up smoke tests in CI/deployment to avoid silently falling back to a GC different from what was benchmarked.
10. Evaluate actual performance and platform operations without equating “supported” with “always fastest” or “commercially supported by vendor.”

## 2. “Is Shenandoah supported?” is a multi-layered question

A Java application may run fine even when Shenandoah is unavailable. Distinguish these layers:

| Layer | Question to check | Example |
| --- | --- | --- |
| **Java version** | Does the JDK release include source code for the feature/mode? | JDK 15 has production Shenandoah; JDK 25 has generational mode |
| **JVM implementation** | Is this HotSpot with Shenandoah or a different VM? | HotSpot, OpenJ9, and GraalVM Native Image are different runtimes |
| **JDK vendor/distribution** | Did the vendor build/package Shenandoah? | Azul Zulu, Eclipse Temurin, Corretto, and Oracle builds have different policies |
| **OS** | Is the native OS port of the runtime/GC available? | Linux, Windows, macOS; do not infer solely from `os.name` |
| **CPU architecture** | Are barriers and GC code implemented/tested on this architecture? | x86_64, AArch64, PPC64, RISC-V |
| **Actual artifact** | Did the running JDK/JRE/container image enable the GC at build time? | A slim image or custom build can differ from desktop packages |
| **Runtime flags** | Are collector/mode flags enabled without being overridden? | `-XX:+UseShenandoahGC` and corresponding mode |
| **Operational support** | Does GC actually start, run cycles, and meet SLOs? | `Using Shenandoah` log, GC MXBeans/JFR, benchmark under load |
| **Vendor support policy** | Are patches/security fixes/SLAs provided for that combination? | Check each vendor's support lifecycle page |

**Practical formula:**

~~~text
JDK name or version ──X──> Not enough to prove Shenandoah exists

Exact runtime binary
  + VM implementation
  + JDK build flags
  + OS + architecture
  + collector/mode options
  + successful startup
  + log/management metrics confirming selected GC
        ↓
Conclusion: Shenandoah is available in THAT SPECIFIC ENVIRONMENT
~~~

A “Supported” checkbox on a website might apply to another JDK line/version/OS/architecture. Some builds support standard Shenandoah mode without supporting **generational**. “Can start up” also **does not mean benchmarked and meeting SLOs**.

## 3. Version milestones still relevant when reading current docs

| Milestone | Correct interpretation | Current application |
| --- | --- | --- |
| **JDK 15 · JEP 379** | Shenandoah became a production feature in OpenJDK/HotSpot | `-XX:+UseShenandoahGC` is the production collector flag when the build includes it |
| **JDK 17 LTS** | Shenandoah exists in many modern HotSpot LTS builds | Verify the exact artifact; not every Java 17 binary includes it |
| **JDK 21 LTS** | Continues to be maintained in supporting HotSpot builds | Suitable for comparing apps already on JDK 21; keep patches current |
| **JDK 24** | Generational Shenandoah was historically experimental | **Do not treat historical experimental flags as general guidance** |
| **JDK 25 · JEP 521** | Generational Shenandoah completed as a standard JDK feature | Can select `-XX:ShenandoahGCMode=generational` on supporting HotSpot builds |
| **JDK 25 · JEP 503** | Mainline OpenJDK 32-bit x86 port removed | Do not claim mainline JDK 25 x86 32-bit builds still have Shenandoah |
| **JDK 26/27 and later** | Vendors may change support/defaults/options per release | Read release notes and verify directly; **do not guess from prior versions** |

**Important:** JDK 25 having generational Shenandoah **does not mean generational is always the default mode**. Per JDK 25/27 command-line docs, Shenandoah's default mode is typically `satb` (single-generation), while `generational` must be explicitly enabled when desired:

~~~bash
# JDK 25+ HotSpot build supporting generational Shenandoah:
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc=info -version
~~~

This command **tests the requested mode on a JDK 25+ build**, not a command guaranteed to work on every JDK 17/21/24. For older releases and vendor backports, consult that exact build's documentation instead of blindly applying JDK 25 flags.

**`-XX:+UnlockExperimentalVMOptions` is not needed to enable production Shenandoah in JDK 15+**, and do not use experimental-era instructions as though they were still standard configuration.

## 4. JDK distributions: same bytecode, not the same GC set

### 4.1. Why do vendors determine availability?

OpenJDK is the upstream source and reference project; each distributor may:
- Build a HotSpot VM with or without the Shenandoah component via build configuration.
- Ship runtimes for different OS/CPUs with varying testing and support levels.
- Backport/fix Shenandoah bugs into LTS branches per their own policies.
- Ship a non-HotSpot VM engine, or a **native image** binary that does not use HotSpot GC.
- Package minimal JREs/custom runtimes with components and operational policies different from full JDKs.

Therefore **`java --version` tells only part of the story**. To know if Shenandoah is present, **launch the JVM with Shenandoah's flag and inspect logs/GC beans**.

### 4.2. Commonly encountered distributions

This table provides **orientation for asking the right questions**, not a guarantee for every version/SKU/platform:

| Distribution / VM | Notable Shenandoah status | Pre-deployment check |
| --- | --- | --- |
| **Red Hat build of OpenJDK / Fedora OpenJDK** | Red Hat heavily contributes to Shenandoah; many Red Hat/Fedora builds include support | Exact package, patch level, OS/CPU, and support contract |
| **Eclipse Temurin (HotSpot)** | Many modern HotSpot OpenJDK builds provide Shenandoah | Verify exact Temurin version/arch/JRE-vs-JDK; smoke test on deploy |
| **Azul Zulu** | OpenJDK Shenandoah docs list Zulu supporting Shenandoah from corresponding 11u builds; modern JDKs can run it | Verify exact Zulu JVM and OS/CPU; do not equate Zulu with another JVM |
| **Amazon Corretto** | Per OpenJDK Shenandoah wiki, Corretto 11.0.9+ builds support it on many builds | Verify exact Corretto image, Amazon Linux/container architecture |
| **BellSoft Liberica** | Liberica docs describe Shenandoah as a collector provided across many platforms | Exact Liberica edition/version, OS, arch, flags |
| **SapMachine** | Shenandoah project notes support starting with SapMachine 17 | Verify specific artifacts and lifecycle |
| **Oracle JDK / Oracle-provided OpenJDK builds** | OpenJDK Shenandoah wiki notes Oracle **does not package Shenandoah** in their builds, even though Java man pages document general HotSpot flags | **Do not infer from general docs that current Oracle binaries have Shenandoah**; test the exact binary |
| **IBM Semeru / Eclipse OpenJ9** | OpenJ9 uses its own GC policies, not equivalent to HotSpot Shenandoah | Read OpenJ9 GC docs; do not apply HotSpot `UseShenandoahGC` |
| **GraalVM Native Image** | Native executables have memory management distinct from HotSpot VM; launcher `-XX:+UseShenandoahGC` does not automatically apply to native image | Choose collector/runtime per Native Image docs, not Java source version |
| **Custom builds / jlink runtimes / Docker images** | Collector availability depends on the native VM binary actually bundled | Verify exact image digest/binary after packaging and inside running container |

This list is **not a vendor ranking or licensing whitelist**. “Has Shenandoah” statements on wikis may be updated or constrained by build. For production decisions, rely on vendor support statements and smoke tests in the **final deployment environment**.

### 4.3. Trap: “Oracle Java docs list the option so Oracle JDK must have it”

Java command-line documentation describes HotSpot capabilities and syntax generally, including `-XX:+UseShenandoahGC`. However, Oracle-provided binaries may **omit Shenandoah at build time**. Java documentation and websites may also use “OpenJDK” for both the source project and a vendor's build.

Thus, the following two statements **are not equivalent**:

~~~text
"OpenJDK source tree contains Shenandoah code."
"Exact /opt/java/bin/java binary includes and can run Shenandoah."
~~~

Only a startup test, GC initialization log, and vendor policy can verify the actual binary.

### 4.4. HotSpot and OpenJ9 do not share JVM flags

`-XX:+UseShenandoahGC` is an option for HotSpot builds that include Shenandoah. OpenJ9 has its own **GC policies** (`gencon`, `balanced`, `optthruput`, etc., depending on version).

An identical Spring/Quarkus or Java SE app can run on both HotSpot and OpenJ9, yet:
- There is no reason to expect `-XX:+UseShenandoahGC` to work on OpenJ9.
- Never rename `gencon` to “Shenandoah” just because both aim to reduce pauses.
- Logs, command-line monitoring, and default collectors differ.

Thus **VM implementation** is a dimension independent of “vendor supports Java 21” or “OS supports Java.”

## 5. Operating systems: Linux, Windows, macOS, and portability boundaries

### 5.1. How to read the OpenJDK Shenandoah platform overview

The OpenJDK Shenandoah wiki describes the **priority/testing tier** of OS ports:
- **Linux:** Primary target, continuously tested in the project.
- **Windows:** Secondary target, continuously tested.
- **macOS:** Additional port, community-tested.

This describes the **OpenJDK Shenandoah project/ports**, **not** a guarantee that every binary on that OS includes it. For instance, a vendor might ship Java 25 for macOS ARM64 without building Shenandoah into that artifact, or a minimal Linux image might bundle a native JVM lacking the collector.

For less common OSes, do not cite historical port lists to claim current production platform support. Mainline JDK support evolves per JEP/OS lifecycles; check **OS port + CPU port + specific build**.

### 5.2. Linux

Linux is the most common environment for running Shenandoah in cloud/containers. However:
- Support varies across Linux x86_64, aarch64, ppc64le, riscv64, and other architectures.
- `glibc`/`musl`, kernel, native toolchain, and vendor packaging affect artifacts.
- A container may run **Linux userspace** on a CPU architecture different from the CI build host.
- cgroup CPU quotas/memory limits can alter latency behavior even when GC runs.
- Docker images `openjdk:...`, `eclipse-temurin:...`, and `amazoncorretto:...` differ; **the image tag is not proof Shenandoah is selected**.

**Verify directly inside the container**, not only on the host:

~~~bash
# Inside the actual container:
java -version
java -XX:+UseShenandoahGC -Xms64m -Xmx128m \
     -Xlog:gc=info -version

# Observe "Using Shenandoah" and exit code 0 if the build supports it.
~~~

Check the image digest, base image, native architecture, final startup flags, and dependencies in the container runtime.

### 5.3. Windows

Shenandoah has a Windows port in OpenJDK, and **was verified with Java 17+ programs on Windows 11, Azul Zulu JDK 24 x64** in this lesson. Still, you cannot assume:
- Every Oracle/HotSpot/JDK Windows build includes Shenandoah.
- Windows x64 and Windows ARM64 share the same native code.
- A JRE embedded inside an app is the same binary as the `java` run in a terminal.

Typical Windows paths contain spaces (`C:\Program Files\...`). In PowerShell, use the **call operator `&`**:

~~~powershell
$java = "C:\Path\To\jdk\bin\java.exe"
& $java -version
& $java -XX:+UseShenandoahGC -Xms64m -Xmx128m -Xlog:gc=info -version
~~~

**`C:\Path\To\jdk\bin\java.exe` is an illustrative path and must be replaced with an existing file.** Windows shells and process managers may apply separate environment/GC flags; inspect the service's actual command rather than only testing a user PATH.

### 5.4. macOS (Intel and Apple Silicon)

macOS has JDK binaries for **x86_64** and **aarch64/arm64 (Apple Silicon)** from many vendors, yet:
- The label `macOS` alone does not state the architecture.
- A Terminal running under Rosetta may invoke an x64 JDK while a service runtime uses an ARM64 JDK (or vice versa).
- Shenandoah support must be verified on the **actual JVM binary/arch**, not merely inferred because a vendor ships Java for Apple Silicon.
- Being supported on the host/chip does not mean the vendor tests Shenandoah under the same SLA.

Run `java -version`, `uname -m`, and smoke test `-XX:+UseShenandoahGC` in the exact shell/process context.

### 5.5. An OS supported by the JDK does not guarantee the GC is supported

A JVM built for an OS may run G1/Serial/Parallel without having Shenandoah because the collector requires **native/architecture-specific barrier code**. Conversely, upstream may have a port while a vendor chooses not to build/ship it.

Separate these five items:
1. **Java supports the OS**.
2. **HotSpot supports the OS/CPU combination**.
3. **Shenandoah is built into HotSpot**.
4. **The runtime collector/mode works in the target environment**.
5. **The vendor commits support for using that collector**.

## 6. CPU architectures: x86_64, AArch64, PPC64, RISC-V...

### 6.1. Why does Shenandoah need architecture-specific code?

Shenandoah relies on **barrier mechanisms**, JIT/compiler code generation, and fast paths around object references to stay correct while application and GC run together. Key parts depend on CPU architecture and the HotSpot port:
- Instruction set / atomic operations and memory ordering.
- Read/write barriers in the interpreter/JIT.
- Safe instructions when relocating/updating references.
- Code emitted by C1/C2 and runtime stubs.
- Verification of the CPU/OS port, ABI, and memory model.

You cannot simply recompile Java classes for a new architecture to obtain full Shenandoah support. Native code and testing for that CPU are required.

### 6.2. Architecture status per OpenJDK Shenandoah wiki

| Architecture | Upstream Shenandoah orientation | Current considerations |
| --- | --- | --- |
| **x86_64 / amd64** | Primary target, continuously tested | Very common on Linux/Windows/macOS Intel, though vendor builds still require verification |
| **AArch64 / arm64** | Primary target, continuously tested | Common on Linux ARM servers and macOS Apple Silicon; ensure binary arch matches |
| **PPC64 (e.g. ppc64le)** | Secondary / community-tested port | Depends on JDK vendor/version/OS artifact |
| **RISC-V 64 (riscv64)** | Secondary / community-tested port upstream | Depends on port maturity and actual binary; smoke test required |
| **x86 32-bit (i386/ia32)** | Mentioned in port history | **Do not use old tables to assume JDK 25+ support: JEP 503 removed the mainline 32-bit x86 port** |
| **ARM32** | Wiki describes as work in progress | Do not treat as production-supported without artifact evidence |
| **s390x** | Shenandoah wiki overview lists as unsupported | A JDK running on IBM Z **does not** imply Shenandoah is present |
| **SPARC and legacy ports** | Still mentioned in some historical docs | Exclude from modern deployment matrices once mainline/OS ports are discontinued |

**Note:** This table reflects upstream descriptions alongside recent JEP changes, **not a compatibility certificate for every JDK 25/26/27 build**. When a vendor provides Linux s390x or AIX ppc64 binaries, for instance, that **does not directly** mean Shenandoah works there. Test the corresponding native GC implementation.

### 6.3. `os.arch` is not a proof of support

Java may print:

~~~text
os.arch=amd64    (some Windows/x64 JVMs)
os.arch=x86_64  (some Linux/x64 JVMs)
os.arch=aarch64 (some ARM64 JVMs)
~~~

This is the runtime's architecture label; it contains no information about:
- Whether Shenandoah was compiled in.
- Whether native code for this architecture is complete.
- Whether CPU/OS feature requirements are met.
- Whether the vendor supports it on this architecture.

Use `System.getProperty("os.arch")` for **environment diagnostics**, not to conclude support.

## 7. Minimal test: confirming the collector actually runs

**Standard procedure on a modern supporting HotSpot:**

~~~bash
# 1) Verify the exact binary being invoked:
java -version

# 2) Ask HotSpot to start with Shenandoah:
java -XX:+UseShenandoahGC -Xms64m -Xmx128m \
     -Xlog:gc=info -version
~~~

When successful, the GC log may contain a line like:

~~~text
[...][info][gc] Using Shenandoah
~~~

`[...]` represents JVM-dependent timestamps/decorations, **not fixed stdout**. Check the **exit code** as well: startup may print an error message and return a non-zero exit code.

### 7.1. Meaning of the flags

| Flag | Meaning |
| --- | --- |
| `-XX:+UseShenandoahGC` | Requests Shenandoah when supported by the VM build |
| `-Xms64m` | Initial/min heap setting in the smoke test |
| `-Xmx128m` | Max heap in the smoke test; merely a test value |
| `-Xlog:gc=info` | Displays GC startup logs to verify the collector |
| `-version` | Prints version info and exits; checks startup without benchmarking |
| `-XX:ShenandoahGCMode=generational` | Requests generational mode on **supporting JDK 25+ builds** |

**Never use `-XX:+IgnoreUnrecognizedVMOptions` to “guarantee startup.”** It can mask missing flags in the JVM; the program appears to enable Shenandoah while actually running a different GC, invalidating benchmarks and altering latency behavior.

### 7.2. Observable errors

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `Unrecognized VM option 'UseShenandoahGC'` | Binary/VM does not recognize this flag | Check JVM implementation and vendor/build; do not guess flag names |
| `Shenandoah GC is not supported on this platform` | CPU/OS architecture path rejected | Choose a build supporting that architecture or a different collector |
| “GC not included/available” error | Vendor build omitted the collector | Replace artifact with a HotSpot build containing Shenandoah |
| Exit code 0 but no Shenandoah in logs | Wrong Java binary invoked, flag overridden, or logging not enabled properly | Check `Using Shenandoah`, MXBeans, and startup config |
| `Unrecognized VM option ShenandoahGCMode=generational` | JDK too old, lacks mode, or different vendor build | Use only on supporting JDK 25+; check release docs |
| `Could not reserve enough space ... heap` | Insufficient memory/virtual address space/container limit | Check memory limits, heap flags, OS/cgroup |
| VM options conflict error | Multiple collector flags enabled | Select only one GC; inspect scripts/`JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS` |
| Works on host but fails in container | Different base image/JDK/arch or quota/security settings | Test directly inside the deployed image and pin its digest |
| Local `java` differs from service `java` | PATH/JAVA_HOME/IDE/runtime launcher points elsewhere | Record absolute java path and the service's startup command |

Start from the **actual error reported by the JVM**; do not blame every failure on missing Shenandoah. Excessive `-Xmx`, permissions, unsupported OS/JDK options, and environment misconfigurations are separate causes.

## 8. Example 1 — Java 17+ self-probing support on the current runtime

This program checks:
1. JDK feature version, VM/vendor name, OS, and CPU architecture.
2. The **`java` executable path of the running runtime** via `java.home/bin/java`.
3. Launches **a child JVM** with `-XX:+UseShenandoahGC`.
4. The child JVM inspects `GarbageCollectorMXBean` to confirm the active collector name includes Shenandoah.
5. The parent prints `SUPPORTED` only when the **child JVM exits with code 0** and the real collector was selected.

This is stronger than simply checking `System.getProperty("java.vm.name").contains("HotSpot")`. The support result still applies only to the exact binary/JVM tested, not all binaries from that vendor.

### 8.1. Complete code — `ShenandoahSupportProbe.java`

~~~java
import java.io.IOException;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;

public class ShenandoahSupportProbe {
    static boolean selected() {
        return ManagementFactory.getGarbageCollectorMXBeans().stream()
                .map(GarbageCollectorMXBean::getName)
                .anyMatch(name -> name.toLowerCase(Locale.ROOT)
                        .contains("shenandoah"));
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && "--child".equals(args[0])) {
            System.out.println("childSelectedShenandoah=" + selected());
            return;
        }
        boolean windows = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("windows");
        Path java = Path.of(System.getProperty("java.home"), "bin",
                windows ? "java.exe" : "java");
        String classPath = System.getProperty("java.class.path");

        System.out.println("feature=" + Runtime.version().feature());
        System.out.println("vmName=" + System.getProperty("java.vm.name"));
        System.out.println("vmVendor=" + System.getProperty("java.vm.vendor"));
        System.out.println("os=" + System.getProperty("os.name"));
        System.out.println("arch=" + System.getProperty("os.arch"));

        List<String> command = List.of(java.toString(),
                "-XX:+UseShenandoahGC",
                "-Xms64m", "-Xmx128m",
                "-cp", classPath,
                ShenandoahSupportProbe.class.getName(), "--child");
        Process process = new ProcessBuilder(command)
                .redirectErrorStream(true).start();
        String output;
        try (var input = process.getInputStream()) {
            output = new String(input.readAllBytes(),
                    StandardCharsets.UTF_8);
        }
        int exitCode = process.waitFor();
        boolean supported = exitCode == 0
                && output.contains("childSelectedShenandoah=true");
        System.out.println("probeExitCode=" + exitCode);
        System.out.println("shenandoahActuallySelected=" + supported);
        System.out.println("supportStatus=" +
                (supported ? "SUPPORTED" : "UNAVAILABLE"));
    }
}
~~~

**Compile and run (Java 17+ with `java.management`):**

~~~bash
javac --release 17 -encoding UTF-8 ShenandoahSupportProbe.java
java ShenandoahSupportProbe
~~~

**Stdout observed on Windows 11 x64 / Azul Zulu OpenJDK 24.0.2 HotSpot:**

~~~text
feature=24
vmName=OpenJDK 64-Bit Server VM
vmVendor=Azul Systems, Inc.
os=Windows 11
arch=amd64
probeExitCode=0
shenandoahActuallySelected=true
supportStatus=SUPPORTED
~~~

Values of `feature`, `vmName`, `vmVendor`, `os`, and `arch` may differ on other machines. Most importantly:
- `probeExitCode=0`: the child JVM started and terminated cleanly.
- `shenandoahActuallySelected=true`: the child JVM's GC MXBean reported Shenandoah.
- `supportStatus=SUPPORTED`: the program combines **exit status** and **actual collector selection**, not merely vendor name.

When unsupported, output typically has a non-zero `probeExitCode`, `shenandoahActuallySelected=false`, and `supportStatus=UNAVAILABLE`. Exact exit codes are **not fixed across JVMs/OSes**.

### 8.2. Probe limitations and production improvements

- The probe expects a **`java` executable** at `java.home/bin/java`. A custom runtime image may have a different layout or restricted process-spawning permissions.
- On JDKs with separate GC modes, the probe checks **baseline Shenandoah**, **not** JDK 25 generational mode. To test that mode, add its flag and verify actual logs/startup.
- `getGarbageCollectorMXBeans().getName()` is implementation-provided; on vendor/custom VMs, use the **GC initialization log** as corroborating evidence.
- The program reads all subprocess output for simplicity; in a production test harness, enforce timeouts and output limits to prevent hanging or OOM if the child misbehaves.
- The child JVM can be affected by `JAVA_TOOL_OPTIONS`, container policies, or environment flags; run inside the true production environment.
- Successful startup does not mean every GC phase was exercised or heap/headroom suffices for real load. Combine with a **workload smoke test** and SLO testing.

## 9. Example 2 — Smoke-testing Shenandoah under memory allocation

After verifying startup, check that GC actually handles allocation under load. This example allocates **8,192 arrays of 64 KiB each** (**512 MiB** total) while retaining only the latest entries in a 256-slot ring (**16 MiB payload**). It requires no network, input files, or external libraries.

### 9.1. Standalone code — `ShenandoahGcWorkloadDemo.java`

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.List;
import java.util.Locale;

public class ShenandoahGcWorkloadDemo {
    static boolean shenandoahActive(
            List<GarbageCollectorMXBean> collectors) {
        return collectors.stream()
                .map(GarbageCollectorMXBean::getName)
                .anyMatch(name -> name.toLowerCase(Locale.ROOT)
                        .contains("shenandoah"));
    }

    public static void main(String[] args) {
        List<GarbageCollectorMXBean> collectors =
                ManagementFactory.getGarbageCollectorMXBeans();
        byte[][] live = new byte[256][];
        int blockBytes = 64 * 1024;
        int iterations = 8_192;
        long checksum = 0;

        for (int i = 0; i < iterations; i++) {
            byte[] block = new byte[blockBytes];
            block[0] = (byte) i;
            block[blockBytes - 1] = (byte) (i >>> 8);
            live[i % live.length] = block;
            checksum += block[0];
        }
        for (byte[] block : live) {
            checksum += block[block.length - 1];
        }

        System.out.println("shenandoahActive=" +
                shenandoahActive(collectors));
        System.out.println("allocatedMiB=" +
                ((long) blockBytes * iterations / (1024 * 1024)));
        System.out.println("retainedPayloadMiB=" +
                ((long) live.length * blockBytes / (1024 * 1024)));
        System.out.println("checksum=" + checksum);
        System.out.println("collectors=" + collectors.stream()
                .map(GarbageCollectorMXBean::getName).toList());
    }
}
~~~

Run on JDK 17+ HotSpot with Shenandoah:

~~~bash
javac --release 17 -encoding UTF-8 ShenandoahGcWorkloadDemo.java

java -XX:+UseShenandoahGC -Xms64m -Xmx128m \
     -Xlog:gc=info:file=shenandoah.log:uptime,level,tags \
     ShenandoahGcWorkloadDemo
~~~

**Verified stdout on Azul Zulu JDK 24 / Windows x64:**

~~~text
shenandoahActive=true
allocatedMiB=512
retainedPayloadMiB=16
checksum=3840
collectors=[Shenandoah Pauses, Shenandoah Cycles]
~~~

Log lines from the same run contained:

~~~text
[...][info][gc] Using Shenandoah
[...][info][gc] GC(0) Pause Init Mark (...)
[...][info][gc] GC(0) Concurrent marking ...
~~~

These are **abbreviated** log samples; GC count, durations, and phase names depend on version/mode/collector. Do not require identical output across every runtime.

### 9.2. Running the same workload with G1 for GC comparison

~~~bash
java -XX:+UseG1GC -Xms64m -Xmx128m \
     -Xlog:gc=info:file=g1.log:uptime,level,tags \
     ShenandoahGcWorkloadDemo
~~~

**Observed stdout under G1 on the same JDK 24:**

~~~text
shenandoahActive=false
allocatedMiB=512
retainedPayloadMiB=16
checksum=3840
collectors=[G1 Young Generation, G1 Concurrent GC, G1 Old Generation]
~~~

This demonstrates the **same bytecode** running with a different selected collector. To compare performance, you need warm-up, multiple trials, p99/p99.9 request latency, throughput, memory/CPU budgets, and GC metrics—never choose a better collector from this micro-demo.

### 9.3. Why can 512 MiB be allocated in a 128 MiB heap?

The application does not retain all 512 MiB simultaneously. Overwritten blocks in the ring become eligible for GC reclamation. `retainedPayloadMiB=16` is the maximum **array payload bytes of 256 arrays**, excluding object headers and JVM metadata. This is an example designed to **trigger GC cycles** inside a small heap, **not** a workload representative of a real service.

If the program runs out of memory, examine live set, heap flags, and process environment; do not jump to claiming Shenandoah lacks OS support. Feature support and having enough resources for a workload are two separate questions.

## 10. Example 3 — Testing the same command across multiple JDK binaries

When choosing a vendor/runtime, a surer method than reading tables is **running an equivalent probe against each binary**. The program below accepts a list of `java` paths and for each binary:
1. Launches a child process with the given path.
2. Tests `-XX:+UseShenandoahGC` with a test heap.
3. Enables `-Xlog:gc=info` and prints `-version`.
4. Checks the exit code and searches for `Using Shenandoah` in output.
5. Reports a result **exclusively for that candidate binary**.

**File `ShenandoahMultiJdkProbe.java` — standalone, Java 17+:**

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public class ShenandoahMultiJdkProbe {
    public static void main(String[] args) throws Exception {
        boolean windows = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("windows");
        String currentJava = Path.of(System.getProperty("java.home"),
                "bin", windows ? "java.exe" : "java").toString();
        List<String> binaries = args.length == 0
                ? List.of(currentJava) : Arrays.asList(args);

        for (int index = 0; index < binaries.size(); index++) {
            String binary = binaries.get(index);
            List<String> command = new ArrayList<>();
            command.add(binary);
            command.add("-XX:+UseShenandoahGC");
            command.add("-Xms64m");
            command.add("-Xmx128m");
            command.add("-Xlog:gc=info");
            command.add("-version");

            System.out.println("candidate=" + (index + 1));
            try {
                Process process = new ProcessBuilder(command)
                        .redirectErrorStream(true).start();
                String output;
                try (var input = process.getInputStream()) {
                    output = new String(input.readAllBytes(),
                            StandardCharsets.UTF_8);
                }
                int exitCode = process.waitFor();
                boolean active = exitCode == 0
                        && output.contains("Using Shenandoah");
                System.out.println("exitCode=" + exitCode);
                System.out.println("shenandoahConfirmed=" + active);
            } catch (IOException ex) {
                System.out.println("launchFailed=" +
                        ex.getClass().getSimpleName());
            }
        }
    }
}
~~~

Test on the current JDK:

~~~bash
javac --release 17 -encoding UTF-8 ShenandoahMultiJdkProbe.java
java ShenandoahMultiJdkProbe
~~~

**Exact stdout observed in the JDK 24 / Zulu Windows test:**

~~~text
candidate=1
exitCode=0
shenandoahConfirmed=true
~~~

To compare two JDKs on Linux/macOS, pass **actual absolute paths**:

~~~bash
java ShenandoahMultiJdkProbe /path/to/vendorA/bin/java /path/to/vendorB/bin/java
~~~

On Windows PowerShell, quote paths containing spaces:

~~~powershell
java ShenandoahMultiJdkProbe "C:\Path\To\JdkA\bin\java.exe" "C:\Path\To\JdkB\bin\java.exe"
~~~

**Notes:**
- `/path/to/...` and `C:\Path\To\...` are **examples**, not real files.
- `shenandoahConfirmed=false` means the probe **could not confirm Shenandoah**, whether due to missing JVM support, invalid flags, wrong path, or differing log format. Read detailed stderr and classify the cause rather than blaming the vendor immediately.
- Checking the `Using Shenandoah` string relies on HotSpot Unified Logging; Program 1 additionally uses MXBeans. An enterprise smoke-test suite can combine **both methods**.
- Across multiple real JDKs, record **binary path, `java -version`, vendor/build hash, OS/arch, exit code, and GC initialization log** in a report.
- If hardening `ProcessBuilder` for untrusted input, cap binary count, set timeouts, and bound log reads; this example targets local lists supplied by an operator.

## 11. Mode checks: standard Shenandoah vs generational differ

### 11.1. Goal of generational Shenandoah

Generational Shenandoah distinguishes **young/old** objects to reclaim short-lived garbage more efficiently on many workloads, reducing tracing/CPU overhead in some scenarios. However:
- Not every workload runs faster.
- Policies/heuristics can differ between modes.
- Mode selection does not replace sizing heap headroom, GC CPU, allocation rate, and SLOs.
- The JDK/build must support that exact mode.

JDK 25 finalized generational Shenandoah per **JEP 521**. JDK 25/27 manuals document this option:

~~~bash
# Deliberately switch mode on a supporting runtime:
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx1g -Xlog:gc=info -version
~~~

**Do not blindly pass this flag on JDK 17/21**; some vendors may backport features, but official documentation for that exact build is required.

### 11.2. Do not assume from an option name that the mode activated

On a binary compiled with Shenandoah but lacking generational code or architecture support for that mode:
- The JVM may reject the flag.
- GC initialization may fail.
- Vendor builds may handle it differently.

Therefore check **exit code + GC initialization logs + JVM flags**. For meaningful performance tests, use real workloads and verify GC mode rather than testing startup alone.

### 11.3. Do not use outdated historical guidance

- Production Shenandoah **does not** need `UnlockExperimentalVMOptions` since JDK 15.
- Generational Shenandoah on **JDK 25** became a final feature; no experimental unlock option is needed for this mode.
- JDK 12–14 docs calling Shenandoah experimental only reflect that historical period.
- A blog post calling JDK 24 generational Shenandoah experimental **does not mean** JDK 25/26 are the same.
- Do not claim generational Shenandoah is **JDK 25's default**; specify the mode flag when clarity is required.

## 12. Build/VM conditions and special scenarios

### 12.1. Building OpenJDK from source

Shenandoah existing in the source tree does not automatically guarantee it is included in the output VM. Builds configure VM features at compile time; an image can be built with certain GC components disabled. Ports may also require OS/CPU-specific native code.

If building yourself:
- Follow the JDK build guide for the **exact branch**.
- Verify VM features during configure/build; do not copy build flags from another release.
- Run JVM smoke tests on the **actual built binary**, rather than just seeing `gc/shenandoah` in source directories.
- Run JDK tests for the collector/architecture before production deployment.
- With patchsets/vendor ports, document build provenance, commit hash, architecture, compilation flags, and CI coverage.

### 12.2. `jlink` custom runtime images

`jlink` creates runtime images from JDK modules. Shenandoah resides inside the **native HotSpot VM**, not in a Java module named `jdk.shenandoah` added via `--add-modules`. A `jlink` image can inherit the source JDK's VM features, depending on whether the image contains the matching launcher/VM runtime.

For the `ManagementFactory.getGarbageCollectorMXBeans()` example, custom runtimes require the **`java.management`** module (directly or transitively), and apps using JFR require **`jdk.jfr`**.

**Recommendation:** Run smoke tests on `/path/to/runtime-image/bin/java`; do not test the source JDK prior to `jlink` and assume the packaged artifact behaves identically.

### 12.3. Multi-architecture containers

An image tag may be a **manifest list** holding separate binaries for `linux/amd64` and `linux/arm64`. CI might run x86_64 while production runs ARM64. Best practices:
- Pin controlled tags/digests and inspect actual image architecture.
- Run smoke tests inside each image architecture (native or matching CI runners).
- Ensure the Java binary inside the image matches the arch and kernel ABI.
- Do not treat `docker run --platform linux/arm64` under emulation as a representative ARM64 performance benchmark for a native host.
- Check CPU quotas, memory limits, and GC worker ergonomics on the final runtime.

**Risk:** Running under emulation can succeed functionally while giving misleading throughput/latency. Separate **capability smoke tests** from **performance benchmarks**.

### 12.4. Android, Native Image, and other JVMs

Writing code in Java does not mean using HotSpot:
- Android runtime uses its own garbage collectors; do not apply HotSpot Shenandoah flags.
- GraalVM Native Image builds native binaries with their own runtime/GC; `java -XX:+UseShenandoahGC` is not the GC flag for native executables.
- OpenJ9 uses its own GC policies.

Always determine the runtime implementation before choosing options or expecting `gc,shenandoah` log events.

## 13. Safe deployment in CI/CD and operations

### 13.1. Support gating at deployment

Before production rollout, include explicit checks:
1. Resolve the **exact absolute `java` executable path** the service uses.
2. Print `java -version`, VM vendor, `os.name`, and `os.arch`.
3. Run `java -XX:+UseShenandoahGC -Xlog:gc=info -version` **against that binary**.
4. Verify **exit 0** and log/beans confirming Shenandoah GC.
5. If generational is required, explicitly verify `ShenandoahGCMode=generational` on a supporting JDK 25+ build.
6. Run a workload smoke test (moderate allocation pressure) to ensure GC actually operates.
7. Record image digest / binary hash / JDK vendor+version / OS+arch.
8. If support is mandatory and fails, **block deployment**—never silently drop the GC flag and accept another collector.
9. Monitor GC logs/JFR and request SLOs in staging/canary before full rollout.
10. Keep rollback plans and traceability metrics when upgrading JDK/vendor/OS.

**Security note:** Never take VM flags from untrusted user input, and never enable `IgnoreUnrecognizedVMOptions` as a default “fallback”; it destroys proof of which collector ran.

### 13.2. What should a CI matrix include?

Minimal verification matrix example:

| Matrix dimension | Fields to include |
| --- | --- |
| JDK distribution | Temurin, Zulu, Corretto, Red Hat, Liberica, etc., as required |
| Version | JDK 17 LTS / 21 LTS / 25 LTS and current patch level |
| VM | HotSpot vs OpenJ9; test Native Image separately |
| OS | Linux, Windows, macOS **if actually supported by the product** |
| CPU arch | x86_64/amd64, AArch64/arm64, and other deployed architectures |
| Artifact | JDK/JRE, container image digest, jlink custom runtime |
| Collector | `-XX:+UseShenandoahGC`, G1 baseline, generational mode if eligible |
| Capability test | Startup, selected collector, workload smoke test |
| Performance test | p99/p99.9, CPU cost, throughput, heap/RSS, GC pauses/stalls |
| Support policy | Vendor lifecycle, security patches, and escalation channels |

You do not need to test **every combination in the world** if your product does not run there; test **every combination you actually deploy** and update the matrix when upgrading JDKs/images.

### 13.3. What to do when Shenandoah is unavailable?

Decision order:
1. **Verify the exact binary and architecture first**: it may simply be a PATH issue or a different JDK vendor.
2. **Check supporting vendors/builds**: you can pick a HotSpot distribution providing Shenandoah with security updates and an appropriate SLA.
3. **Evaluate actual need**: if GC pause SLOs are already met with G1/ZGC, switching JDKs solely for Shenandoah may not be necessary.
4. **Benchmark alternatives**: G1 is widely available; ZGC is also a low-latency collector on supporting HotSpot JDKs, with its own trade-offs.
5. **Do not silently downgrade**: if the system mandates Shenandoah per a validated profile, fail deployment when missing.
6. **Track technical debt cleanly** if an OS/arch lacks Shenandoah rather than pretending all platforms are equivalent.

Ultimately, “supported” is **a property of the release artifact + environment**, not a fixed attribute of a Java program.

## 14. Common mistakes and fixes

| Mistake | Why it is wrong | Right approach |
| --- | --- | --- |
| “Java 15 has Shenandoah, so all Java 15+ builds have it” | Vendors/builds/VMs/OS/archs differ | Test the exact binary, inspect logs and policy |
| “In OpenJDK source means in Oracle JDK” | Oracle-provided binaries may omit the GC per project wiki | Verify the real artifact and vendor documentation |
| “Temurin/Zulu supports Linux so every Mac/Windows/ARM build must” | Packaging matrices and ports vary | Verify each OS/arch/release |
| “JDK 25 generational Shenandoah is default” | JEP 521 finalized the mode without making it default | Pass mode flag explicitly and verify logs |
| Using `UnlockExperimentalVMOptions` for production Shenandoah | Outdated experimental-era advice | JDK 15+ needs no unlock for standard collector |
| Using `ShenandoahGCMode=generational` on JDK 17 | Modern mode may not exist | Use only on supporting JDK 25+ or documented vendor backports |
| “Same tag for Linux/amd64 and Linux/arm64 means identical behavior” | Images contain separate native binaries | Check digest/arch and run smoke tests on each |
| Trusting `System.getProperty("os.arch")` as sufficient | Only identifies arch, not whether GC was built in | Start the JVM with the flag and check active GC |
| “JDK runs on s390x so Shenandoah runs too” | OS/JVM support differs from GC architecture ports | Consult wiki/port status and smoke test |
| Citing old 32-bit tables for JDK 25 | JEP 503 removed the 32-bit x86 port in JDK 25 | Follow JDK releases and vendor lifecycles |
| Passing HotSpot GC flags to OpenJ9 | VM implementations differ | Use the VM engine's own GC policies |
| Adding `-XX:+IgnoreUnrecognizedVMOptions` to avoid failures | Hides missing GC or ineffective flags | Fail closed and alert |
| Using dev-machine GC logs to represent prod | Binary/container/CPU differ | Test the exact production image and service command |
| Blaming “GC unsupported” for heap OOM errors | Two separate root causes | Distinguish startup failures from memory budgets |
| Seeing `Using Shenandoah` and claiming low latency | Startup support is not performance proof | Benchmark p99/throughput/CPU/RSS |
| Thinking `jlink --add-modules` installs the GC | GC lives inside the HotSpot native runtime | Use a VM build with the GC and test the resulting image |
| Picking a vendor from public tables without checking patches | Vendor support and QA policies can change | Pin patches, read release notes/SLAs |
| Silently falling back to another collector when missing | Violates validated SLOs/production config | Only fall back if policy permits and benchmarked |

## 15. Exercises with answers

**Question 1.** JDK 21 on Linux prints `OpenJDK 64-Bit Server VM`. Can you conclude Shenandoah works?

**Answer:** No. You need vendor/build/architecture details and must run `java -XX:+UseShenandoahGC -Xlog:gc=info -version`; check exit code and actual GC.

**Question 2.** Two machines share the same source code and Java 25, yet one runs Shenandoah while the other prints `Unrecognized VM option`. Why?

**Answer:** The two binaries/VM engines may differ in build features. Inspect absolute `java` path, vendor, VM implementation, OS/arch, artifact, and error output.

**Question 3.** An enterprise uses Oracle-provided JDK, while a general guide says Java 25 supports `-XX:+UseShenandoahGC`. Should they assume it will work?

**Answer:** No. The Shenandoah project states Oracle builds omit the collector; general docs describe HotSpot syntax capabilities. Only testing the runtime binary and vendor policy confirms it.

**Question 4.** JDK 25 includes generational Shenandoah. If you pass only `-XX:+UseShenandoahGC`, is generational mode definitely active?

**Answer:** No. Per manuals, the default mode can remain SATB. To use generational, pass `-XX:ShenandoahGCMode=generational` on a supporting build and check logs.

**Question 5.** The app runs in an arm64 Linux container, while CI smoke tests run on amd64 Linux. Does CI passing prove Shenandoah works in production?

**Answer:** No. Different images/binaries/CPU architectures are involved; test on the actual target image and architecture.

**Question 6.** Does `os.arch=aarch64` prove the JVM contains the Shenandoah implementation?

**Answer:** No. It only states the reported architecture. Test collector startup and verify the selected GC.

**Question 7.** Why is JDK 25 x86 32-bit not listed as a modern mainstream target?

**Answer:** JEP 503 removed the 32-bit x86 port from mainline JDK 25. Do not treat old port tables as guarantees.

**Question 8.** IBM Semeru uses OpenJ9, and an app wants low-pause GC. Can it use `UseShenandoahGC` like HotSpot?

**Answer:** Not as a rule. OpenJ9 has its own GC policies; choose according to OpenJ9 docs and benchmarks.

**Question 9.** A vendor JDK smoke test prints `Using Shenandoah`, yet service p99 is worse than G1. Does the runtime lack Shenandoah support?

**Answer:** No. The feature may work fine while SLOs depend on allocation/live set, heap headroom, CPU quota, barriers, GC configuration, and workload. Separate benchmarking from capability tests.

**Question 10.** Why use an absolute `java` path in production?

**Answer:** PATH/JAVA_HOME/IDE/service wrappers/containers might pick a different JDK. Testing one binary does not prove anything about the service's binary.

**Question 11.** A vendor announces a JDK for Windows ARM64. Can you assume commercial support for Shenandoah on Windows ARM64?

**Answer:** No. Verify that the collector is built in and that the vendor officially supports that exact Windows ARM64 / JDK release / GC combination.

**Question 12.** If generational Shenandoah is required but JDK 21 lacks the mode, should you add `-XX:+IgnoreUnrecognizedVMOptions` and deploy?

**Answer:** No. The flag could be ignored, silently running a different collector/mode than required. Select a supporting JDK/build or revise requirements through formal review; never mask config errors.

**Question 13.** Does the OpenJDK Shenandoah wiki stating “x86_64 primary target” mean only Linux x64 is supported?

**Answer:** No. Architecture and OS are distinct dimensions; Windows/macOS ports exist, though each artifact must support the exact combination.

**Question 14.** `ShenandoahSupportProbe` prints `SUPPORTED`. Does that mean the GC is validated for a multi-hundred-GB heap and 2 ms p99?

**Answer:** Not yet. The probe only confirms the feature runs in a child JVM. Real workloads and SLO performance/reliability testing are still needed.

## 16. Pre-production decision checklist

- [ ] Record JDK **vendor, version, update/build number**, JVM engine, and license/support lifecycle.
- [ ] Record the exact OS/kernel and CPU architecture of the process, not just the host.
- [ ] Run smoke tests on the **exact `java` executable** of the app/container/runtime image.
- [ ] `-XX:+UseShenandoahGC` starts cleanly with exit code `0`.
- [ ] GC initialization logs or MXBeans/JFR confirm Shenandoah was selected.
- [ ] If **generational** is required, verify version/mode availability and activation explicitly.
- [ ] Avoid legacy/experimental flags when modern JDKs do not require them.
- [ ] Never use `IgnoreUnrecognizedVMOptions` as a way to “force” compatibility.
- [ ] Confirm the corresponding native OS/CPU port is accepted by vendor/support policy.
- [ ] Run a workload smoke test producing real GC activity, not only `java -version`.
- [ ] Check CPU quotas, heap headroom, memory limits, and pause/throughput behavior.
- [ ] Benchmark p95/p99/p99.9 latency on the same workload to select the GC, rather than relying solely on “supported.”
- [ ] CI/CD checks every deployed OS/arch/JDK artifact, including multi-arch containers.
- [ ] Maintain an **approved and benchmarked** rollback/fallback plan rather than silently swapping collectors.

## 17. Summary

- **Whether Shenandoah is available is a property of the JVM binary and environment**, not just the Java source version.
- **Java 15 / JEP 379:** Shenandoah reached production in OpenJDK HotSpot; however, Java 15 itself is no longer a current recommended LTS.
- **HotSpot vendors differ:** Temurin, Corretto, Zulu, Liberica, SapMachine, and Red Hat often include Shenandoah builds; Oracle-provided builds are noted on the project wiki as omitting it; **always test the real artifact**.
- **OS/CPU:** Linux/Windows/macOS and x86_64/AArch64/PPC64/RISC-V have different port maturity. **Do not assume Shenandoah exists just because Java runs on that architecture.**
- **JDK 25 / JEP 521:** Generational Shenandoah is finalized; request the mode explicitly rather than assuming it is default. **JEP 503** removed the mainline 32-bit x86 port.
- **Verification:** `java -XX:+UseShenandoahGC -Xlog:gc=info -version` + exit code + `Using Shenandoah`/GC beans + workload smoke test in the real environment.
- **Capability is not performance:** Having the collector run is step one; SLOs must be benchmarked separately.

## 18. Current references

- [OpenJDK Shenandoah Wiki — Support Overview, OS/Hardware/JDK support and vendor build availability](https://wiki.openjdk.org/display/shenandoah/Main)
- [OpenJDK JEP 379 — Shenandoah: A Low-Pause-Time Garbage Collector (Production, JDK 15)](https://openjdk.org/jeps/379)
- [OpenJDK JEP 521 — Generational Shenandoah (JDK 25)](https://openjdk.org/jeps/521)
- [OpenJDK JEP 503 — Remove the 32-bit x86 Port (JDK 25)](https://openjdk.org/jeps/503)
- [OpenJDK — HotSpot/VM Shenandoah implementation and architecture guards](https://github.com/openjdk/shenandoah/blob/master/src/hotspot/share/gc/shenandoah/shenandoahArguments.cpp)
- [Oracle Java SE 25 — java Command-Line Options: `UseShenandoahGC` and `ShenandoahGCMode`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [Oracle Java SE 25 — `GarbageCollectorMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html)
- [BellSoft Liberica — JVM Memory Configuration, Shenandoah section](https://docs.bell-sw.com/liberica-jdk-documentation/)
- [Eclipse Temurin — Supported platforms and release availability](https://adoptium.net/temurin/releases/)
- [Microsoft Build of OpenJDK — Supported versions and OS/CPU distributions](https://learn.microsoft.com/en-us/java/openjdk/download)
- [Eclipse OpenJ9 — GC policies differing from HotSpot Shenandoah](https://eclipse.dev/openj9/docs/gc/)
