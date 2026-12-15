# Selecting Modules, Packages, and Types for Javadoc Generation (Java 9+)

## Objectives

After this lesson, you will be able to select the exact **modules**, **packages**, and **types** (class, interface, enum, record, etc.) to include when generating API documentation; distinguish **input source scope** from **displayed access level**; run `javadoc` on an application with `module-info.java`; produce public and internal documentation under two separate policies; and verify the output to avoid accidentally publishing implementation details.

This lesson uses **modern JDK Javadoc** together with the Java Platform Module System (JPMS), introduced in Java 9 and still used in Java 17/21+. The options `--module`, `--module-source-path`, `--show-packages`, `--show-types`, `--show-members`, `--show-module-contents`, `--expand-requires`, `--source-path`, and `-subpackages` are all current Javadoc mechanisms. No legacy HTML frames mode or old tool workarounds are needed.

## 1. Three Content-Selection Layers and One Presentation Layer

The most important point is understanding **two independent groups of decisions**:

1. **Selecting input/scope:** which modules, packages, or `.java` files are passed into the Javadoc run. These choices come from `--module`, package names, `-subpackages`, or source file paths.
2. **Filtering what is displayed:** once the inputs are chosen, whether to show only exported packages or internal ones too; whether to show only `public` types or package-private ones too; and which member access level to show. These choices come from the `--show-*` options.

Diagram:

```text
Source roots containing module-info.java and *.java
                       |
            Select modules / packages / files
                       |
            Filter packages: exported / all
                       |
            Filter types: public / protected / package / private
                       |
            Filter members: public / protected / package / private
                       |
              Javadoc standard doclet
                       |
      HTML: module-summary / package-summary / Type.html
```

For example, the requirement **"generate only the public documentation of the library module"** differs from **"generate documentation for only one public class"**:

- First case: select the entire module with `--module`, and filter with `--show-packages exported --show-types public --show-members public`.
- Second case: pass the **path to a specific Java source file**. Adding `--show-types public` alone does **not** restrict output to a single class: it still selects **every public type** within the chosen scope.

Javadoc is a **static documentation generator**. It does not modify code, does not alter `exports`, `opens`, or `requires` directives in `module-info.java`, does not turn package-private elements into public ones, and does not prevent users from accessing an API that is already genuinely exposed in the program.

## 2. Module Fundamentals: `module-info.java`, Packages, and Types

A named module is declared with `module-info.java`:

```java
/** Provides a small calculator API for external callers. */
module com.example.catalog {
    exports com.example.catalog.api;
}
```

Where:

- `com.example.catalog` is the **module name**, not a package name.
- `com.example.catalog.api` is an **exported** package. Public types in this package can form part of the API surface for other modules that read this module, subject to readability relationships and other access rules.
- The package `com.example.catalog.internal` is not exported, even if it contains a class declared `public`. A `public` class inside an unexported package **does not automatically become public API for other modules**.
- `opens` grants reflective access (*deep reflection*) under JPMS rules; it is **not equivalent** to exposing a package as a compile-time API with `exports`.
- `requires` expresses module dependencies. A dependency module may be needed by Javadoc to resolve type references, but it is **not automatically a module for which HTML documentation should be generated**.

Besides `module-info.java`, two common documentation sources are:

- `package-info.java`: provides the package overview; Javadoc uses it for `package-summary.html`.
- `/** ... */` blocks placed immediately before a class, interface, record, enum, constructor, field, or method: provide the description for each API element.

**Rule for choosing documentation scope:** if the site is for library users, favor exported modules/API packages and the types consumers need. If the site is for the development team, internal packages and non-public types/members may be included; in that case, distribute the docs through an internal channel.

## 3. Example Project Structure: Two Modules and Two Package Kinds

We will use a small Java project large enough to show the difference between **public API** and **implementation**:

```text
project/
└── src/
    ├── com.example.catalog/
    │   ├── module-info.java
    │   └── com/example/catalog/
    │       ├── api/
    │       │   ├── package-info.java
    │       │   ├── Calculator.java
    │       │   └── PackageOnly.java
    │       └── internal/
    │           ├── package-info.java
    │           └── InternalCodec.java
    └── com.example.app/
        ├── module-info.java
        └── com/example/app/
            ├── package-info.java
            └── Launcher.java
```

All commands below run from the `project/` directory. This is the **`src/<module-name>/<package-path>`** layout; `--module-source-path src` matches this layout. For multi-module Maven/Gradle projects with source roots at `src/main/java`, substitute the appropriate path or pattern—**do not copy the command verbatim when the directory layout differs**.

### 3.1. Library Module and API Package

File `src/com.example.catalog/module-info.java`:

```java
/** Provides a small calculator API for external callers. */
module com.example.catalog {
    exports com.example.catalog.api;
}
```

File `src/com.example.catalog/com/example/catalog/api/package-info.java`:

```java
/** Stable API for calculator operations. */
package com.example.catalog.api;
```

File `src/com.example.catalog/com/example/catalog/api/Calculator.java`:

```java
package com.example.catalog.api;

/** Public calculator service. */
public class Calculator {
    /** Creates a calculator. */
    public Calculator() { }

    /**
     * Adds two numbers.
     *
     * @param a first operand
     * @param b second operand
     * @return sum of a and b
     */
    public int add(int a, int b) { return a + b; }

    /**
     * Operation intended for subclasses.
     *
     * @param number input
     * @return twice the input
     */
    protected int twice(int number) { return number * 2; }

    /**
     * Package implementation detail.
     *
     * @return offset
     */
    int packageOffset() { return 0; }

    /**
     * Private implementation detail.
     *
     * @return internal value
     */
    private int secret() { return 0; }
}
```

The `Calculator` type is `public`, while its members span all four access levels: the constructor and `add` are `public`; `twice` is `protected`; `packageOffset` is package-private; and `secret` is `private`. This makes it a good sample for distinguishing `--show-types` and `--show-members`.

File `src/com.example.catalog/com/example/catalog/api/PackageOnly.java`:

```java
package com.example.catalog.api;

/** Package-private helper; intentionally excluded from public API. */
final class PackageOnly {
    /** Creates an internal helper. */
    PackageOnly() { }
}
```

Even though `PackageOnly` resides in an **exported package**, the class itself lacks the `public` modifier. Therefore, when `--show-types public` is selected, this type is still excluded from the documentation.

### 3.2. Unexported Package

File `src/com.example.catalog/com/example/catalog/internal/package-info.java`:

```java
/** Internal implementation details, not exported by the module. */
package com.example.catalog.internal;
```

File `src/com.example.catalog/com/example/catalog/internal/InternalCodec.java`:

```java
package com.example.catalog.internal;

/** Internal type in a package that the module does not export. */
public final class InternalCodec {
    private InternalCodec() { }

    /**
     * Encodes an integer.
     *
     * @param value number to encode
     * @return decimal form of the integer
     */
    public static String encode(int value) {
        return Integer.toString(value);
    }
}
```

`InternalCodec` is `public` at the **type level**, but its package is **not exported**. When generating public API documentation with `--show-packages exported`, this class's page must be absent. When generating internal documentation with `--show-packages all`, this page can appear; having a documentation page **does not export the class**.

### 3.3. Application Module Consuming the Public API

File `src/com.example.app/module-info.java`:

```java
/** Example module that consumes the calculator API. */
module com.example.app {
    requires com.example.catalog;
    exports com.example.app;
}
```

File `src/com.example.app/com/example/app/package-info.java`:

```java
/** Demo client entry point. */
package com.example.app;
```

File `src/com.example.app/com/example/app/Launcher.java`:

```java
package com.example.app;

import com.example.catalog.api.Calculator;

/** Simple public entry point. */
public final class Launcher {
    private Launcher() { }

    /**
     * Runs the demonstration.
     *
     * @param args unused command-line arguments
     */
    public static void main(String[] args) {
        System.out.println(new Calculator().add(1, 2));
    }
}
```

Standalone compile and run commands for the sample (using JDK 17 or later):

```bash
javac --release 17 -encoding UTF-8 -d out --module-source-path src --module com.example.catalog,com.example.app
java --module-path out --module com.example.app/com.example.app.Launcher
```

Stdout:

```text
3
```

Here `javac` compiles the modules, and `java --module-path out --module module/name.of.MainClass` runs the application. **This is not a documentation command**; it simply confirms that the source is valid, the exported package can be consumed by another module, and the source layout is consistent before running Javadoc.

## 4. Case A — Generating Public Documentation for Exactly One Module

Command:

```bash
javadoc -quiet -Werror -Xdoclint:all -encoding UTF-8 -d docs/public --module-source-path src --module com.example.catalog --show-packages exported --show-types public --show-members public --show-module-contents api
```

Explanation of options:

| Option | Meaning |
| --- | --- |
| `--module-source-path src` | Tells Javadoc where to find the sources of named modules. |
| `--module com.example.catalog` | Selects **one module** to include in the documentation set. |
| `--show-packages exported` | Includes only exported packages of the selected module. |
| `--show-types public` | Within the selected packages, publishes only `public` types. |
| `--show-members public` | Within the included types, publishes only `public` members. |
| `--show-module-contents api` | On the module page, presents information at the API level rather than full details of all module directives. |
| `-d docs/public` | Writes HTML to a dedicated destination directory. |
| `-encoding UTF-8` | Decodes sources/comments as UTF-8 so Vietnamese diacritics are preserved properly. |
| `-Xdoclint:all -Werror` | Checks Javadoc comment quality and treats warnings as errors for this build. |
| `-quiet` | Reduces progress output; warnings and errors are still reported. |

After a successful run, the key files are:

```text
docs/public/com.example.catalog/module-summary.html
docs/public/com.example.catalog/com/example/catalog/api/package-summary.html
docs/public/com.example.catalog/com/example/catalog/api/Calculator.html
```

The following two pages are **not generated** in the public configuration:

```text
docs/public/com.example.catalog/com/example/catalog/api/PackageOnly.html
docs/public/com.example.catalog/com/example/catalog/internal/InternalCodec.html
```

They are excluded for two different reasons: `PackageOnly` is filtered out because it is **not public**; `InternalCodec` is filtered out because its **package is not exported**. These are the exact two filter layers this lesson emphasizes.

In `Calculator.html`, the `add` method appears; `twice` (protected), `packageOffset` (package-private), and `secret` (private) are not documented among the selected public members.

For external API publication, the choice of modules, packages, and access levels must match the library's **API version contract**, not merely the current directory layout.

## 5. Case B — Generating More Complete Documentation for Internal Maintainers

Command:

```bash
javadoc -quiet -Werror -Xdoclint:all -encoding UTF-8 -d docs/internal --module-source-path src --module com.example.catalog --show-packages all --show-types package --show-members package --show-module-contents all
```

This time:

- `--show-packages all` includes `com.example.catalog.internal`, even though the package is not exported.
- `--show-types package` includes types with package-private access or wider, including `PackageOnly`.
- `--show-members package` shows public, protected, and package-private members in the selected types; `secret()` is private, so it is still excluded.
- `--show-module-contents all` lets the module page show full details of module directives instead of only the parts tied to the published API.

Consequently, the internal output additionally includes at least:

```text
docs/internal/com.example.catalog/com/example/catalog/api/PackageOnly.html
docs/internal/com.example.catalog/com/example/catalog/internal/InternalCodec.html
```

If maintainers genuinely need documentation for private types and private members as well, use `--show-types private --show-members private` and consider the sensitivity of the documentation. **Do not** carelessly use internal flags for a public release: such documentation can reveal implementation design, extension points, or structures without compatibility guarantees.

Internal documentation widens the coverage of **source descriptions**; it does not alter actual accessibility for other modules at compile time or runtime. `InternalCodec` remains in an unexported package.

## 6. Case C — Selecting Multiple Specific Modules

When generating combined documentation for both the library and the application in the example:

```bash
javadoc -quiet -d docs/two --module-source-path src --module com.example.catalog,com.example.app
```

Both module pages are generated:

```text
docs/two/com.example.catalog/module-summary.html
docs/two/com.example.app/module-summary.html
```

Modules in the `--module` list are separated by **commas**. By default, Javadoc treats only the explicitly named modules as modules to be documented, and does **not** automatically generate separate documentation for every module in the `requires` graph.

Another example when you truly want dependencies included in the documentation scope:

```bash
javadoc -d docs/with-dependencies --module-source-path src --module com.example.app --expand-requires all
```

`--expand-requires transitive` expands the scope along `requires transitive` dependencies (covering the transitive closure); `--expand-requires all` also adds direct dependencies as described in the Javadoc specification. This is an **option for expanding which modules are documented**. It differs from `--module-path`, which helps the tool locate and resolve existing dependency modules rather than **instructing it to emit documentation pages for them**.

When documenting an SDK with a well-defined API, it is usually best to list the exact modules to release. Expand dependencies only when you intend—and have the right—to distribute documentation for those related modules.

## 7. Case D — Generating Documentation for Only One Package

When you only want documentation for `com.example.catalog.api`, point `--source-path` to the **source root of that single module** and pass the package name:

```bash
javadoc -quiet -d docs/package --source-path src/com.example.catalog --show-types package com.example.catalog.api
```

The output contains:

```text
docs/package/com.example.catalog/com/example/catalog/api/package-summary.html
docs/package/com.example.catalog/com/example/catalog/api/Calculator.html
docs/package/com.example.catalog/com/example/catalog/api/PackageOnly.html
```

And there is **no** `InternalCodec.html`, because its package is not in the selected list. Here `--show-types package` makes `PackageOnly` visible in the selected package. If you want only public types in that package, change it to `--show-types public`.

**Verified syntax note:** do not assume you can pass a package name directly after `--module-source-path src` and have Javadoc infer which module contains it:

```bash
# Not a reliable choice for the example's src/<module>/... layout:
javadoc -d docs/problem --module-source-path src com.example.catalog.api
```

With the example layout, this command reports `No source files for package com.example.catalog.api`. The reason is that `--module-source-path` describes a **multi-module layout**, whereas a standalone package name needs a source-path context that can locate the package under an appropriate source root. The tested choice is `--source-path src/com.example.catalog com.example.catalog.api`.

Nor should you mix `--module com.example.catalog` into a command expecting a trailing package name to narrow the whole module. `--module` is a **whole-module selector**; if you need a single package, use the package-selection command above.

When you need multiple packages or subpackages within the same source root:

```bash
javadoc -d docs/subpackages --source-path src/com.example.catalog -subpackages com.example.catalog -exclude com.example.catalog.internal
```

`-subpackages` traverses the specified package and its subpackages; `-exclude` removes the listed packages (and their subpackages) from the set formed by `-subpackages`. For multiple package names, the separator in both options is a **colon** even on Windows. `-exclude` is not a universal security filter for every module-selection mode; use it properly with `-subpackages` and verify the actual list of HTML pages.

## 8. Case E — Generating Documentation for Only One Specific Type

To document only `Calculator` without expanding to the entire module or the entire package, pass the **path to a single `.java` file**:

```bash
javadoc -quiet -d docs/one --module-source-path src src/com.example.catalog/com/example/catalog/api/Calculator.java
```

The output contains:

```text
docs/one/com.example.catalog/com/example/catalog/api/Calculator.html
```

And there is no `InternalCodec.html` page. In this invocation, `--module-source-path src` tells Javadoc where the modules live, while the trailing **source filename** explicitly selects the target source element.

Key distinctions:

- `--show-types public` means **filter type visibility** within the selected scope, not select a single class by name.
- Source file `.../Calculator.java` is the **way to target a specific file** when you want one primary type.
- Positional argument `com.example.catalog.api.Calculator` is not a reliable type selector like a file path; the standard command syntax specifies positional arguments as **package names or source files**, not a list of fully qualified class names.
- A single Java source file can contain multiple non-public top-level declarations or nested types. Javadoc still applies the `--show-types`/`--show-members` filters, and related elements may appear according to doclet policy. Therefore, **check the generated HTML** instead of assuming "one file equals one page".
- To select multiple types, you can pass multiple specific file paths; make sure the module/source root is consistent and dependent types can be resolved.

If you need to hide **a specific element** when you cannot redesign the API, the Javadoc standard doclet also supports the `@hidden` tag in the Javadoc comment of a **type, method, or field**. This tag omits the element from the generated API docs; use it intentionally, because it neither alters Java visibility nor creates a security boundary. Do not confuse `@deprecated` with "hidden from docs": deprecation only informs callers that the API is no longer recommended for new code and does not remove the element.

## 9. Table of `--show-*` Filters

| Filter | Values | Decision Scope |
| --- | --- | --- |
| `--show-packages` | `exported` / `all` | Selects exported packages or all packages in the module. |
| `--show-types` | `public` / `protected` / `package` / `private` | Selects the visibility level of classes/interfaces/enums/records/annotation types. |
| `--show-members` | `public` / `protected` / `package` / `private` | Selects the visibility of fields/methods/constructors in the selected types. |
| `--show-module-contents` | `api` / `all` | Controls the level of detail presented for module declarations. |

For the two four-level filters, each level includes all broader access levels:

```text
public    => public only
protected => public and protected
package   => public, protected, and package-private
private   => all levels (including private)
```

**Important defaults:** `--show-types` and `--show-members` normally default to `protected`; `--show-packages` defaults to `exported` and `--show-module-contents` defaults to `api` in the current standard doclet. Thus, "passing nothing" does **not** mean "public members only", nor does it mean "include all internal packages".

Several shorthand flags are still supported by the tool, but you must understand that they **simultaneously** set all four filters rather than just one:

| Flag | `show-types` | `show-members` | `show-packages` | `show-module-contents` |
| --- | --- | --- | --- | --- |
| `-public` | public | public | exported | api |
| `-protected` | protected | protected | exported | api |
| `-package` | package | package | all | all |
| `-private` | private | private | all | all |

Therefore, merely changing `-protected` to `-package` can **widen the documentation scope to unexported packages** as well as showing package-private types/members. In strict publishing pipelines, specifying all `--show-*` options explicitly makes the policy readable to reviewers and prevents unintended scope creep.

## 10. How Source Path, Module Path, and Release Differ

Confusing paths is a very common cause of issues when generating Javadoc for modular code:

| Option | What to Supply | When to Use |
| --- | --- | --- |
| `--module-source-path src` | A source tree containing **multiple named modules** under `src/<module>/...` or a valid pattern. | When Javadoc needs to locate sources for modules selected via `--module`, or Java files within a module source tree. |
| `--source-path src/com.example.catalog` | **A single source root** containing the packages of one module. | When selecting a package directly by package name or using `-subpackages`. |
| `--module-path path` | Directories/JARs containing **compiled modules** that the sources depend on. | Helps the compiler/doclet resolve dependencies; does not automatically select those modules to be documented. |
| `--class-path path` | Classpath for non-modular libraries or classpath-based dependencies. | When resolving dependent types from the classpath in an appropriate setup. |
| `--release 17` | Target Java API/language level for analyzing sources against a specific Java release. | When CI must prevent using APIs/language features newer than the project's supported baseline. |
| `-d docs/...` | Output HTML directory. | Separates public, internal, per-module, or per-package docs; avoids accidental overwrites. |

**Do not mistake `javadoc --release` for compiling and running the whole application:** to verify runtime behavior, use `javac`/tests separately as shown in the example. Use the exact JDK/toolchain version in CI to avoid output differences between developer machines and build servers.

If the project depends on modules in external JARs, place those dependencies on `--module-path` or the corresponding build configuration so Javadoc can resolve types in signatures. Do not add unnecessary dependencies to `--module` just to silence "symbol not found" errors, as doing so also expands the scope of the generated documentation.

With Gradle/Maven, configure a Javadoc task whose **sources and classpath/modulepath come from the actual build**, and pass the equivalent module/package/type selection and visibility options. Do not hard-code `src` if the real project uses `moduleA/src/main/java`, generated sources, or multiple source sets. When documenting multiple modules in one pass, check the root and pattern of `--module-source-path` carefully.

## 11. Verifying Output Before Release

A successful Javadoc run does not automatically mean the **right scope was selected**. Test both "present" and "absent" expectations:

| Documentation Group | Positive Check | Negative Check |
| --- | --- | --- |
| Public module | `module-summary.html` for the target module exists. | No pages generated for unselected modules. |
| Exported packages | `.../api/package-summary.html` exists. | `.../internal/package-summary.html` does not exist. |
| Public types | `Calculator.html` exists. | `PackageOnly.html` does not exist. |
| Internal docs | `InternalCodec.html` and `PackageOnly.html` exist. | Internal docs are not accidentally mixed into the public site. |
| Single type | `Calculator.html` exists. | Out-of-scope types, such as `InternalCodec.html`, are not generated. |
| Quality | Tool exits with code 0; links/tags are valid. | `-Werror` causes the build to fail when actionable warnings occur. |

In CI, you can run Javadoc with:

```bash
javadoc -Werror -Xdoclint:all -encoding UTF-8 -d docs/api --module-source-path src --module com.example.catalog --show-packages exported --show-types public --show-members public --show-module-contents api
```

Then check both the "allowed" and "disallowed" pages before publishing. For multi-module builds, enumerate `module-summary.html`, `package-summary.html`, and class pages, or inspect the module/package indices emitted by the doclet. HTML layout can vary across JDK versions, so verify the **presence/absence of target content and elements** rather than relying rigidly on CSS/HTML details.

Best practices:

1. **Separate outputs:** `docs/public` and `docs/internal` are two distinct directories with different publishing permissions.
2. **Codify the policy in the build:** the list of modules, packages, and visibility levels should be code-reviewed rather than left to implicit defaults.
3. **Enforce DocLint:** document public classes, constructors, and methods thoroughly; keep `@param`/`@return` aligned with signatures; do not disable `-Xdoclint` indiscriminately to hide errors.
4. **Inspect the real docs:** open `index.html`, `module-summary.html`, `package-summary.html`, and representative type pages; check navigation, links, and Vietnamese diacritics.
5. **Verify scope before upload:** any `internal`, `implementation`, `debug`, or confidential package must be absent from public output unless permitted by contract.
6. **Check each release:** adding `exports` or changing source sets can alter the documented surface. Snapshotting the API index helps detect newly exposed public surface.

### An Important Warning About "Hiding from Docs"

Javadoc **is not an access-control mechanism**. Hiding a class with `@hidden` or `--show-types public` does not prevent Java code with sufficient privileges from accessing that class; conversely, emitting HTML for `internal` does not allow another module to import that package. Security and module boundaries must be enforced through API design, `exports/opens`, publishing permissions, and system policy.

## 12. Common Mistakes When Selecting Scope

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| `No source files for package ...` | Passing a package name with `--module-source-path src` without specifying a single-module source root. | Use `--source-path src/<module> package.name` when selecting a package by name. |
| Entire module documented instead of one package | Using `--module moduleName` when the real target is a single package. | Select the package via `--source-path` or specify exact source file paths. |
| All public classes across multiple packages appear | Using `--show-types public` to try to "select one class". | Pass the exact `.java` path of the type to document. |
| Public class in `internal` package is missing | Module does not export the package and `--show-packages` is `exported`. | For internal docs only: switch to `--show-packages all` and verify publishing scope. |
| Package-private class in exported package is missing | `--show-types` is `public` or `protected`. | Use `--show-types package` in the internal doc build. |
| Private method is missing | `--show-members` is not `private`. | Only if truly needed: `--show-members private` in internal docs. |
| Using `-package` accidentally leaks internal packages | That shorthand flag also sets `--show-packages all`. | Explicitly pass the four appropriate `--show-*` options. |
| Added `--module-path` but no HTML for dependencies | Module path helps resolve dependencies; it does not automatically select modules to document. | Add the module to `--module` if you truly want to emit documentation for it. |
| Sources not found in Maven/Gradle project | Source layout is not `src/<module>/...`. | Set `--module-source-path`/`--source-path` to the proper source root or module-specific path. |
| Javadoc succeeds but API docs are missing | Missing Javadoc comments, source file excluded from scope, `@hidden`, or wrong filter. | Run DocLint and verify module/package/type pages and key elements. |
| Public docs contain internal pages | Used `--show-packages all` or overly broad inputs and published to the same directory. | Use a separate public build, exclude internal packages, and inspect HTML before release. |
| Module name and package name confused | A module is a JPMS identifier; a package is a Java namespace. | Cross-check `module-info.java`, source-root paths, and the `package` declaration at the top of files. |

## 13. Self-Practice Exercises

1. In the example above, why are `PackageOnly` and `InternalCodec` both **absent** from the public docs, yet for two different reasons? Explain using `exports` and `public`.
2. Change the public command from `--show-members public` to `--show-members protected`. Which additional method of `Calculator` appears? Do the type and package scopes change?
3. Select **only one package** `com.example.catalog.api` and only public types. Write the Javadoc command using `--source-path` and `--show-types`, then verify whether an HTML file for `PackageOnly` exists.
4. Select **only one type** `Calculator` without including `Launcher` in the docs. Why does simply passing `--show-types public` fail to solve this?
5. Create two separate outputs for public and internal docs, and configure a CI check that fails if `InternalCodec.html` appears in the public output.
6. Explain why `--module-path`, `--module`, and `--expand-requires` are not interchangeable.
7. Suppose a module changes from `exports com.example.catalog.api;` to no longer exporting that package. Which HTML files in the public build are affected? How should maintainers update the API contract and tests?

## Key Takeaways

- **Selecting modules:** `--module moduleA,moduleB` with `--module-source-path` matching the layout.
- **Selecting packages:** pass package names with `--source-path`; use `-subpackages`/`-exclude` to traverse a package tree.
- **Selecting types:** pass specific `.java` file paths; `--show-types` is a visibility filter, not a list of type names.
- **Controlling public docs:** `--show-packages exported --show-types public --show-members public --show-module-contents api`.
- **Internal docs:** expand to `all/package/private` deliberately and never publish alongside public docs.
- **Always verify output:** intended items must be **present**, out-of-contract implementations must be **absent**, and DocLint must pass.

### Current References

- [Oracle JDK 24 — The javadoc Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javadoc.html): syntax for selecting modules, packages, source files, `--module-source-path`, `--source-path`, `-subpackages`, `-exclude`, `--expand-requires`, `-Werror`.
- [Oracle JDK 24 — jdk.javadoc.doclet](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.javadoc/jdk/javadoc/doclet/package-summary.html): element selection model, the four `--show-*` filters, and mapping of `-public/-protected/-package/-private`.
- [Oracle JDK 25 — Documentation Comment Specification for the Standard Doclet](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): `/** ... */` comments, `@param`, `@return`, and `@hidden`.
- [Oracle JDK 24 — The javac Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html): compiling multiple named modules, `--module-source-path`, and `--release`.
