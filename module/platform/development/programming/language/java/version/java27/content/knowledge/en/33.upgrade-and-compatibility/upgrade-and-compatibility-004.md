# Using jdeps, jdeprscan, and Compiler Warnings to Identify Remediation Targets

When upgrading an application from an older JDK to Java 27, running `java --version` successfully or compiling a single module is not enough to conclude the system is compatible. Issues can stem from **deprecated or removed APIs**, dependencies on **JDK internal APIs**, external libraries that do not yet support the new JDK, changes in module resolution, or long-ignored type and access warnings.

The JDK provides three tools you can use immediately for **early detection** of these problem areas:

- **`jdeps`** performs **static dependency analysis on bytecode**: which APIs and modules do classes/modules/JARs require, and do they reference JDK internal APIs or have missing dependencies?
- **`jdeprscan`** scans **bytecode** for usage of **deprecated Java SE APIs**, even when only compiled artifacts exist without source code.
- **`javac` with `-Xlint`, `-Werror`, and `--release`** inspects **source code at compile time**, catching deprecated/for-removal APIs, unchecked conversions, raw types, and enforcing source/API/bytecode bounds for the target Java version.

This lesson belongs to the **Java 27 Upgrade and Compatibility** chapter, in module **JAVA_VERSION_JAVA27 – Java 27 and Related Knowledge**. All examples focus on auditing, classifying, and refactoring code to use APIs still supported in Java 27; snippets using older APIs serve only to illustrate **what to eliminate**, not new development patterns using legacy APIs.

## 1. Compatibility Has Multiple Layers: Not Just "It Runs"

A project may compile with JDK 27 and still fail in production:

| Compatibility Layer | Question to Answer | Evidence to Collect |
| --- | --- | --- |
| **Source** | Is the source valid against Java 27 language and APIs? | `javac --release 27`, compiler errors/warnings |
| **Bytecode/runtime** | Can the actual runtime read the class files? | Class-file version, startup/smoke tests on target JDK |
| **API lifecycle** | Does it call deprecated or for-removal APIs? | `jdeprscan`, `javac -Xlint:deprecation,removal` |
| **JDK internals** | Does it rely on `sun.*`, `jdk.internal.*`, or unsupported APIs? | `jdeps --jdk-internals`, code/config review |
| **Dependency graph** | Are any classes/JARs/modules missing at packaging? | `jdeps --missing-deps`, build dependency resolution |
| **Module boundaries** | Are there module-readability, export, or deep-reflection errors? | `jdeps`, compile/runtime tests, JPMS errors |
| **Third-party ecosystem** | Do frameworks/drivers/agents/native libraries support JDK 27? | Release notes, dependency inventory, integration tests |
| **Business behavior** | Do stored data, TLS, serialization, time, and results remain correct? | Regression, integration, security, and performance tests |

**None of these three tools proves compatibility across all layers.** `jdeps` and `jdeprscan` are **static analysis** tools; they do not execute business transactions. `javac` checks only the source it compiles, not pre-published binary libraries.

### 1.1. Different States of an API

Distinguish between:

1. **Supported/public API**: API published through modules/packages with an explicit usage contract.
2. **Deprecated API**: may still exist for compatibility, though avoidance is recommended; do not infer it has been removed.
3. **Deprecated for removal**: stronger signal of planned future removal; prioritize remediation.
4. **Removed API**: no longer present in the target JDK; code may fail compilation, linkage, or runtime without necessarily emitting warnings.
5. **JDK internal API**: implementation detail that may be encapsulated or changed outside any public API contract; it is **not synonymous** with deprecated.

`@Deprecated(forRemoval = true)` does not automatically specify an exact removal date. The tool surfaces *suspect sites*, while remediation decisions rely on **API docs, migration guides, and real impact**.

## 2. Role of the Three Tools in One Workflow

```text
   Source code + compiled classes/JARs + dependency inventory
                         |
            +------------+--------------+
            |            |              |
            v            v              v
         javac          jdeps        jdeprscan
        -Xlint         --jdk-internals  --release 27
        --release      --missing-deps   --for-removal
            |            |              |
            v            v              v
      Source warnings  Dependency     Java SE API
      / compile errors graph          deprecations
            |            |              |
            +------------+--------------+
                         |
                         v
              Classify & prioritize
                         |
                         v
           Fix source / swap dependencies
                         |
                         v
              Recompile + re-scan
                         |
                         v
             Test application on Java 27
```

A practical order:

1. **Inventory** deployed artifacts and select a concrete JDK 27/toolchain.
2. Run **`jdeps`** on real JAR/class files to find internals, missing dependencies, or module edges.
3. Run **`jdeprscan`** to scan bytecode for deprecated/for-removal Java SE API usage.
4. Compile source with **`javac` or the build-tool compiler**, enabling relevant warning categories.
5. Fix code, upgrade dependencies, or redesign; **re-run all three checks** and runtime tests.

Do not ignore one tool's output just because the other two report nothing: they **do not look for the same kinds of issues**.

## 3. Preparing Inputs: JDK Version, Artifacts, and Classpath

Before auditing, confirm all tools come from the **JDK 27 used for the upgrade**:

```shell
java --version
javac --version
jdeps --version
jdeprscan --version
```

`jdeps` and `jdeprscan` are **JDK tools** (typically under the JDK's `bin` directory), not tools included in every minimal runtime image. If a custom container holds only selected runtime modules, run the tools on a **build/CI machine with a full JDK**.

Typical inputs look like:

```text
build/
  classes/
    java/
      main/
        com/example/orders/OrderService.class
  libs/
    orders-app.jar
dependencies/
  client-library.jar
  database-driver.jar
```

This is an **illustrative layout**, not a mandatory directory structure. Know whether `orders-app.jar` is a **thin JAR** containing only application code, a **fat/uber JAR** embedding dependencies, or a modular JAR; `--class-path`/`--module-path` preparation differs accordingly.

### 3.1. Always Scan Exact Deployable Artifacts

- Scanning `src/main/java` directly with `jdeps` yields nothing: **`jdeps` analyzes bytecode**, not source code.
- Scanning an older build's JAR while deploying a newer build yields a report unrepresentative of the current release.
- Scanning only the application artifact without dependencies can miss binary libraries directly calling internal APIs.
- For a **multi-release JAR**, choose the version view matching the target runtime so prioritized class files are analyzed accurately.

Do not execute the build commands in this lesson as an automated step of authoring this document; these are **commands for learners to apply to their own projects**.

### 3.2. Path Separators Across Operating Systems

Multi-entry paths use different separators:

```text
Linux/macOS: lib/a.jar:lib/b.jar
Windows:     lib\a.jar;lib\b.jar
```

When copying commands into CI, adjust separators and quoting; do not assume Unix `:` equals Windows `;`. Subsequent command snippets assume a Unix shell unless a separate Windows example is shown.

## 4. `jdeps`: Reading Dependencies from Bytecode

`jdeps` (Java class dependency analyzer) analyzes `.class` files, class directories, JARs, or modules and prints dependencies at the **module, package, or class** level.

Examples:

```shell
# Analyze packages/modules statically referenced by the JAR.
jdeps build/libs/orders-app.jar

# Summarize dependencies.
jdeps -summary build/libs/orders-app.jar

# Inspect at class level.
jdeps -verbose:class build/libs/orders-app.jar

# Inspect all analyzed class links without standard filtering.
jdeps -verbose build/libs/orders-app.jar
```

Run commands only when the JAR file actually exists. `jdeps` reveals the bytecode dependency graph, but does not confirm external services, databases, runtime configurations, or reflection work at runtime.

Illustrative output:

```text
orders-app.jar -> java.base
orders-app.jar -> java.sql
   com.example.orders (orders-app.jar)
      -> java.lang                  java.base
      -> java.sql                   java.sql
```

This shows the artifact uses packages in `java.sql`; it **does not** prove a database driver is present at runtime or that database connections succeed.

### 4.1. `--api-only` Differs from Full Call Analysis

`--api-only` restricts analysis to **public/protected API signatures** of public classes, such as parameter and return types. It is useful when evaluating the **API surface published by a library**:

```shell
jdeps --api-only -verbose:class build/libs/public-library.jar
```

Do not use `--api-only` to conclude the **internal implementation** has no risky dependencies; run full analysis to find usages inside method bodies. To detect JDK internal APIs, use `--jdk-internals` as shown in Section 5.

### 4.2. Exporting Dependency Graphs

`jdeps` can generate DOT-format graphs:

```shell
jdeps --dot-output out/jdeps-graph build/libs/orders-app.jar
```

The command **writes files** into the specified directory (including `.dot` files). Because its purpose here is illustrative, do not execute it against this lesson's workspace; in real use, write to a **dedicated build report directory** and manage artifact retention.

## 5. Finding JDK Internal APIs with `jdeps --jdk-internals`

A major upgrade risk is an application or library calling classes **outside the supported public API**, such as certain classes under `sun.*` or `jdk.internal.*`. They may work on older JDKs or under special flags, yet the Java Platform Module System (JPMS) can block access upon upgrading.

```shell
jdeps --jdk-internals build/libs/orders-app.jar
```

If the application has dependencies, provide the corresponding classpath/module path:

```shell
jdeps --jdk-internals \
  --class-path "dependencies/client-library.jar:dependencies/database-driver.jar" \
  build/libs/orders-app.jar
```

Illustrative output:

```text
orders-app.jar -> java.base
  com.example.legacy.LegacyCodec -> jdk.internal.misc.Unsafe  JDK internal API
```

**Do not rely on exact wording of illustrative output**: labels and classified sets depend on the JDK, artifact, and configuration. The core signal is the **detected reference to an internal API**.

### 5.1. How to Handle Detected Internals

1. Identify **who owns the call site**: application source, vendor library, agent, or generated code.
2. If in **application code**, migrate to a **supported public API** when an equivalent replacement exists.
3. If in a **dependency**, check for a release supporting JDK 27 or request a vendor fix.
4. If runtime flags like `--add-exports` or `--add-opens` are present, treat them as **scoped, time-bound technical debt**, not proof of sustainable compatibility.
5. Re-run `jdeps` and functional tests to ensure the replacement preserves behavior.

**Never assume switching `sun.*` to `jdk.internal.*` fixes anything.** Both can be internal and subject to strong encapsulation.

### 5.2. `--jdk-internals` Misses Dynamic Access Patterns

`jdeps` detects **static references in bytecode**. Code constructing class names from `String` for reflection, loading native libraries via JNI, or relying on `ServiceLoader`/plugin configs may leave no explicit static edge.

Therefore, clean `jdeps --jdk-internals` output **does not guarantee** the application will avoid `InaccessibleObjectException`, `IllegalAccessError`, or module-related runtime errors. Real integration and smoke tests remain essential.

## 6. Detecting Missing Dependencies with `jdeps --missing-deps`

Many post-upgrade failures stem from packaging: a library present on a developer's machine is absent in the container, a JAR was renamed, or a module failed to resolve.

```shell
jdeps --missing-deps build/libs/orders-app.jar
```

If the output reports a class **not found**, supply the required runtime dependency graph:

```shell
jdeps --missing-deps \
  --class-path "dependencies/client-library.jar:dependencies/database-driver.jar" \
  build/libs/orders-app.jar
```

**Do not ignore missing-class messages by default.** They can leave analysis incomplete or trigger `NoClassDefFoundError` on a rarely executed path.

### 6.1. `--ignore-missing-deps` Helps Exploration, Not Final Sign-Off

`jdeps` supports `--ignore-missing-deps` in certain modes. It can help **continue exploration** despite incomplete dependencies, but does not mean dependencies are complete. Reports using this flag must explicitly note **analysis gaps**.

Run the final scan with a complete classpath/module path and keep a list of unresolved dependencies. Never "fix" missing classes by blindly adding random JARs found on disk without controlling versions and provenance.

## 7. Using `jdeps` to Inspect Module Dependencies

For applications with `module-info.java` or when building custom runtimes with `jlink`, the following options are useful:

```shell
# List identifiable module dependencies.
jdeps --list-deps build/libs/orders-app.jar

# Reduce edges implied by requires transitive.
jdeps --list-reduced-deps build/libs/orders-app.jar

# Print a comma-separated module list.
jdeps --print-module-deps build/libs/orders-app.jar
```

`--print-module-deps` can inform **`jlink --add-modules` exploration**. It is a starting point, **not proof that a custom image includes all dynamically loaded providers**, service bindings, resources, and native dependencies. Test startup and real code paths of the packaged runtime.

### 7.1. Modular JARs and the Module Path

For modular artifacts, prepare an appropriate module path:

```shell
jdeps --module-path "mods:dependencies" --module com.example.orders
```

`com.example.orders` is an **illustrative module name** to replace with the real descriptor. `--module` works only when the module resolves properly from the module path.

`jdeps --check com.example.orders` can also inspect the module graph/descriptor and unused qualified exports per tool rules. It **does not replace** running the application to catch runtime deep-reflection failures.

### 7.2. Generated `module-info.java` Is Only a Draft

`jdeps --generate-module-info output-dir some-library.jar` generates a **draft module descriptor**. It **writes files** and has restrictions with certain options. Never use the output as a final module contract without reviewing `exports`, `opens`, providers, reflection, native access, and consumers.

In this lesson, focus on **reading dependencies and analyzing risks**, rather than editing dependency module descriptors during scanning.

## 8. Multi-Release JARs: Choosing the Right Version View

A **multi-release JAR** can contain distinct class files selected by the JVM based on runtime version, such as entries under `META-INF/versions/21` and `META-INF/versions/27`. Scanning the wrong view can miss code paths actually executed on Java 27.

```shell
# Analyze the Java 27 view of a multi-release JAR.
jdeps --multi-release 27 --jdk-internals build/libs/client-library.jar

# Compare against an older runtime view when needed.
jdeps --multi-release 21 --jdk-internals build/libs/client-library.jar
```

`--multi-release` accepts Java version numbers from 9 onward or `base`. Differences between two reports show **which class dependencies vary by release view**, without proving every view's code has passed tests.

### 8.1. Watch Bytecode Versions

JDK 27 can read class files from supported older releases, whereas an older JDK cannot run class files newer than its supported limit. If a product must **run across multiple JDKs**, compile with the appropriate `--release` and test on **each target runtime**; running `jdeps` under JDK 27 does not replace backward-compatibility testing.

## 9. Limits of `jdeps`: Static Dependencies Do Not Prove Runtime Execution

`jdeps` relies on dependency information readable from class files. The following cases may not be fully represented:

- `Class.forName(classNameFromConfig)`, plugin discovery, reflective member lookup by name.
- `ServiceLoader` and providers activated only when configuration or runtime module resolution matches.
- JNI, native libraries, and native symbols/dependencies outside the JVM.
- Resources like `.properties`, TLS certificates, database drivers/configs, scripts, and serialization formats.
- Logic generated or altered via runtime bytecode instrumentation.
- Transactional correctness and library semantic changes despite an unchanged public API.

Example:

```java
String providerName = System.getProperty("app.provider");
Class<?> providerType = Class.forName(providerName);
```

In bytecode, there is an explicit link to `Class.forName`, yet **no static reference** to the concrete class named by `providerName`. A clean `jdeps` report claiming "no JDK internals" still requires testing under **real runtime configurations**.

### 9.1. Do Not Treat "Every Dependency" as an Error

Depending on `java.sql`, `java.net.http`, or `java.xml` through public APIs is normal when needed by the application. What matters is:

1. **Missing dependencies** needed at runtime.
2. **Dependencies on internal/unsupported APIs**.
3. **Unintended architectural pulls**, e.g., a core utility dragging in an unnecessary GUI module.
4. **Public APIs exposing implementation types** that hinder dependency replacement.

Reports should separate **inventory** from **actionable findings**; do not plan changes simply because a tool prints many lines.

## 10. `jdeprscan`: Finding Deprecated Java SE APIs in Bytecode

`jdeprscan` (deprecated API elements scanner) scans `.class` files, class directories, or JARs to detect **calls or references to deprecated Java SE APIs**:

```shell
# Analyze a built JAR.
jdeprscan build/libs/orders-app.jar

# Or a classes directory.
jdeprscan build/classes/java/main

# Select deprecation set per Java SE 27.
jdeprscan --release 27 build/libs/orders-app.jar
```

**Important:** It **does not** report every `@Deprecated` API from third-party libraries. For instance, a `@Deprecated` method in an internal payment library may trigger a `javac` warning when compiling callers, yet `jdeprscan` **is not designed** to report it because it is not part of Java SE.

### 10.1. What `jdeprscan` Does Not Do

- Does not catch source syntax errors or unsupported language features.
- Does not detect an API **already removed from the JDK** if metadata needed for scanning is no longer present.
- Does not reveal risks from **reflection**, JNI, runtime instrumentation, or configuration.
- Does not verify that an external library is **behaviorally** compatible with Java 27.
- Does not automatically pick replacement APIs or rewrite code.

For code with available source, **combine `jdeprscan` with `javac -Xlint`** rather than picking only one.

## 11. Key `jdeprscan` Options for Upgrades

| Option | Meaning | Notes |
| --- | --- | --- |
| `--release 27` | Scan against Java SE 27's deprecated API set | Requires running the tool from a **JDK supporting release 27** |
| `--for-removal` | Show only APIs marked deprecated **for removal** | Does not mean those APIs are already removed |
| `--list` / `-l` | List deprecated APIs known to the tool | Do **not** pass JARs/classes to scan alongside `--list` |
| `--class-path PATH` | Supply dependent classes to resolve bytecode | Path must match runtime/build |
| `--verbose` | Add detail during analysis | Useful when investigating findings |
| `--help` | Inspect exact syntax of the executable | Avoids using outdated syntax from docs for other releases |

Scan solely for APIs slated for removal:

```shell
jdeprscan --release 27 --for-removal build/libs/orders-app.jar
```

List the metadata sets known to the scanner:

```shell
jdeprscan --release 27 --list
jdeprscan --release 27 --for-removal --list
```

**`--list` does not analyze any artifact.** Its output is simply the catalog of APIs the tool knows in that group, **not** your project's usages.

### 11.1. Watch Differences Between Old Docs and Your Running JDK

Some guides or snippets reused from earlier JDK generations list outdated `--release` sets. When targeting Java 27, run:

```shell
jdeprscan --help
```

On a supporting JDK 27 release, `--release 27` is valid. Never assume `--release` accepts arbitrary future versions if the running tool does not support them, and do not copy a Java 9 list of valid versions directly onto Java 27.

### 11.2. `--release` Changes Only the Target Deprecation Catalog

A library built with Java 17 may still call an API deprecated in Java 27. Scanning against Java SE 27 reveals **the API status in the target JDK**. This differs from recompiling source with `--release 17` or executing the artifact on JDK 17.

To compare deprecation changes between two milestones, scan the same artifact with each supported `--release` and **diff the findings**. Do not mistake report deltas for confirmation that an API has already been removed.

## 12. Complete Classpath: Prerequisite for Useful `jdeprscan` Results

`jdeprscan` needs visibility into classes the artifact depends on. When classes are missing, it may report:

```text
error: cannot find class ...
```

When that happens, never conclude "no deprecations found." Supply the classpath:

```shell
# Linux/macOS: colon : separates entries.
jdeprscan --release 27 \
  --class-path "dependencies/a.jar:dependencies/b.jar" \
  build/libs/orders-app.jar
```

On Windows, use a semicolon:

```powershell
jdeprscan --release 27 --class-path "dependencies\a.jar;dependencies\b.jar" build\libs\orders-app.jar
```

Do **not** blindly mix `jdeps`'s `--module-path` into `jdeprscan`: `jdeprscan` does not share `jdeps`'s exact option set. Check `jdeprscan --help` for supported syntax and assemble an appropriate dependency classpath.

### 12.1. Scanning Dependencies Separately When Needed

An application might not call deprecated APIs directly while a library JAR does. To inventory scope:

```shell
jdeprscan --release 27 dependencies/a.jar
jdeprscan --release 27 dependencies/b.jar
```

These commands assume dependencies are provided or the package is self-contained for referenced classes. Across hundreds of artifacts, automate iteration from the build system's dependency list, rather than ignoring resolution errors to obtain a clean-looking report.

Do not confuse third-party vendor library output with errors requiring edits to your own source lines. For unowned dependencies, the path forward is usually **upgrading**, replacing, or working with the vendor, backed by regression tests.

### 12.2. Java SE API Scope vs. JDK Internal APIs

`jdeprscan` focuses solely on **Java SE API deprecation**. An internal JDK API may not appear in `jdeprscan` despite high risk; always run `jdeps --jdk-internals` separately.

Conversely, a deprecated public Java SE API can appear in `jdeprscan` even when `jdeps --jdk-internals` finds nothing, because **"deprecated" and "internal" are distinct properties**.

## 13. Decoding `jdeprscan` Output

Output may show class names in **JVM internal form** (slashes `/`), method names, parameters, and return types as **method descriptors**.

Illustrative example:

```text
class example/LegacyConsumer uses deprecated method java/util/Date::getYear()I
```

How to read it:

- `example/LegacyConsumer`: class **using** the API.
- `java/util/Date`: Java SE class providing the deprecated API.
- `getYear`: method name.
- `()I`: zero parameters, returning primitive `int`.

Common JVM descriptor tokens:

| Token | Meaning |
| --- | --- |
| `I` | `int` |
| `J` | `long` |
| `Z` | `boolean` |
| `D` | `double` |
| `V` | `void` |
| `Ljava/lang/String;` | Reference to `java.lang.String` |
| `[I` | Array `int[]` |
| `(Ljava/lang/String;)V` | Method taking `String`, returning `void` |
| `<init>` | Special class-file name for constructors |
| `<clinit>` | Class initialization method |

Use **class name and signature** to locate the exact call site and replacement, especially with overloaded methods. Never assume all overloads sharing a method name are deprecated.

### 13.1. Code Needing Fixes May Not Reside in Current Source

Because `jdeprscan` reads bytecode, it can surface usages in:

- Published dependency JARs.
- Class files generated by annotation processors.
- Artifacts built from an older branch/tag whose current source has changed.

In such cases, trace back from the **class name** to the owning artifact and exact source version. Do not modify unrelated current code just because a method name looks similar.

## 14. Why `javac -Xlint` Is an Indispensable Warning Layer

`jdeps`/`jdeprscan` require existing bytecode. Developers, however, also need to catch problems **during source compilation**, before producing new artifacts.

`javac` provides options such as:

```shell
# Enable focused warning categories for migration.
javac -Xlint:deprecation,removal,unchecked,rawtypes \
  --release 27 -d out src/MigrationProbe.java
```

This command assumes input files exist, the output directory is writable, and all sources/dependencies are supplied. For multi-file or multi-package codebases, compile through the build tool or pass the full source set and classpath.

Warning categories:

| `-Xlint` Flag | Risks Detected |
| --- | --- |
| `deprecation` | Referencing/overriding deprecated elements |
| `removal` | Using APIs marked **for removal** |
| `unchecked` | Unchecked conversions/casts/operations from generics/type erasure |
| `rawtypes` | Using raw generic types |
| `preview` | Warnings related to preview language features when applicable |
| `module` | Issues related to module declarations/access |
| `processing` | Issues related to annotation processing |
| `serial` | Warnings related to `Serializable` and serial version |
| `try` | Certain issues in `try`/`try-with-resources` |

**Not all categories are enabled by default.** In Java 27's `javac`, defaults include `removal` and `preview`, but not all categories such as `deprecation` or `unchecked`. Explicitly enabling what you want audited keeps build logs complete and repeatable.

### 14.1. `-Xlint` and `-deprecation`

`-deprecation` is shorthand for `-Xlint:deprecation`. You can run:

```shell
javac -deprecation -d out src/MigrationProbe.java
```

Prefer `-Xlint:...` over bare `-deprecation` when the project also wants to check `removal`, `unchecked`, or other categories.

### 14.2. `-Xlint:all`

```shell
javac -Xlint:all --release 27 -d out src/MigrationProbe.java
```

`-Xlint:all` enables all warning categories supported by that JDK for broader visibility. However, it can generate high output volume including warnings unrelated to migration. In CI, triage output so **critical warnings are not buried under thousands of lines of noise**.

### 14.3. Warnings Do Not Automatically Mean Runtime Failures

An `unchecked` warning indicates the compiler cannot prove type safety for a conversion; it **does not** guarantee every run will throw `ClassCastException`. Still, it remains a risk to evaluate, especially at generic/reflection boundaries.

Similarly, a `deprecation` warning does not mean the API was deleted in Java 27; it signals that the contract and replacement plan should be reviewed.

## 15. `-Werror` and `-Werror:removal`: When to Turn Warnings into Build Failures?

Once a team has cleared critical warnings and wants to **prevent regressions**, the compiler can fail the build when warnings appear:

```shell
# Strict: any enabled compiler warning fails compilation.
javac -Xlint:deprecation,removal,unchecked,rawtypes \
  -Werror --release 27 -d out src/MigrationProbe.java
```

In Java 27, `javac` also supports **`-Werror:removal`** so that only `removal`-category warnings become errors:

```shell
# Block only usage of APIs marked for removal.
javac -Xlint:deprecation,removal,unchecked \
  -Werror:removal --release 27 -d out src/MigrationProbe.java
```

`-Werror` does not fix code on its own. It merely fails compilation when warnings in the selected scope occur. Never drop it immediately onto a legacy codebase with thousands of warnings and declare modules unbuildable.

### 15.1. Phased Warning Enforcement Roadmap

1. **Observe:** enable `-Xlint`, gather reports, and classify findings.
2. **Prioritize P0/P1:** resolve for-removal APIs, internals, and compiler errors first.
3. **Prevent regressions:** enable `-Werror:removal` on clean source sets/modules.
4. **Expand:** fail on `deprecation`, `unchecked`, or all warnings once a clean baseline and exception process exist.
5. **Maintain:** review new warnings in pull requests so warning counts never creep upward across releases.

Ensure warnings from **annotation processors/generated sources** are routed to their proper owners; do not disable all warnings just to silence generated-code findings without a processor upgrade plan.

### 15.2. Warnings Can Still Be Suppressed or Reside in Binaries

`@SuppressWarnings` and compiler options can suppress certain warnings; `-Werror` acts only on **warnings emitted by the compiler**. Moreover, precompiled JARs **do not get their source re-checked by `javac`** simply because your application passes `-Werror`.

That is why compile warnings must be paired with **`jdeprscan` on artifacts**, `jdeps` on dependencies, and a suppression governance policy.

## 16. `--release`: Enforcing Language, API, and Class-File Targets

`--release N` instructs `javac` to apply language rules and public API surfaces matching Java release `N`, while emitting class files targeting that release.

```shell
# Upgraded application requiring Java 27 only.
javac --release 27 -d out src/MigrationProbe.java

# Library that must still run on Java 21 and Java 27.
javac --release 21 -d out src/PortableLibrary.java
```

These two commands represent **different build targets**; learners must substitute project filenames. If Java 27 APIs absent from Java 21 are used, the second command fails compilation. This is essential when a library needs **backward compatibility**, rather than only checking that it runs on a developer machine with a newer JDK.

### 16.1. Why Not Use Only `-source` and `-target`?

`--source` controls language syntax and `--target` controls class-file version; this pair alone **does not prevent** code from accidentally referencing APIs present only in the compiling JDK.

`--release` handles both **source/API surface** and bytecode target, making it the right choice for builds targeting an older Java release. It **cannot be combined** with `-source` or `-target` in the same invocation.

### 16.2. `--release 21` and Scanning Against Java SE 27 Serve Different Purposes

Suppose a library must run on both Java 21 and 27:

- Build with `javac --release 21` to keep language/API/bytecode compatible with 21.
- Run `jdeprscan --release 27` on that artifact to see which **Java SE APIs become deprecated as of JDK 27**.
- Test the artifact on **both JDK 21 and JDK 27**.

No single command replaces all three checks.

### 16.3. Preview Features Are a Different Contract

Do not add `--enable-preview` to a migration build merely to force uncompilable source through. Preview features require matching compiler/runtime flags and may change in subsequent JDKs. For production software needing durable compatibility, use preview features only with explicit experimentation, testing, and migration policies.

## 17. `@SuppressWarnings`: Do Not Turn Clean Reports into an Illusion

Java supports targeted suppression:

```java
@SuppressWarnings("unchecked")
static <T> T castFromTrustedBoundary(Object raw, Class<T> type) {
    return type.cast(raw);
}
```

The example above **does not actually need** `@SuppressWarnings("unchecked")` because `Class.cast` is checked at runtime; the annotation merely shows how a category can be hidden. In new code, **remove unnecessary suppressions**.

A valid suppression should:

- Sit on the **narrowest possible scope** containing the warning.
- Document a **concrete rationale** and tests guarding the safety assumption.
- Have an **issue/owner and expiration** if temporarily accepting migration risk.
- Never replace fixing a deprecated/for-removal API that has a supported replacement.

Do not configure `-Xlint:none` project-wide just to keep CI green. Doing so erases signals needed for future upgrades.

### 17.1. `@Deprecated` on Your Own Code Also Needs a Roadmap

In a custom API:

```java
public final class CatalogApi {
    @Deprecated(since = "2.0", forRemoval = true)
    public static String oldCode(String text) {
        return text.strip();
    }

    public static String normalizeCode(String text) {
        return text.strip();
    }
}
```

The compiler can warn on source callers of `oldCode` in other classes. **`jdeprscan` will not flag `CatalogApi.oldCode`**, because it is not a Java SE API. Managing lifecycles for internal or third-party APIs requires compiler warnings, appropriate binary/source scanners, and library release notes.

**`forRemoval=true` does not force immediate API deletion.** It clarifies intent and warns callers earlier; maintainers should publish replacements and follow compatible versioning.

## 18. End-to-End Example: Producing an Explainable Finding

This example uses **two standalone Java files**. They intentionally invoke one deprecated Java SE API and one custom API marked for removal to contrast `javac` and `jdeprscan`. **This is not code to write in new production systems.**

### 18.1. `LegacyApi.java` — Project API Under Transition

```java
public final class LegacyApi {
    private LegacyApi() {}

    @Deprecated(since = "1.0", forRemoval = true)
    public static String oldNormalize(String input) {
        return input.strip();
    }

    public static String normalize(String input) {
        return input.strip();
    }
}
```

### 18.2. `MigrationProbe.java` — Legacy Caller Needing Remediation

```java
import java.util.Date;

public class MigrationProbe {
    public static void main(String[] args) {
        // Deprecated Java SE API, used solely to demonstrate a finding.
        int legacyYear = new Date(0L).getYear();

        // Application API marked for removal.
        String code = LegacyApi.oldNormalize("  ORD-001  ");

        System.out.println("old year field = " + legacyYear);
        System.out.println("code = " + code);
    }
}
```

`Date.getYear()` is a **deprecated Java SE API** with year-minus-1900 semantics using the local timezone. It is not the way to obtain calendar years in new code. `LegacyApi.oldNormalize()` is a **custom API** marked `forRemoval=true`.

### 18.3. Compiling and Reading Warnings

Place both files in a package-less demo directory and run:

```shell
javac --release 27 \
  -Xlint:deprecation,removal \
  -d out \
  LegacyApi.java MigrationProbe.java
```

On JDK 27, expect **warnings** for `Date.getYear()` and `LegacyApi.oldNormalize()`. Exact categories/wording depend on JDK output; typically:

```text
warning: [deprecation] getYear() in Date has been deprecated
warning: [removal] oldNormalize(String) in LegacyApi
         has been deprecated and marked for removal
```

This is **illustrative abbreviated output**, not an executed log or verified line count. Do not add `-Werror:removal` on the first pass when the goal is **collecting** warnings: that flag intentionally turns the second warning into a compile failure.

### 18.4. Scanning Bytecode After Compilation

```shell
jdeps -summary out
jdeps --jdk-internals out
jdeprscan --release 27 out
jdeprscan --release 27 --for-removal out
```

Proper interpretation:

- `jdeps -summary out` shows identifiable dependencies, typically including `java.base`.
- `jdeps --jdk-internals out` **need not report findings**, as the example uses public Java SE APIs rather than JDK internals.
- `jdeprscan --release 27 out` can find the call to **`Date.getYear()`**.
- `jdeprscan --release 27 --for-removal out` **is not** a way to list custom `forRemoval=true` APIs. It focuses only on Java SE APIs with that status.

If `jdeprscan` fails to resolve any dependency, investigate classpath errors rather than assuming the scan is complete.

### 18.5. Fixing Source with Current Public APIs

Refactor the code to:

```java
import java.time.Instant;
import java.time.ZoneId;

public class MigrationProbe {
    public static void main(String[] args) {
        // Choose timezone per application contract.
        int calendarYear = Instant.ofEpochMilli(0L)
                .atZone(ZoneId.systemDefault())
                .getYear();

        String code = LegacyApi.normalize("  ORD-001  ");

        System.out.println("calendar year = " + calendarYear);
        System.out.println("code = " + code);
    }
}
```

The replacement uses **`java.time`** and the still-supported custom `normalize` API. Note that `Date.getYear()` returns **year minus 1900**, whereas `ZonedDateTime.getYear()` returns the **full calendar year**; that is an **intentional semantic change**, not a value-preserving swap. During a real upgrade, verify the output data contract and timezone before switching.

Re-run:

```shell
javac --release 27 -Xlint:deprecation,removal -Werror:removal \
  -d out LegacyApi.java MigrationProbe.java

jdeprscan --release 27 out
```

Once no deprecated calls remain in the scanned class files, `jdeprscan` may print no corresponding findings. If `out` still contains **stale** class files from a prior build, results can be polluted; always use a clean, isolated output directory per build.

**Example limitation:** no JUnit or regression tests are included; the code illustrates only the detection mechanism. A real project must add tests ensuring the `java.time` migration matches timezone and business semantics.

## 19. Integrating Warnings into Gradle Without Manual Steps

In a Gradle project using Kotlin DSL, compiler tasks can enforce consistent warnings across developers and CI:

```kotlin
// Example inside build.gradle.kts.
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
    options.compilerArgs.addAll(
        listOf(
            "-Xlint:deprecation,removal,unchecked,rawtypes"
        )
    )
}
```

`JavaCompile` is the task type from the Gradle Java plugin. The Java toolchain selects the compiler JDK; `options.release` sets the release target. If a library still promises Java 21 support, **do not** set `release=27` simply because CI runs JDK 27; keep the appropriate lower target.

### 19.1. Once Clean of Warnings Marked for Removal

You can add:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add("-Werror:removal")
}
```

This is an **incremental snippet**, not a complete Gradle build file. Before enabling it, confirm Gradle, the Kotlin DSL plugin, Java toolchains, and annotation processors are compatible with JDK 27. `-Werror:removal` belongs to the JDK 27 compiler; if a build still uses an older JDK compiler lacking that flag syntax, adjust the strategy accordingly.

### 19.2. Warnings in `main` and `test`

`tasks.withType<JavaCompile>()` configures multiple source sets, including `main` and `test`. Test code may also invoke deprecated APIs or use unchecked casts. However, failing builds on tests using older third-party test frameworks can create a separate remediation backlog; plan dependency/test-library upgrades before enforcing strict checks everywhere.

Do not run `./gradlew clean build` merely to "scan" while overlooking that it may invoke processors, tests, or output-writing tasks per project setup. In practice, CI owners choose which tasks run and isolate artifacts; this article describes configuration only.

## 20. Configuring Maven Compiler Plugin for Migration

With Maven, configure the compiler for targeting Java 27:

```xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
            <configuration>
                <release>27</release>
                <compilerArgs>
                    <arg>-Xlint:deprecation,removal,unchecked,rawtypes</arg>
                </compilerArgs>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is a **`pom.xml` snippet**, not a complete Maven file and not a claim that plugin version 3.14.1 is the latest. Use a version validated by your organization against your toolchain and build setup, with proper dependency management.

Once for-removal APIs are resolved and you want regressions to fail the build:

```xml
<compilerArgs>
    <arg>-Xlint:deprecation,removal,unchecked,rawtypes</arg>
    <arg>-Werror:removal</arg>
</compilerArgs>
```

### 20.1. Do Not Copy `release=27` into a Library Supporting Older Java

Maven compiler can run under JDK 27 while still producing Java 21 artifacts via `<release>21</release>` when supported by the compiler. Test the artifact on a real JDK 21 to ensure runtime compatibility.

With modular code, reflection, or annotation processing, compiler/path configurations must match real source sets and module boundaries. `jdeps`/`jdeprscan` commands are **additional artifact-analysis steps** and do not run automatically just because Maven compiler enables `-Xlint`.

## 21. Triaging Findings by Owner and Priority

An upgrade report adds value only when turned into an **actionable backlog**, not left as a long log file.

Sample triage table:

| Artifact/class | Tool | Finding Type | Owner | Action |
| --- | --- | --- | --- | --- |
| `app.jar / LegacyCodec` | `jdeps --jdk-internals` | JDK internal dependency | Application team | Switch to public API or upgrade dependency |
| `app.jar / LegacyConsumer` | `jdeprscan` | Java SE deprecated method | Application team | Fix code and add regression test |
| `lib/payment-sdk.jar` | `jdeprscan --for-removal` | Java SE API for removal | Vendor/dependency team | Upgrade SDK, track removal timeline |
| `app.jar / FileExporter` | `javac -Xlint:unchecked` | Unchecked conversion | Application team | Use generics/type validation |
| `app.jar` | `jdeps --missing-deps` | Missing dependency | Build/release team | Fix packaging/resolution |
| `test plugin` | Runtime smoke test | Deep reflection blocked | Framework team | Upgrade framework or configure scoped package opens |

These are **hypothetical finding types**, not scan results from the current workspace. Also record source location, dependency version, JDK build, severity, remediation PR, and test status.

### 21.1. Suggested Priority Tiers

- **P0 – Cannot run/build or direct security risk:** removed class/method, critical missing dependency, module resolution failure, non-functional third-party driver.
- **P1 – Likely blocked in future releases or lacking a stable contract:** Java SE `forRemoval=true`, JDK internal APIs, illegal deep reflection, and temporary runtime flags.
- **P2 – Deprecated without clear removal schedule:** supported replacement exists; needs migration plan and regression tests.
- **P3 – Additional quality warnings:** `unchecked`/`rawtypes`/unjustified suppressions or non-standard code, handled by ownership and risk.

Severity is **not a rigid rule**. For example, a deprecated API causing a security flaw may be P0; an internal API used solely in a dev-only tool carries less risk than one on a critical production path.

### 21.2. Separating New Findings from Existing Backlog

In large codebases:

1. Save a **baseline report** with timestamp, JDK build, and artifact checksum.
2. Allow selected legacy findings with tracked issues/owners and deadlines to be resolved over time.
3. **Reject new findings** in policy-locked risk categories.
4. Burn down the baseline iteratively rather than fixing everything in a single commit.

Never manufacture a "clean baseline" by deleting resolution-error reports or stripping unclassified deprecation lines.

## 22. Strong Encapsulation and Reflection: Gaps Between Tools

The Java Platform Module System enforces boundaries via **module readability, `exports`, and `opens`**. Upgrade issues arise when frameworks or test libraries attempt reflective access to private fields or methods.

Runtime may report, for example:

```text
java.lang.reflect.InaccessibleObjectException:
Unable to make field ... accessible: module ... does not "opens ..."
```

`jdeps --jdk-internals` helps with static references, but **cannot guarantee** detecting reflection built dynamically from class/method name strings. `jdeprscan` does not check module openness either, and `javac` sees only compile-time access boundaries.

### 22.1. Distinguishing `exports` and `opens`

```java
module com.example.orders {
    exports com.example.orders.api;
    opens com.example.orders.model to com.example.serializer;
}
```

- `exports` permits access to **public types/members** from reading modules per Java rules.
- `opens` permits **deep reflection** into the package at runtime within the declared scope.
- They serve distinct purposes; `exports` alone does not satisfy deep-reflection needs.
- If `com.example.serializer` is unresolved or misnamed, inspect the actual module configuration.

Command-line `--add-opens` and `--add-exports` can assist during **diagnosis or transition** in legacy systems, but should not persist indefinitely merely "to keep it running." Prefer upgrading frameworks/drivers/serializers and using public APIs or proper JPMS declarations.

### 22.2. When an External Library Does Not Yet Support Java 27

If a library was built with an older bytecode version, it is **not automatically incompatible** with Java 27. However, it may contain reflection into JDK internals, use agents/native integration, or call removed APIs.

Therefore:

1. Read **release notes** and vendor-supported Java versions.
2. Scan the artifact with `jdeps`/`jdeprscan` alongside its dependencies.
3. Execute the library's **actual code paths** on JDK 27.
4. Upgrade to a supported release or plan a replacement.

Do not replace a library just because "it was built with Java 8"; base decisions on actual runtime behavior and vendor support.

## 23. Changes Outside the Scope of the Three Tools

When upgrading the JDK, also inspect:

| Change Type | Why the Three Tools Are Insufficient | How to Verify |
| --- | --- | --- |
| **TLS/certificates** | Truststores, providers, and ciphers may change | Integration tests with real connections; check TLS configs |
| **Serialization** | Binary compatibility does not prove data format and schema correctness | Read/write tests against legacy data |
| **Time zone / locale** | TZDB and formats can shift outside source code | Business tests with fixed clocks/timezones |
| **Reflection/plugin loading** | Class references via `String`, service configs | Runtime startup and plugin discovery tests |
| **Native/JNI/FFM** | Involves native binaries, ABI, native-access rights | Verify vendor support and run on target OS/arch |
| **Agents/profilers/instrumentation** | Runtime/class-loading effects not fully visible in app bytecode | Test with production agents and flags |
| **Performance/GC** | API-correct apps may still shift latency/throughput | Performance baseline + load tests |
| **Removed JVM launch flags** | Compilers/scanners do not run production launch commands | Validate actual launch flags with Java 27 |
| **Service configuration** | Runtime images may omit resources/providers | Smoke test the real deployable image |

Consult the **JDK 27 Migration Guide** for relevant release/flag changes while monitoring dependencies and differences across actual JDK distributions.

## 24. Recommended CI Pipeline for Java 27 Projects

An analysis pipeline should separate **source compilation** from **post-compile artifact scanning**:

```text
1. Resolve exact JDK 27 + dependency versions
                   |
2. Compile with --release target + -Xlint
                   |
3. Package deployable artifact / collect classpath
                   |
      +------------+----------------+
      |            |                |
      v            v                v
4a. jdeps      4b. jdeprscan    4c. dependency
   internals       deprecated       vendor audit
   missing deps    for-removal
      |            |                |
      +------------+----------------+
                   |
5. Normalize findings + evaluate CI gates
                   |
6. Unit/integration/smoke/security tests
                   |
7. Archive evidence and compare baseline
                   |
8. Release approval / canary / rollback plan
```

### 24.1. What to Archive

- JDK vendor, version, and build ID.
- Artifact name/version/hash, source commit, and build-tool versions.
- Dependency graph and classpath/module path used.
- Executed commands, stdout/stderr, and exit statuses from `javac`, `jdeps`, `jdeprscan`.
- Unresolved `cannot find class` or `missing-deps` errors.
- Categorized findings list with **owner, severity, and remediation plan**.
- Regression/integration test results and timestamp on JDK 27.

**Do not assume a zero exit code from a scan command means "no findings to fix."** Many scanners exit successfully while **printing findings**, rather than treating findings as tool execution failures. CI gates should inspect parsed reports and verify scan completeness, not rely solely on exit codes.

### 24.2. When to Use `-Werror` in CI?

Once a baseline is stable, you can block **new call sites** to for-removal APIs in source. Yet for precompiled dependencies, `-Werror` cannot replace `jdeprscan`. And for runtime behavior and reflection, neither replaces smoke/integration tests.

Never let a warning about "deprecated APIs in a vendor library" become an excuse to **disable compiler checks across your entire source**. Each finding category needs its own owner and resolution path.

## 25. Troubleshooting Tool Runs: Diagnostic Table

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| Shell reports `jdeps: command not found` | Minimal runtime in use; PATH lacks JDK `bin` | Check JDK installation and `JAVA_HOME` |
| `jdeprscan` rejects `--release 27` | Executable belongs to an older JDK or different tool version | `jdeprscan --version`, `jdeprscan --help` |
| `jdeps` reports missing dependency | Incomplete classpath/module path; artifact missing JAR | Resolve exact runtime dependency graph |
| `jdeprscan` reports `cannot find class` | Missing classes needed to resolve input | Add `--class-path`; do not ignore warning |
| `jdeps --jdk-internals` prints no findings | May have no static internal references, **or uses dynamic access** | Smoke tests, reflection/native review |
| `jdeprscan` misses custom library `@Deprecated` | Tool scans only deprecated **Java SE** APIs | Use `javac -Xlint:deprecation` and library inventory |
| `javac` fails with `--release 21` on JDK 27 | Code uses post-Java-21 APIs or syntax | Pick contract-aligned target; refactor source |
| `javac -Werror` fails many modules | Unresolved baseline warnings | Triage, staged gates, and clear owners |
| `UnsupportedClassVersionError` on old runtime | Class files compiled for newer JDK than runtime | Use matching `--release` and test old runtime |
| `InaccessibleObjectException` at runtime | Framework/reflection blocked by strong encapsulation | Upgrade library; configure scoped `opens` |
| `NoClassDefFoundError` despite clean `jdeps` | Dynamically loaded class; scan vs. runtime classpath mismatch | Compare runtime artifacts, service configs, loaders |
| Warning vanishes after `@SuppressWarnings` | Silenced warning without removing risk | Review each suppression and regression tests |
| JAR scan misrepresents Java 27 runtime | Wrong `--multi-release` view or stale artifact | Use fresh artifact and matching release view |
| Special executable/fat JAR | Nested archives may not be traversed like runtime classpath | Extract/prepare inputs safely per packaging; scan artifacts individually |

**Never abort all analysis on the first warning:** capture all readable findings while flagging the **completeness** of the scan. A report with resolution errors is **incomplete**, not "zero findings."

### 25.1. Do Not Mix Outputs from Different JDKs

If `java` runs from JDK 27 while `jdeps` from JDK 21 appears earlier in `PATH`, reports may reflect platform modules and capabilities mismatched with the target JDK. In CI, **strictly pin tool versions** via managed toolchains or container images.

### 25.2. Do Not Waste Time Fixing "False Positives" Before Reading Contracts

A deprecated API may still need temporary retention due to client compatibility requirements. Before changing it:

1. Read the Javadoc/`@Deprecated` note and suggested replacement.
2. Compare old and new semantics, including timezone, charset, concurrency, and exception behavior.
3. Inspect callers, serialized data, and public protocols.
4. Write regression tests for edge cases before swapping implementations.

Do not mechanically replace `Date.getYear()` with `LocalDate.now().getYear()` if code processes **historical timestamps**; convert the exact instant and timezone as shown in Section 18.

## 26. Phased Upgrade Workflow: From Baseline to Java 27 Rollout

A project with multiple services and libraries need not migrate everything at once:

### Phase A — Inventory and Scope

Identify:

- Source/target/runtime JDKs used locally, in CI, containers, and production.
- Critical library groups: frameworks, JDBC drivers, agents, serializers, security providers.
- Actually deployed artifacts, including plugins, shaded JARs, and dynamically loaded JARs.
- Flags/module overrides currently opening access.

### Phase B — Static Analysis and Build

1. Rebuild source with JDK 27, keeping `--release` aligned with runtime commitments.
2. Enable `-Xlint:deprecation,removal,unchecked,rawtypes`.
3. Scan JAR/class outputs with `jdeps --jdk-internals` and `--missing-deps`.
4. Scan Java SE deprecated usages with `jdeprscan --release 27`, then filter with `--for-removal`.
5. Audit non-JDK dependencies using release notes and appropriate advisory feeds.

### Phase C — Remediation

Prioritize **unblocking builds/runtimes**, then address for-removal APIs, internals, and unsupported libraries, and finally reduce remaining warnings. Back every change with regression tests. If temporary module workarounds are needed, log rationale, owner, and removal target.

### Phase D — Runtime Verification

- Unit and integration tests on Java 27.
- Startup/smoke tests inside the **exact deployable runtime image**.
- Verification of external services, DBs, TLS, reflection, and native agents.
- Performance, GC, memory, and latency comparisons against baseline.

### Phase E — Canary and Rollback

Roll out to a traffic slice, monitor SLOs/errors and JVM metrics, and ensure artifact/runtime rollback works without breaking data/serialization readability during transition.

Post-rollout, continue tracking deprecations across **subsequent dependency updates**. Completing one upgrade does not prevent future for-removal APIs from appearing.

## 27. Anti-Patterns When Using Migration Tools

| Bad Practice | Why It Is Wrong | Proper Practice |
| --- | --- | --- |
| Running `jdeps` directly on `.java` files | `jdeps` analyzes bytecode | Build classes/JARs first |
| Scanning only the app JAR and assuming the whole tree is clean | Library JARs may still use internals/deprecations | Scan key dependencies and transitive scopes |
| Using `jdeprscan` to find all third-party `@Deprecated` APIs | Covers Java SE API deprecations only | Compiler warnings and dedicated third-party checks |
| Running `--list` and thinking it lists app calls | `--list` does not scan artifacts | Scan JARs/directories separately |
| Ignoring `cannot find class` | Results may be incomplete | Fix classpath or flag analysis gap |
| Running `jdeps --ignore-missing-deps` and reporting "all clear" | Ignores missing dependencies | Run final scan with full dependencies |
| Using `-source 21 -target 21` to enforce Java 21 APIs | Fails to block newer compiler-JDK APIs | Use `--release 21` |
| Enabling `--enable-preview` to bypass upgrade errors | Preview lacks compatibility guarantees | Use stable features or separate preview policy |
| Adding `-Werror` across legacy code without a baseline | Pipelines fail en masse, hard to triage | Enable warnings first, phase in gates |
| Scattering `@SuppressWarnings("deprecation")` everywhere | Hides findings instead of replacing APIs | Suppress minimally with rationale and fix plan |
| Switching one internal API to another `jdk.internal.*` | Still implementation-dependent | Choose supported public APIs |
| Opening all modules with `--add-opens` and calling it done | Masks strong-encapsulation debt | Upgrade libraries and scope `opens` narrowly |
| Treating empty `jdeps` output as proof everything runs well | Misses dynamic loading and runtime behavior | Integration/smoke tests |
| Confusing `deprecated` with `removed` | Deprecated does not mean deleted | Check Javadoc, removal notes, and actual compiler/runtime errors |
| Scanning multi-release JARs with the wrong view | Misses JDK 27 bytecode | `--multi-release 27` |
| Comparing reports across JDKs without logging tool version | Findings shift with tool knowledge base | Pin/log JDK build and options |
| Using raw warning count as the sole KPI | Risk varies widely per finding | Classify by risk, owner, and SLO/impact |
| Skipping semantic tests after API replacement | Replacements may differ behaviorally | Regression tests on edge cases |
| Scanning without running the real runtime image | Runtime configs/agents may differ from CI | Smoke test the deployable image |
| Keeping indefinite workarounds with no owner | Accumulates security and ops debt | Tracked issue, deadline, removal plan |

## 28. Review Checklist Before Declaring Java 27 Compatibility

1. **Are `java`, `javac`, `jdeps`, and `jdeprscan` all from the right JDK 27?** Have build/version details been recorded?
2. **Are scanned artifacts the exact deployable ones?** Do they include the app JAR, dependencies, modules, and plugins?
3. **Did `jdeps --jdk-internals` reveal unsupported internals?** Are owners and replacements assigned?
4. **Did `jdeps --missing-deps` report unresolved findings?** Were classpath and module path verified?
5. **For multi-release JARs, was `--multi-release 27` applied appropriately?**
6. **Was `jdeps --api-only` used only for public API inspection, not as a substitute for full analysis?**
7. **Was `jdeprscan --release 27` run on compiled artifacts?** Not confused with compile warnings?
8. **Was `jdeprscan --for-removal` run separately to prioritize remediation?**
9. **Were scanner `cannot find class` errors resolved?** Does the report note scan completeness?
10. **Is the team mindful that `jdeprscan` does not flag third-party deprecated APIs?**
11. **Does the compiler enable `-Xlint:deprecation,removal,unchecked,rawtypes` on appropriate source sets?**
12. **For sources targeting Java 21 or lower, is `--release` set per contract?**
13. **Are `-Werror` or `-Werror:removal` enabled in the appropriate rollout phase?**
14. **Do all `@SuppressWarnings` annotations have narrow scope, rationale, and owners?**
15. **Have release notes for frameworks, drivers, instrumentation agents, and native dependencies been reviewed?**
16. **Are there tests for reflection/`ServiceLoader`, JNI/native paths, and module boundaries?**
17. **Have `--add-opens`/`--add-exports` workarounds been eliminated or bounded with deadlines?**
18. **Have the Migration Guide and actual startup JVM flags been verified?**
19. **Do API replacements have data and semantic regression tests?**
20. **Do tests run on a production-like runtime image/container?**
21. **Are load/performance/security tests in place for critical workloads?**
22. **Does every finding record artifact, location, severity, owner, status, and remediation evidence?**
23. **Are baseline warnings, command lines, JDK builds, and artifact hashes archived?**
24. **Is there a canary/rollback plan for the upgrade?**
25. **Is there a process preventing new findings once a clean baseline is achieved?**

## 29. Summary

When upgrading to Java 27, **`jdeps`, `jdeprscan`, and `javac -Xlint` answer three distinct questions**:

- `jdeps` reveals bytecode **dependency edges**, JDK internal usage, missing classes, and required modules. It cannot guarantee catching all dynamic access.
- `jdeprscan` locates usages of **deprecated Java SE APIs**, with `--for-removal` prioritizing deletion-risk APIs. It does not scan third-party deprecations or detect every removed API on its own.
- `javac` validates **source code**, surfacing API lifecycle, type, and compilation warnings. Use `--release` to protect target contracts, and `-Werror`/`-Werror:removal` once a clean baseline exists.

**The proper workflow** does not stop when scanners print no warnings: complete the classpath/module path, assign ownership, fix code or swap dependencies, recompile, re-scan, and run tests on the real runtime image. The goal is **evidenced compatibility**, not a "0 warnings" report produced by ignoring errors or suppressing every warning.

## References

- [Java SE 27 — The jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — class/module/JAR analysis modes, `--jdk-internals`, `--missing-deps`, `--api-only`, `--multi-release`.
- [Java SE 27 — The jdeprscan Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html) — scanning deprecated Java SE APIs, `--class-path`, `--for-removal`, `--list`.
- [Java SE 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release`, `-Xlint`, `-Werror`, handling compile warnings.
- [Java SE 27 — Oracle JDK Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html) — upgrade guidance and runtime-affecting changes.
- [Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — Java launcher, runtime flags, and checking the Java execution environment.
- [Java SE 27 — Deprecated API List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html) — verifying deprecation status across Java SE/JDK APIs.
- [Java SE 27 — java.lang.Deprecated](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Deprecated.html) — `since` and `forRemoval` semantics.
- [Java SE 27 — java.lang.SuppressWarnings](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/SuppressWarnings.html) — limits and scope of compiler warning suppression.
- [dev.java — jdeprscan](https://dev.java/learn/jvm/tools/core/jdeprscan/) — scope and interpretation of the deprecated API scanner.
- [OpenJDK — JEP 261: Module System](https://openjdk.org/jeps/261) — foundation of the Java Platform Module System, readability, `exports`/`opens`.
