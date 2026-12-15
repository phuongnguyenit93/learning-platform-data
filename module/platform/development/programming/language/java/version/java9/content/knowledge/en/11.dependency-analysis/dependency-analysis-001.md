# Analyzing JARs, Packages, and Classes with `jdeps`

`jdeps` (Java Dependency Analysis Tool) is a command-line tool included with the JDK for analyzing dependencies expressed in Java bytecode. The tool can read a `.class` file, a directory containing classes, or a JAR, and then report dependencies at the module, package, or class level. It is useful when inspecting libraries, finding missing dependencies, preparing to migrate legacy JARs to JPMS, and identifying the use of JDK internal APIs.

`jdeps` performs static analysis without running the application. The results show the references that the tool found in bytecode and module descriptors; it does not prove that all runtime execution paths have been verified. Classes loaded by string name, reflection, external configuration, plugins, and native libraries may require additional checks.

## 1. What Does `jdeps` Analyze?

At a basic level, `jdeps` reads class files and identifies the types that a class references. From those references, the tool aggregates dependency edges:

- **Class-level:** which class references which class, for example `CatalogService -> Logger`.
- **Package-level:** which source package depends on which target package, for example `com.acme.catalog.api -> java.util.logging`.
- **Module-level:** which module needs to read which module, for example `com.acme.catalog -> java.logging`.
- **API-only:** dependencies appearing in the public/protected API of public classes, such as parameter types, return types, fields, and checked exceptions.
- **JDK internal API:** references to JDK internal APIs that are at risk of changing or being removed.

`jdeps` is not a profiler or a performance measurement tool. It does not tell you how many times a class is called, which branch runs, or which dependencies are used in a specific run.

## 2. Setup and Version Identification

`jdeps` is located in the `bin` directory of the JDK. Use the tool from the JDK corresponding to the Java version that the project compiles or deploys with:

```shell
java -version
javac -version
jdeps --version
jdeps --help
```

`jdeps --help` lists the options of the exact installed version. The syntax has both short and long forms; some options such as `-summary`, `-verbose:package`, and `-verbose:class` use a single dash as published in the help output.

## 3. Inputs: JARs, Class Directories, and Specific Classes

`jdeps` accepts one or more paths:

```shell
jdeps library.jar
jdeps build/classes
jdeps build/classes/com/acme/catalog/CatalogService.class
```

- **JAR:** analyzes the classes inside the archive and the descriptor if the JAR is a modular JAR.
- **Directory:** analyzes the classes in a compiled directory, suited for the output of `javac`.
- **A single class:** isolates the dependencies of the class under investigation; external dependencies outside the input must be provided via the class path or module path for full resolution.

Distinguishing library locations:

| Location | How Java views it | Commonly used analysis options |
|---|---|---|
| Classpath | Classes belong to the unnamed module. | `--class-path` / `-cp`. |
| Module path, JAR with `module-info.class` | Explicit named module. | `--module-path`, `--module`. |
| Module path, JAR without descriptor | Automatic module. | `--module-path`, automatic module name. |

Dependency paths must be provided accurately. If dependencies are missing, `jdeps` may report `not found`; do not conclude that a dependency does not exist just because it is absent from the output.

## 4. Choosing the Analysis Level: Summary, Package, and Class

These are the most basic modes:

| Option | Output | When to use |
|---|---|---|
| `-summary` or `-s` | Dependency summary by archive/module. | When you want a quick look at which modules a JAR depends on. |
| `-verbose:package` | Dependency relationships between packages. | Finding internal packages or JDK packages that a package is using. |
| `-verbose:class` | Dependency relationships between classes. | Tracing a specific class or finding the source of a reference. |
| `-v` or `-verbose` | Detailed class-level analysis, including dependencies within the same package. | When you need to view all class-level edges. |

By default, verbose modes filter out some internal dependencies within the same package/archive. Use `-filter:none` when you need to see those relationships as well.

### Example Output

Suppose the `com.acme.catalog` JAR has a `CatalogService` class that uses `java.util.logging.Logger`, `java.time.Instant`, and an internal class `Store`.

Summary:

```shell
jdeps -summary mods/com.acme.catalog.jar
```

Sample output from JDK 24:

```text
com.acme.catalog -> java.base
com.acme.catalog -> java.logging
```

Package-level:

```shell
jdeps -verbose:package mods/com.acme.catalog.jar
```

Typical output snippet:

```text
com.acme.catalog.api -> com.acme.catalog.internal  com.acme.catalog
com.acme.catalog.api -> java.time                 java.base
com.acme.catalog.api -> java.util.logging         java.logging
```

Class-level:

```shell
jdeps -verbose:class mods/com.acme.catalog.jar
```

Typical output snippet:

```text
com.acme.catalog.api.CatalogService -> com.acme.catalog.internal.Store  com.acme.catalog
com.acme.catalog.api.CatalogService -> java.time.Instant                java.base
com.acme.catalog.api.CatalogService -> java.util.logging.Logger         java.logging
```

Looking at these levels, you can move from the general question "Which modules does the JAR need?" to the specific question "Which class pulls `java.logging` in?".

## 5. Analyzing Only Dependencies Exposed in the Public API

`--api-only` restricts results to dependencies referenced from public/protected members of public classes, including field types, parameter types, return types, and checked exceptions in API signatures.

```shell
jdeps --api-only mods/com.acme.catalog.jar
```

In the example, `CatalogService` uses `Logger` in its implementation but does not expose `Logger` in its public signature. Therefore, `java.logging` may appear in the full analysis but not in the API-only output. The `Instant` type is a public return type, so it is retained.

This is a way to check for dependencies leaked into the API contract. If a library plans to replace or hide an implementation, check API-only to see which types from a dependency are appearing in public signatures.

`--api-only` does not replace a full analysis: internal dependencies are still required for the program to run.

## 6. Filtering Dependencies by Package, Regex, or Module

Three commonly used dependency-filtering options:

```shell
jdeps --package java.util.logging library.jar
jdeps --regex 'java[.]util[.].*' library.jar
jdeps --require java.logging library.jar
```

- `--package` finds dependencies matching a package name; can be specified multiple times.
- `--regex` filters dependencies by regular expression.
- `--require` filters by target module name.

`--package`, `--regex`, and `--require` are mutually exclusive in a single run. Use whichever of the three fits the question you need to answer.

To analyze only a specific group of source classes, use `-include` with a class regex:

```shell
jdeps -include 'com[.]acme[.]catalog[.]api[.].*' -verbose:class library.jar
```

`-include` restricts which classes are analyzed; `--package` or `--regex` restricts which dependencies are reported. These two groups of options answer different questions.

## 7. Recursive Analysis and Transitive Dependencies

By default, `jdeps` analyzes the direct dependencies of the input. When you need to trace deeper:

```shell
jdeps --recursive library.jar
jdeps --no-recursive library.jar
jdeps --compile-time library.jar
```

- `--recursive` (or `-R`) continues traversing runtime dependencies and implicitly uses `-filter:none`.
- `--no-recursive` analyzes only direct dependencies.
- `--compile-time` shows the compile-time view of dependencies via transitive relationships.

Recursive analysis can produce much larger output because it includes indirect dependencies. Start with summary/direct dependencies and expand when you need to identify the chain through which a dependency is pulled in.

`--inverse` can be used together with `--package`, `--regex`, or `--require` to find artifacts/modules that depend directly or indirectly on matching nodes. This option is useful when you want to know "who is using this package/module?" rather than "what is this artifact using?".

## 8. Finding Missing Dependencies with `--missing-deps`

When analyzing a legacy JAR or class output, a class may reference a dependency that is no longer on the current class path/module path. Use:

```shell
jdeps --missing-deps application.jar
```

Example output:

```text
app.jar -> not found
   com.acme.app.App -> com.acme.helper.Helper  not found
```

In this case, `App` references `Helper`, but the JAR containing `Helper` was not provided for the analysis run.

Add the dependency to the class path:

```shell
jdeps --missing-deps --class-path lib/helper.jar application.jar
```

If no missing dependencies remain, the command prints no missing dependency list. For named modules, use `--module-path` to supply module dependencies.

`--missing-deps` helps detect unresolved references in bytecode. It does not verify classes loaded via `Class.forName` from runtime strings, plugins discovered via configuration, or resources opened by dynamic names.

## 9. Finding JDK Internal APIs with `--jdk-internals`

Libraries may reference JDK internal APIs, such as `sun.misc.Unsafe`. These APIs are not part of the stable Java SE contract and may change or be removed.

```shell
jdeps --jdk-internals legacy-library.jar
```

Sample output:

```text
legacy-library.jar -> jdk.unsupported
   com.acme.legacy.UnsafeUse -> sun.misc.Unsafe  JDK internal API (jdk.unsupported)
```

The tool also prints a warning and suggested replacements if available. When you see results, identify the specific class and API, then find a supported public API or redesign the dependent part.

`--jdk-internals` is not an ordinary filter; according to the JDK help output, do not combine it with `--package`, `--regex`, or `-summary` in the same run.

## 10. Analyzing Modules and Checking Module Descriptors

For an explicit modular JAR, specify the module path and module name:

```shell
jdeps --module-path mods --module com.acme.catalog -summary
```

Analyzing a specific module lets you work with the module graph rather than relying solely on an archive path.

### Checking the Descriptor

```shell
jdeps --module-path mods --check com.acme.catalog
```

`--check` prints the descriptor, the analyzed dependencies, and the graph after transitive readability reduction. It can also identify unused qualified exports.

### Listing Module Dependencies

```shell
jdeps --module-path mods --module com.acme.catalog --list-deps
jdeps --module-path mods --module com.acme.catalog --list-reduced-deps
jdeps --module-path mods --module com.acme.catalog --print-module-deps
```

- `--list-deps` lists module dependencies and can perform transitive analysis.
- `--list-reduced-deps` removes readability edges implied by `requires transitive`.
- `--print-module-deps` prints a comma-separated list of module names; the result can be passed as input to `jlink --add-modules` when creating a runtime image.

Example output of `--print-module-deps`:

```text
java.base,java.logging
```

Do not treat this output as the complete module list for all deployment environments if the application also uses reflection, service binding, plugins, or runtime dependencies that cannot be inferred from bytecode. Also check the deployment configuration and test the runtime image.

## 11. Exporting Dependency Graphs

`--dot-output` generates DOT files for visualizing the dependency graph:

```shell
jdeps --dot-output build/jdeps-graph mods/com.acme.catalog.jar
```

The target directory contains `.dot` files for the archives and the summary. You can use Graphviz or another DOT viewer to render them as images. For large JARs, the graph helps spot central dependencies, widely coupled packages, and module groups that need to be split.

Do not edit DOT files and treat them as original `jdeps` output; if inputs or options change, rerun the command to generate a new graph.

## 12. Generating a Suggested Module Descriptor for Legacy JARs

For JARs that do not yet have `module-info.class`, `jdeps` can generate a template module descriptor:

```shell
jdeps --generate-module-info generated-modules legacy-library.jar
```

Example generated descriptor:

```java
module legacy.lib {
    exports com.acme.legacy;
}
```

This is a starting point for modularizing a library, not a descriptor verified to be right for every situation. You need to review:

- The module name and its stability.
- All truly required dependencies and `requires` scope.
- Which packages are APIs that need `exports`, and which should remain internal.
- Whether reflection requires `opens`.
- Whether service consumers/providers require `uses` and `provides`.
- Dynamically loaded classes, resources, native libraries, and runtime configuration.

`--generate-module-info` operates on the specified JARs and does not accept `--class-path` or `--dot-output` in the same run. If the library genuinely needs to open all packages for deep reflection, there is `--generate-open-module`; use it only when the design calls for it, because an open module widens reflection access at runtime.

## 13. Multi-Release JARs

A multi-release JAR can contain different classes per Java version under `META-INF/versions/`. When you need to analyze a specific version, specify:

```shell
jdeps --multi-release 17 library.jar
```

The value can be an integer of 9 or higher, or `base`. Choose the exact target version so the result reflects the class variant that the corresponding runtime will use. Do not use this option on ordinary non-multi-release JARs unless specifically needed.

## 14. End-to-End Example: Analyzing a JAR with API and Implementation Packages

This example consists of an explicit module `com.acme.catalog` with an API package and an internal package:

```text
src/
└── com.acme.catalog/
    ├── module-info.java
    ├── com/acme/catalog/api/CatalogService.java
    └── com/acme/catalog/internal/Store.java
```

**`src/com.acme.catalog/module-info.java`:**

```java
module com.acme.catalog {
    requires java.logging;
    exports com.acme.catalog.api;
}
```

**`src/com.acme.catalog/com/acme/catalog/api/CatalogService.java`:**

```java
package com.acme.catalog.api;

import com.acme.catalog.internal.Store;
import java.time.Instant;
import java.util.logging.Logger;

public final class CatalogService {
    private static final Logger LOG = Logger.getLogger(CatalogService.class.getName());
    private final Store store = new Store();

    public String findName(String id) {
        LOG.info("Looking up " + id);
        return store.findName(id);
    }

    public Instant generatedAt() {
        return Instant.now();
    }
}
```

**`src/com.acme.catalog/com/acme/catalog/internal/Store.java`:**

```java
package com.acme.catalog.internal;

public final class Store {
    public String findName(String id) {
        return "Item-" + id;
    }
}
```

### Compiling and Packaging

Run from the project directory using JDK 17 or higher:

```shell
javac --module-source-path src -d out -m com.acme.catalog
mkdir mods
jar --create --file mods/com.acme.catalog.jar -C out/com.acme.catalog .
```

### Viewing Dependencies at Each Level

```shell
jdeps -summary mods/com.acme.catalog.jar
jdeps -verbose:package mods/com.acme.catalog.jar
jdeps -verbose:class mods/com.acme.catalog.jar
jdeps --api-only mods/com.acme.catalog.jar
```

With JDK 24.0.2, the example summary shows `java.base` and `java.logging`. Package-level shows `com.acme.catalog.api` referencing `com.acme.catalog.internal`, `java.time`, and `java.util.logging`. Class-level points to `CatalogService` as the class using `Store`, `Instant`, and `Logger`.

API-only keeps `java.time.Instant` because it is a public return type, but omits `Logger` which is used only in the implementation. This result helps separate API contract dependencies from implementation dependencies.

### Checking the Module Graph and Generating DOT

```shell
jdeps --module-path mods --check com.acme.catalog
jdeps --module-path mods --module com.acme.catalog --print-module-deps
jdeps --dot-output build/jdeps-graph mods/com.acme.catalog.jar
```

For this JAR, the minimal module list returned by the analysis is `java.base,java.logging`. The DOT file lets you visually inspect the edges from `com.acme.catalog` to the platform modules.

## 15. Workflow for Analyzing a Library in a Real Project

1. Identify the exact JAR artifact and version; record its checksum if you need to compare results across builds.
2. Run `jdeps -summary` to get an overview of dependencies.
3. Run `-verbose:package` to identify internal packages and external dependencies.
4. Run `-verbose:class` to trace back to the class creating a dependency under investigation.
5. Use `--api-only` to check for dependency types leaked in the public API.
6. Supply the proper `--class-path` or `--module-path`, then run `--missing-deps` to detect unresolved dependencies.
7. Run `--jdk-internals` to find JDK internal APIs.
8. For modular JARs, use `--check`, `--list-deps`, or `--print-module-deps` to inspect the module graph.
9. Export `--dot-output` when you need to present or analyze the dependency structure.
10. If modularizing a legacy JAR, use `--generate-module-info` as a draft, then manually review and test at runtime.
11. Run integration tests on the exact JDK, classpath/module path, and actual deployment configuration.

## 16. Limitations to Keep in Mind

- `jdeps` analyzes bytecode statically; it does not run the application and does not measure dependency usage frequency.
- `Class.forName("...")`, reflection, service discovery, plugin registries, class names in configuration files, and JNI may not produce ordinary dependency edges in bytecode.
- A dependency may be loaded at runtime without appearing fully in static reports; check configuration and integration tests.
- `--api-only` inspects only public/protected APIs of public classes and does not represent all runtime dependencies.
- `--print-module-deps` helps build a runtime image but does not guarantee by itself that the image has every resource, provider, or plugin the application needs.
- An auto-generated descriptor is a suggestion. Review `requires`, `exports`, `opens`, `uses`, and `provides` before releasing an explicit modular JAR.

## 17. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| `not found` in output. | Missing dependency on the class path/module path or incorrect path specified. | Supply the proper dependencies using `--class-path` or `--module-path`. |
| Dependencies of a class are not shown. | A summary/package filter is active or the class is not in the analyzed set. | Run `-verbose:class`, verify the input, and use `-include` properly. |
| Output is too large. | Using recursive or class-level across the entire dependency graph. | Start with `-summary`, `-verbose:package`, and `--no-recursive`, then expand. |
| `--module` reports module not found. | Module path is missing the JAR or the module name does not match the descriptor. | Check `jar --describe-module` and `--module-path`. |
| `--jdk-internals` detects an internal API. | Bytecode depends on an API that is not stable Java SE. | Find a replacement API and update the library. |
| Generated descriptor compiles, but the module fails to run. | Missing service declarations, opens, dynamic dependencies, or runtime configuration. | Review the descriptor and run integration tests; do not release the auto-generated version directly. |
| `--multi-release` produces unexpected results. | Analyzing the wrong class variant or wrong target release. | Select the right version with `--multi-release`. |

## References

- [The `jdeps` Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html)
- [The `jar` Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html)
- [The `javac` Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [Java Platform Module System — Module Dependencies (JLS, Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html)
