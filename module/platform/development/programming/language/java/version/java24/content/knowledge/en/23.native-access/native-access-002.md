# Native Access Warnings When Loading Libraries and Binding Native Methods

## 1. Why did Java 24 start warning on JNI usage?

Java can interact with C/C++ code or OS libraries via the **Java Native Interface (JNI)** and the **Foreign Function & Memory (FFM) API**. That capability is essential for certain workloads: drivers, image processing, hardware acceleration, system compatibility libraries, native mechanisms used indirectly by frameworks, or algorithms running outside the JVM.

However, native code operates outside Java's usual safety guarantees:

- An invalid pointer or out-of-bounds write can cause **the entire JVM to crash**, rather than just throwing a Java exception.
- When loaded, a native library can automatically execute OS initialization code or a library-defined `JNI_OnLoad` function.
- Linking a Java `native` method to an external library function can mismatch parameter types or calling conventions in ways the JVM cannot fully verify.
- Native code can use JNI to access internal JVM state in ways that compromise application integrity.

**JEP 472 — Prepare to Restrict the Use of JNI** was introduced in **JDK 24** to warn on the two highest-risk points: **loading native libraries** and **binding native methods**. JEP 472 also aligns JNI's warning mechanism with *restricted methods* in the FFM API.

The goal is **integrity by default**: application developers/deployers actively grant native access to the **modules that genuinely need it**, rather than allowing every library to call JVM-unmanaged code automatically.

**JEP 472 does not remove JNI, does not deprecate JNI, and does not prohibit all JNI in Java 24.** On current JDK 24–27 releases, ungranted native operations still **execute and print a warning by default**. When a future JDK release switches to blocking by default, applications without configured permissions will fail; **JDK 27 has not been confirmed to block by default**.

### Version status (checked 29/11/2026)

| Version | JNI/native access status | How to prepare |
| --- | --- | --- |
| **JDK 21** | **JEP 472** warning conditions are not yet applied; FFM was still in preview in some versions prior to JDK 22. | Do not use JDK 21 as a decisive test for JDK 24+ native access compatibility. |
| **JDK 22–23** | **FFM API finalized in JDK 22/JEP 454**, where restricted FFM operations already required native access. JNI did not yet have JEP 472's unified warning policy. | Identify whether the application uses JNI, FFM, or both. |
| **JDK 24** | **JEP 472**: warns when using ungranted JNI loading/linking operations; defaults to `--illegal-native-access=warn`. | Enable selectively via `--enable-native-access`; test `deny`. |
| **JDK 25 LTS, 26, 27** | The JEP 472 mechanism **continues to apply**; per the JDK 27 manpage, the default **is still `warn`**. | Maintain least-privilege grants; prepare for `deny` becoming the default in a future release. |

In the `JAVA_VERSION_JAVA24` module, this lesson focuses solely on **currently applicable** guidance: JEP 472's permission model, module path/classpath, the `jnativescan` tool, JFR, and testing with `--illegal-native-access=deny`. Do not apply directives once meant for Java 9's `--illegal-access` to address JNI warnings.

### Learning outcomes

After this lesson, you will be able to:

1. Distinguish between **loading a native library** and **linking/binding a native method**, and understand why the two operations can warn differently.
2. Identify which module needs permission when calling `System.loadLibrary`/`System.load` and which module needs permission when **declaring** a `native` method.
3. Explain `--enable-native-access` and the `--illegal-native-access=warn/deny/allow` modes on JDK 24–27.
4. Run a minimal JNI example, observe the warning on stderr, and resolve it **properly** by granting permission to the appropriate module.
5. Use `jnativescan`, JFR, and operational testing to detect dependencies that use native code.
6. Distinguish native access policy warnings from **`UnsatisfiedLinkError`**, symbol errors, missing DLL/SO/DYLIB files, or ABI mismatches.
7. Plan JDK upgrades and CI testing without relying on `allow` mode to mask warnings.

## 2. Two distinct events: loading a library and binding a native method

With JNI, an application typically goes through two steps:

```mermaid
flowchart TD
    A["Java application/module"] --> B["Call System.loadLibrary or System.load"]
    B --> C{"Does the module calling load have native access?"}
    C -->|"Yes"| D["JVM/OS loads library and may call JNI_OnLoad"]
    C -->|"Not yet, warn"| E["Print per-module warning, then continue loading"]
    C -->|"Not yet, deny"| F["IllegalCallerException"]
    E --> D
    D --> G["Java calls native method for the first time"]
    G --> H{"Does the module DECLARING the native method have native access?"}
    H -->|"Yes"| I["Bind method to function in native library"]
    H -->|"Not yet, warn"| J["Warn if module has not been warned yet"]
    H -->|"Not yet, deny"| K["IllegalCallerException"]
    J --> I
    I --> L["Execute native code"]
```

The two permission checkpoints **do not necessarily belong to the same module**.

### 2.1. Loading libraries via `System.loadLibrary`, `System.load`, and `Runtime`

From JDK 24 onward, the following operations are treated as restricted because they can run native code immediately upon loading:

- `System.loadLibrary(String libname)` — loads a library by **logical name**; the JVM searches for the appropriate OS file such as `libmathbridge.so`, `libmathbridge.dylib`, or `mathbridge.dll`.
- `System.load(String absolutePath)` — loads a library from an **absolute path** per Java's contract.
- `Runtime.getRuntime().loadLibrary(String)`.
- `Runtime.getRuntime().load(String)`.

Native access must be enabled for **the module containing the class calling the load methods**, since that is the *caller module* performing the restricted invocation—not the `java.base` module simply because `System` is defined in `java.base`.

A native library may contain initialization functions executed immediately during `load` and a `JNI_OnLoad` function invoked by the JVM when the library loads. Therefore, a warning **can appear before Java calls any `native` method**.

### 2.2. Binding a `native` method on first invocation

Consider a declared Java method, for example:

```java
package com.example.bridge;

public final class NativeCodec {
    public static native int compress(byte[] source);
}
```

Merely **declaring** a `native` method or compiling the class containing it **does not itself trigger a binding warning**. When this native method is **called for the first time**, the JVM looks it up and binds it to the function in the appropriate library; this *binding* step is considered restricted.

**The module needing permission is the module that declares the native method** — in the example, the module containing `com.example.bridge.NativeCodec`, **not simply whichever module calls `NativeCodec.compress`**.

This is especially important when an application module invokes JNI from a third-party library: the application may not declare any `native` methods itself, yet still needs to **grant native access to the library's module**.

### 2.3. A module typically warns only once

In the default `warn` mode, HotSpot emits **at most one warning per module lacking native access**:

- If module X's `System.loadLibrary` call already triggered a warning, binding a `native` method also inside module X usually **does not print a second warning**.
- If an ungranted module Y **declares** a `native` method and loading was done by module X, Y can emit a warning when Y's method is first bound.
- Native methods invoked thousands of times **do not produce thousands of warnings**; within the same module, the warning appears at the first restricted operation.
- Warnings are written to **standard error (stderr)**, not `System.out`.

**Seeing no warning is insufficient to conclude native code is unused.** The module might already have a grant, the restricted path might not have executed, the module might have warned earlier, or an `allow` configuration might be suppressing warnings. Therefore, additional scanning and `deny` testing must be used.

## 3. Reading warnings to find the right cause

### 3.1. Warning when loading

A sample JEP 472 message:

```text
WARNING: A restricted method in java.lang.System has been called
WARNING: java.lang.System::loadLibrary has been called by com.example.NativeLoader in an unnamed module
WARNING: Use --enable-native-access=ALL-UNNAMED to avoid a warning for callers in this module
WARNING: Restricted methods will be blocked in a future release unless native access is enabled
```

**This is an illustrative sample**, not a requirement to assert character-for-character output. Actual messages may show `System::load` instead of `System::loadLibrary`, different class/module names, JAR paths, or JDK-specific formatting.

How to read it:

1. **Restricted method**: the library-loading operation.
2. **Caller**: the class/module performing the operation.
3. **Suggested option**: enabling native access for that specific module.
4. **Future restriction**: a warning about the direction Java's policy is heading, not a claim that the operation is already blocked in JDK 27.

### 3.2. Warning when binding

If the library was loaded from an authorized module, but the method is declared in another ungranted module, a sample warning looks like:

```text
WARNING: A native method in com.example.bridge.NativeCodec has been bound
WARNING: NativeCodec::compress in module com.example.bridge has been called
WARNING: Use --enable-native-access=com.example.bridge to avoid a warning for native methods declared in com.example.bridge
WARNING: Native methods will be blocked in a future release unless native access is enabled
```

Note the differences:

- The message does not necessarily mention `System.loadLibrary`.
- The module name of interest is **the module declaring the native method**.
- The warning is generated on **first binding**, not on every method call.
- When using `--illegal-native-access=deny`, an ungranted binding step throws **`IllegalCallerException`** before the native method executes.

### 3.3. A native access warning is not a library failure exception

| Symptom | What does it mean? | How to handle |
| --- | --- | --- |
| `WARNING: ... restricted method ...` | Java detected ungranted native access; under `warn` it still proceeds. | Identify the exact module; grant selectively after auditing. |
| `WARNING: ... native method ... bound` | The JVM just bound for the first time a `native` method belonging to an ungranted module. | Grant permission to the **module declaring the method**. |
| `java.lang.IllegalCallerException` under `deny` | Blocked by the native access policy. | Check launcher flags, module, and restricted operation path. |
| `java.lang.UnsatisfiedLinkError: no ... in java.library.path` | OS library not found, missing, or could not be loaded. | Fix location, platform binary, `java.library.path`, dependencies. |
| `java.lang.UnsatisfiedLinkError` when calling a method | Matching symbol not found or wrong JNI naming/signature/ABI. | Use `javac -h`, check exported symbols and C signature. |
| Process crashes with a native error | Native code has undefined behavior, invalid memory access, or ABI mismatch. | Debug the C/C++ library, crash logs, sanitizers, and test outside the JVM. |

**Do not fix `UnsatisfiedLinkError` by enabling `--enable-native-access` if the error is actually caused by a missing library/symbol.** An application can simultaneously have a native access warning **and** an `UnsatisfiedLinkError`; handle them independently.

## 4. Three modes for handling unauthorized access on JDK 24–27

The JVM provides:

```text
--illegal-native-access=allow
--illegal-native-access=warn
--illegal-native-access=deny
```

| Mode | Ungranted native access operations | Purpose |
| --- | --- | --- |
| **`warn`** | **Allowed to run** and **prints at most one warning per module**. **Default on JDK 24–27**. | Discover JNI/FFM dependencies before the policy becomes strict. |
| **`deny`** | **Throws `IllegalCallerException`** at the restricted operation. | Test future compatibility and fail fast in CI/staging. |
| **`allow`** | Allowed to run **without warnings**, even if the module lacks a grant. | Useful only when temporarily accepting known risks; **not a sustainable fix**. |

Once a module is granted permission via `--enable-native-access`, native access operations are allowed for that module **regardless of whether the global mode is `warn` or `deny`**. This is the desired configuration: **deny for most modules, allow only reviewed modules**.

**Through JDK 27, the default remains `warn`.** According to Oracle documentation, **`deny` will become the default in an unspecified future JDK release**; `--illegal-native-access` and its transitional modes may eventually be removed. Do not announce a specific GA milestone without an official source.

### 4.1. Testing future compatibility

```bash
# Detect ungranted native access without changing binaries.
java --illegal-native-access=deny -jar app.jar

# Grant verified JNI module while still blocking other modules.
java --illegal-native-access=deny \
     --enable-native-access=com.example.nativebridge \
     --module-path libs:mods \
     --module com.example.app/com.example.app.Main
```

The module path example above uses Linux/macOS `:` syntax; on Windows, module paths use `;`. These are **illustrative commands assuming corresponding application modules**, not complete code examples. Replace module names, main class, and paths with those of your real project.

**Do not switch all of production to `deny` without running integration tests exercising every required JNI/FFM path.** To test, enable `deny` in staging/CI and grant only inventoried permissions; use canaries when rolling out.

## 5. Granting permission to the right module: `--enable-native-access`

There are two common patterns.

### 5.1. Classpath applications: `ALL-UNNAMED`

If code is on the **classpath**, it belongs to the **unnamed module** of its class loader. The command:

```bash
java --enable-native-access=ALL-UNNAMED -cp app.jar com.example.Main
```

enables native access for **all unnamed modules**, including the application and libraries on the classpath. If a library is a **named module** on the module path, `ALL-UNNAMED` **does not** automatically grant permission to that named module.

This is pragmatic when an application does not yet use JPMS, but it has **broad scope**. Granting permission for one unvetted dependency on the classpath also grants permission to all other classpath code. When strict integrity is required, isolate native code into a **named module** for finer-grained authorization.

### 5.2. Module path applications: choosing module names

```bash
java --enable-native-access=com.example.nativebridge \
     --module-path mods \
     --module com.example.app/com.example.app.Main
```

This command grants native access to **module `com.example.nativebridge`**. Code in other modules does not automatically receive permission.

If **module A loads the library** with `System.loadLibrary` and **module B declares the native method**, **both A and B may need permission**:

```bash
java --illegal-native-access=deny \
     --enable-native-access=com.example.loader,com.example.nativebridge \
     --module-path mods \
     --module com.example.app/com.example.app.Main
```

Do not use a **package** name like `com.example.nativebridge.impl` if it is only a package and not a module name. For automatic modules, the name is derived by the JVM from the JAR; verify the real name with `jar --describe-module --file library.jar` or JDK tooling before configuring.

### 5.3. Which module needs permission in real-world scenarios?

| Scenario | Module needing permission |
| --- | --- |
| `app.Main` on classpath calls `System.loadLibrary` | **`ALL-UNNAMED`**. |
| Module `com.vendor.codec` calls `System.loadLibrary` | **`com.vendor.codec`**. |
| Module `com.vendor.codec` declares `public native int decode(...)` | **`com.vendor.codec`**, even if the caller is in another module. |
| Module `com.example.loader` loads the library; `com.vendor.codec` declares the method | **Both modules** if both load and binding are restricted operations. |
| App only calls regular Java methods of a library that internally uses JNI | Usually **the library's module**, not the caller module merely for calling its Java API. |
| Code uses FFM `SymbolLookup.libraryLookup`/`Linker.downcallHandle` | **The module calling the restricted FFM method**. |
| Pure Java library using neither JNI nor restricted FFM methods | **Does not need** native access merely for running on JDK 24+. |

**Granting permission is a decision for the application developer/deployer**, not something a library author forces all consuming applications to grant automatically. Library maintainers should **document the module name and native access requirements** in integration docs.

### 5.4. Other Java-supported ways to grant permission

| Mechanism | Example | When suitable |
| --- | --- | --- |
| Launcher | `--enable-native-access=M1,M2` | Transparent, preferred in deployment configs. |
| `JDK_JAVA_OPTIONS` | `JDK_JAVA_OPTIONS='--enable-native-access=M1'` | Runtime launcher controlled via environment variables; watch inheritance into child JVMs. |
| Java argument file | `java @jvm-options app.Main` | Scripts/CI wanting version-controlled sets of JVM options. |
| Executable JAR manifest | `Enable-Native-Access: ALL-UNNAMED` | Packaging classpath apps run via `java -jar`; **only `ALL-UNNAMED` is supported** for this manifest entry. |
| `jlink` runtime image | `--add-options` plugin | Embedding controlled JVM flags into the image. |
| Dynamic module layer | `ModuleLayer.Controller.enableNativeAccess(module)` | Advanced cases creating modules dynamically; **this method itself is restricted** and permission-checked. |

Check permission status in code with:

```java
Module module = NativeBridge.class.getModule();
System.out.println("Module: " + module.getName());
System.out.println("Native access enabled: "
        + module.isNativeAccessEnabled());
```

This is an integration snippet assuming `NativeBridge` is a class in the module to inspect. For classpath code, `module.getName()` may return `null` (unnamed module). **Do not use introspection to bypass restrictions**; this status is strictly for diagnostics and testing.

## 6. Hands-on example: Java JNI loading `libnativeadder` and binding a `native` method

The following minimal example lets you observe the warning from the **load operation** and verify the result of the **native method**. Practice requires **JDK 24–27** and a **C compiler** in a Linux environment; **this lesson only stores Markdown content** and does not create demo files in the project workspace.

### 6.1. `NativeAdder.java`

```java
public final class NativeAdder {
    static {
        // nativeadder is the LOGICAL name; the JVM maps it to libnativeadder.so,
        // libnativeadder.dylib, or nativeadder.dll depending on the OS.
        System.loadLibrary("nativeadder");
    }

    private NativeAdder() {}

    public static native int add(int a, int b);

    public static void main(String[] args) {
        System.out.println("Module: " + NativeAdder.class.getModule());
        System.out.println("Native allowed: "
                + NativeAdder.class.getModule().isNativeAccessEnabled());
        System.out.println("Native sum: " + add(7, 5));
    }
}
```

Why are there two sensitive points?

- The `static` initializer calls `System.loadLibrary("nativeadder")` when the class is initialized. This is a **restricted library load**.
- `public static native int add(int,int)` declares a method that the JVM **binds to a C function** when `add(7, 5)` is first called.
- Both belong to the **unnamed module** when compiled/run via the classpath. Because warnings occur **at most once per module**, the example typically prints **one WARNING block at load time** — not two separate blocks.

### 6.2. Generate the JNI header

Using the chosen JDK:

```bash
java -version
javac -version
javac -h . NativeAdder.java
```

`javac -h .` generates `NativeAdder.h` with the **exact JNI signature** for the `add` method. Use this header instead of guessing symbol names or JNI types.

### 6.3. `NativeAdder.c`

```c
#include <jni.h>
#include "NativeAdder.h"

JNIEXPORT jint JNICALL Java_NativeAdder_add(
        JNIEnv *env, jclass cls, jint a, jint b) {
    (void) env;
    (void) cls;
    return a + b;
}
```

This is the C function matching `public static native int add(int,int)`. The second parameter is `jclass` because the method is **static**; for instance methods it is typically `jobject`. `JNIEXPORT`/`JNICALL` handle platform-appropriate symbol export and calling conventions.

### 6.4. Build the shared library on Linux

```bash
# JAVA_HOME must point to an actual JDK.
echo "$JAVA_HOME"
cc -O2 -fPIC -shared \
   -I "$JAVA_HOME/include" \
   -I "$JAVA_HOME/include/linux" \
   -o libnativeadder.so NativeAdder.c
```

The `cc` command above is only for **Linux x64/AArch64 matching the compiler/JDK**; on macOS use `.dylib` conventions/`darwin` include platform, and on Windows use a DLL and appropriate compiler toolchain. Do not copy Linux `-fPIC`/`-shared` flags verbatim to MSVC.

**Caution:** A 64-bit JVM requires a native library built for the matching architecture/ABI and satisfying runtime dependencies. `-Djava.library.path` helps locate the library, but does not substitute for granting native access.

### 6.5. Run on JDK 24–27 in default `warn` mode

```bash
java -Djava.library.path=. NativeAdder
```

Sample output:

```text
WARNING: A restricted method in java.lang.System has been called
WARNING: ... System.loadLibrary ... NativeAdder ... ALL-UNNAMED ...
WARNING: ... --enable-native-access=ALL-UNNAMED ...
Module: unnamed module ...
Native allowed: false
Native sum: 12
```

**Lines with `...` are illustrative summaries**, not verbatim JVM output. Warnings are written to **stderr** and may appear interleaved with `stdout`. Key values to verify: **native access for the module is disabled**, yet the program still prints `Native sum: 12` in `warn` mode.

Seeing two warnings is not expected: the `System.loadLibrary` call already used the unnamed module's "warning quota," so binding `add` does not print an extra one.

### 6.6. Re-run with `ALL-UNNAMED` granted

```bash
java --enable-native-access=ALL-UNNAMED \
     -Djava.library.path=. \
     NativeAdder
```

Expected business output:

```text
Module: unnamed module ...
Native allowed: true
Native sum: 12
```

When properly granted, **there is no native access warning for this module**; other errors like a missing `.so` file could still arise. `-Djava.library.path=.` and `--enable-native-access=ALL-UNNAMED` solve **two separate problems**: finding the binary file and granting permission for restricted operations.

### 6.7. Run `deny` to verify fail-fast behavior

```bash
# EXPECTED FAILURE: module lacks permission.
java --illegal-native-access=deny \
     -Djava.library.path=. \
     NativeAdder

# SUCCESS: necessary permission granted.
java --illegal-native-access=deny \
     --enable-native-access=ALL-UNNAMED \
     -Djava.library.path=. \
     NativeAdder
```

In the first command, `System.loadLibrary` is blocked with `IllegalCallerException`. Because the call is inside a **static initializer**, the displayed error may include class initialization context; do not treat the exact stack trace shape as a contract across all builds.

The second command still prints `Native sum: 12`. This test demonstrates the condition of **being permitted to execute JNI**; it **does not prove that the native code is completely safe or bug-free**.

**Important:** If a library is missing or misbuilt, both `warn` and a granted `deny` run can fail with `UnsatisfiedLinkError`. Distinguish **access policy failure** from **native linkage failure**.

## 7. Real-world scenario: loader and method declarer in two different modules

Consider a layered system:

```text
com.example.bootstrap
    └─ NativeLoader.load()  → System.loadLibrary("codec")

com.vendor.codec
    └─ NativeCodec.decode(...)  → public native ...

com.example.application
    └─ Calls Java API of com.vendor.codec
```

When `com.example.bootstrap` performs `load`, it needs **its own native access**. When `com.vendor.codec` declares a `native` method and that method is bound for the first time, **`com.vendor.codec` also needs native access**, even when the calling code comes from `com.example.application`.

Explicit configuration:

```bash
java --illegal-native-access=deny \
     --enable-native-access=com.example.bootstrap,com.vendor.codec \
     --module-path mods \
     --module com.example.application/com.example.application.Main
```

If you only grant `com.example.bootstrap`, the **load** operation may succeed, but binding `com.vendor.codec.NativeCodec.decode` will be blocked. If you only grant `com.vendor.codec`, binding is permitted, but the loader can be blocked right at `System.loadLibrary`.

Not all libraries are structured like this. Many JNI libraries both load and declare native methods in **the same module**, in which case only that module needs permission. Other Java libraries may use **FFM** or invoke JNI through a utility module; verify the actual call path rather than guessing from application package names.

### 7.1. Why doesn't a caller in another module automatically need permission?

Suppose:

```java
// Illustrative snippet on the application side; method is already defined in the library.
int output = NativeCodec.decode(data);
```

This is a regular Java call to `NativeCodec.decode`; when the runtime performs **binding of the native method**, the module declaring `NativeCodec` is where the native access requirement arises. The caller module itself does not need permission merely because it calls that method.

**Unlike restricted `System.loadLibrary`:** if the caller module itself invokes `System.loadLibrary`, it is performing a restricted operation, so its module needs permission.

## 8. FFM API shares the policy, but not every FFM call is restricted

The **FFM API** was standardized in **JDK 22 (JEP 454)** and is the **preferred integration approach** when it can replace JNI, as it offers memory segments, arena/lifetime management, and function descriptors in Java. Still, dangerous FFM operations also require native access:

| FFM operation | Why is it restricted? |
| --- | --- |
| `SymbolLookup.libraryLookup(...)` | Loading a library can trigger native code immediately. |
| `Linker.downcallHandle(...)` | Creates a link to a native function; a mismatched signature can cause crashes/memory corruption. |
| `Linker.upcallStub(...)` | Creates a stub for native code to call back into Java via a function descriptor. |
| `MemorySegment.reinterpret(...)` | Can alter size/lifetime assumptions of an external memory region. |
| `AddressLayout.withTargetLayout(...)` | Can lead to dereferencing invalid native memory. |
| `ModuleLayer.Controller.enableNativeAccess(...)` | Propagates native access permissions, so it must itself be controlled. |

**Not every operation with `MemorySegment` is restricted**: memory-safe operations within a segment's bounds have their own contracts. Consult the **Javadoc on the target JDK** for each method marked restricted.

Illustrative FFM integration snippet (not a standalone file):

```java
import java.lang.foreign.Arena;
import java.lang.foreign.SymbolLookup;

try (Arena arena = Arena.ofConfined()) {
    SymbolLookup lookup = SymbolLookup.libraryLookup("mathbridge", arena);
    // Continue looking up symbols, creating Linker.downcallHandle with the right signature.
}
```

`SymbolLookup.libraryLookup` is a restricted method. If called from an ungranted module, it emits a warning in JDK 24–27 `warn` mode or throws `IllegalCallerException` under `deny`. Grant the corresponding module using the **same `--enable-native-access`** as JNI.

**FFM does not make every native function safe** and **cannot always replace every JNI workflow**, especially when native code needs deep interaction with Java objects. The long-term goal is to limit risk and reduce reliance on dangerous parts of JNI, **not to remove JNI from Java**.

## 9. Tracing native access sources with `jnativescan` and JFR

Runtime warnings only report **executed paths**. In a large application, JNI may be hidden in drivers, native transports, compression, database clients, image processing, cryptography, or OS-conditional libraries.

### 9.1. `jnativescan`: scanning bytecode before running

Starting in JDK 24, the **`jnativescan`** tool inspects the classpath/module path for:

- Calls to **restricted methods**.
- **`native` method** declarations that could potentially be bound.
- Modules that may require `--enable-native-access`.

Example with a classpath JAR:

```bash
jnativescan --class-path app.jar
```

Print the list of modules expected to need permission:

```bash
jnativescan --class-path app.jar --print-native-access
```

When an application has multiple classpath dependencies, provide a **realistic classpath** (path separator syntax differs by OS); do not scan only `app.jar` if JNI dependencies reside in separate JARs.

For named modules:

```bash
jnativescan --module-path mods \
           --add-modules com.example.application
```

Before auto-generating flags from results, verify output in the specific JDK toolchain:

```bash
jnativescan --help
jnativescan --version
```

**Limitations:** `jnativescan` is a **static scanner**. It does not guarantee detection of all dynamic reflective calls, native libraries loaded by C code, late-loaded plugins, or classes omitted from scanner inputs. It may also report bytecode branches that **never run in your workload**. Therefore, combine it with **runtime logs, integration tests, and `deny` testing**.

### 9.2. Java Flight Recorder (JFR)

JFR provides events related to native libraries:

- `jdk.NativeLibraryLoad`.
- `jdk.NativeLibraryUnload`.

Record an application run:

```bash
java -XX:StartFlightRecording=filename=native-access.jfr,dumponexit=true \
     -jar app.jar
```

Inspect events:

```bash
jfr print --events jdk.NativeLibraryLoad,jdk.NativeLibraryUnload \
    native-access.jfr
```

**Limitations:** these events observe **library load/unload**; they **do not replace checking the binding of every `native` method**, do not prove whether a module has permission, and do not guarantee every event is enabled in the current JFR configuration. You may need to adjust recording settings for realistic workloads.

### 9.3. Cross-checking three sources of evidence

| Tool | What does it see? | What does it miss? |
| --- | --- | --- |
| **`jnativescan`** | Bytecode with restricted calls/`native` declarations. | Reflection/dynamic native paths outside scan scope and whether they actually run. |
| **Runtime stderr warnings** | The first offending module triggered under `warn`. | Subsequent accesses in the same module or unexecuted paths. |
| **`--illegal-native-access=deny`** | Ungranted restricted paths executed during tests will fail. | Branches not exercised in tests. |
| **JFR native library events** | Native library loads/unloads during the recording window. | Binding of every native method, module permissions, and calls unrelated to library loading. |
| **`Module.isNativeAccessEnabled()`** | A module's permission **in that runtime**. | Buggy native code, available binary files, or full coverage. |

Practical takeaway: combine **full scanning + exercising all critical paths + `deny` smoke tests + reviewing dependencies and deployment flags**.

## 10. Manifest, JPMS, and granting limitations

### 10.1. Executable JAR manifest

For applications launched with `java -jar app.jar` where native libraries are on the classpath, the manifest can include:

```text
Manifest-Version: 1.0
Main-Class: com.example.Main
Enable-Native-Access: ALL-UNNAMED
```

When running:

```bash
java -jar app.jar
```

Only `ALL-UNNAMED` is supported in the **`Enable-Native-Access` manifest attribute**. Do not put `Enable-Native-Access: com.example.nativebridge` in the manifest expecting to grant a named module; for named modules, use the launcher's `--enable-native-access=M1,M2` or an appropriate runtime mechanism.

**Operational recommendation:** Prefer storing grant decisions in deployment manifests/start scripts so security reviewers can see them explicitly. Placing the permission in the JAR manifest can make sense when the application truly runs only via `java -jar`; still test the actual launcher and dependencies.

### 10.2. Automatic modules as a transitional step

A third-party JAR without `module-info.class` can be placed on the **module path** to become an *automatic module*. The application can then grant permission by the automatic module's **module name** instead of all of `ALL-UNNAMED`.

Points to verify:

1. Actual module name: use `jar --describe-module --file some-lib.jar`.
2. Ensure the application resolves that module (include it in the root module graph if needed), rather than just copying the file into a directory.
3. Package exports/dependencies and compatibility when running on the module path.
4. `--enable-native-access=automatic.module.name` is passed to the launcher.
5. CI, IDEs, test runners, and runtime images use the exact same configuration.
6. When upgrading a library/JAR filename, the **module name can change** if it is an automatic module; use vendor-provided `Automatic-Module-Name`/JPMS metadata when available.

Moving a JAR onto the module path **does not automatically grant native access**. It only lets you scope the grant more narrowly by module name.

### 10.3. Do not confuse other Java flags

| Flag | Purpose | Does it replace native access permission? |
| --- | --- | --- |
| `--enable-native-access=...` | Grants permission for restricted JNI/FFM operations per module. | **Yes**, this is JEP 472's exact mechanism. |
| `--illegal-native-access=warn/deny/allow` | Controls the response to **ungranted** operations. | **Does not grant permission itself**; `allow` only suppresses blocking/warnings globally. |
| `--enable-preview` | Enables preview language/API features of that JDK. | **No**. Final JNI/FFM does not need preview merely for native access. |
| `--add-opens` | Opens packages for JPMS deep reflection. | **No**. |
| `--add-exports` | Opens access to public API types in specially exported packages. | **No**. |
| `-Djava.library.path=...` | Locates dynamic libraries during `loadLibrary`. | **No**. |
| Legacy `-Djdk.module.illegalAccess=...` or `--illegal-access` | Belonged to reflection/compatibility mechanisms changed in older JDKs. | **Unrelated**; do not use as a JNI workaround. |
| `--enable-native-access=ALL-UNNAMED` | Grants native permission to all unnamed modules. | **Yes, though broad**; replace with named modules when possible. |

The native access policy is an **opt-in for JVM integrity**, not an **OS security sandbox**. A malicious or buggy native library can still corrupt the heap or crash the process once granted. Continue managing library provenance, signatures/supply chain, OS permissions, architecture, and patches.

## 11. Integrating into builds, tests, CI/CD, and containers

### 11.1. Running with the right launcher flags

A classpath example for integration tests:

```bash
java --illegal-native-access=deny \
     --enable-native-access=ALL-UNNAMED \
     -Djava.library.path=./native \
     -cp "app.jar:lib/*" \
     com.example.Main
```

On Windows, the classpath separator is `;` instead of `:`; `java.library.path` and DLL binaries must match the platform.

A named module example:

```bash
java --illegal-native-access=deny \
     --enable-native-access=com.vendor.nativeengine \
     --module-path mods \
     --module com.example.app/com.example.app.Main
```

The commands above are **templates where real names/paths must be substituted**, not an existing demo project. In Maven/Gradle test runners, pass JVM args to the **process running the tests**, not just `javac` or the build daemon. Native tests also need the right library binary/ABI and distribution directory.

### 11.2. Minimum test matrix

| Scenario | Expected outcome |
| --- | --- |
| JDK 24–27, `warn`, ungranted, JNI path runs | Warning on stderr (at most one/module), native functionality succeeds if library is valid. |
| `deny`, ungranted, has `System.loadLibrary` | Restricted load fails with `IllegalCallerException`. |
| `deny`, granted to right load/bind modules | No native access policy errors and business result is correct. |
| `deny`, granted to loader module but omitted native-declaring module | Load succeeds, but first binding in the ungranted module is blocked. |
| `deny`, granted to method-declaring module but omitted loader module | Load operation in the ungranted module is blocked. |
| Cannot find `.so/.dll/.dylib` binary | `UnsatisfiedLinkError` even with native access granted. |
| Wrong JNI exported symbol/ABI | Linking/invocation fails or crashes; cannot be fixed with native permissions. |
| Only compile tests run, native paths never exercised | May produce **no warnings**, does not prove compatibility. |
| App changes dependency/agent/JDK | Re-run `jnativescan` and run `deny` regression tests. |
| Container image changes architecture | Use matching binary/version and verify JVM startup/native library load. |

### 11.3. An actionable upgrade pipeline

1. **Inventory:** list native dependencies and Java/JNI entrypoints via `jnativescan`, source scans, and dependency metadata.
2. **Baseline:** run JDK 24–27 under `warn`, collecting stderr and JFR across test workloads with sufficient coverage.
3. **Attribution:** identify the module actually performing the load and the module declaring the `native` method; verify module names when using JPMS/automatic modules.
4. **Restrict:** prefer the module path and grant `--enable-native-access` to minimal modules; avoid `ALL-UNNAMED` if narrower scoping is possible.
5. **Fail-fast:** enable `--illegal-native-access=deny` in CI/staging and exercise every critical JNI/FFM feature.
6. **Validate OS/ABI:** test on Linux, macOS, Windows, or whichever architectures/containers the product supports; verify library paths, native dependency chains, symbols, and crash handling.
7. **Release:** put flags into version-controlled deployment configs; document why each module is granted permission.
8. **Monitor:** watch for native library load errors, `IllegalCallerException`, `UnsatisfiedLinkError`, crashes, and dependency changes.
9. **Migrate if appropriate:** update JNI wrappers or consider the FFM API for use cases easily expressed with function descriptors/`MemorySegment`, while still granting native access for restricted calls.
10. **Retest on JDK upgrades:** do not assume `warn` will remain the default forever or that a library stays compatible long-term without running `deny`.

**Note:** `--illegal-native-access=allow` does not make an application compatible with future integrity-by-default policies. It only **hides warnings today**, reducing visibility into dependencies before they break.

## 12. Error analysis and practical checklist

### 12.1. Common pitfalls

| Pitfall | Consequence | Proper fix |
| --- | --- | --- |
| "JDK 24 banned JNI." | Misdiagnosing warnings, wasted effort replacing JNI unnecessarily. | JEP 472 **warns and prepares for restrictions**, it does not remove JNI. |
| "JDK 27 defaults to `deny`." | Acting on the wrong actual policy. | JDK 27 **is still `warn`**, `deny` is planned as the default for a future release. |
| "`System.loadLibrary` warning means the library is missing." | Confusing policy with `UnsatisfiedLinkError`. | Separate **permission** errors from **path/ABI** errors. |
| "Declaring `native` warns at compile time." | Tests never trigger JNI yet are assumed tested. | Binding warnings occur when the **method is first called**. |
| "A module with 10 JNI methods gives 10 warnings." | Miscounting native operations. | At most **one warning per module** under `warn`. |
| "Only grant the external module calling the method." | Binding the native method is still blocked. | Grant the **module declaring** the method; also add the loader module if different. |
| "`ALL-UNNAMED` also grants named modules." | Named JNI library still gets warnings/errors. | Use `--enable-native-access=module.name`. |
| "`--enable-preview` or `--add-opens` fixes native warnings." | Does not alter permission conditions. | Use `--enable-native-access`. |
| "Putting a JAR on the module path automatically permits native access." | Runtime still blocks under `deny`. | Resolve the module and grant native access to its exact name. |
| "`--illegal-native-access=allow` is a permanent safe fix." | Hides violations, increases JDK upgrade risk. | Grant selectively and run `deny` in CI. |
| "FFM does not require native access." | Restricted FFM calls still warn/throw. | Grant the module performing restricted FFM methods. |
| "A JDK warning means native code is unsafe, and no warning means it is safe." | False inference about C/C++ correctness. | Warnings reflect **permission policy**, not memory/ABI safety. |
| "`jnativescan` detects every dynamic native call." | Misses libraries loaded via reflection/native code. | Combine static scans, runtime workloads, JFR, and `deny`. |
| "Testing on one OS is enough." | Misses platform-specific DLL/SO/DYLIB or ABI issues. | Test on every deployment OS/architecture/toolchain. |

### 12.2. Exercises

1. Using `NativeAdder.java` and `NativeAdder.c`, run on JDK 24–27 in `warn` mode; capture the warning on `System.loadLibrary` and the `Native sum: 12` result.
2. Re-run with `--enable-native-access=ALL-UNNAMED`; verify `Module.isNativeAccessEnabled()` returns `true` and the native call remains correct.
3. Run `--illegal-native-access=deny` without granting permission; explain why it is blocked **right at load time**, without waiting to bind the method.
4. Put the loader and the class declaring the native method into **two named modules** in a test project; run `deny` and grant only the loader, only the bridge, and then both. Record which step fails in each case.
5. Change the library name in `System.loadLibrary` to a nonexistent name. Distinguish `UnsatisfiedLinkError` from a native access warning.
6. Use `jnativescan --class-path app.jar --print-native-access` to see which modules may need permission, and compare against runtime stderr.
7. Enable JFR events `jdk.NativeLibraryLoad`/`jdk.NativeLibraryUnload` on an app with a native dependency. Why do they not prove all bindings succeeded?
8. Move a JNI JAR from the classpath to the module path as an automatic module, check its module name, and narrow the grant instead of using `ALL-UNNAMED`.
9. Compare `System.loadLibrary` with FFM `SymbolLookup.libraryLookup`: their APIs differ, so why are both restricted?
10. Draft a release checklist for an app using JNI indirectly through a database driver: dependency inventory, module permissions, binary ABI, CI `deny` gates, and handling provider updates.

### 12.3. Pre-deployment checklist

- [ ] Know the **actual JDK version**; JDK 24–27 default to `warn`, do not infer from future plans.
- [ ] Record the module **performing the load** and the module **declaring the native method**.
- [ ] Do not rely on repeated warnings; each module emits at most one warning.
- [ ] Use `jnativescan` and runtime tests instead of only grepping source code.
- [ ] Use **`--enable-native-access=M1,M2`** for named modules; use `ALL-UNNAMED` when genuinely deploying on the classpath.
- [ ] Do not confuse `-Djava.library.path`, `--enable-preview`, or `--add-opens` with native permissions.
- [ ] Test `--illegal-native-access=deny` with the granted permissions in CI/staging.
- [ ] Verify native binaries and dependencies for the exact OS/CPU/ABI.
- [ ] Verify JFR/native library loads when needed and restrict access to logs/dumps.
- [ ] Perform audit/supply-chain review of native libraries before granting permission.
- [ ] Do not use `--illegal-native-access=allow` as a long-term strategy.
- [ ] Plan to retest when upgrading Java, dependencies, or changing the launcher.

## 13. Official sources and conclusion

- [OpenJDK JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): JDK 24, two restricted operations (load/link), per-module warnings, meaning of `--enable-native-access` and `--illegal-native-access`.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms JEP 472 and JNI/FFM warning changes since JDK 24.
- [Oracle JDK 24 — Migration Guide: Restrictions on Accessing Native Code](https://docs.oracle.com/en/java/javase/24/migrate/migrating-jdk-8-later-jdk-releases.html): applying the JNI/FFM policy in JDK 24.
- [Oracle JDK 27 — Migration Guide: Restrictions on and Warnings from Accessing Native Code](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): `warn/deny/allow` behavior and upgrade workflow still applicable in newer JDKs.
- [Oracle JDK 27 — `java` Launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--enable-native-access`, `--illegal-native-access`, module launcher/manifest/native permissions.
- [Oracle JDK 27 — Restricted Methods (FFM)](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): restricted FFM methods, per-module grants, `ModuleLayer.Controller.enableNativeAccess`.
- [Oracle JDK 27 — JNI Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/index.html): native method contracts, loading/binding, `JNI_OnLoad`, and the JNI interface.
- [Oracle JDK 27 — `System.loadLibrary` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#loadLibrary(java.lang.String)): native library loading requirements and restricted conditions.
- [Oracle JDK 27 — `Module.isNativeAccessEnabled()`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html#isNativeAccessEnabled()): diagnosing per-module native access permission.
- [Oracle JDK 27 — `jnativescan`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html): scanning bytecode for restricted calls, native methods, `--print-native-access`, and module/class path usage.
- [Oracle JDK 27 — `jfr`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html): viewing `jdk.NativeLibraryLoad`/`jdk.NativeLibraryUnload` in Flight Recordings.
- [OpenJDK JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM API finalized in JDK 22, aimed at reducing risk when calling native code.

**Key takeaway:** Starting with **JDK 24/JEP 472**, when Java **loads a native library** via `System.load`, `System.loadLibrary`, `Runtime.load`, or `Runtime.loadLibrary`, or when the JVM **binds a `native` method on first call**, the JVM checks native access permission for the **module performing the load** or the **module declaring the method**. On **JDK 24–27**, the default is **`--illegal-native-access=warn`**, so operations proceed, but an ungranted module may **warn once on stderr**. Do not mask warnings with `allow`; verify with `jnativescan`/tests, then grant **`--enable-native-access=M1,M2`** or `ALL-UNNAMED` when necessary. Test **`--illegal-native-access=deny`** now to prepare for default blocking in the future, while separately resolving path/ABI errors such as `UnsatisfiedLinkError`.
