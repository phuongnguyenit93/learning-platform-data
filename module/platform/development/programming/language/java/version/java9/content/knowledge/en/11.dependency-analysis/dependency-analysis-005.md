# Suggesting Descriptors via --generate-module-info

## 1. Goal

When migrating a traditional JAR library to the Java Platform Module System (JPMS), writing `module-info.java` manually can take time because you need to identify dependencies and API packages. The `jdeps` tool in the JDK provides the `--generate-module-info` option to analyze a JAR and generate a suggested module descriptor.

This command is useful during the exploration and library migration phase:

- Analyzes bytecode to find dependencies on other packages and modules.
- Identifies the JDK modules required by the library.
- Proposes `requires` and `exports` directives in `module-info.java`.
- Creates the descriptor file in an output directory for developers to inspect, edit, and compile.

The output is a draft `module-info.java`. `jdeps` does not automatically turn the input JAR into a modular JAR and cannot infer every runtime requirement of the library. The generated descriptor must be reviewed, tested, and adjusted before release.

## 2. jdeps and Its Role in Modularization

`jdeps` is the dependency analysis tool included with the JDK. It reads class files, class directories, and JARs to determine dependency relationships at the package, class, or module level.

Commonly used options:

| Option | Purpose |
|---|---|
| `-s` or `-summary` | Prints dependency summary by archive |
| `--list-deps` | Lists dependent modules |
| `--list-reduced-deps` | Lists the reduced dependency graph |
| `--print-module-deps` | Prints a comma-separated list of modules, useful with `jlink` |
| `--generate-module-info DIR` | Generates `module-info.java` for input JARs |
| `--generate-open-module DIR` | Generates an `open module` descriptor |
| `--check MODULE` | Checks a module's descriptor and dependencies |
| `--jdk-internals` | Finds references to JDK internal APIs |
| `--missing-deps` | Finds unresolved dependencies |

Do not start by running `--generate-module-info` and shipping the output straight to production. First understand the library's dependencies, check for JDK internals, identify which packages are genuinely public APIs, and check dependencies that cannot be detected from bytecode alone.

## 3. --generate-module-info Syntax

Basic syntax:

~~~bash
jdeps --generate-module-info <output-directory> <jar-file>
~~~

Example:

~~~bash
jdeps --generate-module-info generated dist/legacy-lib.jar
~~~

`jdeps` analyzes the JAR and generates `module-info.java` in a subdirectory named after the module derived for the JAR:

~~~text
generated/
└── legacy.lib/
    └── module-info.java
~~~

The module name is determined from the JAR's metadata if `Automatic-Module-Name` is present in the manifest; otherwise, the name is derived from the filename following automatic module naming rules. For example, `legacy-lib.jar` becomes `legacy.lib`.

This option creates a source file in the output directory. The input JAR is not modified. You need to review the descriptor, compile `module-info.java`, and package `module-info.class` into the JAR if you want to produce an explicit modular JAR.

Some limitations of the command:

- `--generate-module-info` cannot be used together with `--class-path` or `--dot-output`.
- If the library depends on other JARs, place the appropriate dependencies on the module path so `jdeps` can resolve them.
- For multi-release JARs, select the version to analyze with `--multi-release`.
- If you want to generate a descriptor that opens all packages for reflection, `jdeps` provides `--generate-open-module`. This is a broad-permission option; use it only when the library design truly requires an open module.

## 4. Example JAR Library Without a Module Descriptor

Suppose there is a legacy library with two packages:

~~~text
legacy-lib/
└── src/
    └── com/
        └── acme/
            └── legacy/
                ├── api/
                │   └── LegacyApi.java
                └── impl/
                    └── InternalHelper.java
~~~

File `src/com/acme/legacy/api/LegacyApi.java`:

~~~java
package com.acme.legacy.api;

import java.sql.Connection;

public final class LegacyApi {
    private LegacyApi() {
    }

    public static String driverName(Connection connection) throws Exception {
        return connection.getMetaData().getDriverName();
    }
}
~~~

The public API takes `java.sql.Connection` as a parameter. Therefore, the module descriptor needs to express the dependency on the `java.sql` module; this dependency also appears in the public signature.

File `src/com/acme/legacy/impl/InternalHelper.java`:

~~~java
package com.acme.legacy.impl;

public final class InternalHelper {
    private InternalHelper() {
    }

    public static String version() {
        return "1";
    }
}
~~~

Compile and package the library in the standard way:

~~~bash
mkdir -p classes dist generated

javac --release 17 -d classes \
  src/com/acme/legacy/api/LegacyApi.java \
  src/com/acme/legacy/impl/InternalHelper.java

jar --create --file dist/legacy-lib.jar -C classes .
~~~

This JAR does not yet have `module-info.class`. When placed on the module path, the JVM can treat it as an automatic module; the derived name in this example is `legacy.lib`.

## 5. Analyzing Dependencies Before Generating the Descriptor

Run summary:

~~~bash
jdeps -s dist/legacy-lib.jar
~~~

Output on OpenJDK 24.0.2:

~~~text
legacy-lib.jar -> java.base
legacy-lib.jar -> java.sql
~~~

You can obtain the required module list:

~~~bash
jdeps --print-module-deps dist/legacy-lib.jar
~~~

Output:

~~~text
java.base,java.sql
~~~

`java.base` is the foundational module implicitly read by every ordinary Java module. `java.sql` appears because the library uses `Connection` in its public API.

`--print-module-deps` returns the required JDK module list, which can be used as input to `jlink --add-modules`. This result does not replace checking dependencies of the full application, especially when the application also includes non-JDK libraries or dependencies loaded via reflection.

If the library has unresolved dependencies, fix the module path and re-run the analysis. Do not use `--ignore-missing-deps` to mask errors and treat the result as complete.

## 6. Generating module-info.java

Run:

~~~bash
jdeps --generate-module-info generated dist/legacy-lib.jar
~~~

`jdeps` prints:

~~~text
writing to generated\legacy.lib\module-info.java
~~~

Contents of the generated descriptor in the example:

~~~java
module legacy.lib {
    requires transitive java.sql;

    exports com.acme.legacy.api;
    exports com.acme.legacy.impl;
}
~~~

Explanation:

- `module legacy.lib` is the module name derived from the JAR name.
- `requires transitive java.sql` expresses that the dependency on `java.sql` is propagated to modules reading `legacy.lib`. In the example, the public API uses `Connection`, so a type from the `java.sql` module appears in the API signature.
- `exports com.acme.legacy.api` exposes the API package.
- `exports com.acme.legacy.impl` also exposes the implementation package because `jdeps` detected that package in the JAR. This is a suggestion requiring review, not necessarily the right design decision.

Important point: `jdeps` may export every package it detects in the JAR. Internal packages generally should not become public APIs. Before using the descriptor, remove unnecessary `exports` and check whether transitive dependencies truly need to be propagated to consumer modules.

## 7. Why Must the Generated Descriptor Be Reviewed?

Bytecode-based dependency analysis can identify many static relationships, but it does not fully understand design intent or all runtime behaviors.

Items to verify manually:

1. **Exports:** expose only API packages that library consumers need to access. Implementation packages can stay encapsulated.
2. **Requires transitive:** use only when types from the dependency appear in exported APIs and consumers need to read that dependency through this module.
3. **Requires static:** check whether a dependency is only needed at compile time; do not turn `requires` into `requires static` without understanding runtime behavior.
4. **Opens:** `jdeps` cannot fully infer packages that need to be opened for reflection by ORMs, serializers, or dependency injection. Declare targeted `opens` where frameworks truly need it.
5. **Uses/provides:** check SPI and service providers. Provider registrations in `META-INF/services` or `module-info.java` may need to be added separately.
6. **Reflection and class names:** dependencies loaded via `Class.forName`, reflection, XML/JSON configuration, or resources may not appear as ordinary bytecode dependencies.
7. **Native code and resources:** check JNI, configuration files, service files, resources, and data loaded by name.
8. **JDK internal APIs:** use `jdeps --jdk-internals` to find references to internal packages. Do not release a module that depends on JDK internal APIs.
9. **Split packages:** ensure the same package is not split across multiple named modules.
10. **Module name:** verify that `Automatic-Module-Name` or the derived name is stable and conforms to distribution conventions.

Do not treat the generated descriptor as proof that a library is fully modularized. It is a starting point for designing module boundaries.

## 8. Compiling the Descriptor and Updating the Modular JAR

After reviewing `generated/legacy.lib/module-info.java`, edit the descriptor and remove the implementation package from `exports`:

~~~java
module legacy.lib {
    requires transitive java.sql;

    exports com.acme.legacy.api;
}
~~~

Then compile the descriptor with the existing JAR passed to `patch-module`:

~~~bash
mkdir -p descriptor-classes

javac --patch-module legacy.lib=dist/legacy-lib.jar \
  -d descriptor-classes \
  generated/legacy.lib/module-info.java
~~~

`--patch-module` tells the compiler that the existing classes belong to module `legacy.lib` while compiling the descriptor. This command produces `module-info.class` inside `descriptor-classes`.

Add the compiled descriptor to the output JAR:

~~~bash
jar --update --file dist/legacy-lib.jar \
  -C descriptor-classes module-info.class
~~~

Inspect the JAR after updating:

~~~bash
jar --describe-module --file dist/legacy-lib.jar
~~~

The reviewed descriptor should expose only the API package:

~~~text
legacy.lib
exports com.acme.legacy.api
requires java.base mandated
requires java.sql transitive
~~~

Adding `module-info.class` turns the JAR into an explicit modular JAR. Perform this on a build output or release copy, preserve the original artifact, and run tests on the module path before distributing.

## 9. Verifying the Module After Migration

Use `jdeps --check` to inspect the dependency graph and descriptor:

~~~bash
jdeps --check legacy.lib --module-path dist/legacy-lib.jar
~~~

This command displays the current descriptor, analyzed dependencies, and the transitive reduced module graph. It helps spot redundantly declared dependencies or module relationships that need review.

You can inspect the module descriptor:

~~~bash
jar --describe-module --file dist/legacy-lib.jar
~~~

Check JDK internal APIs:

~~~bash
jdeps --jdk-internals dist/legacy-lib.jar
~~~

If the output points to a JDK internal package, replace it with a supported public API. Just because a library compiles on one specific JDK does not guarantee the internal API will continue to exist in other JDK versions.

Check missing dependencies:

~~~bash
jdeps --missing-deps dist/legacy-lib.jar
~~~

If the JAR is multi-release, select the exact runtime version to analyze:

~~~bash
jdeps --multi-release 17 --generate-module-info generated dist/legacy-lib.jar
~~~

Only use `--multi-release` with versions 9 or higher, or `base`. Choose the release matching the artifact and the runtimes the project supports.

## 10. When to Use --generate-open-module?

`jdeps` provides the option:

~~~bash
jdeps --generate-open-module generated-open dist/legacy-lib.jar
~~~

It generates an `open module` descriptor, meaning all packages of the module are opened for deep reflection at runtime. This can help quickly migrate legacy libraries that rely heavily on reflection.

However, an open module weakens encapsulation. Whenever possible, use a normal module and declare `opens` for only the exact packages and exact frameworks that require access. Do not use an open module merely to avoid investigating which packages truly need reflection.

An `open module` still needs appropriate `requires` and dependencies. This option does not automatically resolve class loaders, resources, service registration, or dynamically loaded dependencies.

## 11. Real-World Library Migration Workflow

A safe workflow typically includes:

1. Select the input JAR and record its checksum/version.
2. Use `jdeps -s`, `--list-deps`, and `--jdk-internals` to understand dependencies.
3. Resolve external dependencies on the module path during analysis.
4. Run `--generate-module-info` to obtain an initial descriptor.
5. Review the module name, `requires`, `requires transitive`, `exports`, `opens`, `uses`, and `provides`.
6. Compile `module-info.java` with `--patch-module`.
7. Add `module-info.class` into the output JAR.
8. Verify with `jar --describe-module` and `jdeps --check`.
9. Run unit tests, integration tests, and service/reflection checks on the module path.
10. Test against the JDK runtimes the library commits to supporting.
11. Release the new artifact with a stable module name and migration notes.

If the library targets multiple JDK versions or is a multi-release JAR, inspect each class variant. The descriptor must match the full set of APIs and dependencies that the artifact actually provides.

## 12. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| `jdeps` cannot resolve dependencies | Missing JAR or module on the module path | Add the dependencies with the matching versions and re-run |
| Module name is not as expected | Derived differently from the JAR name, or manifest has `Automatic-Module-Name` | Inspect the manifest and `jar --describe-module` |
| Descriptor exports internal packages | `jdeps` generates `exports` based on packages in the archive | Review and remove unnecessary `exports` |
| Consumer cannot access types in a dependency | Missing `requires transitive` or incorrect API boundary | Check public signatures and the module graph |
| Reflection fails after modularization | Package is not opened to the framework | Add targeted `opens` or adjust framework configuration |
| `ServiceLoader` cannot find providers | Missing `uses`/`provides` or `META-INF/services` | Check service registration and module layers |
| JAR remains an automatic module | `module-info.class` has not been added to the artifact | Check `jar --list` and `jar --describe-module` |
| Failures on another JDK | Uses internal APIs or incompatible descriptor | Check `--release`, `jdeps --jdk-internals`, and the CI matrix |

## 13. Acceptance Checklist

- [ ] Identified the JDK release and dependencies used for analysis.
- [ ] Reviewed the dependency summary and dependent module list.
- [ ] Generated `module-info.java` from the exact input JAR.
- [ ] Module name is stable and free of collisions.
- [ ] `requires` and `requires transitive` accurately reflect the API.
- [ ] Only API packages meant to be public are exported.
- [ ] `opens`, `uses`, and `provides` are reviewed against runtime behavior.
- [ ] No unintended dependencies on JDK internal APIs remain.
- [ ] Descriptor compiles and `module-info.class` is present in the output JAR.
- [ ] `jar --describe-module` and `jdeps --check` produce valid results.
- [ ] Tests pass on the module path and across supported JDKs.
- [ ] Original artifact is preserved; the new modular artifact is verified before release.

## References

- [jdeps Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html)
- [jar Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html)
- [javac Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html)
- [Module System — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/)
- [Java Platform Module System — JEP 261](https://openjdk.org/jeps/261)
