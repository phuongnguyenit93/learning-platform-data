# Building a Source, Binary, and Behavioral Compatibility Matrix from Java 21 or Java 23

> **Chapter: Upgrading Applications to Java 24.** When migrating an application from **Java 21 (LTS)** or **Java 23 (non-LTS)** to **Java 24**, you cannot conclude "compatibility" just because `javac` succeeds or the JVM starts up. You must verify at least **three independent axes**: **source compatibility** (source code compiles with the new JDK), **binary compatibility** (JAR/class files and dependencies link, load, and run), and **behavioral compatibility** (functionality, security, performance, and operations remain free of unintended changes). Java 24 was released in **03/2025** as a **non-LTS** release; as of **29/11/2026**, long-term production plans should choose a JDK **that is still maintained**, such as **Java 25 LTS**, though the Java 21/23 → 24 matrix remains a useful analysis step for any 21 → 25/27 path. Only apply migration paths **that are still valid on current JDKs**, and do not keep obsolete compatibility flags as a long-term solution.

## 1. Understanding the Three Compatibility Layers

| Layer | Question to Answer | Data to Inspect | Incompatibility Symptoms |
| --- | --- | --- | --- |
| **Source** | Does existing `.java` code compile with JDK 24 `javac`, targeting the intended Java language level and APIs? | Compiler errors/warnings, annotation processors, `--release`, compile dependencies | `cannot find symbol`, changed signatures, removed APIs, annotation processors not running |
| **Binary / linkage** | Do JAR/class files **already compiled** on 21/23 run with JVM 24 and new dependencies? | Class-file major/minor, module graph, classloader, libraries, SPI/JNI/agents | `UnsupportedClassVersionError`, `NoSuchMethodError`, `NoClassDefFoundError`, `IllegalAccessError`, native loading errors |
| **Behavioral / operational** | Given the same data, does the service maintain acceptable **business results, security level, SLA, and resource usage**? | Integration/contract tests, TLS handshake, locale/time zone, GC/JIT, monitoring, and performance | Changed date/currency formatting, TLS failures, Security Manager-dependent code breaking, p99 increases, memory pressure |

These axes **are related, yet do not imply one another**:

- **Source PASS, binary FAIL:** new code compiles successfully on JDK 24, but production accidentally runs **JVM 21**, or mixes JARs with different ABI/API versions.
- **Binary PASS, behavior FAIL:** Java 21 class files still load on JVM 24, but **TLS_RSA cipher suites are disabled**, causing connections to a legacy peer to fail.
- **Source FAIL, binary can still PASS:** source code using a changed API may fail to recompile, while an **old JAR** can still run along certain execution paths.
- **All unit tests PASS, production can still FAIL:** a JNI/TLS branch, annotation-generated code, or native launcher issue only surfaces in real deployment.

```mermaid
flowchart TD
    A["Artifact and JDK 21/23 baseline"] --> B["Binary: run old artifact on JVM 24"]
    A --> C["Source: recompile with javac 24"]
    B --> D["Runtime: module linkage, classloader, native deps"]
    C --> D
    D --> E["Behavior: business logic, TLS, locale, GC, latency"]
    E --> F{"All gates pass?"}
    F -->|Yes| G["Canary / staged rollout and monitor"]
    F -->|No| H["Classify error + fix + repeat tests"]
    H --> B
```

**The goal of the matrix** is to identify *what you are testing and with what evidence*, avoiding changing code and JDK simultaneously and then being unable to isolate the cause of a regression.

## 2. How Starting Points Differ Between Java 21 and Java 23

| Factor | **From Java 21 → Java 24** | **From Java 23 → Java 24** |
| --- | --- | --- |
| Release lifecycle | 21 is **LTS**, with many production systems continuing to receive vendor patches | 23 is **non-LTS**, typically an upgrade step in a six-month cadence |
| Skipped releases | **22, 23, and 24** — must review changes across all 3 | **24** — focus on a single release delta |
| Virtual threads | **JEP 444 final since 21**; JDK 24 JEP 491 reduces carrier pinning from `synchronized` | Virtual threads already present; observe differences in monitor pinning |
| Foreign Function & Memory | **JEP 454 final in JDK 22** — quite different from FFM preview in JDK 21 | Final FFM API already present since 22 |
| Default annotation processing | **Changed in JDK 23:** `javac` does not run processors from the classpath unless explicitly requested/configured | This policy **already existed** in JDK 23, usually not a new delta |
| Locale data | **COMPAT locale provider removed in JDK 23**; must move to CLDR and test i18n | That change already occurred upon reaching 23 |
| Security Manager | Deprecated for removal since 21, though some usages still ran; **permanently disabled in JDK 24** | JDK 23 was still pre-JEP 486; disabled in 24 |
| ZGC | 21 had non-generational/generational options; 23 made generational default; **24 removes non-generational** | 23 defaulted to generational while keeping old mode; 24 keeps only generational mode |
| Internal Unsafe | JDK 23 marked memory-access methods **for removal**; JDK 24 starts runtime warnings | JDK 23 had compile warnings; 24 adds runtime warnings |
| TLS static RSA | Only disabled per legacy list/config | **JDK 24 SunJSSE adds `TLS_RSA_*` to disabled-by-default** in both paths |
| Windows x86-32 | Windows 32-bit port was deprecated in 21; **removed in 24** | Removed in 24 |
| New APIs | Adds Stream Gatherers, Class-File API, ML-KEM, ML-DSA, etc. | APIs finalized/implemented in 24 are also new additions |
| Preview from older versions | Java 21 preview bytecode **does not run as-is on 24** | Java 23 preview bytecode **does not run as-is on 24** |

**Do not reduce Java 21 → 24 to only the JEPs released in 24.** Beyond the 24 delta, you must check Java 22/23 changes, such as FFM moving from preview to final, annotation processing defaults, and the COMPAT locale provider.

### Going Through 22 Then 23 Is Not Required

There is no requirement to deploy Java 22, then 23, before moving to 24. You can **upgrade directly from JDK 21 → 24**, but **you must inventory the cumulative changes and dependencies** across intermediate releases. For production in late 2026, **21 LTS → 25 LTS** generally makes more operational sense than deploying non-LTS Java 24 as a long-term target.

## 3. SOURCE Compatibility Matrix — Compiling Old Code with the New JDK

**Source compatibility** examines whether existing code **can be parsed and compiled by the target compiler** under a chosen Java language/API level.

| Source item | Java 21 → 24 | Java 23 → 24 | Action needed |
| --- | --- | --- | --- |
| Code using only stable Java SE and target 21/23 | Usually recompiles | Usually recompiles | Use `javac --release 21` or `--release 23` for the corresponding contract |
| APIs removed between releases | **Check JDK 22, 23, 24** | Check JDK 24 | Review migration guides; do not try to suppress compiler errors |
| Annotation processors auto-discovered on classpath | **No longer run implicitly since JDK 23 javac** | Already changed in JDK 23 | Configure explicit processor path/class and `-proc:full` policy |
| Java 21 preview source | Must update code to corresponding JDK 24 syntax/API or final API | — | Do not use `--enable-preview --release 21` on the JDK 24 compiler |
| Java 23 preview source | — | Must update/recompile with **JDK 24** preview | Follow the corresponding JEP, do not just flip a flag |
| JDK internal APIs | May lose access / already deprecated | Same | `jdeps --jdk-internals`; replace with supported APIs |
| Lombok, MapStruct, processors, bytecode tooling | Need tool versions that understand the JDK 24 compiler | Same | Upgrade libraries/compiler plugins first, verify generated sources |
| Java 24-only dependencies | Do not exist in the 21 contract | Do not exist in the 23 contract | Use `--release 24` and confirm acceptance of dropping old runtime support |

### 3.1. Use `--release`, Not Just `-source`/`-target`

On **JDK 24**, the following commands serve different purposes:

```sh
# Keep the Java 21 language/API contract:
javac --release 21 -d out-21 src/com/example/Main.java

# Keep the Java 23 language/API contract:
javac --release 23 -d out-23 src/com/example/Main.java

# Actively choose Java 24 APIs and class-file target:
javac --release 24 -d out-24 src/com/example/Main.java
```

**`--release N`** simultaneously checks **syntax, standard library APIs, and bytecode target** matching release N. It is the right choice over `-source N -target N` when you need to prevent code from accidentally using APIs introduced only in newer JDKs.

**Important:**

- `--release 21` does not mean the application "runs like JVM 21" with respect to GC, TLS, locale, JIT, or defaults.
- `--release 21` does not guarantee that third-party libraries were also compiled for 21.
- `--release 24` produces class files **that cannot run on JVM 21/23**.
- `--release` must be a **compiler-supported value**; a later JDK may drop compilation support for overly old releases. Check `javac --help` on the exact JDK.
- **Preview features** apply only to **the release of the running `javac`**; the JDK 24 compiler does not use `--enable-preview --release 23` to recompile 23 preview source.

### 3.2. Annotation Processing: The Change Happened in JDK 23

Since **JDK 23 (JDK-8321314)**, `javac` **no longer runs annotation processors automatically by default** just because they appear on the classpath. A project jumping directly from JDK 21 to 24 may encounter:

- Generated sources / implementation classes fail to be created.
- Classes such as `GeneratedMapper`, `Dagger...`, or factory/serialization adapters are missing.
- Builds pass simple unit tests, yet packaged code is missing generated files.

Configure the compiler explicitly; for example, **demonstrating `javac` only with placeholder paths**:

```sh
javac --release 21 -proc:full \
  --processor-path libs/processor-and-dependencies.jar \
  -cp libs/application-api.jar \
  -d out \
  src/com/example/Main.java
```

In Maven/Gradle projects, update the compiler plugin and declare **annotation processor dependencies/path** according to the version's documentation. **Reverting to automatic execution of any processor dropped onto the classpath is not recommended**: explicitly configuring processors and dependency sources is safer.

### 3.3. Actually Removed APIs

The Oracle JDK 24 Migration Guide lists:

| Release removed | Example Java SE API | Affected path |
| --- | --- | --- |
| **JDK 22** | `Thread.countStackFrames()` | 21 → 24 |
| **JDK 23** | `Thread.suspend()`, `Thread.resume()`, certain `ThreadGroup` APIs; certain `javax.management.loading.MLet*` types | 21 → 24 |
| **JDK 24** | `java.awt.Window.warningString`, `javax.naming.Context.APPLET` | **Both 21 → 24 and 23 → 24** |

This is an **example list based on the migration guide**, not every change across libraries and JDK internals. APIs that are **actually removed** can cause compiler errors for source and binary-link errors for old class files. **Do not confuse with `@Deprecated(forRemoval=true)`**: many APIs marked for removal **still exist** in JDK 24.

## 4. BINARY Compatibility Matrix — JAR/Class Files and Linkage

**Binary compatibility** is the ability of already-compiled code to continue **loading classes and resolving links** against the JVM and libraries at runtime. Java SE generally maintains the ability to run non-preview class files from older releases, **but that is not a guarantee that every application binary or JNI library will work unchanged**.

| Artifact / component | JVM 21 | JVM 23 | JVM 24 | Conditions |
| --- | --- | --- | --- | --- |
| Non-preview **Java 21 class file, major 65.0** | **Supported** | **Supported** | **Supported** | Provided dependencies, APIs, access, and behavior are compatible |
| Non-preview **Java 23 class file, major 67.0** | **Not supported** | **Supported** | **Supported** | JVM 21 does not recognize major 67 |
| Non-preview **Java 24 class file, major 68.0** | **Not supported** | **Not supported** | **Supported** | Cannot run on JVMs older than 24 |
| **Java 21 preview class file, major 65.65535** | Only **JDK 21 with `--enable-preview`** | **No** | **No** | Preview bytecode is release-bound |
| **Java 23 preview class file, major 67.65535** | **No** | Only **JDK 23 with `--enable-preview`** | **No** | Must recompile under the new release rules |
| **Java 24 preview class file, major 68.65535** | **No** | **No** | Only **JDK 24 with `--enable-preview`** | Should not be kept as a long-term artifact |
| JAR from 21/23 using only APIs present in 24 | Per target | Per target | **Likely to run** | Requires testing linkage and runtime behavior |
| JAR calling APIs **removed** in 24 | Depends on old JDK | Depends on old JDK | **May fail when invoked** | e.g., `NoSuchMethodError` or `NoSuchFieldError` |
| JNI DLL / native agent | Per OS/JVM ABI | Per OS/JVM ABI | Per OS/JVM ABI | **Do not** confuse Java class-file compatibility with native binary compatibility |

**This is class-file compatibility, not product testing.** A 65.0 class file can be loaded by JVM 24, yet code relying on `SecurityManager` or an outdated TLS peer will still change behavior.

### 4.1. Preview Bytecode Does Not Carry Over to the Next Release

The JVM marks preview-dependent class files with **minor version 65535**, for example:

```text
Java 21: 65.0      (normal), 65.65535      (preview)
Java 23: 67.0      (normal), 67.65535      (preview)
Java 24: 68.0      (normal), 68.65535      (preview)
```

**Rule:** a `65.65535` class file is only accepted by a **Java 21** JVM with Java 21's own preview enabled; JVM 24 cannot run it **even with `--enable-preview`**. The same applies to `67.65535`. When a preview JEP changes state or API, you must **update source code, recompile on the target release, and test**.

To inspect a class file:

```sh
# Example, class built in out-21:
javap -verbose -classpath out-21 com.example.Main
```

Look for the two lines **`major version`** and **`minor version`**. In large JARs, inspect **multiple classes and dependencies**, rather than concluding about the whole artifact from the `Main` class alone.

### 4.2. Binary-Link Errors and Their Causes

| Error | Common meaning | Check first |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Class file has a newer major version than the JVM, or mismatched preview bytecode | `java --version`, `javap -verbose`, compiler `--release` |
| `NoSuchMethodError` | Bytecode invokes a method **without a matching signature** at runtime | Dependency versions, removed APIs, mixed JARs |
| `NoSuchFieldError` | Referenced field is missing or changed descriptor | API removals, dependency/classpath conflicts |
| `NoClassDefFoundError` | JVM cannot define/load a required class | Dependencies, module graph, initialization failure |
| `ClassNotFoundException` | Classloader actively searched but could not find the class | Classpath, modules, generated classes, SPI |
| `IllegalAccessError` | Binary accesses a member/package/module that is no longer permitted | JPMS, access modifiers, runtime libraries |
| `InaccessibleObjectException` | Deep reflection into an element not opened to the caller | Reflection/JPMS opens; do not rely on bypassing access |
| `ServiceConfigurationError` | ServiceLoader cannot find or instantiate a provider | `META-INF/services`, module `provides/uses`, runtime image |
| `UnsatisfiedLinkError` | DLL/SO/JNI library missing, wrong ABI, or fails to load | Native architecture, loader path, transitive libs |
| `VerifyError` / `ClassFormatError` | Invalid instrumentation, generated bytecode, or class-file format | ASM/Byte Buddy/agent/plugin version for class major 68 |

**Do not pick a workaround based solely on the exception name.** `NoClassDefFoundError` can originate from an earlier **static initializer** failure; an `UnsatisfiedLinkError` can be caused by a **transitive native DLL** rather than just a missing file.

### 4.3. Run the Old Artifact Before Recompiling

Oracle recommends **trying to run the existing application on the target JDK before recompiling**. This separates:

- **Runtime incompatibility**: old classes fail to run due to API/module/security/native environment issues.
- **Compile-tool incompatibility**: compiler/plugin/annotation processors or source syntax are incompatible with the new JDK.

For example, given a JAR **built on JDK 21** with main class `com.example.Main`:

```sh
# Do not rebuild before the runtime baseline step:
java --version
java -cp dist/app-21.jar com.example.Main
```

Use the actual JDK 24 for the target run, while running the baseline separately on JDK 21 or JDK 23. If the JAR has an appropriate `Main-Class` manifest entry, you can use `java -jar dist/app-21.jar`.

**Do not take a single JDK 24 binary and rename directories to fake having JDK 21/23**: a test matrix requires **real runtimes**, with clear vendor/patch and artifact checksums.

### 4.4. Tools for Observing Static Dependencies

```sh
# JDK 24: find modules required by a JAR.
jdeps --print-module-deps --class-path "libs/*" dist/app.jar

# Detect dependencies on JDK internal APIs.
jdeps --jdk-internals --recursive --class-path "libs/*" dist/app.jar

# Report references to APIs deprecated for removal.
jdeprscan --release 24 --for-removal --class-path "libs/*" dist/app.jar

# View the module descriptor of a modular JAR.
jar --describe-module --file dist/app.jar
```

**Dependencies must be prepared at the proper path**. `jdeps` is **static analysis**: reflection, dynamic class loading, native calls, runtime-generated classes, and ServiceLoader configurations may not be fully identified. `jdeprscan` only helps detect APIs marked deprecated; it does not replace checking the **removed API list** or running the application.

**Do not simply run `jdeps --ignore-missing-deps`** and treat the result as "error-free": that option can hide the exact issue you need to investigate.

### 4.5. Multi-Release JARs, Modules, and Java Agents

When a JAR contains a `META-INF/versions/` directory, the JVM may select different class files depending on the runtime feature version. Inspect **all important variants** using `jar tf` and `jdeps --multi-release 24` when appropriate.

If using the module system:

- Inspect `module-info.class`, `requires/exports/opens/uses/provides`.
- Verify `ServiceLoader` and provider modules packaged into the runtime image.
- Do not scatter `--add-opens` indiscriminately as a long-term upgrade strategy; use it only as a controlled workaround for unfixed dependencies.
- Update Java agents, instrumentation, and bytecode frameworks to understand JDK 24 **class file major 68**.
- With `jlink`, retain the **module graph actually needed at runtime**, especially service modules, timezone/charset data, or dependent modules.

## 5. BEHAVIOR Compatibility Matrix — Areas Where Java 24 Commonly Introduces Changes

| Affected area | **Java 21 → 24** | **Java 23 → 24** | Test gate |
| --- | --- | --- | --- |
| **Security Manager** | From deprecated mechanism → **permanently disabled** per JEP 486 | **Disabled** in JDK 24 | Startup, authorization path, sandbox/permission assumptions |
| **TLS cipher suite policy** | `TLS_RSA_*` disabled by default per JDK 24 policy | Same | TLS 1.2/1.3 handshake, mTLS, certificate/hostname validation |
| **sun.misc.Unsafe** | Adds JEP 471 (terminal deprecation) then JEP 498 (runtime warnings) | JEP 498 adds runtime warnings | Startup/logs, `=debug`, `=deny` in CI |
| **JNI/FFM restricted access** | JEP 472 prepares native access restrictions; FFM final since 22 | JEP 472 warnings | Native library loads, logs, proper `--enable-native-access` |
| **ZGC** | From mode choice in 21 → **generational only** | Non-generational removed in 24 | GC init logs, stalls, live set, latency |
| **Virtual threads/`synchronized`** | JEP 491 reduces pinning when a virtual thread blocks on Java monitors | Same | Concurrency, deadlock/starvation, throughput/p99 |
| **Default/locale/time zones** | COMPAT provider removed since JDK 23; CLDR/tzdata updates | CLDR/tzdata/locale updates | Golden tests for date/number/currency formatting, timezone |
| **GC/JIT** | G1 JEP 475 and many VM changes across 22–24 | JEP 475 | CPU/heap/GC logs/JFR, p95/p99, startup |
| **Platform port** | Windows x86-32 deprecated since 21 → **removed** in 24 | Windows x86-32 removed in 24 | OS/CPU/JVM, JNI binary, installers |
| **Annotation processing** | Different default since 23 (affects **build behavior**) | Already changed in 23 | Generated sources, processor outputs, build reproducibility |
| **Providers & crypto** | ML-KEM/ML-DSA added in 24 | Same | `Security.getProviders()`, key formats, interop |
| **AOT/packaging** | JEP 483/493 add optimization/build mechanisms | Same | Training cache matching artifact, `jlink` module/runtime correctness |

**No JEP performance figure is a throughput guarantee for your service.** Even with unchanged code, JIT/GC/CPU quotas, thread scheduling, object layouts, and container setup can yield different results.

### 5.1. Security Manager — A Critical Behavioral Difference

JDK 24 **JEP 486** **permanently disables the Security Manager**. Applications that previously relied on `System.setSecurityManager(...)`, security policy files, or `Permission`-based sandboxing **need a security architecture change**, not just a runtime flag tweak.

Viable approaches today:

- Use **OS/container/process isolation**, service-boundary policies, and appropriate access controls.
- Do not use an obsolete `-Djava.security.manager=...` to "restore" the Java sandbox.
- Test logic paths **that previously assumed the Security Manager would block access** — some applications may keep running while *having lost their original protection*.
- For untrusted plugin systems, design **process isolation, resource limits, authentication, and serialization boundaries** instead of trusting the Security Manager.

### 5.2. TLS Security Defaults — Handshakes Can Change Even If the JAR Does Not

**JDK 24** adds `TLS_RSA_*` by default to **`jdk.tls.disabledAlgorithms`**. TLS 1.2 suites using **static RSA key exchange** lack forward secrecy and are disabled by default. This **differs** from TLS 1.2 suites using **ECDHE_RSA authentication** and TLS 1.3 suites.

For example:

```text
TLS_RSA_WITH_AES_128_GCM_SHA256       # Static RSA KEX: disabled by default
TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256 # ECDHE KEX + RSA signature: does not match TLS_RSA_*
TLS_AES_128_GCM_SHA256                # TLS 1.3 suite
```

If the app can no longer complete a handshake with an old server:

1. Capture `javax.net.debug=ssl,handshake` in a test environment.
2. Check what **ServerHello** selected or where the handshake was rejected.
3. Identify the TLS version, cipher, certificate, named groups, and truststore.
4. Upgrade the peer to ECDHE+AEAD/TLS 1.3 instead of removing default restrictions.
5. Do not use a "trust all" `TrustManager` for a "quick test" when handshakes fail.

**Do not overwrite the entire `jdk.tls.disabledAlgorithms` property with an old list**: you might inadvertently re-enable algorithms that the new JDK intentionally blocks.

### 5.3. Locale / i18n and Time Data

Moving **21 → 24** crosses the **removal of the COMPAT locale provider in JDK 23**. Avoid legacy `java.locale.providers=COMPAT` configuration; check applications that depend on month names, numeric separators, currency formatting, language names, and CLDR/tzdata data.

**Do not directly compare formatted strings that depend on the default locale** if test environments use a different locale/time zone than production. Specify `Locale`/`ZoneId` explicitly in business code, use context-aware golden tests, and preserve published data contracts.

## 6. Java 24 Feature Matrix: Standard, Preview, Incubator, Experimental, and VM Changes

Only after the application **is compatible** should the team decide whether to adopt Java 24 features. **Do not lump every JEP into a single "stable Java 24 APIs" bucket.**

| JEP / capability | Status **in Java 24** | Impact on source/binary/behavior | Guidance still valid on newer JDKs |
| --- | --- | --- | --- |
| **JEP 484 — Class-File API** | **Final / standard API** | For tools reading/generating/transforming class files, can replace internal ASM dependencies | Prefer the standard API when building bytecode tooling |
| **JEP 485 — Stream Gatherers** | **Final / standard API** | Adds `Stream.gather(...)` and `Gatherer` for custom intermediate operations | Usable on runtimes with the API; not suitable for `--release 21` |
| **JEP 491 — Virtual Threads without Pinning under `synchronized`** | **Released VM improvement** | No new syntax/API; changes scheduling/scalability | Use standard virtual threads, measure remaining pinning in native/FFM paths |
| **JEP 475 — Late Barrier Expansion for G1** | **HotSpot C2 implementation** | Reduces compiler overhead for G1, does not change Java semantics | Measure JIT/GC under real load, do not add an "enable JEP475" flag |
| **JEP 483 — AOT Class Loading & Linking** | **Production capability, requires AOT cache workflow** | Can reduce startup when cache matches | Create/train/cache the matching artifact, do not enable "AOT" blindly |
| **JEP 493 — Linking Runtime Images without JMODs** | **Runtime image build/link capability** | Affects `jlink` toolchain and how JDKs are built | Check JDK build capabilities, do not equate with JAR compatibility |
| **JEP 490 — ZGC generational-only** | **VM removal / behavior** | Flags selecting non-generational mode no longer have effect | `-XX:+UseZGC`; inspect GC logs/latency |
| **JEP 496 — ML-KEM** | **Standard JCA/JCE implementation** | Post-quantum key encapsulation via `KEM` provider | Use standardized protocols, do not infer TLS automatically uses hybrid |
| **JEP 497 — ML-DSA** | **Standard JCA implementation** | Post-quantum digital signatures; test key/certificate interop | Distinguish signature from KEM, use the proper provider/suite |
| **JEP 487 — Scoped Values** | **Fourth Preview** | JDK 24 preview API; code may change across releases | **Finalized in JDK 25 JEP 506**; write long-term code against the final API |
| **JEP 499 — Structured Concurrency** | **Fourth Preview** | API + lifecycle of `StructuredTaskScope` change across preview rounds | Check the exact API of target JDK; **still preview in JDK 27** |
| **JEP 478 — KDF API** | **Preview** | `javax.crypto.KDF` preview in JDK 24 | **Finalized in JDK 25 JEP 510**; prefer the final API or appropriate provider |
| **JEP 492 — Flexible Constructor Bodies** | **Third Preview** | Java preview syntax in 24 | **Finalized in JDK 25 JEP 513**; prefer the final version |
| **JEP 494 — Module Import Declarations** | **Second Preview** | Preview syntax in 24 | **Finalized in JDK 25 JEP 511**; consider minimum Java version |
| **JEP 495 — Simple Source Files and Instance Main Methods** | **Fourth Preview** | JDK 24 preview syntax | **Finalized in JDK 25 JEP 512**; do not keep old preview source as-is |
| **JEP 488 — Primitive Types in Patterns...** | **Second Preview** | Java language preview, subject to change | Check preview/final status of target release before adopting |
| **JEP 489 — Vector API** | **Ninth Incubator** | `jdk.incubator.vector` requires adding module; API is not yet Java SE standard | Use only intentionally with proper module/runtime packaging |
| **JEP 450 — Compact Object Headers** | **Experimental HotSpot feature** | Not default in Java 24; experimental flag and layout change | Benchmark with the exact JDK/flags, do not assume as automatic baseline |
| **JEP 486 — Disable Security Manager** | **Removal/behavior** | Legacy sandbox no longer operates as before | Eliminate designs dependent on Security Manager |
| **JEP 472/498 — Native/Unsafe warnings** | **Warnings / preparation for restrictions** | Logs and runtime policies can change | Migrate to FFM/VarHandle, test with `=deny` |

**Three key principles:**

1. **Final/standard** means the API has a stable Java SE contract **in the release it shipped**, but if you use the new API with `--release 21`, the compiler must still reject it.
2. **Preview** only runs on **that exact release**, typically requiring `--enable-preview` for source/VM; do not put JDK 24 preview artifacts onto JVM 25/27 and expect compatibility.
3. **Incubator** and **experimental** are distinct mechanisms from preview, with their own modules/flags/mutability. Do not use a single `--enable-preview` flag to try to turn everything on.

### Choosing a Target Between 2025 and Late 2026

If the **learning target** is Java 24: use JDK 24 in a dedicated lab/CI to reproduce behavior and verify source/binary. If the **current production target** is the goal: consider maintained JDK 25 LTS/vendor builds, cross-check features **finalized in 25** and features **still in preview in 27**.

**Do not infer from "JDK 24 has ML-KEM" that "JDK 24 SunJSSE automatically negotiates hybrid ML-KEM TLS 1.3".** Hybrid TLS integration is a separate topic (JEP 527 in JDK 27 and certain vendor LTS backports).

## 7. Self-Contained Java Example: Capturing Behavioral Baselines on JVM 21, 23, and 24

Create the file **`src/com/example/MigrationProbe.java`**. The program uses **only stable Java 21 APIs**, so it can be compiled with `--release 21` and the **exact same class artifact** can be run on all three JVMs.

```java
package com.example;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.charset.Charset;
import java.security.Security;
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Arrays;
import java.util.Locale;
import javax.net.ssl.SSLContext;

public final class MigrationProbe {

    public static void main(String[] args) throws Exception {
        Locale vietnamese = Locale.forLanguageTag("vi-VN");

        System.out.println("java.version=" + System.getProperty("java.version"));
        System.out.println("java.vendor=" + System.getProperty("java.vendor"));
        System.out.println("java.vm.name=" + System.getProperty("java.vm.name"));
        System.out.println("os.arch=" + System.getProperty("os.arch"));
        System.out.println("charset=" + Charset.defaultCharset().name());
        System.out.println("defaultLocale=" + Locale.getDefault());
        System.out.println("defaultZone=" + ZoneId.systemDefault());

        String date = DateTimeFormatter
                .ofLocalizedDate(FormatStyle.LONG)
                .withLocale(vietnamese)
                .format(LocalDate.of(2026, 11, 29));
        String number = NumberFormat.getNumberInstance(vietnamese)
                .format(1_234_567.89);

        System.out.println("viDate=" + date);
        System.out.println("viNumber=" + number);

        String constraints = Security.getProperty(
                "jdk.tls.disabledAlgorithms");
        System.out.println("TLS policy=" + constraints);

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(null, null, null);

        String[] defaults =
                tls.getDefaultSSLParameters().getCipherSuites();
        System.out.println("TLS defaults count=" + defaults.length);
        System.out.println("TLS_RSA enabled-by-default count="
                + Arrays.stream(defaults)
                        .filter(s -> s.startsWith("TLS_RSA_"))
                        .count());

        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.println("GC bean=" + bean.getName());
        }
    }
}
```

### Compile Once Targeting Java 21

```sh
# On JDK 24, use only Java 21 APIs and bytecode target.
mkdir -p out-21
javac --release 21 -d out-21 src/com/example/MigrationProbe.java

# Inspect major version; a normal Java 21 class is 65.0.
javap -verbose -classpath out-21 com.example.MigrationProbe
```

### Run the **Same `out-21` Directory** Across JVMs

```sh
# Each of the following commands must run with the exact version's JDK binary:
java -cp out-21 com.example.MigrationProbe

# When GC logs of the target JVM are needed:
java -Xlog:gc*=info -cp out-21 com.example.MigrationProbe
```

In a real CI matrix, **JDK 21/23/24 are three distinct runtime executables**. Collect stdout into artifacts named by JDK/vendor/patch, then compare them.

| Output line | Proper interpretation |
| --- | --- |
| `java.version`, `java.vendor`, `os.arch` | Proves actual runtime; do not use as business result |
| `viDate`/`viNumber` | Detects CLDR/localization changes that may affect UI or data exports |
| `TLS policy` | Security property of the **current JDK**, distinct from system properties |
| `TLS_RSA enabled-by-default count` | Policy signal, **does not substitute for a TLS handshake** |
| `GC bean` | Collector present in the JVM; name may vary by version |
| `charset`/`defaultLocale`/`defaultZone` | Environment inputs to pin so tests are reproducible |

**Do not write rigid assertions** expecting every runtime to print the same `TLS policy` or `GC bean`: those values **have valid reasons to change** across versions/vendors/configs. Gates should verify **desired functionality and constraints**, while recording differences for analysis.

### Extending into Business Golden Tests

- For dates or numbers on the wire/API: use **explicit locale/format** formatters per contract, without relying on JVM default locale.
- For monetary amounts: use `BigDecimal` with explicit rounding mode, not `double` when currency precision is required.
- For log timestamps: use `Instant`/UTC or a policy-defined zone; separate display from persistent storage.
- For TLS: test **real connections** to a test peer, verifying negotiated cipher/protocol and certificate validation.
- For services/APIs: snapshot **JSON schemas, error responses, ordering, pagination, timestamps, encoding, and Unicode**; do not just compare diagnostic lines.

## 8. CI Matrix: Testing Compile Target and Runtime Target Independently

A proper CI test must separate **compile JDK**, **`--release` target**, **runtime JDK**, and **artifact**.

| Job | Compile JDK | Compiler target | Runtime JDK | Purpose |
| --- | --- | --- | --- | --- |
| A — Baseline 21 | 21 | 21 | 21 | Confirm behavior and artifacts before upgrade |
| B — Binary 21→24 | **No recompile** | 21 from job A | **24** | Verify old JAR running on the new JVM |
| C — Recompile-target-21 | 24 | `--release 21` | 21 and 24 | Confirm source uses 21 APIs and artifact stays backward-compatible |
| D — Baseline 23 | 23 | 23 | 23 | Confirm behavior before upgrading from 23 |
| E — Binary 23→24 | **No recompile** | 23 from job D | **24** | Verify binary/linked behavior |
| F — Recompile-target-23 | 24 | `--release 23` | 23 and 24 | Verify source/bytecode compatibility with 23 |
| G — Use-JDK24-APIs | 24 | `--release 24` | **24+ only** | Explicitly accept Java 24 as minimum runtime |
| H — Future production | 25 LTS or maintained JDK | Per minimum support policy | 25 LTS/target | Verify finalized features and current security patches |

**Do not run Job B/E using an artifact rebuilt in Job C/F**: you would lose the critical goal of measuring **binary compatibility of the existing product**.

### Choosing Minimum Runtime for Dependencies

If the product must still support Java 21:

- Compile stable Java SE code with `--release 21`.
- Pin dependencies that remain JVM 21-compatible, especially bytecode tooling.
- Test actual **21** and **24/25** runtimes, not just a single 24 runtime.
- Do not put classes using Java 24-only APIs (such as `java.lang.classfile.ClassFile`) directly into mandatory Java 21 code paths, unless designing a separately tested version-specific module/multi-release JAR.

If Java 24 or higher is accepted as the minimum, update manifests/build tools/README, Java agents, and deployment images consistently. For current production, set **minimum runtime 25 LTS** when that is the chosen target, instead of defaulting to non-LTS Java 24.

## 9. Phased Upgrade Path: Inventory → Baseline → Validation → Rollout

Treat a JDK upgrade as an **application runtime platform change** with concrete gates, not merely changing `FROM eclipse-temurin:21` to `:24` in a Dockerfile.

### Phase 0 — Lock Scope and Support Targets

Document clearly:

- **Starting JDK**: 21 LTS or 23 non-LTS, specific vendor/patch.
- **Target JDK to evaluate**: 24 to learn the delta, or 25 LTS/maintained JDK for production.
- **Minimum runtime** of the product: must it still run on Java 21, or is upgrading to 24/25 permitted?
- **Build JDK**, **`--release` target**, and **runtime JDK** may differ.
- **Operating systems and CPU architectures** to support; Windows x86 32-bit has been removed from upstream JDK 24.
- **SLO and security contract**: startup, p99, throughput, TLS protocol/cipher, certificate validation, heap/RSS, image size.
- **Rollback conditions**: which supported artifact/runtime to revert to; do not keep unpatched end-of-life JDKs indefinitely.

### Phase 1 — Version and Dependency Inventory

Sources to inventory: launchers, container images, `JAVA_HOME`, `PATH`, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, JARs, JVM agents, annotation processors, JNI/JNA/FFM, TLS providers, database clients, and application servers.

Commands in the test environment:

```sh
java --version
javac --version
java -XshowSettings:properties -version
java -XX:+PrintFlagsFinal -version
```

`PrintFlagsFinal` can produce large output and expose runtime details; use intentionally, and do not publish raw production configs publicly.

Compile into a **BOM/SBOM** listing libraries, versions, licenses, artifact checksums, and native dependencies. For frameworks such as Spring/Hibernate/Netty, follow the **official compatibility matrix of the framework version in use**; do not assume older versions support JDK 24.

### Phase 2 — Baseline the Old Application

On the current JDK:

- Run unit/integration/contract tests and save results.
- Measure p50/p95/p99, throughput, CPU, heap/RSS, GC logs/JFR where available.
- Record inputs, CPU/OS, JVM flags, heap limits, time zone, locale, and environment variables.
- Snapshot JSON contracts, database schemas, file exports, signatures, and serialized representations.
- Test TLS handshake scenarios: certificate validation, negotiated cipher, mTLS if used.
- Separate **cold startup, warm-up, and steady-state** when collecting metrics.

### Phase 3 — Test Old Binaries on the New Runtime

Run the **same artifact checksum** on JDK 24:

```sh
# Replace with the actual artifact built on JDK 21 or 23:
java -jar dist/service-baseline.jar
```

On failure, classify into **source/binary/behavior**, preserving stack traces and JVM config. Do not start by enabling sweeping `--add-opens` or disabling TLS restrictions: they can mask real errors and weaken security.

### Phase 4 — Update Dependencies and Recompile

- Update compiler/build plugins to understand JDK 24 `javac` and class files.
- Declare annotation processors explicitly and verify generated sources/metadata.
- Migrate JDK-internal APIs to standard APIs like `VarHandle`, FFM, and Class-File API where appropriate.
- Lock `--release 21`/`23`/`24` according to minimum runtime.
- Do not ship preview/incubator APIs to production merely because JDK 24 includes experimental versions.
- Verify JPMS, ServiceLoader, Java agents, and native dependencies.
- If 21/23 preview source was used, update to the new JEP and **recompile**.

### Phase 5 — Measure Behavioral Differences and Optimize Only After Correctness

**Proper order:** functionality and security → binary/runtime compatibility → stability → performance.

When a regression is detected, isolate one change at a time:

- Compare **different JDKs, same artifact** to understand binary/runtime migration.
- Compare **dependency versions, same JDK** to understand dependency migration.
- Compare **`--release` targets, same compiler** to understand source migration.
- Compare **collector/AOT/GC flags, same JDK and workload** to understand performance tuning.
- Inspect JFR/GC logs to explain differences rather than attributing every improvement to a single JEP.

### Phase 6 — Release Gates and Canary

```mermaid
flowchart TD
    A["Inventory and baseline"] --> B["Run old binary on new JDK"]
    B --> C["Recompile with locked --release"]
    C --> D["Functional + contract tests"]
    D --> E["TLS + security + native + packaging tests"]
    E --> F["Load/soak tests and JFR/GC metrics"]
    F --> G{"All criteria met?"}
    G -->|Yes| H["Canary / staged rollout"]
    G -->|No| I["Block release, find root cause"]
    I --> B
    H --> J["Monitor p99, errors, CPU, RAM, and rollback triggers"]
```

Every gate should have an **owner and evidence**. A valid difference (e.g., GC bean name, stricter security policy) can be accepted with documentation rather than forcing byte-for-byte identical output.

## 10. Minimum Test Matrix Across Three Axes

| ID | Axis | Test performed | Gate/evidence |
| --- | --- | --- | --- |
| **SRC-01** | Source | Compile source with JDK 24 `javac --release 21` | No APIs/features exceeding runtime 21 |
| **SRC-02** | Source | Compile with `--release 23` | When minimum runtime 23 is accepted |
| **SRC-03** | Source | Annotation processors generate code/metadata in proper phases | Generated classes/files present and tested |
| **SRC-04** | Source | `-Xlint:deprecation,removal`, scan internal APIs | No unapproved unsupported API debt remaining |
| **BIN-01** | Binary | Old 21 JAR runs on JVM 24 without rebuild | Startup and main flows pass |
| **BIN-02** | Binary | Old 23 JAR runs on JVM 24 without rebuild | Startup and main flows pass |
| **BIN-03** | Binary | Inspect major/minor class files | 65/67/68 match target; no old preview classes |
| **BIN-04** | Binary | Check classpath/modules and ServiceLoader | No linkage/SPI errors |
| **BIN-05** | Binary | Java agents/bytecode frameworks | No unsupported major or verify errors |
| **BIN-06** | Binary | JNI DLL/SO, FFM native libraries | Matching OS/ABI, including failure paths |
| **BEH-01** | Behavior | Golden tests for number/date/time zone/locale | Data contracts do not change unintentionally |
| **BEH-02** | Behavior | TLS 1.2/1.3, mTLS/cert chain | No re-enabling static RSA or disabling hostname verification |
| **BEH-03** | Behavior | Authorization/sandbox after Security Manager | No remaining reliance on disabled sandbox |
| **BEH-04** | Behavior | Unsafe `=debug` and `=deny` in tests | Legacy callers and failure paths identified |
| **BEH-05** | Behavior | Native access warnings JEP 472 | Controlled native access only |
| **BEH-06** | Behavior | G1/ZGC logs, memory headroom | No stalls/Full GC/OOME beyond thresholds |
| **BEH-07** | Behavior | Virtual threads + `synchronized` + I/O | No starvation/deadlock; p99 baseline established |
| **BEH-08** | Behavior | Cold startup, warm-up, throughput, p99 | Meets SLOs and resource budgets |
| **OPS-01** | Operational | `jlink`/`jpackage` image | Sufficient modules, matching native architecture |
| **OPS-02** | Operational | CI runner vendor/patch and dependencies | Reproducible build; artifact provenance |
| **OPS-03** | Operational | Canary, health checks, and telemetry | Clear owners/rollback triggers |
| **OPS-04** | Operational | Select a JDK still receiving security updates | Do not lock product onto non-LTS JDK 24 |

**Rule:** a **PASS** row must be accompanied by logs/artifacts/test evidence. If a warning is temporarily accepted, record **owner, risk level, and remediation deadline**.

### Example GC and JFR Collection in Staging

```sh
# GC log (512m heap is just a test example).
java -Xms512m -Xmx512m \
  -Xlog:gc*:file=gc-upgrade.log:time,uptime,level,tags \
  -jar dist/service.jar

# JFR for the target JDK.
java -Xms512m -Xmx512m \
  -XX:StartFlightRecording=filename=upgrade.jfr,settings=profile,dumponexit=true \
  -jar dist/service.jar

# Read recording with a full JDK containing jfr.
jfr summary upgrade.jfr
```

**Do not compare results from two JVMs with different heap/CPU quotas and inputs** and attribute the difference to Java 24.

### Diagnosing Unsafe and Native Warnings

```sh
# Find memory-access paths still relying on sun.misc.Unsafe.
java --sun-misc-unsafe-memory-access=debug -jar dist/service.jar

# Compatibility gate: block Unsafe methods covered by this policy.
java --sun-misc-unsafe-memory-access=deny -jar dist/service.jar

# Only if restricted JNI/FFM in classpath code has been reviewed:
java --enable-native-access=ALL-UNNAMED -jar dist/service.jar
```

`--enable-native-access` **does not grant OS administrative privileges**, does not fix a wrong-architecture JNI DLL, and does not replace process isolation. For named modules, grant permission precisely to the module that needs it rather than defaulting to `ALL-UNNAMED`.

## 11. Two Migration Strategies That Should Work Together

### Strategy A — Swap Runtime First, Keep the Artifact

**Goal:** measure binary/runtime/behavioral risk **before changing source and dependencies**.

1. Build a stable version with the old JDK; record checksums.
2. Run the same artifact on JDK 24, with the same dataset and business configuration.
3. Classify errors by JVM, TLS, GC, Security Manager, dependencies, or native environment.
4. Only after establishing the new runtime baseline, proceed to upgrading compiler/dependencies.

**Benefit:** easy to distinguish JDK behavior changes from changes in source or compiler plugins. **Limitation:** very old libraries and JARs containing old preview bytecode may not run.

### Strategy B — Upgrade Compiler, Keep Minimum Runtime

**Goal:** adopt the new toolchain while **still supporting JVM 21 or 23**.

1. Compile on JDK 24 with `--release 21` or `--release 23`.
2. Verify annotation processors, generated code, and all dependencies do not exceed the class-file target.
3. Run tests on **both the old and new runtimes**, not just the build machine.
4. If APIs available only in 24+ are required, split modules strategically or decide to **raise the minimum runtime**.

**Benefit:** use the new compiler/tooling without forcing all clients to upgrade runtimes immediately. **Limitation:** `--release 21` does not automatically make dependency JARs Java 21-compatible.

### When Must Both Artifact and Runtime Change?

If the product genuinely requires **Stream Gatherers, Class-File API, or ML-KEM/ML-DSA providers** introduced in JDK 24, or **finalized KDF/ScopedValue APIs in JDK 25**, you must raise the **minimum runtime** to a version providing those capabilities.

That is a **product compatibility** decision, not merely a compiler switch. Do not put JDK 24 preview source into a long-term build expecting JVM 25/27 to run it automatically.

## 12. Three Case Studies: Pinpointing the Right Axis on Failure

### Case A — Java 21 Compiled Previously, Java 24 Is Missing Generated Classes

**Symptom:** repository had an annotation processor on the classpath; `javac` 21 previously generated adapters/mappers, whereas `javac` 24 does not run processors automatically, causing `cannot find symbol` or `ClassNotFoundException` on generated classes.

**Classification:** **source/build behavior compatibility**, tied to the `javac` default change in JDK 23. This is **not** evidence that Java 24 dropped annotation syntax.

**Resolution:** configure `--processor-path` and explicit processor policy, update compiler plugins, and check generated source outputs in CI. Do not rely on arbitrary processors happening to sit on the classpath.

### Case B — Java 23 JAR Starts Up, Legacy HTTPS Call Fails on JVM 24

**Symptom:** application loads classes and runs business logic, but TLS handshakes throw `SSLHandshakeException` when connecting to a TLS 1.2 server supporting only static RSA key exchange.

**Classification:** **binary PASS, behavior/security FAIL**. JDK 24 adds `TLS_RSA_*` to default `jdk.tls.disabledAlgorithms`; the JAR is affected without recompiling.

**Resolution:** confirm via JSSE logs, negotiated capabilities, and certificate validation; upgrade the server/peer to ECDHE + AEAD or TLS 1.3. Do not disable certificate validation or strip JVM-wide TLS protections just to get "green tests".

### Case C — Application Using ZGC or Security Manager Upgrading from Java 21

**Symptom 1:** old startup script still contains `-XX:-ZGenerational` to select non-generational ZGC. **JEP 490** in JDK 24 removed that mode; depending on the JDK build, the old flag may be ignored with a warning or later become an unknown option.

**Resolution:** use **`-XX:+UseZGC`** and evaluate Generational ZGC on memory headroom, allocation stalls, and p99; remove the old mode selection flag.

**Symptom 2:** legacy application relied on the Security Manager to restrict plugin permissions. JDK 24 JVM runs, yet **the sandbox no longer operates as designed**, or Security Manager calls are rejected.

**Resolution:** assess security risk and migrate to **OS/container/process isolation** and appropriate authorization mechanisms. Do not look for flags to re-enable a disabled Security Manager.

## 13. Common Misconceptions to Avoid

| Claim | Accurate conclusion |
| --- | --- |
| "Source compile PASS means binary/runtime also PASS." | **False**: runtime major version, dependencies, native ABI, and behavior still matter |
| "Java 21 class files will not run on Java 24 due to different major version." | **False for normal 65.0 classes**: JVM 24 supports older class files |
| "Java 23 preview class files run on Java 24 if `--enable-preview` is enabled." | **False**: preview class `67.65535` only loads on JVM 23 with preview |
| "`--release 21` makes JVM 24's TLS/GC/locale behave like JVM 21." | **False**: the flag controls compile-time language/API/bytecode |
| "Moving from Java 21 to 24 only requires reading Java 24 release notes." | **False**: changes in 22 and 23 must also be reviewed |
| "Annotation processors on the classpath run automatically on JDK 24 like JDK 21." | **False**: JDK 23 changed the default policy |
| "JDK 24 removes all of `sun.misc.Unsafe`." | **False**: JEP 498 introduces runtime warnings for memory-access methods |
| "Old `ZGenerational` still selects non-generational ZGC on JDK 24." | **False**: that mode has been removed |
| "Security Manager is only deprecated so the sandbox still works in JDK 24." | **False**: JEP 486 permanently disables it |
| "Java 24 having ML-KEM means every TLS 1.3 handshake is post-quantum." | **False**: primitive providers differ from hybrid TLS protocol integration |
| "Stream Gatherers and Scoped Values are both final since JDK 24." | **False**: Gatherers is final in 24; Scoped Values was preview in 24 and final in 25 |
| "Structured Concurrency is final since JDK 24." | **False**: fourth preview in 24; verify against the target JDK |
| "Compact Object Headers is default on all JDK 24." | **False**: JEP 450 in JDK 24 is experimental |
| "`jdeps` printing no errors means there is no reflection/JNI." | **False**: static analysis does not cover all dynamic code paths |
| "`TLS_RSA_*` disabled means RSA certificates can no longer be used." | **False**: static RSA KEX differs from RSA authentication with ECDHE/TLS 1.3 |
| "JDK 24 is a mandatory long-term target to use Java 24 features." | **False**: many features remain available in JDK 25 LTS/27; choose a maintained line |
| "Vendor/patch can be ignored if the Java major version is the same." | **False**: security policies, bugfixes, backports, and platform support differ |

## 14. Review Questions and Answers

**Question 1.** Why must source, binary, and behavioral compatibility be tested separately?

Because source may compile on a new compiler while new class files fail to run on older JVMs; conversely, an old JAR may load on the new JVM while TLS, GC, or locale changes. **No single test** covers all three axes.

**Question 2.** Do Java 21 `65.0` classes run on JVM 24?

Typically **yes**, provided they do not depend on changed APIs/implementations, have no conflicting dependencies/JPMS/native code, and runtime behavior remains valid. However, Java 21 **preview classes `65.65535` do not run on JVM 24**.

**Question 3.** Does `javac --release 21` confirm that third-party libraries are also Java 21 compatible?

No. It controls **the source being compiled and release 21 Java SE APIs**, whereas dependency JARs may contain newer major class file versions or require a higher minimum runtime. You must inspect dependency versions and run on JVM 21.

**Question 4.** From Java 21 to Java 24, what build change is commonly overlooked?

**Annotation processing no longer runs automatically by default** with `javac` since JDK 23. You must declare processor paths, toolchain/plugins, and test generated sources.

**Question 5.** When encountering `SSLHandshakeException` after a JDK upgrade, what should you do?

Inspect JSSE debug logs, TLS version, cipher, certificate chain, and named group; check `TLS_RSA_*` disablement and security policies. Prefer **fixing peer/negotiation** instead of stripping protections or using trust-all.

**Question 6.** Are Java 24 preview APIs stable production APIs?

No. For example, `ScopedValue` and `StructuredTaskScope` were preview in Java 24; later `ScopedValue` became final in Java 25, while Structured Concurrency remains preview in JDK 27. You must use **the exact API of the target version**.

**Question 7.** Should you wait until moving to JDK 25 LTS before building a compatibility matrix?

If the production target is 25, **the target matrix must be 25**; however, analyzing 21/23 → 24 deltas still helps identify root causes. You do not need to deploy 24 to production to understand the Java 24 JEPs.

## 15. Practical Checklist Before Declaring Compatibility

- [ ] Know the exact **source JDK**, **build JDK**, **`--release` target**, and **runtime JDK**.
- [ ] Baselined the application **before changing the runtime** and preserved artifact checksums.
- [ ] Ran the **old JAR on JVM 24** before rebuilding to separate binary/behavior issues.
- [ ] If upgrading from 21, reviewed changes across **22 and 23**, not only 24.
- [ ] No Java 21/23 **preview class files** are being run directly on JVM 24.
- [ ] Explicit annotation processor configuration, with complete generated sources.
- [ ] `jdeps` and `jdeprscan` have no unclassified issues; static analysis limits are understood.
- [ ] Bytecode tools/agents support class major 68, and the module graph has no missing services.
- [ ] JNI/native libraries match the ABI of the target JVM and OS.
- [ ] No continued reliance on Security Manager for sandboxing.
- [ ] Unsupported Unsafe calls/JNI warnings addressed in appropriate CI jobs.
- [ ] No `-XX:-ZGenerational` kept to select a removed ZGC mode.
- [ ] TLS 1.2/1.3, mTLS, truststores, and certificate validation have real tests.
- [ ] Locale/time zone/number/date formats tested against contracts.
- [ ] GC/JIT/virtual thread/AOT regressions measured on comparable inputs/configs.
- [ ] Not using `--enable-preview` or incubator modules without explicitly accepting unstable APIs.
- [ ] If using Java 24-only APIs, raised minimum runtime accordingly and notified consumers.
- [ ] Custom runtime images/installers have accurate module graphs and native architecture.
- [ ] CI has separate **source / binary / behavior / operations** gates and reproducible reports.
- [ ] Production target still receives security patches; non-LTS JDK 24 is not kept as default.
- [ ] Canary, telemetry, rollback triggers, and approver ownership are in place.

**Conclusion:** **The Java 21 or Java 23 → Java 24 compatibility matrix is a decision-making tool**, not merely a JEP checklist. **Source compatibility** answers whether code still compiles against the target language/API; **binary compatibility** answers whether class files, JARs, and native libraries still link and load; **behavioral compatibility** answers whether the service remains correct in business logic, security, and SLAs. An effective workflow is **run old artifact on new JDK → update dependencies/compiler → check all three axes → test performance/security → controlled rollout**. For projects in late 2026, apply the same method to **JDK 25 LTS or a maintained target**, rather than treating Java 24 as a long-term destination merely because it is the focus of this lesson.

## References

- [Oracle JDK 24 — Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/index.html) — change categories, compatibility, and upgrade preparation guidance.
- [Oracle JDK 24 — Preparing for Migration](https://docs.oracle.com/en/java/javase/24/migrate/preparing-migration.html) — **running apps before recompiling**, dependencies, `--release`, `jdeps`, and locale.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — Java 24 JEP status reference.
- [Oracle JDK 24 — Removed APIs](https://docs.oracle.com/en/java/javase/24/migrate/removed-apis.html) — APIs removed between Java 21 and 24.
- [Oracle JDK 24 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/24/migrate/removed-tools-components.html) — non-API VM/toolchain/platform changes.
- [Oracle JDK 24 — Security Updates](https://docs.oracle.com/en/java/javase/24/migrate/security-updates.html) — security policies and TLS changes.
- [Oracle JDK 24 — javac](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) — `--release`, `--enable-preview`, annotation processing, and warnings.
- [Oracle JDK 24 — jdeps](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html) — module and JDK internal API analysis.
- [Oracle JDK 24 — jdeprscan](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html) — scanning for deprecated/for-removal APIs.
- [Oracle JDK 24 — JAR Tool](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html) — JAR manipulation and module descriptors.
- [Java SE 24 — JVM Specification, Class File Format](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html) — major/minor versions and preview class file rules.
- [JEP 12 — Preview Features](https://openjdk.org/jeps/12) — release-bound preview rules.
- [OpenJDK JDK 24](https://openjdk.org/projects/jdk/24/) — feature/JEP list and release details.
- [Oracle JDK 23 — Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — JDK-8321314 changing annotation processing defaults.
- [Inside Java — JDK 23 Annotation Processing Change](https://inside.java/2024/06/18/quality-heads-up/) — `-proc:full` and explicit processors.
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454) — final since JDK 22.
- [JEP 484 — Class-File API](https://openjdk.org/jeps/484) — final in Java 24.
- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485) — final in Java 24.
- [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — Java 24 behavioral/security delta.
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — ZGC generational-only.
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — JVM improvement since JDK 24.
- [JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — JDK 24 runtime warnings.
- [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — native access warnings.
- [JEP 496 — ML-KEM](https://openjdk.org/jeps/496) and [JEP 497 — ML-DSA](https://openjdk.org/jeps/497) — post-quantum cryptographic providers since Java 24.
- [Oracle Java 25 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-summary.html) — Java 24 preview features finalized in Java 25.
- [Oracle Java 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — `ScopedValue` and KDF final, Structured Concurrency still preview.
- [Oracle JDK 27 — Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html) — cross-reference for newer changes.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — selecting a supported JDK line.
