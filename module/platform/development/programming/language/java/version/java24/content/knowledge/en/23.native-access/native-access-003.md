# Unifying JNI Warnings with FFM API Restricted Operations Since Java 24

## 1. Objectives and current scope of knowledge

**Native access** is the ability of Java code to interact with code or data **outside the direct control of the Java runtime**. The two most relevant mechanisms:

- **JNI (Java Native Interface):** loads native libraries such as `.dll`, `.so`, `.dylib` and binds Java methods declared `native` to functions inside those libraries.
- **FFM API (Foreign Function & Memory API):** the standard API for foreign function calls (*downcalls*), callbacks (*upcalls*), and foreign memory access using types such as `Linker`, `MemorySegment`, `Arena`, and `SymbolLookup`.

Native libraries can perform operations outside Java's safety guarantees, leading to **memory corruption, ABI errors, JVM crashes, or security vulnerabilities** if misused. **JEP 472 — Prepare to Restrict the Use of JNI** in **Java 24** **unified the native warning and permission-granting mechanism** for JNI with the FFM operations marked *restricted*.

This is the topic **"Unifying JNI warnings with FFM API restricted operations"** in the **Native Access** chapter, belonging to module `JAVA_VERSION_JAVA24`. After this lesson, you will be able to:

1. Distinguish **native access restriction** from Java reflection controls, preview features, or OS permissions.
2. Identify which JNI/FFM operations require explicit permission and which module must be granted it.
3. Correctly explain the three modes `--illegal-native-access=allow|warn|deny`.
4. Grant permissions to **named modules** following least privilege, or use `ALL-UNNAMED` in a controlled manner for the classpath.
5. Run an FFM example without calling an actual C function to verify **warn / deny / allow**.
6. Distinguish `IllegalCallerException` caused by missing permissions from `UnsatisfiedLinkError` caused by missing JNI libraries.
7. Use `jnativescan` and Java Flight Recorder (**JFR**) for inventory; upgrade libraries, pipelines, and configurations before a future switch to default **deny**.

### 1.1. Technical status by version

| JDK | Notable change | What applications should do today |
| --- | --- | --- |
| **Java 22** | **JEP 454** standardized the FFM API; several native linker/bounds-changing calls are *restricted* | Continue using **standard** FFM, do not treat it as a preview API |
| **Java 24** | **JEP 472** extends the **same warning/permission policy** to JNI and unifies behavior with FFM | Identify modules performing native access and grant via `--enable-native-access` |
| **Java 25–27** | The JNI/FFM native access mechanism remains; per JDK 27 docs, **`warn` is still the default** | Prepare ahead by testing `--illegal-native-access=deny` and granting per module |
| **Future JDK** | Oracle/OpenJDK targets **`deny` becoming the default**, with exact timing depending on the actual JDK | Do not assume `deny` is already the default in JDK 24–27; do not rely long-term on warnings |

**JEP 472 is not a preview feature.** You do not need `--enable-preview` just to apply this native access mechanism. Nor should you teach configurations that only work on an older Java release when `--enable-native-access` and `--illegal-native-access` are supported since Java 24.

> **Scope of "unification":** The JVM controls **permission to perform dangerous native operations**; it **does not prove** that C code is safe. Granting permission only expresses the application's trust decision; it does not fully verify ABI, bounds, or memory lifetimes inside native libraries.

## 2. Why must native access be controlled?

### 2.1. JNI and FFM share common risks

In JNI, the statement:

```java
// Illustrative JNI structure; requires a real native library to succeed.
System.loadLibrary("my_native_bridge");
```

can trigger an OS initializer, `JNI_OnLoad`, or other native code even before the application calls a native function. A Java method declared `native`, when **called for the first time**, may need to be **bound** by the JVM to the corresponding function. The JVM cannot always verify that the native signature actually matches the Java method.

In FFM, when code creates `Linker.downcallHandle(...)`, a `FunctionDescriptor` describes the function's ABI. If the descriptor does not match the actual signature, invoking that handle can cause memory errors or crashes. `SymbolLookup.libraryLookup(...)` can load a native library and run native initialization. Calls like `MemorySegment.reinterpret(...)` can expand views over memory regions without full validity verification.

**Common thread:** operations granting native access represent a **trust boundary**; Java cannot rely on bytecode verification or module encapsulation to prove safety once that boundary is crossed.

### 2.2. Things that are not synonymous with native access

| Concept | Purpose | Does it replace `--enable-native-access`? |
| --- | --- | --- |
| `--enable-preview` | Enables preview language/APIs in that exact JDK | **No** |
| `--add-opens` / `--add-exports` | Opens reflection/export access under JPMS | **No** |
| `volatile`, `synchronized` | Controls visibility/happens-before/synchronization across Java threads | **No** |
| `--enable-native-access` | Allows a module to execute native/restricted operations | **The right tool** |
| OS file permissions / container capabilities | OS-level conditions for accessing resources | **Different layer**; may still need to be satisfied simultaneously |
| `-XX:+IgnoreUnrecognizedVMOptions` | Ignores unrecognized JVM flags | **No**, and it masks misconfigurations |

**Not every FFM method is restricted.** For example, creating `Arena.ofConfined()` or accessing a valid `MemorySegment` within known bounds does not inherently require the same permission as **creating a downcall handle** or **unverified memory reinterpretation**. Check which methods carry `@Restricted` in the **Javadoc of the JDK in use**.

## 3. Which operations are controlled since Java 24?

### 3.1. JNI side: two checkpoints

| Operation | API / occurrence point | Module requiring permission |
| --- | --- | --- |
| **Loading a native library** | `System.load(...)`, `System.loadLibrary(...)`, `Runtime.load(...)`, `Runtime.loadLibrary(...)` | **The module of the code invoking the load call** |
| **Binding a native method** | JVM binds when a `native`-declared method is **first called** | **The module declaring the `native` method**, which may differ from the caller's module |

Distinguish the two steps:

```text
Module A: com.acme.loader                   Module B: com.acme.bridge
  └─ calls System.loadLibrary("demo")          └─ declares native calculate()
         │                                            │
         ▼                                            ▼
  [JNI library load]                           [JNI method binding]
   restricted on A                              restricted on B
         │                                            │
         └───────────── native library ───────────────┘
```

If A and B are **two different modules**, granting only A **may not be enough**; when binding a method in B, B also needs native access to run under `deny` mode. Audit **both where the library is loaded and which module declares `native`**.

**Do not mistakenly believe** that every normal Java method call emits a warning. In JNI, the binding event typically happens **the first time a native method is called**, not binding again on every invocation; nor does a warning **appear once per invocation**.

### 3.2. FFM side: representative restricted operations

| API | Why is it restricted? |
| --- | --- |
| `Linker.downcallHandle(...)` | Creates a native call with a descriptor that might have the wrong ABI |
| `Linker.upcallStub(...)` | Creates a function pointer from a Java callback for native code to invoke |
| `SymbolLookup.libraryLookup(...)` | Can load a native library and execute initialization code |
| `MemorySegment.reinterpret(...)` | Can alter address bounds/lifetimes beyond what the JVM can prove |
| `AddressLayout.withTargetLayout(...)` | Attaches a layout to a pointer for dereferencing; if wrong, causes invalid access |
| `ModuleLayer.Controller.enableNativeAccess(...)` | Propagates native access to dynamic modules; delegating permission is itself controlled |

These operations follow the **same per-module native permission policy as JNI**. Specifically, JDK 24 fixed an inconsistency from earlier JDKs: granting `--enable-native-access` to one module no longer **implicitly** causes restricted FFM calls in **other modules** to throw an exception when the default mode is `warn`. To simulate the stricter policy, pass `--illegal-native-access=deny` **explicitly**.

## 4. Understanding `--illegal-native-access` accurately

`--illegal-native-access` determines what happens when an **ungranted module** attempts a restricted operation.

| Mode | Behavior | Appropriate usage |
| --- | --- | --- |
| `allow` | Allows the operation to proceed with **no warning** from the native-access check | Mainly for understanding behavior / temporarily avoiding noise; **not** a long-term production fix |
| **`warn`** | Allows the operation to proceed, **warning on the first occurrence per module**; typically at most one native-access warning/module | **Default in JDK 24–27**, convenient for discovering dependencies |
| `deny` | If the module lacks permission, throws **`IllegalCallerException`** when the restricted operation occurs | **Recommended for CI/staging** to prepare for the future default |

Launcher examples:

```bash
# Let the JVM warn and continue ungranted restricted operations.
java --illegal-native-access=warn -jar app.jar

# Simulate future blocking of ungranted native access.
java --illegal-native-access=deny -jar app.jar

# Intentionally grant permission to a module (assuming module com.acme.bridge exists).
java --illegal-native-access=deny \
     --enable-native-access=com.acme.bridge \
     --module-path mods -m com.acme.bridge/com.acme.bridge.Main
```

Note that `--illegal-native-access` **is not a flag for enabling native access**: it only specifies **the consequence when permission is missing**. The sustainable fix is **granting permission to the right module**, not picking `allow` to suppress all warnings.

### 4.1. Current and future defaults

According to Oracle JDK **27** documentation, **`warn` remains the default**, and `deny` will become the default in **a future JDK release not specified here**. Do not document this as "Java 27 already blocks JNI/FFM by default" without verifying the exact build. During upgrades, proactively test with `deny` so you are not caught off guard when the policy changes.

### 4.2. When is a warning logged?

For an ungranted module:

- JNI `System.loadLibrary`: the warning may appear **when code first executes a restricted library load**.
- JNI `native method`: the warning appears **at first binding** of a native method declared by that module; not merely when the Java class is loaded without invoking the method.
- FFM: the warning may appear **when first executing a restricted API call**.
- **At most one warning per module under the `warn` mechanism**; once a module has warned, other operations in the same module may not produce additional warnings.
- Warnings are written to **standard error**; an application may still succeed while **not complying with the permission configuration**.

Therefore: **not seeing a warning does not prove JNI or FFM is unused**. Rarely executed code, an unloaded native library, or an untested error branch may not have triggered a restricted operation yet.

## 5. Granting native access per module: prefer least privilege

### 5.1. Named module on the module path

Suppose the module performing native access is named `com.acme.bridge`:

```bash
java --enable-native-access=com.acme.bridge \
     --module-path mods -m com.acme.bridge/com.acme.bridge.Main
```

Multiple modules can be listed, e.g., `--enable-native-access=com.acme.loader,com.acme.bridge`, if both genuinely require permission. **Do not automatically add modules that do not use native code** simply because they depend transitively on `com.acme.bridge`.

A named module can have this layout:

```text
src/
└── com.acme.bridge/
    ├── module-info.java
    └── com/acme/bridge/Main.java
```

`module-info.java`:

```java
module com.acme.bridge {
    // java.base is required implicitly.
}
```

`src/com.acme.bridge/com/acme/bridge/Main.java`:

```java
package com.acme.bridge;

import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.ValueLayout;

public final class Main {
    public static void main(String[] args) {
        Module module = Main.class.getModule();
        System.out.println("module=" + module.getName());
        System.out.println("native access=" + module.isNativeAccessEnabled());

        // Only CREATE a downcall handle; do NOT invoke any native address.
        var handle = Linker.nativeLinker().downcallHandle(
            FunctionDescriptor.of(ValueLayout.JAVA_LONG, ValueLayout.ADDRESS)
        );
        System.out.println("handle type=" + handle.type());
    }
}
```

To compile and run (JDK 24+):

```bash
javac --module-source-path src -d mods -m com.acme.bridge

# Blocked when calling restricted downcallHandle, because no permission is granted:
java --illegal-native-access=deny --module-path mods \
     -m com.acme.bridge/com.acme.bridge.Main

# Explicitly granted to the module:
java --illegal-native-access=deny \
     --enable-native-access=com.acme.bridge \
     --module-path mods -m com.acme.bridge/com.acme.bridge.Main
```

In the first case, expect `IllegalCallerException`; the second case prints `native access=true` and the handle details. The example **does not actually call a C function** and is not a JNI/FFM benchmark.

### 5.2. Classpath: `ALL-UNNAMED`

Classpath classes typically reside in the **unnamed module**. When a JNI/FFM library has not yet been moved to a named module, you can use:

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -cp "app.jar:lib/*" com.acme.Main
```

This is **Linux/macOS** classpath syntax; on **Windows**, use `;`, e.g., `-cp "app.jar;lib/*"`. The command does not assume an application/class `com.acme.Main` already exists.

**Limitations:** `ALL-UNNAMED` grants native access to **all code in unnamed modules**, not just a specific JNI JAR. Therefore:

1. Use it as a transitional step when you cannot yet modularize the entire application.
2. If possible, move the native adapter library to the **module path** and grant only `--enable-native-access=module.name`.
3. A JAR without `module-info.class` placed on the module path can be an **automatic module**; verify its **actual module name** using `jar --describe-module --file library.jar` or `jnativescan` output before granting.
4. **Do not enable `ALL-UNNAMED` by default for every service** if only one dependency uses FFM/JNI.

### 5.3. Runtime configuration in CI/containers

JVM options can be set in **`JDK_JAVA_OPTIONS`** (or a startup script), for example:

```bash
# Linux/macOS example. Substitute module names from your inventory.
export JDK_JAVA_OPTIONS="--enable-native-access=com.acme.bridge --illegal-native-access=deny"
java --module-path mods -m com.acme.bridge/com.acme.bridge.Main
```

For executable Java JARs, the manifest `Enable-Native-Access: ALL-UNNAMED` can be used, though that has **broad classpath scope**; perform a security review before using it. When creating a custom runtime with `jlink`, the `--add-options` plugin can bake JVM options into the image; check the documentation for the **exact JDK release** and test the real launcher.

If modules are created inside a **dynamic module layer**, `ModuleLayer.Controller.enableNativeAccess(...)` can grant access according to the API's rules, **but the granting method itself is restricted**. It is not an arbitrary privilege bypass and does not replace startup trust configuration.

## 6. Standalone FFM example: observing warn, deny, and grant

This example **loads no external C library and calls no native function**, making it suitable for learning about **downcall handle creation permissions** without needing a C compiler or OS-specific library.

Create **`FfmNativeAccessProbe.java`**:

```java
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;

public class FfmNativeAccessProbe {
    public static void main(String[] args) {
        Module module = FfmNativeAccessProbe.class.getModule();
        System.out.println("module=" + module.getName()); // null: unnamed
        System.out.println("nativeAccessEnabled="
            + module.isNativeAccessEnabled());

        try {
            // Create a handle for an illustrative signature; do not invoke().
            // CREATING a downcall handle is a restricted operation.
            MethodHandle handle = Linker.nativeLinker().downcallHandle(
                FunctionDescriptor.of(
                    ValueLayout.JAVA_LONG, ValueLayout.ADDRESS
                )
            );
            System.out.println("DOWNCALL_HANDLE_READY " + handle.type());
        } catch (IllegalCallerException denied) {
            System.out.println("DENIED " + denied.getClass().getSimpleName());
        }
    }
}
```

Compile and run with **JDK 24 or later**:

```bash
javac FfmNativeAccessProbe.java

# 1) No native permission granted: defaults to warning and proceeding.
java --illegal-native-access=warn FfmNativeAccessProbe

# 2) Block all ungranted restricted native operations.
java --illegal-native-access=deny FfmNativeAccessProbe

# 3) Run in strict mode, but grant the example's unnamed module.
java --illegal-native-access=deny \
     --enable-native-access=ALL-UNNAMED \
     FfmNativeAccessProbe
```

| Run | `isNativeAccessEnabled()` | Observed result |
| --- | --- | --- |
| `warn`, no grant | `false` | Native-access warning (stderr); still prints `DOWNCALL_HANDLE_READY` |
| `deny`, no grant | `false` | Catches `IllegalCallerException` and prints `DENIED ...` |
| `deny + ALL-UNNAMED` | `true` | Not blocked; prints `DOWNCALL_HANDLE_READY` |

**Do not assert exact warning text** in tests across vendors/JDKs: messages, caller identification, and file paths may differ. Check the *outcome category* and *permission mode*, rather than guessing memory addresses or native linker bytecode.

### 6.1. Why isn't `Linker.nativeLinker()` the step used to demo permissions?

Retrieving the linker instance **is not the focus of the restriction**; calling `downcallHandle(...)` is the step that **creates a dangerous link**. If a program only calls `Linker.nativeLinker()` without invoking restricted operations, **it will not trigger a warning**. Keeping the example centered on `downcallHandle(...)` directly tests JEP 472's policy.

### 6.2. Verification observed on OpenJDK 25.0.1

When running equivalent code in JShell with JVM options:

```text
--illegal-native-access=deny
  → EXPECTED_DENY=IllegalCallerException

--illegal-native-access=deny --enable-native-access=ALL-UNNAMED
  → HANDLE_OK=true
```

This is an **observation from a JDK 25.0.1 test environment**, not a substitute for smoke tests on your exact deployment JDK/CPU/OS. JShell has its own engine startup behavior, so **prefer running a standalone class** to evaluate actual warning messages.

## 7. Safe JNI example to learn error differentiation

For JNI, you can probe `System.loadLibrary` **without writing C code**: intentionally request a **nonexistent** library name. The goal is to observe the order of permission checks, **not to build a working JNI application**.

Create **`JniLoadProbe.java`**:

```java
public class JniLoadProbe {
    public static void main(String[] args) {
        Module module = JniLoadProbe.class.getModule();
        System.out.println("nativeAccessEnabled="
            + module.isNativeAccessEnabled());

        try {
            // Intentionally nonexistent name: NO real native library needed.
            System.loadLibrary("__learning_demo_missing_native_2026__");
            System.out.println("UNEXPECTED_LIBRARY_FOUND");
        } catch (IllegalCallerException denied) {
            System.out.println("DENIED_BY_JVM: "
                + denied.getClass().getSimpleName());
        } catch (UnsatisfiedLinkError notFound) {
            System.out.println("LIBRARY_NOT_FOUND: "
                + notFound.getClass().getSimpleName());
        }
    }
}
```

Run:

```bash
javac JniLoadProbe.java

# No grant; may show JNI warning followed by missing-library error.
java --illegal-native-access=warn JniLoadProbe

# Strict mode without grant: blocked before loading library.
java --illegal-native-access=deny JniLoadProbe

# Strict mode with grant: permission succeeds, but library STILL does not exist.
java --illegal-native-access=deny \
     --enable-native-access=ALL-UNNAMED JniLoadProbe
```

| Case | Conceptual result |
| --- | --- |
| `warn` without grant | Missing-permission warning (stderr), followed by `UnsatisfiedLinkError` because the library does not exist |
| `deny` without grant | **`IllegalCallerException`**: native access denied |
| `deny` with grant | No permission error; still **`UnsatisfiedLinkError`** because the library cannot be found |

**Two completely different errors:** `IllegalCallerException` is a **native access policy** error. `UnsatisfiedLinkError` can be caused by a wrong **name, path, architecture, native dependency, or JNI binding**, even when the module has permission. Adding `--enable-native-access` alone does not create `.dll`/`.so` files or fix ABIs.

### 7.1. A `native` method is another checkpoint

Outline example:

```java
package com.acme.bridge;

public final class NativeMath {
    private NativeMath() {}

    // Declaration only. Requires a native library providing a matching implementation.
    public static native int calculate(int x);
}
```

When the program calls `NativeMath.calculate(...)`, the first binding is a **restricted operation**. Native access is required for the **module containing `NativeMath`**, even if the method is called from another module. `jnativescan` can detect `native` declarations at the bytecode level; Java runtime warnings only appear when the **binding operation actually occurs** during execution.

**Do not call `NativeMath.calculate(...)` without a JNI library**; doing so causes a linkage error and does not prove a native function works.

## 8. Dependency inventory with `jnativescan`

**`jnativescan` is a JDK tool for static analysis**: it scans JARs/modules along the classpath and module path to find:

- Calls to **restricted methods**, such as JNI `System.loadLibrary` and FFM `Linker.downcallHandle`.
- Java methods declared `native`.
- **Module names** needing native access to aid principled launcher configuration.

### 8.1. Classpath syntax

Example with `app.jar`:

```bash
jnativescan --class-path app.jar
jnativescan --class-path app.jar --print-native-access
```

`--print-native-access` prints the list of module names, or `ALL-UNNAMED` when operations requiring permission are on the classpath. **Do not assume the output is always non-empty**: if no static references or native declarations are found, output may be empty.

### 8.2. Module path syntax

```bash
# Assumes the libs directory contains prepared modular JARs.
jnativescan --module-path libs --add-modules com.acme.bridge

jnativescan --module-path libs \
    --add-modules com.acme.bridge \
    --print-native-access
```

To analyze targeting a specific Java version:

```bash
jnativescan --class-path app.jar --release 27
```

**Condition:** the `--release` version must be supported by the `jnativescan` tool of the **JDK being run**; **do not pass `--release 27` on JDK 24/25** if that tool does not recognize the newer release. Using the JDK matching your target version for analysis is the safer choice.

### 8.3. Limitations of static scanning

`jnativescan` is a **good lead, but insufficient to prove complete safety**:

- Dynamically generated Java code, reflection, C/C++ JNI code, JVMTI agents, or conditionally triggered native access may leave no clear reference path in bytecode scans.
- A JAR on the module path may depend on providers/native adapters loaded dynamically at runtime; the scan is only accurate for the provided classpath/module path and roots.
- Scan **third-party libraries as well**, not just `app.jar` written by your team.
- A JDK upgrade may add new methods marked restricted or change scanner behavior; re-scan after changing JDK versions.

Therefore, combine **`jnativescan` + `deny` runtime smoke tests + JFR** rather than taking "scanner found nothing" as proof that the application uses no JNI.

## 9. Observing native libraries with JFR

JFR provides the events:

- `jdk.NativeLibraryLoad`: tracks loading of native libraries.
- `jdk.NativeLibraryUnload`: tracks unloading/release of corresponding libraries when it occurs.

Example enabling a recording while running an application:

```bash
java --enable-native-access=com.acme.bridge \
     -XX:StartFlightRecording=filename=native-access.jfr,settings=profile,dumponexit=true \
     --module-path mods -m com.acme.bridge/com.acme.bridge.Main
```

Or use the `jfr` utility bundled with the JDK to inspect events:

```bash
jfr print --events jdk.NativeLibraryLoad,jdk.NativeLibraryUnload native-access.jfr
```

**Distinguish clearly:** JFR events show **native library loads/unloads**, which is **not equivalent to a list of every JNI method call or every `FFM.downcallHandle`**. A library may have loaded before the recording began; a native method may bind later without causing a new library load. Tests must still cover key application use cases.

JFR is an investigative tool, not a replacement for deliberate permission grants. **Do not automatically grant `ALL-UNNAMED` for every module appearing in a JFR file**.

## 10. Workflow for upgrading Java 21/22/23 systems to Java 24+

### Step 1 — Identify who uses native access

Check components with JNI/FFM: database drivers with native layers, compression libraries, GPU, multimedia, C/C++ bindings, cryptography providers/HSMs, performance profilers, frameworks with JNI-optimized paths. Do not rely on library names alone: check the **exact artifact version** deployed.

Inventory systematically:

1. `System.loadLibrary`, `System.load`, `Runtime.loadLibrary`, `Runtime.load`.
2. `native` declarations, including inside dependencies.
3. FFM restricted methods in `java.lang.foreign`.
4. Native binaries loaded dynamically by configuration or OS.
5. Potential library loads via the JNI Invocation API or a native process embedding the JVM (if the application follows that model).

### Step 2 — Run with warnings on the exact target JDK

In test/staging:

```bash
java --illegal-native-access=warn -jar app.jar
```

Exercise critical paths (startup, requests, scheduled tasks, crypto providers, image processing, JDBC/TLS if applicable). Record modules appearing in warnings; if logs report both method and module, **treat the module as the permission unit**.

**Do not just run `java -version`** to draw conclusions: that command does not exercise the application's native branches.

### Step 3 — Static scan and reconcile by module

```bash
jnativescan --class-path app.jar --print-native-access
```

For JPMS applications, use `--module-path` and `--add-modules` instead of `--class-path`. When libraries sit on the classpath, an `ALL-UNNAMED` result only reflects **the current required permission scope**; you can move native adapters onto the module path to narrow permissions.

### Step 4 — Grant least privilege and enable `deny`

For example, if the application uses two named modules:

```bash
java --enable-native-access=com.acme.loader,com.acme.bridge \
     --illegal-native-access=deny \
     --module-path mods -m com.acme.app/com.acme.app.Main
```

Module names are **examples only**: replace them with names obtained from the dependency graph/`jnativescan`. If the JNI binding path lives in `com.acme.bridge`, granting only `com.acme.app` is usually **not enough**. Permission must be granted to **the module performing the restricted operation**.

### Step 5 — Quality and safety testing

- JVM starts up without unexpected `IllegalCallerException`.
- No `UnsatisfiedLinkError` caused by wrong native library architecture/name/path.
- Native functions return accurate results, with no crashes or memory corruption on invalid inputs.
- Tests exercise dynamic load branches, lazy initialization, optional plugins, and rarely invoked native methods.
- Test OS/architectures `Windows .dll / Linux .so / macOS .dylib` separately.
- For FFM: verify ABI descriptors, allocator scope/arena lifetimes, thread confinement, and native error handling.
- For JNI: verify `JNI_OnLoad`, signature binding, ownership/lifetimes of native buffers, and thread attachment if native code proactively calls into the JVM.
- Focus on regressions when changing JDKs, providers, or native dependencies; do not assume adding a flag eliminates all risk.

### Step 6 — Enforce in deployment

Document native access grants in application documentation and pipelines; add grants only after code review. Remove `--illegal-native-access=allow` if previously used to temporarily suppress warnings. Re-run `deny` after every major JDK or native dependency upgrade.

## 11. Common diagnostics table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Warning on `System.loadLibrary` | Module calling load has not enabled native access | Grant the exact module via `--enable-native-access` |
| Warning on first call to a `native` method | **Module declaring `native`** lacks permission | Grant the module declaring the method; not just the external caller |
| Warning on FFM `Linker.downcallHandle` | Module calling restricted FFM method lacks permission | Grant the exact module instead of enabling `allow` globally |
| `IllegalCallerException` under `deny` | Native access policy violation | Identify the module; grant intentionally, or remove the native path |
| `UnsatisfiedLinkError` despite grant | Missing native lib, wrong `java.library.path`/ABI/arch, or mismatched JNI symbol | Fix binary/packaging/linkage; **do not** blindly keep adding grants |
| `ALL-UNNAMED` does not resolve module X | X is a **named module** on the module path | Grant `--enable-native-access=X` |
| `--enable-native-access=X` still lacks permission | Wrong module granted, module unresolved, or another module performs the binding | Use `jnativescan`, inspect warnings, and check the dependency graph |
| Only one warning seen, yet app makes many native calls | Warnings are capped per module and trigger only when operations execute | Use `deny`, static scans, JFR, and path-covering tests |
| `jnativescan` has no output, yet app loads native libs | Dynamic paths, reflection, JVMTI/agents, missing JARs or roots | Expand scan scope and run runtime tests |
| JNI granted, yet native call crashes JVM | Memory bug/ABI mismatch inside the native library | Debug native library; a grant does not prove safety |
| `sun.misc.Unsafe` warning, not JNI/FFM | Different warning group (JEP 498) | Migrate to `VarHandle`/FFM as appropriate; native-access flags are not a universal fix |

**Remember:** `--enable-native-access` and `--illegal-native-access` do not solve JPMS reflection package opening. If you encounter `InaccessibleObjectException` related to `--add-opens` or OS-permission exceptions, resolve **the right category of error** instead of applying one flag set to every issue.

## 12. Practice questions and suggested answers

### Exercise 1 — Two JNI modules

Module `com.acme.loader` calls `System.loadLibrary`. Module `com.acme.bridge` declares `native int calculate()` and is first called during a transaction. Under `deny`, which module needs permission?

**Hint:** **both** if the two restricted operations actually execute in two distinct modules. Grants do not propagate automatically along the dependency chain.

### Exercise 2 — Why is `warn` not enough?

A module printed a warning at startup; afterward it makes 100 more native method calls. Why can't you count 100 warnings to measure native call volume?

**Hint:** warnings are typically **at most one per module**, not one per call.

### Exercise 3 — FFM check

Run `FfmNativeAccessProbe` with `warn`, `deny`, then `deny + ALL-UNNAMED`. Predict `isNativeAccessEnabled()` and exceptions for each case.

**Hint:** false/allowed + warning; false/`IllegalCallerException`; true/allowed.

### Exercise 4 — Two types of JNI errors

In `JniLoadProbe`, why does adding native permission result in `UnsatisfiedLinkError`?

**Hint:** permission lets you **attempt the load**; it does not guarantee the library exists, matches the architecture, or has matching JNI symbols.

### Exercise 5 — Least privilege

An app has 50 JARs on the classpath, but only `native-bridge.jar` needs FFM. Compare `ALL-UNNAMED` with moving the bridge to the module path, setting an automatic module name, and granting only that module.

**Hint:** `ALL-UNNAMED` is broader; the module path allows a specific grant once dependencies/module names are verified.

### Exercise 6 — Undetected path

`jnativescan --print-native-access` outputs nothing, yet a plugin loaded 5 minutes later calls `System.loadLibrary`. Is there a contradiction?

**Hint:** static scans can miss plugins/dynamic paths. Include that artifact in the scan and run `deny` tests that actually trigger the plugin.

### Exercise 7 — Version accuracy

Is the claim "since Java 24, all JNI calls are blocked by default" true? Has JDK 27 switched to default `deny`?

**Hint:** **no**; since Java 24, warnings were unified with FFM and `warn` remains the default per JDK 27 documentation. `deny` has been announced for a future release.

### Exercise 8 — Proposing a CI workflow

Design a checklist for a Java 25 service running on Linux and Windows, with a JNI load at startup and an FFM downcall in a rarely used feature. Specify:

- Static scanning tool and runtime flags.
- Per-module granting approach.
- Two test scenarios that must be triggered.
- How to distinguish permission, library load, ABI, and memory safety errors.
- When grants need to be re-audited.

## 13. Concise operational checklist

```text
[ ] Use a supported JDK, verify java --version/vendor
[ ] Inventory JNI System/Runtime.load(Library), native declarations, FFM @Restricted
[ ] Run jnativescan on the right JAR/module path and matching --release
[ ] Run the app with --illegal-native-access=warn under realistic workloads
[ ] Distinguish the module performing library load from the module declaring JNI native methods
[ ] Grant --enable-native-access by module name; avoid ALL-UNNAMED if possible
[ ] Re-run --illegal-native-access=deny in CI/staging
[ ] Test FFM binding/ABI and JNI native library paths/architectures
[ ] Distinguish IllegalCallerException from UnsatisfiedLinkError
[ ] Enable JFR appropriately to observe NativeLibraryLoad/Unload when needed
[ ] Record grants as trust decisions; review on dependency upgrades
[ ] Do not rely long-term on --illegal-native-access=allow/warn
```

## 14. Official sources and newer JDK references

- [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): design of JNI/FFM controls since Java 24, per-module warnings, `--enable-native-access`, and `--illegal-native-access`.
- [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM API standardized in Java 22; dangerous native operations remain `@Restricted`.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms JEP 472 applies from Java 24.
- [Oracle JDK 24 — Restrictions on and Warnings from Accessing Native Code](https://docs.oracle.com/en/java/javase/24/migrate/migrating-jdk-8-later-jdk-releases.html): explains JNI load/binding, native access granting, and migration path.
- [Oracle JDK 27 — Migration Guide: Native Access](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): status through JDK 27, `warn` still default, `deny` to become default in the future.
- [Oracle JDK 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): exact list of restricted FFM methods.
- [Oracle JDK 27 — `java` Launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): syntax for `--enable-native-access` and `--illegal-native-access`.
- [Oracle JDK 24 — `jnativescan`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jnativescan.html): classpath/module path scanning syntax, target release, `--print-native-access`.
- [Oracle JDK 27 — Java Native Interface Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/intro.html): integrity limitations when using JNI.
- [Oracle JDK 27 — `Linker`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html): downcalls/upcalls, ABI, and describing function descriptors.

**Summary:** Java 24 **JEP 472** does not remove JNI or FFM. It places **JNI loading/binding** under the same **native-access permission** and **warning** policy already used for restricted FFM operations. **`--enable-native-access` grants permission per module**, while `--illegal-native-access` determines whether ungranted operations proceed, warn, or are blocked. On **JDK 24–27**, `warn` remains the default, but you should **test `deny` now**, identify the right modules via **`jnativescan` and runtime logs**, grant least privilege, and separately verify native libraries/ABIs to prepare for future JDKs.
