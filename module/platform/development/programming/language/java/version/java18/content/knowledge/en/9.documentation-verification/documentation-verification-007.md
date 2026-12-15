# Configuring Classpath or Module Path for Examples and API Links in Documentation

## 1. Two Different Tasks When Javadoc References External Libraries

A public API may accept or return types defined in another library. For example, an application method takes a `Point` object from a geometry library. When generating documentation, Javadoc must locate that type declaration to validate `{@link Point}` references. When publishing HTML, readers also need links to the geometry library's API documentation.

To handle both properly, distinguish:

1. **Classpath or module path**, which specifies where to find bytecode/modules to resolve types and API signatures.
2. **`--link` or `--linkoffline`**, which tells Javadoc where to link references to external API documentation pages.

These two configuration groups complement each other:

| Configuration | Question solved | Example |
| --- | --- | --- |
| `--class-path` / `-cp` | Where are non-named-module library JARs located? | `lib/geometry-api.jar` |
| `--module-path` / `-p` | Where are named modules located so tools resolve `requires`? | `mods/` containing `com.example.geometry.jar` |
| `--link` | At what URL is the library's published Javadoc hosted? | `https://docs.example.org/geometry/` |
| `--linkoffline` | What URL should be written into HTML, and where is the local copy of the API index? | Documentation URL paired with a directory containing `element-list` |

**Classpath does not automatically create hyperlinks to external documentation.** Conversely, `--link` does not put JARs onto the type-resolution path so Javadoc can inspect method signatures. If only one is configured, part of the job succeeds while the other remains broken.

This lesson belongs to the **Documentation Verification** section of the **JAVA_VERSION_JAVA18** module. We will build an example with a library dependency, compile it via classpath, switch to a named-module model with module path, and then create links to external API docs. These options remain supported on modern JDKs.

### Learning Objectives

After this lesson, you will be able to:

- Choose classpath for classpath libraries and module path for named modules.
- Compile an external example file alongside the API it uses.
- Configure Javadoc to resolve external types via the right path.
- Use `{@link}` / `@see` with `--link` or `--linkoffline` to generate hyperlinks to external APIs.
- Distinguish `--module-path` from `--module-source-path`.
- Inspect HTML and diagnose missing JARs, missing modules, or missing documentation index files.

## 2. Understanding the Path of an API Reference

Suppose an application API declares the method:

```java
public static double distance(Point start, Point end)
```

`Point` is provided by another library. In a Javadoc comment you can write:

```java
/**
 * Computes the distance between two points.
 *
 * @param start starting point, see {@link Point}
 * @param end ending point
 * @see Point#x()
 */
```

Javadoc needs to resolve the name `Point` and member `x()` from the API declaration. Then the Standard Doclet can use external link configuration to construct URLs pointing to `Point`'s documentation.

```mermaid
flowchart TD
    A["API source + Javadoc comments"] --> B["Classpath / module path"]
    B --> C["Resolve Point type and signature"]
    A --> D["{@link Point} / @see Point#x()"]
    C --> E["Javadoc builds API model"]
    D --> E
    E --> F["--link or --linkoffline"]
    F --> G["HTML has hyperlinks to library docs"]
```

`{@link}` is a comment tag referencing a Java element. `--link` and `--linkoffline` are command-line options telling Javadoc where external documentation lives and how to build URLs. When a reference fails to resolve, check the **bytecode/module path first**; when the type is recognized yet the HTML lacks external URLs, check **link configuration and doc index files**.

## 3. Non-Modular Example: Configuring Classpath

### 3.1. Project Layout

This example uses a small geometry library. Relative to `demo/`:

```text
demo/
├── lib/
│   └── geometry-api.jar
├── src/
│   ├── geometry/
│   │   └── com/example/geometry/Point.java
│   └── app/
│       └── com/example/app/
│           ├── DistanceApi.java
│           └── snippet-files/
│               └── DistanceExample.java
└── build/
```

`geometry-api.jar` is a dependency not packaged as a named module in this classpath example. To reproduce from scratch, create `Point`:

```java
package com.example.geometry;

/**
 * A point in a two-dimensional plane.
 */
public record Point(double x, double y) {
}
```

Compile and package the JAR:

```bash
mkdir -p build/geometry-classes lib

javac --release 18 -d build/geometry-classes \
  src/geometry/com/example/geometry/Point.java

jar --create --file lib/geometry-api.jar \
  -C build/geometry-classes .
```

The library is now inside the JAR, so subsequent steps only need to place that JAR on the classpath.

### 3.2. Application API Referencing an External Type

Create `src/app/com/example/app/DistanceApi.java`:

```java
package com.example.app;

import com.example.geometry.Point;

/**
 * Provides distance calculations for {@link Point}.
 *
 * <p>Usage example:</p>
 * {@snippet class=DistanceExample region=usage}
 *
 * @see Point#x()
 */
public final class DistanceApi {
    private DistanceApi() {
    }

    /**
     * Computes the Euclidean distance between two points.
     *
     * @param start starting point, must not be null
     * @param end ending point, must not be null
     * @return distance between the two points
     */
    public static double distance(Point start, Point end) {
        return Math.hypot(start.x() - end.x(), start.y() - end.y());
    }
}
```

In the comments, `{@link Point}` and `@see Point#x()` reference the external library's type and method. `import` only lets the short name `Point` be used in source; it **does not supply bytecode**. Both the compiler and Javadoc still need to locate the JAR.

### 3.3. External Snippet Using the Same API

Create `src/app/com/example/app/snippet-files/DistanceExample.java`:

```java
package com.example.app;

import com.example.geometry.Point;

/**
 * Runnable example for DistanceApi.
 */
public final class DistanceExample {
    private DistanceExample() {
    }

    public static void main(String[] args) {
        // @start region=usage
        Point start = new Point(0, 0);
        Point end = new Point(3, 4);
        double actual = DistanceApi.distance(start, end);

        if (Double.compare(5.0, actual) != 0) {
            throw new AssertionError("Expected 5.0, got " + actual);
        }
        System.out.println(actual);
        // @end region=usage
    }
}
```

This is a complete Java class; Javadoc extracts only the `usage` region for display. When verifying code, you must compile **both the API and the example file**, along with the JAR both depend on.

### 3.4. Compiling and Running with Classpath

From `demo/`, using a POSIX shell:

```bash
mkdir -p build/app-classes

javac --release 18 \
  --class-path lib/geometry-api.jar \
  -d build/app-classes \
  src/app/com/example/app/DistanceApi.java \
  src/app/com/example/app/snippet-files/DistanceExample.java

java --class-path "lib/geometry-api.jar:build/app-classes" \
  com.example.app.DistanceExample
```

Expected output:

```text
5.0
```

`--class-path` (short form `-cp`) tells `javac` to find `Point` in the JAR. At runtime, `java` also needs both the JAR and application classes on the classpath. On Windows, classpath elements are separated by semicolons (`;`), for example:

```powershell
javac --release 18 --class-path lib\geometry-api.jar -d build\app-classes src\app\com\example\app\DistanceApi.java src\app\com\example\app\snippet-files\DistanceExample.java
java --class-path "lib\geometry-api.jar;build\app-classes" com.example.app.DistanceExample
```

If you omit `lib/geometry-api.jar` from `javac`, the compiler cannot find `Point` and reports a type-resolution error. If compilation succeeds yet you omit the JAR from `java`, the application can terminate with `NoClassDefFoundError` when loading the required class. These are two distinct stages: **compile-time path** and **runtime path**.

## 4. Linking to External API Documentation

### 4.1. `--link`: External Documentation Accessible Online

Suppose the geometry library publishes its Javadoc at:

`https://docs.example.org/geometry/`

The root directory of that documentation must expose the Javadoc-generated index: `package-list` for package-based doc sets, or `element-list` for modular doc sets. These are two index formats reflecting documentation layout, not a distinction between old and new JDKs. The URL must point to the **documentation root directory**, not to `Point.html`.

Command to generate application documentation:

```bash
javadoc \
  --class-path lib/geometry-api.jar \
  --link https://docs.example.org/geometry/ \
  -d build/app-docs \
  -Xdoclint:all -Werror \
  src/app/com/example/app/DistanceApi.java
```

Here:

- `--class-path` helps Javadoc resolve `Point` and the `Point#x()` signature.
- `--link` directs hyperlinks to the library's published documentation.
- The URL is written into links in HTML; Javadoc must be able to fetch the index at that URL during documentation generation.

Replace the example URL with the library's real documentation URL. Do not use a URL pointing to an individual HTML page because Javadoc needs the package/module index at the root directory.

### 4.2. `--linkoffline`: Published URL and Local Index

If the build environment has no network access, or the index at the URL cannot be fetched directly, use `--linkoffline`. This option takes **two arguments**:

1. The URL to embed in hyperlinks inside generated documentation.
2. The local directory containing `element-list` or `package-list` for the external documentation.

First, if library sources are available, generate local Javadoc:

```bash
mkdir -p build/geometry-docs

javadoc -d build/geometry-docs \
  -sourcepath src/geometry com.example.geometry
```

`build/geometry-docs` is the root of the generated package documentation; it will contain `package-list`. Next, generate Javadoc for the application:

```bash
javadoc \
  --class-path lib/geometry-api.jar \
  --linkoffline https://docs.example.org/geometry/ build/geometry-docs \
  -d build/app-docs \
  -Xdoclint:all -Werror \
  src/app/com/example/app/DistanceApi.java
```

Javadoc reads the index in `build/geometry-docs` to know the external API elements, yet writes the published URL `https://docs.example.org/geometry/` into HTML. The build machine does not need to reach that URL at generation time; readers need access to the URL when opening links.

Do not edit `element-list` or `package-list` manually. These are Javadoc-generated index files used to connect documentation across two libraries.

### 4.3. `{@link}` and `--link` Do Not Replace Each Other

| Element | Where declared | Effect |
| --- | --- | --- |
| `{@link Point}` | Javadoc comment | Chooses which API element to link to. |
| `@see Point#x()` | Javadoc comment | Adds an API reference under See Also. |
| `--class-path` | Javadoc command line | Helps the tool locate type `Point` inside the JAR. |
| `--link URL` | Javadoc command line | Maps external API references to a published documentation URL. |
| `--linkoffline URL DIR` | Javadoc command line | Maps external API references using a local documentation index. |

Without `{@link}` or `@see`, Javadoc will not automatically guess that every type mentioned in plain text needs a link. If `{@link}` is present yet the type fails to resolve, add the classpath/module path. If the type resolves yet hyperlinks do not point to external documentation, inspect the index file and `--link`/`--linkoffline` options.

## 5. When the Library Is a Named Module: Using Module Path

Classpath suits libraries not consumed as named modules. When a library has `module-info.java`, use the **module path** to preserve module metadata, `requires` relationships, and package export rules.

### 5.1. Two-Module Structure

```text
demo-modules/
├── lib/
│   └── com.example.geometry.jar
├── src/
│   └── com.example.app/
│       ├── module-info.java
│       └── com/example/app/
│           ├── DistanceApi.java
│           └── snippet-files/DistanceExample.java
└── geometry-src/
    └── com.example.geometry/
        ├── module-info.java
        └── com/example/geometry/Point.java
```

Library module `com.example.geometry`:

```java
module com.example.geometry {
    exports com.example.geometry;
}
```

`Point.java` remains the 2D record from Section 3. The application module declares its dependency:

```java
module com.example.app {
    requires com.example.geometry;
    exports com.example.app;
}
```

In `DistanceApi.java` and `DistanceExample.java`, the package, imports, and API calls match the classpath example above. The difference is that application code now lives inside a named module that explicitly declares `requires com.example.geometry`.

### 5.2. Packaging the Library Module

From `demo-modules/`:

```bash
mkdir -p build/geometry-module lib

javac -d build/geometry-module \
  geometry-src/com.example.geometry/module-info.java \
  geometry-src/com.example.geometry/com/example/geometry/Point.java

jar --create --file lib/com.example.geometry.jar \
  -C build/geometry-module .
```

This JAR contains `module-info.class` and classes from exported packages. It acts as a named module on the module path.

### 5.3. Compiling the Application with `--module-path`

```bash
mkdir -p build/app-module

javac --module-path lib -d build/app-module \
  src/com.example.app/module-info.java \
  src/com.example.app/com/example/app/DistanceApi.java \
  src/com.example.app/com/example/app/snippet-files/DistanceExample.java
```

`--module-path` (short form `-p`) lets the compiler locate module `com.example.geometry`. The compiler reads `requires com.example.geometry` in `module-info.java`, then verifies that package `com.example.geometry` is exported and its types are accessible.

Run the example:

```bash
java --module-path "lib:build/app-module" \
  --module com.example.app/com.example.app.DistanceExample
```

On Windows, use semicolons between module path entries:

```powershell
java --module-path "lib;build\app-module" --module com.example.app/com.example.app.DistanceExample
```

### 5.4. `--module-path` and `--module-source-path` Have Distinct Roles

| Option | Purpose |
| --- | --- |
| `--module-path` | Finds compiled modules, typically directories containing JARs or exploded modules. |
| `--module-source-path` | Finds sources of one or more modules being compiled/documented in a module directory layout. |
| `--module` | Specifies the module names to compile or document. |

If both modules sit under a shared source root `src-all/`, you can compile multiple modules directly from a source tree organized by module name:

```bash
javac --module-source-path src-all -d build/all-modules \
  --module com.example.geometry,com.example.app
```

Here the compiler finds sources of both modules under `src-all/`. This is a different model from packaging JARs and using `--module-path`. Do not pass dependency JARs to `--module-source-path`; the two options have separate responsibilities.

## 6. Javadoc for Named Modules and Linking External Module Docs

Javadoc supports the corresponding module options `--module-path`, `--module-source-path`, and `--module`. To generate docs for the application module from Section 5's source tree:

First, generate the documentation set for the **library module**. This ensures the offline directory has the appropriate module index rather than reusing the classpath doc set from Section 4:

```bash
javadoc \
  --module-source-path geometry-src \
  --module com.example.geometry \
  -d build/geometry-docs
```

After this command, confirm `build/geometry-docs/element-list` exists. This is the index for the geometry module documentation, used as the second argument to `--linkoffline`.

```bash
javadoc \
  --module-path lib \
  --module-source-path src \
  --module com.example.app \
  -d build/app-docs \
  -Xdoclint:all -Werror
```

Javadoc locates the application module on the source path and uses the module path to resolve dependencies declared in `module-info.java`. Only the module named by `--module` is selected for documentation in this run; dependent modules are used for type resolution.

If `com.example.geometry`'s docs are published at a URL whose index can be fetched online, add:

```bash
javadoc \
  --module-path lib \
  --module-source-path src \
  --module com.example.app \
  --link https://docs.example.org/geometry/ \
  -d build/app-docs \
  -Xdoclint:all -Werror
```

For offline builds, replace `--link` with the two-argument `--linkoffline`:

```bash
javadoc \
  --module-path lib \
  --module-source-path src \
  --module com.example.app \
  --linkoffline https://docs.example.org/geometry/ build/geometry-docs \
  -d build/app-docs \
  -Xdoclint:all -Werror
```

For modular documentation, `element-list` holds module/package metadata. The target URL and local index must come from the same doc set and API version. If the external documentation changes modules/packages while the offline folder still holds a stale `element-list`, hyperlinks may go missing or point to broken targets.

## 7. Verifying Results: Type Resolution and Hyperlinks Are Two Conditions

After generating docs, open `build/app-docs/com/example/app/DistanceApi.html` (the exact path may include a module directory depending on output layout). Verify:

- The method signature displays `Point` with no unresolved-reference errors.
- `{@link Point}` in the description becomes a hyperlink to the library documentation.
- `@see Point#x()` points to the exact API member.
- The URL in the hyperlink begins with the published URL passed to `--link` or `--linkoffline`.
- The link opens cleanly from the reader's environment.

Do not assume a link is right just because `Point` appears underlined. Inspect `href` or follow the link to verify it leads to the matching documentation version.

### Diagnostic Matrix

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `javac` reports `package com.example.geometry does not exist` | Missing JAR on classpath/module path or wrong path. | Add `--class-path` or `--module-path` matching the library type. |
| `javac` reports `module not found: com.example.geometry` | Named module is not on the module path. | Check `--module-path`, module name in `module-info.java`, and JAR layout. |
| Javadoc cannot find `Point` | Javadoc lacks classpath/module path or dependency does not export package. | Pass `--class-path`/`--module-path`; check `exports`. |
| Javadoc recognizes the type yet emits no external hyperlink | Missing `--link`/`--linkoffline`, or comment lacks link tags. | Add `{@link}`/`@see` and external doc link configuration. |
| `--link` cannot find index | URL does not serve `element-list`/`package-list`, or URL is not doc root. | Point to the exact doc root URL or switch to `--linkoffline`. |
| `--linkoffline` does not work | Second argument does not point to index folder or index version mismatches. | Point to the offline doc root folder and align versions. |
| Javadoc succeeds yet example does not compile | External snippet not passed to `javac`, or build ignores `snippet-files`. | Explicitly compile the example file with dependencies. |
| Running program throws `NoClassDefFoundError` | Runtime path lacks library despite compile path working. | Add JAR/module to classpath/module path at runtime. |
| Module is visible yet type is inaccessible | Package not `exports`-ed, module not `requires`-ed, or API not public. | Update module descriptor and accessibility per API design. |

## 8. CI Verification Workflow

A pipeline for a project with external dependencies should check steps in order:

```mermaid
flowchart TD
    A["Edit API or snippet"] --> B["Choose classpath or module path"]
    B --> C["javac: compile API + examples"]
    C --> D{"Compile passed?"}
    D -- "No" --> E["Fix dependencies, modules, or signatures"]
    D -- "Yes" --> F["Run examples and behavior tests"]
    F --> G{"Tests passed?"}
    G -- "No" --> H["Fix logic or expectations"]
    G -- "Yes" --> I["javadoc: resolve types and comments"]
    I --> J["--link / --linkoffline"]
    J --> K["Verify HTML and hyperlinks"]
    E --> C
    H --> F
```

POSIX shell example for the classpath model:

```bash
set -eu
mkdir -p build/app-classes build/app-docs

javac --release 18 --class-path lib/geometry-api.jar \
  -d build/app-classes \
  src/app/com/example/app/DistanceApi.java \
  src/app/com/example/app/snippet-files/DistanceExample.java

java --class-path "lib/geometry-api.jar:build/app-classes" \
  com.example.app.DistanceExample

javadoc --class-path lib/geometry-api.jar \
  --linkoffline https://docs.example.org/geometry/ build/geometry-docs \
  -d build/app-docs -Xdoclint:all -Werror \
  src/app/com/example/app/DistanceApi.java
```

`set -e` stops the script on any non-zero exit code. For modular projects, replace classpath with module path and configure `--module-source-path`/`--module` as shown in Sections 5–6. CI must use the JAR and doc set from the matching dependency version; never let Javadoc link to docs newer or older than the compiled API.

### Practice Exercises

1. Remove the JAR from `--class-path` and compile `DistanceApi.java`. Record the `Point` resolution error.
2. Keep the classpath for `javac` but remove the JAR from `java`. Explain why compilation succeeds while runtime fails.
3. Remove `{@link Point}` from the comment while keeping `--link`. What changes in the HTML page?
4. Keep `{@link Point}` but remove `--link` and `--linkoffline`. Distinguish Javadoc knowing the `Point` element from generating URLs to external docs.
5. Convert the library into a named module. Add `requires` and `exports`, then switch `--class-path` to `--module-path`.
6. Try `--linkoffline` with a directory lacking `element-list`. What does Javadoc report and why is the first URL alone insufficient?
7. Change the library version while reusing a stale offline docs folder. Identify the risk of version-mismatched hyperlinks.

## 9. Official References

- [The javac Command (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--class-path`, `--module-path`, `--module-source-path`, and how types and modules are located.
- [The javadoc Command (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): classpath/module path options, `--link`, `--linkoffline`, `--module`, and `--module-source-path`.
- [Javadoc Documentation Comment Specification (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): syntax for `{@link}`, `@see`, and referencing API elements.
- [JEP 261 — Module System](https://openjdk.org/jeps/261): foundation for the module path and Java module system.

**Key Takeaway:** For Javadoc to understand an external type, supply the library on the appropriate classpath or module path. For `{@link}`/`@see` hyperlinks to point to external API docs, additionally configure `--link` or `--linkoffline`. Verify compilation, example execution, and HTML URLs separately to ensure documentation reflects the exact dependency in use.
