# Granting Permission with `--enable-native-access` for Named Modules and `ALL-UNNAMED`

> **Chapter:** Native Access  
> **Module:** `JAVA_VERSION_JAVA24` — examining Java 24 capabilities that remain important when developing on newer JDKs, distinguishing standard features from version-dependent rules, and selecting how to apply, test, and upgrade.  
> **Reference date:** 29/11/2026. Since **JDK 24**, [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) unifies the warning and native access permission mechanism for **JNI** and the **Foreign Function & Memory API (FFM)**. On **JDK 27**, `--enable-native-access=<modules>` remains the supported way to grant permissions; `--illegal-native-access=warn` remains the default, while `deny` is expected to become the default in **a future release not fixed here**. This lesson prioritizes accurate, narrowly scoped grants and testing with `deny`; it does not treat silencing warnings via `allow` as a long-term solution.

## 1. Why does Java control native access?

Java provides managed memory, type checking, and relatively strict access rules. When an application **loads an OS machine-code library** or **links to a native function**, code outside the JVM can:

- read/write memory beyond bounds the JVM can prove safe;
- invoke functions with mismatched ABIs/signatures, causing **crashes** or silent data corruption;
- execute instructions in a native library's initialization section immediately when the library loads;
- interact with OS resources, native threads, file descriptors, or JNI structures.

Java supports native interop through two major avenues:

1. **JNI — Java Native Interface:** commonly found in long-standing C/C++ libraries, JDBC drivers with native bridges, JNI wrappers, JNA/JNR, machine-learning libraries, compression, cryptography, and agents.
2. **FFM — Foreign Function & Memory API:** standard API since **JDK 22 (JEP 454)** for managing foreign memory and calling native functions without writing JNI wrappers for every function.

Not every FFM operation or Java library call is a **restricted operation**. Restricted scope covers operations that truly unlock dangerous native capabilities such as **loading libraries, binding native methods, creating downcall handles, upcall stubs, or reinterpreting foreign memory**; the exact method list must be checked against the Javadoc of the target JDK.

**JEP 472** does not delete JNI, disable FFM, or force every application to enable native access. It requires operators to **explicitly decide which modules are allowed to perform restricted native operations**, rather than letting arbitrary libraries gain access silently without leaving a trace.

### 1.1. The permission boundary is the module, not the package or class

In JPMS (Java Platform Module System), every class belongs to **one module**:

- **Named module:** a module with a name, either explicit via `module-info.java` or an automatic module on the module path.
- **Unnamed module:** classes placed on the **classpath** typically belong to their class loader's unnamed module.

`--enable-native-access` accepts **named module names** or the special value **`ALL-UNNAMED`**. There is no official syntax `--enable-native-access=com.acme.package.SomeClass`, nor can you grant permission to an individual method.

## 2. JDK 24 through JDK 27: what still holds true?

| Stage | JDK / JEP status | What to remember |
|---|---|---|
| **JDK 22–23** | **Standard FFM** since [JEP 454](https://openjdk.org/jeps/454), with native access restrictions on restricted FFM operations. | Coordination rules between FFM and JNI **were not yet unified** as in JDK 24. |
| **JDK 24** | **JEP 472**, JNI begins warning when loading native libraries/binding native methods in ungranted modules; FFM follows the unified policy. | `--enable-native-access=M1,M2` or `ALL-UNNAMED`; `--illegal-native-access=warn` default, `deny` for testing. |
| **JDK 25–26** | Per-module native access model continues to be supported. | Do not conflate with reflection access flags or legacy hacks; target the right module. |
| **JDK 27** | Oracle's [java launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) docs still specify `warn` as default; docs note **it will change to `deny` in the future**. | Test with `--illegal-native-access=deny` right now; grant the exact module executing the operation. |

**Do not write "JDK 27 already switched the default to deny."** Current JDK 27 documentation still states **`warn`** is the default. The future will change, but do not deduce an exact JDK release or deployment date from a warning message.

This native access rule is **not** a preview feature: do not use `--enable-preview` to grant permissions, and it differs from `--add-opens`, `--add-exports`, or `--enable-final-field-mutation`. Each serves its own purpose and they are not interchangeable.

## 3. Exact syntax of `--enable-native-access`

### 3.1. A single named module

```bash
java --enable-native-access=com.acme.nativebridge \
     --module-path mods \
     --module com.acme.app/com.acme.app.Main
```

This grants native access to **`com.acme.nativebridge`**, **not implicitly to `com.acme.app`**. Code in `com.acme.app` can call the bridge's Java API; the **module directly executing the restricted operation** is the one that needs permission. If both modules execute restricted operations directly, both must be granted access.

### 3.2. Multiple named modules

```bash
java --enable-native-access=com.acme.nativebridge,com.vendor.codec \
     --module-path mods:libs \
     --module com.acme.app/com.acme.app.Main
```

On Linux/macOS, the **module path** separator is typically a colon `:`; on Windows, a semicolon `;`. The **granted module list** in `--enable-native-access` uses commas **on both operating systems**. Do not accidentally leave spaces that split it into separate JVM options.

### 3.3. Code running on the classpath

```bash
java --enable-native-access=ALL-UNNAMED \
     --class-path app.jar:lib/native-wrapper.jar \
     com.acme.Main
```

**`ALL-UNNAMED` grants permission to all unnamed modules** (classpath code, potentially across multiple class loaders), **not just one JAR or class**. This is a fairly broad scope. If the application uses the classpath model and requires JNI/FFM, this may be necessary; however, for systems with hardening requirements, consider **moving the native library alone onto the module path** and granting by named module to narrow the scope.

An application using both classpath and module path may need **both module categories**:

```bash
java --enable-native-access=ALL-UNNAMED,com.acme.nativebridge \
     --module-path mods --add-modules com.acme.nativebridge \
     --class-path app.jar com.acme.Main
```

Include a module in the list only after verifying it genuinely makes restricted native calls. Do not declare `ALL-UNNAMED` out of habit "just in case" when libraries needing permission have already been separated into named modules.

### 3.4. Granting access does not disable all JVM protections

| Option / mechanism | Primary scope | Does it replace `--enable-native-access`? |
|---|---|---|
| **`--enable-native-access=M1,M2`** | Allows named modules to perform restricted native operations. | **Exact mechanism required** for this goal. |
| **`--enable-native-access=ALL-UNNAMED`** | Allows code in unnamed modules to perform restricted native operations. | **Works, but broad in scope**. |
| `--add-opens=M/P=N` | Opens a package for deep reflection. | **No.** Reflection access differs from native access. |
| `--add-exports=M/P=N` | Opens access to public types of a qualifiedly exported package. | **No.** Does not grant JNI/FFM restricted permissions. |
| `--enable-preview` | Enables preview features of that specific JDK. | **No.** FFM has been standard since JDK 22. |
| `-Djava.library.path=...` | Helps specify search paths for native libraries during `loadLibrary`. | **No.** A found library still needs permission if the loading module lacks a grant. |
| OS / container permissions | Controls processes, filesystem, capabilities, and OS resources. | **No.** JVM flags do not replace OS security. |

## 4. Modes for handling ungranted access

The second option is **`--illegal-native-access=<mode>`**, controlling behavior when a module performs restricted native access **without being granted permission**.

| Mode | Behavior on JDK 24–27 | When to use? |
|---|---|---|
| **`warn`** | Allows the operation to proceed, emitting a warning the first time illegal native access occurs **in a module** (at most one warning/module per JEP 472). | **Current default**, helpful for finding libraries missing permissions. |
| **`deny`** | Rejects restricted operations with **`IllegalCallerException`**. | **Recommended in CI/smoke tests**, to prove modules genuinely needing native access are properly granted and to prepare for future policy. |
| **`allow`** | Allows the operation to proceed without printing warnings. | Only a **temporary escape hatch** that can hide misconfigurations; **do not** use to claim a system is hardened. |

Example proactive check:

```bash
# Test strict policy: every ungranted module is rejected.
java --enable-native-access=com.acme.nativebridge \
     --illegal-native-access=deny \
     --module-path mods \
     --module com.acme.app/com.acme.app.Main
```

**Meaning:** `com.acme.nativebridge` is permitted; **any other module** attempting a restricted operation can still be rejected. That is the value of the test: avoiding overusing `ALL-UNNAMED` or `allow` to accidentally authorize the entire application.

**Distinguishing warnings from other errors:**

- `WARNING: ... Use --enable-native-access=...`: module lacks permission, though in `warn` mode the operation still proceeds.
- `IllegalCallerException`: `deny` policy rejected restricted access.
- `UnsatisfiedLinkError`: JVM cannot find or link the native library/symbol/ABI; **granting permission will not fix library paths or symbol errors**.
- `NoSuchMethodError`/`ClassNotFoundException`: classpath, version, or API errors, **not** evidence of missing native access.

## 5. Runnable example — checking native permission on the classpath without calling a C library

To observe permissions, we use a **restricted FFM method** instead of building a native library. The goal is simply to ask the JVM to create a **downcall method handle**; the program **does not invoke the handle** and calls no native address.

File `NativeAccessProbe.java`, running on **JDK 24+**:

```java
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.invoke.MethodHandle;

public final class NativeAccessProbe {
    public static void main(String[] args) {
        Module owner = NativeAccessProbe.class.getModule();
        String label = owner.isNamed() ? owner.getName() : "ALL-UNNAMED";

        System.out.println("Module = " + label);
        System.out.println("Native access enabled = "
                + owner.isNativeAccessEnabled());

        // Linker.nativeLinker() is not the restricted operation in this example;
        // Linker.downcallHandle(...) IS a restricted method.
        // We do not invoke the method handle, so no C library is needed.
        MethodHandle handle = Linker.nativeLinker()
                .downcallHandle(FunctionDescriptor.ofVoid());
        System.out.println("Downcall handle type = " + handle.type());
    }
}
```

Compile:

```bash
java --version
javac --version
javac --release 24 NativeAccessProbe.java
```

Run under the three policies:

```bash
# A — default warn, still creates handle and emits native access warning:
java NativeAccessProbe

# B — deny, ungranted: rejected at downcallHandle(...):
java --illegal-native-access=deny NativeAccessProbe

# C — grant ALL-UNNAMED, deny all other accesses: succeeds:
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny NativeAccessProbe
```

When running **C**, typical output:

```text
Module = ALL-UNNAMED
Native access enabled = true
Downcall handle type = (MemorySegment)void
```

JDK/ABI implementations may format type names or handle descriptions differently. What matters is **`isNativeAccessEnabled() == true`**, no missing-permission warning emitted, and successful handle creation. In mode **B**, the expected exception is `IllegalCallerException` due to the restricted operation; do not confuse it with native symbol lookup since the example never calls a specific C function.

**Why use an FFM sample?** If the example used `System.loadLibrary("missing")`, after granting permission the JVM would still report **`UnsatisfiedLinkError`** because no library exists. That tests two different failure causes, easily misleading learners into thinking the grant had no effect. This FFM example isolates the native access policy without **requiring a C compiler or downloading DLL/SO/DYLIB files**.

### 5.1. Why is `Module.isNativeAccessEnabled()` useful?

`java.lang.Module.isNativeAccessEnabled()` is a **standard API since Java 22** that reports whether a module is currently permitted to perform restricted native operations.

You can use it at startup to detect missing configuration:

```java
static void requireNativeAccess(Class<?> bridgeClass) {
    Module module = bridgeClass.getModule();
    if (!module.isNativeAccessEnabled()) {
        throw new IllegalStateException(
                "Requires --enable-native-access for module: "
                + (module.isNamed() ? module.getName() : "ALL-UNNAMED"));
    }
}
```

This snippet is an **illustrative utility**; it does not grant permissions itself and does not replace the JVM's runtime check. It does not verify **whether native files exist** or **ABI compatibility**; it only detects the enablement state of the module containing the bridge class.

## 6. Named module example: narrowing grants instead of exposing the entire classpath

This example places restricted code inside **named module `com.example.nativeprobe`**. There are no external dependencies outside the JDK; only **two source files** are illustrated in the lesson, which learners create in their own project.

### 6.1. Source layout

```text
src/
  com.example.nativeprobe/
    module-info.java
    com/
      example/
        nativeprobe/
          Main.java
```

File `src/com.example.nativeprobe/module-info.java`:

```java
module com.example.nativeprobe {
    // java.base (containing the FFM API) is read automatically.
}
```

File `src/com.example.nativeprobe/com/example/nativeprobe/Main.java`:

```java
package com.example.nativeprobe;

import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.invoke.MethodHandle;

public final class Main {
    public static void main(String[] args) {
        Module module = Main.class.getModule();
        System.out.println("Module = " + module.getName());
        System.out.println("Native access enabled = "
                + module.isNativeAccessEnabled());

        MethodHandle handle = Linker.nativeLinker()
                .downcallHandle(FunctionDescriptor.ofVoid());
        System.out.println("Created handle = " + handle.type());
    }
}
```

### 6.2. Compiling and running

```bash
# Run in the directory containing "src"; java/javac actually from JDK 24+.
javac --release 24 --module-source-path src -d mods \
      -m com.example.nativeprobe

# Fails permission under deny policy (module not granted):
java --illegal-native-access=deny \
     --module-path mods \
     -m com.example.nativeprobe/com.example.nativeprobe.Main

# Correct: grant only the module needing restricted FFM access:
java --enable-native-access=com.example.nativeprobe \
     --illegal-native-access=deny \
     --module-path mods \
     -m com.example.nativeprobe/com.example.nativeprobe.Main
```

On the final run, expect:

```text
Module = com.example.nativeprobe
Native access enabled = true
Created handle = (MemorySegment)void
```

**Counter-example test:** Pass `--enable-native-access=ALL-UNNAMED` **alone** with the named module above and `--illegal-native-access=deny`. Module `com.example.nativeprobe` **still has no permission**. The value `ALL-UNNAMED` is not a wildcard for all named modules.

### 6.3. When the main application and native library are two separate modules

```mermaid
flowchart LR
    A["com.acme.service (main)"] --> B["com.acme.nativebridge (JNI/FFM)"]
    B --> C["Restricted native load / link"]
    D["--enable-native-access=com.acme.nativebridge"] -.-> B
```

A service module might merely call a Java wrapper like `NativeCodec.compress(...)`, while the wrapper module actually executes `System.loadLibrary(...)` or `Linker.downcallHandle(...)`. **Grant permission to the wrapper module**, do not blindly grant the service simply because it contains `main`. If the service also executes restricted operations directly, add permission for the service as well.

## 7. How JNI differs from FFM when determining which module needs permission

**JEP 472** specifies two groups of restricted JNI operations:

1. **Loading native libraries**: `System.load(...)`, `System.loadLibrary(...)`, and the corresponding `Runtime` variants. Permission is needed on **the module of the code calling load**.
2. **Binding native methods**: when the JVM first links a method declared `native` to the corresponding native function. Permission is needed on **the module declaring the native method**, not necessarily the module calling that method externally.

### 7.1. Example distinguishing caller module and declaring module

```java
// Illustrative file inside module com.vendor.bridge:
package com.vendor.bridge;

public final class NativeMath {
    static {
        System.loadLibrary("acme_math"); // restricted load by com.vendor.bridge
    }

    public static native long add(long a, long b);
    // Binding of the native method also belongs to com.vendor.bridge.
}
```

If module `com.acme.service` calls `NativeMath.add(...)`, the right configuration is typically:

```bash
# Demo command: requires an "acme_math" library matching OS/ABI and valid module path.
java --enable-native-access=com.vendor.bridge \
     --illegal-native-access=deny \
     --module-path libs:mods \
     -m com.acme.service/com.acme.service.Main
```

**There is no real native file in this lesson**, so the JNI example only illustrates the permission boundary, **not a standalone runnable program**. Building the proper library, managing `java.library.path`/native library paths, and handling ABIs are separate concerns. Call `System.loadLibrary` only when the application actually needs to load an approved library; do not test random library names in production.

**Do not grant `java.base` just because `System.loadLibrary` lives in class `java.lang.System`**: the JVM checks **the module of the caller performing the operation**. Nor do you need to grant native access to every module that **merely calls** a `native` method declared in another module, provided the calling modules do not perform restricted operations themselves.

### 7.2. FFM methods marked restricted

Oracle JDK 27 [Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html) documentation lists examples:

| Restricted API | Why does it need permission? |
|---|---|
| `Linker.downcallHandle(...)` | Creates a call to a native function with a function descriptor whose ABI accuracy the JVM cannot prove. |
| `Linker.upcallStub(...)` | Supplies a native function pointer/callback pointing back into Java; signature and lifetime constraints are dangerous if misused. |
| `SymbolLookup.libraryLookup(...)` | Loads a native library that can run initialization code and depends on OS/loader behavior. |
| `MemorySegment.reinterpret(...)` | Can change the believed valid size/lifetime of a memory region, leading to out-of-bounds access. |
| `AddressLayout.withTargetLayout(...)` | Allows pointer dereferencing and memory region sizing that cannot be proved safe from Java types alone. |
| `ModuleLayer.Controller.enableNativeAccess(...)` | Extends native-access privilege to a dynamic module; this delegation operation itself is restricted. |

**Do not generalize "every FFM call needs `--enable-native-access`."** Operations with managed lifetimes that cannot exceed safe bounds—such as allocating/accessing a segment managed by an `Arena` per Javadoc—can be used without this privilege. But when building downcalls/upcalls, loading foreign libraries, or reinterpreting memory, check the restricted list for that exact release.

## 8. When a library lacks `module-info.java`: automatic modules

A non-modular JAR can still be placed on the **module path** and act as an **automatic module**. The JVM assigns its module name from `Automatic-Module-Name` in the manifest if present, or derives it from the JAR filename per JPMS rules.

Example with a hypothetical `native-codec-2.4.jar`:

```bash
# Inspect the module name inferred by the JDK instead of guessing from the filename:
jar --describe-module --file native-codec-2.4.jar
```

Assuming the output shows the real module name is `com.vendor.codec`, you can grant:

```bash
java --enable-native-access=com.vendor.codec \
     --illegal-native-access=deny \
     --module-path libs:native-codec-2.4.jar \
     -m com.acme.service/com.acme.service.Main
```

**Practical requirement:** The library must load cleanly on the module path (without breaking dependencies/exports/service loaders/classloaders). Automatic modules behave differently from the classpath, so do not move JARs blindly just to silence warnings. For complex libraries like JNA/JNR or frameworks using plugin classloaders, follow the vendor's JPMS support documentation.

**Module names can change** if merely inferred from JAR filenames and artifact naming changes. Pin module names intentionally (e.g., `Automatic-Module-Name` manifest header) or verify names with `jar --describe-module` in CI. Do not pass `--enable-native-access=lib.jar` because the parameter expects a **module name**, not a filename or path.

## 9. Still-supported ways to configure native access

The preferred way is passing the option **to the Java launcher before the main class/JAR/module** in startup scripts or deployment manifests. In addition, JDK 27 documentation notes:

| Configuration path | Example or requirement | Operational notes |
|---|---|---|
| **Java command line** | `java --enable-native-access=M1,M2 ...` | Clearest, easiest to audit in images/manifests and CI. |
| **`JDK_JAVA_OPTIONS`** | Add `--enable-native-access=...` to the environment variable. | Read automatically by the JVM launcher; control env provenance and avoid leaking unintentionally to all Java processes on the host. |
| **Argument file** | `java @runtime.args -jar app.jar` | Good for long commands; verify encoding, permissions, and file versioning. |
| **Executable JAR manifest** | `Enable-Native-Access: ALL-UNNAMED` | **Only supports `ALL-UNNAMED`** in executable JARs run via `java -jar`; cannot grant specific named modules via this manifest entry. |
| **`jlink` custom runtime** | `--add-options` plugin embeds launcher defaults in the image. | Requires controlled runtime builds; grant only modules truly needing access, audit final artifact. |
| **Dynamic module layers** | `ModuleLayer.Controller.enableNativeAccess(module)` | Caller must already hold appropriate native access; the method itself is restricted. Not a way to casually grant permissions from untrusted code. |

### 9.1. Argument file example

Contents of `runtime.args` (illustrative text file):

```text
--enable-native-access=com.acme.nativebridge
--illegal-native-access=deny
--module-path
mods
```

Command:

```bash
java @runtime.args --module com.acme.app/com.acme.app.Main
```

The argument file is created and protected by the operator; it is not auto-generated in the repository by this lesson. **Do not place secrets or unreviewed JVM flag lists in world-readable files.**

### 9.2. Manifest for executable classpath JARs

Manifest example:

```text
Manifest-Version: 1.0
Main-Class: com.acme.Main
Enable-Native-Access: ALL-UNNAMED

```

Only takes effect when launched as **`java -jar app.jar`** on an executable JAR with a valid manifest. Do not put `Enable-Native-Access: com.vendor.bridge` in the manifest: **it is not supported**. For multi-module apps, pass named module grants via CLI/argument file/runtime config instead of writing invalid manifest entries.

### 9.3. `ModuleLayer.Controller.enableNativeAccess` is not a permission bypass

Code creating dynamic module layers sometimes needs to enable native access for modules loaded after startup. The `ModuleLayer.Controller.enableNativeAccess(Module)` API exists, but **it is a restricted method**: only a caller that already holds native access can propagate permission through the designed mechanism. Do not write a utility allowing untrusted plugins to invoke this API themselves.

You can **check** permission status via:

```java
Module module = SomeNativeBridge.class.getModule();
System.out.println(module.getName()); // null if unnamed module
System.out.println(module.isNativeAccessEnabled());
```

This checks existing permission; it **does not grant permission** to the module when it returns `false`.

## 10. Finding the exact module needing permission with `jnativescan`

Since JDK 24, the **`jnativescan`** tool performs static analysis on **JARs** to detect:

- call sites to FFM/native-related methods marked restricted;
- `native` method declarations associated with JNI;
- JARs/modules containing these access points.

### 10.1. Scanning the classpath

```bash
jnativescan --version
jnativescan --release 27 --class-path app.jar:lib/nativebridge.jar

# Print a concise list of modules needing permission:
jnativescan --release 27 \
    --class-path app.jar:lib/nativebridge.jar \
    --print-native-access
```

If the tool returns **`ALL-UNNAMED`**, code inside a **JAR on the classpath** needs native access; that does not mean every class in the app directly uses JNI. From there, look up the JAR/method names in the detailed output to identify which library could be moved to the module path.

### 10.2. Scanning named modules

```bash
jnativescan --release 27 \
    --module-path libs \
    --add-modules com.acme.app \
    --print-native-access
```

In this mode, the tool scans the root module and relevant dependencies from the module path. **The `libs` directory must contain JARs/modules matching the scanner's expectations**; do not assume scanning a compiled classes folder behaves identically to the Java launcher. For JPMS projects, scan the actual built JAR artifacts.

### 10.3. Why specify `--release`?

With **multi-release JARs**, class contents can vary by JDK. `jnativescan --release 27` selects the corresponding classes and restricted API set for the **JDK to be deployed**. For instance, `--release 27` requires the `jnativescan` tool from **JDK 27** (or a build documented to support that target), not JDK 24 assumed to understand release 27. When omitted, the tool uses the release of the JDK containing `jnativescan` itself. When CI validates Java 24 and 27, select each matching target and compare outputs rather than inferring from one scan.

### 10.4. Limitations of static analysis

**Do not treat empty output as proof that the application uses no native code.** Some libraries:

- load classes/JARs via reflection or custom class loaders;
- generate bytecode dynamically, use method handles, or use generated JNI/FFM bridges;
- load native libraries only when a feature is exercised at runtime;
- ship different artifacts/implementations per OS/CPU architecture;
- call JNI/FFM from code outside the JAR set the scanner is inspecting.

Combine `jnativescan` with **startup warnings, `--illegal-native-access=deny`, integration tests, and JFR**. JFR has `jdk.NativeLibraryLoad` and `jdk.NativeLibraryUnload` events to help identify loaded native libraries. Static scanning maps risks; runtime tests verify actual execution paths.

## 11. Auditing launchers in Docker, Kubernetes, and build environments

Native access is granted by **the JVM running the actual process**, not by the Java source compiler. Audit every layer that can inject flags:

- Docker image entrypoints, `CMD`/`ENTRYPOINT`, shell wrappers, and service managers;
- Kubernetes `command`, `args`, `env`, Helm values, and rendered manifests;
- `JDK_JAVA_OPTIONS` or environment variables added by buildpacks/agents;
- Gradle/Maven test JVM args, IDE Run Configurations, and integration-test launchers;
- APM/Java agents, JNI/JNA/native codecs, drivers, machine-learning dependencies;
- custom JDK images built with `jlink`.

### 11.1. POSIX shell launcher example

```bash
#!/bin/sh
set -eu

# JAR on classpath; use ALL-UNNAMED only if genuinely needed.
exec java \
  --enable-native-access=ALL-UNNAMED \
  --illegal-native-access=deny \
  -jar service.jar
```

This example applies when the application relies on **classpath JNI/FFM**. If the library already has a named module, switch to `--enable-native-access=com.vendor.bridge` and the corresponding launcher. Do not pick `ALL-UNNAMED` merely because the CLI is shorter.

### 11.2. Kubernetes container config example

```yaml
# Container snippet, not a complete Deployment.
containers:
  - name: service
    image: registry.example.invalid/acme-service:jdk27
    command: ["java"]
    args:
      - "--enable-native-access=ALL-UNNAMED"
      - "--illegal-native-access=deny"
      - "-jar"
      - "/app/service.jar"
```

Paths and images are illustrative data only. If the app runs on the module path, **replace `ALL-UNNAMED` with the exact JNI/FFM module name**. Do not add this flag to every Java Pod in the cluster: permission is a choice for a **specific JVM application**.

### 11.3. PowerShell on Windows

```powershell
$jvmArgs = @(
  "--enable-native-access=ALL-UNNAMED",
  "--illegal-native-access=deny"
)
& java @jvmArgs -jar service.jar
exit $LASTEXITCODE
```

Use an argument array to avoid quoting bugs when paths contain spaces. On Windows, DLLs must also match the architecture, ABI, and library search path; the native access flag **does not fix missing DLL errors**.

## 12. Testing migration with deny, not masking warnings

### 12.1. Step-by-step workflow

```mermaid
flowchart TD
    A["Record actual JDK and launcher"] --> B["jnativescan: scan JARs + module path"]
    B --> C["Run with warn and inspect warned modules"]
    C --> D["Identify owner of restricted operation"]
    D --> E["Grant native access only to required modules"]
    E --> F["Run with --illegal-native-access=deny"]
    F --> G{"Integration tests PASS?"}
    G -->|"No"| H["Audit custom classloaders, JNI bindings, FFM / flags"]
    H --> D
    G -->|"Yes"| I["Canary + observe JFR/native loads"]
    I --> J["Maintain narrow config, test on every JDK upgrade"]
```

1. **Inventory:** record JDK vendor/build, OS/architecture, application JARs/modules, native artifacts, and third-party libraries.
2. **Static scan:** run `jnativescan` for the target release and save the list of modules/JARs with restricted calls.
3. **Runtime observation:** run representative workloads under `warn` in staging and collect warnings. One warning per module **does not cover all paths**; do not overlook lazy-loaded features.
4. **Identify boundaries:** does code calling `System.loadLibrary`/declaring `native`/calling restricted FFM belong to a named or unnamed module?
5. **Grant narrowly:** use `--enable-native-access=M1,M2` when stable module names exist; if code is classpath-only and cannot yet be modularized, use `ALL-UNNAMED` with compensating safeguards.
6. **Strict testing:** run the same flags with `--illegal-native-access=deny` in CI/integration, exercising real native flows and testing on target OS/CPU.
7. **Rollout:** monitor Java stderr, `IllegalCallerException`, `UnsatisfiedLinkError`, native crashes, memory corruption, and plugin/agent behavior.
8. **JDK upgrades:** re-run static scans and `deny` tests because restricted method lists, providers, and JVM policies can evolve.

### 12.2. Recommended test matrix

| Case | Expected outcome |
|---|---|
| Classpath FFM, disabled, default warn | Warning on first call in unnamed module, operation proceeds. |
| Classpath FFM, `deny` and disabled | `IllegalCallerException`. |
| Classpath FFM, `ALL-UNNAMED` + `deny` | Restricted operation permitted, no warning for missing native access. |
| Named FFM module, only `ALL-UNNAMED` granted | Named module **is not granted**; `deny` blocks it. |
| Named FFM module, exact name granted + `deny` | Succeeds on permission; ABI/library errors can still occur. |
| JNI bridge in named module, main in another module | Enable for the **bridge** where load/`native` declaration lives, not automatically the main module. |
| Mixed classpath + named modules | Grant only the module sets genuinely needing permission, avoiding omissions/mistakes. |
| Missing native library | May throw `UnsatisfiedLinkError` **even when native access is enabled**. |
| JAR as automatic module | Real module name verified and pinned across builds. |
| Custom classloader / lazy-loaded plugin | Exercise full lifecycle, not just startup. |
| `jnativescan` silent, yet runtime warns | Investigate dynamic loading/reflection/unscanned JARs. |
| Upgrading JDK 24 → 27 | Policy still defaults to warn currently; `deny` tests ensure no reliance on lenient mode. |

### 12.3. Audit without printing sensitive information

On hosts/containers, JVM arguments and environment variables may hold secrets or tokens. When logging `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS`, or `jcmd VM.command_line` output, **redact** before sharing. Verifying native-access flags does not require dumping entire environment variables or key material.

Do not add `--illegal-native-access=allow` to team-wide configs just to keep consoles free of warnings. That hides migration signals and can break systems when the JVM switches the default to `deny`.

## 13. Security and permission model: understanding the real boundaries

`--enable-native-access` is an **application-level risk-acceptance declaration** at the native interop boundary, not a full sandbox mechanism.

### 13.1. Principle of least privilege

| Principle | How to apply |
|---|---|
| **Grant only where needed** | Grant only the modules containing restricted method calls / JNI native declarations. |
| **Prefer named modules** | Move native libraries onto the module path if compatible, avoiding classpath-wide `ALL-UNNAMED`. |
| **Version-pin native binaries** | Align artifacts/ABIs to target OS/CPU/JDK; verify checksums and provenance. |
| **Avoid native calls for simple Java work** | Use standard Java APIs when sufficient; do not use JNI/FFM unnecessarily. |
| **Inspect provider/agent injection** | Know who loads native libraries and where flags are injected. |
| **Test under deny** | Detect missing permissions before they become the default in a future JVM. |
| **Keep OS barriers** | Enforce filesystem, service account, SELinux/AppArmor/seccomp/container policies as needed. |
| **Don't weaken unrelated controls** | Do not open all packages via `--add-opens` or disable other checks just to silence native warnings. |

### 13.2. No absolute safety guarantee

Even when `--enable-native-access=com.acme.nativebridge` grants permission to **the right module**, C/C++ code inside can still cause crashes, use-after-free bugs, or unauthorized memory access. The JVM cannot police all native behavior. Supply chain security, ABI reviews, memory-safety testing, and process/service isolation for untrusted components remain essential.

On JDK 24+, the **Security Manager has been permanently disabled** under JEP 486 and must not be relied upon as a substitute for sandboxing native code. Do not view "adding `--enable-native-access`" as granting an application-level user role: it solely allows a Java module to execute native operations marked restricted by the JVM.

## 14. Troubleshooting common errors

| Symptom | Likely cause | Resolution |
|---|---|---|
| `WARNING: ... Use --enable-native-access=...` | The module executing a restricted operation lacks a grant. | Read the **module name in the warning**, inspect JAR/owner, and grant accurately. |
| `IllegalCallerException` after enabling `deny` | A restricted call occurred in an ungranted module. | Run `jnativescan`, check `isNativeAccessEnabled()`, and verify launcher flags. |
| Granted `ALL-UNNAMED`, yet named module is still blocked | `ALL-UNNAMED` applies only to unnamed modules. | Grant using the actual named module name. |
| Granted `main` module, yet warnings persist | The restricted operation is in a bridge/library module. | Find the **caller of load** or **declarer of the `native` method**. |
| Automatic module name mismatch | Name inferred from JAR/manifest differs from expectation. | Run `jar --describe-module --file ...` and pin the module name. |
| `java.lang.UnsatisfiedLinkError` | Missing/mismatched SO/DLL/dylib, symbol, architecture, or native path. | Inspect native artifact/ABI/loader; permission flags alone are insufficient. |
| `NoSuchAlgorithmException` or library feature failure | API/provider missing or native feature unsupported in environment. | Check dependencies, providers, and runtime rather than granting blindly. |
| JDK 27 still warns when permission is missing | JDK 27 **defaults to warn**; not a bug. | Use `--enable-native-access` properly and test `deny` ahead of upgrades. |
| App fails only on a rare feature | Native library or generated bridge loads only when the feature runs. | Add integration tests/observability for that workflow. |
| `jnativescan` misses the library | Scanner inspects only provided JARs/module path; static analysis has limits. | Check actual JAR artifacts, multi-release targets, and dynamic runtime loading. |
| Added `--add-opens`, yet warning persists | Opening packages for reflection is unrelated to native privileges. | Use `--enable-native-access` for the appropriate module. |
| Manifest `Enable-Native-Access: M1` rejected | Manifest only permits `ALL-UNNAMED`. | Switch to Java launcher CLI/argument file for named module grants. |
| Warnings appear in CI, not on developer machines | JVM args, loaders, OS/native libs, or workloads differ. | Run the **exact same image and flags**, compare dependencies/artifacts. |
| App crashes despite enabling native access | Native ABI/memory management can still be buggy. | Analyze `hs_err` logs, core dumps, native diagnostics; do not treat permissions as safety verification. |
| Granted wrong module by typing a package name | Syntax requires module name, not package name. | Use `Module.getName()`, `jar --describe-module`, or `jnativescan`. |

## 15. JDK upgrade and PR review checklist

```text
[ ] Identify JDK vendor, release, OS/CPU, container image, and actual launcher.
[ ] Inventory JNI, FFM, JNA/JNR, native agents, and SO/DLL/dylib libraries.
[ ] Run jnativescan on JARs with the target runtime's --release.
[ ] Identify modules of System/Runtime.load and native method declarations.
[ ] Identify modules of FFM restricted methods (Linker/SymbolLookup/...).
[ ] Grant --enable-native-access only to modules needing permission.
[ ] Use ALL-UNNAMED only when classpath native operations are genuinely required.
[ ] If using automatic modules, verify names with jar --describe-module.
[ ] Do not substitute --add-opens, --enable-preview, or --illegal-native-access=allow.
[ ] Run unit/integration smoke tests with --illegal-native-access=deny.
[ ] Test lazy-load JNI/FFM paths, third-party plugins, and agents.
[ ] Verify library paths, ABI, and native artifacts on target OS/CPU.
[ ] Monitor JVM stderr warnings and JFR NativeLibraryLoad/Unload.
[ ] Redact secrets in JVM args, logs, and CI artifacts.
[ ] Canary and have rollback ready; maintain tests across JDK 24→25→26→27 upgrades.
```

### 15.1. Acceptance criteria

A PR fixing native access should satisfy:

1. **Module accuracy:** lists named modules/`ALL-UNNAMED` and the rationale for each grant.
2. **Evidence:** `jnativescan` results, warning logs, or source inventory identifying the corresponding call site/load/declaration.
3. **Fail-fast tests:** integration tests run with `--illegal-native-access=deny` on the target JVM, not just relying on default `warn`.
4. **No unjustified scope expansion:** if only one JNI library needs permission, do not enable it for all other modules.
5. **No masking unrelated failures:** `UnsatisfiedLinkError`, native crashes, and classloader issues are tested separately.
6. **Operational clarity:** command lines, arguments, manifests, images, and dev environments are consistent; flags are not hidden across multiple places.

## 16. Self-assessment exercises

**Exercise 1 — Named module:** `com.acme.service` calls `com.vendor.codec.NativeCodec.compress()`, while `com.vendor.codec` calls `System.loadLibrary`. Which module needs `--enable-native-access`? **Hint:** the module performing the load operation, not necessarily the `main` module.

**Exercise 2 — Classpath:** Both `jna.jar` and the app JAR are on the classpath. Run with `--enable-native-access=ALL-UNNAMED --illegal-native-access=deny`. Why is this option **broader** than granting a single named module?

**Exercise 3 — Permission investigation:** Run `NativeAccessProbe` three times: default, `deny`, and `ALL-UNNAMED + deny`. Record `Module.isNativeAccessEnabled()` and the behavior of restricted `Linker.downcallHandle`; explain why they differ.

**Exercise 4 — Automatic module:** Given a JAR without `module-info.java` placed on the module path, how do you find the exact module name? **Hint:** `jar --describe-module --file ...`; do not take the package or raw filename as the module name.

**Exercise 5 — JNI declaration:** Another module only **calls** a native method on `com.vendor.bridge`. Does the caller module need permission? **Hint:** not merely for calling it; inspect the module declaring `native` and the module calling `loadLibrary`.

**Exercise 6 — Manifest:** Why is `Enable-Native-Access: com.vendor.bridge` invalid in an executable JAR manifest? What is the alternative? **Hint:** the entry only accepts `ALL-UNNAMED`; grant module names via the launcher.

**Exercise 7 — Scanning:** Run `jnativescan --release 27 --class-path app.jar --print-native-access`. If it produces no output yet runtime prints warnings, which dynamic/plugin/native loading paths will you inspect?

**Exercise 8 — Deny gate:** Propose a CI pipeline for JDK 27 running with `--illegal-native-access=deny`, granting only the named bridge module, exercising JNI/FFM paths in integration tests, and archiving evidence.

**Exercise 9 — Incident:** An app added `--enable-native-access=ALL-UNNAMED` yet reports `UnsatisfiedLinkError`. Why won't adding more permissions fix it? Which OS/ABI/path details need verification?

**Exercise 10 — Native vs. reflective differences:** A library reflects on private fields while also using JNI. Why might it need **two** independent configuration mechanisms? Explain `--add-opens` vs. `--enable-native-access` and the risks of over-granting.

## 17. Conclusion for current JDKs

**JDK 24's JEP 472** puts **JNI** usage and **FFM restricted** operations under the same **per-module native permission** principle. For applications on the module path, pass **`--enable-native-access=com.acme.nativebridge`** or a comma-separated list of module names; for code running on the classpath, use **`--enable-native-access=ALL-UNNAMED`** when genuinely required, understanding its very broad scope.

**JDK 27 still warns by default** when ungranted, **not yet denying by default**. However, future defaults will be stricter; therefore, the sustainable workflow is running **`--illegal-native-access=deny` in CI/integration**, pinpointing the right modules with `jnativescan` and warning logs, granting least privilege, verifying `Module.isNativeAccessEnabled()`, and testing native artifacts/ABIs separately. Do not use `--illegal-native-access=allow` to hide issues, do not confuse native permissions with `--add-opens` or preview flags, and do not expose the entire classpath if the native library can be isolated as a named module.

Native access permissions do not prove a native library is safe: programs still need to manage lifetimes, memory safety, compatibility, and OS boundaries. The approach that remains appropriate on Java 24–27 is **explicit risk acceptance, narrowly scoped, verified on the target JVM, and backed by regression tests**.

## 18. Official sources

1. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — JNI changes in JDK 24, warn/deny, per-module grants, manifest, and `jnativescan`.
2. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM became a standard API in JDK 22.
3. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — JNI warnings and unified native access mechanism.
4. [Oracle JDK 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html) — list of restricted FFM APIs, named modules and `ALL-UNNAMED`, `warn/deny` policy.
5. [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `--enable-native-access`, `--illegal-native-access`, argument files, and `JDK_JAVA_OPTIONS`.
6. [Oracle JDK 27 — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — JNI/FFM restrictions, granularity, and migration.
7. [Oracle JDK 27 — The jnativescan Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html) — `--class-path`, `--module-path`, `--add-modules`, `--release`, `--print-native-access`.
8. [Oracle JDK 27 — Module.isNativeAccessEnabled()](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html#isNativeAccessEnabled()) — inspecting a module's permission status.
9. [Oracle JDK 27 — Linker](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html) — `downcallHandle`/`upcallStub` and dangerous boundaries.
10. [Oracle JDK 27 — Restricted Methods API notes](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/doc-files/RestrictedMethods.html) — distinguishing caller modules, runtime warnings, and restricted methods.
11. [Inside.java — Quality Outreach Heads-up: JDK 24 Prepares Restricted Native Access](https://inside.java/2024/12/09/quality-heads-up/) — roadmap from `warn` to `deny`, recommendation for strict testing.
12. [Oracle JDK 27 — ModuleLayer.Controller](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ModuleLayer.Controller.html) — permissions for dynamic module layers.
13. [Oracle JDK 27 — The JAR File Specification, JAR Manifest](https://docs.oracle.com/en/java/javase/27/docs/specs/jar/jar.html) — `Enable-Native-Access: ALL-UNNAMED` attribute for executable JARs.
14. [OpenJDK — JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — current Security Manager limitations when evaluating sandboxing.

> **Practice limitations:** JAR/module paths, module names, and Docker/Kubernetes snippets are examples; real execution requires approved artifacts, JDKs, OS/CPUs, and native libraries. The FFM example only creates a downcall handle to test permissions and **does not invoke native code**. This lesson belongs to the STEP 4 content-writing stage; technical verification and actual system integration testing are performed in a separate step.
