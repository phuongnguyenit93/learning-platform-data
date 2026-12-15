# Choosing the `--illegal-native-access` Mode and Understanding JDK 24 Default Behavior

## 1. Objective: controlling code that crosses Java's safety boundary

Java programs can call C/C++ libraries, OS libraries, or access off-heap memory using the **Java Native Interface (JNI)** and the **Foreign Function & Memory API (FFM)**. These capabilities are essential for database drivers, compression libraries, graphics, cryptography providers, hardware bindings, and many frameworks, but an erroneous native pointer or function declaration can **crash the entire JVM or corrupt memory**, bypassing Java's usual safety guarantees.

Since **JDK 24**, **JEP 472 — Prepare to Restrict the Use of JNI** brings **loading/linking native code via JNI** under the same control mechanism as the **restricted** methods of the FFM API. Two frequently confused flags are:

- **`--enable-native-access=M1,M2,...`**: **explicitly grants permission** to trusted modules to use restricted native operations. For code on the **class path**, use `ALL-UNNAMED`.
- **`--illegal-native-access=allow|warn|deny`**: chooses **the behavior when an ungranted module attempts a restricted native operation**.

This lesson is in the **Native Access** chapter of the **JAVA_VERSION_JAVA24** module, titled **"Choosing the `--illegal-native-access` mode and understanding JDK 24 default behavior."** The goal is not to "silence all warnings," but to **identify the exact modules needing permission, grant least privilege, test with `deny`, and prepare for stricter JDKs**.

> **Currency note, 29/11/2026:** `--illegal-native-access=warn` is the **actual default of JDK 24, 25, 26, and 27** according to Oracle's `java` manuals. A **future JDK release** will switch the default to `deny`, though the documentation **has not named an exact GA release**. Do not claim "Java 27 already defaults to deny." `allow` should only serve as a **temporary fallback** because documentation plans to remove this option as enforcement tightens. The long-term solution remains **`--enable-native-access` per module**.

| Milestone | What to know |
| --- | --- |
| **Before Java 24** | JNI was not uniformly governed like FFM; some restricted FFM interactions had different denial behavior once modules were granted access |
| **Java 24 — JEP 472** | JNI and FFM share the `allow / warn / deny` rules; **defaults to `warn`** |
| **Java 25–27** | `warn` **remains the default**; `--enable-native-access` and `deny` testing still apply |
| **Future JDK release** | `deny` planned to become the default; `allow` scheduled for removal on the roadmap, **no fixed GA milestone yet** |

**`--enable-preview` is not needed** just to use this flag. The FFM API has been standard since Java 22 (JEP 454); native access control in JDK 24 is a **runtime/integrity** change, not preview Java syntax.

After this lesson, you can: (1) pick the right mode; (2) distinguish **permission violations** from **native library failures**; (3) understand **which** module needs permission in JNI and FFM; (4) run a controlled FFM example to observe all three modes; (5) find native-dependent libraries via `jnativescan`/JFR and adopt `deny` safely.

Primary sources: [JEP 472](https://openjdk.org/jeps/472), [Oracle JDK 24 — The `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html), [Oracle JDK 24 — Restricted Methods](https://docs.oracle.com/en/java/javase/24/core/restricted-methods.html), [Oracle JDK 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 2. What does "illegal native access" mean?

An **illegal native access** occurs when **code in a module that has not been granted native access** executes an operation marked by the JDK as a **restricted native operation**. Here "illegal" refers to **per-module authorization**, not that the C library was found to contain malware or that the code will necessarily misbehave.

```mermaid
flowchart TD
    A[Java code needs a native operation] --> B{Has the module enabled native access?}
    B -->|Yes| C[Allow restricted operation]
    B -->|No| D{--illegal-native-access mode?}
    D -->|allow| E[Allow execution, no warning emitted]
    D -->|warn: JDK 24–27 default| F[Allow execution, stderr warning once per module]
    D -->|deny| G[IllegalCallerException, restricted operation blocked]
    C --> H[JNI/FFM and native implementation still carry their own risks]
    E --> H
    F --> H
```

**Distinguish two kinds of checks:**

1. **Permission check**: is the module allowed to invoke the restricted method or bind the native method?
2. **Correctness check**: does the native library exist, do ABI/signatures match, are pointers valid, and are lifetimes/threads safe?

**`--enable-native-access` does not make native code safe**, and **`--illegal-native-access=deny` does not protect you from native bugs** inside an already granted module. JNI/FFM can still corrupt memory if wrong arguments are passed or resources are mismanaged.

### 2.1. Which operations are restricted?

| Mechanism | Example restricted or controlled operations | Risk and check timing |
| --- | --- | --- |
| **JNI — loading libraries** | `System.load(...)`, `System.loadLibrary(...)`, `Runtime.load(...)`, `Runtime.loadLibrary(...)` | Loading can run native initialization/`JNI_OnLoad`; **module calling load** needs native access |
| **JNI — binding** | First call to a `native`-declared method so the JVM links it to a JNI function | Java's type system cannot verify C ABI/signatures; **module declaring the native method** needs native access |
| **FFM — downcall** | `Linker.downcallHandle(...)` | Creates a method handle pointing outside the JVM; a wrong descriptor can crash |
| **FFM — upcall** | `Linker.upcallStub(...)` | Turns a Java callback into a function pointer for native code to invoke |
| **FFM — loading libraries** | `SymbolLookup.libraryLookup(...)` | Loading a library can execute native initialization |
| **FFM — changing memory bounds** | `MemorySegment.reinterpret(...)`, `AddressLayout.withTargetLayout(...)` | Can widen address access bounds or lifetimes beyond what the JVM can prove |
| **FFM — propagating permissions** | `ModuleLayer.Controller.enableNativeAccess(...)` | Grants native access to dynamic modules; the granting operation itself is protected |

This table shows **representative operations**, not a permanently closed list: check `@Restricted` in the **Javadoc of your exact JDK version**. Not every FFM operation requires permission; for instance, creating an arena or using `MemorySegment` to access valid memory within a checked layout does not equate to calling a restricted method.

### 2.2. JNI: permission belongs to the module calling `load` and the module **declaring** `native`

Architectural example:

```text
module app.frontend  --calls-->  module vendor.codec
                                   ├── static { System.loadLibrary("codec"); }
                                   └── public static native int transform(...);
```

In this example, if both `System.loadLibrary` and the `native` declaration live in `vendor.codec`, **`vendor.codec`** needs native access. **`app.frontend` does not automatically need native access just because it calls a public `native`-declared method in another module**. If `app.frontend` also has its own `System.loadLibrary(...)` call, then it needs permission too.

This is a key difference from assuming "granting the main module is enough." With FFM, the **module calling the restricted method** needs native access, even though classes like `Linker`/`MemorySegment` reside in `java.base`.

### 2.3. When do warnings appear?

On JDK 24 under `warn`:

- Ungranted library **loading** can warn immediately when `System.loadLibrary`/`Runtime.loadLibrary` is called.
- **Native method binding** happens **the first time the native method is called**, not when the JVM merely reads the `native` declaration in the class file. If the module lacks permission upon first binding, the JVM can warn.
- **FFM restricted methods** are checked when code invokes the restricted method.
- JEP 472 specifies **at most one warning per module per JVM run**. Absence of warnings **does not prove** the whole application uses no JNI/FFM: the module may already be granted, the code path may not have run yet, or `allow` may be enabled.

Warnings go to **stderr**, not necessarily through a logging framework. They describe the call path or module needing `--enable-native-access` and note the future policy change; exact wording depends on the JVM build. **Do not filter/mute stderr and treat the issue as resolved.**

## 3. Choosing `allow`, `warn`, or `deny` for the right purpose

### 3.1. JDK 24 behavior matrix

| Mode | Module **not granted** native access | Emits warning? | Use case |
| --- | --- | --- | --- |
| **`allow`** | Allows restricted native operation | **No** | **Short-term compatibility** while config cannot yet be fixed; not a new default to pick |
| **`warn`** | Allows restricted native operation | **Yes**, at most one warning/module | **JDK 24–27 default**, discovering native dependencies during testing/runs |
| **`deny`** | **Rejects**, throws `IllegalCallerException` | No need to rely on warnings to detect gaps | **Testing readiness for future JDKs**, strict deployment once right modules are granted |

**Important:** All three modes only determine the response for **ungranted modules**. For modules already granted via `--enable-native-access`, authorized restricted operations **are not blocked by `deny`**.

### 3.2. Complementary flags, not substitutes for one another

```bash
# Not recommended long-term: lets every ungranted module call native code.
java --illegal-native-access=allow -jar app.jar

# JDK 24 default: runs but warns if a module is not yet permitted.
java --illegal-native-access=warn -jar app.jar

# Fail-fast when permission is missing: suitable for CI/integration tests after granting needed access.
java --illegal-native-access=deny -jar app.jar

# Valid pattern for classpath apps using native code: grant + deny all other modules.
java --enable-native-access=ALL-UNNAMED --illegal-native-access=deny -jar app.jar
```

**The last pair is not always optimal:** `ALL-UNNAMED` grants permission to **all code in unnamed modules/class path**, including third-party dependencies that do not need native access. If possible, **place native components on the module path** and grant only **specific named modules**. That applies the principle of *least privilege* to the extent the JVM can enforce it.

### 3.3. When to choose each mode?

- **`warn`:** use when evaluating legacy applications on JDK 24–27 to gather warnings without immediate disruption. Appropriate for discovery, **not a completed migration state**.
- **`deny`:** use in CI and **production-like staging**, paired with `--enable-native-access` solely for needed modules. Once all tests/release gates pass, you can proactively use it in production so you are not surprised when the JDK changes its default.
- **`allow`:** only a **temporary measure with documented risk and removal deadline**, e.g., when a dependency lacks a compatible version while impacts are isolated. Not recommended to hide issues in new applications.

**Do not guess the year the default changes:** the **JDK 27** Oracle `java` manual still documents `warn` as default and `deny` as the future default. Plans can shift; check the release notes **of the version you plan to upgrade to**.

## 4. Granting native access: named modules vs. class path

### 4.1. Applications on the class path / `-jar`

Code run from the class path or a JAR launched via `java -jar` usually resides in an **unnamed module**. There is no individual module name to grant access to one specific JAR. Syntax:

```bash
java --enable-native-access=ALL-UNNAMED --illegal-native-access=deny -cp "app.jar:lib/*" com.example.Main
```

On Windows, use `;` instead of `:` in the class path: `-cp "app.jar;lib/*"`. This command example **applies only when class `com.example.Main` exists**, not the lab file below. If the app uses `-jar`, pass `-jar app.jar` instead of `-cp ... com.example.Main`.

**Scope:** `ALL-UNNAMED` grants permission to all unnamed modules, not named modules. If a third-party library is already on the module path under the name `vendor.codec`, granting `ALL-UNNAMED` **does not grant `vendor.codec`**.

### 4.2. Applications with module names

Once the modules needing permission are known, pass a comma-separated list:

```bash
java --module-path "app-modules" \
     --enable-native-access=vendor.codec,app.nativebridge \
     --illegal-native-access=deny \
     --module app.main/com.example.Main
```

In this example:

- **`vendor.codec`, `app.nativebridge`** are **hypothetical module names** solely illustrating configuration.
- **`app.main`** does not automatically need permission just for being the main module.
- If a vendor renames a module, moves a library from module path back to class path, or uses a shaded/uber-JAR, re-audit the permissions.

Even an **automatic module** (a JAR without `module-info.class` placed on the module path) has a **module name**. This can allow narrower grants than `ALL-UNNAMED` during migration. Use `jar --describe-module --file vendor.jar` or inspect module resolution to get the **actual name**, rather than guessing from the filename when manifest `Automatic-Module-Name` overrides it.

### 4.3. Configuration options outside the `java` command

In complex launcher/container setups, Oracle supports several methods:

| Method | Example | When to use |
| --- | --- | --- |
| JVM command line | `--enable-native-access=vendor.codec` | **Preferred** when managing startup flags explicitly |
| `JDK_JAVA_OPTIONS` | `JDK_JAVA_OPTIONS="--enable-native-access=ALL-UNNAMED --illegal-native-access=deny"` | CI/container launchers needing option injection; note every Java process sees the env var |
| Java argument file | `java @native-options.args -jar app.jar` | Startup scripts with many flags, easy to keep under version control |
| Executable JAR manifest | `Enable-Native-Access: ALL-UNNAMED` | Only **`ALL-UNNAMED`** is supported in this manifest field; limits least privilege |
| `jlink` runtime image | `--add-options` plugin | Building custom runtimes with startup options matching deployment policy |
| Dynamic module layer | `ModuleLayer.Controller.enableNativeAccess(module)` | Infrastructure creating dynamic module layers; **the granting call itself is restricted** |

**Do not** treat the manifest as a general way to allow `Enable-Native-Access: vendor.codec`: JEP 472 restricts that manifest field to **`ALL-UNNAMED`**. For named modules, prefer deployment JVM options or launcher configuration.

**Do not substitute `--add-opens`, `--add-exports`, `--enable-preview`, or `--illegal-access`.** Those options govern other concerns (reflection/package encapsulation, preview APIs, or legacy policies); they **do not grant native access**.

## 5. Java 24 lab: observing the three modes with FFM without a C compiler

So learners can verify immediately on **JDK 24**, we use an FFM operation marked `restricted` without **calling any arbitrary native library**. We simply allocate **8 bytes** in `Arena.ofConfined()` and call `MemorySegment.reinterpret(8)` **keeping the exact same size**, without expanding the address range or reading out of bounds.

> **Why is this a controlled demonstration?** `MemorySegment.reinterpret(...)` is a restricted method because in general it can create an alias with unsafe bounds. Here, the alias retains the **same size and same scope**, and accesses only valid byte offsets. The purpose is to observe the **permission check**, not to teach arbitrary memory access tricks.

Create `NativeAccessModes24.java`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class NativeAccessModes24 {
    public static void main(String[] args) {
        Module caller = NativeAccessModes24.class.getModule();
        System.out.printf("module=%s, nativeAccessEnabled=%s%n",
                caller.isNamed() ? caller.getName() : "ALL-UNNAMED",
                caller.isNativeAccessEnabled());

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment original = arena.allocate(ValueLayout.JAVA_LONG);

            // Restricted FFM call: alias has the same 8-byte size;
            // does NOT widen address range or access out of bounds.
            MemorySegment alias = original.reinterpret(original.byteSize());

            alias.set(ValueLayout.JAVA_LONG, 0, 42L);
            System.out.println("result=" + alias.get(ValueLayout.JAVA_LONG, 0));
        }
    }
}
```

Compile with **JDK 24**, no preview flags required:

```bash
java --version
javac --version
javac --release 24 NativeAccessModes24.java
```

### 5.1. Test 1 — JDK 24 default: `warn`

```bash
java NativeAccessModes24
```

Expected:

```text
module=ALL-UNNAMED, nativeAccessEnabled=false
result=42
```

In addition to stdout lines, the JVM **may print a warning to stderr** referencing `MemorySegment.reinterpret`, the unnamed module, and suggesting `--enable-native-access=ALL-UNNAMED`. **Do not match exact warning text** in unit tests, as wording varies by release/build. What matters is that the restricted operation **still succeeds** in `warn` mode.

### 5.2. Test 2 — Explicitly choosing `allow`

```bash
java --illegal-native-access=allow NativeAccessModes24
```

Expect the program output to still print `result=42` but with **no native access restriction warning**. `caller.isNativeAccessEnabled()` remains `false`: `allow` only tells the JVM to **ignore violations in the current mode**, not grant capability to the unnamed module. That explains why **`allow` is not a substitute for `--enable-native-access`**.

### 5.3. Test 3 — Strict check with `deny`

```bash
java --illegal-native-access=deny NativeAccessModes24
```

Expected: `reinterpret` is rejected with **`java.lang.IllegalCallerException`** and the program exits with a non-zero exit code; **it does not print `result=42`**. This is the desired outcome in a negative test: the configuration has not granted native access to the class path.

```text
module=ALL-UNNAMED, nativeAccessEnabled=false
Exception in thread "main" java.lang.IllegalCallerException: ...
```

**Do not** catch `IllegalCallerException` and silently proceed along an unprotected native path. In a test harness, you may catch it at an outer layer to report misconfiguration and abort; in production, add the grant to the right module.

### 5.4. Test 4 — Explicitly granting permission while keeping `deny`

```bash
java --enable-native-access=ALL-UNNAMED --illegal-native-access=deny NativeAccessModes24
```

Expected:

```text
module=ALL-UNNAMED, nativeAccessEnabled=true
result=42
```

This is the **right configuration pattern for testing**: a granted module can invoke restricted methods, while any other ungranted module will still be rejected. `isNativeAccessEnabled()` reflects **actual native access permission**, not overall safety or correctness of memory usage.

### 5.5. Summary of the four runs

| Run | Unnamed module permission | Mode | Outcome of `reinterpret` | Native access warning |
| --- | --- | --- | --- | --- |
| `java NativeAccessModes24` | Ungranted | Default `warn` | Succeeds | May show first warning |
| `--illegal-native-access=allow` | Ungranted | `allow` | Succeeds | None |
| `--illegal-native-access=deny` | Ungranted | `deny` | **`IllegalCallerException`** | No warning needed |
| `--enable-native-access=ALL-UNNAMED --illegal-native-access=deny` | **Granted** | `deny` | Succeeds | None |

**Testing on JDK 25–27:** this source continues to use standard FFM APIs. Compile with `javac NativeAccessModes24.java` on the target JDK and keep the same four commands; per JDK 27 documentation, `warn` remains the default. Specific messages and native access policy details can evolve; consult `Javadoc`/`java --help` of your real version.

## 6. Named module example: granting only the module needing FFM

The previous section used `ALL-UNNAMED` because the code was on the class path. When building an **explicit module**, we can use a specific module name, narrowing the permission scope.

Create the source tree:

```text
src/
└── native.demo/
    ├── module-info.java
    └── demo/
        └── NativeProbe.java
```

File `src/native.demo/module-info.java`:

```java
module native.demo {
}
```

File `src/native.demo/demo/NativeProbe.java`:

```java
package demo;

import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

public class NativeProbe {
    public static void main(String[] args) {
        Module current = NativeProbe.class.getModule();
        System.out.println("module=" + current.getName());
        System.out.println("enabled=" + current.isNativeAccessEnabled());

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(8);
            // Restricted, though preserving the same valid 8 bytes.
            MemorySegment alias = segment.reinterpret(8);
            System.out.println("size=" + alias.byteSize());
        }
    }
}
```

Run on **JDK 24** with the commands below from the directory containing `src`. `requires java.base;` is unnecessary in the descriptor because JPMS makes every module read `java.base` by default.

```bash
javac --release 24 --module-source-path src -d mods -m native.demo

# Verify missing permission: fails with IllegalCallerException.
java --module-path mods --illegal-native-access=deny \
     --module native.demo/demo.NativeProbe

# Grant only native.demo; succeeds.
java --module-path mods \
     --enable-native-access=native.demo \
     --illegal-native-access=deny \
     --module native.demo/demo.NativeProbe
```

Data output from the second (granted) command:

```text
module=native.demo
enabled=true
size=8
```

Trailing `\` characters are **Bash** line continuations; in PowerShell, place all flags on a single line. `javac` creates the `mods` directory if needed per compiler/module output rules; ensure write permissions and avoid reusing a directory belonging to another build.

**Why use named modules?** As the project grows, only `native.demo` is permitted to invoke restricted methods, rather than every JAR on the class path. If a native library sits in an **automatic module**, you can also pin/check its actual module name and grant just that name without rewriting the entire JAR to add `module-info.java`.

## 7. JNI: do not confuse `System.loadLibrary` with calling `native`

In JNI, two points can require permissions separately. Illustrative code structure of a wrapper **for design demonstration only**, **not runnable without a real native library**:

```java
package vendor.codec;

public final class NativeCodec {
    static {
        System.loadLibrary("codec");  // RESTRICTED library loading
    }

    public static native int checksum(byte[] payload);
    // Binding happens when the native method is first called.
}
```

**Note:** This snippet is illustrative only. To run real JNI, you need a `codec` library built for the right OS/architecture with exported native functions matching the Java/JNI signature. The example **does not** provide binaries/C source and does not recommend downloading `codec.dll`/`libcodec.so` files from the Internet to test.

In JDK 24:

1. When module `vendor.codec` **calls `System.loadLibrary`**, the calling module needs native access, because loading can execute native initialization code.
2. When `NativeCodec.checksum(...)` is first called, the JVM performs **binding** to the native function. The module **declaring `checksum`** needs native access.
3. If another module `app.main` only calls `NativeCodec.checksum(...)` without loading the library itself or declaring native methods, `app.main` itself **does not necessarily need** permission.
4. Having `--enable-native-access=vendor.codec` does not guarantee the library exists on disk, has the right ABI, or is bug-free. If the library cannot be found, the JVM can throw **`UnsatisfiedLinkError`**, which differs from **`IllegalCallerException`** for permissions.

**The "native method bound" warning occurs only on first binding**, not repeatedly on every call to `checksum`. Therefore, observing a single warning tells you nothing about how many times that native method is called or how much CPU it consumes.

### 7.1. Where are JNI and FFM governed uniformly?

JEP 472 brings JNI **library loading** and **native linking/binding** under the same `--enable-native-access`/`--illegal-native-access` mechanism as FFM restricted methods. That **does not** turn all of JNI into FFM, nor give the two APIs identical data types or ownership semantics.

**Migration detail:** Before JDK 24, once some modules were passed to `--enable-native-access`, restricted FFM calls from other modules could throw `IllegalCallerException` rather than warn. Starting in JDK 24, **default `warn` unifies JNI and FFM**, so adding `--enable-native-access=M` **does not automatically flip other modules to deny**. To enforce a strict policy, pass:

```bash
java --enable-native-access=M --illegal-native-access=deny ...
```

`M` is an actual module name, not a special token resolved automatically by the JVM. This syntax is an **illustrative template**; replace it with real module names and a valid launcher command.

## 8. Discovering native dependencies with `jnativescan` and runtime observation

### 8.1. `jnativescan`: static analysis of libraries before execution

JDK 24 includes **`jnativescan`**, which finds references to restricted methods and `native`-declared methods in JARs. This step is very helpful for building a list of modules requiring permissions when third-party libraries do not document them clearly.

Examples with actual application JARs:

```bash
# Analyze all JARs on the class path; classes belong to ALL-UNNAMED.
jnativescan --class-path app.jar
jnativescan --class-path app.jar --print-native-access

# Place dependency JARs on the module path and scan from a root module.
jnativescan --module-path "mlib" --add-modules app.main
jnativescan --module-path "mlib" --add-modules app.main \
            --print-native-access

# Specify target release when analyzing across JDKs/multi-release JARs.
jnativescan --class-path app.jar --release 24
```

**`app.jar`, `mlib`, and `app.main` are placeholders only.** For the `NativeAccessModes24.java` lab in section 5, you must **package it into a JAR** before running `jnativescan --class-path`; `jnativescan` takes JARs/module paths, **it is not a command for scanning a single `.java` file**.

When `--print-native-access` is added, output may show module names or `ALL-UNNAMED`; do not treat it as a list where "granting everything is automatically safe." Read the detailed tree, verify which methods are truly used, and check if safer Java APIs can replace them.

**Static analysis limits:** `jnativescan` cannot guarantee finding every execution path through reflection, dynamic class loading, bytecode generation, JNI side effects, or native libraries invoked in ways not visible in scanned JARs. Pair it with **integration tests covering critical paths** and runtime observation.

### 8.2. JFR monitoring of library loads/unloads

JDK Flight Recorder provides the events:

- **`jdk.NativeLibraryLoad`**
- **`jdk.NativeLibraryUnload`**

Example for an existing application:

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -XX:StartFlightRecording=filename=native-access.jfr,settings=profile,dumponexit=true \
     -jar app.jar

jfr print --events jdk.NativeLibraryLoad,jdk.NativeLibraryUnload native-access.jfr
```

**Limitations:** JFR reflects only events that were enabled and occurred **during the recording**. Having no events does not mean there is no JNI/FFM; a native library may have loaded before recording started, or the code path may not have run. If the program loads no libraries at all, do not expect an event simply because it calls `MemorySegment.reinterpret`. JFR does not replace source analysis, dependency inventories, or native library security reviews.

JFR files can hold sensitive app metadata/paths; secure and delete them according to your observability retention policies.

### 8.3. Log warnings are useful but insufficient

In `warn` mode, the JVM emits **at most one warning per module**. To investigate:

1. Capture stderr properly and **do not strip JNI/FFM warnings**.
2. Read the module name cited in the warning; that points to the right target for `--enable-native-access`.
3. Cross-check against `jnativescan --print-native-access`, vendor documentation, and the dependency tree.
4. Re-run with `deny` in staging, exercising load/FFM paths that often trigger only under real traffic.
5. Once you have the minimal list, verify again that startup configurations **do not sneak in `allow`** via scripts or environment variables.

## 9. When do errors other than `IllegalCallerException` occur?

| Symptom | Common meaning | Action to take |
| --- | --- | --- |
| `IllegalCallerException` under `--illegal-native-access=deny` | Restricted call lacked permission on the right module | Grant native access to the **caller module** (FFM/load) or **declaring module** of the JNI native method |
| `UnsatisfiedLinkError: no codec in java.library.path` | Library not found or failed to load | Check packaging, OS/CPU, `java.library.path`, and native dependencies |
| `UnsatisfiedLinkError` when calling a native method | JNI symbol missing / ABI mismatch | Check native build, function name/signature, and native library version |
| JVM crash / `hs_err_pid*.log` | Native code / FFM layout likely caused a fatal fault | Investigate native stack, ABI, memory lifetimes, driver/HSM; **do not treat granting as a fix** |
| Warning printed at `System.loadLibrary` but not per native method | **One warning per module**; binding may not emit an extra warning | Do not assume JNI native methods are never called |
| No warnings seen, yet native code runs | Already granted, running `allow`, or warning fired earlier | Print `Module.isNativeAccessEnabled()`, check startup flags, revert to `deny` |
| `--enable-native-access=ALL-UNNAMED` does not rescue a named module | Permission only covers unnamed modules | Find exact module name and grant explicitly |
| `--enable-native-access=app.main` does not rescue JNI in a dependency | Native method is **declared** in another module | Grant the library module declaring the native method |
| `--add-opens` does not fix the error | Using reflection access instead of native access | Use `--enable-native-access` on the right module |
| `jnativescan` reports nothing, yet runtime warns | Scan path missing dependencies/dynamic behavior, or wrong release | Scan full JAR/module paths, add runtime tests/JFR |
| Using `--illegal-native-access=allow` makes permission errors vanish | Mode merely **disables blocking/warnings**, does not fix policy | Identify modules and migrate to `enable + deny` |
| Java 27 still warns instead of failing by default | **Expected:** default mode is still `warn` in JDK 27 | Set `deny` in tests; do not wait for the JDK to change defaults |

**Note on FFM exceptions:** An authorized restricted call can still throw `IllegalArgumentException`, `IllegalStateException`, `IndexOutOfBoundsException`, or other exceptions due to layouts, arena scopes, and bounds. **Do not** respond to every FFM error by adding `--enable-native-access`.

## 10. Choosing a policy for each application category

| Context | Current recommendation | Rationale |
| --- | --- | --- |
| App does not use JNI/FFM restricted APIs | `--illegal-native-access=deny` in tests | Detects new dependencies silently introducing native access; grants nothing unconditionally |
| Classpath app requiring JNI/FFM | `--enable-native-access=ALL-UNNAMED --illegal-native-access=deny` after audit | Compatible with unnamed modules, though permission scope is broad |
| Modularized app; dedicated library uses native | `--enable-native-access=vendor.codec --illegal-native-access=deny` | **Least privilege** per module, avoids exposing whole class path |
| Legacy app where native-using modules are unknown | Start with `warn`, run `jnativescan`, and test workflows | Discovers dependencies without immediately disrupting service |
| Incompatible dependency needing temporary uptime | `allow` if unavoidable, with review/rollback/timebox | Purely a **temporary waiver**, masks warnings and is unsustainable |
| Custom runtime image from `jlink` | Bake options into launcher/image and verify under `deny` | Must control JVM options in the shipped artifact |
| High-compliance environments | Named-module grants, native binary supply chain control, and `deny` | JVM permission is one layer; does not replace sandboxing, signing, updates, and auditing |

### 10.1. A low-risk migration roadmap

1. **Inventory** JDK vendor/release, native/JNI/FFM libraries, and actual module/class paths. Do not inspect only the main class source.
2. **Run `jnativescan`** across all JARs and modules. Classify native methods and restricted FFM calls, checking if any library can be dropped.
3. **Run in `warn` mode** in integration/staging with representative traffic to collect JVM diagnostics; save stderr/JFR.
4. **Build the list of modules needing permission**: exactly where restricted operations are called or JNI native methods are declared. Avoid granting the main module mechanically.
5. **Switch to `--enable-native-access=<modules> --illegal-native-access=deny`** in CI/staging; test startup, normal requests, error flows, and shutdown/restart.
6. **Test across OS/CPU targets**: Linux/Windows/macOS, x64/ARM as supported by the project; native library builds can differ.
7. **Canary and rollback** in production with the tested policy, watching `IllegalCallerException`, `UnsatisfiedLinkError`, JVM crashes, and latencies.
8. **Keep deny in release gates** so a new dependency cannot introduce native operations without review.

Do not let policies drift silently across environments: CI using `deny` while production quietly enables `allow` hides missing permissions and causes sudden failures on the next JDK upgrade.

## 11. Why is this change still worth learning on newer JDKs?

JDK 24 brings many changes such as Stream Gatherers, the Class-File API, virtual thread improvements, AOT, and ML-KEM/ML-DSA. However, **native access control** belongs to Java's **Integrity by Default** initiative: actions capable of breaching JVM boundaries must be **explicitly approved** by the application/operator.

Cross-version observations:

- **FFM has been a standard API since Java 22**, yet **specific operations remain restricted**: a standard API **does not mean no native access is needed**.
- **JDK 24 JEP 472** unifies warnings/controls for JNI and FFM; unrelated actions such as reflection, creating virtual threads, handling records, or `String` operations do not require native permission.
- **JDK 25/26/27** continue granting via `--enable-native-access` and defaulting to `warn`. Do not dismiss warnings as "legacy noise" to silence just because you run a newer JDK.
- A **future JDK** will adopt `deny` by default; since **no firm GA date exists in current docs**, run `deny` proactively rather than inventing a milestone.
- Standardizing `Native Access` **does not magically make JNI calls to arbitrary addresses safe**. Verifying ABIs, lifetimes, concurrency, and native binary provenance remains the application's responsibility.

**Specifically:** `--illegal-native-access` **differs** from `--illegal-access` in older JDKs and **differs** from `--illegal-final-field-mutation` in newer JDKs. They are not interchangeable just because their names look similar. When upgrading, check `java --help` and the exact release's documentation.

## 12. Pre-release decision checklist

1. **Right version:** Java 24 JEP 472 defaults to `warn`; JDK 25–27 remain `warn`. Future `deny` has no fixed GA milestone yet.
2. **Know both flags:** `--enable-native-access` grants permission; `--illegal-native-access` picks the response **when permission is missing**.
3. **Pick the mode:** `warn` for discovery, `deny` for testing/enforcing policy, `allow` strictly for temporary compatibility.
4. **Identify operations:** JNI `System.loadLibrary/Runtime.loadLibrary`, first binding of `native`; FFM `downcallHandle`, `libraryLookup`, `reinterpret`, and other restricted methods.
5. **Grant the right module:** FFM/load caller → module calling restricted method; JNI binding → module **declaring** the native method.
6. **Classpath vs. module path:** `ALL-UNNAMED` is broad; named modules enable least privilege. Verify automatic module names when using legacy JARs.
7. **Avoid wrong flags:** `--add-opens`, `--enable-preview`, and `--illegal-access` do not substitute for `enable-native-access`.
8. **Scan and observe:** `jnativescan`/`--print-native-access`, stderr warnings, JFR library events, and integration tests exercising real code paths.
9. **Run `deny` in CI:** grant the right modules and never silently catch/swallow `IllegalCallerException`.
10. **Check native risks:** trusted library provenance, matching ABI/platform, memory/thread management, JVM crash alerts, and rollback plan.
11. **Pin startup options:** identical module names/flags across scripts, containers, custom runtime images, and production deployments.
12. **Re-evaluate on JDK upgrades:** check `java --help` and release notes before changing modes or removing `allow`.

## 13. Official docs and versioned sources

1. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): changes in **Java 24**, restrictions on library loading/native method binding, `allow`/`warn`/`deny` modes, and the native control roadmap.
2. [Oracle Java 24 — `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): describes `--enable-native-access`, `--illegal-native-access`, default `warn`, and planned `deny`.
3. [Oracle JDK 24 — Restricted Methods](https://docs.oracle.com/en/java/javase/24/core/restricted-methods.html): list of FFM restricted methods, per-module/class path grant options, `ModuleLayer.Controller`, and manifest.
4. [Oracle JDK 24 — Migration Guide: Restrictions on Native Access](https://docs.oracle.com/en/java/javase/24/migrate/migrating-jdk-8-later-jdk-releases.html): JNI `System/Runtime.load`, `native` declarations, JFR, and migration guidance.
5. [Oracle JDK 24 — `MemorySegment.reinterpret` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/MemorySegment.html): a restricted FFM method to reproduce `warn`/`deny` safely in a controlled manner.
6. [Oracle JDK 24 — `jnativescan` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jnativescan.html): `--class-path`, `--module-path`, `--add-modules`, `--print-native-access`, and `--release`.
7. [Oracle JDK 24 — `Module.isNativeAccessEnabled`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Module.html): how to inspect module permission directly.
8. [Oracle Java 27 — `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html), [Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): confirms **JDK 27 still defaults to `warn`**, retaining the same permission model.
9. [Inside Java — Quality Outreach Heads-up: JDK 24 Prepares Restricted Native Access](https://inside.java/2024/12/09/quality-heads-up/): practical recommendation **`--enable-native-access=<modules> --illegal-native-access=deny`** and the value of `jnativescan`/JFR.
10. [Inside Java — The Peaceful and Bright Future of Integrity by Default](https://inside.java/2025/01/03/evolving-default-integrity/): context behind Integrity by Default and the purpose of native warnings.
