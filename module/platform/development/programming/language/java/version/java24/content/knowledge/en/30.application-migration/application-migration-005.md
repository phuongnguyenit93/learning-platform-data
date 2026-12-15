# Assessing Security Manager, JNI, Unsafe, and Platform Impact When Upgrading Applications to Java 24+

> **Chapter:** Upgrading Applications to Java 24  
> **Module:** `JAVA_VERSION_JAVA24` — examining Java 24 capabilities that remain useful on newer JDKs (Stream Gatherers, Class-File API, virtual threads, AOT, post-quantum cryptography), distinguishing standard features from version-dependent behavior to guide adoption, testing, and upgrades.  
> **Reference date:** 29/11/2026. Practical scope is **migrating live Java applications to JDK 24, 25, or 27**, focusing on four risks: **disabled Security Manager; JNI/FFM permissions; `sun.misc.Unsafe` warnings; and 32-bit architectures/OS/JVMs**. Only currently valid APIs, mechanisms, and methods are recommended; legacy feature coverage exists solely to identify, handle, and remove them.

## 1. The Right Mindset: "Compiles" Does Not Mean "Upgraded Successfully"

Suppose a Java system consists of:

- A **REST service** and framework libraries using Java bytecode; one plugin previously relied on the **Security Manager** to restrict file reads and network calls.
- A compression library or database connector using **JNI** via `System.loadLibrary(...)` and `native` methods.
- A high-performance synchronization dependency using **`sun.misc.Unsafe`** for field offsets/CAS; the application never calls Unsafe directly.
- Certain hosts still running **32-bit Windows/Linux x86** or shipping 32-bit DLLs/`.so`s, while the new environment targets JDK 25 LTS or JDK 27.

When switching JVMs, these four issues **cannot be solved by one universal JVM flag**:

1. **Security Manager:** **cannot be re-enabled** starting in JDK 24 — requires changing **isolation architecture and security model**, not loosening permissions.
2. **JNI/FFM:** still supported, yet restricted native operations require **per-module native access** — grant `--enable-native-access` to the right targets and test with `--illegal-native-access=deny`.
3. **Unsafe:** memory-access methods deprecated for removal since JDK 23 and warned since JDK 24 — **update code/libraries**, test with `--sun-misc-unsafe-memory-access=deny`.
4. **Platform:** 32-bit Windows x86 HotSpot was removed in JDK 24; remaining 32-bit Linux x86 was removed from HotSpot in **JDK 25** — requires **a supported JVM/OS/CPU plus matching native binaries**.

**Goal:** build an **evidence-backed risk register**, separating source-code changes, runtime policies, dependency upgrades, and infrastructure migration; establish **CI quality gates** and verifiable, reversible rollouts.

### 1.1. Distinct Detection Mechanisms

| Risk axis | Impact upon JDK upgrade | Primary evidence | Remediation |
|---|---|---|---|
| **Security Manager** | JVM refuses to start with enable flags; manager-installing code throws; old "sandbox" stops working. | Launchers, `jdeprscan`, source scan, integration tests, threat model. | Remove flags/code; move isolation to OS/container/VM/process boundaries. |
| **Restricted JNI/FFM** | Warnings today; future JVMs may deny unless the module is granted access. | `jnativescan`, warnings, `Module.isNativeAccessEnabled()`, `deny` test. | `--enable-native-access=moduleName` or `ALL-UNNAMED` as appropriate; prefer named modules. |
| **`sun.misc.Unsafe`** | Warnings when calling memory methods; `deny` throws `UnsupportedOperationException`. | JFR, `debug` stacks, `jdeps --jdk-internals`, `deny` test. | Upgrade libraries, adopt `VarHandle`/FFM/atomic APIs. |
| **32-bit x86/ABI** | No current HotSpot JDK build available, native library load failures or crashes. | Vendor matrix, CPU/OS/JVM identity, `file/readelf` or PE inspection. | Move OS/CPU/JVM to x64/ARM64, rebuild JNI/FFM binaries, isolate legacy devices via adapters. |

### 1.2. Verifying at the Right Responsibility Layer

```mermaid
flowchart TD
    S["Java app / framework / plugins"] --> C["JCA, class loading, FFM, JNI, Unsafe dependencies"]
    C --> J["JDK runtime: version, providers, module permissions"]
    J --> P["OS + CPU ISA + ABI + process sandbox"]
    P --> N["Native DLL/SO, drivers, HSM/agents"]
    S --> R["Startup / request / batch workloads"]
    R --> Q["Diagnostics, integration tests, CI gates"]
    Q --> D{"Security + compatibility + SLA pass?"}
    D -->|"No"| F["Fix the offending layer"]
    F --> Q
    D -->|"Yes"| G["Canary, rollback, expand rollout"]
```

A smoke test running only `java -version` proves the executable exists; it **does not** prove the application, native agents, legacy Security Manager assumptions, and business flows are compatible.

## 2. JDK 17 → 27 Timeline: Separating Deprecated, Disabled, and Removed

| JDK | Key milestone | Actionable status in 2026 |
|---|---|---|
| **JDK 17** | [JEP 411](https://openjdk.org/jeps/411): Security Manager deprecated for removal. | Identify `java.policy`/`doPrivileged` patterns in old code; no longer treat as viable. |
| **JDK 22** | [JEP 454](https://openjdk.org/jeps/454): FFM API becomes **standard**; `VarHandle` standard since JDK 9. | Standard replacements exist for suitable Unsafe/JNI needs. |
| **JDK 23** | [JEP 471](https://openjdk.org/jeps/471): `sun.misc.Unsafe` memory-access methods **deprecated for removal**. | Begin caller inventory and dependency upgrades. |
| **JDK 24** | [JEP 486](https://openjdk.org/jeps/486): Security Manager **permanently disabled**. | Startup `-Djava.security.manager=allow/default` **fails**, `System.setSecurityManager` rejected. |
| **JDK 24** | [JEP 472](https://openjdk.org/jeps/472): JNI loading/binding aligns with FFM's restricted native access policy. | Warns by default if module lacks grant; configure `--enable-native-access` per module. |
| **JDK 24** | [JEP 498](https://openjdk.org/jeps/498): runtime warnings for `Unsafe` memory-access methods. | `--sun-misc-unsafe-memory-access=warn` default; `debug/deny` aid investigation. |
| **JDK 24** | [JEP 479](https://openjdk.org/jeps/479) **removes 32-bit Windows x86 HotSpot**, [JEP 501](https://openjdk.org/jeps/501) **deprecates 32-bit Linux x86 port**. | Do not build new infrastructure on 32-bit Windows x86 JDK 24; prepare to leave 32-bit Linux x86. |
| **JDK 25** | [JEP 503](https://openjdk.org/jeps/503): **removes remaining 32-bit x86 HotSpot ports**. | **Already removed**, not a future plan; x64/ARM64 is the standard path. |
| **JDK 27** | Oracle JDK 27 still documents **JNI/FFM native access default `warn`**, **Unsafe memory access default `warn`**, Security Manager still disabled. | Proactively test `deny` in CI; **do not claim JDK 27 removed the Unsafe class** or switched JNI to deny by default. |

**Use terminology accurately:**

- **Deprecated for removal:** API/mechanism still exists yet is flagged for removal (e.g., certain `sun.misc.Unsafe` methods).
- **Permanently disabled:** API may remain in the JDK, yet legacy security behavior cannot be used (Security Manager since JDK 24).
- **Removed:** source/build support or API no longer exists (32-bit x86 HotSpot port since JDK 25).
- **Warning by default:** runtime permits execution yet emits a signal ahead of tightening restrictions (JNI/FFM and Unsafe in JDK 27).

Do not copy JDK 21 notes saying "this flag will be removed in the future" while ignoring that several milestones **have already occurred** in JDK 24 and 25.

## 3. Impact 1 — The Security Manager Cannot Be Re-Enabled

### 3.1. What JEP 486 Changed

**JDK 24/JEP 486** permanently disables the Security Manager. Per [Oracle JDK 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html):

- The JVM **fails to start** if the launcher attempts to enable/allow the Security Manager via `-Djava.security.manager`, `-Djava.security.manager=allow`, `default`, or a custom class.
- Calling `System.setSecurityManager(...)` throws **`UnsupportedOperationException`**; `System.getSecurityManager()` always returns `null`.
- `SecurityManager.check*` methods or `AccessController.checkPermission` **no longer provide permission-sandboxing semantics**; many throw unconditionally, while `AccessController.doPrivileged(...)` simply executes the action as when no manager is present.
- **`java.home/conf/security/java.policy` has been removed**; **Security Manager-specific** security/system properties like `java.security.policy`/`policy.url.n` have no effect.
- Related APIs may remain in JDK 24–27 for source/binary compatibility, yet **legacy behavior is unrecoverable**; API removal plans continue.

**Do not confuse two files:** `java.policy` for the **legacy Security Manager** was removed; **`java.home/conf/security/java.security`** remains critical for JSSE, providers, and cryptographic algorithms. **Do not delete `java.security` during Security Manager migration.**

### 3.2. Classifying Source Code Using Security Manager

| Legacy code pattern to find | JDK 24–27 behavior | Fix direction |
|---|---|---|
| Launcher `-Djava.security.manager=allow`, `=default`, custom class name. | JVM **fails at startup**. | Remove option, move security boundary outside the JVM. |
| `System.setSecurityManager(custom)` | Throws `UnsupportedOperationException`. | Remove manager installation; redesign sandbox/protection model. |
| `System.getSecurityManager() != null` | Always `false`; guarded code path is skipped. | Do not rely on it to block I/O; enforce authorization/OS rules. |
| `AccessController.doPrivileged(...)` | Runs action directly without privilege escalation semantics. | Remove dependency if appropriate; verify business/security assumptions. |
| `AccessController.checkPermission(...)`, `Policy.setPolicy(...)` | May throw unconditionally per Oracle docs. | **Replace authorization logic**, rather than catching and ignoring exceptions. |
| `java.policy` / policy grants for files/sockets/properties. | Policy no longer protects the app. | Replace with OS service accounts, filesystem ACLs, network policies, containers/VMs, and application controls. |
| RMI remote class downloading relying on Security Manager. | Remote codebase class downloading removed from default mechanism. | Use trusted artifacts and controlled deployment; evaluate SPI if genuinely needed. |

**Severe hazard:** if an old plugin/scripting engine relied on the Security Manager to sandbox untrusted code, **merely removing the JVM option gives the plugin full process privileges**. The application might boot again while **losing its security boundary**. This is a **P0** threat-model issue, not a routine deprecation warning.

### 3.3. Intentional Legacy Startup Testing

Example **to test failure behavior**, not a recommended configuration:

```bash
# ANTI-EXAMPLE: JDK 24–27 rejects enabling the Security Manager.
java -Djava.security.manager=allow -version

# CORRECT: do not use Security Manager; run the app in an environment
# with approved OS permissions and resource limits.
java -jar service.jar
```

There is no need to run the anti-example in real environments if source/build metadata already confirms it. JDK 24/27 docs confirm this is a **JVM initialization error**, with no flag to downgrade it to a warning.

### 3.4. Scanning Source and Libraries

```bash
# Run the target JDK's tool against the actual built artifact.
jdeprscan --for-removal --release 27 service.jar

# Search JVM flags and source API references across relevant text files.
grep -RInE --include='*.sh' --include='*.java' --include='*.yml' \
  --include='*.yaml' --include='*.properties' \
  'java\.security\.manager|java\.security\.policy|setSecurityManager|AccessController|Policy\.setPolicy' .
```

`jdeprscan` reports deprecated APIs in class files it can scan, **not whether every execution path ever enabled a Security Manager**. Checks involving reflection, agents, dependencies, or shell-generated flags must be supplemented with static audits, source/dependency inventories, and runtime smoke tests.

### 3.5. Replacing In-Process Sandboxes with Proper Isolation Layers

```mermaid
flowchart LR
    A["Trusted Java Application"] -->|"Authenticated IPC/gRPC/HTTP protocol"| B["Worker process running plugin"]
    B --> C["Unprivileged OS user"]
    B --> D["Restricted filesystem/container"]
    B --> E["Network egress policy"]
    B --> F["CPU/memory/time limits"]
```

A viable model:

1. **Run untrusted plugins in separate processes/containers/VMs**, without granting the main application's full filesystem/network access.
2. **Drop OS privileges:** unprivileged user, least-privilege ACLs, read-only root filesystem where suitable, seccomp/AppArmor/SELinux, network egress restrictions, and secrets isolation.
3. **Use an authenticated communication protocol** with schemas, authorization, timeouts, size limits, and rate limits; do not use unguarded Java object serialization for plugin input.
4. **Enforce resource limits and lifecycle**: CPU/memory quotas, process termination, audit logs, image signatures/SBOM, rollout/rollback.
5. **Test negative security cases**: plugins attempting unauthorized file reads, forbidden endpoint calls, or reading main-service tokens must be blocked.

**Know the limits:** A Docker container running with all capabilities, full host mounts, and unrestricted networking **does not automatically become a secure sandbox**. Another Java worker inside the same process or solely using a separate `ClassLoader` **is not** a security boundary replacing the Security Manager.

## 4. Impact 2 — JNI and FFM Governed by Per-Module Native Access

### 4.1. Why Must Native Access Be Declared?

**JNI** loads `.so/.dll/.dylib` libraries and binds native methods, executing machine code outside the JVM's memory-safety guarantees. **FFM (Foreign Function & Memory API)** is a **standard API since JDK 22**, supporting off-heap memory and native calls with safer structure. Restricted FFM operations like creating downcall handles or loading libraries also carry risk.

**JEP 472 in JDK 24** applies a unified native-access restriction policy across JNI and FFM. On Oracle JDK 27:

- `--enable-native-access=M1,M2` **grants permission to the listed named modules**.
- `--enable-native-access=ALL-UNNAMED` grants permission to **every unnamed module on the classpath**, **not a single JAR**.
- `--illegal-native-access=warn` remains the **default**, permitting execution while emitting at most one warning per module.
- `--illegal-native-access=deny` blocks restricted operations with **`IllegalCallerException`** if the module lacks a grant.
- `--illegal-native-access=allow` permits silently without warning; **do not use as a long-term migration measure**.
- A **future** JDK release is expected to change the default to `deny`; **do not claim JDK 27 has already switched to deny**.

**Native access flags do not grant the Java module OS permissions to execute arbitrary binaries.** Loader rules, architecture, library paths, permissions, ABI, and native code correctness remain independent requirements.

### 4.2. Two Distinct Ways to Grant Permission

```bash
# 1. Modular app: grant per module performing restricted JNI/FFM operations.
java --enable-native-access=com.acme.nativebridge,com.vendor.codec \
  --illegal-native-access=deny \
  --module-path mods:libs \
  --module com.acme.service/com.acme.service.Main

# 2. Classpath app requiring native access from unnamed modules.
java --enable-native-access=ALL-UNNAMED \
  --illegal-native-access=deny \
  -cp "app.jar:lib/native-wrapper.jar" com.acme.Main
```

Colons `:` in `--module-path`/`-cp` are Linux/macOS separators; **Windows uses `;`**. The named-module list in `--enable-native-access` always uses **commas**. An app launched via `java -jar app.jar` on the classpath may also require `ALL-UNNAMED`, which is a **broad privilege** — consider moving native libraries to the module path once dependency JPMS readiness is verified.

### 4.3. Which Module Needs the Grant?

For JNI:

- **Loading a library:** permission belongs to the module of **code calling `System.loadLibrary` / `System.load`**.
- **Binding a native method:** permission belongs to the module **declaring the `native` method**, not every module that calls it.

For FFM:

- Permission belongs to the module containing **the caller of a restricted method** such as `Linker.downcallHandle(...)`, `SymbolLookup.libraryLookup(...)`, or `MemorySegment.reinterpret(...)`.
- Not **every** FFM operation is restricted; for example, allocating via `Arena` and supported bounds-checked `MemorySegment.get/set` do not require full native privileges.

```mermaid
flowchart LR
    A["com.acme.api / Main"] --> B["com.vendor.nativebridge"]
    B --> C["System.loadLibrary / native declaration"]
    D["--enable-native-access=com.vendor.nativebridge"] -.-> B
    E["Do not blindly grant to com.acme.api"] -.-> A
```

**Common mistake:** Granting `--enable-native-access=com.acme.api` because it contains `main`, whereas the native library `com.vendor.nativebridge` actually performs the restricted operation. Read warnings, `jnativescan`, source/bytecode, and runtime configs to identify the right module name.

### 4.4. Distinguishing Native Access, Reflection, and Security Manager

| Issue | Proper tool/fix | Do not substitute |
|---|---|---|
| Restricted JNI/FFM operations lack permission | `--enable-native-access=<module>`, test `--illegal-native-access=deny`. | `-Djava.security.manager=allow`, `--add-opens`. |
| Reflective access blocked by module encapsulation | Upgrade library, open targeted packages with `--add-opens` while needed. | `--enable-native-access`. |
| Unsupported Unsafe memory-access APIs | Replace code/lib, test with `--sun-misc-unsafe-memory-access=deny`. | `--enable-native-access`. |
| Isolating untrusted plugin code | OS/container/VM/process sandbox and app authorization. | Java Security Manager, `--enable-native-access`. |

**Do not treat `--enable-native-access=ALL-UNNAMED` as an "allow all JNI, Unsafe, and Security Manager" switch.** These three policies are independent.

## 5. Impact 3 — Unsafe Warnings Signal Dependencies Must Be Replaced

### 5.1. Is Unsafe Kept or Removed?

**JEP 471** (JDK 23) deprecated for removal **the memory-access methods that have replacements** in `sun.misc.Unsafe`; **JEP 498** (JDK 24) emits warnings when those methods are called. **Oracle JDK 27 still retains the class and warning mechanism**; do not state that JDK 27 has removed `sun.misc.Unsafe` entirely.

Status of `--sun-misc-unsafe-memory-access` in JDK 27:

| Mode | Behavior | Appropriate usage |
|---|---|---|
| **`warn`** | Permits method; at most **one JVM warning** on first use of a memory-access method. | Current **default**, signal to open an investigation. |
| **`debug`** | Permits and prints warning + stack trace **on every call**. | Low-traffic test/staging, time-boxed due to high log volume. |
| **`deny`** | Rejects with **`UnsupportedOperationException`** on every call. | CI/integration; reveals flows that will break as the JVM tightens policy. |
| **`allow`** | Permits without warning. | Discouraged; hides dependencies and leaves you unprepared for the future. |

```bash
# Use on JDK 24–27 in a controlled integration-test environment.
java --sun-misc-unsafe-memory-access=debug -jar service.jar

# Test the future path: reject obsolete memory-access methods.
java --sun-misc-unsafe-memory-access=deny -jar service.jar
```

**Important:** A dependency may emit no warning at startup because the class/method has not executed yet. `warn` also prints **only one warning per JVM**. A single clean run **does not prove no call sites remain**.

### 5.2. Supported Replacement APIs

| Legacy Unsafe pattern | Modern replacement | What must be tested |
|---|---|---|
| Raw-offset reads/writes of fields or array elements | **`VarHandle`** or normal Java APIs. | Bounds, access control, type, and memory ordering. |
| CAS/compare-and-swap, atomic increments | **`VarHandle.compareAndSet/getAndAdd`** or `java.util.concurrent.atomic`. | Atomicity, visibility, contention, ABA/linearizability if applicable. |
| Off-heap memory access via raw addresses | **FFM `Arena` + `MemorySegment` + `ValueLayout`**. | Lifetime, confinement, bounds, layout, alignment, byte order. |
| Memory region copying | `MemorySegment.copy` when both regions are validly represented. | Overlap, size, and performance. |
| Custom lock-free queues/maps | Prefer supported collections/concurrency APIs. | Multi-threaded correctness, throughput, and tail latency. |

When migrating to `VarHandle`, do not casually swap `getObjectVolatile` for `getOpaque`: memory-ordering semantics can differ. Likewise, FFM does not make a library safe if code `reinterpret`s invalid addresses, calls native code recklessly, or retains segments after an `Arena` closes.

### 5.3. Dependency Upgrades Are Usually the First Step

Most apps do not call Unsafe directly; it lives inside codecs, serialization libraries, ORMs/frameworks, concurrent data structures, bytecode generators, or native bridges. Workflow:

1. Read warning/JFR/debug stacks to locate the class and artifact/JAR.
2. Check the dependency tree/SBOM to see if the package is direct or transitive.
3. Identify a vendor release **supporting JDK 24–27** or free of the obsolete APIs.
4. Upgrade the dependency and run integration/concurrency/performance tests; **do not** binary-patch classes yourself and call it done.
5. Re-run `--sun-misc-unsafe-memory-access=deny` and static scans against the final artifact.

**Do not use `--add-opens`, `--enable-native-access`, or `-Djava.security.manager` to silence Unsafe errors.** Those are separate mechanisms and do not change the deprecation state of memory-access methods.

## 6. Impact 4 — 32-Bit x86 HotSpot Ports Have Been Removed

### 6.1. Platform Timeline

| OS/architecture | JDK 24 | JDK 25–27 |
|---|---|---|
| **32-bit Windows x86 HotSpot** | **Removed** per JEP 479. | Not restored. |
| **32-bit Linux x86 HotSpot** | **Deprecated for removal** per JEP 501. | **Removed** starting in JDK 25 per JEP 503. |
| **Windows/Linux x64 or Linux AArch64** | Suitable builds available per vendor/OS. | Standard choices; **still check the certified platform matrix** for the exact JDK and OS. |
| **Zero interpreter / 32-bit x86 vendor forks** | Special availability depending on build. | Not equivalent to HotSpot with an optimizing x86 JIT; accept only after verifying support and benchmarks. |

**Common misconception:** "Java bytecode is CPU-independent" does not mean new JVMs exist for every CPU. A **32-bit x86 JNI library cannot be loaded into an x64 JVM** in the same process, even with Windows x64 WoW64 or Linux multilib.

### 6.2. What to Check When Moving from 32-Bit x86 → x64/ARM64

| Layer | Mandatory checks |
|---|---|
| **Host CPU/OS** | Does the CPU support target ISA? Is OS/userland 64-bit? Are OS version and libc/loader compatible? |
| **JDK binary** | Supported vendor, feature/update release, patches, and distro/OS; native JVM binary matches ISA. |
| **JNI/JNA/FFM** | DLL/.so/.dylib matches **bitness, ISA, ABI, and dependencies**; native code paths exist on the new architecture. |
| **Native agents/HSM/drivers** | JVMTI profilers, PKCS#11 modules, hardware vendor middleware, codec/ML runtimes have supported releases. |
| **FFM/JNI data layouts** | 4→8 byte pointers, `sizeof(long)` differs across Windows LLP64/Linux LP64, struct padding/alignment, callbacks. |
| **Persistence/protocol** | Never serialize raw pointers/object offsets/native memory structs; use fixed-width types and schema versions. |
| **Build & packaging** | Java bytecode `javac --release` differs from native compiler targets; `jlink`/`jpackage` images are OS/CPU-specific. |
| **Containers** | OCI multiarch manifests include real **native variants**, not an amd64 artifact mislabeled `linux/arm64`. |
| **Performance** | Heap/RSS, GC, throughput, p95/p99, startup, CPU/memory quotas on target runtime/hardware. |

### 6.3. Linux, Windows, and Native Library Inspection

```bash
# Linux: inspect kernel/OS/userland and actual JVM.
uname -m
getconf LONG_BIT
command -v java
java -version
java -XshowSettings:properties -version 2>&1 |
  grep -E 'os.arch|java.vm.name|java.home'

# Inspect ELF executable and native library.
file -L "$(command -v java)"
file -L libfoo.so
readelf -h libfoo.so | grep -E 'Class:|Machine:'
```

```powershell
# Windows PowerShell: OS, Java path, and JVM properties.
(Get-CimInstance Win32_OperatingSystem).OSArchitecture
[Environment]::Is64BitOperatingSystem
Get-Command java | Select-Object Source
java -version
java -XshowSettings:properties -version 2>&1 |
  Select-String 'os.arch|java.vm.name|java.home'

# When Visual Studio Build Tools are available:
dumpbin /headers .\native\foo.dll |
  Select-String 'machine'
```

**Interpret output accurately:** `[Environment]::Is64BitProcess`, if used, measures the **PowerShell process**, not directly the Java process. `uname -m` reports kernel/CPU, whereas `getconf LONG_BIT` reports userland; do not substitute one check for the other. `file/readelf/dumpbin` inspect binary metadata, **and do not prove all transitive native dependencies and ABI functions are compatible**.

### 6.4. What to Do About Hardware That Cannot Leave 32-Bit x86

Prefer **isolating the 32-bit x86 driver/device into a dedicated adapter process** or replacing hardware, communicating with the x64/ARM64 Java service over authenticated IPC/mTLS/versioned protocols with explicit access controls. Treat the Zero interpreter or vendor-maintained legacy JDKs strictly as **time-boxed exceptions** with dedicated security-patching processes. **Do not** continue teaching 32-bit x86 HotSpot JDK 25/27 builds via an obsolete `--with-target-bits=32` flag.

## 7. Root-Cause Matrix — Do Not Use the Wrong Flag for the Wrong Error

| Symptom | Root-cause axis | Proper fix |
|---|---|---|
| JVM startup prints `Enabling a Security Manager is not supported`. | **Security Manager** | Remove all enable flags and redesign sandbox/process isolation. |
| `System.setSecurityManager(...)` throws `UnsupportedOperationException`. | **Security Manager** | Update code/library; do not call API to install manager. |
| Java logs emit restricted method / native library load warnings. | **JNI/FFM** | Grant native access to the **module performing the operation**, test `--illegal-native-access=deny`. |
| `IllegalCallerException` under native `deny`. | **JNI/FFM** | Identify module missing native privilege or remove restricted operation. |
| `UnsupportedOperationException` under `Unsafe ...=deny`. | **Unsafe** | Upgrade dependency or replace with `VarHandle`/FFM. |
| `WARNING: ... sun.misc.Unsafe::objectFieldOffset`. | **Unsafe** | Trace caller/JFR and dependency, do not use `--enable-native-access`. |
| `UnsatisfiedLinkError: wrong ELF class / Can't load IA 32-bit DLL`. | **Platform/ABI** | Supply 64-bit binary matching OS/ISA and ABI; native privilege flags cannot convert binaries. |
| No upstream Linux i686 HotSpot build for JDK 25+. | **Platform** | Move to x64/AArch64, vendor-certified builds, or split legacy adapter. |
| `InaccessibleObjectException` reflecting into JDK internals. | **Module encapsulation** | Upgrade library, narrow `--add-opens` if truly needed; **distinct from JNI and SM**. |
| TLS PKIX/cipher/handshake failure after JDK swap. | **Separate JSSE/security policy** | Check truststore, CA chain, SAN, provider, and active algorithms; unrelated to Security Manager. |

**Prioritization rule:** one app can harbor **multiple independent errors**. For example, removing a Security Manager flag lets the JVM start, then a JNI library lacks an ARM64 build, and then an Unsafe method only fires during batch processing. Run the full test matrix rather than stopping at the first error.

## 8. Java Example 1 — Self-Inspecting Target JVM, Module, and Architecture

This program uses **standard Java APIs** present in JDK 24+, **without calling Security Manager or Unsafe**. It prints traces worth keeping in a migration report, while **avoiding raw JVM input arguments** to prevent leaking passwords/tokens.

File `MigrationRuntimeAudit.java`:

```java
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;
import java.security.Security;

public final class MigrationRuntimeAudit {
    private static String property(String key) {
        String value = System.getProperty(key);
        return value == null ? "<unset>" : value;
    }

    public static void main(String[] args) {
        Module owner = MigrationRuntimeAudit.class.getModule();

        System.out.println("JDK: " + Runtime.version());
        System.out.println("VM: " + property("java.vm.name"));
        System.out.println("VM vendor: " + property("java.vm.vendor"));
        System.out.println("OS: " + property("os.name"));
        System.out.println("OS arch: " + property("os.arch"));
        System.out.println("OS version: " + property("os.version"));
        System.out.println("java.home: " + property("java.home"));
        System.out.println("Module: "
                + (owner.isNamed() ? owner.getName() : "ALL-UNNAMED"));
        System.out.println("Native access allowed for this module: "
                + owner.isNativeAccessEnabled());
        System.out.println("Native address bits: "
                + (ValueLayout.ADDRESS.byteSize() * 8));
        System.out.println("Byte order: " + ByteOrder.nativeOrder());
        System.out.println("JCA disabled TLS algorithms: "
                + Security.getProperty("jdk.tls.disabledAlgorithms"));
    }
}
```

Compile and run:

```bash
javac --release 24 MigrationRuntimeAudit.java
java MigrationRuntimeAudit

# Test granting unnamed module solely to observe the difference.
java --enable-native-access=ALL-UNNAMED MigrationRuntimeAudit
```

**Correct takeaways from output:** `Module.isNativeAccessEnabled()` reports **the permission of this class's module**, not whether all other libraries have been granted access. `ValueLayout.ADDRESS.byteSize()` reflects the **native address width of the running JVM's ABI**, **not whether every JNI library is compatible**. The `jdk.tls.disabledAlgorithms` property adds one security policy detail without testing handshakes; PKIX/TLS requires dedicated testing. **Do not use this output as sole proof of security compliance.**

**Do not try to verify Security Manager status by calling `System.getSecurityManager()`.** On JDK 24+ that API always returns `null` and is slated for removal; auditing version/source/launchers and threat models is far more reliable.

## 9. Java Example 2 — Testing JNI/FFM Permissions Separately from Native Binary Errors

To demonstrate the permission model **without requiring a C compiler or shared library**, use a restricted FFM method: create a downcall handle yet **do not invoke the handle**.

File `NativeAccessPolicyProbe.java`:

```java
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.invoke.MethodHandle;

public final class NativeAccessPolicyProbe {
    public static void main(String[] args) {
        Module module = NativeAccessPolicyProbe.class.getModule();
        System.out.println("Owner module: "
                + (module.isNamed() ? module.getName() : "ALL-UNNAMED"));
        System.out.println("Enabled: " + module.isNativeAccessEnabled());

        // Restricted: creates a downcall handle, DOES NOT invoke a real native function.
        MethodHandle handle = Linker.nativeLinker()
                .downcallHandle(FunctionDescriptor.ofVoid());
        System.out.println("Handle type: " + handle.type());
    }
}
```

Run three scenarios on JDK 24–27:

```bash
javac --release 24 NativeAccessPolicyProbe.java

# A: not granted, default warn => warns yet continues.
java NativeAccessPolicyProbe

# B: not granted, explicit deny => IllegalCallerException.
java --illegal-native-access=deny NativeAccessPolicyProbe

# C: unnamed granted, deny the rest => succeeds.
java --enable-native-access=ALL-UNNAMED \
  --illegal-native-access=deny NativeAccessPolicyProbe
```

In run **C**, `Enabled: true` and handle creation succeeds; exact handle type formatting may vary across API/implementations. Run **B failing is the expected result**, not a reason to turn on `allow`. This probe **loads no DLL/SO**, so missing-file `UnsatisfiedLinkError` does not mask native-privilege behavior.

**Do not confuse `downcallHandle` creation with real native invocation.** In real systems, also test `System.loadLibrary`, `native` declarations, FFM symbol lookups, ABI, CPU/OS, and vendor libraries. The classpath probe resides in the unnamed module; for named modules, replace `ALL-UNNAMED` with **the actual module name using FFM/JNI**.

## 10. Java Example 3 — Migrating Unsafe CAS to `VarHandle`

The new example **invokes no `Unsafe` methods at all**. It uses `VarHandle` and `getAndAdd` to update an atomic field on the Java heap:

File `ModernCounter.java`:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class ModernCounter {
    private volatile int value;

    private static final VarHandle VALUE;
    static {
        try {
            VALUE = MethodHandles.lookup()
                    .findVarHandle(ModernCounter.class, "value", int.class);
        } catch (ReflectiveOperationException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    public int incrementAndGet() {
        return (int) VALUE.getAndAdd(this, 1) + 1;
    }

    public int get() {
        return (int) VALUE.getVolatile(this);
    }

    public static void main(String[] args) {
        var counter = new ModernCounter();
        System.out.println(counter.incrementAndGet()); // 1
        System.out.println(counter.incrementAndGet()); // 2
        System.out.println(counter.get());             // 2
    }
}
```

Compile and run with **the same `deny` policy** used to validate large systems:

```bash
javac --release 24 ModernCounter.java
java --sun-misc-unsafe-memory-access=deny ModernCounter
```

Output:

```text
1
2
2
```

When replacing real lock-free data structures, verify **memory ordering, atomicity, overflow, thread contention, latency, linearizability**, and field access patterns, not just two increments as in the demo. For off-heap memory, move to **FFM `MemorySegment`/`Arena`** instead of applying `VarHandle` to raw numeric addresses. Calling restricted FFM methods to invoke C remains governed by the separate **native access** policy.

## 11. Java Example 4 — Replacing Unsafe Off-Heap with Lifetime-Managed FFM

The FFM API is **a standard solution**, not preview on JDK 24–27. For off-heap memory management **without invoking native functions**, many operations work **without `--enable-native-access`**.

File `SafeOffHeapBuffer.java`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class SafeOffHeapBuffer {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment data = arena.allocate(ValueLayout.JAVA_LONG);
            data.set(ValueLayout.JAVA_LONG, 0, 2026L);
            long value = data.get(ValueLayout.JAVA_LONG, 0);
            System.out.println("Value = " + value);
            System.out.println("Segment bytes = " + data.byteSize());
        }
        // Memory allocated in a confined arena is invalid after close;
        // do not retain raw pointers for further use.
    }
}
```

Run under strict policies:

```bash
javac --release 24 SafeOffHeapBuffer.java
java --sun-misc-unsafe-memory-access=deny \
  --illegal-native-access=deny \
  SafeOffHeapBuffer
```

Expected output:

```text
Value = 2026
Segment bytes = 8
```

**Key takeaway:** `Arena.allocate` and `MemorySegment.get/set` here use safe FFM operations. Both `deny` flags can be enabled together and succeed. If `Linker.downcallHandle(...)`, `SymbolLookup.libraryLookup(...)`, or `MemorySegment.reinterpret(...)` are later added, evaluate the **restricted native access** policy separately. For real native structs, declare alignment, padding, and byte order per the **target OS/CPU C ABI**; do not treat `JAVA_LONG` as C `long` across all OSes (Windows x64 LLP64 differs from Linux x64 LP64).

## 12. Static Scanning Before Running the App: Each Tool Has Its Scope

### 12.1. `jdeprscan` — APIs Deprecated for Removal

```bash
# Example on JDK 27 against a built JAR.
jdeprscan --for-removal --release 27 app.jar
```

Useful for detecting deprecated **Java SE APIs**, including Security Manager APIs in compiled code. **Do not use `jdeprscan` as sole evidence** for Unsafe, because `sun.misc.Unsafe` belongs to `jdk.unsupported` and Java SE deprecation scanning does not cover all JVM/vendor internals. `jdeprscan` can miss reflection, dynamic class loading, or libraries outside the scanned files.

### 12.2. `jdeps --jdk-internals` — Libraries Using JDK Internal APIs

```bash
# Use exact runtime-packaged classpath/dependency files.
jdeps --jdk-internals --multi-release 27 \
  --class-path "lib/*" app.jar
```

Use the **target JDK's** tool to interpret multi-release JARs and JDK APIs accurately. `jdeps` analyzes static linkage; it helps locate classes referencing `sun.misc.Unsafe`. It **does not confirm a method executed**, misses many reflective references, and does not rewrite code to replacement APIs automatically.

### 12.3. `jnativescan` — Restricted JNI/FFM Usage

```bash
# For JARs on the classpath; ":" is used on Linux/macOS.
jnativescan --release 27 \
  --class-path "app.jar:lib/nativebridge.jar" \
  --print-native-access

# For named modules:
jnativescan --release 27 \
  --module-path mods:libs \
  --add-modules com.acme.app \
  --print-native-access
```

`jnativescan` locates **`native` method declarations and restricted API call sites** in scanned class files. Run `--release 27` using **JDK 27's tool** or a tool documented to support that target; **do not** take a JDK 24 scanner and arbitrarily request release 27. For multi-release JARs, target release must match the runtime environment.

Output may list named modules or **`ALL-UNNAMED`** if classpath code needs native access. **Do not blindly copy all results into production flags:** verify functionality, ownership, and grant scope, and assess whether native libraries can move to named/automatic modules. Static scans may **miss** runtime-generated bytecode, lazy-loaded plugins, or dynamic references.

### 12.4. Auditing Source, Launch Scripts, and Dependency Graph

```bash
# Run in an authorized repository, filtering text files.
grep -RInE --include='*.java' --include='*.sh' \
  --include='*.properties' --include='*.yaml' --include='*.yml' \
  'java\.security\.manager|java\.security\.policy|SecurityManager|Unsafe|System\.loadLibrary|--illegal-native-access|--enable-native-access' .
```

In Windows PowerShell:

```powershell
Get-ChildItem -Recurse -File -Include *.java,*.ps1,*.yml,*.yaml,*.properties |
  Select-String -Pattern 'SecurityManager|sun.misc.Unsafe|System.loadLibrary|enable-native-access'
```

**Note:** A scanner run on a source repository may miss container entrypoints, generated startup scripts, `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS`, or deployed APM agents. Inspect **rendered Kubernetes manifests**, process command lines, image digests, and actually loaded native libraries as well.

### 12.5. Build Tools and "Run Before Recompiling"

Per the Oracle JDK Migration Guide, an effective approach is **running the existing artifact on the new JDK before recompiling**, then in parallel:

1. Update third-party libraries/frameworks and verify JDK support.
2. Run `jdeps`/`jdeprscan`/`jnativescan` on the artifact and dependencies.
3. Recompile when genuinely needed, with the appropriate `javac --release`.
4. Exercise workloads and platform-specific paths on the target OS/CPU.

**Reason:** Changing source level, bytecode version, frameworks, JVM vendor, CPU, and native drivers all at once makes it very hard to tell which change caused a regression. Capture a **baseline** and migrate in comparable steps.

## 13. Runtime Diagnostics with JFR, Logs, and `jcmd`

### 13.1. JFR Supplements Static Scanning

For **Unsafe**, since JDK 22 the **`jdk.DeprecatedInvocation`** event helps identify calls to JDK APIs deprecated for removal. Filter events where the method belongs to `sun.misc.Unsafe`; **do not treat event counts as invocation frequency**. This recording carries an important caveat: **enable JFR right at JVM startup** so you do not miss deprecated invocation events after classes/methods resolve. Attaching JFR late via `jcmd JFR.start` **is insufficient** to declare an application clean.

```bash
# Run staging / load test with authorized data collection.
java --sun-misc-unsafe-memory-access=warn \
  -XX:StartFlightRecording=filename=migration-audit.jfr,dumponexit=true,settings=profile \
  -jar app.jar

# Once the recording has been flushed:
jfr summary migration-audit.jfr
jfr print --events jdk.DeprecatedInvocation migration-audit.jfr
```

JFR also provides **`jdk.NativeLibraryLoad` and `jdk.NativeLibraryUnload`** to see which native libraries load/unload in the JVM. If a recording has few events, verify event settings, class-loading paths, and scenario coverage; **do not treat empty output as proof of no JNI/Unsafe usage**.

### 13.2. JNI Warnings and Unsafe Warnings Have Distinct Forms

```text
# EXAMPLE 1 — JNI/FFM:
WARNING: A restricted method in java.lang.System has been called
WARNING: Use --enable-native-access=... to avoid a warning

# EXAMPLE 2 — Unsafe:
WARNING: A terminally deprecated method in sun.misc.Unsafe has been called
WARNING: sun.misc.Unsafe::objectFieldOffset has been called by ...
```

One library can trigger **both warnings**, yet fixes differ:

- JNI/FFM: identify module and grant narrow permission, or remove native dependency.
- Unsafe: upgrade dependency or rewrite to standard APIs; **you cannot** grant JNI permission to "unlock" Unsafe.

**`--illegal-native-access=deny` throws `IllegalCallerException`**, whereas **`--sun-misc-unsafe-memory-access=deny` throws `UnsupportedOperationException`**. These exception types help classify root causes in logs, though frameworks may wrap them.

### 13.3. Controlled Stack Debugging

```bash
# Use in staging with bounded traffic and collection duration:
java --sun-misc-unsafe-memory-access=debug \
  -jar app.jar

# To trace back to the JAR when stacks only show class names:
java -Xlog:class+load=info:file=classes.log:uptime,level,tags \
  -jar app.jar
```

`debug` can print a **stack trace on every Unsafe call**, generating heavy I/O and sensitive class/path details. Do not leave it enabled indefinitely in production. Record **caller, method, JAR, owner, service feature, and JDK build**, then turn debug off. `-Xlog:class+load` helps tie classes to source artifacts, though it does not replace the dependency tree.

### 13.4. Distinguishing New Processes from Running Processes

```bash
# Run on the exact host/namespace with valid attach privileges.
jcmd -l
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 JFR.check

# If recording WAS started at JVM startup:
jcmd 12345 JFR.dump filename=migration-running.jfr
```

**Replace `12345` with the real PID.** `jcmd` must have permission to access the target Java process and may not exist inside custom runtime images. **Do not paste raw `VM.command_line` output into tickets** if it contains credentials/passwords; filter/redact sensitive values. Running `java -version` on a laptop **does not prove** the containerized service runs that same JDK.

## 14. Risk Assessment Matrix and Ownership

A successful upgrade assigns each finding an **impact level, owner, remediation plan, and test gate**. Do not prioritize merely by JVM warning counts.

| Level | Criteria | Examples | Decision |
|---|---|---|---|
| **P0 — Release blocker / security boundary violation** | App fails to start, loses sandbox, or data correctness/safety is compromised. | Security Manager protecting untrusted plugins; `-Djava.security.manager=allow` crashes JVM; JNI bitness mismatch on critical path. | **Do not roll out** until redesigned/fixed/tested. |
| **P1 — High operational risk** | Fails under `deny` in a critical flow or dependency lacks support on target JDK. | JNI connector ungranted; transport library has Unsafe hot path with fix available. | Prioritize in near sprint, monitored canary. |
| **P2 — Dependency present, unverified reachability or fallback exists** | Static scanner flags optional feature not yet exercised in CI. | Native plugin loaded only for rare feature, `Unsafe` in transitive dependency. | Expand test coverage, schedule library upgrade/removal. |
| **P3 — Controlled low risk** | Only in non-production test fixtures or supported time-boxed exceptions. | SM source in deprecated test module absent from runtime artifacts; 32-bit x86 adapter split into separate service with roadmap. | Track via guardrails, keep in inventory. |

### 14.1. Schema for a Risk Register Row

```text
Finding ID       : MIG-042
Axis             : Unsafe / JNI / Security Manager / Platform
Current/target   : 21.0.x -> 25.0.x / 27.0.x
Vendor + OS/CPU  : <exact JDK vendor/build, x64/ARM64, image digest>
Call site        : <class#method / JNI module / OS dependency>
Artifact         : <JAR, SO/DLL, Maven coordinate/version>
Runtime path     : <startup / API endpoint / batch / optional plugin>
Evidence         : <JFR, jdeps, jnativescan, deny stack, OS binary inspection>
Impact           : <startup error, boundary bypass, crash, p99, data error>
Priority         : <P0-P3 + rationale>
Owner            : <team/vendor>
Remediation      : <upgrade library / code rewrite / OS isolation / x64 build>
Test acceptance  : <named CI job, expected errors denied, SLO>
Deadline/rollback: <release deadline + tested fallback>
```

Do not use numbers like "5 DeprecatedInvocation events" to rate something P3. One event can correspond to a call site invoked **millions of times**, or a library triggered before late JFR attachment started. Prioritize by **business impact, reachability, and failure under deny**.

### 14.2. Ownership by Team

| Group | Responsibilities |
|---|---|
| **Application developers** | API deprecations, Security Manager/Unsafe code, business policies, integration tests. |
| **Library/framework maintainers** | Releases supporting JDK 24/25/27, removing unsafe internals, fixing JNI modules. |
| **Platform/DevOps** | JDK vendor/updates, JVM args, containers/OS/CPU, image digests, rollback. |
| **Security/PKI** | Threat model replacing Security Manager, app/container permissions, CVEs/keystores/policies. |
| **Native/driver team** | DLL/SO/ABI, x64/ARM64 builds, HSM/JVMTI, memory-safety tests. |
| **QA/SRE** | CI gates, workload coverage, p95/p99, error budgets, canary and incident runbooks. |

## 15. CI/CD Plan: Static Checks + Runtime Deny + Integration Tests

### 15.1. Four Test Categories, None Skipped

```mermaid
flowchart TD
    A["Build artifact with locked dependencies"] --> B["Static: SM/Unsafe/JNI scanners"]
    B --> C["Runtime identity: JDK/OS/CPU/flags"]
    C --> D["Deny tests: JNI/FFM and Unsafe"]
    D --> E["App integration: security, native, data, plugins"]
    E --> F["Performance + native RSS + JFR"]
    F --> G["Canary + monitoring + rollback"]
```

**CI warning:** If both `deny` flags are enabled together and the program crashes on the very first error, subsequent code paths **remain untested**. Fix the first error and **re-run**; during triage, separate the two `deny` modes into two CI jobs so each axis surfaces cleanly without masking the other.

### 15.2. Static Audit Gate

A post-build job should:

1. Scan for **Security Manager enable flags and direct APIs**, prioritizing runtime artifact references.
2. Run `jdeprscan --for-removal` to find deprecated Java SE APIs.
3. Run `jdeps --jdk-internals` to identify Unsafe/JDK internals.
4. Run `jnativescan` to list modules/JARs requiring native privileges.
5. Verify **dependency versions** and checksums/SBOM, ensuring no 32-bit x86 builds slip into x64 images.
6. Maintain an exception list with owners and deadlines; never "ignore all" new findings.

Static scans **do not replace** integration tests due to reflection, method handles, bytecode generation, service loaders, dynamic plugins, and OS-specific JNI libraries.

### 15.3. Runtime Gates with Two Independent Policies

Assuming a JAR has JNI/FFM components on the **classpath**, a test job might run:

```bash
# ASSUMES staging and artifact target JDK 24+ on a supported platform.
java --enable-native-access=ALL-UNNAMED \
  --illegal-native-access=deny \
  --sun-misc-unsafe-memory-access=deny \
  -jar app.jar
```

**Note:** `ALL-UNNAMED` is a **broad grant** for classpath apps. If a named-module bridge exists, pass **that module name** instead. Do not force a library using custom classloaders onto the module path without testing service loading/reflection.

For stricter testing, run two independent passes:

```bash
# A. Detect ungranted native access; grant nothing to collect findings.
# This pass may intentionally fail with IllegalCallerException.
java --illegal-native-access=deny -jar app.jar

# B. Once proper modules are granted, check whether Unsafe dependencies remain.
# Adjust native paths/flags to match the real app configuration.
java --enable-native-access=ALL-UNNAMED \
  --illegal-native-access=deny \
  --sun-misc-unsafe-memory-access=deny \
  -jar app.jar
```

Pass A **is expected to fail when findings exist** and records evidence; do not treat it as a release PASS gate. Pass B must pass **all relevant tests**, not merely JVM startup. Whenever the scanner identifies a named module, avoid granting `ALL-UNNAMED` to all classpath code.

### 15.4. Security Manager Verification

Do not write a pipeline that "tries re-enabling Security Manager" and passes if it boots — **JDK 24+ does not support that**. Instead:

- **Static gate:** zero enable flags or custom manager installs in source/launchers/runtime images.
- **Integration security gate:** **untrusted** plugins or user code cannot cross OS boundaries, read secrets, or reach forbidden egress endpoints.
- **Process-level checks:** service runs as an unprivileged user, non-privileged container, with proper filesystem mounts/ACLs and network policies.
- **Recovery:** if a worker/plugin crashes or is killed, the main process handles timeouts and idempotent retries cleanly.

**If removing the Security Manager lets the JVM boot while sandboxing disappears**, the gate must FAIL even if all business unit tests are green.

### 15.5. Platform and Version Matrix

| Job | JDK | CPU/OS | Mandatory checks |
|---|---|---|---|
| **Baseline legacy** | Vendor-supported older JDK (if needed) | Current platform | Logs, GC/latency, workflows, native dependencies, security baseline. |
| **Target x64** | JDK 25 LTS or JDK 27 | Vendor-supported Linux x64/Windows x64 | Startup, deny policies, x64 JNI, OS ACLs, performance. |
| **Target ARM64** | Vendor-supported target JDK | Matching Linux AArch64/macOS AArch64 | Native ARM64 libraries, ABI, callbacks, performance. |
| **Optional legacy device** | Dedicated adapter/process, vendor-supported runtime | 32-bit x86 if unavoidable | Security isolation, protocol, support lifecycle, retirement plan. |
| **Cross-version interop** | Old JDK ↔ New JDK | Potentially different OS/CPU | Data formats/versioning, TLS/identity, message protocols, certificate rotation. |

**Do not treat QEMU/emulated runner results as representative hardware benchmarks.** Emulation can build images or run smoke tests, yet capacity planning and native ABI must be verified on production-equivalent hardware.

### 15.6. Separating Java and Native Builds

```text
Java Source ── javac --release 24 ──> Java bytecode JAR
                                  │
Native C/C++ ── x64 toolchain ────┴──> Linux x64 package + libfoo.so x86-64
             ├─ ARM64 toolchain ──┴──> Linux ARM64 package + libfoo.so AArch64
             └─ Windows x64 tools ┴──> Windows x64 package + foo.dll AMD64
```

`javac --release 24` **does not compile native libraries**; it sets the Java source/API/bytecode target. `jlink` images embed native JVM binaries and **are not portable across OS/CPU**. `jpackage` native installers must be built on the matching platform per tool docs. OCI multi-architecture images must package **real native variants**, not merely manifest labels.

## 16. Phased Transition Plan

### Phase 0 — Inventory and Evidence

1. List **all services, jobs, plugins, and agents** using a JVM, recording vendor/update/OS/architecture.
2. Capture **real launcher arguments** with secrets redacted, including flags from containers, systemd, Helm, frameworks, buildpacks, and `JDK_JAVA_OPTIONS`.
3. Confirm whether any dependency enables Security Manager or relies on `java.policy`/`doPrivileged` to **protect resources**, not merely for compatibility.
4. Scan Unsafe/JNI with static tools, collect warnings/JFR, and inventory native binaries.
5. Select a target JDK **on a vendor-supported architecture** with a security patch policy matching product needs.

### Phase 1 — Fix Blockers and Hardening

1. **P0 Security Manager:** replace in-process sandboxing with process/OS isolation; verify with negative security tests.
2. **P0 platform:** replace 32-bit Windows/Linux x86 HotSpot with x64/ARM64 or dedicated adapters; obtain matching JNI/driver builds.
3. Upgrade native libraries/frameworks, grant **narrow** native access, and test `deny`.
4. Replace direct Unsafe usages with `VarHandle`/FFM or upgrade dependencies; run concurrency regression tests.
5. Update policies/CI to prevent legacy flags and dependencies from creeping back in.

### Phase 2 — Testing on the New JVM

1. Run the **old artifact on the target JVM** if bytecode/APIs are compatible enough to establish a baseline comparison.
2. Run static scanners and **integration tests** under both `deny` modes; include negative security tests.
3. Verify native libraries, OS/CPU ABI, memory layouts, callbacks, and `UnsatisfiedLinkError` paths.
4. Collect JFR from startup, logs/metrics, and **exercise lazy-loaded paths** (batches, startup hooks, plugins, optional modules).
5. Benchmark startup, throughput, p95/p99 latency, RSS, GC, and allocation rates; separate JDK effects from OS/GC/native driver changes.

### Phase 3 — Canary and Rollback

1. Deploy with limits per instance group/region/platform, preserving exact **image digests and flag configs**.
2. Monitor JNI/Unsafe warnings, exceptions, native crashes, heap/RSS, latency/error budgets, and OS isolation policies.
3. Define **rollback triggers**: security boundary breach, startup failures, JNI crashes, incorrect business outputs, or SLO degradation past thresholds.
4. Roll back **JVM image, native libraries, module flags, and data/schema versions together** when needed, not just one env var.
5. Post-cutover, purge unused Security Manager flags, 32-bit dependency sets, and deprecated APIs from product paths.

### 16.1. Accounting for Other JVM Changes When Comparing Results

When comparing JDK 21/23 against JDK 24/27, factors **outside these four axes** can also skew benchmarks:

- **JDK 24:** ZGC is generational-only (JEP 490), plus AOT/Class-File API/virtual thread improvements; verify default GC and JVM flags.
- **JDK 25–27:** numerous JIT/GC/runtime improvements; default collector may differ. **JDK 27 picks G1 by default** when no GC is specified per [JEP 523](https://openjdk.org/jeps/523).
- **JDK 27:** Compact Object Headers are enabled by default in HotSpot per [JEP 534](https://openjdk.org/jeps/534), affecting heap footprint; do not attribute every RAM difference solely to 32→64-bit pointers.
- **Crypto/TLS:** CA roots, crypto policies, providers, and hybrid TLS 1.3 support can change across vendors/updates; never disable validation to "save" a test.

Therefore, **do not blame every regression on JEP 486/472/498 or x64 transition** if multiple configurations changed at once. Log every modified variable.

## 17. Real-World Case Studies

### 17.1. Case A — Plugin System Using Security Manager

**Before:** application executed customer-supplied Java bytecode plugins inside the same JVM, using `java.policy` to block file/socket access.

**After JDK 24+:** the old launcher fails to start; if the manager flag is removed, plugins still run yet **lose all sandbox boundaries**.

**Right decision:** isolate plugins in separate processes/containers with OS-level resource/network ACLs; communicate via authenticated APIs with timeouts/rate limits. Add tests where plugins attempt to read host secrets/filesystems and hit forbidden egress, asserting denial. This is **P0**, not solvable via `--add-opens` or `--enable-native-access`.

### 17.2. Case B — Server Starts, Driver Emits JNI Warning

**Before:** `com.acme.api` calls `com.vendor.nativebridge`; the bridge calls `System.loadLibrary`.

**After JDK 24+:** native access warning appears; under `--illegal-native-access=deny`, `IllegalCallerException`.

**Right decision:** locate the true module (via `jnativescan`/runtime logs) and grant **`--enable-native-access=com.vendor.nativebridge`**, rather than granting the main app module blindly. Check JAR/module path, library path, ABI, and x64/ARM64 native binaries on the actual OS. Even with permission granted, a missing library still throws **`UnsatisfiedLinkError`**.

### 17.3. Case C — Unsafe Library Surfaces Only Under Load

**Before:** an old queue library uses `sun.misc.Unsafe::objectFieldOffset`; routine unit tests never hit that path.

**After JDK 24+:** startup shows no warning, yet batch execution logs a warning; `--sun-misc-unsafe-memory-access=deny` fails tasks with `UnsupportedOperationException`.

**Right decision:** upgrade the queue library to a VarHandle-based release, inspect transitive dependencies, and run concurrency and load tests. Do not pick `allow` long-term. Use startup JFR plus time-boxed `debug` to trace call sites, **never treating JFR event counts as invocation frequency**.

### 17.4. Case D — New JDK and an x86 DLL

**Before:** a 32-bit Windows service loads 32-bit x86 `codec.dll`.

**After:** moving to Windows x64 with JDK 25/27 while keeping the old DLL; the x64 JVM fails native loading.

**Right decision:** obtain a **vendor-supported x64 codec DLL**, checking transitive dependencies and calling conventions; if unavailable, isolate the codec in a separate process over IPC, or replace drivers/hardware. **WoW64 does not allow an x64 JVM to load an x86 DLL in-process.** `--enable-native-access=ALL-UNNAMED` cannot fix this.

### 17.5. Case E — All Three Warnings in One Startup

An old app has `-Djava.security.manager=allow`, a JNI compression library, and an Unsafe-based serializer.

**Fix order:**

1. Remove the Security Manager blocker **after designing replacement security boundaries** if needed.
2. Run the app with native policy `warn` to find the JNI module, then switch to `deny` with the exact grant.
3. Analyze `Unsafe` warnings/JFR and upgrade the serializer; validate with Unsafe `deny`.
4. Run end-to-end tests on x64/ARM64, verifying native binaries and data.
5. Re-run the full suite after each fix because early errors can **mask** remaining errors.

## 18. Common Error Troubleshooting Table

| Error / symptom | Classification | Action |
|---|---|---|
| `A command line option has attempted to allow or enable the Security Manager` | Security Manager disabled. | Remove flag, audit threat model, replace protections. |
| `Setting a Security Manager is not supported` | Code installs manager on JDK 24+. | Remove API/upgrade library; do not catch and swallow. |
| `System.getSecurityManager() == null` yet sandbox tests still PASS | Sandbox tests lack negative assertions. | Attempt forbidden file reads/egress **from an untrusted plugin** and confirm OS blocks it. |
| `WARNING ... Use --enable-native-access=...` | JNI/FFM module lacks permission. | Identify module making restricted calls, grant narrowly. |
| `IllegalCallerException` under native `deny` | Restricted method denied. | Inspect `jnativescan` and module graph. |
| `UnsatisfiedLinkError: no foo in java.library.path` | Missing native file/path, not necessarily permissions. | Check library path, packaging, OS dependencies. |
| `UnsatisfiedLinkError: wrong ELF class: ELFCLASS32` | ELF32 loaded into 64-bit JVM. | Supply ELF64 matching ISA/ABI, fix packaging. |
| `Can't load IA 32-bit .dll on a AMD 64-bit platform` | Windows x86 DLL incompatible with x64 JVM. | Provide x64 DLL or isolate in separate process. |
| `WARNING ... sun.misc.Unsafe ...` | JEP 498, unsupported memory access. | Find caller, upgrade dependency, move to VarHandle/FFM. |
| `UnsupportedOperationException` under Unsafe `deny` | Deprecated memory-access method denied. | Fix code/lib; do not substitute native access flags. |
| `jdeps` misses it, yet production warns | Reflection, bytecode generation, production-only plugins. | Add JFR/debug/feature coverage and artifact parity. |
| JFR `DeprecatedInvocation` empty on late attach | Recording not started at startup or path already resolved. | Capture JFR from JVM startup; pair with static scans/logs. |
| `jnativescan` outputs `ALL-UNNAMED` | Classpath code likely uses JNI/FFM. | Decide temporary broad grant vs. moving library to module path and testing compatibility. |
| JDK 27 has no 32-bit x86 HotSpot binary | JEP 503 removed port in JDK 25. | Choose vendor-certified x64/ARM64 or Zero exception. |
| `UnsupportedClassVersionError` | Bytecode compiled for newer JDK than runtime. | Adjust `--release` or runtime, **unrelated to 32-bit x86**. |
| Crash in JNI callback despite matching native bitness | Wrong ABI/signature/layout/lifetime or native bug. | Native sanitizers, symbols/headers, thread-lifetime tests, vendor fix. |
| Performance drops after JDK + CPU change | Multiple variables changed: JIT, GC, OS, native drivers. | Run controlled benchmarks, preserve metrics/baseline. |

## 19. Pre-Merge and Deployment Checklist

```text
[ ] Record JDK vendor/update, target JDK 24/25/27, OS/CPU, and image digest.
[ ] Know every flag from start.sh, systemd, Helm, env, buildpacks, and agents.
[ ] Remove Security Manager enable flags / java.policy assumptions.
[ ] If SM served as a sandbox, replace boundary with OS/process isolation.
[ ] Have negative tests proving plugins cannot read secrets or reach forbidden egress.
[ ] Ran jdeprscan for deprecated Java SE APIs.
[ ] Ran jdeps --jdk-internals and inspected transitive dependencies.
[ ] Ran jnativescan to inventory restricted JNI/FFM calls.
[ ] Identified exact named/unnamed modules using JNI/FFM directly.
[ ] Granted --enable-native-access narrowly; no allow flags masking warnings.
[ ] Executed --illegal-native-access=deny in integration tests.
[ ] Captured JFR from JVM startup for Unsafe triage; did not treat event counts as call counts.
[ ] Executed --sun-misc-unsafe-memory-access=deny across critical workflows.
[ ] Upgraded Unsafe dependencies or migrated to VarHandle/FFM.
[ ] Tested memory ordering, concurrent correctness, and lifetimes.
[ ] Selected a vendor-supported JDK binary/OS/CPU.
[ ] No remaining reliance on 32-bit x86 HotSpot after JDK 25/JEP 503.
[ ] Verified x64/ARM64 ABI for DLL/SO/agent/HSM binaries.
[ ] Checked data serialization/protocols across pointer width/endianness shifts.
[ ] Built Java bytecode and native binaries independently per target.
[ ] jlink/jpackage/OCI images contain matching platform variants.
[ ] CI matrix covers startup, security negative tests, JNI/FFM, Unsafe, and data.
[ ] Canary monitors p95/p99, CPU/RSS/GC, startup, and native crash/error alerts.
[ ] Assigned owners, risk priorities, acceptance tests, rollback, and deadlines.
```

### 19.1. Technical Criteria for "Ready"

| Category | PASS condition |
|---|---|
| **Security model** | No remaining Security Manager sandboxing dependencies; OS/process boundary tests pass. |
| **Native integrity** | Permissions granted to exact modules; `--illegal-native-access=deny` passes across JNI/FFM flows. |
| **Unsafe cleanup** | No active unsupported memory methods in tested paths; `--sun-misc-unsafe-memory-access=deny` passes. |
| **Platform support** | JDK vendor/OS/CPU within support matrix; native binaries/ABI match. |
| **Data correctness** | Serialization, persistence, protocols, and concurrency tests pass on new runtime. |
| **Performance** | Latency p95/p99, throughput, memory, and crash-free rates meet SLOs. |
| **Operations** | Logs/JFR, CI guardrails, canary, rollback, and security patching policies established. |

### 19.2. Signals Insufficient to Declare Completion

- **"The new JDK printed its version"**: has not tested app, ABI, or security restrictions.
- **"Removed Security Manager flag and app starts"**: does not prove the sandbox isn't bypassed.
- **"No more JNI warnings"**: could be caused by `allow`, unexecuted JNI paths, or overly broad `ALL-UNNAMED`.
- **"JFR shows no DeprecatedInvocation events"**: recording may have attached late or code path never ran.
- **"Confirmed x64 JVM"**: does not prove native DLL/SO, HSM, or agents match ISA/ABI.
- **"Unit tests PASS"**: does not prove mTLS, native plugins, concurrent data structures, or production business flows.

## 20. Scenario Exercises and Interview Questions

**Exercise 1 — Accurate timeline:** Explain the differences among JEP 486/JDK 24, JEP 472/JDK 24, JEP 498/JDK 24, JEP 479/501/JDK 24, and JEP 503/JDK 25. State which changes are **disabled**, which **warn by default**, and which are **removed**.

**Exercise 2 — Security Manager:** An app uses `-Djava.security.manager=allow` and `java.policy`. Why is deleting the flag and running all plugins in-process risky? Propose an OS/process sandbox and negative tests.

**Exercise 3 — JNI module:** `com.acme.api` calls a wrapper in `com.vendor.codec`, which calls `System.loadLibrary`. Under native `deny`, which module needs `--enable-native-access`? Why might granting only the main app module fail?

**Exercise 4 — JNI vs. ABI:** An x64 service grants `ALL-UNNAMED` yet still throws `wrong ELF class: ELFCLASS32`. Why? List steps to inspect ELF files, CPU ISA, transitive dependencies, and ABI.

**Exercise 5 — Unsafe warning:** An app logs only one warning while a queue library serves millions of requests. Why can't warning/JFR event counts be used to downgrade the issue to P3?

**Exercise 6 — CI deny:** Design two CI jobs — one running native `deny` and one running Unsafe `deny` — and specify integration tests to avoid false negatives.

**Exercise 7 — Replacement APIs:** Contrast `VarHandle.getAndAdd` with non-atomic `get` followed by `set`, and `Arena.allocate` with Unsafe's raw address management.

**Exercise 8 — Runtime audit:** Run `MigrationRuntimeAudit` on JDK 24 and JDK 27; report `java.vm.vendor`, `os.arch`, native address width, and native access status. Why is this output **insufficient to prove** a JNI codec library runs?

**Exercise 9 — Mixed classpath/module path:** An app has a named-module JNI bridge while another classpath library calls a restricted FFM method. Propose CLI grants for both parts and verification steps with `jnativescan`/`deny`.

**Exercise 10 — Vulnerability after a "fix":** A developer catches `UnsupportedOperationException` from `System.setSecurityManager` and ignores it so startup continues. At what layer is this bug, and what acceptance criteria are needed?

**Exercise 11 — Legacy device:** An industrial device has drivers running only on 32-bit Windows x86. Propose two solutions: replacing drivers/hardware vs. a 32-bit adapter process + x64 Java service. Compare security, latency, lifecycle, and rollback.

**Exercise 12 — Unsupported dependency:** An app bundles two shaded versions of an `Unsafe` helper; `jdeps` flags only one. How do you verify transitive/shaded artifacts and runtime loading?

**Exercise 13 — Choosing a JDK:** One team wants long support moving from Java 21 to JDK 25 LTS; another picks JDK 27 for newer features. What questions regarding vendor, OS/CPU, framework support, release cadence, and security updates must be raised?

**Exercise 14 — Performance:** Upgrading from a 32-bit JVM to x64 JDK 27 increases RSS while reducing p99. Why can't the delta be attributed solely to pointer width? Cite JIT, GC, object headers, workload, CPU, and native libraries.

**Exercise 15 — PR review:** A PR removes the Security Manager flag, adds `--enable-native-access=ALL-UNNAMED`, and sets `--sun-misc-unsafe-memory-access=allow`, without changing libraries. Evaluate all three changes against least privilege and compatibility roadmaps.

## 21. Decision Summary for Current Systems

For Java 24 and newer JDKs in use in 2026, **do not ask only "is Java bytecode compatible?"**. Four critical axes must be evaluated concurrently:

1. **Security Manager:** **permanently impossible to enable** starting in JDK 24. Stop using `java.policy`/`System.setSecurityManager` for sandboxing; replace with process/container/OS isolation **verified by negative security tests**.
2. **JNI/FFM:** still usable, yet restricted native operations require **per-module** grants. JDK 27 **defaults to warn**, yet you should **proactively test `--illegal-native-access=deny`**; named modules provide tighter scoping than `ALL-UNNAMED`.
3. **Unsafe:** `sun.misc.Unsafe` memory-access methods are deprecated for removal and **warn since JDK 24**, rather than having been completely removed in JDK 27. Replace code/libs with **`VarHandle`/FFM** and run **`--sun-misc-unsafe-memory-access=deny`** in CI.
4. **Platform:** JDK 24 removed 32-bit Windows x86 HotSpot and deprecated the 32-bit Linux port; **JDK 25/JEP 503 removed remaining 32-bit x86 HotSpot**. Choose **vendor-certified** x64/ARM64, supply matching native libraries/agents, and test actual ABIs.

A complete plan requires **inventory, evidence, risk prioritization, tests, security boundaries, platform support, performance baselines, and rollout/rollback**. An upgrade is only truly "done" when security controls and business flows meet targets on the **exact JDK build + exact OS/CPU + exact artifact**.

## 22. Official Documentation and Reference Sources

1. [OpenJDK — JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — JDK 24, removes ability to enable/install Security Manager.
2. [Oracle JDK 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html) — startup error, `System.setSecurityManager`, API behavior, `java.policy`, migration solutions.
3. [OpenJDK — JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411) — JDK 17 deprecation background, **historical context only**.
4. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — JDK 24, loading/binding warnings and native privileges.
5. [Oracle JDK 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html) — `--enable-native-access`, named modules, `ALL-UNNAMED`, `deny` policy.
6. [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — confirms **default `warn` for native access** and **default `warn` for Unsafe** in JDK 27, plus option syntax.
7. [OpenJDK — JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — runtime warnings/policy starting in JDK 24.
8. [OpenJDK — JEP 471: Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) — catalog of memory-access methods and replacements.
9. [OpenJDK — JEP 193: Variable Handles](https://openjdk.org/jeps/193) and [Oracle `VarHandle` API JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — standard atomic/field/array operations.
10. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM standard since JDK 22; [Oracle `MemorySegment`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) and [`Arena`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html).
11. [OpenJDK — JEP 479: Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479) and [JEP 501: Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501) — two **distinct** JDK 24 changes.
12. [OpenJDK — JEP 503: Remove the 32-bit x86 Port](https://openjdk.org/jeps/503) — removes 32-bit x86 HotSpot port in JDK 25.
13. [Red Hat — OpenJDK/Temurin 25 Deprecated and Unsupported Capabilities](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features) — confirms 32-bit port status and Zero limitations.
14. [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — overview of JEP 486/472/498 and significant changes.
15. [Oracle — Preparing for Migration, JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html) — running artifacts before recompiling, upgrading third-party libraries, `jdeps`, iterative testing.
16. [Oracle — Migrating from JDK 8 to Later JDK Releases, JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — Security Manager, JNI, `Unsafe`, module encapsulation, and code migration roadmap.
17. [Oracle JDK 27 — `jdeps` Tool](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html), [`jdeprscan` Tool](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html), [`jnativescan` Tool](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html) — scanning static dependencies/APIs/native usage.
18. [Oracle JDK 27 — `jcmd`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html), [`jfr`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html) — runtime diagnostics and recordings.
19. [Oracle JDK 27 — JFR `jdk.DeprecatedInvocation`](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html) and [Erik Gahlin (OpenJDK) — Deprecated Event](https://egahlin.github.io/2024/05/31/deprecated-event.html) — JFR event semantics and data limits.
20. [Oracle JDK 27 — jlink](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html), [jpackage](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html) — platform-specific runtime/installer packaging.
21. [Oracle JDK 27 — Certified System Configurations](https://www.oracle.com/java/technologies/javase/products-doc-jdk27certconfig.html) — verifying certified vendor/OS/CPU combinations.
22. [OpenJDK — JEP 523: G1 Default Garbage Collector](https://openjdk.org/jeps/523) and [JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534) — JDK 27 JVM changes affecting upgrade benchmarks.
23. [Inside.java — JDK 24 Restricted Native Access](https://inside.java/2024/12/09/quality-heads-up/) — preparing for `--illegal-native-access=deny` and `jnativescan`.
24. [Oracle — JDK 27 Security Developer's Guide](https://docs.oracle.com/en/java/javase/27/security/) — supported security controls.

> **Deployment disclaimer:** Commands, JARs, module names, native libraries, and paths in this lesson are examples for authorized test environments and contain no real credentials. `deny` examples are designed to **fail intentionally** to surface risks; do not run them first in production without rollback. This is **STEP 4 content authoring**, and does **not** replace specialized STEP 6 Content QA, real builds/benchmarks, or security isolation testing on production systems.
