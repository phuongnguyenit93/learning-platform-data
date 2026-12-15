# Java 9+: Limits of Static Scanning and Runtime Dependency Testing During API Evolution

## 1. Why Are Both Static Scanning and Runtime Testing Needed?

When upgrading JDK versions, swapping libraries, or building minimal runtime images, a Java application may **compile cleanly** and analysis tools may report **no abnormal dependencies**, yet still fail when starting a specific feature. A key reason: **dependencies directly visible in bytecode** do not cover all **dependencies resolved only at runtime**.

Two questions must be tested independently:

1. **Static scan:** Which classes, packages, modules, and Java SE APIs are directly referenced by compiled code? Are any APIs marked deprecated or deprecated for removal? Are there references to JDK internals?
2. **Runtime verification:** On the actual JVM, classpath, module path, plugins, drivers, configuration, and production runtime image, are the types, providers, and operations that the feature actually requires found, loaded, linked, and executed successfully?

In the context of Java 9+ **API Evolution**, we commonly use **`jdeprscan`**, **`jdeps`**, `javac` build checks, and **testing on the target runtime**. These tools remain present in current JDKs and complement each other.

> **A clean static scan does not mean the application runs in every environment.** Conversely, a single successful test run does not prove all optional branches work. You must combine scanning actual artifacts with testing the exact environments and execution paths the product supports.

## 2. Three Verification Layers and Their Responsibilities

| Layer | Tools or Techniques | Detects Well | Does Not Guarantee |
|---|---|---|---|
| **API deprecation** | `jdeprscan`, `javac -Xlint:deprecation` warnings | Direct calls to deprecated Java SE APIs known to the tool; prioritizes `forRemoval=true` APIs. | Does not cover all third-party libraries, dynamically loaded classes, or overall app behavior. |
| **Bytecode/module dependencies** | `jdeps`, `module-info.java`, build dependency graph | Static class/package/module references, some missing dependencies, references to JDK internals. | Cannot reliably find classes loaded via strings, reflection, `ServiceLoader`, plugins, or native libraries. |
| **Actual runtime viability** | Smoke/integration/contract tests on the final JDK and runtime image | Load/link errors, missing providers, module access failures, library differences, and behavior on exercised paths. | Does not prove untested branches are correct. |

**`jdeprscan` is not `jdeps`:** `jdeprscan` scans **deprecated Java SE API usage**; `jdeps` builds a **static class/module dependency graph**. A project usually needs both when upgrading JDKs.

## 3. Scanning Deprecated APIs with `jdeprscan`

`jdeprscan` was introduced in JDK 9 and remains a current static analysis tool. It reads class files, class directories, or JARs. For example, after building:

~~~bash
jdeprscan build/classes
jdeprscan app.jar
jdeprscan --for-removal app.jar
~~~

- `jdeprscan app.jar` finds direct bytecode calls to **deprecated Java SE APIs** recognized by the tool.
- `--for-removal` filters for APIs at risk of removal in a future release. **Deprecated** does not mean an API has already been removed immediately; remediation priority depends on API status and JDK upgrade plans.
- Use `--class-path` to supply libraries needed for analysis. If the tool reports `cannot find class ...`, resolve the missing dependency in the scan pass; never infer that scanned classes are completely safe.
- `--release` selects the deprecation dataset for a Java SE release **supported by that tool version itself**. Do not confuse it with `javac --release` (compiling for a Java target). Check `jdeprscan --help` on the JDK in use because the accepted version range changes.

**Important limitations of `jdeprscan`:**

1. It only reports **Java SE API deprecations**, not all `@Deprecated` markers across Maven/Gradle libraries.
2. It analyzes **the provided artifacts**; a JAR/plugin omitted from the scan can be missed.
3. Class/member names read from configuration, reflection, scripts, or runtime code generation **do not always become direct bytecode references**.
4. Do not use the tool to prove the absence of binary compatibility issues, behavior changes, or other runtime dependencies.

To catch warnings right inside current source code, the compiler remains essential:

~~~bash
javac -Xlint:deprecation MyApp.java
javac --release 17 MyApp.java
~~~

`-Xlint:deprecation` requests detailed notices for deprecated API usage in source files processed by the compiler. `--release 17` checks compilation against Java 17 APIs and class-file targets. The two flags serve **different roles**; successful compilation still requires runtime tests.

## 4. Analyzing Dependencies with `jdeps`

`jdeps` is a JDK tool that reads classes/JARs and identifies **static dependencies**. Useful commands when auditing builds:

~~~bash
# Concise module list based on static references:
jdeps --print-module-deps app.jar

# Inspect class-level relationships:
jdeps -verbose:class app.jar

# Find unresolved dependencies from the scanned artifact:
jdeps --missing-deps app.jar

# Find static references to JDK internal APIs:
jdeps --jdk-internals app.jar
~~~

For applications with external JARs, supply the proper `--class-path`/`--module-path`. For **multi-release JARs**, pass `--multi-release 17` (or the target version) to analyze the right class variants. `--ignore-missing-deps` only tells the tool to skip missing dependencies in certain situations; **it does not fix dependencies and cannot discover dynamic classes**.

`--print-module-deps` is useful for deriving an **initial** module set when packaging a runtime with `jlink`. However, that list may omit modules loaded only at runtime via reflection, `ServiceLoader`, plugins, or configuration. **Never use that output as sole proof that a custom runtime image contains every required module.**

### 4.1. Comparing Direct vs. Indirect References

~~~java
// Direct type reference to the java.sql API:
java.sql.DriverManager.getDrivers();
~~~

If bytecode contains a call like the one above, `jdeps` can infer the `java.sql` module.

~~~java
// The class name is just a String, looked up at runtime:
Class.forName("java.sql.DriverManager");
~~~

In the second example, the string `"java.sql.DriverManager"` **does not create a static class reference** to `java.sql.DriverManager` in bytecode in the way `jdeps` analyzes it. It may report only `java.base`, even though that execution path will require a class from `java.sql`. This is a limitation of the bytecode analysis model, not a Java bug.

## 5. Runnable Java 17+ Demo: `jdeps` Misses a Dynamically Loaded Module

This is a **standalone, compilable program** using currently supported APIs. It does not rely on removed or deprecated APIs to produce a failure.

Create the file **`RuntimeDependencyProbe.java`**:

~~~java
public final class RuntimeDependencyProbe {
    public static void main(String[] args) {
        String name = "java.sql.DriverManager";

        try {
            System.out.println("Runtime: "
                    + Class.forName(name).getName());
        } catch (ClassNotFoundException ex) {
            System.out.println("Runtime: missing " + name);
        }
    }
}
~~~

### Step A — Compile and Inspect Modules Detected by `jdeps`

Run inside the directory containing the source file:

~~~bash
javac --release 17 RuntimeDependencyProbe.java
jdeps --print-module-deps RuntimeDependencyProbe.class
~~~

Output from `jdeps` alone verified on **OpenJDK 24**:

~~~text
java.base
~~~

Reason: bytecode directly uses `String`, `Class`, `System`, and `ClassNotFoundException` from module `java.base`. The name `"java.sql.DriverManager"` is only a string literal resolved at runtime.

### Step B — Run on a Full JDK

~~~bash
java -cp . RuntimeDependencyProbe
~~~

On a full JDK 24, stdout is:

~~~text
Runtime: java.sql.DriverManager
~~~

This confirms the exercised path **located the class**; it has not yet connected to a database or verified a specific JDBC driver.

### Step C — Restrict Observable Modules at Runtime

~~~bash
java --limit-modules java.base -cp . RuntimeDependencyProbe
~~~

When only module `java.base` is permitted, verified stdout is:

~~~text
Runtime: missing java.sql.DriverManager
~~~

`--limit-modules java.base` is a **Java launcher flag for testing module visibility**, not an operation that deletes modules from the installed JDK. `java.sql.DriverManager` cannot be loaded under that restricted configuration, so `Class.forName` throws `ClassNotFoundException`, and the program catches it to print the message.

### Meaning of the Experiment

| Check | Result | Accurate Conclusion |
|---|---|---|
| Bytecode scan with `jdeps` | `java.base` | The tool observes a **static** dependency on `java.base`. |
| Run on full JDK | `Runtime: java.sql.DriverManager` | This execution branch can load `java.sql.DriverManager` in that environment. |
| Run with `--limit-modules java.base` | `Runtime: missing java.sql.DriverManager` | The execution branch has a **dynamic dependency** not reflected in `jdeps` output. |

A custom image created with `jlink` that omits the `java.sql` module can exhibit the exact same behavior. Therefore, when packaging an image, gather modules required by **reflection/config/providers** and run smoke tests on **the final image itself**, rather than trusting only the static scan graph.

## 6. Dependencies Commonly Missed by Static Scans

### Reflection and Runtime-Computed Names

Patterns like `Class.forName(classNameFromConfig)`, `ClassLoader.loadClass(...)`, reflective member invocation by name, or plugins selected via properties can load classes that never appear as static references. Specialized analyzers can sometimes spot string literals, but **`jdeps` makes no promise to infer all class names from strings, configs, or program logic**.

### `ServiceLoader` and Provider Modules

Code may reference only a **service interface**, while provider implementations are discovered at runtime via `ServiceLoader`, `META-INF/services`, or `provides ... with ...` in module descriptors. If the provider module/JAR is left out of packaging, the application may fail to locate the service or throw `ServiceConfigurationError`.

`jlink --bind-services` can help pull service provider modules and their dependencies into a runtime image when appropriate, yet you must still test finding and selecting **the exact provider** the application uses. Not every plugin loaded from an external directory is automatically resolved by `jlink`.

### Drivers, Native Libraries, and Configuration

A JDBC driver present only on the runtime classpath, native libraries used by JNI/FFM, resource bundles, configuration files, or environment-specific plugins may not appear in the static class dependency graph. A passing scan does not prove drivers are configured properly or native libraries match the target OS/architecture.

### Runtime Images and Module Encapsulation

Having a module present does not guarantee **access permissions** to all its members. JPMS distinguishes a module being present, readable, packages being `exports`ed, and packages being `opens` for deep reflection. On JDK 17+, strong encapsulation of internal JDK APIs is strictly enforced by default; older frameworks accessing internal members can hit `InaccessibleObjectException` even though the class exists.

`jdeps --jdk-internals` can detect **static references** to JDK internals, but it does not prove every reflection path is permitted. Prefer supported public APIs, declare narrowly scoped `opens` only when genuinely necessary, and avoid opening broad sets of packages merely to mask JDK upgrade errors.

## 7. Classifying Runtime Failures to Test For

| Symptom | Typical Meaning | How to Verify |
|---|---|---|
| `ClassNotFoundException` | Code looked up a class by name, but the runtime/classloader could not find it. | Check type name, JARs, module path, and the runtime environment for that branch. |
| `NoClassDefFoundError` | JVM needed a referenced class but could not load/initialize it in the current state. | Check the cause, transitive dependencies, class initialization, and runtime classpath. |
| `NoSuchMethodError` / `NoSuchFieldError` | Bytecode was compiled against a different member than the class loaded at runtime; usually a dependency version mismatch. | Compare compile-time vs. deploy-time dependency versions; exercise the actual method call. |
| `InaccessibleObjectException` | Reflection was denied due to member/package/module access rules. | Check `module-info.java`, package `opens`, and replacement APIs. |
| `ServiceConfigurationError` | Missing provider, malformed service descriptor, or provider initialization failure. | Test `ServiceLoader` under the exact classloader/module layer; inspect metadata and JARs. |
| `UnsatisfiedLinkError` | Native library not found or ABI/architecture mismatch. | Check image OS/architecture, library search paths, and packaging. |
| No error thrown, yet plugin missing | No provider discovered or feature flag disabled. | Assert provider count/identity and run profile-specific tests. |
| Runs without crashing, yet processes data differently | API behavior/default change without linkage error. | Regression/contract tests using realistic data on the target JDK version. |

Do not assume these failures began with Java 9: they remain real risks on modern JDKs whenever APIs and application packaging evolve.

## 8. Practical Pre-Release Verification Workflow

### 8.1. Pin Exact Artifacts and Configuration

Record the JDK version, OS, CPU architecture, deployed JARs/modules, direct and transitive dependencies, launcher flags, classpath/module path, runtime image, plugins, and drivers. If the CI build environment differs from production, verify using **the final production artifact**.

### 8.2. Run Static Scans with Proper Scope

Run `jdeprscan` to locate deprecated Java SE APIs and `jdeps` to inspect static dependencies. Scan all significant JARs, not just the main app JAR. If the tool reports missing classes needed for analysis, fix the classpath/module path and rerun; do not abuse `--ignore-missing-deps`.

~~~bash
jdeprscan app.jar
jdeprscan --for-removal app.jar

jdeps --print-module-deps app.jar
jdeps --missing-deps app.jar
jdeps --jdk-internals app.jar
~~~

If using multi-release JARs, pass `jdeps --multi-release` matching the target runtime. To inspect APIs for a specific Java release, consult current Java SE documentation and migration notes; `jdeprscan` is not a comprehensive software behavior verifier.

### 8.3. Inventory Runtime-Only Dependencies

Review plugin configurations, SPI providers, reflection/classloaders, JDBC drivers, native libraries, resource files, feature flags, and profiles. For each critical dependency, decide which runtime test must run and what the expected outcome is.

You can test class presence **without eagerly initializing it**:

~~~java
// Illustrative snippet inside a Java method; must catch/declare ClassNotFoundException.
Class<?> type = Class.forName(
        "java.sql.DriverManager",
        false,
        Thread.currentThread().getContextClassLoader());
System.out.println(type.getName());
~~~

Passing `false` avoids **initializing the class during this call**, though loading/linking may still occur; this only probes **type lookup**, not whether constructors, methods, drivers, or services work. Real functional tests verify the complete dependency chain.

### 8.4. Test in a Production-Like Environment

- Run a **startup smoke test** using the final JDK/runtime image.
- Run **integration tests** exercising real features: database connections, SPI provider discovery, reflection, plugin loading, and native libraries.
- Exercise optional profiles and feature flags, including branches with dedicated dependencies and fallback branches when dependencies are absent.
- Check module access, logging, security policy errors, classpath/module-path, and file permissions.
- When changing library versions, run API contract tests to catch behavioral or binary signature changes, rather than merely checking class existence.

Record results by **artifact + runtime + profile + test case**. Any untested branch must be marked unverified instead of declaring the entire product "runtime verified."

## 9. Four Common Scenarios During API Evolution

**Scenario A — Runtime image missing a module.** A plugin calls `Class.forName("java.sql.DriverManager")` only when the database profile is enabled. `jdeps` reports `java.base`, so the generated image omits `java.sql`. Testing on that image immediately surfaces the error. Fix: include the required module and JDBC driver in the deployment, and rerun the live connection path.

**Scenario B — Dependency uses a deprecated Java SE API.** The main application is freshly compiled, but an existing library JAR still calls an API deprecated for removal. Running `jdeprscan` on that JAR identifies the risk; update/replace the library before upgrading the JDK and run the corresponding functional tests.

**Scenario C — Missing service provider.** Code compiles against an SPI interface, yet the provider module is omitted from the runtime image or classpath. `jdeps` cannot prove a dynamic provider will be present. Test `ServiceLoader` and operations through the provider, verify service registration in the module/JAR, and repackage.

**Scenario D — Restricted reflection.** A framework resolves a type, yet accessing private members of a JDK class is denied on a newer JDK due to strong encapsulation. The sustainable fix is migrating to supported APIs, adjusting module design, or upgrading the framework library; use package-opening flags only when necessary and with scoped review.

## 10. Misconceptions to Avoid

1. **"Clean `jdeprscan` output means no risky dependencies remain."** False: it focuses on deprecated Java SE APIs, not all dependencies or behaviors.
2. **"`jdeps --print-module-deps` returning `java.base` means the app definitely needs only `java.base`."** False when reflection, `ServiceLoader`, or config loading is used. The `java.sql` experiment proves it.
3. **"`--ignore-missing-deps` fixed the missing classes."** False: that is an analysis flag and changes nothing at runtime.
4. **"Using `javac --release 17` means any JDK 17+ will run it."** False: modules, dependencies, native libraries, policies, and binary compatibility still matter.
5. **"Finding a class via reflection means every method can be called."** False: member signatures, initialization, module access, and transitive dependencies still apply.
6. **"`jdeprscan` detects all third-party deprecated APIs."** False: it checks the Java SE API set supported by the tool.
7. **"Building an image with `jlink` using the modules `jdeps` listed is enough."** True only once all dynamic/provider dependencies are accounted for and verified at runtime.
8. **"One successful `main` run proves all plugins work."** False: only the executed branches were tested.
9. **"All runtime errors are missing classes."** False: method/field mismatches, service errors, reflection access, and behavioral changes also occur.
10. **"Static scanning replaces runtime testing."** False: the two address different risks and must be used together.

## 11. Self-Check Questions

**1.** `jdeps --print-module-deps` reports only `java.base`, yet the code contains `Class.forName("java.sql.DriverManager")`. Is it guaranteed safe to exclude `java.sql` from the runtime image?

**Answer:** No. That is a dynamic dependency `jdeps` does not infer from the string. You must test that branch on the final runtime image.

**2.** `jdeprscan app.jar` emits no warnings. Does that guarantee Maven libraries do not use deprecated APIs?

**Answer:** No. The tool reports deprecated **Java SE APIs**, not deprecations across all external libraries.

**3.** Which command finds static dependencies on internal JDK APIs?

**Answer:** `jdeps --jdk-internals app.jar`, combined with reflection reviews and runtime tests.

**4.** How does `ClassNotFoundException` differ from `NoSuchMethodError`?

**Answer:** One occurs when a type cannot be found while loading a class by name; the other occurs when the JVM finds the type, yet a member required by bytecode is absent, usually due to a library version mismatch.

**5.** Does `javac --release 17` verify runtime resources packaged inside an image?

**Answer:** No. `--release` checks source and target APIs; images, drivers, and plugins must be verified separately at runtime.

**6.** Should you run only a default-configuration smoke test?

**Answer:** No, if the product has profiles or feature flags that activate distinct providers or modules. Exercise the actually supported branches and clearly note any untested ones.

## Current References

- [Java SE 26 — `jdeprscan`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeprscan.html): bytecode/JAR scanning scope, `--for-removal`, `--class-path`, and Java SE deprecation limits.
- [Java SE 26 — `jdeps`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html): static dependencies, `--print-module-deps`, `--missing-deps`, `--jdk-internals`, multi-release JARs.
- [Java SE 26 — `java` tool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): `--limit-modules` and JPMS runtime options.
- [Java SE 26 — `javac` tool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): `--release` and compiler warnings.
- [Java SE 26 — `Class.forName`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html): loading classes by name.
- [Java SE 26 — `ServiceLoader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): dynamically discovered services and providers.
- [Java SE 26 — `jlink`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html): creating runtime images and the `--bind-services` option.
- [Java SE 26 — Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html): module system, class loaders, and strong encapsulation.
- [Java SE 26 — Deprecated API](https://docs.oracle.com/en/java/javase/26/docs/api/deprecated-list.html): deprecation status of Java SE APIs.

**Key takeaway:** `jdeprscan` answers **which Java SE APIs are deprecated?**; `jdeps` answers **what does bytecode statically reference?**; and **testing on the actual runtime** evaluates dynamic dependencies and behavior when application branches actually run.
