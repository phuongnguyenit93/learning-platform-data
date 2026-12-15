# Analyzing Dependencies with jdeps and Flagged APIs with jdeprscan

When upgrading an application to Java 21, you need to know which JDK packages, modules, and APIs the bytecode depends on. Two tools play complementary roles:

- `jdeps` analyzes dependencies at the package/class/module level and can locate static references to JDK internal APIs.
- `jdeprscan` scans class files or JARs for usage of Java SE APIs marked as deprecated, including APIs deprecated for removal.

Both are static analysis tools operating on bytecode. They help identify risks before running the application, but they do not replace upgrading libraries, recompiling, running tests, and verifying on the actual JDK 21 runtime.

## 1. Preparing the Artifact to Analyze

Both tools operate on `.class` files, class directories, or compiled JARs. Therefore, before running them:

1. Build the application and modules using the Java 21 configuration.
2. Identify the JAR or class directory that is actually deployed.
3. Collect the runtime dependencies used by the application.
4. Record the JDK version, dependencies, and build configuration so results can be compared across runs.

Example artifact structure:

~~~text
build/
  classes/
  libs/
    application.jar
    library-a.jar
    library-b.jar
~~~

If the application runs on the classpath, supply the required libraries via `--class-path`. If the application uses the Java Platform Module System, supply modules via `--module-path` and specify the module to analyze when appropriate.

Do not analyze an old JAR while production runs a different build. Results are meaningful only when the input artifact reflects what will actually be deployed.

## 2. Which Dependencies Does jdeps Report?

`jdeps` reads dependencies recorded in class files and can report them at several levels:

- **Package-level:** which package depends on which package.
- **Class-level:** which class references which class.
- **Module-level:** which JDK or application modules are required.
- **API-level:** dependencies appearing in public/protected signatures of exported APIs.
- **JDK internal APIs:** static dependencies on internal JDK packages or classes.

A summary report shows which JDK modules the application requires:

~~~bash
jdeps -summary build/libs/application.jar
~~~

To view detailed class-level dependencies:

~~~bash
jdeps -verbose:class build/libs/application.jar
~~~

To traverse dependencies recursively across runtime libraries:

~~~bash
jdeps --recursive --class-path "build/libs/library-a.jar;build/libs/library-b.jar" build/libs/application.jar
~~~

The classpath example above uses semicolons per Windows conventions. On Linux/macOS, replace the separator with a colon. Replace the sample paths with the application's actual runtime classpath.

`--recursive` instructs `jdeps` to follow dependencies it can locate. If libraries are missing, provide the full classpath or module path before drawing conclusions. Do not ignore missing-dependency messages because the resulting graph is incomplete.

## 3. Finding JDK Internal APIs with jdeps

A major risk during a JDK upgrade is an application or library depending on internal APIs, often appearing in packages such as `sun.*` or some packages prefixed with `com.sun.*`. Do not judge solely by package name: certain `com.sun.*` packages are exported as public JDK APIs. Rely on `jdeps` output and JDK API documentation to determine whether a package is supported.

Use `--jdk-internals` to find static dependencies on JDK internal APIs:

~~~bash
jdeps --jdk-internals build/libs/application.jar
~~~

To extend analysis across dependencies and specify the runtime classpath:

~~~bash
jdeps --jdk-internals --recursive --class-path "build/libs/library-a.jar;build/libs/library-b.jar" build/libs/application.jar
~~~

If the input is a multi-release JAR, specify the version to analyze:

~~~bash
jdeps --multi-release 21 --jdk-internals --recursive build/libs/application.jar
~~~

`--multi-release 21` tells `jdeps` to select the class entries matching Java 21 inside a multi-release JAR. For standard JARs, omit this option.

The output identifies which classes reference internal APIs and which APIs need to be replaced or isolated. For example, if a library uses an internal class for buffer handling or reflection, check newer versions of the library and the public API it should use instead.

### Why are dependencies on internal APIs risky?

Internal APIs carry no compatibility guarantees like public Java SE APIs. They can be encapsulated, modified, or removed between JDK releases.

Since Java 17, the JDK enforces strong encapsulation by default for most internal elements. When code attempts reflective access to unexported fields or methods of `java.*` packages, the application can throw `InaccessibleObjectException`.

Some critical internal APIs still exist for compatibility reasons, but their presence does not make them supported APIs for applications. Prefer replacing them with Java SE APIs or updating the dependent library.

## 4. Distinguishing Public API Dependencies from Internal Dependencies

Not every dependency listed by `jdeps` is a problem. For example, dependencies on `java.base`, `java.sql`, or `java.net.http` can be completely valid.

Classify the findings:

| Finding | Meaning | Action |
|---|---|---|
| Dependency on a public Java SE API | Application uses a supported API | Check whether the API is deprecated or has behavioral changes |
| Dependency on a JDK internal API | Application relies on JDK implementation details | Find a replacement API or upgrade the library |
| Dependency on a JDK module absent from the runtime image | Custom runtime may be missing a module | Check module and image configuration |
| Missing dependency | Incomplete classpath/module path or missing artifact dependency | Add the dependency and rerun |
| Dependency in public/protected signature | Library's public API exposes the dependent type | Check impact on consumers and packaging |

To analyze only dependencies appearing in public/protected API signatures:

~~~bash
jdeps --api-only --verbose:class build/libs/application.jar
~~~

`--api-only` is useful when inspecting a library used by many other applications. An internal implementation dependency is easier to change than a dependency exposed in a public API because external consumers may depend on that type.

## 5. Analyzing Modules and Runtime Image Dependencies

If the application uses the module path, `jdeps` can help identify required modules and check module descriptors.

List module dependencies:

~~~bash
jdeps --list-deps --recursive build/libs/application.jar
~~~

Print a condensed list of module dependencies:

~~~bash
jdeps --print-module-deps --recursive build/libs/application.jar
~~~

The list produced by `--print-module-deps` can be passed to `jlink --add-modules` when building a custom runtime image. Before creating the image, verify that the analysis included all required runtime dependencies and has no missing classpath dependencies.

If analyzing a modularized application, you can check a specific module on the module path:

~~~bash
jdeps --module-path build/mods --check com.example.application
~~~

`--check` displays the module descriptor, analyzed dependencies, and the module graph after removing implied edges. The output can also highlight unused qualified exports.

Module options do not replace testing the actual runtime image. Service loading, reflection, resource lookup, and runtime configuration can introduce requirements that static bytecode analysis does not fully capture.

## 6. Finding Missing Dependencies and Exporting Graphs

When the dependency graph looks incomplete, run the missing-dependency check:

~~~bash
jdeps --missing-deps --class-path "build/libs/library-a.jar;build/libs/library-b.jar" build/libs/application.jar
~~~

To visualize dependencies between archives, export DOT graphs:

~~~bash
jdeps --dot-output build/reports/jdeps build/libs/application.jar
~~~

The output directory contains `.dot` files per archive plus a summary file. These can be opened with Graphviz tools to inspect relationships between JARs.

Do not use `--ignore-missing-deps` to hide analysis errors in a migration report. Ignore missing dependencies only when the cause is understood and covered by a separate verification scope.

## 7. How Does jdeprscan Find Deprecated APIs?

`jdeprscan` scans class files, class directories, or JARs to detect usage of Java SE APIs marked as deprecated.

The tool is useful when:

- An application has not been recompiled on every JDK version.
- Deprecation warnings during compilation were disabled or suppressed.
- An application uses binary libraries whose source code is not in the repository.
- You want to audit APIs deprecated for removal before upgrading the JDK.

Scan a JAR against the Java 21 API set:

~~~bash
jdeprscan --release 21 build/libs/application.jar
~~~

Focus exclusively on APIs marked deprecated for removal:

~~~bash
jdeprscan --release 21 --for-removal build/libs/application.jar
~~~

List Java 21 APIs deprecated for removal:

~~~bash
jdeprscan --release 21 --list --for-removal
~~~

When using `--list`, do not pass a JAR, directory, or class name because the command only prints the API list without scanning an artifact.

`--release 21` selects the Java SE 21 deprecation set for comparison. This is an explicit choice for a migration targeting Java 21, especially when the tool is run from another JDK that supports that release.

## 8. Providing a Classpath to jdeprscan

To analyze class files accurately, `jdeprscan` needs to resolve the classes that the artifact depends on. If classes are missing, the tool may report messages like:

~~~text
error: cannot find class ...
~~~

When this error occurs, add the dependencies to `--class-path`:

~~~bash
jdeprscan --release 21 --class-path "build/classes;build/libs/library-a.jar;build/libs/library-b.jar" build/libs/application.jar
~~~

On Windows, classpaths use semicolons (`;`). On Linux/macOS, they use colons (`:`).

You can scan an entire compiled classes directory:

~~~bash
jdeprscan --release 21 build/classes
~~~

Or scan a specific class by its fully qualified name:

~~~bash
jdeprscan --release 21 com.example.application.LegacyAdapter
~~~

If scanning an individual class that depends on external libraries, you still need to pass the appropriate `--class-path`. A warning-free run is trustworthy only when dependency resolution completes without errors.

## 9. Understanding Deprecated vs. Deprecated for Removal

Java distinguishes two statuses:

- **Deprecated:** the API is no longer recommended for use; API documentation usually explains the reason and replacement.
- **Deprecated for removal:** the API is explicitly marked with the intent to be removed in a future JDK release. This is a higher-priority migration risk.

The `@Deprecated` annotation stores metadata in the class file. The `since` attribute indicates when deprecation began; `forRemoval = true` indicates intent to remove.

A deprecated API is not necessarily deleted in Java 21. Conversely, if an API was already removed before Java 21, you cannot rely solely on the current deprecation list to find all legacy usages. Check the Removed APIs section of the Java 21 Migration Guide and compile/run on JDK 21.

Prioritize remediation according to the following table:

| Priority | Finding | Action |
|---|---|---|
| Very High | Removed API or internal dependency causing failures on Java 21 | Replace or upgrade the dependency before release |
| High | API deprecated for removal in Java 21 | Plan replacement and test promptly |
| Medium | Deprecated API not yet marked for removal | Evaluate replacement API and add to migration backlog |
| Needs investigation | Missing dependency or unresolvable classes | Complete the classpath and rescan |

Do not automatically replace every deprecated API based solely on its name. Read the API Javadoc to understand the deprecation reason, semantic changes, and recommended replacement.

## 10. jdeprscan Does Not Check Third-Party Library Deprecations

`jdeprscan` detects only deprecated APIs defined by Java SE. It does not report methods or classes marked `@Deprecated` by third-party libraries.

To check non-JDK dependencies, combine these sources:

- Release notes and migration guides for each library.
- Maven or Gradle dependency reports.
- Compiler warnings when compiling source code.
- Ecosystem dependency/security analysis tools.
- Integration tests run against the exact dependency versions planned for deployment.

For example, if an HTTP client or ORM library deprecates a method, `jdeprscan` may not report it because that API does not belong to Java SE. Upgrade or replace it based on that library's own documentation.

## 11. Limitations of Static Analysis

`jdeps` and `jdeprscan` read information present in bytecode. They cannot verify every code path an application may take at runtime.

Some cases may not be fully detected:

- Reflection using class, field, or method names constructed from runtime strings.
- `Class.forName`, method handles, or service loading depending on dynamic configuration.
- JNI/native code accessing elements outside Java bytecode.
- Classes loaded from plugins, script engines, or locations absent from the scanned artifact.
- Dependencies added at runtime via containers, application servers, or separate module layers.

Therefore, a clean `jdeps` report does not prove an application makes no reflective use of internal APIs. Run tests on Java 21, inspect module-access error logs, and exercise functional flows involving frameworks or plugins.

## 12. Strong Encapsulation and Handling Access Permissions

Java 21 enforces strong encapsulation for most JDK internal elements. Older libraries may attempt to access non-public fields or methods via reflection and encounter `InaccessibleObjectException`.

Follow this order of remediation:

1. Identify the failing class and package from the stack trace.
2. Check the library version and upgrade to a release supporting Java 21.
3. If it is application code, replace the internal API with a public Java SE API.
4. If it cannot be removed immediately, grant open/export access only to the exact source module, package, and target module during the transition.
5. Record the reason and removal plan for each temporary access permission.

The two module options serve different purposes:

- `--add-exports` allows access to public types/members of a package not exported by its module.
- `--add-opens` opens a package for deep reflection when access to non-public members is needed.

Do not use `--illegal-access=permit`, `warn`, or `deny` as a migration solution. The `--illegal-access` option has been obsolete since Java 17 and is ignored on Java 21; it does not restore the old relaxed encapsulation behavior.

An `--add-opens` or `--add-exports` flag can keep an older library running in the short term, but it does not turn an internal API into a stable API. Track and remove these flags once dependencies are updated.

## 13. Combining jdeps and jdeprscan in a Migration Workflow

The two tools answer different questions:

| Question | Tool | Recommended Command |
|---|---|---|
| Which packages/classes/modules does the app depend on? | `jdeps` | `jdeps -summary application.jar` |
| Are there static references to JDK internal APIs? | `jdeps` | `jdeps --jdk-internals application.jar` |
| Which JDK modules are needed at runtime? | `jdeps` | `jdeps --print-module-deps application.jar` |
| Are there deprecated Java SE APIs? | `jdeprscan` | `jdeprscan --release 21 application.jar` |
| Are there APIs deprecated for removal? | `jdeprscan` | `jdeprscan --release 21 --for-removal application.jar` |
| Which Java 21 APIs are marked for removal? | `jdeprscan` | `jdeprscan --release 21 --list --for-removal` |

A practical workflow:

1. Build the artifact and capture the runtime classpath.
2. Run `jdeps -summary` to understand overall dependencies.
3. Run `jdeps --jdk-internals --recursive` to locate internal APIs in the application and analyzable dependencies.
4. Fix or upgrade libraries using internal APIs; rerun `jdeps` to verify.
5. Run `jdeprscan --release 21` and `--for-removal` to classify deprecated APIs.
6. Cross-check Removed APIs in the Java 21 Migration Guide.
7. Update source and dependencies, then recompile.
8. Run unit/integration tests on JDK 21 and verify reflection, plugin, and native paths.
9. Archive scan results in the CI pipeline to catch newly introduced risky dependencies in future builds.

If you must continue supporting a library that cannot yet be upgraded, document the package, module, library version, reason access is needed, and temporary module flag. Do not accept a migration report that simply states "added add-opens" without a root cause and removal plan.

## 14. Automating in CI

Both tools can be integrated into the pipeline after the artifact build step. Example scan commands in a CI script:

~~~bash
jdeps --jdk-internals --recursive --class-path "$RUNTIME_CLASSPATH" build/libs/application.jar
jdeprscan --release 21 --class-path "$RUNTIME_CLASSPATH" build/libs/application.jar
jdeprscan --release 21 --for-removal --class-path "$RUNTIME_CLASSPATH" build/libs/application.jar
~~~

Design the pipeline to:

- Save outputs for comparison across builds.
- Warn when a new internal dependency appears.
- Assign high priority to APIs deprecated for removal.
- Never treat missing-classpath warnings as a successful scan.
- Maintain an allowlist with justification and an owner if a dependency cannot yet be replaced.
- Rerun after dependency upgrades because transitive dependencies may change.

You can supplement with compiler warnings using:

~~~bash
javac -Xlint:deprecation,removal ...
~~~

Compiler warnings are helpful for source currently being compiled. `jdeprscan` complements them with visibility into existing bytecode, including binary JARs without source in the repository.

## 15. Checklist Before Completing the Java 21 Migration

- [ ] Input artifact matches the build that will be deployed.
- [ ] Classpath/module path includes all runtime dependencies.
- [ ] `jdeps -summary` has been run and overall dependencies reviewed.
- [ ] `jdeps --jdk-internals` has been run on the application and relevant JARs.
- [ ] Recursive dependencies and multi-release JARs (if any) have been checked.
- [ ] Every dependency on JDK internal APIs has been resolved or documented.
- [ ] `jdeprscan --release 21` has been run.
- [ ] `jdeprscan --release 21 --for-removal` has also been run.
- [ ] Removed APIs in the Java 21 Migration Guide have been cross-checked.
- [ ] Third-party dependencies have been checked via release notes/compiler warnings.
- [ ] Reflection, plugin, JNI, and native access paths have been audited.
- [ ] `--illegal-access` is not relied upon to restore old behavior.
- [ ] Any remaining `--add-exports` or `--add-opens` flags have scope, justification, and a removal plan.
- [ ] Unit and integration tests pass on JDK 21.
- [ ] Scan results are stored in CI to monitor subsequent builds.

## Official References

- [Java SE 21 Tool Specifications — jdeps](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeps.html)
- [Java SE 21 Tool Specifications — jdeprscan](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeprscan.html)
- [Oracle Java 21 — Running jdeprscan](https://docs.oracle.com/en/java/javase/21/core/running-jdeprscan.html)
- [Oracle Java 21 Migration Guide — Removed APIs](https://docs.oracle.com/en/java/javase/21/migrate/removed-apis.html)
- [Oracle Java 21 Migration Guide — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/21/migrate/migrating-jdk-8-later-jdk-releases.html)
- [Oracle Java 21 — Enhanced Deprecation](https://docs.oracle.com/en/java/javase/21/core/enhanced-deprecation1.html)
- [Oracle Java 21 — How to Deprecate APIs](https://docs.oracle.com/en/java/javase/21/core/how-deprecate-apis.html)
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403)
