# JEP 472: Prepare to Restrict the Use of JNI

## 1. Why did Java 24 start warning about native access?

**JNI (Java Native Interface)** is the standard mechanism allowing Java to call functions in native libraries (C/C++) and allowing native code to interact back with the JVM. JNI is very useful for drivers, codecs, databases, operating systems, computational libraries, and specialized devices. However, native code can access memory unsafely, break Java object invariants, cause resource leaks, or crash the entire JVM process.

**JEP 472 – Prepare to Restrict the Use of JNI**, implemented in **JDK 24**, places JNI and the **Foreign Function & Memory API (FFM)** under a unified **native access** policy: operations capable of compromising JVM integrity must be **explicitly approved** by the application.

**The most important point:** In Java 24, the default behavior for **ungranted native access** is to **emit a warning and still allow the operation to continue**, not to ban all JNI. JEP 472 prepares for a future JDK release when the default behavior will become **deny**. This change **does not deprecate JNI, does not remove JNI**, and does not try to control individual C/C++ instructions once control has passed to native code.

This is a topic in the **`JAVA_VERSION_JAVA24`** module: distinguish between **features already applied since Java 24** (warnings and native access configuration flags) and **future plans** (default denial). Similar to other Java 24 capabilities such as AOT, virtual thread improvements, or post-quantum cryptography, JVM configuration must be chosen based on the **actual version and risks**, without copying outdated instructions.

### Version status as of November 2026

| Version | Actual status | What to do |
| --- | --- | --- |
| **JDK 24** | **JEP 472 is implemented**; default is `--illegal-native-access=warn` | Identify modules using JNI/FFM; grant access with `--enable-native-access`. |
| **JDK 25–27** | The mechanism and flags remain supported; JDK 27 documentation still states **`warn` is the default** | Continue granting permissions explicitly and test with `deny`. |
| **Future JDK** | **Expected** to switch the default to `deny`; plans to remove `allow` later | Do not claim this has already happened in JDK 24–27; design ahead for `deny`. |

> **Operational note:** JDK 24 is an older non-LTS release. For systems needing long-term support, choose a supported JDK (for example JDK 25 LTS), while still applying the rule of **granting native access to the modules that need it, not broadly**.

## 2. Why are loading and linking native code risky?

A Java application may call:

```java
System.loadLibrary("mycodec");
```

This statement locates and loads a native library according to JVM/OS rules. If the library has OS-level initialization functions or `JNI_OnLoad`, native code can **execute immediately upon loading**, before any `native` method of the application is called.

Native C/C++ code runs outside Java's usual safety checks:

- Writing to an invalid address can **corrupt JVM memory**, leading to crashes or hard-to-reproduce bugs.
- Misusing JNI pointers, direct buffers, or off-heap memory can break memory safety.
- Native code can access/mutate Java state in ways the JVM cannot control like pure Java code.
- Certain critical JNI operations can affect GC behavior and application pause times.

**Granting native access does not make a library safe.** It only records that **the application owner accepts the risk of loading/linking native code**. The application must still use trusted libraries, verify signatures/provenance, file permissions, ABI architecture, error-handling methods, and test under realistic load.

### Both JNI and FFM require approval

FFM is a standard API since **Java 22 (JEP 454)** for calling functions and accessing memory outside the JVM without necessarily writing JNI glue code. Some FFM operations are still categorized as **restricted** because they carry the risk of corrupting the process:

| Mechanism | Example of sensitive operation | Reason |
| --- | --- | --- |
| **JNI** | `System.load(...)`, `System.loadLibrary(...)` | Can execute native code immediately during loading. |
| **JNI** | JVM **binds** a `native` method when it is first called | The JVM cannot guarantee the actual signature/behavior of the linked C/C++ function. |
| **FFM** | `SymbolLookup.libraryLookup(...)` | Loads a native library, which can also execute initialization code. |
| **FFM** | `Linker.downcallHandle(...)`, `Linker.upcallStub(...)` | An incorrect function descriptor or ABI can cause undefined behavior. |
| **FFM** | `MemorySegment.reinterpret(...)`, `AddressLayout.withTargetLayout(...)` | Can break size/lifetime assumptions of external memory regions. |
| **Reading/writing plain Java arrays** | Standard `byte[]`, `ByteBuffer` usage | **Not** automatically treated as native access simply because memory is used. |

JEP 472 aims to **unify the permission-granting mechanism** for both JNI and FFM. Do not assume that migrating from JNI to FFM bypasses the native access policy; FFM restricted methods still require the corresponding permission.

## 3. Two groups of JNI operations controlled since Java 24

### 3.1. Loading native libraries

The following methods are considered **restricted**:

```java
System.load("/absolute/path/to/library.so");
System.loadLibrary("mylib");
Runtime.getRuntime().load("/absolute/path/to/library.so");
Runtime.getRuntime().loadLibrary("mylib");
```

These are only **syntax examples**, not paths or libraries that exist on your machine. Do not run `System.load` with a dummy path; `load` requires an **absolute path**, whereas `loadLibrary` takes a **logical library name** without prefixes, extensions, or directory paths.

**Permission is checked against the module containing the Java code executing the restricted method call.** If the `System.loadLibrary` call is in module `com.acme.nativebridge`, grant permission **to that module**, even if the call is triggered indirectly from a class in module `com.acme.app`.

### 3.2. Linking a `native` method

```java
package com.acme.nativebridge;

public final class NativeMath {
    public static native int add(int a, int b);
}
```

**Merely declaring** a `native` method in source or loading the class **is not when the warning occurs**. The JVM performs *binding* when the method is **first called** and links it to the corresponding function in the native library; this step itself is what is controlled.

Permission corresponds to **the module declaring the native method** (`com.acme.nativebridge` in the example), **not necessarily** the module calling the method (`com.acme.app`). Therefore, there can be two points requiring approval:

1. The module executing `System.loadLibrary` to load the library.
2. The module **declaring** the `native` methods bound by the JVM.

If they are in **the same module**, a single `--enable-native-access=com.acme.nativebridge` grant usually covers both. If they are in **two different modules**, permission must be granted to both **if both actually perform restricted operations**.

**Important limitation:** Once a `native` method has been bound, subsequent calls do not necessarily generate new warnings. Do not infer that "seeing no warning" means no JNI is used — the module may already have permission granted, or the warning may have appeared earlier.

## 4. Two core JVM options

### 4.1. `--enable-native-access=...`: explicit permission

This is the **recommended long-term mechanism**:

```bash
# Grant permission to all code on the classpath (unnamed modules):
java --enable-native-access=ALL-UNNAMED \
     -cp app.jar com.acme.Main

# Grant to specific named modules on the module path:
java --enable-native-access=com.acme.nativebridge,com.acme.codec \
     --module-path mods \
     --module com.acme.app/com.acme.Main
```

In the second command, the module/JAR/main class names are **illustrative** only; to run it, corresponding application modules are required. A module name is **not a package name**. A module can contain multiple packages, and the permission applies to the **entire module**.

| Grant approach | Scope | When to use |
| --- | --- | --- |
| `--enable-native-access=ALL-UNNAMED` | All unnamed modules, typically code on the **classpath** | Non-modularized applications; broad transitional solution. |
| `--enable-native-access=com.acme.nativebridge` | **One named module** | Preferred when the exact JNI/FFM component is known. |
| `--enable-native-access=m1,m2` | Comma-separated list of named modules | When different modules perform restricted operations. |
| **No grant** | The module remains subject to the `--illegal-native-access` policy | Suitable for pure Java code that does not need native code. |

**`ALL-UNNAMED` does not mean `ALL-MODULES`**: it does not automatically grant permission to **named modules** placed on the module path. If you need both classpath and named modules, one approach is to list the corresponding entries according to the supported syntax, e.g., `--enable-native-access=ALL-UNNAMED,com.acme.nativebridge`.

**Module separation helps narrow permissions:** you can move a JNI-using JAR from the classpath to the module path. For a JAR without `module-info.class`, the JVM can treat it as an **automatic module**, with a name derived from the JAR/manifest. You must inspect the **actual module name** before granting access:

```bash
jar --describe-module --file nativebridge.jar
```

Moving from classpath → module path can alter resolution, reflection, service loading, or application dependencies; test before applying to production. **Do not use `--add-opens` in place of `--enable-native-access`**: they govern two different types of permissions.

### 4.2. `--illegal-native-access=...`: handling ungranted access

| Mode | Behavior for **ungranted** modules | Current role |
| --- | --- | --- |
| `allow` | Operation proceeds with **no native access warning** | Short-term compatibility workaround only, planned for removal in a future release. |
| `warn` | Operation proceeds, warning printed to **stderr** on first occurrence per module | **Default in JDK 24–27** per published documentation. |
| `deny` | Throws **`IllegalCallerException`** when an ungranted module attempts a restricted operation | **Recommended testing mode** to prepare for strict defaults in the future. |

In `warn` mode, the JVM emits at most **one native-access warning per module**, not one warning per call. The warning may appear during **load** or **bind** depending on which operation happens first. Independent errors such as `UnsatisfiedLinkError` due to a missing library can still occur **after** the permission check.

**Recommended command for CI and compatibility testing:**

```bash
java --enable-native-access=com.acme.nativebridge \
     --illegal-native-access=deny \
     --module-path mods \
     --module com.acme.app/com.acme.Main
```

If the application needs permission for another module, `deny` will expose the missing grant. **Do not wait for the JDK to change its default** before performing this test.

> **Not recommended:** using `--illegal-native-access=allow` to permanently "clean up logs." It hides signals about unidentified JNI libraries and is not a sustainable migration strategy.

## 5. Java 24 hands-on without installing a C library

This example intentionally **attempts to load a nonexistent library**. It lets you observe the **JVM's native access decision** without **executing actual native code**. `UnsatisfiedLinkError` is the **expected** result when permission allows the load attempt; it is not a bug to fix by downloading an unknown binary from the internet.

Create **`NativeAccessProbe.java`**:

```java
public class NativeAccessProbe {
    // Only for jnativescan to recognize a native method declaration.
    // There is no C library implementation and this method is NOT called.
    private static native int neverLinked(int value);

    public static void main(String[] args) {
        Module owner = NativeAccessProbe.class.getModule();
        String name = owner.isNamed() ? owner.getName() : "ALL-UNNAMED";
        System.out.println("JDK: " + Runtime.version());
        System.out.println("Module: " + name);
        System.out.println("Native access enabled: "
                + owner.isNativeAccessEnabled());

        try {
            // Dummy library name: do not create/download untrusted binaries.
            System.loadLibrary("missing_jni_probe_472_demo_only");
            System.out.println("Unexpected: library found");
        } catch (IllegalCallerException e) {
            System.out.println("BLOCKED by native-access policy");
        } catch (UnsatisfiedLinkError e) {
            System.out.println("Allowed to try loading; "
                    + "library is intentionally missing");
        }
    }
}
```

Compile with **JDK 24**:

```bash
java -version
javac -version
javac --release 24 NativeAccessProbe.java
```

### Scenario A – default `warn`

```bash
java NativeAccessProbe
```

Expected:

- `Native access enabled: false`.
- The JVM may print a warning `WARNING: A restricted method in java.lang.System has been called`, identifying the caller in the **unnamed module** and suggesting `--enable-native-access=ALL-UNNAMED`.
- Because the `warn` policy **does not block** calling `loadLibrary`, the program catches **`UnsatisfiedLinkError`** for the **intentionally nonexistent** library.

Warnings go to **stderr**, while `System.out.println` goes to **stdout**; line ordering when the terminal merges the two streams may vary. This is sample output, not captured runtime log output.

### Scenario B – using `deny` without a grant

```bash
java --illegal-native-access=deny NativeAccessProbe
```

Expected:

- `Native access enabled: false`.
- `System.loadLibrary` is rejected with **`IllegalCallerException`** and the program prints `BLOCKED by native-access policy`.
- The JVM does not need to search for the library because the restricted operation is blocked beforehand.

**In a real application, do not swallow this error and continue as if nothing happened.** The `catch` in the example is purely to illustrate the behavior of each mode. When JNI functionality is required, `IllegalCallerException` is a **misconfiguration** that must be resolved before continuing to serve requests.

### Scenario C – granting the right module

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     NativeAccessProbe
```

Expected:

- `Native access enabled: true`.
- **No more native-access warnings or `IllegalCallerException`** for the unnamed module.
- **`UnsatisfiedLinkError`** still occurs for the dummy missing library; the program prints `Allowed to try loading; library is intentionally missing`.

**This is not a test of a working JNI library.** It deliberately isolates the permission policy from native file/ABI presence. When integrating real JNI, you must also verify the proper `java.library.path`, filename/architecture, ABI, JNI signatures, and library behavior.

### Windows PowerShell

Commands in PowerShell must be written on **one line** (do not use Bash-style `\` line continuations):

```powershell
java --illegal-native-access=deny NativeAccessProbe
java --enable-native-access=ALL-UNNAMED --illegal-native-access=deny NativeAccessProbe
```

No `.dll` needs to be created for this `NativeAccessProbe` exercise.

## 6. JNI example with a real library (optional, to understand the binding step)

If you have a trusted **C compiler and JDK headers** toolchain, a small pure JNI demo will demonstrate both **load** and **first native method binding**. **You do not need to perform this section** to understand or test `--enable-native-access` in section 5.

### Java class

Create **`NativeAdd.java`**:

```java
public class NativeAdd {
    static {
        System.loadLibrary("nativeadd");
    }

    public static native int add(int left, int right);

    public static void main(String[] args) {
        System.out.println("2 + 3 = " + add(2, 3));
    }
}
```

### JNI implementation (C)

Create **`nativeadd.c`**:

```c
#include <jni.h>

JNIEXPORT jint JNICALL
Java_NativeAdd_add(JNIEnv *env, jclass clazz, jint left, jint right) {
    (void)env;
    (void)clazz;
    return left + right;
}
```

With an installed JDK 24 and **C compiler**, generate the JNI header:

```bash
javac --release 24 -h . NativeAdd.java
```

On **Linux x86-64/aarch64**, for example with GCC and `JAVA_HOME` pointing to JDK 24:

```bash
gcc -fPIC -shared \
    -I"$JAVA_HOME/include" \
    -I"$JAVA_HOME/include/linux" \
    -o libnativeadd.so nativeadd.c
```

On **macOS**, you can build the library with clang/cc:

```bash
cc -dynamiclib \
   -I"$JAVA_HOME/include" \
   -I"$JAVA_HOME/include/darwin" \
   -o libnativeadd.dylib nativeadd.c
```

On **Windows**, build a library named **`nativeadd.dll`** using MSVC or a JVM-compatible C toolchain, with headers from `%JAVA_HOME%\include` and `%JAVA_HOME%\include\win32`. Filename, compiler commands, and ABI depend on the toolchain; do not run Linux GCC commands directly in PowerShell.

Run after building the library properly:

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -Djava.library.path=. NativeAdd
```

Expected output: `2 + 3 = 5`. With the same binary, if you **omit** `--enable-native-access`:

- JDK 24 default `warn`: the JVM warns the first time when `System.loadLibrary` runs; there is not necessarily a **second warning** for the native method `add` because **each module warns at most once**.
- With `--illegal-native-access=deny`: `System.loadLibrary` is blocked, class initialization fails; the program **cannot call** `add`.

**Do not treat `--enable-native-access` output as making a JNI library "safe."** Enabling access only means the application approves loading/binding; if the C code has memory safety bugs, the JVM can still crash.

## 7. Finding JNI components before the application emits warnings

### 7.1. Using `jnativescan` from JDK 24

JDK 24 provides the **`jnativescan`** tool to **statically scan JARs** for restricted method calls and `native` method declarations. In a packaged project:

```bash
jnativescan --class-path app.jar --release 24
```

If there are multiple JARs, provide the appropriate classpath; the separator is **`:`** on Linux/macOS and **`;`** on Windows. For named modules:

```bash
jnativescan --module-path mods \
    --add-modules com.acme.app \
    --release 24
```

To print **only the module names** that need review:

```bash
jnativescan --module-path mods \
    --add-modules com.acme.app \
    --release 24 \
    --print-native-access
```

This is the official JDK 24 syntax. For classpath, the module output is **`ALL-UNNAMED`**; for named modules, the output shows the actual module names. Example packaging `NativeAccessProbe.java` by itself:

```bash
javac --release 24 NativeAccessProbe.java
jar --create --file native-probe.jar NativeAccessProbe.class
jnativescan --class-path native-probe.jar --release 24
jnativescan --class-path native-probe.jar --print-native-access
```

The tool can detect both the `System.loadLibrary` call and the `neverLinked` declaration. **There is no need to execute the dummy library** for the tool to find these markers in bytecode.

**Limitations of static scanning:**

- Only detects locations within the **JARs included in the scan scope**; it does not automatically know all runtime-loaded dependencies.
- May miss behavior constructed dynamically via reflection, generated code, custom class loaders, or native code inside libraries.
- `jnativescan` findings are **inventory leads**, not proof that the path is actually called in production.
- Results **do not replace** smoke tests on the actual JVM version and real library.

### 7.2. Observing warnings and JFR at runtime

In staging, run the application with:

```bash
java --illegal-native-access=warn -jar app.jar
```

Collect **stderr** and categorize the modules mentioned by the JVM. Once allowed modules are identified, test switching to:

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -jar app.jar
```

Here, `ALL-UNNAMED` is just an example for **JARs running on the classpath/unnamed module**. If native code resides in a **named module**, permission must be granted by **that module's name**; `ALL-UNNAMED` will not cover it.

JDK Flight Recorder provides **`jdk.NativeLibraryLoad`** and **`jdk.NativeLibraryUnload`** events to monitor **libraries actually loaded/unloaded**:

```bash
java -XX:StartFlightRecording=filename=native-access.jfr,settings=profile,dumponexit=true \
     --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -jar app.jar

jfr print --events jdk.NativeLibraryLoad,jdk.NativeLibraryUnload native-access.jfr
```

JFR events appear only when corresponding actual activity occurs **and the recording configuration enables the events**. **Seeing no events** may mean the library has not been loaded yet, the event is disabled, or the recording did not cover the relevant phase. Because `NativeAccessProbe` uses a **dummy** library, it **does not produce** a `NativeLibraryLoad` event for that library.

## 8. Granting permissions in deployment: classpath, module path, and JAR manifest

| Deployment method | Appropriate configuration | Notes |
| --- | --- | --- |
| Non-modularized app running with `java -cp ...` | `--enable-native-access=ALL-UNNAMED` | Easy to apply, but grants broad access to all classpath JARs. |
| Named modules on the module path | `--enable-native-access=module.a,module.b` | **Preferred** when following the principle of least privilege. |
| Executable JAR run with `java -jar app.jar` | Use launcher flag or manifest `Enable-Native-Access: ALL-UNNAMED` | Manifest only supports **`ALL-UNNAMED`**, not an arbitrary module list. |
| Application running in a container | Set flags in entrypoint/startup script or `JDK_JAVA_OPTIONS` | Verify the flags are actually picked up by the launcher in production. |
| Custom runtime built with `jlink` | Configure `--enable-native-access` via `--add-options` plugin | Runtime image must be tested with the selected module graph. |
| Dynamic module layer | `ModuleLayer.Controller.enableNativeAccess(targetModule)` | This API itself is **restricted**; the caller must have permission, not a policy bypass. |

**Regarding container/runtime options:** `JDK_JAVA_OPTIONS` is read by the `java` launcher and can hold `--enable-native-access=...`. `JAVA_TOOL_OPTIONS` has different applicability rules and is processed when the JVM is created; do not assume the two variables are interchangeable in all contexts. For production, inspect command-line/runtime logs and actual deployment pipelines.

**Native permission is a runtime property of a module**, not based on package names. Inspect it with:

```java
Module module = MyJniBridge.class.getModule();
System.out.println(module.isNamed() ? module.getName() : "ALL-UNNAMED");
System.out.println(module.isNativeAccessEnabled());
```

`MyJniBridge` is an **illustrative** application-defined class. `Module.isNativeAccessEnabled()` returns `true` when permission has been granted; if `--illegal-native-access=warn` temporarily permits an operation **without a grant**, the value can still be `false`. Do not confuse "the operation still runs" with "the module is granted permission."

## 9. Common misconceptions and errors

| Symptom / Claim | Accurate explanation | Action |
| --- | --- | --- |
| "Java 24 removed JNI." | **False**: JEP 472 keeps JNI and warns to prepare for restricting native permissions. | Keep JNI where needed, grant the right modules, and test compatibility. |
| "A native access warning means the program already failed." | Default `warn` still lets execution proceed. | Check stderr, identify the module, and add explicit `--enable-native-access`. |
| `IllegalCallerException` at `System.loadLibrary` | Module was not granted permission when running `--illegal-native-access=deny`. | Grant permission **to the module containing the load call**, do not indiscriminately enable `allow`. |
| `UnsatisfiedLinkError` despite granted native access | Missing library, wrong `java.library.path`/ABI/architecture, or missing JNI symbol. | Check binaries, library name, JNI headers, OS, and architecture. |
| No more warnings, yet native library still runs | Either the module was granted permission **or** the warning already fired once earlier. | Check flags, `isNativeAccessEnabled()`, `jnativescan`, and JFR. |
| Granted permission to module calling `native` method, still getting warnings | Linking permission belongs to the **module declaring the method**. | Inspect the module containing the `native` declaration. |
| `--enable-native-access=ALL-UNNAMED` does not help a named module | The grant applies only to unnamed modules. | Grant the exact module name on the module path. |
| `--add-opens` or `--add-exports` is enough | They control encapsulation/reflection, **not** native access. | Add `--enable-native-access` as required by JNI/FFM. |
| `--enable-preview` lets JNI run without warnings | Preview APIs are unrelated to native access permissions. | Use `--enable-native-access`, not preview flags, to address warnings. |
| `--illegal-native-access=allow` is a standard long-term fix | It is a compatibility mode planned for removal. | Prepare for `deny`, document grants in deployment. |
| FFM is a way to "bypass native access." | FFM restricted operations are governed by the **same policy**. | Grant the proper modules for both JNI and FFM. |
| No findings from `jnativescan` means native code is definitely unused | Static scanners cannot see every dynamic loading path. | Combine static scans, runtime warnings, JFR, and functional tests. |
| Grant native access to all modules to silence warnings | Widens the attack surface and weakens default integrity. | Use named modules and least-privilege grants wherever possible. |

## 10. Practical upgrade workflow for Java projects

**Step 1 – Inventory:** Identify JARs/libraries using JNI/FFM. Run `jnativescan` with the corresponding `--release` and full classpath/module path; record dependency versions and native library providers.

**Step 2 – Observe in staging:** Run on JDK 24+ default or with `--illegal-native-access=warn`. Collect stderr, JFR load/unload events, and exercise business paths that actually invoke native code (drivers, codecs, TLS providers, image manipulation, machine learning, etc.).

**Step 3 – Attribute and grant:** Identify the modules directly calling restricted load/FFM methods or **declaring** native methods. Configure `--enable-native-access=<module list>` in deployment. If code remains on the classpath, use `ALL-UNNAMED` and plan gradual modularization where appropriate.

**Step 4 – Simulate the future:** Run full integration tests with `--illegal-native-access=deny`. Every `IllegalCallerException` must be traced to the missing grant; avoid catching and ignoring errors that need fixing.

**Step 5 – Verify native library quality:** Confirm load paths, ABI, OS/CPU architecture, JNI signatures, resource cleanup paths, thread-safety, memory safety, and library supply-chain trustworthiness. `--enable-native-access` **does not replace** these checks.

**Step 6 – Lock into CI/CD:** Record launcher flags, the list of permitted modules, and rationales in run configurations. When upgrading the JDK, providers, or dependencies, re-run the scanner, JFR/integration tests, and update grants as needed.

### Before/after control table

| Check | Before migration | After migration |
| --- | --- | --- |
| Modules performing native access | Unidentified / relying on warnings | Clear module list and owners |
| Launcher flags | Default `warn` or using `allow` to stay silent | Scoped `--enable-native-access=...` |
| Compatibility tests | Run only under default mode | CI also runs `--illegal-native-access=deny` |
| Native libraries | Not thoroughly verified | Audited for OS/ABI, JNI signatures, provenance, and permissions |
| Diagnostics | Ignoring warnings | `jnativescan` + stderr + JFR + integration tests |
| Preparedness for JDK upgrades | May break when `deny` becomes default | Pre-verified under the `deny` policy itself |

## 11. Self-check questions

1. **Does JEP 472 remove JNI from Java?** No. JNI remains a standard API, but native loading/linking operations are governed by native-access permissions.
2. **How does JDK 24 handle an ungranted module by default?** `warn`: allows the operation to proceed while warning at most once per module.
3. **An app in `com.acme.app` calls `NativeMath.add` declared in `com.acme.nativebridge`. Who needs permission when the method is bound?** `com.acme.nativebridge`; also grant another module if that module performs restricted operations itself.
4. **When does the warning for a `native` declaration appear?** Not at compile time or class loading; typically **when the method is first called and bound**.
5. **What is the difference between `--enable-native-access` and `--illegal-native-access`?** The first flag **grants permission**; the second **defines how ungranted behavior is handled**.
6. **Does `ALL-UNNAMED` grant permission to all named modules?** No. Named modules must be listed by name or granted through an appropriate mechanism.
7. **Does `jnativescan` replace runtime testing?** No. It is a **static scanning** tool to detect signs of JNI/restricted API usage.
8. **Does enabling native access fix `UnsatisfiedLinkError` caused by a missing `.dll/.so/.dylib`?** No. That is a path/library/ABI issue and must be handled separately.
9. **From JDK 24 to JDK 27, has `deny` become the default yet?** Not yet, according to current JDK documentation as of 11/2026; `deny` is the mode **you should test now** to prepare for the future.

### Pre-deployment checklist

- [ ] Verify the exact JDK and JVM version actually in use.
- [ ] Audit `System.loadLibrary`, `System.load`, `Runtime.load*`, `native` declarations, and FFM restricted methods.
- [ ] Run `jnativescan` against the **JAR actually deployed**, not just standalone source files.
- [ ] Distinguish between the module **calling restricted methods** and the module **declaring native methods**.
- [ ] Grant native access via `--enable-native-access=...`; prefer named modules.
- [ ] Use `--illegal-native-access=deny` for integration tests/migration.
- [ ] Do not treat `--illegal-native-access=allow` as a long-term solution.
- [ ] Do not confuse native access with `--enable-preview`, `--add-opens`, or OS file permissions.
- [ ] Monitor stderr and JFR if needed to identify which libraries actually load.
- [ ] Verify memory safety, ABI, native library provenance, and rollback readiness.

## Official and still-applicable references

1. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): scope of JNI/FFM restrictions, per-module warnings, and roadmap to default denial.
2. [Oracle Java 24 — Migrating from JDK 8 to Later JDK Releases: Restrictions on and Warnings from Accessing Native Code](https://docs.oracle.com/en/java/javase/24/migrate/migrating-jdk-8-later-jdk-releases.html): `--enable-native-access`, `--illegal-native-access`, and deployment guidance.
3. [Oracle Java 24 — The java Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): definition of launcher flags, manifest/argfile/`JDK_JAVA_OPTIONS`.
4. [Oracle Java 24 — The jnativescan Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jnativescan.html): scanning JARs, `--class-path`/`--module-path`/`--add-modules`/`--release`/`--print-native-access`.
5. [Oracle Java 24 — Restricted Methods](https://docs.oracle.com/en/java/javase/24/core/restricted-methods.html): list of FFM restricted methods and native access granting mechanisms.
6. [Oracle Java 24 — `System.loadLibrary`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/System.html#loadLibrary(java.lang.String)): restricted method and distinguishing `IllegalCallerException` from `UnsatisfiedLinkError`.
7. [Oracle Java 24 — `Module.isNativeAccessEnabled()`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Module.html#isNativeAccessEnabled()): checking module permission; [`ModuleLayer.Controller.enableNativeAccess`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ModuleLayer.Controller.html#enableNativeAccess(java.lang.Module)): granting permission for dynamic layers when the caller has permission.
8. [Oracle Java 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html) and [Oracle Java 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): confirming `warn` remains default through JDK 27, with `deny` on the future roadmap.
9. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM standardized since JDK 22; differences with JNI and restricted operations.
