# Dependency analysis with `jdeps` and controlling split packages in Java 27

When an application consists of multiple JARs, successful compilation does not guarantee it will start properly on the **module path**. A library may reference an undeclared module, pull in JDK internal APIs, lack a dependency at deployment time, or share the exact same package with another library. These errors stem from **packaging architecture**, not merely individual class contents.

In **Java SE 27**, two topics should be examined together:

- `jdeps` (*Java class dependency analyzer*) is a JDK tool for **static dependency analysis** across compiled classes, class directories, JARs, and named modules.
- A **split package** occurs when a Java package with the same name appears in multiple packaging units/modules. On the module path, overlapping packages can cause **module resolution, compilation, or module layer initialization to fail**.

This lesson belongs to the **Modules and Library Packaging** chapter. The goal is to know how to analyze dependencies with JDK 27 tools, read the nature of conflicts, and apply durable fixes. Unsupported internal APIs are not used as new design recommendations.

## 1. Distinguishing package, JAR, and module

Related concepts that are not synonymous:

| Concept | Role | Example |
| --- | --- | --- |
| Java package | Namespace of classes/interfaces | `com.acme.orders.api` |
| JAR | Artifact storing classes and resources | `orders.jar` |
| Named module | JPMS unit with a name, dependencies, and export/open policy | `com.acme.orders` |
| Modular JAR | JAR containing an appropriate `module-info.class` | `orders.jar` packaging a real module |
| Automatic module | Regular JAR placed on the module path, whose module name is derived or read from the manifest | A dependency without a descriptor |
| Unnamed module | Code loaded from the classpath for compatibility | An unmodularized application |

Example `module-info.java` of a named module:

```java
module com.acme.orders {
    requires java.sql;
    exports com.acme.orders.api;
}
```

Key points to understand:

1. `requires java.sql` lets the current module **read** module `java.sql`.
2. `exports com.acme.orders.api` lets other modules access eligible public types in the API package.
3. A class declared `public` in an **unexported** package is still not automatically accessible from other modules.
4. `java.base` is implicitly read by every module.
5. `com.acme.orders` and `com.acme.orders.internal` are **two independent packages**. Sharing a prefix does not make them the same package.

*Module readability* and *package accessibility* must be kept distinct. One module can read another module, yet only directly use packages that the other module appropriately exports to it.

## 2. How do classpath and module path affect conflicts?

JDK 27 continues to support both classpath and module path:

| Characteristic | Classpath (`--class-path`) | Module path (`--module-path`) |
| --- | --- | --- |
| JAR without `module-info.class` | Resides in the unnamed module | Can become an automatic module |
| Descriptor-based package access control | Does not operate like a named module | Enforces `requires`, `exports`, `opens` rules |
| Two JARs containing classes in the same package | Can coexist, though prone to shadowing/version conflicts | Can break JPMS consistency |
| Class lookup/resolution order | Depends on class loader/classpath mechanism | Driven by module graph and class loaders |
| Module configuration validation | No descriptor for classpath code | Can use `--validate-modules` and module resolution |

Do not claim that "whenever two JARs share a package, the JVM immediately throws an error." The outcome depends on **which modules they belong to, which modules are resolved, read/export relationships, and how modules are mapped to class loaders**.

Nevertheless, when designing named modules on the module path, the safe rule is that **every package must have a clear single owner**, rather than scattering classes of the same package across multiple modules.

## 3. What can `jdeps` analyze, and what are its limits?

`jdeps` relies on static information in class files. It is useful for:

- Seeing which classes/packages depend on which other classes/packages.
- Identifying used JDK modules such as `java.sql` or `java.xml`.
- Analyzing dependency paths at class, package, archive, and module levels.
- Detecting references to **JDK internal APIs** with `--jdk-internals`.
- Finding **missing dependencies** with `--missing-deps`.
- Evaluating the module graph and descriptors with `--check`.
- Generating module lists to assist packaging/runtime images with `--print-module-deps`.
- Exporting dependency graphs in DOT format.

However, `jdeps` **does not execute code** and cannot reliably auto-detect dynamic dependencies such as:

- `Class.forName(...)` when class names come from configuration files.
- Reflection, dependency injection, runtime proxies, or dynamically generated bytecode.
- Service providers discovered only at runtime if not represented via statically analyzable references/descriptors.
- Non-class resources, configuration files, and external plugin loading rules.

**No edge in `jdeps` output does not mean no runtime dependency exists.** Nor does it mean JARs have no split packages. Checking for overlapping packages requires inventorying JAR contents and validating the module graph.

## 4. Essential `jdeps` options in Java 27

| Option or example | Meaning | When to use |
| --- | --- | --- |
| `jdeps -s app.jar` | Dependency summary | Quick overview |
| `jdeps --verbose:package app.jar` | Package-level dependencies | Inspect coupling between packages |
| `jdeps --verbose:class app.jar` | Class-level dependencies | Pinpoint the class causing a dependency |
| `jdeps --api-only app.jar` | Dependencies in relevant public/protected APIs | Review library APIs |
| `jdeps --class-path lib/dependency.jar app.jar` | Supplement classpath for resolution | Analyze unmodularized JARs |
| `jdeps --module-path dist --module com.acme.app` | Analyze a named module | Evaluate JPMS setup |
| `jdeps --list-deps app.jar` | List module dependencies and referenced JDK internal packages | Module inventory |
| `jdeps --list-reduced-deps app.jar` | Omit implied read edges | Simplify graph view |
| `jdeps --print-module-deps app.jar` | Print comma-separated module list | Reference input for `jlink` |
| `jdeps --module-path dist --check com.acme.app` | Review descriptor and module graph | Evaluate `requires`/`exports` |
| `jdeps --jdk-internals app.jar` | Find JDK internal APIs | Assess JDK upgrade readiness |
| `jdeps --missing-deps app.jar` | Find unresolved dependencies | Check analysis inputs |
| `jdeps --multi-release 27 library.jar` | Select classes matching Java 27 in a multi-release JAR | Libraries supporting multiple releases |
| `jdeps --dot-output graphs app.jar` | Output `.dot` graph files | Visualization |
| `jdeps --generate-module-info generated library.jar` | Generate suggested `module-info.java` | Plan modularization |

Some options **cannot be combined** per tool documentation. For example, `--generate-module-info` cannot be used together with `--class-path` or `--dot-output`. Run `jdeps --help` to check before combining multiple flags.

`--ignore-missing-deps` only ignores unfound dependencies during certain analyses. **It does not supply missing dependencies and does not prove the application is packaged properly.**

## 5. Reproducible example: two valid named modules

Build two modules:

- `com.example.greetings` provides class `Greeter`.
- `com.example.app` uses `Greeter` from the exported package.

Layout:

```text
example/
└── src/
    ├── com.example.greetings/
    │   ├── module-info.java
    │   └── com/example/greetings/api/Greeter.java
    └── com.example.app/
        ├── module-info.java
        └── com/example/app/Main.java
```

File `src/com.example.greetings/module-info.java`:

```java
module com.example.greetings {
    exports com.example.greetings.api;
}
```

File `src/com.example.greetings/com/example/greetings/api/Greeter.java`:

```java
package com.example.greetings.api;

public final class Greeter {
    private Greeter() {}

    public static String greet(String name) {
        return "Xin chào, " + name + "!";
    }
}
```

File `src/com.example.app/module-info.java`:

```java
module com.example.app {
    requires com.example.greetings;
}
```

File `src/com.example.app/com/example/app/Main.java`:

```java
package com.example.app;

import com.example.greetings.api.Greeter;

public final class Main {
    public static void main(String[] args) {
        System.out.println(Greeter.greet("Java 27"));
    }
}
```

### 5.1. Compiling and packaging with JDK 27 commands

From the `example` directory, **PowerShell** commands:

```powershell
javac --module-source-path src -d out --module com.example.greetings,com.example.app

New-Item -ItemType Directory -Force dist | Out-Null

jar --create --file dist/com.example.greetings.jar -C out/com.example.greetings .
jar --create --file dist/com.example.app.jar -C out/com.example.app .

java --module-path dist --module com.example.app/com.example.app.Main
```

Output:

```text
Xin chào, Java 27!
```

`--module-source-path src` tells `javac` the root directory holding module sources. `-d out` organizes output by module. `jar` includes `module-info.class` in each JAR to create **modular JARs**. `java --module-path dist` resolves `com.example.app`'s dependencies from the two artifacts.

You could run the application as **exploded modules** from `out` instead of building JARs, though using JARs here matches library release workflows more closely.

### 5.2. Inspecting each JAR's descriptor

```powershell
jar --describe-module --file dist/com.example.greetings.jar
jar --describe-module --file dist/com.example.app.jar
```

Expected meaning:

- `com.example.greetings` exports `com.example.greetings.api`.
- `com.example.app` requires `com.example.greetings`.
- `java.base` is implicitly read.

Do not infer a module name solely from the JAR filename. For automatic modules, the name may come from `Automatic-Module-Name` in the manifest or be derived from the filename by the tool.

## 6. Analyzing the two modules with `jdeps`

The following commands use the same two JARs packaged in `dist`:

```powershell
jdeps --module-path dist --module com.example.app
jdeps --module-path dist --module com.example.app --list-deps
jdeps --module-path dist --module com.example.app --print-module-deps
jdeps --module-path dist --check com.example.app
```

Each command answers a different question:

1. `--module-path` lets the tool locate modules and their dependencies.
2. `--module com.example.app` selects the module to analyze.
3. `--list-deps` displays the list of analyzed module dependencies.
4. `--print-module-deps` outputs a compact comma-separated list of modules; it is not a list of overlapping packages.
5. `--check` analyzes the descriptor, the dependency graph after reducing implied read edges, and can report **unused qualified exports**.

To see concrete reference edges, switch to:

```powershell
jdeps --module-path dist --verbose:package --module com.example.app
jdeps --module-path dist --verbose:class --module com.example.app
```

The key relationship to look for is class `com.example.app.Main` using `com.example.greetings.api.Greeter`. Exact output formatting depends on `jdeps` flags; do not treat an abbreviated output snippet in documentation as fixed across every environment.

### 6.1. API dependencies differ from implementation dependencies

```powershell
jdeps --api-only --verbose:package dist/com.example.greetings.jar
```

`--api-only` focuses on dependencies appearing in eligible public or protected API signatures (parameters, return types, fields, checked exceptions), rather than all implementation code.

This view helps when deciding on `requires transitive`: if library A's public API uses types from module B, modules reading A may also need to read B. **Do not turn every `requires` into `requires transitive`**; use it only when appropriate for API responsibility and module graph design.

## 7. Analyzing unmodularized JARs and missing dependencies

An ordinary JAR can be inspected alongside its known dependencies:

```powershell
jdeps --class-path "lib/support.jar" "dist/legacy-library.jar"
jdeps --class-path "lib/support.jar" --verbose:class "dist/legacy-library.jar"
jdeps --class-path "lib/support.jar" --missing-deps "dist/legacy-library.jar"
```

These filenames are **illustrative of another library**, not files created in section 5's exercise. Substitute your project's actual artifacts.

If `jdeps` reports `not found` or missing dependencies, check first:

- Do the analysis inputs include all necessary JARs?
- Were paths placed in `--class-path` or `--module-path` appropriately?
- Are there multiple versions with the same name or incompatible artifacts?
- Is the dependency loaded at runtime in a way `jdeps` cannot observe?

Distinguish **missing during analysis** from **missing in actual deployment**. Both are worth checking, yet they do not mean the same thing.

### 7.1. Finding JDK internal APIs

```powershell
jdeps --jdk-internals dist/legacy-library.jar
```

The tool can pinpoint classes depending on JDK internal APIs. New library designs should prefer **publicly supported Java SE APIs** rather than relying on internal types that may change or have restricted access.

If detected:

1. Identify the library class causing the dependency.
2. Find a public Java SE API replacement.
3. Update the source code or upgrade the dependency version.
4. Test and re-run `jdeps`.

`--add-exports` or `--add-opens` may serve specific intentional compatibility cases, but should not be treated as a standard fix for new libraries depending on JDK internals.

### 7.2. Multi-release JARs

A multi-release JAR can carry different class versions under `META-INF/versions/<version>`. An analysis looking only at the root may miss dependencies in classes that JDK 27 will select:

```powershell
jdeps --multi-release base dist/example-mr.jar
jdeps --multi-release 27 dist/example-mr.jar
```

These two commands are examples for an **existing multi-release JAR** named `example-mr.jar`, not the JAR built in section 5. When distributing a library for multiple Java versions, analyze against each supported runtime; do not treat Java 27 results as a guarantee that the library runs properly on older JDKs.

## 8. Split packages: a package name split across multiple JARs/modules

A **split package** occurs when two or more artifacts contain classes belonging to the **exact same Java package**.

Example:

```text
alpha.jar
└── com/acme/shared/Alpha.class

beta.jar
└── com/acme/shared/Beta.class
```

Suppose both classes have the same declaration:

```java
package com.acme.shared;
```

Even though the class names `Alpha` and `Beta` are **different**, both JARs contribute to package `com.acme.shared`. Class names do not need to collide for a split package to exist.

Conversely:

```text
com/acme/shared/Alpha.class
com/acme/shared/internal/Beta.class
```

do not belong to the same package: `com.acme.shared` and `com.acme.shared.internal` are two separate packages. Java does not consider one package a member of a parent package just because they share a prefix.

### 8.1. Two kinds of conflicts to distinguish

**Module resolution conflict:** JPMS rejects configurations where a module **reads two modules that both export the same package** to it. A module that itself contains package `p` while reading another module exporting `p` to it can also violate resolution rules.

**Module layer creation conflict:** even without the export condition above, **multiple modules with overlapping packages mapped to the same class loader** can cause layer creation to fail.

Consequently, errors may be reported at different stages:

- `javac` reports that a package is read from multiple modules.
- Module resolution throws `java.lang.module.ResolutionException`.
- Module layer creation throws `java.lang.LayerInstantiationException`, typically naming the package and both modules.

Do not state an absolute rule that "every split package in every circumstance throws the exact same exception." Readability edges, exported packages, loaders, which modules are actually resolved, and launch mode all matter.

### 8.2. Illustrating an invalid module graph

Suppose there are two independent modular JARs:

```text
com.acme.alpha.jar
    module com.acme.alpha
    exports com.acme.shared
    contains com.acme.shared.Alpha

com.acme.beta.jar
    module com.acme.beta
    exports com.acme.shared
    contains com.acme.shared.Beta
```

The application module declares:

```java
module com.acme.app {
    requires com.acme.alpha;
    requires com.acme.beta;
}
```

Diagram:

```text
                         ┌─ com.acme.alpha ─ exports com.acme.shared
com.acme.app ─ requires ─┤
                         └─ com.acme.beta  ─ exports com.acme.shared
                                                    ↑
                                  same package name as alpha
```

The application needs to read two modules both exporting `com.acme.shared`, making the graph invalid. **Renaming class `Alpha` to `FirstAlpha` does not fix the problem**, because the package is still split across two modules.

This illustrates an invalid configuration, not instructions to assemble those two modules into a runnable application.

## 9. Why `jdeps` alone cannot control all split packages

`jdeps` primarily answers **"which class/module references which class/module?"** However, detecting split packages requires asking **"which artifacts own this package?"**

These are two different questions:

- If a JAR contains package `com.acme.shared` yet no application class references it yet, `jdeps` may show no edge from the application to that package.
- If the module graph already fails to resolve due to a split package, `jdeps` may fail before producing a detailed dependency report.
- `--print-module-deps` outputs a module list, not a duplicate-package table.
- `--check` evaluates module descriptors/graphs, but does not replace scanning **all artifacts** in the dependency set.

Therefore, three complementary layers of verification are needed:

1. **Artifact/package inventory:** inspect the exact classes inside every JAR.
2. **Dependency analysis:** `jdeps` helps explain why modules/libraries are used.
3. **Validation on the real module path:** confirm the module graph can be resolved and instantiated.

## 10. Inventorying split packages by artifact

### 10.1. Identifying module names

For two JARs showing signs of package overlap:

```powershell
jar --describe-module --file lib/alpha.jar
jar --describe-module --file lib/beta.jar
```

Check carefully:

- Is this an **explicit modular JAR** or a JAR treated as an **automatic module**?
- What is the actual module name?
- Which packages are exported/opened?
- Which modules need to read these JARs?

The module name comes from the descriptor or automatic-module mechanism, **not merely the JAR filename**.

### 10.2. Listing classes to find actual packages

```powershell
jar --list --file lib/alpha.jar
jar --list --file lib/beta.jar
```

Example entries:

```text
com/acme/shared/Alpha.class
com/acme/shared/Beta.class
```

The package path in both is `com/acme/shared`. When inventorying multiple JARs, you can build a table:

| Package | Artifacts containing classes | Action needed? |
| --- | --- | --- |
| `com.acme.shared` | `alpha.jar`, `beta.jar` | Yes, same package in two places |
| `com.acme.alpha.api` | `alpha.jar` | No sign of split in this table |
| `com.acme.beta.api` | `beta.jar` | No sign of split in this table |

Automated scanning should inspect **`.class` entries**, converting directory paths into package names. Several exceptions must be handled properly:

- `module-info.class` at the JAR root is not a type belonging to an application package.
- `META-INF/versions/<n>` directories in multi-release JARs must be interpreted by the package **following the version prefix**.
- Non-class resources do not automatically define a Java package.
- Classes in the unnamed/default package must be reviewed separately; distributed libraries should declare named packages explicitly.
- Finding the exact same fully qualified class name in two JARs is also a **duplicate class**, not only a split package.

Do not detect split packages by prefix-matching strings like `com.acme`: that falsely flags distinct packages sharing the same domain prefix.

### 10.3. Using the Java launcher to validate the module path

Once the target runtime artifacts are gathered:

```powershell
java --module-path lib --validate-modules
```

`--validate-modules` helps detect conflicts and errors across observable modules on the module path. This is a useful verification step in build/release workflows.

Next, test the **actual root module** the application will launch:

```powershell
java --module-path lib --dry-run --module com.acme.app/com.acme.app.Main
```

`--dry-run` checks the launch configuration without executing `main`. This command is illustrative: substitute real module and class names and ensure they exist on the module path.

Do not use these two commands to assert "every runtime configuration is safe" if the application creates **custom plugin/module layers**, uses custom class loaders, or loads runtime dependencies absent during analysis.

### 10.4. Returning to `jdeps` to trace dependency causes

```powershell
jdeps --module-path lib --module com.acme.app --verbose:class
jdeps --module-path lib --check com.example.app
```

When analysis succeeds, dependency edges and module descriptors reveal **why these libraries ended up in the same module graph**.

If modules fail to resolve and `jdeps` errors out, read the **first error** and combine it with JAR inventory results. Do not pass `--ignore-missing-deps` or omit a JAR from the module path just to make `jdeps` "pass" if that configuration differs from production deployment.

## 11. Sustainable ways to fix split packages

### 11.1. Establish one owner per package

The preferred approach is ensuring every Java package has **one clear owning module** in the application configuration:

Before:

```text
com.acme.alpha  -> com.acme.shared.Alpha
com.acme.beta   -> com.acme.shared.Beta
```

After:

```text
com.acme.alpha  -> com.acme.alpha.api.Alpha
com.acme.beta   -> com.acme.beta.api.Beta
```

Or move **genuinely shared** types into one module:

```text
com.acme.common   exports com.acme.common.api
com.acme.alpha    requires com.acme.common
com.acme.beta     requires com.acme.common
```

Then only `com.acme.common` contains the bytecode for the shared package. Both modules consume it as a dependency rather than **repackaging duplicate copies of the classes**.

A package rename requires updating:

- `package` declarations, imports, and `exports`/`opens` directives.
- APIs whose signatures reference the old class/package names.
- Reflection configurations, service descriptors, serialization, manifests, and resources.
- Library consumer code, tests, and artifact versions.

Renaming a public package is a **compatibility-breaking change** requiring a migration plan, not merely moving file paths.

### 11.2. Removing duplicate artifacts from dependencies or "fat JARs"

Sometimes one library **already embeds bytecode from another library**, yet the project also pulls in the original JAR:

```text
vendor-bundle.jar  -> com/vendor/api/Client.class
vendor-api.jar     -> com/vendor/api/Client.class
```

How to handle:

1. Determine which artifact should be the authoritative source of those classes.
2. Inspect the dependency graph in the build tool to see which dependency brings in the extra copy.
3. Exclude the duplicate or pick the right artifact variant (bundle **or** standalone libraries, depending on distribution).
4. Repackage and re-scan the final JARs; do not only adjust source dependencies.
5. Test on the actual module path to ensure all required classes are still present.

Excluding a dependency without verifying JAR contents can drop classes needed at runtime. The goal is **one authoritative bytecode source**, not arbitrary exclusions.

### 11.3. Shading/relocation when you do not control the source

Some packaging tools support renaming packages inside a JAR (relocation). This is a conditional option that requires evaluating:

- Class names in reflection and configuration.
- `META-INF/services/...` files, service provider lookups, and annotation metadata.
- Resource paths, serialization, JAR signatures, and licenses.
- Impact on public APIs and consuming applications.

Relocation must be applied deliberately to the **output artifact**, with testing and re-inventorying. Do not treat it as a zero-cost transformation.

### 11.4. Do not use runtime flags to replace design

`--patch-module` can be used in specialized testing, debugging, or compatibility scenarios to add/replace classes inside a module. However, it should not be used as the default architectural fix for two libraries owning the same package.

`--add-exports` and `--add-opens` solve **access permissions**, not package ownership. They do not replace eliminating split packages.

Moving all JARs back to the classpath may avoid certain JPMS checks, yet **does not eliminate duplicate classes or shadowing**. That is a deployment model choice, not a root-cause fix.

## 12. Automatic modules and stable module names

A JAR without a descriptor on the module path can be treated as an **automatic module**. This is a supported transition mechanism in Java 27, not a removed feature.

Keep these points in mind:

- The module name may come from `Automatic-Module-Name` in the manifest or be derived from the JAR filename.
- Automatic modules export their packages per JPMS rules.
- Automatic modules have broader readability policies than explicit modules to help bridge dependencies during migration.
- Two automatic/named modules carrying the same package can conflict during resolution/instantiation.

Therefore, before moving libraries from classpath to module path, **inventory module names, packages, and dependencies across the entire JAR set**. Avoid letting an automatic module change its name just because a JAR file was updated, breaking existing `requires` declarations in the application.

When you maintain a library, a carefully designed explicit module descriptor makes API boundaries and dependencies clearly verifiable.

## 13. Reviewing module descriptors with `jdeps --check`

The command:

```powershell
jdeps --module-path dist --check com.example.app
```

per JDK 27 documentation prints the descriptor, analyzed dependencies, the graph after reducing implied read edges, and reports **unused qualified exports**. It is well suited for reviewing module graphs, though it does not guarantee finding every runtime issue or split packages in JARs excluded from analysis.

### 13.1. Distinguishing `requires`, `requires transitive`, and `requires static`

```java
module com.acme.report {
    requires java.sql;
    requires transitive com.acme.api;
    requires static com.acme.compiletools;
}
```

- `requires M`: the current module reads `M`.
- `requires transitive M`: modules reading the current module also read `M` via implied readability; appropriate when the current module's API exposes types from `M`.
- `requires static M`: dependency required at compile time but allowed to be absent at runtime per module contract; do not use casually to omit genuinely mandatory dependencies.

`--list-reduced-deps` omits read edges implied by `requires transitive`. **Do not** interpret an omitted edge in that report as meaning "that module can be deleted from runtime without impact."

`opens`, `uses`, `provides`, and reflection/service-loading dependencies must also be reviewed; they cannot be replaced by a list of static bytecode references.

## 14. Distinguishing tools for detecting packaging issues

| Issue | Right tool/perspective | What not to infer |
| --- | --- | --- |
| Two JARs share a package | `jar --list` on **all** involved artifacts; compare package names | Looking only at `jdeps` module lists is enough |
| Two JARs contain the same class name | Compare `.class` paths across JARs | Different class names mean no split package |
| Duplicate entries **within a single JAR** | `jar --validate --file file.jar` | `jar --validate` finds split packages across all JARs |
| Two modules export the same package to a reader | Module resolution, compiler, `java --validate-modules` | Renaming one class eliminates the conflict |
| Module layer has overlapping packages in same loader | Execution/layer validation, reading `LayerInstantiationException` | All layer errors look like compile-time errors |
| Missing class dependency | `jdeps --missing-deps` and path inspection | Automatically a runtime bug even if analysis inputs were incomplete |
| Using JDK internal API | `jdeps --jdk-internals` | `--add-exports` fixes the architecture permanently |
| Dynamic dependencies via reflection/SPI | Framework configs, module descriptors, integration tests | Absent from `jdeps` means nonexistent |
| Colliding module names | `jar --describe-module` and validate module path | Filename alone reveals the module name |

`jar --validate` checks **per-JAR integrity**, including duplicate entry paths and certain multi-release JAR rules. It is not a tool for comparing package names across all JARs in a system.

## 15. Controlling split packages in CI

A build pipeline can verify in the following order:

1. **Lock down the final artifact set** to analyze: the exact JARs used in deployment, not just source outputs.
2. **Pin JDK and tool versions**: record `java --version` and `jdeps --version` for reproducible results.
3. **Read module names/descriptors**: `jar --describe-module`, detecting named/automatic modules and name collisions.
4. **Scan package ownership**: list classes in every JAR, handle multi-release paths properly, aggregate `package -> artifacts`.
5. **Block risky overlaps**: identical packages across multiple named/automatic modules intended to run together must be resolved before release.
6. **Run `jdeps` analysis**: `--list-deps`, `--verbose:class` when needed, `--missing-deps`, `--jdk-internals`.
7. **Validate module graph**: `java --validate-modules` and `--dry-run --module` with real root modules.
8. **Run integration tests**: especially paths exercising reflection, service loading, serialization, and plugin frameworks.
9. **Compare results after each dependency change**: a new JAR version can add packages, change module names, or alter API dependencies.
10. **Record architectural decisions**: if accepting a classpath/relocation exception, document rationale, scope, and control plan.

Suggested enforcement levels:

- **Fail build** when modules meant to run together fail to resolve/start, have dangerous duplicate classes, or have confirmed split packages across named-module boundaries.
- **Require review** when new JDK internal dependencies, new automatic modules, or library package/API changes appear.
- **Informational** when valid module dependencies change without conflicts; assess impact if needed.

Do not fail builds merely because two packages share the prefix `com.acme`; compare **exact package names**.

## 16. Checklist for fixing "Package ... in both module ..."

When encountering an error similar to:

```text
Package com.acme.shared in both module com.acme.alpha
and module com.acme.beta
```

proceed step by step:

1. **Capture the full error**: `java`/`javac` command, module path, root module, package name, and both named modules.
2. **Locate actual artifacts**: confirm which JARs define the two modules with `jar --describe-module`.
3. **Inspect classes in the package**: run `jar --list` on both JARs; avoid confusing "duplicate class" with "duplicate package".
4. **Read the dependency graph**: find why both artifacts were pulled into the application, including transitively.
5. **Fix ownership cleanly**: remove duplicates, separate packages per module, extract a shared module, or apply tested relocation.
6. **Rebuild final artifacts**: ensure module descriptors, service/resource metadata, and consumer APIs are updated.
7. **Verify**: re-scan packages, run `java --validate-modules`, `jdeps`, and integration tests.
8. **Prevent recurrence**: add package-ownership checks in CI and standardize packaging policies.

Most importantly, **establish which module owns each package**. A single run stopping errors after a temporary module/classpath tweak does not prove the architecture is fixed.

## 17. Checklist when designing a Java 27 library

Before releasing or placing a JAR onto the module path, ask:

- Does the JAR contain `module-info.class`; what is the actual module name?
- Which packages does the JAR define, and does any other artifact define the **exact same package name**?
- Which modules need `requires`; which cases genuinely require `requires transitive`?
- Does the API expose types from dependencies; what does `jdeps --api-only` reveal?
- Are there `opens`/`uses`/`provides` or runtime reflection paths that static `jdeps` cannot fully see?
- Are there missing dependencies or JDK internal APIs?
- Is the artifact a multi-release JAR, and do results differ across supported runtimes?
- Do `java --validate-modules` and the application with its real root module start cleanly?
- Would renaming packages break consumer compatibility, serialization, or service metadata?
- Does CI check for split packages across **final artifacts**, not just individual JARs in isolation?

**Remember:** `jdeps` shows **what compiled code depends on**; JAR inventory shows **which artifact owns which package**; JPMS validation shows **whether the module graph is valid to use**. Coordinate all three perspectives when packaging modern libraries.

## 18. Official Java SE 27 references

- [The `jdeps` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): analysis modes and limitations of `--check`, `--list-deps`, `--print-module-deps`, `--jdk-internals`, `--missing-deps`, `--generate-module-info`.
- [The `java` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--module-path`, `--module`, `--validate-modules`, `--dry-run`.
- [The `javac` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--module-source-path`, `--module`, and multi-module compilation.
- [The `jar` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html): modular JARs, `--describe-module`, `--list`, `--validate`, and multi-release JARs.
- [Java Language Specification 27 — Chapter 7: Packages and Modules](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html): `requires`/`exports` rules, packages, and modules.
- [`java.lang.module` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/package-summary.html): resolution/readability and module graph validity conditions.
- [`java.lang.module.Configuration` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/Configuration.html): resolution failure reasons, including exported package conflicts.
- [`java.lang.ModuleLayer` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ModuleLayer.html): issues when modules with overlapping packages are loaded by the same class loader.
