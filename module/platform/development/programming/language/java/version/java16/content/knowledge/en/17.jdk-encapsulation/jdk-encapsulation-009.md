# Using jdeps --jdk-internals to Find Static Dependencies on Internal APIs

`jdeps` is the dependency analysis tool bundled with the JDK. The `--jdk-internals` option finds class-level references to JDK internal APIs in compiled bytecode. The tool helps detect dependencies that may be blocked by strong encapsulation or break incompatibly when upgrading the JDK.

This analysis is useful when inspecting applications and libraries before migrating to Java 16 or newer JDKs. Java 16 made strong encapsulation the default per JEP 396; Java 17 completed this process per JEP 403. Therefore, inspect built artifacts and bundled libraries rather than merely searching for package names in source code.

`jdeps` performs static analysis. It finds dependencies visible in class files, but does not fully detect accesses constructed dynamically via reflection, string class names, or runtime class loading mechanisms. Combine the results with application testing and framework configuration review.

## 1. What is a JDK internal API?

The JDK contains both public Java SE APIs and classes serving internal implementation. Public APIs are documented and have compatibility commitments under the platform's policy. Internal APIs are implementation details or APIs not published as a stable part that applications should depend on.

Some packages named `sun.*` or `com.sun.*` are usually signs to inspect closely. However, do not conclude solely from a package prefix. Check the API documentation, the module containing the package, and its export status.

For example, a legacy library might call directly:

```java
import sun.misc.BASE64Encoder;

String encoded = new BASE64Encoder().encode(data);
```

`sun.misc.BASE64Encoder` is a JDK internal API, not a Java SE API for new applications to rely on. Java has provided `java.util.Base64` since Java 8:

```java
import java.util.Base64;

String encoded = Base64.getEncoder().encodeToString(data);
```

Replacing internal dependencies with public APIs reduces JDK upgrade risk and removes the need to rely on options that open internal access.

## 2. What does jdeps --jdk-internals check?

The `jdeps --jdk-internals` command finds **class-level dependencies** on JDK internal APIs in the analyzed class files. These dependencies can appear when source code directly references an internal class and is compiled into bytecode.

The tool accepts inputs such as:

- `.class` files.
- Directories containing class files.
- JAR files.
- Fully qualified class names to analyze the corresponding class.

The `--jdk-internals` option tells `jdeps` to focus on dependencies on JDK internal APIs. The output can show which application class references which API and suggest replacement APIs if the tool has corresponding data.

Simple example:

```bash
jdeps --jdk-internals build/libs/service.jar
```

On Windows PowerShell, from the project root directory:

```powershell
jdeps --jdk-internals .\build\libs\service.jar
```

If `jdeps` is not on PATH, invoke the tool directly from the JDK in use:

```powershell
& "$env:JAVA_HOME\bin\jdeps.exe" --jdk-internals .\build\libs\service.jar
```

Use `jdeps` from the target JDK on which the application will run, or record the tool's JDK version clearly in the analysis report. You can check the version with:

```bash
jdeps --version
```

## 3. Reading the analysis output

When an internal dependency is detected, `jdeps` typically displays the source artifact or class, the referenced internal API, and a warning that internal APIs are not stably supported. If a replacement can be identified, the output may include a suggestion column.

Illustrative output format:

```text
Sample.class -> JDK removed internal API
   Sample -> sun.misc.BASE64Encoder  JDK internal API (JDK removed internal API)

Warning: JDK internal APIs are unsupported and private to JDK implementation
that are subject to be removed or changed incompatibly and could break your application.

JDK Internal API                 Suggested Replacement
----------------                 ---------------------
sun.misc.BASE64Encoder           Use java.util.Base64 @since 1.8
```

This is an illustrative output based on the example format in Oracle's migration documentation. Specific content and classification may vary by JDK version and detected API.

How to read it:

- `Sample.class` is the class with the dependency.
- `sun.misc.BASE64Encoder` is the referenced internal API.
- `JDK removed internal API` indicates that the API has been removed from the target JDK or is no longer provided as before.
- `Suggested Replacement` provides a recommendation when the tool knows a suitable public API.

Not every internal API has an equivalent replacement. In cases with no suggestion, read the API documentation and determine the underlying purpose the legacy code is performing.

## 4. Scanning application JARs

In a build pipeline, run the analysis after producing artifacts. For example, with JARs packaged into `build/libs`:

```bash
jdeps --jdk-internals build/libs/service.jar
```

If the project produces multiple JARs, you can pass multiple artifacts in one run:

```bash
jdeps --jdk-internals build/libs/service.jar build/libs/worker.jar
```

This helps inspect separately packaged modules or applications. However, ensure all artifacts needing inspection are included in the input list.

Do not analyze only source code or temporary build directories. Actual dependencies reside in compiled bytecode; that is what gets deployed and loaded by the JVM.

## 5. Including external dependencies on the class path

Applications typically depend on multiple library JARs. Analyzing only the application JAR without bringing related libraries into the analysis scope may miss internal APIs called from dependencies.

Use `--class-path` to specify the required classes and JARs:

```bash
jdeps --jdk-internals --class-path "lib/codec.jar:lib/legacy-client.jar" build/libs/service.jar
```

On Windows, the separator between class path entries is a semicolon:

```powershell
jdeps --jdk-internals --class-path "lib\codec.jar;lib\legacy-client.jar" .\build\libs\service.jar
```

According to the `jdeps` documentation, when using `--jdk-internals`, the tool defaults to analyzing classes in the input files and classes specified in `--class-path`, unless filtered with `-include`. Therefore, include all libraries to audit on the class path.

If the project uses the module path, use `--module-path` to point to dependent module locations. Do not confuse class path with module path: they represent two different module/class resolution mechanisms in Java applications.

## 6. Analyzing libraries on the module path

For modular applications, you can specify the module path:

```bash
jdeps --jdk-internals --module-path "mods;lib" app.jar
```

The example above uses the Windows separator. On Linux and macOS, module path entries are separated by a colon:

```bash
jdeps --jdk-internals --module-path "mods:lib" app.jar
```

The actual directory layout depends on how modules are built and packaged. If an application uses both a module path and a class path, specify each according to where artifacts live.

If dependencies are missing or modules fail to resolve, fix the class path/module path before concluding no internal APIs are used. An incomplete analysis report does not prove an artifact is independent of JDK internals.

## 7. Multi-release JARs and analyzed bytecode versions

A multi-release JAR can contain multiple class versions for different Java releases. When analyzing this kind of JAR, use `--multi-release` to select which version to inspect.

Example analyzing the class section targeting Java 17:

```bash
jdeps --jdk-internals --multi-release 17 build/libs/multi-release-library.jar
```

You can select the base section of the JAR:

```bash
jdeps --jdk-internals --multi-release base build/libs/multi-release-library.jar
```

The version value must be an integer 9 or higher, or `base`. Choose the version matching the runtime your application supports. If a library has Java-version-specific implementations, inspect each deployed target runtime.

Do not scan only the base section and conclude the entire multi-release JAR uses no internal APIs. A class located in a higher-version directory may have different dependencies.

## 8. Finding dependencies across the entire library tree

In large projects, internal APIs may appear in deep transitive dependencies rather than application code. Inventory the artifacts actually packaged or loaded in the deployment environment.

Recommended workflow:

1. Obtain the list of JARs/modules from the build tool's dependency report.
2. Identify libraries packaged inside the artifact and libraries provided at runtime.
3. Run `jdeps --jdk-internals` on the application JAR.
4. Pass dependency JARs to audit via `--class-path` or `--module-path`.
5. For multi-release JARs, select the target using `--multi-release`.
6. Save the output for comparison after upgrading libraries.

Not every dependency on a developer machine is packaged into production. Conversely, a container or application server may provide libraries at runtime that are absent from the application artifact. The scan scope must match how the application is deployed.

## 9. jdeps does not detect every internal access

`jdeps` analyzes bytecode and static dependencies. The tool cannot guarantee detection of every case where code specifies an internal class by string name and loads it at runtime.

Example:

```java
String className = configuration.getProperty("implementation.class");
Class<?> implementation = Class.forName(className);
```

If the configuration value names a JDK internal class, that reference does not necessarily appear as a direct class dependency in bytecode. `jdeps` may not identify the target class from a configuration string.

Cases requiring additional review:

- `Class.forName("...")` with class names taken from configuration.
- `ClassLoader.loadClass(...)` with dynamically constructed class names.
- Reflection looking up fields or methods by string names.
- Frameworks using metadata or annotations for deep class access.
- Service loaders or plugins loading implementations from the runtime environment.
- Bytecode generated or transformed dynamically at runtime.

Therefore, an output with no warnings only means the tool found no static dependencies within the scanned scope. It is not absolute proof that the application does not access JDK internals.

## 10. Combining jdeps with runtime testing

To verify both static dependencies and actual behavior:

- Run `jdeps --jdk-internals` on artifacts and relevant dependencies.
- Test application flows that use reflection or framework serialization.
- Run integration tests on the exact production JDK.
- Read stack traces when encountering `IllegalAccessError` or `InaccessibleObjectException`.
- Inspect framework configs, plugins, and dynamically loaded class names.

During Java 16 migration, `--illegal-access=deny` was used to verify applications no longer relied on certain legacy reflection compatibility permissions. That is the historical context of the transition. Starting in Java 17, `--illegal-access` no longer reopens packages the old way and should not be used as a solution for modern runtimes.

If a framework still needs deep reflection into a specific package, identify the exact module/package and consider narrowly scoped `--add-opens` during the transition period. If bytecode directly references an internal API, `--add-opens` does not solve that static dependency; a public API or a specific, controlled compatibility measure is needed.

## 11. Distinguishing jdeps --jdk-internals from other jdeps options

`jdeps` has multiple dependency analysis modes. Not every option answers questions about JDK internal APIs.

| Option | Purpose |
|---|---|
| `--jdk-internals` | Finds class-level dependencies on JDK internal APIs |
| `--list-deps` | Lists module dependencies and related packages |
| `--list-reduced-deps` | Lists module dependencies after reducing inferred edges |
| `--print-module-deps` | Prints a module dependency list suitable for tools like `jlink` |
| `--missing-deps` | Finds unresolved dependencies |
| `--api-only` | Limits dependency analysis to public/protected APIs of public classes |

If the goal is to find internal APIs, use `--jdk-internals`. Simply viewing normal module or package dependency lists does not replace this check.

According to JDK 16 documentation, `--jdk-internals` cannot be combined with the `--package`, `--regex`, and `--summary` filtering options. If you need to limit scope, select the appropriate input artifacts or classes.

## 12. jdeps is not a scanner for all deprecated APIs

An API can be marked deprecated while remaining a public API. Conversely, an internal API might not be marked deprecated yet still not be a supported contract for applications.

`jdeps --jdk-internals` finds dependencies on JDK internal APIs. It does not replace checking deprecated APIs.

To survey deprecated APIs in an application, you can use the `jdeprscan` tool matching the JDK. The two tools answer different questions:

- `jdeps --jdk-internals`: which JDK internal APIs does the code depend on?
- `jdeprscan`: which deprecated APIs recognized by the tool is the code using?

When upgrading the JDK, review both reports alongside the target version's migration guide.

## 13. Replacing internal APIs with public APIs

When a report points out an internal API, do not rush to add JVM flags to open access. First identify the task the code needs to perform and find the corresponding Java SE API.

Base64 migration example:

```java
import java.util.Base64;

byte[] input = "Java 16".getBytes(java.nio.charset.StandardCharsets.UTF_8);

String encoded = Base64.getEncoder().encodeToString(input);
byte[] decoded = Base64.getDecoder().decode(encoded);
```

If there is no direct replacement API:

1. Read the documentation of the internal API to determine the behavior the application relies on.
2. Check whether a Java SE API or a maintained library supports an equivalent use case.
3. Replace the dependency and add tests for the behavior that must be preserved.
4. Upgrade third-party libraries if the dependency lives outside application code.
5. Re-run `jdeps --jdk-internals` after building.

Do not substitute mechanically based only on class names. The new API may differ in encoding, exceptions, thread safety, performance, or semantics.

## 14. Integrating checks into build and CI workflows

Run `jdeps` after building the artifact, once class files and the dependency report exist. A check step can be executed as follows:

```bash
jdeps --jdk-internals build/libs/service.jar
```

Save the output as a CI artifact so reviewers know:

- Which artifacts were scanned.
- Which JDK and `jdeps` version were used.
- Which internal APIs were detected.
- Which dependency owns each reference.
- Resolution status: replaced, awaiting upgrade, or approved exception.

If using CI as a quality gate, establish policy based on verified output and dependencies. Do not assume every `jdeps` version shares the exact same output format or automatically returns a non-zero exit code merely because internal APIs are found; verify tool behavior and write pipeline checks accordingly.

When a new dependency is added or upgraded, re-run the analysis. A new library can introduce internal APIs into the dependency tree even when application code is unchanged.

## 15. Workflow for handling a jdeps warning

When receiving a warning, follow these steps:

1. **Identify the source class.** Find the application or library class listed in the output.
2. **Identify the target internal API.** Record the class/package name and owning module if known.
3. **Locate the dependency source.** Check whether application code or a third-party JAR creates the reference.
4. **Assess risk.** Is the API strongly encapsulated, removed, or changed in the target JDK?
5. **Find a replacement API.** Prefer documented Java SE APIs.
6. **Upgrade the library.** If the dependency belongs to a framework, check for a fixed release.
7. **Use narrow workarounds only when necessary.** `--add-exports` or `--add-opens` can solve certain specific cases during migration, but do not turn internal APIs into stable APIs.
8. **Test at runtime.** Run flows using the library on the production JDK.
9. **Rescan artifacts.** Confirm the static dependency has been removed or has a documented exception.

Do not dismiss a warning simply because the application still runs on one particular JDK. An internal API may still exist in the current JDK yet be changed or removed in a subsequent release.

## 16. Common limitations and mistakes

**Scanning only the application JAR.** Internal APIs may be called from third-party libraries. Include dependencies in the analysis scope.

**Omitting class path or module path.** Missing dependencies can leave the analysis scope incomplete. Prepare proper paths before drawing conclusions.

**Assuming no output means the application is completely safe.** Reflection, dynamic class names, and runtime configurations may go undetected.

**Assuming jdeps checks deprecated APIs.** That is a separate task; use the appropriate tool such as `jdeprscan` when needed.

**Using --illegal-access to fix jdeps warnings.** This option handled a legacy reflection compatibility mechanism and does not remove bytecode references to internal APIs; on Java 17 and later it does not restore old access permissions.

**Using --add-opens for static dependencies.** `--add-opens` serves deep reflection. Direct references to internal types must be handled with public APIs or specific export mechanisms during transition.

**Trusting suggested replacements blindly.** Suggestions are a starting point for investigation. Verify semantics and test before replacing.

**Not analyzing multi-release JARs for the target runtime.** Select the appropriate `--multi-release` to scan the exact class variant used by the runtime.

**Treating jdeps as runtime testing.** The tool does not execute the application. Combine it with integration tests and framework reflection checks.

**Relying on fixed output formatting in CI.** JDK versions can change presentation formatting. Verify the tool version and how the pipeline parses output.

## 17. Key takeaways

- `jdeps --jdk-internals` finds static class-level dependencies on JDK internal APIs in bytecode.
- The tool analyzes `.class` files, class directories, JARs, and classes specified on the class path.
- Use `--class-path` or `--module-path` to bring dependencies to inspect into scope.
- Use `--multi-release` to select the class variant of multi-release JARs.
- Output may report the source class, internal API, and suggested replacement when available.
- No warnings does not prove an application does not use reflection or dynamic class loading.
- `jdeps --jdk-internals` differs from `jdeprscan` and module-dependency listing modes.
- Replace internal APIs with documented public APIs; upgrade third-party dependencies when needed.
- Do not use `--illegal-access` as a fix on modern JDKs.
- Integrate scanning into CI after builds and archive reports to track across upgrades.
- Combine static analysis with integration testing on the production JDK.

`jdeps --jdk-internals` helps identify direct dependencies on internal JDK implementations before they become upgrade failures. Using the right artifact, class path, and module path scope, then replacing dependencies with public APIs and testing at runtime will keep Java applications compatible on modern JDKs.

## References

- [The jdeps Command – Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jdeps.html) — syntax, inputs, and `--jdk-internals` option.
- [The java Command – Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/java.html) — `--illegal-access` context during migration.
- [JEP 396 – Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396) — default strong encapsulation change in Java 16.
- [JEP 403 – Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403) — completion of strong encapsulation in Java 17.
- [Preparing for Migration – Oracle JDK Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/preparing-migration.html) — `jdeps --jdk-internals` examples and limits of static analysis.
