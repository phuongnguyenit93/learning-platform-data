# Auditing JDK-Internal Dependencies, Reflective Access, and Unsupported JVM Options

## 1. Scope and Upgrade Objectives

This lesson belongs to the **Upgrade Impact** chapter of the **JAVA_VERSION_JAVA25** module. When upgrading an application from an older JDK to Java 25 or continuing on to JDK 26/27, one of the hardest risk groups to detect is dependencies on JDK implementation details: classes in internal packages, private access via reflection, native access, Java agent attach, and JVM options that have been removed or have lost effect.

Source code may compile successfully and still fail at runtime because a third-party library performs reflective access only when a specific endpoint is called. Similarly, an application may start on JDK 25 yet fail on JDK 27 because an old launcher option was removed or an internal module disappeared.

This lesson uses JDK 25 as the starting point and **JDK 27 as the current verification baseline**. As of 27/11/2026, Oracle released JDK `27.0.1.1` on 17/11/2026; in real deployments, always check the latest security update of the JDK vendor in use.

Objectives upon completing this lesson:

1. Distinguish supported Java APIs from JDK-internal APIs.
2. Find static dependencies on internal packages using `jdeps`.
3. Check APIs deprecated for removal using `jdeprscan`.
4. Detect native access using `jnativescan`.
5. Identify root causes of `InaccessibleObjectException` and distinguish `--add-exports` from `--add-opens`.
6. Check deep reflection mutating `final` fields.
7. Audit JNI, FFM, and dynamic agent loading.
8. Audit JVM options that are removed, obsolete, or deprecated.
9. Build a test matrix and migration plan per JDK.
10. Keep compatibility flags narrow in scope, assigned to an owner, and tied to a removal deadline.

## 2. Supported APIs vs. JDK-Internal APIs

### 2.1. Why Do Dependencies on JDK Internals Pose Risks?

Java SE defines supported public APIs that applications can rely on. HotSpot and the JDK also contain packages serving internal implementation, tooling, or runtime internals. Those packages are not long-term compatibility contracts.

Examples commonly found in legacy applications:

- `sun.*` and `com.sun.*`: many packages contain implementation details or JDK-private APIs.
- `jdk.internal.*`: internal packages of JDK modules.
- Classes directly accessing object layout, class loaders, compilers, or GC.
- Reflection into private fields/methods of JDK classes.
- Native code relying on HotSpot internal offsets or structures.

Do not assume every class starting with `com.sun` is an internal API; check the module, documentation, and support status of the exact API. Conversely, a class being accessible at runtime does not mean it is supported for long-term use.

An internal dependency may be:

- Encapsulated so it becomes inaccessible at compile time or runtime.
- Renamed, moved to another package, or changed in semantics.
- Removed from the JDK.
- Subject to additional module or native access permissions.
- Broken for instrumentation/monitoring tools after an upgrade.

### 2.2. Strong Encapsulation Since JDK 17

JDK 9 introduced the module system. During the JDK 9–16 transition period, some unauthorized reflective accesses could still run with warnings. Starting in JDK 17, the JDK enforces strong encapsulation by default for internal packages.

If a library uses deep reflection on a private field/method of a class in a JDK module whose package is not opened to it, calls such as `setAccessible(true)` can throw `InaccessibleObjectException`.

Illustrative example:

~~~java
Field value = String.class.getDeclaredField("value");
value.setAccessible(true); // Can be blocked by strong encapsulation
~~~

Do not fix this by opening permissions for the entire JDK. Identify which library needs access, which package is blocked, and whether a newer version of the library uses public APIs.

Note: `sun.misc` and `sun.reflect` do not fall under the exact same strong encapsulation scope as `java.*` packages. That does not make them supported APIs. In particular, memory-access methods of `sun.misc.Unsafe` are deprecated for removal and emit warnings when called from JDK 24 onward.

## 3. Inventorying Dependencies Before Upgrading the JDK

### 3.1. Running `jdeps` to Find JDK-Internal APIs

`jdeps` analyzes dependencies at the class/package level. Use `--jdk-internals` to find static references to JDK-internal APIs:

~~~bash
jdeps --jdk-internals --recursive --multi-release 27 --class-path "lib/*" app.jar
~~~

Meaning of flags:

- `--jdk-internals`: finds dependencies on JDK-internal APIs.
- `--recursive`: traverses runtime dependencies the tool can resolve.
- `--multi-release 27`: selects the matching class version when analyzing multi-release JARs for JDK 27.
- `--class-path`: supplies dependencies required to resolve classes.
- `app.jar`: the application artifact to inspect.

If the application uses the module path, add `--module-path` and `--add-modules` matching the deployment configuration. Use the real classpath/module path; missing dependencies can leave analysis results incomplete.

For example, a warning might show an application class referencing `sun.misc.Unsafe` or a `jdk.internal.*` package. Record the third-party artifact creating the dependency as well, not only application source code.

**Limitation:** `jdeps` analyzes static bytecode dependencies. It does not fully detect reflective accesses constructed from string class/field names, dynamic method lookups, framework configs, or native code. Zero warnings from `jdeps` does not prove an application is free of reflection into JDK internals.

### 3.2. Using `jdeprscan` to Find Deprecated Java SE APIs

`jdeprscan` checks usage of deprecated Java SE APIs. When targeting JDK 27, you can focus on APIs deprecated for removal:

~~~bash
jdeprscan --for-removal --class-path "lib/*" app.jar
~~~

The tool needs a complete enough classpath to resolve dependencies. If classes are missing, add those libraries to `--class-path` and re-run.

`jdeprscan` reports only deprecated APIs defined in Java SE. It does not replace checking deprecated APIs in third-party libraries. To catch dependency changes, inspect each library's release notes and compatibility matrix.

### 3.3. Using `jnativescan` to Find JNI and FFM

JDK 27 provides `jnativescan` to locate native functionality usage in JARs:

~~~bash
jnativescan --release 27 --class-path "app.jar:lib/*"
~~~

On Windows, use semicolons between paths:

~~~powershell
jnativescan --release 27 --class-path "app.jar;lib/*"
~~~

Results can indicate:

- Classes declaring `native` methods.
- Methods calling restricted methods of the FFM API.
- Modules or classpath entries needing native access grants.

You can print only the list of modules needing native access:

~~~bash
jnativescan --release 27 --class-path "app.jar:lib/*" --print-native-access
~~~

For applications using the module path, configure `--module-path` and `--add-modules` so the tool analyzes the exact root modules and their dependencies.

### 3.4. Searching for Reflection in Source and Dependencies

Static scanners cannot identify every reflective access. Search source, configurations, and libraries likely to access private members:

~~~bash
rg -n "setAccessible|trySetAccessible|privateLookupIn|sun\\.misc|jdk\\.internal" src
~~~

Search deployment and build configurations:

- `--add-opens` and `--add-exports` strings.
- JVM arguments in Dockerfiles, Helm charts, systemd units, scripts, and CI.
- `JDK_JAVA_OPTIONS` and `JAVA_TOOL_OPTIONS` environment variables.
- Java agents, profilers, APM agents, mocking frameworks, and serialization frameworks.
- Reflection configurations of dependency injection, ORM, JSON/XML mappers, and frameworks.

If a library performs reflection only when a particular feature runs, trigger that feature in tests. A startup smoke test alone is usually insufficient.

### 3.5. Creating a Findings Tracking Ledger

| Finding | Owning Artifact | How to Verify | Remediation Direction |
| --- | --- | --- | --- |
| Dependency on `jdk.internal.*` | Application or library | `jdeps --jdk-internals` | Upgrade dependency or replace with supported API |
| Deep reflection into `java.*` | Framework/library | Runtime test and stack trace | Upgrade library; use `--add-opens` only temporarily |
| Java SE API deprecated for removal | Application/dependency | `jdeprscan --for-removal` | Replace with current API |
| JNI or FFM restricted access | Module/JAR | `jnativescan` and runtime deny test | Grant intentional native access or replace integration |
| Dynamic agent attach | Agent/test tool | `-XX:-EnableDynamicAgentLoading` | Move agent to startup or explicit opt-in |
| Obsolete/removed JVM option | Script/container | Check startup command on target JDK | Remove or use supported replacement |

Each row must have an owner, impact severity, first affected JDK, reproduction steps, remediation plan, and condition for deleting the compatibility flag. This prevents temporary flags from lingering indefinitely in production.

## 4. Distinguishing `exports` and `opens` When Handling Reflective Access

### 4.1. `--add-exports`: Accessing Public Types in Unexported Packages

Syntax:

~~~text
--add-exports <source-module>/<package>=<target-module>
~~~

`--add-exports` allows code in the target module to access public types/members of the specified package if the target module reads the source module. It can be used at compile time and runtime.

Example where a classpath application needs to reference public types in an internal package:

~~~bash
java --add-exports java.management/sun.management=ALL-UNNAMED -jar app.jar
~~~

`ALL-UNNAMED` applies to code on the classpath. For modular applications, specify the exact target module name to limit scope.

### 4.2. `--add-opens`: Allowing Deep Reflection into Packages

Syntax:

~~~text
--add-opens <source-module>/<package>=<target-module>
~~~

`--add-opens` opens a package for deep reflection, including reflective access to non-public members. This is typically the option seen when a framework calls `setAccessible(true)`.

Example:

~~~bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar app.jar
~~~

This example opens package `java.lang` of module `java.base` to all code on the classpath. Use it only after confirming a specific dependency requires this permission; do not add dozens of packages merely to make the application start.

### 4.3. The Two Options Are Not Interchangeable

| Need | Appropriate Option | Scope |
| --- | --- | --- |
| Access public types/members in an unexported package | `--add-exports` | Public access to the specified package |
| Use reflection to access private/protected/package-private members | `--add-opens` | Deep reflection in the opened package |
| Compile source referencing public internal types | `--add-exports` at compile time | Does not open reflection at runtime |
| Reflect on private members | `--add-opens` at runtime | Does not turn the API into a supported API |

If the error is `InaccessibleObjectException` on `setAccessible(true)`, `--add-exports` usually will not resolve it. Identify the package/module and evaluate whether `--add-opens` is an appropriate temporary compatibility workaround.

### 4.4. Handling Compatibility Flags Properly

Priority order:

1. Upgrade the library to a version that does not need internal JDK API access.
2. Replace the dependency with supported Java SE APIs.
3. If immediate upgrading is not possible, grant access only to the exact module/package and exact target module.
4. Record owner, rationale, proof test, and target library version to upgrade to.
5. Set a deadline to remove the flag and re-verify after each dependency upgrade.

Avoid overly broad configurations such as opening every package to `ALL-UNNAMED` or adding numerous `--add-opens` flags without evidence. Every widened access reduces the benefits of module encapsulation and can hide dependencies that need fixing.

### 4.5. Do Not Use `--illegal-access` to Restore Old Behavior

`--illegal-access` was a historical option for relaxed strong encapsulation in JDK 9–16. It has been obsolete since JDK 17 and does not restore access on JDK 25/26/27. On JDK 27, the option is still accepted, ignored, and emits a warning.

Remove this option from startup scripts. If a library needs compatibility access, identify the exact package and use `--add-exports` or `--add-opens` during the transition period.

## 5. Deep Reflection Mutating `final` Fields

### 5.1. Why Is This a Separate Change?

`final` denotes a field that should not change after initialization under the standard Java model. Some older frameworks use deep reflection to write private `final` fields during deserialization or object reconstruction.

JDK 26 began warning when deep reflection mutates `final` fields. JDK 27 continues providing dedicated controls. An `--add-opens` compatibility flag can resolve package access boundaries, yet it does not automatically grant permission for every `final`-field mutation.

### 5.2. Testing with `deny` Mode

Run tests on JDK 27 with:

~~~bash
java --illegal-final-field-mutation=deny -jar app.jar
~~~

If a module performs unauthorized `final`-field mutation, the runtime throws `IllegalAccessException`. Use the stack trace to locate the library and class performing the mutation.

If a module genuinely requires this permission during transition, the JDK provides an explicit grant option:

~~~bash
java --enable-final-field-mutation=ALL-UNNAMED -jar app.jar
~~~

With the module path, specify the exact module instead of `ALL-UNNAMED`. Enable permission only after verifying the framework needs it and reviewing the upgrade plan.

`--illegal-final-field-mutation` is a testing/transitional option slated for removal in the future. Do not package `allow` mode as a long-term solution.

### 5.3. Library Remediation Directions

- Upgrade serialization/ORM/DI frameworks to versions supporting the target JDK.
- Prefer constructors, factories, or serialization proxies instead of mutating `final` fields after initialization.
- Do not use reflection to mutate `final` fields of objects already published to other threads.
- Test records, immutable DTOs, and deserialized object graphs.
- Check both production and test paths; mocking/serialization libraries can be sources of mutation.

## 6. `Unsafe`, Native Access, and Java Agents

### 6.1. Replacing `sun.misc.Unsafe` Memory-Access Methods

`sun.misc.Unsafe` still exists in JDK 25/27, but many memory-access methods have been deprecated for removal since JDK 23. When called, JDK 24 and newer emit runtime warnings. Do not misread that warning as the entire `Unsafe` class having been removed; the warning scope targets the replaced memory-access methods.

Choose replacement APIs by purpose:

| Legacy Need | API to Evaluate |
| --- | --- |
| Field read/write and atomic operations on Java objects | `VarHandle` |
| Off-heap or native memory access | Foreign Function & Memory API (`java.lang.foreign`) |
| Calling native functions from Java | FFM API; keep JNI if compatibility requires it and native access is granted |
| Legacy internal Base64 | `java.util.Base64` |
| CAS/volatile on a specific field | `VarHandle` with matching access modes |

Do not replace every `Unsafe` call with a single API. Identify exact operation semantics, alignment, memory ordering, lifetime, and memory ownership before migrating. With FFM, manage `Arena`/`MemorySegment` lifecycles properly so memory is not accessed after closing.

### 6.2. Native Access in JDK 24 and Later

JNI and FFM can invoke native code or access memory outside the JVM. Operations loading/linking native libraries and restricted methods require native access to be explicitly enabled.

Grant permission to a specific module:

~~~bash
java --enable-native-access=com.acme.nativebridge -m com.acme.app/com.acme.Main
~~~

For code running on the classpath:

~~~bash
java --enable-native-access=ALL-UNNAMED -jar app.jar
~~~

`ALL-UNNAMED` grants access to all code on the classpath. For modular applications, prefer placing JARs containing native integration on the module path and granting permission only to required modules.

JDK 27 still provides `--illegal-native-access` to control how ungranted native access is handled:

- `allow`: permits without warning.
- `warn`: permits but warns once per module; this is the current default.
- `deny`: throws `IllegalCallerException` on unauthorized native access operations.

Use deny mode in tests:

~~~bash
java --illegal-native-access=deny --enable-native-access=com.acme.nativebridge -jar app.jar
~~~

Add only modules that actually need native access. `--illegal-native-access` is a transitional mechanism slated for removal when deny mode becomes the default; do not use `allow` as a long-term production setting.

### 6.3. Dynamic Agent Loading and the Attach API

Java agents and JVM TI agents can be loaded at JVM startup or attached to a running JVM.

Launch an agent at startup:

~~~bash
java -javaagent:observability-agent.jar -jar app.jar
~~~

Loading an agent after a process is already running emits warnings starting in JDK 21 per JEP 451. The goal is to prepare for dynamic loading being disallowed by default in a future JDK.

In current JDKs, `-XX:+EnableDynamicAgentLoading` is the explicit opt-in allowing dynamic agent loading. You can run tests with:

~~~bash
java -XX:-EnableDynamicAgentLoading -jar app.jar
~~~

If a library or test framework is quietly attaching an agent, the test may fail and expose the dependency needing attention. You can trace `Instrumentation` API usage with:

~~~bash
java -Djdk.instrument.traceUsage -jar app.jar
~~~

Prefer configuring profilers/APMs/mocking agents at JVM startup with `-javaagent` or `-agentlib` when the tool supports it. Do not add `-XX:+EnableDynamicAgentLoading` merely to hide warnings without knowing which component is attaching.

### 6.4. Security Manager Has Been Disabled

The Security Manager has been permanently disabled since JDK 24. Applications cannot re-enable it to enforce policy-based access control as before. If code calls `System.setSecurityManager` or relies on Security Manager to sandbox plugins, that flow must be redesigned.

There is no single drop-in Java API replacement for the Security Manager. For untrusted code, use process/OS/container boundaries, least-privilege OS permissions, filesystem/network isolation, and authenticated communication protocols. Do not treat classloader or module boundaries as security sandboxes.

## 7. Removed, Obsolete, or Deprecated JVM Options

### 7.1. Distinguishing Three States

| State | Runtime Behavior | Action |
| --- | --- | --- |
| Removed | JVM/launcher reports unrecognized option and may fail to start | Remove option or use a documented replacement |
| Obsolete | Option is still accepted yet ignored, usually with a warning | Remove from configuration; do not assume it still takes effect |
| Deprecated | Option still functions while emitting a warning and may be removed in a later release | Plan replacement and test before upgrading further |

Do not treat every warning as the same error. An obsolete option can cause an application to run with defaults different from what operators expect, even when the process starts cleanly.

### 7.2. Options Removed in JDK 25

JDK 25 removed options related to Intel Transactional Synchronization Extensions (RTM):

| Removed Option | Action |
| --- | --- |
| `-XX:RTMAbortRatio=` | Remove; related RTM locking mechanism is no longer supported |
| `-XX:RTMRetryCount=` | Remove |
| `-XX:+UseRTMDeopt` | Remove |
| `-XX:+UseRTMLocking` | Remove |

If these options remain in scripts, the JVM may report `Unrecognized VM option`. Do not guess another GC/locking flag to replace them; drop the RTM configuration and re-benchmark on the current JVM.

### 7.3. Options Removed in JDK 26

JDK 26 removed several legacy launcher options:

| Option | Status |
| --- | --- |
| `-t`, `-tm` | Removed |
| `-Xfuture` | Removed |
| `-checksource`, `-cs` | Removed |
| `-noasyncgc` | Removed |
| `-Xnoagent` | Removed |

These options often linger in legacy scripts, app server scripts, or build configs copied over many years. Search for them in startup commands, `@args.txt` argument files, and environment configs before moving to JDK 26/27.

### 7.4. Launcher Options Removed in JDK 27

JDK 27 removes previously deprecated options:

| Removed Option | Replacement or Action |
| --- | --- |
| `-noclassgc` | Use `-Xnoclassgc` if the corresponding behavior is genuinely needed |
| `-verifyremote` | Use `-Xverify:remote` if that mode is genuinely needed |
| `-noverify` | No replacement; remove option |
| `-Xverify:none` | No replacement; remove option |

Do not disable bytecode verification to work around class-loading errors. If an application runs only with verification disabled, investigate the class files, bytecode instrumentation, agent, or build tool producing invalid bytecode.

### 7.5. JVMCI and Graal JIT Removed from HotSpot JDK 27

JDK 27 removes the experimental JVM Compiler Interface (JVMCI) from HotSpot. This removal includes:

- Module `jdk.internal.vm.ci`.
- Modules `jdk.graal.compiler` and `jdk.graal.compiler.management`.
- JVMCI-specific compilation policies and configure flags.
- Options containing `JVMCI`.
- Option `-XX:+UseGraalJIT`.

If startup scripts or build systems use these modules/flags, re-evaluate the deployed compiler runtime. Do not assume `-XX:+UseGraalJIT` can be kept on HotSpot JDK 27. If your organization requires the Graal compiler, select a vendor-supported distribution/runtime and follow that vendor's documentation.

### 7.6. Obsolete Options: Still Accepted Yet Ineffective

**`--illegal-access`**

This option was used during the JDK 9–16 transition period. It became obsolete in JDK 17 and on JDK 27 is simply accepted and ignored with a warning. Remove `--illegal-access=permit`, `warn`, `debug`, or `deny` from configurations. Those values do not replace `--add-exports` or `--add-opens`.

**`-XX:[+|-]UseCompressedClassPointers`**

This flag was deprecated in JDK 25 and became obsolete in JDK 27. JVM 27 always uses compressed class pointers for objects; passing the old flag prints a warning that the option is ignored. Remove both enabled and disabled forms from startup commands.

### 7.7. Options Still Supported Yet Slated for Tightening

JDK 27 retains the following transitional options:

| Option | Current Status | Usage During Upgrade |
| --- | --- | --- |
| `--illegal-native-access` | Default `warn`; `deny` throws `IllegalCallerException`; option slated for future removal | Use `deny` in tests; grant `--enable-native-access` to needed modules |
| `--illegal-final-field-mutation` | Default `warn`; `deny` throws `IllegalAccessException`; option slated for future removal | Use `deny` in tests; enable `--enable-final-field-mutation` only for modules that truly need it |
| `-XX:+EnableDynamicAgentLoading` | Explicitly permits dynamic agent attach | Prefer loading agents at startup; verify whether dynamic loading can be disabled |

These are not removed options in JDK 27. They are mechanisms helping applications uncover dependencies before future defaults tighten. Do not mistake `--illegal-native-access=deny` for a removed option: it is a check mode that should be enabled in test/CI.

## 8. Upgrade Workflow from JDK 25 to JDK 27

### 8.1. Lock Baseline and Artifacts

Record before making changes:

- JDK vendor, version/build, and runtime architecture.
- JDK version used to compile and version used to run.
- Application artifact, direct dependencies, and transitive dependencies.
- Classpath/module path, native libraries, and Java agents.
- All JVM arguments from scripts, containers, service managers, and environment variables.
- Compatibility flags `--add-opens`, `--add-exports`, `--enable-native-access`, and `--enable-final-field-mutation`.

At the time of writing, Oracle JDK `27.0.1.1` is the latest GA update announced on 17/11/2026. This is an Oracle JDK reference point; for Temurin, Corretto, Zulu, or other distributions, verify the corresponding vendor build and security updates.

### 8.2. Run on the Target JDK Before Changing Source

If the application is currently compiled with JDK 25, run that artifact on JDK 27 before changing code. This separates runtime/behavior failures from issues introduced by source migration.

Follow this sequence:

1. Use the exact target environment's JDK 27.
2. Run a startup smoke test and save all stderr/stdout.
3. Record warnings about obsolete/deprecated options.
4. Exercise serialization, reflection, native integration, and instrumentation flows.
5. Run integration tests against real dependencies.
6. Capture stack traces of every `InaccessibleObjectException`, `IllegalAccessException`, `IllegalCallerException`, and JVM startup failure.

Once runtime errors are known, decide which dependencies to upgrade, code to fix, JVM options to update, or tools to replace.

### 8.3. Re-check Bytecode After Fixes

Use tools from the target JDK:

~~~bash
jdeps --jdk-internals --recursive --multi-release 27 --class-path "lib/*" app.jar
jdeprscan --for-removal --class-path "lib/*" app.jar
jnativescan --release 27 --class-path "app.jar:lib/*"
~~~

If the application uses multi-release JARs, select release 27 to analyze the exact class versions the runtime will load. Supply the real module path and dependencies to minimize missing-dependency results.

After fixing source and upgrading dependencies, re-run the scanners. Do not mark migration complete simply because the application starts cleanly.

### 8.4. Run Tests in Strict Verification Mode

One test profile you can use:

~~~bash
java \
  --illegal-native-access=deny \
  --illegal-final-field-mutation=deny \
  -XX:-EnableDynamicAgentLoading \
  -jar app.jar
~~~

This profile helps surface:

- Restricted JNI/FFM operations lacking native access grants.
- Unauthorized deep reflection mutating `final` fields.
- Tools or libraries attempting to attach agents after JVM startup.

If a module genuinely requires native access or `final`-field mutation, grant scoped permission to that module and document why. When testing dynamic agents, ensure needed profilers/APMs are loaded at startup or tested in a separate configuration; do not accidentally disable observability tooling that tests depend on.

`deny` modes and `-XX:-EnableDynamicAgentLoading` are for finding dependencies, not automatically suitable as production settings for every application.

### 8.5. Audit the Actual Process Command Line

Locate processes:

~~~bash
jcmd -l
~~~

Inspect JVM arguments of the exact PID:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
~~~

If the application has attach permissions, `RuntimeMXBean.getInputArguments()` can also record input arguments in diagnostics. Check both `JDK_JAVA_OPTIONS` and `JAVA_TOOL_OPTIONS` as they can inject options outside startup scripts.

Do not inspect only the command line in a developer's terminal. Container entrypoints, systemd units, Kubernetes environments, app servers, and CI runners can inject different options.

### 8.6. Upgrade Dependencies and Build Tools

For every library with reflective/native/agent integration:

- Check for a release supporting JDK 27.
- Read release notes regarding strong encapsulation, native access, and `final`-field mutation.
- Upgrade frameworks, bytecode generators, ORMs, serializers, mocking frameworks, profilers, and APM agents.
- Check Maven/Gradle plugins, test runners, and code coverage agents.
- Run tests on the exact JDK vendor/build that will be deployed.

Do not upgrade only direct dependencies. A transitive library can contain older bytecode or reflection code even when application source does not reference it directly.

## 9. Building a Compatibility Check Pipeline in CI

### 9.1. Separate Static Scans and Runtime Tests

A migration pipeline should have independent stages:

~~~mermaid
flowchart TD
    A["Build artifact and collect dependencies"] --> B["jdeps: JDK-internal APIs"]
    B --> C["jdeprscan: deprecated for removal"]
    C --> D["jnativescan: JNI / FFM"]
    D --> E["Inspect JVM args and environment"]
    E --> F["Run tests on target JDK"]
    F --> G["Native / final-field / agent strict mode"]
    G --> H["Integration tests and smoke tests"]
    H --> I["Remove unneeded compatibility flags"]
    I --> J["Save baseline and approve release"]
~~~

Do not collapse all results into a single pass/fail number. Every finding must be assigned an owner and categorized as: application code, third-party library, JVM option, native integration, or operations tooling.

### 9.2. Validate Options Before Starting the Application

You can use the target JDK to verify syntax and option acceptance:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

For a startup argument file, create a test copy and run the JVM with the application's exact option list while replacing the main class/JAR with `-version`. If any removed option is present, the JVM will fail while parsing arguments.

Do not use production to test an unverified flag list. Validate options separately, then run the application in staging.

### 9.3. Compile and Runtime Matrix

| Compile | Runtime | Purpose |
| --- | --- | --- |
| JDK 25, `--release 25` | JDK 25 | Current baseline |
| JDK 25, `--release 25` | JDK 27 | Detect runtime incompatibilities before recompiling |
| JDK 27, `--release 25` | JDK 27 | Confirm source still respects the Java 25 API baseline |
| JDK 27, `--release 27` | JDK 27 | Evaluate the build after upgrading the toolchain |

`--release` constrains API/source targets to the chosen release; it does not fully emulate an older JDK runtime. Running the real artifact on the target JDK remains mandatory.

### 9.4. Pipeline Completion Criteria

- `jdeps --jdk-internals` has no unexplained findings.
- `jdeprscan --for-removal` has no remaining for-removal APIs or has an approved remediation plan.
- `jnativescan` has identified all modules needing native access.
- Strict-mode tests show no unexpected native access or `final`-field mutation.
- No hidden dynamic agent attach remains.
- No removed or obsolete JVM options remain.
- Any retained compatibility flag has an owner, rationale, and review/removal date.
- Integration tests cover reflection, serialization, ORM, proxy, native library, and instrumentation paths.
- JDK vendor/version/build, startup arguments, and test results are saved in release evidence.

### 9.5. What Static Scans Cannot Prove

| Tool/Check | Can Detect | Cannot Prove |
| --- | --- | --- |
| `jdeps` | Static bytecode dependencies on JDK-internal packages | String-based reflection, runtime-generated logic, native behavior |
| `jdeprscan` | Deprecated Java SE APIs | Deprecated APIs in third-party libraries |
| `jnativescan` | Restricted JNI/FFM calls and `native` method declarations in scanned JARs | Native libraries loaded outside scanned JARs or behavior from native code |
| Grep source/config | Some reflection calls, JVM flags, agent configs | All runtime call paths or code inside binary dependencies |
| Integration tests | Behavior of executed flows | Untested flows or environment differences |

Therefore, static scan results must be combined with runtime tests, dependency inventories, and log observation. In particular, an application may not expose a reflection failure until a rare endpoint or specific deserialization branch runs.

## 10. Upgrade Failure Diagnostic Table

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| `InaccessibleObjectException` | Deep reflection into an unopened package | Upgrade library; if not yet possible, open only the exact package/module with `--add-opens` |
| `IllegalAccessError` when calling internal class | Package not exported to calling module | Replace API; `--add-exports` is only a temporary workaround |
| `NoClassDefFoundError` for `jdk.internal.*` | Internal module removed/absent from runtime | Remove internal dependency or change integration |
| `Unrecognized VM option` | JVM option removed or nonexistent on this vendor/runtime | Check release notes and remove/replace option |
| Option ignored warning | Option obsolete or no longer effective | Remove from startup config, verify new default |
| `IllegalCallerException` in native call | Module lacks native access grant under deny mode | Identify module and grant minimal `--enable-native-access` |
| `IllegalAccessException` during deserialization | Framework performs unauthorized `final`-field mutation | Upgrade framework; review constructors/factories/proxies |
| Dynamic agent loading warning or test fail | Tool attaches agent to a running JVM | Switch to `-javaagent` at startup or controlled opt-in |
| `Unsafe` memory-access warning | Library calls deprecated memory-access methods | Upgrade library or replace with `VarHandle`/FFM |
| JVM starts on JDK 25 yet fails on JDK 27 | Option/module removed in JDK 27 | Check removed options table, JVMCI, and classpath/module path |

### 10.1. Example: Resolving an `InaccessibleObjectException`

Suppose a stack trace shows an old library calling `setAccessible(true)` on a private field in `java.lang`.

1. Identify the artifact and version producing the stack frame.
2. Check whether a newer library release removes that reflective access.
3. Upgrade the dependency and re-run tests.
4. If an immediate upgrade is not possible, identify the source module, package, and target module.
5. Use a single scoped `--add-opens` for that exact package in staging to confirm the hypothesis.
6. Record the compatibility flag in the tech-debt ledger with a dependency upgrade deadline.
7. Remove the flag after upgrading the library and re-run integration tests.

Do not add `--add-opens java.base/java.lang=ALL-UNNAMED` across all environments just because of one stack trace from an old library. That flag opens wide access to all code on the classpath.

## 11. Practical Exercise: Preparing an Application for JDK 27

**Scenario:** a service is built with JDK 25. Startup scripts contain many legacy JVM flags; a serialization library uses reflection; the application calls a native library and a test agent attaches dynamically. The goal is to run on JDK 27 with minimal compatibility exceptions.

### Part A — Inventory

1. Record JDK vendor/version/build.
2. Collect startup commands from containers/services.
3. Check `JDK_JAVA_OPTIONS` and `JAVA_TOOL_OPTIONS`.
4. Find `--add-opens`, `--add-exports`, and `-XX` flags.
5. List libraries with reflection, JNI, FFM, or Java agents.

**Pass** when you have the real artifact list and JVM configuration.

### Part B — Static Scan

1. Run `jdeps --jdk-internals` with the real classpath/module path.
2. Run `jdeprscan --for-removal`.
3. Run `jnativescan --release 27`.
4. Save outputs and assign an owner to each finding.
5. Identify dependencies that could not be analyzed due to missing classpath entries.

**Pass** when no unexplained findings remain.

### Part C — Fix Reflective Access

1. Run integration tests on JDK 27.
2. Capture stack traces of any `InaccessibleObjectException`.
3. Upgrade the serialization framework if a supported version exists.
4. Add `--add-opens` only temporarily to confirm the issue, recording owner and deadline.
5. Run with `--illegal-final-field-mutation=deny`.
6. Verify records/immutable DTOs do not need `final`-field mutation after initialization.

**Pass** when serialize/deserialize flows work without unauthorized `final`-field mutation.

### Part D — Fix Native and Agent Access

1. Run `jnativescan` to find modules/JARs needing native access.
2. Run with `--illegal-native-access=deny`.
3. Grant `--enable-native-access` to modules that truly need it.
4. Run with `-XX:-EnableDynamicAgentLoading`.
5. Move needed agents to startup arguments if the tool supports it.
6. Verify native library loading and shutdown behavior.

**Pass** when native access is granted intentionally and no unexpected agent attach occurs.

### Part E — Clean Up JVM Options and Release

1. Remove RTM flags removed in JDK 25.
2. Remove launcher options removed in JDK 26/27.
3. Remove obsolete `--illegal-access` and `UseCompressedClassPointers`.
4. Check JVMCI modules/flags if Graal JIT was previously used.
5. Run the compile matrix, integration tests, and smoke tests.
6. Save JDK build, command lines, scanner outputs, and test results.

**Pass** when the application runs on JDK 27 without relying on removed or obsolete options.

## 12. Checklist Before Completing the Upgrade

### Dependencies and Internal APIs

- [ ] Ran `jdeps --jdk-internals` on the application and critical libraries.
- [ ] Audited reflection across source, configuration, and runtime stack traces.
- [ ] Ran `jdeprscan --for-removal` with the target JDK.
- [ ] Checked `sun.misc.Unsafe` memory-access methods.
- [ ] Identified every compatibility flag and its owner.

### Reflection and Module Access

- [ ] Distinguished `--add-exports` from `--add-opens`.
- [ ] Removed `--illegal-access`.
- [ ] Avoided opening whole packages/modules without specific justification.
- [ ] Checked `final`-field mutation with deny mode.
- [ ] Upgraded serialization/ORM/DI/mock frameworks where needed.

### Native and Instrumentation

- [ ] Ran `jnativescan`.
- [ ] Enabled native access for required modules.
- [ ] Ran tests with `--illegal-native-access=deny`.
- [ ] Checked dynamic agent loading.
- [ ] Loaded agents/profilers via supported mechanisms.

### JVM Options and Release

- [ ] Removed RTM flags removed in JDK 25.
- [ ] Removed launcher options removed in JDK 26/27.
- [ ] Removed `-noverify` or `-Xverify:none`.
- [ ] Removed obsolete `UseCompressedClassPointers` or `--illegal-access`.
- [ ] Checked JVMCI/Graal JIT if previously used.
- [ ] Tested on the exact target JDK vendor/build.
- [ ] Checked the vendor's latest security updates.

## 13. Self-Assessment Questions

1. Why do dependencies on `jdk.internal.*` create compatibility risks?
2. Since which JDK has strong encapsulation been applied by default?
3. Which kind of dependencies does `jdeps --jdk-internals` detect?
4. Why does `jdeps` not detect all reflective access?
5. Which category of deprecated APIs does `jdeprscan` not report?
6. How does `jnativescan` help audit JNI/FFM?
7. What is the difference between `--add-exports` and `--add-opens`?
8. Why does `--illegal-access` no longer restore reflective access?
9. Why does `sun.misc.Unsafe` still exist yet require migration?
10. Which APIs typically replace `Unsafe` memory access?
11. Why did JDK 26 start warning when deep reflection mutates `final` fields?
12. Does `--add-opens` automatically grant permission to mutate `final` fields?
13. What does `--illegal-final-field-mutation=deny` test for?
14. Since which JDK do native access restrictions affect JNI and FFM?
15. When should `--enable-native-access` be used?
16. Why should native access be granted to specific modules?
17. How does dynamic agent loading differ from `-javaagent` at startup?
18. What issue does `-XX:-EnableDynamicAgentLoading` help uncover?
19. Which RTM options were removed in JDK 25?
20. Which legacy launcher options were removed in JDK 26?
21. Which options removed in JDK 27 have replacements?
22. Why do `-noverify` and `-Xverify:none` have no replacement?
23. How did JDK 27 change HotSpot's JVMCI/Graal JIT?
24. Why is `UseCompressedClassPointers` considered obsolete in JDK 27?
25. Why should the artifact be run on the target JDK before recompiling?
26. Which environment variables should be checked for injected JVM options?
27. Why must static scans be paired with runtime integration tests?
28. What details must a compatibility flag have before being accepted?

## 14. References

- [Oracle JDK 27 — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): strong encapsulation, add-exports/add-opens, Unsafe, Security Manager, native access, and final-field mutation.
- [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): native access, final-field mutation, deprecated/obsolete/removed options.
- [Oracle JDK 27 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html): JVMCI removal, removed launcher options, obsolete `UseCompressedClassPointers`, and HotSpot changes.
- [Oracle JDK 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): RTM options removed in JDK 25.
- [Oracle JDK 25 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/25/migrate/removed-tools-components.html): APIs, VM options, and components removed/deprecated in JDK 25.
- [Oracle JDK 26 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/26/migrate/removed-tools-components.html): launcher options and VM options removed/deprecated in JDK 26.
- [Oracle JDK 27 — jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): dependency analysis and finding JDK-internal APIs.
- [Oracle JDK 27 — jnativescan Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html): scanning JNI, FFM restricted methods, and modules needing native access.
- [OpenJDK JEP 403 — Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/403): strong encapsulation from JDK 17.
- [OpenJDK JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471): path to replacing Unsafe memory access.
- [OpenJDK JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): native access restrictions and opt-in for JNI/FFM.
- [OpenJDK JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451): warnings and roadmap for restricting dynamic agent loading.
- [OpenJDK JEP 500 — Prepare to Make Final Mean Final](https://openjdk.org/jeps/500): warnings and roadmap for restricting final-field mutation via deep reflection.
- [OpenJDK JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): Security Manager disabled since JDK 24.
