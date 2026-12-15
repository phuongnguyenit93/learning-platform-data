# Assessing the Impact of Removing 32-bit x86 Ports and Target Runtime Availability

## Lesson Objectives

A Java application can run across many operating systems and CPU architectures because JVM bytecode is designed to be hardware-independent. However, **JVM runtimes, native libraries, agents, installers, and custom runtime images are not portable in the way pure-Java JARs are**. They must be supplied specifically for the target operating system and architecture.

Starting in JDK 25, OpenJDK removed the 32-bit x86 Linux port; the 32-bit x86 Windows port had already been removed earlier in JDK 24. Consequently, systems still using 32-bit x86 Windows or Linux must evaluate new JDK installability, native libraries, build pipelines, container images, and rollback plans before upgrading.

The lesson **Assessing the Impact of Removing 32-bit x86 Ports and Target Runtime Availability** belongs to the **Upgrade Impact** chapter of the **JAVA_VERSION_JAVA25** module. It focuses on the impact of JEP 479 and JEP 503, verifying real architectures, choosing 64-bit runtimes, auditing native dependencies, and supplying the right runtime for each target platform.

After this lesson, you will be able to:

1. Distinguish 32-bit x86, x86-64, AArch64, and how systems name architectures.
2. Explain precisely in which JDK releases the Windows and Linux 32-bit x86 ports were removed.
3. Identify the OS, CPU architecture, process bitness, and architecture of the running Java runtime.
4. Distinguish Java bytecode portability from the platform dependence of JVMs and native libraries.
5. Read JDK vendor support matrices to confirm whether a runtime exists for a target OS/CPU.
6. Assess impacts on JNI, JNA, FFM, native agents, JavaFX, custom runtime images, and containers.
7. Plan the transition from 32-bit x86 environments to x64 or AArch64.
8. Build and verify runtimes/images for each target platform.
9. Define GO/NO-GO criteria, canary checks, and a rollback plan executable on supported architectures.

> **Current scope:** this lesson focuses on the removed 32-bit x86 ports and available 64-bit target runtimes. Do not extrapolate this change to mean all 32-bit architectures have been removed. Support for any specific OS/CPU must be verified against the exact vendor, JDK update, and deployment platform.

## 1. What Changed?

The JDK no longer provides standard 32-bit x86 HotSpot ports for Windows and Linux. Removal occurred in two milestones:

| Operating System | Warning Milestone | Removal JEP | Removal Release |
|---|---|---|---|
| Windows 32-bit x86 | JDK 21 — JEP 449 | JEP 479 | JDK 24 |
| Linux 32-bit x86 | JDK 24 — JEP 501 | JEP 503 | JDK 25 |

JEP 479 removed source code and build support for Windows 32-bit x86. JEP 503 removed the remaining 32-bit x86 port, primarily Linux. Starting in JDK 25, source and build support for both Windows and Linux 32-bit x86 ports no longer exist in OpenJDK.

### 1.1. Implications for Applications

The direct impact is that **standard 32-bit x86 HotSpot runtimes are no longer available to install and deploy as before**. An application running on a 32-bit OS cannot simply swap its JDK directory for a 64-bit JDK 25/27 and keep running.

To use a 64-bit runtime, the system must simultaneously satisfy:

- The CPU supports 64-bit mode.
- The OS is installed in a 64-bit edition.
- The JDK vendor provides builds for that exact OS and CPU architecture.
- Native libraries and agents have matching 64-bit binaries.
- Container base images, packages, and deployment targets share the same architecture.
- Memory, filesystem, and operational limits have been re-tested.

### 1.2. Java Bytecode Remains Architecture-Independent

A JAR containing only pure-Java bytecode can generally run on compatible JVMs across different architectures, provided that:

- The JDK runtime has a compatible version and API set.
- The application has no dependency on an architecture-specific native binary.
- Differences in OS, charset, filesystem, networking, and runtime behavior are handled.

For example, the same `orders-service.jar` can run on x64 JDK on Linux x86-64 or AArch64 JDK on Linux ARM64. Each environment still needs a JVM binary built for its target.

**A portable JAR does not mean a portable JVM.** A container image holding an x64 JDK, x64 native libraries, and x64 executables cannot be treated as an ARM64 image merely because the JAR inside is identical.

## 2. Distinguishing Architecture Names

Architecture names vary across operating systems, package managers, JDK vendors, and container registries.

| Architecture | Common Names | Meaning |
|---|---|---|
| 32-bit x86 | `x86`, `i386`, `i486`, `i586`, `i686` | 32-bit x86 port removed from OpenJDK |
| 64-bit x86 | `x64`, `x86_64`, `amd64` | Common 64-bit x86 port |
| 64-bit ARM | `AArch64`, `aarch64`, `arm64` | 64-bit ARM architecture |
| 32-bit ARM | `arm32`, `armhf`, `armv7` | Distinct from AArch64; verify support separately |

In Docker/OCI:

| Docker platform | Architecture |
|---|---|
| `linux/amd64` | Linux x86-64 |
| `linux/arm64` | Linux AArch64 |
| `windows/amd64` | Windows x86-64 |
| `linux/arm/v7` | Linux 32-bit ARM |

Do not infer that because a vendor supports `linux/arm64`, it also supports `linux/arm/v7`. Those are two different targets.

### 2.1. Do Not Equate a 64-bit CPU with a 64-bit OS

An x86-64 CPU can run a 32-bit OS. In that case, Java processes can still be 32-bit processes even though the hardware is 64-bit capable.

Running a 64-bit JDK requires both a compatible 64-bit OS and userspace. Checking that the CPU supports 64-bit is insufficient; check the installed OS, the Java binary architecture, and the native libraries the process loads.

## 3. What Role Does the Zero Port Still Play?

Following removal of the Windows/Linux 32-bit x86 ports, Red Hat's OpenJDK 25 documentation notes the **Zero port** as the remaining path for running Java on 32-bit x86 processors.

Zero is a portability-oriented port using an interpreter instead of the standard HotSpot Server VM with JIT compiler. Distinguish carefully:

- Zero is not a standard 32-bit x86 HotSpot JIT JDK widely distributed by vendors.
- Being able to build Zero does not mean a vendor certifies, updates, and supports it for production on that target.
- Performance and runtime feature sets can differ substantially from a JDK Server VM.
- You must verify the vendor's build, GC, providers, native libraries, and support policy.

Zero should be viewed only as a specialized engineering option when a system is forced to stay on 32-bit x86 and a vendor offers a specific support arrangement. For long-term product upgrades, prioritize moving to a 64-bit OS/CPU with a vendor-supported JDK runtime.

## 4. Target Runtime Availability Depends on Vendor and Target

No single support matrix applies to every OpenJDK distribution. Vendors can differ on:

- Published JDK releases and updates.
- Tested or certified OS versions.
- Whether binaries exist for a given CPU architecture.
- Package formats: archives, installers, RPM, DEB, container images.
- Production support tiers, security updates, and maintenance windows.
- Optional components such as JavaFX, JMC, `native-image`, and JDK Mission Control.

### 4.1. Example Matrix for Oracle JDK 25 and JDK 27

The table below is an example from **Oracle JDK** binary downloads and certified system configurations, checked at the time of writing. It is not a guarantee for Temurin, Microsoft Build of OpenJDK, Azul, BellSoft, or other vendors.

| Target | Oracle JDK 25 | Oracle JDK 27 |
|---|---|---|
| Linux x64 | Yes | Yes |
| Linux AArch64 | Yes | Yes |
| Windows x64 | Yes | Yes |
| Windows 32-bit x86 | No | No |
| macOS x64 | JDK 25 binary available | No JDK 27 binary listed in current downloads |
| macOS AArch64 | Yes | Yes |
| Windows AArch64 | Not listed in corresponding binary/certified lists | Not listed in corresponding binary/certified lists |
| Linux 32-bit x86 | No standard HotSpot port | No standard HotSpot port |

Oracle certified system configurations certify only 64-bit JVMs. Supported OS lists are even more granular than architecture tables: having a binary for an OS does not automatically certify every version of that OS.

A notable example of change is that Oracle JDK 25 still provides macOS x64, whereas Oracle JDK 27 download/certified lists focus on macOS AArch64. This demonstrates that runtime availability must be re-verified on every JDK upgrade, even when the architecture stays unchanged.

### 4.2. JDK 25 and JDK 27 in Upgrade Planning

As of 27/11/2026:

- JDK 25 is the current Java SE LTS release on the Oracle downloads page.
- JDK 27 is the latest release on the Oracle downloads page.
- JDK 25 has its own update timeline per vendor policy.
- JDK 27 is a feature release with a faster replacement cycle than LTS.

Do not apply Oracle's support dates to every vendor. Before selecting a runtime, verify the license, support contract, security update policy, and lifecycle of the exact distribution you use.

## 5. Impact on Each System Component

### 5.1. Java Source Code and Bytecode

For pure-Java applications:

- Most source code needs no edits solely for moving from 32-bit x86 to x64/AArch64.
- Bytecode does not contain 32-bit x86 machine instructions.
- Building with `javac --release 25` controls language level, APIs, and class-file target; it **does not produce a 32-bit or 64-bit JVM**.
- Integration tests must still run on the target runtime to catch differences in OS, charset, file paths, processes, networking, and concurrency.

Example:

~~~bash
javac --release 25 -d out src/com/example/Main.java
~~~

This command does not select a CPU architecture. The same class files can run on compatible JDK 25 builds for x64 or AArch64 if the application has no incompatible native dependencies.

### 5.2. JNI, JNA, and Native Libraries

This is typically the highest-risk group when moving a process from 32-bit to 64-bit.

Native libraries are compiled for a specific combination:

- OS: Linux, Windows, or macOS.
- CPU: x86, x64, AArch64...
- ABI and C runtime: e.g., glibc/musl on Linux.
- Bitness: 32-bit or 64-bit.
- Versions of linked libraries.

A 64-bit JVM cannot directly load a 32-bit x86 shared library. On Linux this can fail with `wrong ELF class: ELFCLASS32`; on Windows it can fail module loading due to architecture mismatch or missing dependencies.

Audit everything:

- JNI libraries loaded via `System.loadLibrary` or `System.load`.
- JNA/JNR and native libraries bundled inside dependencies.
- Netty native transport, native TLS providers, compression, and database drivers with native components.
- JavaFX native modules.
- Native agents, profilers, APM agents, and security agents.
- Helper binaries launched via `ProcessBuilder`.
- FFM APIs and directly invoked native libraries.
- Libraries packaged inside JARs under platform-specific directories such as `linux-x86` or `windows-x86`.

### 5.3. Pointers, Structs, and Native Data

Moving from a 32-bit to a 64-bit process changes pointer sizes and several native data type sizes. Native code or bindings can break if they previously:

- Stored pointers in `int` variables.
- Assumed `sizeof(void*) == 4`.
- Computed offsets/sizes with 32-bit types.
- Defined structs without matching the target ABI's alignment/padding.
- Cast unsafely between `size_t`, pointers, and integers.
- Directly serialized C/C++ structs using one architecture's memory layout.

In JNI, use proper JNI types such as `jlong` for handles/pointers encoded by library convention; never store 64-bit pointers in `jint`. With FFM, define `MemoryLayout`, alignment, and sizes matching the target native ABI instead of copying old 32-bit layouts.

### 5.4. Agents and Operational Tools

Native agents are usually built per OS/architecture. Check:

- Do APM/profiling agents have matching x64/AArch64 builds?
- Do native JVMTI agents support the new JDK and 64-bit target processes?
- Are security/endpoint monitoring agents vendor-certified on the new OS?
- Do startup scripts point to the right `java` binary and native libraries?
- Are dump, attach, diagnostic, and service wrapper tools architecture-compatible?

Do not check only the main application. An incompatible agent can prevent the JVM from starting or crash it on attach.

## 6. Inspecting the Real Architecture Before Upgrading

Do not merely read server specs or image names. Verify the OS, Java binary, and native dependencies.

### 6.1. Linux

~~~bash
uname -m
getconf LONG_BIT
file "$JAVA_HOME/bin/java"
java -version
java -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.vendor|java.version|os.name|os.arch'
~~~

Common readings:

- `uname -m` = `i686`: 32-bit x86 OS userland.
- `uname -m` = `x86_64`: x86-64 OS.
- `uname -m` = `aarch64`: ARM64 OS.
- Java's `os.arch` reports the architecture of the JVM process itself.
- `file` identifies the format/architecture of the `java` binary.

On Debian/Ubuntu:

~~~bash
dpkg --print-architecture
~~~

On RPM-based Linux:

~~~bash
rpm --eval '%{_arch}'
~~~

These commands check system package architecture and do not replace inspecting the Java binary and native libraries.

### 6.2. Windows PowerShell

~~~powershell
[Environment]::Is64BitOperatingSystem
[Environment]::Is64BitProcess

java -version
java -XshowSettings:properties -version 2>&1 |
    Select-String 'java.vendor|java.version|os.name|os.arch'
~~~

If Visual Studio Build Tools are installed:

~~~powershell
dumpbin /headers "$env:JAVA_HOME\bin\java.exe" |
    Select-String 'machine'
~~~

Inspect native DLLs similarly with `dumpbin /headers` and `dumpbin /dependents`.

### 6.3. macOS

~~~bash
uname -m
file "$JAVA_HOME/bin/java"
java -version
java -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.vendor|java.version|os.name|os.arch'
~~~

On Apple Silicon machines, check whether the process runs native AArch64 or under an x86 compatibility layer. Do not rely solely on hardware model; inspect the actual runtime binary.

### 6.4. Inspecting Native Binaries

Linux:

~~~bash
file libexample.so
readelf -h libexample.so
ldd libexample.so
~~~

macOS:

~~~bash
file libexample.dylib
otool -hv libexample.dylib
otool -L libexample.dylib
~~~

Windows:

~~~powershell
dumpbin /headers libexample.dll
dumpbin /dependents libexample.dll
~~~

The goal is to verify architecture, ABI, and native dependencies of each binary. A filename like `libexample.so` does not reveal whether it is x86, x64, or AArch64.

## 7. Verifying Target Runtime Availability

Before picking a JDK, fill out a table for each target environment:

| Attribute | Example to Record |
|---|---|
| JDK vendor | Oracle, Eclipse Temurin, Microsoft, Azul, BellSoft... |
| JDK release/update | `25.0.x` or `27.0.x` |
| OS distribution | Ubuntu, RHEL, Oracle Linux, Windows Server, macOS... |
| OS version | Specific version, not just OS family name |
| CPU architecture | x64 or AArch64 |
| Package | tar.gz, zip, MSI, RPM, DEB, container image |
| Runtime type | JDK, JRE/runtime image, `jlink` image |
| Certification | Certified, supported, community build, or uncertified |
| Update policy | Security updates, maintenance window, and EOL |
| License/support | Usage terms and production support |

Do not pick a runtime merely because a file can be downloaded. Confirm that the OS/architecture combination falls within the vendor's support scope.

### 7.1. Decision Matrix for Current Environments

| Current System | Status on JDK 25+ | Action |
|---|---|---|
| Windows 32-bit x86 | No standard 32-bit x86 HotSpot port | Migrate to Windows x64 and a supported x64 JDK |
| Linux 32-bit x86 | No standard 32-bit x86 HotSpot port | Migrate to Linux x86-64 or AArch64 with a supported runtime |
| Windows x64 | Can use x64 JDK if vendor supports OS version | Verify native DLLs and installers |
| Linux x86-64 | Can use x64 JDK if vendor supports distro/version | Verify glibc, container base, and native `.so` |
| Linux AArch64 | Can use AArch64 JDK if vendor supports distro/version | Supply ARM64 native libraries |
| macOS Intel x64 | x64 JDK may exist for certain releases/vendors | Check each JDK update's matrix; do not assume newer JDKs provide it |
| macOS Apple Silicon | Use AArch64 JDK if vendor supports it | Verify ARM64 native dependencies |
| 32-bit ARM | Outside the 32-bit x86 removal scope | Verify support independently; do not infer from JEP 503 |

### 7.2. Verifying Both Runtime and Support Lifecycle

For each candidate:

1. Download the exact JDK from an official vendor source.
2. Verify checksum/signature.
3. Confirm OS version and CPU architecture are supported.
4. Confirm the runtime continues receiving security updates throughout the deployment window.
5. Confirm container base images have manifests for the target.
6. Confirm native components have matching builds.
7. Confirm license and support contracts for production environments.

## 8. Building JARs and Runtime Images for the Right Target

### 8.1. Pure-Java JARs Can Be Shared

If the application contains only platform-independent class files and resources, the pipeline can build one JAR and deploy it across multiple compatible JVM architectures.

Examples:

~~~bash
mvn clean package
~~~

or:

~~~bash
./gradlew clean build
~~~

A pure-Java JAR does not need repackaging just because the target moves from x64 to AArch64. However, if build plugins produce native artifacts or bundle libraries by architecture classifier, build/publish matching artifacts per target.

### 8.2. `--release` Does Not Select Architecture

Example:

~~~bash
javac --release 25 -d out src/com/example/Main.java
~~~

`--release 25` sets Java 25 language/API/class-file targets. It does not choose 32-bit x86, x64, or AArch64. Process architecture is determined by the JDK runtime installed on the target machine.

Likewise, Maven's `maven.compiler.release` or Gradle's `options.release` does not produce a runtime for a specific CPU architecture.

### 8.3. `jlink` Images Must Match the Target Runtime

`jlink` builds a custom runtime image from JDK modules. The image embeds the native executables and runtime libraries of that platform.

~~~bash
jlink \
  --module-path "$JAVA_HOME/jmods" \
  --add-modules java.base,java.logging,java.sql \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --output runtime-image
~~~

This example builds the runtime from the JDK currently pointed to by `JAVA_HOME`. Thus, if that JDK is Linux x64, the output is a Linux x64 runtime image; you cannot rename the folder to ARM64 and run it on an ARM host.

When multiple architectures are needed:

- Supply target-specific JDK/JMODs for each build.
- Run `jlink` on a matching builder or use a cross-linking workflow explicitly supported by the vendor.
- Verify the runtime image with `runtime-image/bin/java -version` on the target.
- Inspect module lists and native dependencies.
- Package separate images per OS/architecture.

### 8.4. Native Image Is Also Target-Dependent

If using GraalVM Native Image or tools compiling Java into native executables, the output binary depends on OS, architecture, toolchain, and native libraries.

A Linux x64 native executable does not become Linux ARM64 just because the input JAR is portable. Build and test native executables separately for every supported target.

## 9. Delivering Multi-Architecture Container Images

Containers do not eliminate CPU architecture dependencies. Images must contain runtimes and native dependencies matching the node running them.

Docker/OCI commonly use:

- `linux/amd64` for Linux x86-64.
- `linux/arm64` for Linux AArch64.

### 9.1. Multi-Platform Manifests

A multi-architecture image can have a manifest list pointing to multiple image variants. When pulling an image, the runtime picks the variant matching the node's architecture.

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/orders-service:25 \
  --push .
~~~

This command succeeds properly only when:

- The builder supports both targets.
- The JDK/JRE base image has variants for each target.
- Every native library is supplied for the matching architecture.
- `RUN` steps in the Dockerfile have matching runtime/emulation when building for another target.
- Tests run on each architecture or verified emulation environment.

### 9.2. Dockerfile Using a Multi-Architecture Base Image

~~~dockerfile
# syntax=docker/dockerfile:1
FROM registry.example.com/java/runtime:25

WORKDIR /application
COPY app.jar /application/app.jar

ENTRYPOINT ["java", "-jar", "/application/app.jar"]
~~~

`registry.example.com/java/runtime:25` is a placeholder for your organization's or vendor's base image. Before using it, confirm that the tag/digest provides both `linux/amd64` and `linux/arm64` manifests if the pipeline requires both.

If the base image is x64-only, Docker Buildx cannot turn an x64 JDK into an ARM64 JDK. Provide a target-matching base image or split builds by architecture.

### 9.3. Inspecting Manifests

~~~bash
docker buildx imagetools inspect registry.example.com/orders-service:25
~~~

Confirm the platform list matches all deployment targets. Then pull and run smoke tests separately on x64 and ARM64 nodes.

Do not check only the image tag. Store image digests and platform manifests in release metadata so the exact shipped binaries are reproducible.

## 10. Memory and Performance Impact After Moving from 32-bit to 64-bit

Moving from a 32-bit process to 64-bit can alter memory footprint and runtime behavior:

- Native pointers/references are wider.
- Layouts of certain native structs change.
- Heap and native memory limits differ.
- Compressed ordinary object pointers (compressed oops) can reduce reference overhead in HotSpot under suitable conditions.
- Thread counts, stack sizes, and native allocations can impact RSS.
- CPU architectures differ in vector instructions, cache hierarchies, and performance profiles.

Do not blindly double `-Xmx` simply because you moved to a 64-bit JVM. Re-measure:

| Metric | What to Evaluate |
|---|---|
| Heap used/committed | Live set and heap headroom |
| RSS/container memory | Actual total process memory |
| Native memory | Metaspace, code cache, thread stacks, direct buffers |
| Allocation rate | Bytes allocated per second |
| GC pause/CPU | Collector impact on the target |
| Throughput | Requests or jobs completed |
| p95/p99 latency | Tail latency after architecture change |
| Startup time | Startup and warm-up duration |
| CPU utilization | Differences between x64 and ARM64 |

Benchmark on the exact hardware, OS, JDK build, and container limits planned for production.

## 11. Phased Migration Process

### 11.1. Phase 1 — Inventory

List all systems still tied to 32-bit x86:

- Servers, VMs, edge devices, and workstations.
- OS versions and bitness.
- CPU architectures.
- JDK vendors/versions/builds.
- Container images and registry manifests.
- Native libraries, JNI/JNA/FFM, agents, and helper executables.
- JavaFX or libraries with native components.
- Custom runtime images built with `jlink`.
- Native Images or OS-specific installers.
- Backup, rollback, and disaster recovery procedures.

### 11.2. Phase 2 — Select Target Runtime

For each workload, determine:

1. Which 64-bit OS can run on existing hardware?
2. Does the CPU support x64 or AArch64?
3. Does the JDK vendor provide a runtime for that exact target?
4. Is the OS version in the certified/supported matrix?
5. Do native dependencies have builds for the target?
6. Does the vendor commit to security updates during the operational horizon?
7. Can the runtime be packaged, distributed, and rolled back through current pipelines?

If a target lacks a supported runtime, re-select the OS/hardware/vendor before deploying. Do not substitute a JDK binary for a loosely similar architecture.

### 11.3. Phase 3 — Upgrade the Platform

Move the OS/hardware or node pools to the selected 64-bit target. Verify:

- Boot mode and OS image.
- Drivers, storage, networking, and monitoring agents.
- Container runtime and registry.
- File permissions, service accounts, and systemd/service wrappers.
- Native library paths and OS package dependencies.
- Resource limits and memory sizing.

If moving from x86-64 to AArch64, also verify ARM64 native dependencies and base images.

### 11.4. Phase 4 — Build and Test

- Build JARs and native artifacts for the exact targets.
- Create `jlink` runtime images if used.
- Build per-platform container image variants.
- Run unit, integration, and end-to-end tests.
- Verify JNI loading, database drivers, TLS providers, compression, and agents.
- Measure heap/RSS, throughput, latency, and startup.
- Verify logs, crash dumps, profiling, and backup/restore.

### 11.5. Phase 5 — Canary and Rollout

1. Deploy a small group of instances on the new target.
2. Shift a subset of traffic or workload.
3. Monitor error rate, latency, CPU, memory, and native library loading.
4. Verify stability across peak hours and batch windows.
5. Expand in waves once guardrails hold.
6. Update runtime inventory and release metadata.

## 12. Building GO/NO-GO Criteria

| Criterion | GO When | NO-GO When |
|---|---|---|
| Runtime availability | Vendor provides binaries and support matrix for target | No supported runtime exists |
| OS/CPU | 64-bit OS runs on vendor-supported target CPU | OS remains 32-bit or CPU unsupported |
| Native dependencies | All native binaries exist for target OS/architecture | Unreplaceable 32-bit x86 library remains |
| Build | Pipeline builds JAR/runtime/image for target | Image contains wrong runtime architecture |
| Correctness | Unit/integration/E2E tests pass | Native, data, or behavioral failures exist |
| Performance | Meets SLOs and capacity budgets | Latency/throughput/memory exceed thresholds |
| Operations | Monitoring, logging, backup, diagnostics work | Missing agents or operational tools |
| Rollback | Tested 64-bit rollback target exists | Rollback depends on unavailable 32-bit runtime |
| Support lifecycle | Vendor support covers planned lifespan | Runtime/OS nearing end of support |

Specific thresholds must come from your organization's SLOs and capacity policy. Do not treat benchmark examples in documentation as default production thresholds.

## 13. Rollback Plan

Rollback must account for both architecture and runtime availability. A 64-bit JDK cannot run on a 32-bit OS merely by changing `JAVA_HOME`.

The rollback plan must ensure:

- The previous image still has a 64-bit build compatible with target OS/CPU.
- Container registries retain the exact manifest and digest of the previous release.
- Previous release native libraries still have matching-architecture binaries.
- Database schemas and message formats were not altered in a backward-incompatible way.
- Configurations/secrets and endpoints remain usable by the previous release.
- Traffic can be routed back to a tested 64-bit node pool.
- Rollback has been rehearsed prior to production rollout.

If the legacy system only had a 32-bit x86 runtime, moving hardware/OS to 64-bit is a separate platform change. Rollback to a 32-bit JDK must not be treated as a guaranteed fallback after changing the target OS or node architecture.

## 14. Troubleshooting

| Symptom | Possible Cause | Investigation Approach |
|---|---|---|
| Cannot install JDK on 32-bit OS | Standard 32-bit x86 HotSpot port no longer exists | Verify OS/process bitness and vendor matrix |
| JVM fails to start on new node | Runtime binary has wrong architecture | Check `file`, `java -version`, `os.arch` |
| `wrong ELF class: ELFCLASS32` | Loading 32-bit native library into 64-bit process | Inspect binary with `file`/`readelf` |
| Windows reports DLL load error | Wrong DLL architecture or missing dependency | Run `dumpbin /headers` and `/dependents` |
| `UnsatisfiedLinkError` | Missing native binary or wrong path | Check native library path and platform classifier |
| Container fails to run on ARM64 | Image has only `amd64` variant | Inspect manifest with `imagetools inspect` |
| ARM64 image starts yet native calls fail | JAR bundles x64 native library | Build/publish ARM64 native artifact |
| `jlink` image runs on build host yet fails on target | Runtime image built from wrong platform JDK | Build image from target JDK/modules |
| App runs yet RSS increases | Pointer width, native allocations, or heap sizing changed | Measure heap, native memory, and RSS |
| Throughput changes after moving to ARM64 | Different CPU, JIT, memory bandwidth, or native library | Benchmark identical workload on target |
| Agent fails to attach | Incompatible agent binary or missing permission | Update agent and check vendor support |
| Rollback fails | Rollback image/JDK exists only for old architecture | Prepare 64-bit rollback runtime before rollout |

## 15. Acceptance Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| U1 | Identify OS architecture | Distinguishes x86, x64, and AArch64 |
| U2 | Inspect Java binary with `file` or matching tool | Confirms runtime bitness/architecture |
| U3 | Run `java -XshowSettings:properties -version` | Records vendor, version, OS, and architecture |
| U4 | Check JDK vendor support matrix | Target is within supported scope |
| U5 | Build pure-Java application | JAR runs on compatible target JVMs |
| U6 | Scan dependencies for native binaries | No wrong-architecture native libraries remain |
| U7 | Load JNI/JNA/FFM on x64 | Native calls succeed |
| U8 | Load JNI/JNA/FFM on AArch64 if target supported | Native calls succeed on ARM64 |
| U9 | Build `jlink` image for target | Runtime image runs on exact target |
| U10 | Build `linux/amd64` container | Image runs on amd64 nodes |
| U11 | Build `linux/arm64` container | Image runs on arm64 nodes |
| U12 | Inspect multi-platform manifest | Registry holds expected platform variants |
| U13 | Run integration/E2E tests | Business logic and data are correct |
| U14 | Benchmark heap/RSS/CPU/latency | Meets capacity budget and SLOs |
| U15 | Check agents, monitoring, diagnostics | Operational tooling is compatible |
| U16 | Canary rollout | No guardrail breaches |
| U17 | Rollback on 64-bit target | Previous runtime starts and SLOs recover |
| U18 | Rehearse restore/DR | Recovery succeeds on supported target runtime |

## 16. Comprehensive Practical Exercise

An internal service runs on 32-bit x86 Linux with an older JDK. The application uses a pure-Java JAR, a JNI library for data compression, and a native APM agent. New infrastructure can provision Linux x86-64 or Linux AArch64.

Execute:

1. Record OS version, CPU architecture, process bitness, and current JDK vendor/version.
2. Check JDK 25/27 runtime availability by vendor for Linux x64 and AArch64.
3. Inventory all `.so` files, JNI/JNA/FFM, and native agents.
4. Confirm whether the compression library and APM agent vendors ship 64-bit binaries for both targets.
5. Rebuild the native library if source and toolchain permit.
6. Build the application JAR and verify pure-Java code contains no 32-bit assumptions.
7. Build runtime images or container images for each target.
8. Run integration tests and benchmarks on x64; repeat on AArch64 if evaluating that target.
9. Compare CPU, RSS, throughput, and p99 latency.
10. Create a multi-platform manifest if deploying both architectures.
11. Rehearse canary and rollback to the previous 64-bit runtime.
12. Document the final target decision along with reasons for excluding unsupported targets.

**Acceptance deliverables:** OS/JDK/CPU inventory, target runtime availability table, native dependencies list, per-target Docker/`jlink` artifacts, test/benchmark results, and rollout/rollback runbook.

## 17. Pre-Upgrade Checklist

- Verified accurately whether the system is 32-bit x86 or x86-64.
- Remembered the Windows 32-bit x86 port was removed in JDK 24; Linux 32-bit x86 in JDK 25.
- Did not confuse 32-bit x86 removal with removing all 32-bit architectures.
- Did not assume every vendor shares the same OS/architecture matrix.
- Confirmed 64-bit OS and target CPU are supported.
- Checked JDK vendor, update release, certification, and support lifecycle.
- Checked JNI/JNA/FFM, native agents, JavaFX, and native helpers.
- Verified architectures of every `.so`, `.dll`, and `.dylib`.
- Distinguished portable JARs from JVMs/runtime images/native binaries.
- Did not treat `--release` as a CPU architecture selector.
- Built `jlink`/native images/containers separately per target platform.
- Verified multi-platform image manifests and base image variants.
- Re-benchmarked heap, RSS, CPU, throughput, and tail latency.
- Tested diagnostics, monitoring, backup, and restore.
- Prepared a tested 64-bit rollback runtime before cutting over production.

## Official References

- [JEP 449 — Deprecate the Windows 32-bit x86 Port for Removal](https://openjdk.org/jeps/449): deprecation milestone for Windows 32-bit x86 in JDK 21.
- [JEP 479 — Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479): removal of Windows 32-bit x86 port in JDK 24.
- [JEP 501 — Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501): deprecation milestone for Linux 32-bit x86 in JDK 24.
- [JEP 503 — Remove the 32-bit x86 Port](https://openjdk.org/jeps/503): removal of remaining 32-bit x86 port in JDK 25.
- [Inside.java — What's New in JDK 25](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/): summary of 32-bit x86 port removal in JDK 25.
- [Eclipse Temurin 25 — Deprecated and Unsupported Capabilities](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features): confirms status of Windows/Linux 32-bit x86 and notes on the Zero port.
- [Oracle JDK 25 Certified System Configurations](https://www.oracle.com/java/technologies/javase/products-doc-jdk25certconfig.html): Oracle-certified OS/CPU matrix for JDK 25.
- [Oracle JDK 27 Certified System Configurations](https://www.oracle.com/java/technologies/javase/products-doc-jdk27certconfig.html): Oracle-certified OS/CPU matrix for JDK 27; only 64-bit JVMs are certified.
- [Oracle Java Downloads](https://www.oracle.com/java/technologies/downloads/): binary packages and target architectures offered by Oracle for JDK 25/27.
- [Oracle JDK Script-Friendly URLs](https://www.oracle.com/apac/java/technologies/jdk-script-friendly-urls/): OS/architecture naming in JDK distribution URLs and checksum verification.
- [Oracle JDK 25 — Preparing for Migration](https://docs.oracle.com/en/java/javase/25/migrate/preparing-migration.html): process for checking applications, dependencies, compilation, and `jdeps` during upgrade.
- [Oracle JDK 26 — jlink Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html): building custom runtime images from modules and dependencies.
- [Docker — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): building images for `linux/amd64`, `linux/arm64`, native builders, and emulation.
- [Oracle JDK 25 — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/25/migrate/migrating-jdk-8-later-jdk-releases.html): considerations when applications use JNI and native access.
