# Inventorying Native Libraries and Planning Permission Configurations for Upgrades

> **Chapter:** Native Access · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** 29/11/2026.  
> This lesson establishes a workflow for **accurately inventorying JNI, Foreign Function & Memory (FFM), JNA, JavaCPP, and other native bridges**, identifying **which modules require native access**, and testing upgrades from Java 24 to newer JDKs without over-granting permissions. This is a critical part of Java 24 alongside Stream Gatherers, the Class-File API, virtual threads, AOT, and post-quantum cryptography: changes in **JVM integrity policy** can cause apps that ran cleanly on older JDKs to emit warnings or fail on future JDKs.

## 1. Current JDK status: JEP 472 warns before tightening permissions

**JEP 472 — Prepare to Restrict the Use of JNI** (JDK 24) unifies policy for dangerous native operations across **JNI** and the **FFM API**. Starting in JDK 24, the JVM warns when an **ungranted** module performs operations such as loading a native library, binding a `native` method, or invoking a restricted FFM method. As of **JDK 27 (29/11/2026)**, the default mode remains **`warn`**, not yet `deny`.

| JDK release | Native access status | How to use |
| --- | --- | --- |
| **22–23** | FFM API **standardized via JEP 454**; FFM restriction mechanics differed prior to JDK 24 | Do not reuse legacy FFM permission assumptions when upgrading |
| **24 — JEP 472** | Restricted JNI and FFM operations follow a unified policy; defaults to **warn**, supporting `--illegal-native-access=allow/warn/deny` | Begin inventorying, inspect warnings, and test `deny` |
| **25 (LTS), 26, and 27** | JEP 472 policy continues; **`warn` remains the default** in JDK 27 | Grant `--enable-native-access` explicitly; run `deny` in CI |
| **A future release** | Planned switch of default to **`deny`**, potentially removing the transitional `allow` option | Do not tie plans to **a specific version number** without official confirmation |

Three modes of `--illegal-native-access`:

| Value | What happens when an **ungranted** module calls a restricted operation | Appropriate purpose |
| --- | --- | --- |
| `allow` | Allowed, no warning emitted | Transitional workaround only; **should not be treated as a long-term policy** |
| **`warn`** | Allowed, warns at most **once per module** | Default on JDK 24–27, helpful for discovering legacy usage |
| **`deny`** | Throws **`IllegalCallerException`** at the restricted operation | **Testing readiness for future JDKs** and strict control configs |

**The two flags are not interchangeable:** `--enable-native-access=...` **grants permission to specific modules**; `--illegal-native-access=deny` dictates **how unauthorized operations are handled**. To prepare properly for upgrades, run **both**: narrowly grant inventoried modules while setting `deny` for everything else.

```text
java --enable-native-access=com.example.bridge \
     --illegal-native-access=deny \
     --module-path mods \
     -m com.example.app/com.example.app.Main
```

Module names and paths in the example are hypothetical; use only names confirmed from your real module graph.

**Note:** `--illegal-native-access=deny` can cause code to **actually fail**; test in non-production environments first. `--illegal-native-access=allow` and `warn` are transitional modes and should not become permanent default policies.

Sources: [JEP 472](https://openjdk.org/jeps/472), [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html), [Oracle JDK 27 — Native Access Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html), [Oracle JDK 27 — java command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 2. Understanding "native access": library, method, and module are three distinct concepts

A Java application can execute native code in several ways:

1. **JNI:** a Java class calls `System.loadLibrary`/`System.load` or `Runtime.loadLibrary`/`Runtime.load`, declares `native` methods, and the JVM binds those methods to C/C++ functions (or another language producing a compatible ABI).
2. **FFM API:** Java code uses the standard `java.lang.foreign` API (since JDK 22) to look up symbols, load libraries, and link downcall/upcall handles; certain methods are marked **restricted**.
3. **JNA, JavaCPP, native frameworks:** higher-level Java libraries wrapping JNI underneath, sometimes extracting `.dll`/`.so`/`.dylib` files from JAR resources or loading dependent libraries.
4. **Java agents/profilers or embedded JVMs:** agents, observability tools, runtime native plugins, or native processes calling the JNI Invocation API can create native entry points invisible from main application logic.

**The module receiving permission** is **the module containing the code executing the restricted operation**, not the native filename, Java package, or `main` class module by default.

Example:

```text
com.example.app               (calls normal business API)
       |
       v
com.vendor.imagecodec         (System.loadLibrary("codec") + native decode)
       |
       v
libcodec.so / codec.dll       (native library, possibly with transitive .so/.dll deps)
```

In this situation, **`com.vendor.imagecodec` needs native access**, not `com.example.app` automatically. If `com.example.app` also calls FFM's `Linker.downcallHandle(...)` directly, **it may also need** native access.

Loading a library and **binding a native method** can live in **different modules**. If library A calls `System.load` while `native` classes are declared in module B, **do not grant only A and assume B is permitted**. Inventory by the **actual caller/declaring module of each restricted operation**.

### 2.1. Restricted operations to identify

| Category | Example API | Why it must be inventoried |
| --- | --- | --- |
| **JNI library loading** | `System.loadLibrary`, `System.load`, `Runtime.loadLibrary`, `Runtime.load` | Can execute OS initialization code and `JNI_OnLoad` right when loaded |
| **JNI native binding** | Java method with `native` modifier | JVM binds the native method to an OS function on first invocation |
| **FFM library lookup** | `SymbolLookup.libraryLookup(String/Path, Arena)` | Loads external code outside the JVM and pulls in native dependencies |
| **FFM downcall** | `Linker.downcallHandle(...)` | JVM cannot fully verify the ABI and signature of the native function |
| **FFM upcall** | `Linker.upcallStub(...)` | Exposes a function pointer to native code, risking lifetime/ABI violations |
| **FFM memory manipulation** | `MemorySegment.reinterpret(...)`, `AddressLayout.withTargetLayout(...)` | Can alter memory bounds or lifetimes |
| **Dynamic permission granting** | `ModuleLayer.Controller.enableNativeAccess(Module)` | The act of **propagating permission** is itself restricted |

**Not every API using off-heap memory is automatically restricted.** For example, `ByteBuffer.allocateDirect` and safe FFM operations on Java-owned segments **are not equivalent** to loading/linking arbitrary native libraries. Look for the **`@Restricted` annotation in the Javadoc** of your exact JDK.

**FFM has been a standard API since JDK 22 (JEP 454)**, yet standardization **does not** mean all FFM operations are risk-free or permission-free. `--enable-preview`, `--add-opens`, and `--add-exports` do not replace `--enable-native-access`.

Sources: [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454), [Oracle JDK 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html), [Oracle `Runtime.loadLibrary` JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Runtime.html).

### 2.2. Why are permissions still needed even with reputable libraries?

Native code is not governed by the JVM's memory safety and verification guarantees. Once loaded, it can:

- Write to the wrong native memory, corrupting data or crashing the JVM.
- Call OS functions, open files, or access the network with **process** privileges.
- Invoke JNI to read/mutate objects or bypass certain Java-level access controls.
- Execute code immediately at `dlopen`/DLL initialization or `JNI_OnLoad`, before the application calls any business method.
- Spawn native threads, leak memory, or install OS signal handlers incompatible with the JVM.

**Native access is risk acceptance**, **not a sandbox**, and not a control over what OS actions a library can perform. You must separately **verify the supply chain, process/container/OS permissions, and native binary versions**.

Since **JDK 24 (JEP 486)**, the Java Security Manager has been permanently disabled; do not rely on old Security Manager policies to "permit" JNI. Nor does `--enable-native-access` restore the Security Manager or create an equivalent permission model.

## 3. Permission scope matrix: choose the narrowest possible scope

`--enable-native-access` can target **named modules** or **`ALL-UNNAMED`** (all code on the classpath).

| Deployment style | Example command or config location | Scope |
| --- | --- | --- |
| **Named module** | `--enable-native-access=com.vendor.codec` | Only the named module |
| **Multiple named modules** | `--enable-native-access=com.vendor.codec,com.example.nativebridge` | Exactly the identified modules |
| **Classpath** | `--enable-native-access=ALL-UNNAMED` | **All unnamed modules** on the classpath; broad scope |
| **Temporarily discovering ungranted code** | `--illegal-native-access=warn` | Surfaces warnings; **does not grant permission** |
| **Testing unauthorized blocking** | `--illegal-native-access=deny` | Ungranted modules throw `IllegalCallerException` |
| **Executable JAR** | `Enable-Native-Access: ALL-UNNAMED` in main manifest | Grants entire classpath when run via the JAR launcher mechanism |
| **Custom jlink image** | `jlink` plugin `--add-options` | Can configure options in the runtime/launcher as supported by the JDK; must test output |
| **Dynamic module layers** | `ModuleLayer.Controller.enableNativeAccess(...)` | Grants permission to a layer's module when caller already has permission and contract permits |

**Note on JAR manifest:** `Enable-Native-Access` accepts only **`ALL-UNNAMED`**, and cannot specify individual named modules. Treat it as an explicit deployment choice when forced to run on the classpath, **not a way for arbitrary dependencies to request permissions** from their own manifests.

**Preference:** Place native-using library JARs on the **module path** and grant native access **only to those modules**, keeping pure Java libraries on the classpath/module path without extra privileges. A non-modularized JAR can become an **automatic module** on the module path; determine its **actual module name** and test reflection, `ServiceLoader`, resources, and class loading after moving it.

### 3.1. Finding module names before granting permission

With an existing JAR:

```text
jar --describe-module --file libs/native-codec.jar
```

If it is an **automatic module**, the name comes from `Automatic-Module-Name` in the manifest or a normalized JAR filename; do not guess `com.vendor.codec` from package names. Names inferred from JAR filenames can **change** if the artifact is renamed, breaking startup commands.

Inside the application, inspect the module on the exact bridge class:

```java
public final class NativeAccessInfo {
    public static void printFor(Class<?> bridgeClass) {
        Module m = bridgeClass.getModule();
        System.out.println("named=" + m.isNamed());
        System.out.println("module=" +
                (m.isNamed() ? m.getName() : "ALL-UNNAMED"));
        System.out.println("nativeAccessEnabled=" + m.isNativeAccessEnabled());
    }
}
```

`Module.isNativeAccessEnabled()` reports whether **that module** is permitted to call restricted methods. Do not treat `true` as proof that any library has loaded, and do not infer from `main`'s class module to libraries in other modules.

### 3.2. Where should permissions be configured?

For real systems, flags must appear in the **final JVM launch command**, not only in `javac` or IDE test runners:

- Shell launchers, systemd units, Windows service wrappers, Kubernetes/container startup args.
- `JDK_JAVA_OPTIONS` or `@java-args-file`; document which file/flags are applied.
- Gradle `Test`/`JavaExec` JVM args, Maven Surefire/Failsafe `argLine`, IDE test run configurations.
- `java -jar app.jar`, `java --module-path ... -m ...`, embedded JVMs via `JNI_CreateJavaVM`, and `jpackage`-generated launchers.
- For custom runtimes, `jlink --add-options` can be used; check `jlink --list-plugins` on the **actual JDK** before adding to pipelines.

**JDK build/runtime composition and native access policy are separate concerns.** An image built with `jlink` might lack `java.instrument`/providers/modules needed by an agent or library; granting native access will not add those modules. Similarly, `-Djava.library.path` only helps locate native libraries and **does not grant native access**.

## 4. Building an inventory table of all native call paths

A useful inventory ties together **dependency artifact**, **Java module**, **native binary**, and **use case**. Maintain a table with this structure in your project tracker:

| Field | Data to record | Hypothetical example |
| --- | --- | --- |
| **Component/owner** | Service, team, accountable point of contact | `billing-api / platform team` |
| **Java artifact** | Maven GAV, version, checksum/digest, classpath/module path | `com.vendor:image-codec:3.2.1` |
| **Native-using module** | Module name containing `System.loadLibrary`, `native`, restricted FFM | `com.vendor.codec` |
| **Mechanism** | JNI, FFM, JNA/JavaCPP wrapping JNI, agent | `JNI via JNA` |
| **Native binary** | `.so/.dll/.dylib` name, ABI/architecture, source/provenance | `libcodec.so / linux-x86_64` |
| **Load/bind trigger** | Startup, first request, plugin activation, fallback path | `First imageDecode() call` |
| **Evidence** | Scanner result, warning module, JFR library load, stack | `jnativescan + JFR` |
| **Required grant** | Module list/`ALL-UNNAMED` and rationale | `com.vendor.codec` |
| **Platform matrix** | Linux glibc/musl, Windows, macOS, x64/arm64, container | `linux/arm64 unsupported` |
| **Fallback** | Pure Java, feature disabled, alternate backend | `pure Java decoder` |
| **Risks** | Security/ABI/runtime crash, sensitive data, kernel deps | `native memory bounds` |
| **Test gate** | `deny` pass, integration test, clean stderr, crash logs | `jdk27-linux-amd64: PASS` |
| **Roadmap** | Version upgrade, module split, FFM migration, legacy removal | `migration sprint 2` |

Simply recording `yes/no` for "uses JNI" is **insufficient** to decide which modules get grants and which deployments need native binaries.

### 4.1. Frequently overlooked dependency types

- **JNA / JavaCPP / JNI frameworks**: the Java code called by the app is a facade; the actual load/bind happens inside the bridge library.
- **Netty native transports or TLS**: some configs select epoll, kqueue, OpenSSL, or BoringSSL by OS; tests running on Windows may never exercise the Linux branch.
- **Database drivers, storage engines, compression, image/video codecs**: some providers pick native accelerators or codecs at runtime.
- **RocksDB, LevelDB bindings, SQLite wrappers**: may unpack native libraries into temp directories automatically.
- **ML/AI inference, vector/linear algebra libraries**: bindings to native runtimes loading OS/CPU-specific files.
- **Security providers, PKCS#11, HSM SDKs**: native code can arrive through drivers/providers without the main app calling JNI directly.
- **Profilers, tracers, and instrumentation agents**: Java agents may call native code; native agents via `-agentpath/-agentlib` have their own loading contract and do not imply "every agent needs `ALL-UNNAMED`."
- **On-demand plugins**: code present in JARs yet executed only for rare features or specific customers.

**Do not equate** native access policy with granting `ALL-UNNAMED` for **every internal JVM native call**. JEP 472 targets the JNI/FFM operations defined in the spec by **caller/declaring module**; `native` methods inside `java.base` do not force applications to hold broad permissions.

## 5. Static inventory with jnativescan — foundation from JDK 24

`jnativescan` is a JDK tool for inspecting **compiled JARs**, detecting **calls to restricted methods** and **declarations of Java `native` methods**. It supports **classpath**, **module path**, **root modules**, and **target release** for multi-release JARs.

### 5.1. Scanning the classpath

On Linux/macOS:

```bash
# Command assumes app.jar and native-codec.jar already exist.
jnativescan --class-path app.jar:libs/native-codec.jar --release 27

# Print only module names to review, typically ALL-UNNAMED for classpath:
jnativescan --class-path app.jar:libs/native-codec.jar \
    --release 27 --print-native-access
```

On Windows PowerShell, the classpath separator is a **semicolon**:

```powershell
jnativescan --class-path "app.jar;libs\native-codec.jar" --release 27
jnativescan --class-path "app.jar;libs\native-codec.jar" --print-native-access
```

**Important:** `--release` is the **target release expected to run the application**, not "the newest Java version appearing in source." If targeting JDK 25, use `--release 25`, especially when dependencies ship **multi-release JARs** executing different classes per JDK.

Illustrative sample output:

```text
native-codec.jar (ALL-UNNAMED):
  com.vendor.NativeBridge:
    com.vendor.NativeBridge::load()void references restricted methods:
      java.lang.System::loadLibrary(String)void
    com.vendor.NativeBridge::decode(byte[])byte[] is a native method declaration
```

Exact formatting depends on bytecode/JDK and scanner version. **`ALL-UNNAMED` only reflects artifacts on the classpath**, not that the main Java application directly needs permission.

### 5.2. Scanning the module path

```bash
jnativescan \
    --module-path "mods:libs" \
    --add-modules com.example.app \
    --release 27

jnativescan \
    --module-path "mods:libs" \
    --add-modules com.example.app \
    --release 27 \
    --print-native-access
```

The scanner inspects the **root module and resolved dependencies**; it can include service implementations per the tool's rules. Cross-check results against the **actual runtime module graph** to avoid missing plugins/layers resolved only dynamically.

### 5.3. Limits of static inventory

**`jnativescan` is a starting point, not a certificate of "no JNI."** It can miss:

- JARs **excluded from the scanned classpath/module path**, separately loaded plugins, dynamic module layers, or optional backends.
- Code residing purely inside native binaries (`.so/.dll/.dylib`), native libraries calling each other, or native callbacks/threads.
- Certain paths invoked via reflection, generated bytecode, or code loaded after startup.
- Resource extraction of native libraries by OS/arch, e.g., `META-INF/native` or JAR-embedded files; the scanner **does not verify ABIs or supply chains**.
- Branches activated at runtime only when enabling a feature or connecting a real device/HSM.

`jdeps` is useful for finding dependencies on JDK internals, but **does not replace `jnativescan`** for finding JNI/FFM native access. Nor does a scanner finding `native` **prove** that the method is actually called in production.

Sources: [Oracle — The jnativescan Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jnativescan.html), [Oracle — JDK 27 jnativescan](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html).

## 6. Dynamic inventory: warnings, JFR, and loaded native files

Static scans identify candidates; **runtime observation** confirms which operations **actually execute**. Build workloads covering both cold startup and lazy-loaded native features.

### 6.1. Warnings on stderr point to modules to inspect

With `--illegal-native-access=warn` (the current default), an ungranted restricted call can emit a warning like:

```text
WARNING: A restricted method in java.lang.System has been called
WARNING: java.lang.System::loadLibrary has been called by com.vendor.NativeBridge
WARNING: Use --enable-native-access=ALL-UNNAMED to avoid a warning ...
WARNING: Restricted methods will be blocked in a future release ...
```

This is a **condensed illustrative sample**, not full output from a specific JVM session. Real warnings appear on **JVM stderr**; because there is **at most one warning per module**, a module with ten restricted operations may warn only **once**. Therefore:

- **Do not count warnings to estimate the number of restricted calls**.
- Capture **module name, class/method, and JAR path** whenever the log reveals them.
- After any code/flag change, repeat from a cold start; a test run that skips a native path detects nothing.
- If `ALL-UNNAMED` is enabled upfront, warnings disappear **before you know which module/JAR actually needed permission**.

**Recommended workflow:** inventory under `warn` first, then **grant only identified modules and run with `deny`**.

### 6.2. JFR for native library load/unload

JDK Flight Recorder includes events:

- **`jdk.NativeLibraryLoad`**: native libraries loaded during the recording.
- **`jdk.NativeLibraryUnload`**: libraries unloaded.

Example launching a workload with JFR:

```bash
java \
  -XX:StartFlightRecording=filename=native-access.jfr,settings=profile,dumponexit=true \
  --illegal-native-access=warn \
  -jar app.jar

# Prints events only if they were captured in the recording.
jfr print --events jdk.NativeLibraryLoad,jdk.NativeLibraryUnload native-access.jfr
```

**Some JFR events may be disabled in `settings=profile` or unrecorded if they did not occur within the recording window.** If output is empty, check event settings and timestamps rather than assuming no native code exists. `jfr summary native-access.jfr` displays metadata and event counts. For long-running apps, `jcmd <PID> JFR.start` and `JFR.dump` can capture data when the path actually runs.

**JFR library-load events do not automatically reveal all restricted calls or which module needs granting.** Correlate them with warnings and `jnativescan`: an event may show `libfoo.so` loaded, while warnings/stacks/module mappings show **who loaded it**.

### 6.3. OS/container-level observation

Supplementary checks, performed on environments and processes you are authorized to inspect:

| OS | Suggested observation | Limitations |
| --- | --- | --- |
| Linux | `/proc/<PID>/maps`, `lsof -p <PID>`, container process maps, package manager | Lists mapped libraries, does not tell which Java caller needs permission |
| Windows | Process Explorer/Process Monitor and loaded DLL lists | Requires appropriate privileges, does not replace module inspection |
| macOS | `vmmap <PID>`, `lsof -p <PID>`, and code-signing metadata | A mapped file does not itself prove a restricted FFM/JNI call |
| Container/Kubernetes | Exec into the exact container or use debug tooling per policy; check base image/arch | Host and container can have different library paths, glibc/musl, and permissions |

**Do not assume from `libcrypto.so` that the app is calling OpenSSL via JNI**; many libraries belong to the runtime/OS or are loaded indirectly. Correlate app traces, native stacks/profilers, module mappings, and artifact provenance.

## 7. Building a permission policy from inventory results

### 7.1. Proposing changes following least privilege

```mermaid
flowchart TD
    A["Collect BOM/SBOM + runtime config"] --> B["Run jnativescan across all JARs/modules"]
    B --> C["Observe warnings + JFR under workload"]
    C --> D["Assign owner to caller module + native binary"]
    D --> E{"Does code really need native?"}
    E -- "No" --> F["Remove dependency or switch to pure Java"]
    E -- "Yes" --> G{"Can bridge move to module path?"}
    G -- "Yes" --> H["Grant --enable-native-access=M1,M2"]
    G -- "Not yet" --> I["Use ALL-UNNAMED temporarily, with narrowing plan"]
    F --> J["Run --illegal-native-access=deny"]
    H --> J
    I --> J
    J --> K{"All workflows and OS/arch pass?"}
    K -- "Not yet" --> C
    K -- "Yes" --> L["Canary, monitor, maintain inventory"]
```

**Proposals must define permissions by module, not by native filename.** The following table illustrates:

| Component | Where restricted operation executes | Temporary configuration | Target after improvement |
| --- | --- | --- | --- |
| Modular `image codec` JAR | `com.vendor.codec` | `--enable-native-access=com.vendor.codec` | Keep as-is, maintain binary/vendor updates |
| `JNA` in fat-JAR classpath | `ALL-UNNAMED` | `--enable-native-access=ALL-UNNAMED` | Split JAR into module/automatic module to narrow scope |
| App's own FFM code | `com.example.nativebridge` | `--enable-native-access=com.example.nativebridge` | Isolate FFM calls in a dedicated bridge, avoid spreading to app core |
| Pure Java library | No restricted operations | No permission granted | Keep ungranted |
| Agent with native code | Depends on load mechanism and real caller module | Verify via scanner/logs/vendor docs | Grant exact permission/agent config and test |

**Do not blindly move every classpath library onto the module path:** automatic modules can cause split-package conflicts, duplicate module names, `ServiceLoader` differences, reflection/open-package issues, resource lookup changes, or incompatible module descriptors. **Test before changing deployment layout.**

### 7.2. Understanding `ALL-UNNAMED` properly

`ALL-UNNAMED` applies to **all unnamed modules** (classpath code), and does not allow selective syntax like "only JAR X." If you run a Spring Boot fat JAR or custom launcher, inspect how the classloader creates unnamed modules and where native code resides.

**You cannot** invent flags like `--enable-native-access=path/to/libfoo.so` or `--enable-native-access=package.name.*`: the JVM requires **module names or `ALL-UNNAMED`**. To scope by library, you must change **module/deployment boundaries**, rather than looking for a nonexistent permission wildcard.

### 7.3. Frequent confusion between runtime and build configurations

| Setting | Solves native access restriction? | Other meaning |
| --- | --- | --- |
| **`--enable-native-access=M1,M2`** | **Yes**, for the named modules | Confirms intent for modules performing restricted operations |
| **`--enable-native-access=ALL-UNNAMED`** | **Yes**, though broad in scope | Grants entire classpath |
| **`--illegal-native-access=deny`** | **Does not grant**; blocks ungranted modules | Tests future state |
| `-Djava.library.path=/path` | **No** | Helps `System.loadLibrary` locate binaries |
| `LD_LIBRARY_PATH`/`PATH`/`DYLD_LIBRARY_PATH` | **No** | Controls OS native loader (OS/policy dependent) |
| `--add-opens` | **No** | Permits reflective access into packages |
| `--add-exports` | **No** | Permits compile/runtime access to exported JDK internal packages |
| `--enable-preview` | **No** | Enables preview features per release; FFM final since JDK 22 |
| `--add-modules` | **No** | Resolves Java modules, does not automatically grant native access |
| `-agentlib`/`-agentpath` | **Does not automatically grant** Java caller modules | Loads native agents per launcher contract |

## 8. Hands-on JNI experiment with `--illegal-native-access=deny`

The Java + C example below helps distinguish **module permissions** from **native library paths**. The Java file sits on the **classpath** (unnamed module). The C code uses the target JDK's JNI headers. C compilation is shown only for **Linux x86_64/AArch64 with a matching compiler and headers**; adjust commands/linkers for other OSes.

Create `NativeMath.java`:

```java
public final class NativeMath {
    static {
        System.loadLibrary("nativemath");  // Restricted operation since JDK 24.
    }

    private static native int add(int left, int right);

    public static void main(String[] args) {
        Module owner = NativeMath.class.getModule();
        System.out.println("module=" +
                (owner.isNamed() ? owner.getName() : "ALL-UNNAMED"));
        System.out.println("nativeAccess=" + owner.isNativeAccessEnabled());
        System.out.println("2 + 3 = " + add(2, 3));
    }
}
```

Create `NativeMath.c`:

```c
#include <jni.h>

// NativeMath.add is a static method; the second parameter is jclass.
JNIEXPORT jint JNICALL Java_NativeMath_add(
        JNIEnv *env, jclass clazz, jint left, jint right) {
    (void) env;
    (void) clazz;
    return left + right;
}
```

Steps for learners to run on **Linux**, with `JAVA_HOME` pointing to the JDK:

```bash
javac -h . NativeMath.java

cc -shared -fPIC \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/linux" \
  -o libnativemath.so NativeMath.c

# Purpose: prove permission is denied; expects IllegalCallerException.
java --illegal-native-access=deny \
  -Djava.library.path=. NativeMath

# Grant right permission to unnamed module while keeping deny for others:
java --enable-native-access=ALL-UNNAMED \
  --illegal-native-access=deny \
  -Djava.library.path=. NativeMath
```

**Expected on the second command**: `nativeAccess=true` and `2 + 3 = 5`. The denial test fails in `System.loadLibrary` before `native add` can even be invoked. If `.so` fails to build, nothing about native policy has been proven yet: resolve compiler/ABI/headers/library paths first. Windows requires a DLL and matching compile commands; macOS requires a dylib and appropriate linker flags.

### 8.1. Two observable errors that must not be conflated

- **`IllegalCallerException`**: the JVM rejected **ungranted native access** under `--illegal-native-access=deny`; the fix is identifying the caller module and deciding on a policy grant.
- **`UnsatisfiedLinkError`**: failed to find/load the library, wrong architecture, missing OS dependencies, or missing JNI symbol/binding; **granting native access does not fix** library paths or ABIs.
- **Crash/SIGSEGV**: native code violated memory safety; **granting native access does not make native code safe**.

In the JNI example, `javac -h .` generates the JNI header. You do not need `--enable-preview` to compile `NativeMath.java`: JEP 472 is a runtime policy change, not preview syntax.

### 8.2. Moving the bridge into a named module

After packaging the bridge as module **`com.example.nativebridge`**, the permission can be narrowed:

```text
java --enable-native-access=com.example.nativebridge \
     --illegal-native-access=deny \
     --module-path mods \
     -m com.example.app/com.example.app.Main
```

Assumes **both native loading and `native` declarations** reside in `com.example.nativebridge`. If code in `com.example.app` also calls restricted FFM methods directly, inventory and grant that module too — or move the calls into the bridge. Do not copy example module names into production before verifying with `jar --describe-module`, `jnativescan`, and runtime stacks.

## 9. FFM: replacing JNI can help, but does not eliminate permission requirements

FFM since JDK 22 (JEP 454) provides a standard API for calling native code and managing foreign memory, avoiding much JNI boilerplate. Still:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.SymbolLookup;
import java.nio.file.Path;

static void loadNativeLib(Path absoluteLibraryFile) {
    try (Arena arena = Arena.ofConfined()) {
        // libraryLookup is a restricted FFM method:
        SymbolLookup lookup =
                SymbolLookup.libraryLookup(absoluteLibraryFile, arena);

        // Subsequent steps must use exact ABI/signature/lifetimes.
        // Do not assume lookup success means calling is safe.
        System.out.println(lookup);
    }
}
```

This is an **illustrative method snippet** (placed inside a Java class). It only loads the library and creates a lookup without calling a specific symbol. Pass only genuinely trusted library paths; native code can execute **immediately upon load**.

**Two pitfalls to avoid:**

1. `Linker.nativeLinker()` itself provides the platform linker; **creating downcall/upcall handles or loading native libraries** are the corresponding restricted operations. Do not assume "every import of `java.lang.foreign` needs permission"; identify the exact calls.
2. FFM offers stronger lifetime/bounds controls than traditional JNI/Unsafe patterns, yet **defining an incorrect `FunctionDescriptor`, ABI, or `MemorySegment.reinterpret`** can still crash the JVM. Granting permission does not prove correctness.

When replacing JNI with FFM, still inventory **modules calling restricted FFM** and update `--enable-native-access`. Features standardized in Java 24 like Stream Gatherers, the Class-File API, virtual threads, AOT, and post-quantum cryptography are **independent** of this native access policy.

## 10. Upgrade testing: start from the running JDK, not just compiled code

### 10.1. Phase A — Establish a baseline on the current JDK

1. Confirm **JDK vendor/build/update**, OS, CPU architecture, container base image, and ABI (`glibc/musl` on Linux).
2. Capture the **dependency tree/BOM/SBOM** and actual artifacts, including transitive JARs and native binaries.
3. Run `jnativescan` for the target release and save results per module/JAR.
4. Run workloads with `--illegal-native-access=warn` **before granting permissions broadly**, capturing stderr and JFR native library events.
5. Document ownership of each native path, requirements, platform coverage, fallbacks, and security patches.
6. Do not change JDK, library versions, container image, and module layout simultaneously without an established baseline.

### 10.2. Phase B — Test future compatibility with `deny`

1. Grant `--enable-native-access` only to identified modules.
2. Run **`--illegal-native-access=deny`** across unit/integration/E2E tests.
3. Cover **cold start, startup agents, happy paths, optional features, first-call native bindings, error paths, and failover**; warnings on current JDKs may appear only on the first call.
4. Test **all committed OS/architectures**, especially distinct native binaries for `linux/amd64`, `linux/arm64`, Windows, and macOS.
5. Verify crashes, missing libraries, ABI mismatches, memory pressure, resource cleanup, and security auditing.
6. If a path fails: identify **which operation and which caller module**; do not switch the entire system to `ALL-UNNAMED` automatically.

### 10.3. Phase C — Controlled JDK and dependency upgrades

| Change | What to check |
| --- | --- |
| **JDK 21 → JDK 25 LTS** | FFM standardized since 22; JNI restrictions since 24; provider/agent compatibility |
| **JDK 24 → 25** | Drop non-LTS assumptions, update native libraries, and test `deny` |
| **JDK 25 → 27** | `warn` remains default (as of 11/2026), keep testing `deny` |
| **Classpath → module path** | Automatic module names, split packages, reflection, `ServiceLoader`, resource lookup |
| **JNA/JNI → FFM** | ABI descriptors, memory lifetimes, downcall permissions, performance, and error handling |
| **Container architecture/OS** | Native library binaries, libc/OS loaders, and file permissions |
| **Custom jlink/jpackage** | Launcher JVM args, module graph, and native artifacts inside the distribution |

Do not treat `--enable-native-access` as **a compile-time flag**; if compiler/Gradle tests pass yet the Kubernetes image lacks the runtime flag, production can emit warnings or fail.

### 10.4. Recommended CI gate

A practical CI gate:

```text
Inventory: complete dependency/SBOM with owners
  -> jnativescan scan for target --release
  -> manual review of per-module permissions
  -> integration tests with --illegal-native-access=deny
  -> native library load/ABI/platform tests
  -> security & performance smoke tests
  -> approval + canary deployment
```

Persist **module names, startup args, JDK version, native binary checksums, test matrix, and approved exceptions**. A test suite that never executes native paths must not be marked "fully ready."

## 11. Enforcing permissions in Gradle, Maven, IDEs, and deployment

### 11.1. Gradle Kotlin DSL (JDK 25 LTS example)

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

// Module name must be real, verified via jar/jnativescan.
val nativeAccessArgs = listOf(
    "--enable-native-access=com.example.nativebridge",
    "--illegal-native-access=deny"
)

tasks.withType<Test>().configureEach {
    jvmArgs(nativeAccessArgs)
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs(nativeAccessArgs)
}
```

This Gradle snippet configures only **Gradle `Test`/`JavaExec` JVMs**, and does not automatically pass flags to containers/systemd/Java launchers outside Gradle. If tests run on the classpath and the native bridge is not yet modularized, `com.example.nativebridge` will **not** grant the unnamed module; either adjust module layout or temporarily use `ALL-UNNAMED` with guardrails.

### 11.2. Maven Surefire

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <configuration>
    <argLine>
      --enable-native-access=ALL-UNNAMED
      --illegal-native-access=deny
    </argLine>
  </configuration>
</plugin>
```

This is a template for **classpath-based tests**, not a recommendation to use `ALL-UNNAMED` for all deployments. If JaCoCo or other agents also use `argLine`, **merge** configurations instead of overwriting and dropping instrumentation.

### 11.3. Service/container runtime

Hypothetical example when **the native bridge is already a named module**:

```text
java \
  --enable-native-access=com.vendor.codec \
  --illegal-native-access=deny \
  --module-path /opt/app/modules \
  -m com.example.app/com.example.app.Main
```

Record the exact flags in **Kubernetes Deployment/Helm values**, Docker entrypoints, launchers, or service configs; verify the actual `java` binary and module name in the real runtime. For classpath-based apps:

```text
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -jar app.jar
```

A classpath configuration is a **broad-scope exception** that must undergo security review; whenever possible, narrow permissions using the module path.

### 11.4. Do not hard-code native config for every library

Library developers should **document** that a module needs permission, while the **application developer/deployer** decides whether to grant it. A dependency should not tamper with launcher flags or silently authorize native access for the entire JVM. That is the core of JEP 472's *integrity by default* principle.

## 12. Distinguishing native access errors during upgrades

| Symptom | Cause to check | Correct approach |
| --- | --- | --- |
| `System.loadLibrary` warning on JDK 24–27 | Module calling restricted method lacks permission | Identify module from warning/scan; grant appropriate `--enable-native-access` |
| `IllegalCallerException` under `deny` | Module lacks permission | Do not swallow exception; inventory module and grant after review |
| `UnsatisfiedLinkError: no X in java.library.path` | JVM cannot find native library | Inspect files, `-Djava.library.path`, and packaging — **separate** from permissions |
| `UnsatisfiedLinkError: wrong ELF class` or Win32 error | Binary has wrong 32/64-bit, arch, or platform | Select native artifact matching target ABI |
| Missing `libstdc++`/`glibc`/DLL dependency | Unpackaged OS dependency | Inspect loader paths, OS base image, and dependencies |
| JNI symbol not found | Wrong exported symbol name, signature, or header | Generate header with `javac -h`, check ABI and `JNI_OnLoad` |
| JVM crash/SIGSEGV after granting permission | Native memory corruption or ABI mismatch | Analyze `hs_err_pid*.log`, native stack, and versions; do not broaden permissions |
| `InaccessibleObjectException` | Encapsulation/reflection, not native policy | Check module opens/migrate off JDK internals; do not try `--enable-native-access` |
| FFM `WrongThreadException` / invalid scope | Arena confinement/lifetime | Fix memory ownership code; not a module permission error |
| `NoClassDefFoundError` after module-path migration | Broken module graph/classloader/dependency | Restore module mapping/resolution; not a native permission error |
| `jnativescan` empty, yet runtime uses JNI | Dynamic plugin/reflection/native-only/unscanned dependency | Expand inventory and workload, use JFR/OS tools |
| `--enable-native-access=M` yet warnings remain | Wrong module name, or load/bind sits in another module | Check `jar --describe-module`, `Module.getName`, and warnings |
| CI passes, container fails | Different startup args/toolchain or missing native binary | Compare CLI, image, JDK version, arch, and permissions |
| JDK 27 warnings vanish after `ALL-UNNAMED` | Broad grant masked the signal | Narrow permissions gradually; test `deny` with module path |

### Recommended investigation sequence

1. **Error category:** `IllegalCallerException`, `UnsatisfiedLinkError`, `ExceptionInInitializerError` (wrapping a load failure inside a static initializer), crash, or reflection error?
2. **Caller/module:** class and module making the restricted call; verify with `Module.isNativeAccessEnabled`.
3. **Native binary:** exists, right file type/arch/ABI, transitive dependencies, OS loader permissions?
4. **JDK build:** vendor/build/update, `--illegal-native-access` mode, and actual startup args.
5. **Test path:** does the failure happen only on first invocation, a plugin path, a container platform, or specific load?
6. **Fix the right layer**, re-run the same workload under `deny`, and record results for future upgrades.

## 13. Security boundaries and long-term architectural choices

### 13.1. Reducing risk before granting permission

**Consider:**

- Replacing a native library used for a simple operation with **standard Java** when performance and deployment needs allow.
- Migrating complex JNI to standard FFM to cut boilerplate and get stricter memory lifetimes/bounds — **without removing the permission requirement for restricted operations**.
- Isolating code that truly needs native access into **a named bridge module**, rather than granting the entire unnamed classpath.
- Running native-intensive/untrusted workloads in a **separate process/container** with OS limits and controlled IPC if the threat model warrants it.
- Pinning and signing/verifying native binaries, SBOMs, vulnerability scanning, timely vendor patching, and restricting temp extraction directories and write permissions.
- Auditing callbacks, pointers, buffer lifetimes, thread confinement, crashes, and error paths in JNI/FFM.

**Do not conclude:** "we used a named module ⇒ the native code is safe"; a granted module can still load dangerous native code inside the same process. `--enable-native-access` is a decision to **accept the ability to call native code**, not a security boundary against already loaded native code.

### 13.2. Changes to keep distinct from JEP 472

| Other mechanism | Its own purpose | Replaces native permission? |
| --- | --- | --- |
| **`--enable-preview`** | Preview language/API features of that release | **No** |
| **`--add-opens`/`--add-exports`** | Java module encapsulation | **No** |
| **JEP 498 / `sun.misc.Unsafe` warnings** | Preparing to remove unsupported memory-access APIs | **No**; risks may coexist simultaneously |
| **JEP 486 — Security Manager** | Permanently disables the Security Manager starting in JDK 24 | **No**; not a JNI granting mechanism |
| **JEP 454 — FFM API** | Standard API replacing many JNI use cases | Still has restricted methods |
| **JEP 491 — virtual threads + synchronized** | Pinning/monitor changes in JDK 24 | Does not grant native access; native frames still affect behavior |
| **JEP 493 — jlink runtime-image linking** | Builds runtime images without packaged JMODs on supported builds | Does not grant native access automatically |
| **JEP 483 — AOT class loading/linking** | Improves startup in the JVM | Does not fix native permissions; test AOT/CDS separately |
| **JEP 496/497 — ML-KEM/ML-DSA** | Post-quantum cryptographic algorithms | Not permission to load arbitrary native code |

When upgrading JDKs, an application can emit **multiple distinct warning categories**. Do not lump `Unsafe` or final-field mutation warnings together with JNI and add `ALL-UNNAMED` as a "blanket fix."

## 14. Migration reporting and completion criteria

A rollout assessment should track **both coverage and granted permissions**:

| Criterion | Evidence to keep | Met when |
| --- | --- | --- |
| **Artifact coverage** | BOM/SBOM, checksums, transitive JARs | No unowned dependencies remain |
| **Static scan** | `jnativescan --release <target>` outputs | Native modules are reviewed by owners |
| **Runtime coverage** | JFR/stderr from covering workflows | First-use native, optional paths, and agents tested |
| **Module policy** | List of `--enable-native-access=M...` | Rationale documented per module; no unexplained broad grants |
| **Strict-mode gate** | Integration/E2E with `--illegal-native-access=deny` | Zero **unauthorized** `IllegalCallerException` |
| **Native artifact compatibility** | OS/arch/ABI/libc matrix | Loading + function calls succeed on supported platforms |
| **Security** | Provenance, CVEs, signatures, KMS/HSM vendor docs | Native binaries/agents meet security policy |
| **Stability** | Crash logs, memory/CPU, latency/throughput | No regressions exceeding SLOs |
| **Release** | Startup args, JDK version, deployment checks | Production runtime config matches approved policy |
| **Future maintenance** | Owner, dependency update policy, review date | Permissions re-inventoried whenever JDK/libs change |

**Example acceptance requirement:** "On approved builds of JDK 25 LTS and JDK 27, all integration tests on `linux/amd64` and `linux/arm64` run with `--illegal-native-access=deny`; only modules `com.vendor.codec` and `com.example.nativebridge` are granted access; zero `IllegalCallerException`, missing libraries, or native crashes occur across tested workloads."

This is a **bounded test objective**, not a claim that every platform or every rare call path has been proven.

## 15. Review questions

**1. Why is `--enable-native-access=ALL-UNNAMED` unsuitable as the final answer for every app?** Because it grants permission to **all code on the classpath**, including dependencies needing no native access; the lower-privilege approach is isolating the bridge as a named module and granting it individually.

**2. Does Java 27 block JNI by default yet?** No. Per Java 27 documentation, the default is **`warn`**. However, `deny` will become the default in a future release; test now.

**3. `jnativescan --print-native-access` outputs no modules — can all native tests be deleted?** No. Static scanning can miss unscanned plugins/JARs, dynamically generated code, native binaries, and call paths appearing only at runtime.

**4. When `--illegal-native-access=deny` throws `IllegalCallerException`, will adding `-Djava.library.path` fix it?** No. The library path solves **finding the binary**; native access flags solve **permission to execute restricted calls**.

**5. A library is loaded via `System.loadLibrary` in module A, while `native` methods are declared in module B. Which module should be granted?** Inspect **both restricted operations**; both A and B may require their respective grants.

**6. Does moving a JAR to the module path automatically make it a safe library?** No. An automatic module only provides a **module name and clearer permission boundary**; native code and ABI risks still remain.

**7. Since the FFM API was standardized in JDK 22, is `--enable-native-access` still required?** Yes, for **restricted FFM methods** like `SymbolLookup.libraryLookup`, `Linker.downcallHandle`, and `MemorySegment.reinterpret`. Non-restricted operations do not necessarily need it.

**8. Does enabling native access for a module make `java -jar` automatically locate `libfoo.so` properly?** No. You still need the native file matching OS/architecture, loader paths, and dependencies.

**9. A JNI warning appeared once and then disappeared; can the issue be considered gone?** No. JEP 472 emits **at most one warning per module**; subsequent calls still occur and will be blocked if `deny` is enabled without a grant.

**10. Should CI use `--illegal-native-access=allow` to reduce warning noise?** No. That hides upgrade risk; use **`deny` alongside approved `--enable-native-access` grants**.

## 16. Official documentation and references

1. [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): JDK 24 policy, JNI loading and binding, warnings, permission scopes.
2. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms JEP 472 and native access warnings since JDK 24.
3. [Oracle JDK 27 — Migrating from JDK 8 to Later Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): native restrictions, `allow/warn/deny`, `jnativescan`, JFR native-load events, module path.
4. [Oracle JDK 27 — java command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--enable-native-access`, `--illegal-native-access` options, and notice of planned default change.
5. [Oracle JDK 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): list of restricted FFM methods, granting via CLI/manifest/jlink/dynamic layers.
6. [Oracle JDK 24 — jnativescan command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jnativescan.html) and [JDK 27 — jnativescan command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html): `--class-path`, `--module-path`, `--add-modules`, `--release`, and `--print-native-access`.
7. [Oracle JDK 27 — `Module.isNativeAccessEnabled`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html): checking permission on a **specific module**.
8. [Java Native Interface Specification JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/index.html): library loading, native binding, JNI lifecycle, and risks.
9. [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM standardized since JDK 22 yet still has restricted operations.
10. [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): why the legacy Security Manager does not address native policy from JDK 24 onward.
11. [Oracle JDK 27 — JFR](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html) and [jcmd](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): observing loaded native libraries and runtime recordings.
12. [OpenJDK JAR File Specification — Enable-Native-Access](https://docs.oracle.com/en/java/javase/27/docs/specs/jar/jar.html): manifest `Enable-Native-Access: ALL-UNNAMED` for executable JARs.

> **Key takeaway:** When upgrading JDKs, **do not grant `ALL-UNNAMED` just to erase warnings**. Instead: **inventory dependencies/JARs/native binaries → scan with `jnativescan` → observe runtime/JFR → pinpoint exact modules making restricted calls → grant minimal `--enable-native-access` → run all workflows under `--illegal-native-access=deny`**. Java 24–27 still default to `warn`, but the future will switch to `deny`; configuring least privilege today both reduces risk and prevents breakage on future upgrades.
