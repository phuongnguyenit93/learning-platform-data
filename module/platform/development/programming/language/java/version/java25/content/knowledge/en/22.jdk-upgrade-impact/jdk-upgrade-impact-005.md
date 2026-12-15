# Evaluating JNI, Native Access, Agents, and Native Libraries When Migrating JDKs

## 1. Why Can a JDK Upgrade Expose Issues in Native Code?

A Java application may run stably for years while still depending on components outside the JVM: C/C++ libraries, drivers, device SDKs, image-processing libraries, encryption, compression, databases, profilers, or monitoring agents. These components have lifecycles and compatibility conditions distinct from Java bytecode. Changing the JDK does not recompile native libraries, verify their ABI, or guarantee an older agent understands new class-file structures.

When moving to Java 25, one change must be included in the upgrade plan: **JEP 472 — Prepare to Restrict the Use of JNI**. Starting in JDK 24, risky JNI operations such as loading a native library and first-time binding of a `native` method are classified under restricted native access. If a module has not been granted native access, the JVM still allows the operation by default while emitting a warning. The goal is to help applications prepare for a future JDK that may deny those operations by default.

Another change to treat separately is **JEP 451 — Prepare to Disallow the Dynamic Loading of Agents**. When a tool loads a Java agent into a running JVM via the attach mechanism, HotSpot emits a warning. Loading an agent at startup with `-javaagent` follows its own workflow and is unaffected by this dynamic attach warning.

The lesson **Evaluating JNI, Native Access, Agents, and Native Libraries When Migrating JDKs** belongs to the **Upgrade Impact** chapter of the **JAVA_VERSION_JAVA25** course. The course focuses on Java 25 capabilities relevant to modern development, such as compact source files, module imports, flexible constructor bodies, `ScopedValue`, the KDF API, AOT cache, and JFR. This lesson helps you inventory native dependencies, forecast JDK upgrade failures, test native access permissions, and decide which parts should remain on JNI versus gradually migrating to the Foreign Function and Memory API (FFM).

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish JNI, FFM, Java agents, and native JVMTI agents.
2. Identify operations affected by native access restrictions in JDK 24 and later.
3. Use `jnativescan` to locate restricted methods and `native` declarations in JARs.
4. Configure `--enable-native-access` per module and test with `--illegal-native-access=deny`.
5. Verify native library compatibility by OS, CPU architecture, ABI, and dependencies.
6. Evaluate startup agents versus dynamically loaded agents.
7. Use JFR to observe native library load/unload events.
8. Plan testing, rollout, and rollback when upgrading a JDK.

> **Version scope:** JEP 472 was integrated in JDK 24; Java 25 continues this warning policy. Current Java 27 documentation still lists `warn` as the default and `deny` as the mode planned for a future JDK. Do not assume upgrading from Java 25 to Java 26/27 has already switched the default to `deny`; verify against the exact vendor/build documentation and test `deny` mode right in the pipeline.

## 2. Distinguishing Native Integration Layers

The concepts below are often grouped under “native integration”, yet their loading mechanisms, permissions, and risks differ.

| Component | Purpose | How It Loads/Starts | Key Change to Watch |
|---|---|---|---|
| JNI | Java calls native functions and native code calls back into the JVM | `System.loadLibrary`, `System.load`, `native` declarations | JEP 472 requires preparing native access |
| FFM | Java calls foreign functions and accesses foreign memory via standard APIs | `SymbolLookup`, `Linker`, `Arena` | Restricted methods also require native access |
| Java agent | Instruments bytecode, monitors, or alters application behavior | `-javaagent` or Attach API | JEP 451 warns on dynamic agent loading |
| Native JVMTI agent | Monitors or intercepts the JVM at the native layer | `-agentlib` or `-agentpath` | Check ABI, JVMTI version, and per-platform binaries |
| Regular native library | Supplies algorithms or services for JNI/FFM | Loaded by JNI/FFM or agents | Check architecture, ABI, loader, and dependencies |

An application may use multiple layers simultaneously. For instance, an APM agent is a Java agent, that agent may load a native profiler, and the main application uses JNI to call an image-processing library. When investigating errors, pinpoint which layer produced the warning or load failure.

### 2.1. JNI and FFM

JNI is the long-standing standard interface between the JVM and native code. JNI remains a valid choice for existing systems, particularly when a native library makes heavy callbacks into Java, relies on a mature JNI framework, or has well-tested integration.

The FFM API was finalized in JDK 22 (JEP 454). For new development, FFM is usually the option to evaluate first because it provides `Linker`, `SymbolLookup`, `FunctionDescriptor`, `MemorySegment`, and `Arena` without writing intermediate C/C++ glue just to call C functions. FFM still has restricted methods, so it still requires granting native access to the proper modules.

### 2.2. Java Agents and Native Agents

A Java agent executes bytecode inside the JVM and uses `java.lang.instrument.Instrumentation` to transform classes. A native JVMTI agent is a native library loaded by the JVM operating through the JVMTI interface. One agent product may combine both layers.

`--enable-native-access` and `-XX:+EnableDynamicAgentLoading` address two separate issues. Do not use one flag in place of the other.

## 3. JEP 472: How Does Native Access Change?

### 3.1. Affected JNI Operations

JDK 24 and newer apply native access restrictions to JNI in these primary cases:

- Calling `System.loadLibrary(String)`.
- Calling `System.load(String)`.
- Calling `Runtime.loadLibrary(String)`.
- Calling `Runtime.load(String)`.
- First-time binding of a method declared with the `native` keyword.

Loading a library can execute arbitrary code immediately during library initialization or inside `JNI_OnLoad`. Linking a native method is also sensitive because the JVM cannot verify that the native function matches the declared Java signature.

For FFM, restricted methods include operations such as `SymbolLookup.libraryLookup(...)`, `Linker.downcallHandle(...)`, `Linker.upcallStub(...)`, and `MemorySegment.reinterpret(...)`. The complete list is documented in the target JDK's Restricted Methods specification.

### 3.2. When Do Warnings Appear?

If a module performs a restricted operation without having been granted native access, the default `warn` mode allows the operation to proceed and emits a warning on the first occurrence for that module. Because warnings are capped per module, an application may see only a single warning despite many subsequent calls.

Two sites must be distinguished:

- For `System.loadLibrary` or `System.load`, the warning relates to the module containing the code calling the library-loading method.
- For a `native` method, the warning appears when the native method is bound for the first time and relates to the module declaring the `native` method.

Accordingly, if one module calls `System.loadLibrary` and another module declares the `native` method, both modules must be audited.

### 3.3. Three Handling Modes

| Value | Behavior | Usage |
|---|---|---|
| `allow` | Allows unauthorized native access without warning | Use only as a short-term transitional measure during investigation |
| `warn` | Allows execution and warns once per module | Default in JDK 24, 25, and JDK 27 documentation |
| `deny` | Throws `IllegalCallerException` when an ungranted module performs a restricted operation | Test mode to catch missing configuration before upgrading JDK |

`--illegal-native-access` is a transitional tool for observation and preparation. Current JDK documentation notes that this option will be removed in a future release; `deny` is planned to become the default. Therefore, the operational goal is to grant explicit access to the exact modules and confirm the application passes under `deny` mode.

## 4. Finding JNI and FFM Usage with `jnativescan`

### 4.1. What Does `jnativescan` Do?

The JDK provides `jnativescan` to statically analyze JARs on the class path or module path. The tool can report:

- Methods referencing restricted methods, such as `System.loadLibrary` or FFM restricted methods.
- Methods declared with the `native` keyword.
- Associated JARs, classes, methods, and modules.
- The list of modules requiring native access via `--print-native-access`.

This tool helps locate sites to audit before running the application on a new JDK.

### 4.2. Scanning JARs on the Class Path

Example when the application and dependencies are on the class path:

```bash
jnativescan --class-path "app.jar;lib-a.jar;lib-b.jar" --release 25
```

On Windows, the class path separator is a semicolon. On Linux/macOS, use a colon:

```bash
jnativescan --class-path "app.jar:lib-a.jar:lib-b.jar" --release 25
```

`--release 25` tells the scanner to evaluate restricted methods and class files matching the target runtime. For multi-release JARs, this option also determines which class-file version is scanned.

You can retrieve the list of modules needing native access:

```bash
jnativescan --class-path "app.jar;lib-a.jar;lib-b.jar" --release 25 --print-native-access
```

If the result is `ALL-UNNAMED`, native functionality exists on the class path. That does not mean every dependency needs permission; inspect the tree output to locate the exact JARs and methods.

### 4.3. Scanning the Module Path

For modular applications:

```bash
jnativescan --module-path "mods;lib" --add-modules com.example.application --release 25
```

The scanner examines the specified root modules together with their dependent modules. If modules use service providers, modules supplying those services can also be included in the scan.

Use the exact module path and root module configuration matching the runtime environment. Omitting modules or dependencies yields an incomplete report.

### 4.4. Limitations of Static Analysis

`jnativescan` analyzes bytecode inside JARs. It does not inspect the contents of `.so`, `.dll`, or `.dylib` files, verify ABIs, confirm whether a native library loads on the target host, or replace runtime testing.

Behaviors driven by dynamic configuration, reflection, plugins, or class loaders may appear only when the application runs. Therefore, combine:

1. `jnativescan` to locate static references.
2. JFR to observe which libraries actually load/unload.
3. Application logs and OS loader diagnostics to inspect dependencies.
4. Integration tests on every deployment OS/CPU architecture.

## 5. Granting Properly Scoped Native Access

### 5.1. Class-Path Applications

If code needing native access resides in the unnamed module on the class path, use:

```bash
java --enable-native-access=ALL-UNNAMED -jar app.jar
```

This configuration grants native access to all code on the class path. It is a compatibility option when dependencies cannot yet be modularized, though its permission scope is broad.

### 5.2. Module-Path Applications

If module `com.example.nativebridge` calls restricted methods or declares `native` methods, grant permission specifically:

```bash
java --enable-native-access=com.example.nativebridge --module-path mods --module com.example.application/com.example.Main
```

Multiple modules can be comma-separated:

```bash
java --enable-native-access=com.example.nativebridge,com.vendor.codec --module-path mods --module com.example.application/com.example.Main
```

Prefer placing JARs with native access on the module path. Even a JAR without `module-info.class` is treated by the runtime as an automatic module, with its module name derived from the JAR filename. This permits narrower grants than `ALL-UNNAMED`.

### 5.3. Where Configuration Can Be Applied

Beyond the command line, `--enable-native-access` can be passed via:

- The `JDK_JAVA_OPTIONS` environment variable.
- Launcher argument files.
- Executable JAR manifest with the attribute `Enable-Native-Access: ALL-UNNAMED`.
- `jlink` configuration via the `--add-options` plugin.
- `ModuleLayer.Controller.enableNativeAccess(Module)` when creating dynamic module layers, provided the calling module is allowed to perform restricted operations.

Do not place the flag in a script that is not actually used in production. Verify the running process's actual command line after deployment to confirm the setting reached the JVM.

### 5.4. Why Not Grant Access to Everything?

Native code can read/write off-heap memory, make syscalls, alter process state, or crash the JVM on bugs. Granting `ALL-UNNAMED` in an application with many dependencies means any code on the class path can perform native access.

Build a minimal module list from `jnativescan`, verify at runtime, and grant permission only to modules that actually need it. If `ALL-UNNAMED` is used because the application is not yet modularized, document it as a broad-scope decision and plan to narrow it.

### 5.5. Distinguishing Native Access from Reflection Access

`--enable-native-access` does not replace `--add-opens`, nor does `--add-opens` grant native access. The two flag groups govern distinct mechanisms:

- Native access: loading/linking native code and calling restricted methods.
- Deep reflection: opening packages/modules so external code can access non-public members.

When a failure occurs, inspect the exact exception type and warning before adding JVM options. Do not stack broad flags to mask the root cause.

## 6. Testing the Application in `deny` Mode

### 6.1. Running Tests with Granted Permissions

After identifying modules needing permission, run tests:

```bash
java --illegal-native-access=deny --enable-native-access=ALL-UNNAMED -jar app.jar
```

If the application succeeds across all JNI/FFM functional paths, this provides evidence that operations are properly granted in the test scenario.

### 6.2. Intentionally Omitting Permissions to Confirm Tests Catch Failures

In a separate test run, run without `--enable-native-access`:

```bash
java --illegal-native-access=deny -jar app.jar
```

If code invokes a restricted method, the JVM throws `IllegalCallerException`. This verifies the pipeline can catch missing native access configuration.

Do not use this ungranted run as a production configuration. It is a negative test proving the guardrail works.

### 6.3. Do Not Use `allow` to Hide Warnings

`--illegal-native-access=allow` lets operations proceed without emitting warnings. That may make logs look cleaner, yet it does not help identify which modules require grants. In a migration pipeline, prefer `deny` to expose every issue; use `warn` when observing behavior while keeping the application running.

## 7. Checking JNI Compatibility at Source and Binary Levels

### 7.1. JNI API and Runtime Version

Native libraries are compiled against `jni.h` and invoke functions via `JNIEnv`/`JavaVM`. When upgrading the JDK:

- Rebuild native code using headers from the target JDK/toolchain when feasible.
- Check the JNI version value returned by `JNI_OnLoad`.
- Confirm the native library uses only JNI functions available in the supported runtime version.
- Verify `JNI_OnLoad` calls `GetEnv` with an appropriate version and returns an error properly if initialization fails.
- Do not rely on HotSpot internal symbols or structures outside the supported API.

JNI is a standard interface, yet that does not guarantee old native binaries are compatible with the new OS, CPU, C runtime, or dependencies of the deployment environment.

### 7.2. Generating JNI Headers with `javac`

With modern JDKs, use `javac -h` to generate headers from `native` method declarations:

```java
package example;

public final class NativeCalc {
    static {
        System.loadLibrary("nativecalc");
    }

    public static native long add(long left, long right);

    public static void main(String[] args) {
        System.out.println(add(20, 22));
    }
}
```

Compile and generate the header:

```bash
javac -h native/include -d out src/example/NativeCalc.java
```

The generated header contains C declarations with the exact JNI names and matching signatures. Use this header in the native build instead of hand-typing function names or parameter types.

### 7.3. Signature and Data Type Rules

Common mistakes include:

- JNI function name mismatching package, class, or method.
- Confusing `jclass` and `jobject` as the second parameter of static vs. instance native methods.
- Wrong parameter order or types.
- Using `jint` for pointers or addresses that can exceed 32-bit range.
- Storing a `jobject` local reference and using it after the native call returns.
- Caching `JNIEnv*` and passing it across native threads.

`JNIEnv*` is valid only on the current thread. Threads created directly by native code must attach to the JVM before calling JNI and detach when finished. Object references that must outlive a single native call must be promoted to global references and released properly.

### 7.4. `RegisterNatives` and Symbol-Based Binding

JNI can bind native methods by symbol name or via `RegisterNatives` inside `JNI_OnLoad`. Both require exact signatures.

`RegisterNatives` centralizes the mapping table in one place, yet does not eliminate signature mismatch risks. Test every native entry point and verify errors propagate back to Java properly.

## 8. Native Library Compatibility by OS, CPU, and ABI

### 8.1. The JDK Does Not Substitute for a Native Build

A native library file must match the OS, CPU architecture, and ABI of the running environment. For example, a Linux x86-64 binary cannot run directly on Windows x64 or Linux AArch64.

Build a minimum artifact matrix:

| Platform | Common Format | Items to Verify |
|---|---|---|
| Linux x86-64 | `.so` ELF | glibc/musl, symbol versions, C/C++ runtime, RPATH/RUNPATH |
| Linux AArch64 | `.so` ELF | ARM64 ABI, compiler target, CPU instruction set |
| Windows x64 | `.dll` PE | MSVC runtime, calling convention, DLL dependencies |
| macOS arm64/x64 | `.dylib` Mach-O | architecture slice, deployment target, `@rpath`, code signing |

If releasing one artifact for multiple architectures, verify every binary slice is actually present in the file. Do not infer support solely from filenames or container image names.

### 8.2. Checking Transitive Dependencies

A JNI library may exist yet still fail to load due to a missing dependency it links against.

Check:

- Linux: `ldd`, `readelf -d`, `objdump -T`.
- Windows: `dumpbin /DEPENDENTS` or an equivalent PE analysis tool.
- macOS: `otool -L`, `file`, `lipo -info`.

These tools inspect binary format, dependencies, symbols, and architecture. Do not run `ldd` on untrusted binaries because specific implementations can execute code; use it only on controlled artifacts.

### 8.3. Library Lookup and Loader Dependencies

`System.loadLibrary("nativecalc")` takes a logical name without prefix, extension, or path. `System.load("/absolute/path/libnativecalc.so")` requires an absolute path.

`java.library.path` affects how the JVM locates the primary JNI library. Once the main library is found, the OS loader must still resolve its transitive dependencies:

- Linux: check `RUNPATH`/`RPATH` and dynamic loader policy.
- Windows: check DLL search paths and process `PATH`.
- macOS: check install names and `@rpath` of dependencies.

Do not merely add the directory holding the primary library to `java.library.path` and assume all dependencies are ready. Record actual paths and verify on production images/hosts.

### 8.4. C Runtime, C++ Runtime, and System Libraries

Native code may depend on versions of glibc, libstdc++, MSVC runtime, OpenSSL, or other system libraries. A JDK upgrade often accompanies a base image, OS package, or container runtime change; those changes themselves can stop old binaries from loading.

In particular, avoid building native libraries on a newer OS and deploying to an environment with an older base ABI if the binary requires newer symbol versions. Build against the supported baseline OS or use a controlled toolchain/cross-build.

### 8.5. CPU Instruction Sets

Native libraries may be optimized for AVX2, AVX-512, NEON, or other extensions. A binary that runs on a build machine can crash on older instances if it executes unsupported instructions.

If the library provides multiple implementations, verify runtime dispatch. If only one binary exists, document the CPU baseline and verify the production fleet.

## 9. Evaluating Java Agents and Dynamic Attach

### 9.1. Java Agents at JVM Startup

A Java agent is loaded from the command line using `-javaagent`:

```bash
java -javaagent:observability-agent.jar=service=orders -jar app.jar
```

The agent JAR declares `Premain-Class` in its manifest, and the agent class provides a `premain` method. The JVM invokes `premain` before calling the application's `main`.

JEP 451 does not aim to prohibit this startup pattern. For agents needed in production, explicit startup configuration makes deployments reproducible and avoids relying on attaching to an already-running JVM.

### 9.2. Dynamically Loading Agents into a Running JVM

Some profilers, APMs, or diagnostic tools use the Attach API to call `VirtualMachine.loadAgent(...)`. The agent JAR must declare `Agent-Class`, and the agent class provides `agentmain`.

Since JDK 21, HotSpot emits a warning when an agent is dynamically loaded into a running JVM. This warning prepares for a future release that may disallow dynamic agent loading by default.

HotSpot provides `-XX:+EnableDynamicAgentLoading` to opt in to dynamic loading and silence the warning. This is a HotSpot-specific option. Do not enable it just to suppress warnings during inventory; first identify which tool is attaching and whether it can move to a startup agent.

### 9.3. Distinguishing Agent Mechanisms

| Mechanism | Role | How to Check |
|---|---|---|
| `-javaagent:agent.jar` | Java agent started with the JVM | Manifest `Premain-Class`, `premain` logs |
| Attach API / `loadAgent` | Java agent loaded into a running JVM | Manifest `Agent-Class`, `agentmain` method, JEP 451 warning |
| `-agentlib:name` | Loads a native agent by library name | Check JVMTI, OS loader, and native dependencies |
| `-agentpath:/absolute/path` | Loads a native agent by path | Check binary file, architecture, ABI, and dependencies |

`-XX:+EnableDynamicAgentLoading` is not `--enable-native-access`. Likewise, `--enable-native-access` does not substitute for enabling dynamic agent loading.

### 9.4. Tracing `Instrumentation` API Usage

You can enable:

```bash
java -Djdk.instrument.traceUsage -jar app.jar
```

The `jdk.instrument.traceUsage` property traces usage of the `java.lang.instrument.Instrumentation` API. It helps locate tools or libraries using instrumentation at runtime. Correlate trace output with APM/profiler attach configurations; do not assume every `Instrumentation` call means an agent was just dynamically loaded.

### 9.5. Native JVMTI Agents

Native agents are typically loaded at JVM startup via `-agentlib` or `-agentpath`. The agent uses JVMTI to receive events and monitor threads, class loading, heap, or other VM activity.

When upgrading the JDK, confirm:

- The agent is built for the right OS/CPU architecture.
- Required JVMTI version and capabilities remain supported.
- Native dependencies and symbols are compatible.
- The agent vendor supports the target JDK.
- No unwarranted assumptions are made about HotSpot internal structures.

## 10. Checking Agent Compatibility with New Bytecode and Modules

Java agents can transform classes at load time or retransform already-loaded classes. When changing JDKs, agents must understand the new class-file version, bytecode, attributes, constant pool entries, and runtime behavior.

Foundational libraries such as ASM, Byte Buddy, or Javassist are commonly bundled by agents to read/write bytecode. Check the version bundled inside the agent; an outdated agent can fail on new class files even when the application uses no JNI.

Also check:

- Does the agent use reflection into JDK-internal packages?
- Does the agent require specific `--add-opens` or `--add-exports`?
- Does the agent append helper JARs to the bootstrap/system class loader?
- Does the agent alter the module graph or require platform modules to be resolved at startup?
- Does the agent have a native component requiring separate `--enable-native-access`?

Do not lump every agent error into JEP 451. The dynamic attach warning is one issue; bytecode transformation errors, strong encapsulation, JVMTI, and ABI mismatches are separate issues.

## 11. When Should Part of JNI Be Migrated to FFM?

### 11.1. Cases to Evaluate FFM

FFM is well suited for calling functions with clean C ABIs, passing primitives/structs/memory segments, and managing foreign memory lifecycles via `Arena`. It can reduce JNI wrapper code and eliminate some C/C++ boilerplate.

Key abstractions:

- `SymbolLookup`: locates symbols in native libraries.
- `FunctionDescriptor`: describes native function signatures.
- `Linker`: creates downcall handles for Java to call native functions and upcall stubs for native code to call Java.
- `MemorySegment` and `Arena`: model native memory regions and access lifetimes.

### 11.2. When to Keep Using JNI?

JNI can remain the sensible choice when:

- Stable, thoroughly tested native libraries and wrappers already exist.
- Framework vendors ship only JNI bindings.
- Integration requires complex callbacks or behavior tied to JNI class loaders.
- Migration cost outweighs expected benefits.
- Native code has a maintained, verified JNI contract.

You do not need to rewrite all JNI solely because of JEP 472. First grant scoped native access, test under `deny`, and plan selective migration only where benefits are clear.

### 11.3. FFM Still Requires Native Access

FFM is a standard API finalized in JDK 22, yet several operations remain restricted because misuse can crash the JVM or corrupt memory. For example, `SymbolLookup.libraryLookup` loads native libraries and `Linker.downcallHandle` binds a memory address to a function descriptor.

Consequently, modules using FFM still need native access granted. Moving from JNI to FFM does not remove native access configuration; it changes how native functions are represented and invoked.

## 12. Observing Native Libraries at Runtime with JFR

### 12.1. Two Events to Know

JFR provides:

- `jdk.NativeLibraryLoad`: details of native library load operations.
- `jdk.NativeLibraryUnload`: details of native library unload operations.

These events show which libraries were loaded/unloaded during a recording window and help cross-check startup logs or class loaders.

### 12.2. Creating a Recording

Example capturing a controlled run:

```bash
java --enable-native-access=ALL-UNNAMED -XX:StartFlightRecording=filename=native-audit.jfr,settings=profile,duration=60s -jar app.jar
```

Then inspect events:

```bash
jfr summary native-audit.jfr
jfr print --events jdk.NativeLibraryLoad,jdk.NativeLibraryUnload native-audit.jfr
```

If no events appear, check that the recording includes the corresponding event settings and that loading/unloading actually occurred within the capture window. Do not conclude an application uses no native libraries just because a short recording lacks events.

### 12.3. Combining JFR with `jnativescan`

`jnativescan` shows whether code references restricted methods or declares `native` methods. JFR shows which libraries actually loaded during the observed run.

Cross-check both sources:

| Static Scan Result | JFR Runtime | Interpretation |
|---|---|---|
| Native references found | Library load observed | Native path executed during the scenario |
| Native references found | No library load observed | Code path may not have been triggered or load happened outside recording |
| No native references found | Library load observed | Check agents, indirect libraries, dynamic code, or components outside scanned JARs |
| No native references found | No library load observed | No native activity seen within scanned scope and test scenario |

JFR does not trace every individual native function call. Pair it with OS process diagnostics and native component logs when needed.

## 13. Controlled Upgrade Workflow

A sound workflow progresses from static inventory to runtime testing and rollout:

```mermaid
flowchart TD
    A[Inventory JARs, agents, native binaries] --> B[jnativescan on classpath/module path]
    B --> C[Map modules needing native access]
    C --> D[Run on target JDK with warn]
    D --> E[Capture JFR NativeLibraryLoad/Unload]
    E --> F[Verify OS/CPU/ABI and dependencies]
    F --> G[Run tests with illegal-native-access=deny]
    G --> H[Test Java agent startup and dynamic attach]
    H --> I{All platforms and workloads pass?}
    I -->|Yes| J[Canary and monitor production]
    I -->|No| K[Update library/agent or narrow scope]
    K --> B
```

### 13.1. Before Running the Application on the New JDK

- Save the list of dependency JARs, Java agents, native JVMTI agents, and native libraries.
- Record version, checksum, vendor, and release source for every binary.
- Identify modules calling `System.loadLibrary`/FFM and modules declaring `native` methods.
- Run `jnativescan` with the exact runtime classpath/module path.
- Inspect native artifacts for each OS/CPU architecture.
- Confirm vendor support for the target JDK.

### 13.2. During Testing

- Run full integration tests exercising native code paths.
- Record warnings under `--illegal-native-access=warn`.
- Configure selective native access, then run `--illegal-native-access=deny`.
- Capture JFR native library events.
- Test startup agents, dynamic attach if genuinely required by the product, and native JVMTI agents.
- Test class loader load/unload if the application supports plugins or multiple application class loaders.
- Run tests with container images and OS packages matching production.

### 13.3. Before Rollout

- Lock the list of modules granted native access.
- Lock startup flags for Java agents and native JVMTI agents.
- Lock native library directories and dependency search paths.
- Record JDK version, JVM arguments, checksums, and architecture in release metadata.
- Prepare rollback to a previously tested JDK/binary pair.
- Monitor warnings, `UnsatisfiedLinkError`, `IllegalCallerException`, native crashes, and JFR events during canary.

Do not roll out solely because the application started up cleanly. Many native methods run only in rare business flows; test the features that actually invoke them.

## 14. Common Troubleshooting

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Restricted method warning in `System.loadLibrary` | Module not granted native access | Identify calling module and add minimal `--enable-native-access` |
| `IllegalCallerException` in `deny` mode | Module performed restricted operation without grant | Run `jnativescan`, inspect call stack, grant exact module |
| `UnsatisfiedLinkError: no ... in java.library.path` | Primary library not found | Check library name, `java.library.path`, and artifact file |
| `UnsatisfiedLinkError: ... wrong ELF class` | Binary built for wrong architecture or word size | Supply matching OS/CPU architecture and ABI |
| Primary library found yet load fails | Missing transitive dependency or symbol version | Check with `ldd`, `readelf`, `dumpbin`, or `otool` |
| `UnsatisfiedLinkError: Native Method ... not found` | JNI symbol or signature mismatch | Regenerate header with `javac -h`, check name and signature |
| `JNI_OnLoad` fails or unsupported JNI version | Native library initialization failed | Inspect `GetEnv`, version, and native library logs |
| Native method crashes after JDK upgrade | ABI mismatch, pointer/lifetime bug, or native memory corruption | Run native tests, sanitizers, and appropriate debuggers |
| Dynamic agent attach warning | Tool attaching agent to running JVM | Switch to `-javaagent` at startup if feasible; check agent version |
| Agent fails to transform new classes | Bytecode library inside agent does not support new class files | Update agent/ASM/Byte Buddy/Javassist |
| `-javaagent` fails early | `premain` throws exception or agent lacks dependencies | Check manifest, class loader, and startup logs |
| `-agentpath` fails to load | Native JVMTI agent wrong path/architecture or missing dependency | Inspect binary and OS loader |
| Fails only inside plugin class loader | Native library already loaded by another class loader or incompatible lifecycle | Inspect where library loads and class loader strategy |
| JFR lacks native load events | No load occurred during recording or event not enabled | Extend recording, verify event settings and runtime path |

### 14.1. Distinguishing Permission Errors from Binary Errors

- `IllegalCallerException` typically indicates a module has not been granted native access.
- `UnsatisfiedLinkError` typically indicates a library was not found, could not load, or failed to bind a native method.
- JVM crashes or memory corruption may stem from bugs in native code, ABI mismatches, pointer lifetimes, or concurrency.

Do not try to fix `UnsatisfiedLinkError` with `--enable-native-access`; that flag neither installs libraries nor fixes dependencies. Likewise, do not try to solve `IllegalCallerException` by renaming `.so` or `.dll` files.

## 15. Practical Lab and Acceptance Checklist

### 15.1. Lab Objective

Build a small C native library, call it from Java via JNI, scan the JAR with `jnativescan`, run with native access granted, and verify behavior when access is denied.

### 15.2. Create the Java Class

Create `src/example/NativeCalc.java`:

```java
package example;

public final class NativeCalc {

    static {
        System.loadLibrary("nativecalc");
    }

    public static native long add(long left, long right);

    public static void main(String[] args) {
        System.out.println("20 + 22 = " + add(20, 22));
    }
}
```

Compile the class and generate the JNI header:

```bash
mkdir -p native/include out
javac -h native/include -d out src/example/NativeCalc.java
```

The header is generated inside `native/include`. Open it to inspect the exact C function name and signature produced by the compiler.

### 15.3. Write the Native Implementation

Create `native/nativecalc.c`:

```c
#include "example_NativeCalc.h"

JNIEXPORT jlong JNICALL Java_example_NativeCalc_add(
    JNIEnv *env,
    jclass clazz,
    jlong left,
    jlong right
) {
    return left + right;
}
```

This example performs only 64-bit integer addition. In real native libraries, check overflow per business contract, handle errors, and manage all allocated native resources.

### 15.4. Compile the Native Library

Example on Linux x86-64/AArch64 with GCC and an installed JDK:

Set `JAVA_HOME` pointing to the JDK used to compile Java and native code.

```bash
gcc -shared -fPIC -I"$JAVA_HOME/include" -I"$JAVA_HOME/include/linux" -Inative/include native/nativecalc.c -o native/libnativecalc.so
```

On macOS, use the `darwin` platform header directory and build a `.dylib` dynamic library. On Windows, use a matching compiler such as MSVC, the `win32` platform headers, and build a `.dll`. Filenames, compiler flags, and runtime dependencies must match the target OS/CPU.

Do not copy a Linux `.so` onto Windows or use an x64 binary on ARM64.

### 15.5. Package and Statically Scan

Package the class:

```bash
jar --create --file native-demo.jar -C out .
```

Scan on JDK 25:

```bash
jnativescan --class-path native-demo.jar --release 25
jnativescan --class-path native-demo.jar --release 25 --print-native-access
```

The output should identify `System.loadLibrary` and the `native` method declaration in `NativeCalc`. Because the JAR sits on the class path, the corresponding module is `ALL-UNNAMED`.

### 15.6. Run with Native Access Granted

On Linux/macOS, with the library in the `native` directory:

```bash
java --illegal-native-access=deny --enable-native-access=ALL-UNNAMED -Djava.library.path=./native -cp native-demo.jar example.NativeCalc
```

On Windows, supply the `native` directory path in Windows syntax. Expected output:

```text
20 + 22 = 42
```

### 15.7. Run Negative Test

Run again without granting native access:

```bash
java --illegal-native-access=deny -Djava.library.path=./native -cp native-demo.jar example.NativeCalc
```

The expected outcome is `IllegalCallerException` at `System.loadLibrary` before the native function is called. This check confirms the application genuinely depends on native access.

### 15.8. Observe Library Loading with JFR

Create a recording while running the application with valid permissions:

```bash
java --enable-native-access=ALL-UNNAMED -Djava.library.path=./native -XX:StartFlightRecording=filename=native-audit.jfr,settings=profile,duration=60s -cp native-demo.jar example.NativeCalc
```

Inspect events:

```bash
jfr print --events jdk.NativeLibraryLoad,jdk.NativeLibraryUnload native-audit.jfr
```

Confirm the library is recorded in the JFR file. If the application exits too quickly, increase duration or run a workload long enough for event capture to be observed.

### 15.9. Acceptance Checklist

Before upgrading the JDK:

- [ ] Listed JNI libraries, FFM calls, Java agents, and native JVMTI agents.
- [ ] Recorded binary versions/checksums and vendor support.
- [ ] Scanned JARs with `jnativescan` targeting the destination runtime.
- [ ] Compiled the list of modules needing native access.
- [ ] Checked OS, CPU architecture, ABI, and native dependencies.
- [ ] Updated Java agents and bytecode libraries.

In CI/staging:

- [ ] Ran the application with `--illegal-native-access=deny`.
- [ ] Ran integration tests exercising all critical native paths.
- [ ] Tested startup agents and dynamic attach according to real product needs.
- [ ] Recorded JFR native library load/unload events.
- [ ] Checked native method binding, JNI version, and error handling.
- [ ] Tested on each deployment platform/architecture.

Before production:

- [ ] Granted native access only to required modules.
- [ ] Locked startup flags and native library search paths.
- [ ] Avoided relying on `allow` to hide warnings.
- [ ] Prepared matching JDK/native library artifacts for every platform.
- [ ] Prepared canary, metrics, logs, and a rollback plan.
- [ ] Assigned an owner and update plan for every native dependency/agent.

### 15.10. Official References

- [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): native access restrictions and warnings for JNI/FFM.
- [JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451): warnings and plan to restrict dynamic agent loading.
- [JEP 454 — Foreign Function and Memory API](https://openjdk.org/jeps/454): FFM API finalized in JDK 22.
- [Oracle JDK 25 Migration Guide — Restrictions on and Warnings from Accessing Native Code](https://docs.oracle.com/en/java/javase/25/migrate/jdk-migration-guide.pdf): restricted JNI operations, granting native access, and diagnostic tools.
- [Oracle JDK 25 — The `jnativescan` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jnativescan.html): scanning restricted methods and native method declarations.
- [Oracle Java SE 25 — Restricted Methods](https://docs.oracle.com/en/java/javase/25/core/restricted-methods.html): restricted methods in FFM and granting native access.
- [Java SE 25 — Restricted Method List](https://docs.oracle.com/en/java/javase/25/docs/api/restricted-list.html): list of restricted methods, including JNI loading and FFM.
- [Java SE 25 — `java.lang.instrument`](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html): startup agents, dynamic agents, and `Instrumentation`.
- [Java SE 25 — `SymbolLookup`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/SymbolLookup.html): symbol lookup and library loading in FFM.
- [Java SE 25 — `Linker`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/Linker.html): downcalls/upcalls and ABI.
- [Java SE 25 — JNI Design Overview](https://docs.oracle.com/en/java/javase/25/docs/specs/jni/design.html): loading, linking, native methods, and class loaders.
- [Java SE 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): verify current native access policy in JDK 27 documentation.
- [Java SE 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): verify current status of `--enable-native-access` and `--illegal-native-access`.

*Reference scope: 27/11/2026.* Java 25 enforces native access warnings per JEP 472; current JDK 27 documentation still lists `warn` as the default and `deny` as planned for a future release. JEP 451 continues to distinguish JVM-startup agents from dynamically loaded agents. FFM has been permanent since JDK 22 and should be evaluated for new integrations, though restricted FFM methods still require native access. At deployment time, re-verify the exact JDK vendor/build, OS/CPU architecture, agents, and native binaries on the target environment.
