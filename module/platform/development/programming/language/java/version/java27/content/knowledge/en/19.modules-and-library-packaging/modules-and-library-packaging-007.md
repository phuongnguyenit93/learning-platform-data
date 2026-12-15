# Creating JARs, manifests, and executable JARs in Java 27

When developing with Java 27, `.java` source code is compiled into `.class` files. To distribute an application or library, the standard approach is **packaging classes and resources into a Java Archive (JAR) file**. A JAR can be a library used by other applications, or an **executable JAR** with an entry point runnable via `java -jar`.

This lesson belongs to the **Modules and Library Packaging** chapter, focusing on the `jar` tool, the `META-INF/MANIFEST.MF` manifest file, creating executable JARs, organizing dependencies, and distinguishing JARs run on the **class path** from **modular JARs** on the **module path**. Guidelines prefer APIs and tools current in Java SE 27, avoiding outdated deployment practices.

## 1. What is a JAR and when is it used?

A JAR is a ZIP-based archive format. It can contain:

- Compiled `.class` files.
- Resources such as `.properties`, `.txt`, icons, and text templates.
- Metadata in `META-INF/MANIFEST.MF`.
- Service metadata in `META-INF/services/` when using `ServiceLoader` on the class path.
- `module-info.class` if it is a modular JAR built from a module with an explicit descriptor.

A simple structure:

~~~text
hello.jar
├── META-INF/
│   └── MANIFEST.MF
├── com/
│   └── example/
│       └── app/
│           └── Main.class
└── app/
    └── banner.txt
~~~

A JAR is more convenient than distributing many loose class files because the application, library, and related resources are bundled into a single archive. However, **a JAR does not automatically include dependency libraries** and **a JAR is not a native executable** on Windows, Linux, or macOS. An executable JAR still needs an appropriate Java runtime environment to launch.

### 1.1. Distinguishing JAR types

| Concept | Meaning | Common usage |
|---|---|---|
| Library JAR | Contains library code called by other projects | Added to the appropriate class path or module path |
| Executable JAR | Has metadata selecting a startup class, especially `Main-Class` | `java -jar app.jar` |
| Modular JAR | Has `module-info.class` at archive root per module rules | `java --module-path ... --module ...` |
| Automatic module | JAR without explicit module descriptor placed on the module path | Uses automatic module name; integration step for JPMS |
| Multi-release JAR | Contains Java-version-specific classes under `META-INF/versions/N` | Used when a library must adapt to multiple Java levels |

A single JAR **can simultaneously** carry multiple properties; for instance, a modular JAR can also have a main class. Do not treat "executable" and "modular" as mutually exclusive file formats.

### 1.2. Current tools

| Tool | Purpose |
|---|---|
| `javac` | Compiles Java source into classes |
| `jar` | Creates, updates, lists, extracts, validates, and describes JARs |
| `java` | Launches classes, executable JARs, or modules |
| `jdeps` | Analyzes dependencies at class/package/module level |
| `jlink` | Creates custom runtime images from eligible modules |
| `jpackage` | Creates OS-specific application distribution packages |

To follow this lesson, you need **JDK 27** with `javac`, `jar`, and `java` on the command line. You can verify:

~~~shell
java --version
javac --version
jar --version
~~~

Examples assume you are at the project root directory and compilation commands run on JDK 27. If an application only uses features from an earlier Java level, choose `--release` accordingly per your product's support policy.

## 2. Sample project layout: source code and resources

Create a minimal application with the structure:

~~~text
hello-project/
├── src/
│   └── com/
│       └── example/
│           └── app/
│               └── Main.java
├── resources/
│   └── app/
│       └── banner.txt
├── build/
│   └── classes/         (generated after compile)
└── dist/                (holds output JARs)
~~~

File `src/com/example/app/Main.java`:

~~~java
package com.example.app;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public class Main {
    public static void main(String[] args) throws IOException {
        String name = args.length > 0 ? args[0] : "bạn";

        try (InputStream input = Main.class.getResourceAsStream(
                "/app/banner.txt")) {

            if (input == null) {
                throw new IOException(
                        "Thiếu tài nguyên /app/banner.txt"
                );
            }

            String banner = new String(
                    input.readAllBytes(),
                    StandardCharsets.UTF_8
            ).strip();

            System.out.println(banner + ", " + name + "!");
        }
    }
}
~~~

File `resources/app/banner.txt` (saved as UTF-8):

~~~text
Xin chào Java 27
~~~

In this example, `Main` only reads a small known resource. In real applications, do not call `readAllBytes()` on very large content or uncontrolled sources without size limits.

### 2.1. Why do class and resource paths need to match?

From the declaration:

~~~java
package com.example.app;
~~~

the compiled class must have the corresponding path:

~~~text
com/example/app/Main.class
~~~

This is independent of where the source file was stored when authored; the Java class loader locates classes by qualified name and the directory structure inside the class path or module.

Similarly, the call:

~~~java
Main.class.getResourceAsStream("/app/banner.txt")
~~~

looks for `app/banner.txt` at the **root of the resource path**, not relative to the OS working directory. Therefore, when creating the JAR, the `resources` directory must be packaged so its contents sit at the right location.

## 3. Compiling before creating a JAR

From the `hello-project` directory, create the two output directories:

**Linux/macOS:**

~~~shell
mkdir -p build/classes dist
~~~

**Windows PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force build/classes, dist
~~~

Compile with a complete single-line command (works in PowerShell, Bash, or Zsh):

~~~shell
javac --release 27 -encoding UTF-8 -d build/classes src/com/example/app/Main.java
~~~

Components:

- `--release 27`: targets Java 27 APIs, language rules, and class-file format.
- `-encoding UTF-8`: interprets source file contents as UTF-8.
- `-d build/classes`: places compiled classes in the destination directory, preserving package structure.

Expected result:

~~~text
build/classes/com/example/app/Main.class
~~~

### 3.1. Testing before packaging

On **Linux/macOS**, you can run with resources on the class path:

~~~shell
java --class-path "build/classes:resources" com.example.app.Main An
~~~

On **Windows PowerShell**:

~~~powershell
java --class-path "build/classes;resources" com.example.app.Main An
~~~

Output:

~~~text
Xin chào Java 27, An!
~~~

The separator for **multiple paths** on the class path is `:` on Linux/macOS and `;` on Windows. This is a difference in the **class path option**, not the syntax inside a JAR file.

If you try running with only `build/classes`, the program will fail to find `/app/banner.txt`. That is a missing resource on the class path, not a Java compilation error.

## 4. The `jar` tool and basic operations

`jar` is the JDK tool for creating and managing archives. Long-form options are generally easier to read and less error-prone than short-letter combinations.

| Task | Syntax |
|---|---|
| Create archive | `jar --create --file app.jar ...` |
| List contents | `jar --list --file app.jar` |
| Update | `jar --update --file app.jar ...` |
| Extract | `jar --extract --file app.jar ...` |
| Describe module | `jar --describe-module --file app.jar` |
| Validate archive structure | `jar --validate --file app.jar` |
| View help | `jar --help` |

Short options `-c`, `-t`, `-u`, `-x`, `-f` still exist, though these examples use long options to show tasks clearly.

### 4.1. Creating a basic library JAR

If you only want to package classes:

~~~shell
jar --create --file dist/hello-library.jar -C build/classes .
~~~

Meaning of `-C build/classes .`:

1. Temporarily change directory to `build/classes` as the root for packaged files.
2. Add all contents of that directory into the JAR.
3. Create entry names based on relative paths, e.g., `com/example/app/Main.class`.

Do not write:

~~~shell
# Avoid: easily puts the build/classes prefix inside the archive.
jar --create --file dist/wrong.jar build/classes
~~~

Because an archive built that way can contain:

~~~text
build/classes/com/example/app/Main.class
~~~

whereas the class loader expects:

~~~text
com/example/app/Main.class
~~~

### 4.2. Listing entries in a JAR

~~~shell
jar --list --file dist/hello-library.jar
~~~

Typical output includes:

~~~text
META-INF/
META-INF/MANIFEST.MF
com/
com/example/
com/example/app/
com/example/app/Main.class
~~~

`--list` inspects archive structure without requiring extraction.

### 4.3. Extracting into a controlled directory

On JDK 27:

~~~shell
jar --extract --file dist/hello-library.jar --dir extracted
~~~

When working with archives from untrusted sources, evaluate risks of path traversal, overwrites, entry counts, and ZIP bombs before automating extraction. `jar --validate` provides some structural checks, but **does not replace** security policies when handling untrusted content.

## 5. Creating an executable JAR with `--main-class`

Now create a JAR containing both classes and resources and declare the main class:

~~~shell
jar --create --file dist/hello.jar --main-class com.example.app.Main -C build/classes . -C resources .
~~~

In this command:

- `--create`: creates the JAR.
- `--file dist/hello.jar`: selects the output path.
- `--main-class com.example.app.Main`: declares the entry-point class.
- `-C build/classes .`: packages all classes under proper package paths.
- `-C resources .`: packages resource `app/banner.txt`.

List contents:

~~~shell
jar --list --file dist/hello.jar
~~~

Expected key entries:

~~~text
META-INF/
META-INF/MANIFEST.MF
com/example/app/Main.class
app/banner.txt
~~~

The order and presence of directory entries may vary; what matters is that class and resource names sit in the right locations.

### 5.1. Running an executable JAR

~~~shell
java -jar dist/hello.jar An
~~~

Output:

~~~text
Xin chào Java 27, An!
~~~

This is an **executable JAR** because the JAR has metadata pointing to an appropriate entry point and contains the classes/resources needed by the example.

**Arguments after the JAR name**, such as `An`, are passed into `main`'s `String[] args` array. JVM options should be placed before `-jar` when configuring the runtime:

~~~shell
java -Dapp.mode=demo -jar dist/hello.jar An
~~~

### 5.2. `Main-Class` must be the fully qualified class name

In the example:

~~~text
Main-Class: com.example.app.Main
~~~

Do not write:

~~~text
Main-Class: Main.class
Main-Class: com/example/app/Main.class
~~~

The value must be the **binary name of the class**, using dots to separate package components and omitting the `.class` extension.

For broad compatibility in the example, the entry point uses the traditional signature:

~~~java
public static void main(String[] args)
~~~

This remains a valid and clear way to define the entry point for Java 27 applications.

## 6. Manifest: metadata inside `META-INF/MANIFEST.MF`

The manifest is a metadata file stored in the archive at:

~~~text
META-INF/MANIFEST.MF
~~~

A manifest for `hello.jar` might contain:

~~~text
Manifest-Version: 1.0
Created-By: 27 (JDK)
Main-Class: com.example.app.Main

~~~

The `Created-By` line is just example metadata; the actual value generated by `jar` may vary and does not need to match the illustration.

### 6.1. Several important attributes

| Attribute | Meaning |
|---|---|
| `Manifest-Version` | Manifest format version, typically `1.0` |
| `Main-Class` | Entry-point class when running `java -jar` |
| `Class-Path` | Space-separated list of relative URLs to dependent libraries or directories on the class path |
| `Automatic-Module-Name` | Suggests the automatic module name if a descriptorless JAR is placed on the module path |
| `Multi-Release` | Marks a JAR as containing Java-level-specific classes/resources when set to `true` |
| `Implementation-Title` | Descriptive implementation title |
| `Implementation-Version` | Implementation version in metadata |
| `Implementation-Vendor` | Implementation vendor/publisher info |

These are not all attributes supported by the JAR specification. Purposes such as digital signing, service providers, and package sealing have their own rules.

### 6.2. Manifest syntax has its own rules

A manifest is **not** an ordinary `.properties` file, even though both contain name–value pairs.

A valid manifest requires attention to:

1. Use `Attribute-Name: value`, with a **space after the colon**.
2. `Manifest-Version: 1.0` should appear at the top of manually authored manifests.
3. The main section ends with **a blank line**.
4. Attribute names must not repeat within the same section.
5. Each physical line is at most **72 UTF-8 bytes**, not 72 Unicode characters.
6. When a long value wraps, continuation lines must begin with **a single space** per JAR manifest rules.

Example of a hand-written manifest for a program:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.app.Main

~~~

If creating the file manually, verify that the file actually ends attributes with a newline and has a blank line after the main section. Do not rely on how a text editor visually renders blank lines to infer byte contents; when in doubt, use the `java.util.jar.Manifest` API or an appropriate build tool to generate compliant metadata.

### 6.3. Warning about UTF-8 BOM and overly long lines

Manifests follow specific UTF-8 rules; authoring software must not prepend a **BOM** before `Manifest-Version`. An unwanted BOM can cause the parser to misread the first attribute name.

When an attribute value contains long text or Unicode characters, the 72-**byte** limit must be applied after UTF-8 encoding. Splitting strings by character count can be wrong for Vietnamese text and other multi-byte characters.

For manifests with many dynamic attributes, let the `jar` tool or build libraries handle valid formatting.

## 7. Specifying a custom manifest with `--manifest`

To control attributes, create an external manifest file first, e.g., `app.mf`:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.app.Main
Implementation-Title: Java 27 Greeting App
Implementation-Version: 1.0.0

~~~

Then run:

~~~shell
jar --create --file dist/hello-with-manifest.jar --manifest app.mf -C build/classes . -C resources .
~~~

Run:

~~~shell
java -jar dist/hello-with-manifest.jar An
~~~

When `--manifest app.mf` is used, `jar` adds/merges manifest metadata per its supported syntax. Do not directly insert an arbitrary `META-INF/MANIFEST.MF` file into the archive while also passing conflicting metadata options on the command line without checking the result.

### 7.1. When to choose `--main-class` vs. `--manifest`?

Use `--main-class` when you just need a quick executable JAR with an entry-point class:

~~~shell
jar --create --file dist/hello.jar --main-class com.example.app.Main -C build/classes . -C resources .
~~~

Use `--manifest` when you need to declare `Class-Path` or additional metadata:

~~~shell
jar --create --file dist/hello.jar --manifest app.mf -C build/classes . -C resources .
~~~

Normally, there is no need to declare `Main-Class` in both the CLI option and the manifest file simultaneously. A single consistent source of configuration is easier to verify and maintain.

## 8. Viewing and inspecting a packaged manifest

List the archive:

~~~shell
jar --list --file dist/hello.jar
~~~

Find the entry:

~~~text
META-INF/MANIFEST.MF
~~~

To inspect the contents, extract the manifest into a separate inspection directory:

~~~shell
jar --extract --file dist/hello.jar --dir inspection META-INF/MANIFEST.MF
~~~

Then open:

~~~text
inspection/META-INF/MANIFEST.MF
~~~

Avoid extracting directly into active source or build directories where overwriting could alter working files.

### 8.1. Reading a manifest with Java APIs

Java provides `java.util.jar.JarFile` and `java.util.jar.Manifest` to access metadata directly without extracting the entire JAR:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.jar.Attributes;
import java.util.jar.JarFile;
import java.util.jar.Manifest;

public class InspectManifest {
    public static void main(String[] args) throws IOException {
        Path jarPath = Path.of("dist/hello.jar");

        try (JarFile jar = new JarFile(jarPath.toFile())) {
            Manifest manifest = jar.getManifest();

            if (manifest == null) {
                System.out.println("JAR không có manifest");
                return;
            }

            Attributes attributes = manifest.getMainAttributes();

            String mainClass = attributes.getValue(
                    Attributes.Name.MAIN_CLASS
            );

            System.out.println("Main-Class = " + mainClass);
        }
    }
}
~~~

For JARs from untrusted sources, do not treat successfully reading a manifest as proof that the contents are safe. The manifest is metadata controlled by the archive creator.

### 8.2. Validating structure with `jar --validate`

JDK 27 supports:

~~~shell
jar --validate --file dist/hello.jar
~~~

This command performs documented structural/integrity checks, such as duplicate entry names, invalid entry paths, and consistency checks on certain multi-release JARs. It is **not** a digital signature verification, malware scan, or validation of the application's full runtime behavior.

## 9. How does `java -jar` work?

The command:

~~~shell
java -jar dist/hello.jar An
~~~

tells the Java launcher to read the JAR's manifest, look up `Main-Class`, and load the startup class under JAR launch mode.

Diagram:

~~~text
java -jar dist/hello.jar
             |
             v
    META-INF/MANIFEST.MF
             |
             v
   Main-Class: com.example.app.Main
             |
             v
   com/example/app/Main.class
             |
             v
      main(String[] args)
~~~

**Important:** running via `java -jar` is JAR-launch mode. It differs from using `-cp` and specifying the main class explicitly.

| Launch mode | Entry point selected by | Dependencies |
|---|---|---|
| `java -cp dist/hello.jar com.example.app.Main` | Class name after options | Supplied class path |
| `java -jar dist/hello.jar` | `Main-Class` in manifest | Specified JAR and `Class-Path` in manifest |
| `java --module-path dist/m.jar --module module.name` | Specified module and main class / descriptor | Module path and module graph |

### 9.1. Why does `-cp` not resolve dependencies when using `-jar`?

Per the Java launcher documentation, when `-jar` is used, the specified JAR becomes the sole source of user classes; other class path settings from `-cp` or the `CLASSPATH` environment variable are ignored in this mode.

For example, **do not expect**:

~~~shell
java -cp extra.jar -jar dist/hello.jar
~~~

to add `extra.jar` to the class path of an application launched with `-jar`.

If an executable JAR requires other libraries, valid strategies typically include:

- Declaring the libraries in the manifest's `Class-Path` using valid relative URLs.
- Running via `java -cp ... MainClass` instead of `-jar`.
- Using a build tool to produce an application package with all dependencies in a proper structure.
- For modular applications, using the module path and `java --module ...` per the module graph.
- When a user-friendly deployment bundle is desired, considering `jpackage` or an appropriate runtime image.

Do not confuse an `app.jar` containing **`dependency.jar` files nested inside it** with those dependency classes being loaded automatically. The standard Java launcher does not treat ordinary nested JARs as part of the class path.

## 10. Manifest `Class-Path`: declaring library dependencies

`Class-Path` in the manifest lists relative URLs to dependent JARs or resource directories.

Example application distribution layout:

~~~text
dist/
├── app.jar
└── lib/
    ├── greetings.jar
    └── more-utils.jar
~~~

Manifest of `dist/app.jar`:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.cli.Runner
Class-Path: lib/greetings.jar lib/more-utils.jar

~~~

Meaning:

- Multiple values are separated by **spaces** in the manifest, not `:` or `;` as on the command-line class path.
- Paths are URLs **relative to the directory containing the JAR itself**, here `dist/app.jar`.
- Both `dist/lib/greetings.jar` and `dist/lib/more-utils.jar` must be present at runtime.
- `Class-Path` does not download dependencies from Maven Central, nor does it define versions or resolve dependencies automatically.

To follow the rules properly, avoid absolute paths or paths pointing outside the valid scope of manifest `Class-Path`. Placing libraries in a `lib/` directory alongside the application is a straightforward layout.

### 10.1. Complete example: two JARs linked via manifest

Project layout:

~~~text
with-dependency/
├── src/
│   └── com/
│       └── example/
│           ├── lib/
│           │   └── Greeter.java
│           └── cli/
│               └── Runner.java
├── app.mf
├── build/
│   ├── lib/
│   └── app/
└── dist/
    ├── app.jar
    └── lib/
        └── greeter.jar
~~~

File `src/com/example/lib/Greeter.java`:

~~~java
package com.example.lib;

public final class Greeter {
    private Greeter() {
    }

    public static String hello(String name) {
        return "Xin chào, " + name + "!";
    }
}
~~~

File `src/com/example/cli/Runner.java`:

~~~java
package com.example.cli;

import com.example.lib.Greeter;

public class Runner {
    public static void main(String[] args) {
        String who = args.length > 0 ? args[0] : "Java";
        System.out.println(Greeter.hello(who));
    }
}
~~~

File `app.mf`:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.cli.Runner
Class-Path: lib/greeter.jar

~~~

Create output directories.

**Linux/macOS:**

~~~shell
mkdir -p build/lib build/app dist/lib
~~~

**Windows PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force build/lib, build/app, dist/lib
~~~

Compile the library:

~~~shell
javac --release 27 -encoding UTF-8 -d build/lib src/com/example/lib/Greeter.java
~~~

Package the library:

~~~shell
jar --create --file dist/lib/greeter.jar -C build/lib .
~~~

Compile the application with the library on the class path:

~~~shell
javac --release 27 -encoding UTF-8 --class-path dist/lib/greeter.jar -d build/app src/com/example/cli/Runner.java
~~~

Package the application using the manifest:

~~~shell
jar --create --file dist/app.jar --manifest app.mf -C build/app .
~~~

Run:

~~~shell
java -jar dist/app.jar An
~~~

Expected output:

~~~text
Xin chào, An!
~~~

If you delete or move `dist/lib/greeter.jar` while keeping `app.jar`, the program can throw `NoClassDefFoundError` when accessing `Greeter`. Therefore, **an executable JAR is not always a single self-contained file you can copy anywhere on its own**.

### 10.2. Running with explicit class path instead of manifest `Class-Path`

You can omit `Class-Path` in the manifest and pass `-cp` explicitly at launch.

Linux/macOS:

~~~shell
java -cp "dist/app.jar:dist/lib/greeter.jar" com.example.cli.Runner An
~~~

Windows PowerShell:

~~~powershell
java -cp "dist/app.jar;dist/lib/greeter.jar" com.example.cli.Runner An
~~~

In this case, `Main-Class` is no longer required because the entry-point class name is passed directly after `-cp`.

## 11. Thin JAR, fat JAR, and packaging dependencies

When an application uses multiple libraries, you must choose a distribution model.

### 11.1. Thin JAR

A **thin JAR** contains only the application's own classes and resources, keeping dependencies as separate JARs.

~~~text
release/
├── app.jar
└── lib/
    ├── library-a.jar
    ├── library-b.jar
    └── library-c.jar
~~~

Advantages:

- Easy to inspect and swap dependencies independently.
- Clear components, easy to audit licenses and provenance.
- Does not merge identically named resources from multiple dependencies.

Limitations:

- Must carry the entire distribution directory tree.
- Must configure the class path or manifest `Class-Path` accurately.

### 11.2. Uber JAR / shaded JAR

An **uber JAR** or **shaded JAR** typically combines the application's classes and resources together with its dependencies in a single archive for convenience.

However, merely running:

~~~shell
jar --create --file app.jar lib/a.jar lib/b.jar
~~~

**does not** turn those two libraries into classes the Java launcher can load directly; that command simply stores `a.jar` and `b.jar` as entries inside the archive.

To create an executable archive with dependencies, a build system generally needs to merge classes/resources and resolve conflicts:

- Multiple libraries sharing the same `META-INF/services/...` paths.
- Legacy dependency manifests or signature files.
- Colliding class names or conflicting packages.
- Required licenses and metadata that must be preserved.
- Colliding configuration/resource filenames and precedence order.
- Runtime dependency scopes actually needed at execution time.

For real projects, use an appropriate Maven/Gradle packaging plugin rather than manually unpacking and arbitrarily merging JARs. The fat/uber/shaded JAR concept is a distribution convention, **not a distinct JAR format defined by the JDK**.

### 11.3. Nested JARs and custom launchers

Some frameworks distribute executable archives containing nested library JARs and use a custom launcher or class loader to read those nested JARs.

Do not take one framework's archive structure and assume **every** `java -jar` command natively supports nested JARs. Support depends on how the launcher and framework are implemented.

## 12. Resources in a JAR: must match the class path

For `Main.class.getResourceAsStream("/app/banner.txt")`, the resource must exist as entry:

~~~text
app/banner.txt
~~~

Correct packaging command:

~~~shell
jar --create --file dist/hello.jar --main-class com.example.app.Main -C build/classes . -C resources .
~~~

If you omit `-C resources .`:

~~~shell
jar --create --file dist/without-resource.jar --main-class com.example.app.Main -C build/classes .
~~~

the application will throw an exception because the resource does not exist.

### 12.1. Distinguishing resource lookups from files on disk

The code:

~~~java
Path.of("app/banner.txt")
~~~

creates a path **on the operating system's filesystem** relative to the working directory; it does not automatically point to a resource inside the JAR.

By contrast:

~~~java
Main.class.getResourceAsStream("/app/banner.txt")
~~~

accesses the resource through the class/resource loading mechanism.

When running from a JAR, a resource URL may use the `jar:` scheme; do not assume it can be converted directly into a `Path` on the default filesystem.

If you need filesystem-like operations inside an archive, Java has the ZIP FileSystem Provider, though using it is a separate design choice. For bundled configuration/text files, `getResourceAsStream` is typically appropriate.

### 12.2. Relative vs. absolute rules for `getResourceAsStream`

~~~java
Main.class.getResourceAsStream("local.txt");
~~~

searches for `local.txt` relative to package `com.example.app`.

~~~java
Main.class.getResourceAsStream("/app/banner.txt");
~~~

searches for `app/banner.txt` from the resource root on a normal class path.

In a named module, accessing resources via class loaders and `Class.getResourceAsStream` is also subject to module encapsulation rules for resources inside packages. When packaging modular applications, consult the corresponding API's resource lookup contract and test access patterns instead of assuming all resources are always open.

## 13. Updating an existing JAR

The `jar` tool supports updating an archive.

For example, after editing `resources/app/banner.txt`, to replace the entry:

~~~shell
jar --update --file dist/hello.jar -C resources app/banner.txt
~~~

With `-C resources app/banner.txt`, the entry is updated under the relative name `app/banner.txt`. Do not accidentally store the entry as `resources/app/banner.txt`, or the program's `/app/banner.txt` lookup will fail.

After updating:

~~~shell
jar --list --file dist/hello.jar
jar --validate --file dist/hello.jar
java -jar dist/hello.jar An
~~~

### 13.1. When should you avoid updating an archive in place?

For official releases, many systems follow a pipeline:

1. Recompile from an identified source revision.
2. Package a fresh JAR.
3. Run tests and dependency checks.
4. Compute checksums/digital signatures and publish the verified artifact.

Modifying a signed JAR or released artifact in place can break signatures, invalidate checksums, or cause contents to diverge from source code and build pipelines.

In strict deployment environments, it is usually better to **rebuild** and produce a new release artifact rather than patching a JAR directly in production.

## 14. JARs and the Java Platform Module System (JPMS)

Java supports the module model for declaring module names, dependencies, and package accessibility.

Key distinctions:

- **JAR without `module-info.class`**: an ordinary JAR on the class path; when placed on the module path, it can become an **automatic module**.
- **JAR with `module-info.class` at root**: a **modular JAR**; when placed on the module path, it is treated as an explicit named module.
- **JAR with modular metadata placed on the class path**: its code operates under class-path rules and does not become an explicit named module just because `module-info.class` is inside.

Manifest `Main-Class` and module descriptors solve related yet distinct problems. Do not treat `Automatic-Module-Name` as a complete replacement for `module-info.java`.

### 14.1. Example creating a modular JAR

Layout:

~~~text
modular-demo/
└── modsrc/
    └── com.example.greeting/
        ├── module-info.java
        └── com/
            └── example/
                └── greeting/
                    └── Main.java
~~~

File `modsrc/com.example.greeting/module-info.java`:

~~~java
module com.example.greeting {
}
~~~

This module declares no dependencies beyond `java.base`. Types in `java.base` are read by Java modules by default.

File `modsrc/com.example.greeting/com/example/greeting/Main.java`:

~~~java
package com.example.greeting;

public class Main {
    public static void main(String[] args) {
        System.out.println("Xin chào từ modular JAR!");
    }
}
~~~

Create target directories.

Linux/macOS:

~~~shell
mkdir -p build/mods/com.example.greeting dist
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/mods/com.example.greeting, dist
~~~

Compile:

~~~shell
javac --release 27 -encoding UTF-8 -d build/mods/com.example.greeting modsrc/com.example.greeting/module-info.java modsrc/com.example.greeting/com/example/greeting/Main.java
~~~

Create the modular JAR while declaring the main class in module metadata:

~~~shell
jar --create --file dist/com.example.greeting.jar --main-class com.example.greeting.Main -C build/mods/com.example.greeting .
~~~

Inspect:

~~~shell
jar --describe-module --file dist/com.example.greeting.jar
~~~

This command shows the explicit module `com.example.greeting` and its primary metadata.

Launch via the **module path**:

~~~shell
java --module-path dist/com.example.greeting.jar --module com.example.greeting
~~~

Output:

~~~text
Xin chào từ modular JAR!
~~~

You can also specify the entry-point class explicitly if needed:

~~~shell
java --module-path dist/com.example.greeting.jar --module com.example.greeting/com.example.greeting.Main
~~~

This is module-launch mode, distinct from `java -jar`. When using `java -jar`, the archive's entry point must be declared as the launcher expects via manifest `Main-Class`; whereas `java --module` can use the main class recorded in the module descriptor.

### 14.2. Is `exports` needed in `module-info.java`?

An application that only has a main class and provides no API to other modules does not necessarily need to `exports` the package containing its main class.

For a modular JAR library providing an API to other modules, you must export the packages meant to be consumed:

~~~java
module com.example.library {
    exports com.example.library.api;
}
~~~

Another module wanting to access that API can declare `requires com.example.library;`, once the modules are placed appropriately on the module path.

`exports` does not make every class in the module public, and `opens` (for reflective access) has a different meaning. Do not use `opens` broadly just to work around missing class-packaging structure.

## 15. `Automatic-Module-Name` and JAR naming

A JAR without a module descriptor can be used on the module path as an **automatic module**.

To make the automatic module name stable and deliberate, set it in the manifest:

~~~text
Manifest-Version: 1.0
Automatic-Module-Name: com.example.greeter

~~~

When such a JAR lacks `module-info.class` and is placed on the module path, this name takes precedence under automatic module rules.

Without `Automatic-Module-Name`, the automatic module name can be derived from the JAR filename by module finder rules. Do not rely on derived names if the library may be renamed or artifact versioning can shift.

`Automatic-Module-Name` **does not** declare `requires`, `exports`, or explicit service bindings like a module descriptor. If clear module boundaries are needed, create `module-info.java` and publish a proper modular JAR.

## 16. Multi-release JARs: an option when supporting multiple Java levels

A **multi-release JAR** allows a single JAR to provide class/resource versions tailored to multiple Java levels.

General structure:

~~~text
library.jar
├── META-INF/
│   ├── MANIFEST.MF
│   └── versions/
│       └── 21/
│           └── com/example/lib/Feature.class
└── com/example/lib/Feature.class
~~~

Manifest includes:

~~~text
Multi-Release: true
~~~

When running on a compatible Java runtime, the runtime selects the highest class version not exceeding the current Java version, according to the ordering and rules of the JAR specification.

JDK `jar` supports `--release N` when packaging classes for specific Java versions:

~~~shell
jar --create --file dist/lib-mr.jar -C build/base . --release 21 -C build/java21 .
~~~

This command only makes sense when `build/base` and `build/java21` already contain classes compiled with appropriate `--release` targets and compatible API designs. Higher-version classes must satisfy the API compatibility rules required by the JAR specification.

**A multi-release JAR is unnecessary** if the project runs solely on Java 27 and does not have to be distributed broadly for older Java releases. Avoid adding packaging complexity without a multi-runtime requirement.

## 17. JAR version and runtime compatibility

Two concepts are easily confused:

- **Artifact/library version**, such as `1.2.3` in build metadata or the manifest.
- **Class file and target Java API version**, which determines which runtimes can load and execute the classes.

Example:

~~~shell
javac --release 27 -d build/classes src/com/example/app/Main.java
~~~

produces classes targeting Java 27. An older Java runtime may throw `UnsupportedClassVersionError` when encountering classes whose bytecode version exceeds what it supports.

Conversely:

~~~text
Implementation-Version: 1.2.3
~~~

merely records an implementation version in metadata; this value **does not make bytecode compatible** with older runtimes.

If you must support multiple JDK levels, define the minimum requirement, compile with the corresponding `--release`, verify compatible dependencies, and test on the supported runtimes.

## 18. Reproducible builds and artifact integrity

A JAR must not only "work on the author's machine." Before releasing, verify its contents and provenance.

### 18.1. Minimum verification rules

After creating a JAR:

~~~shell
jar --list --file dist/hello.jar
jar --validate --file dist/hello.jar
java -jar dist/hello.jar An
~~~

Verify:

1. `META-INF/MANIFEST.MF` exists and has the correct `Main-Class`.
2. The entry-point class sits in the right package path.
3. Resources are packaged at the paths used by `getResourceAsStream`.
4. Dependencies are actually present on the class path/module path per launch mode.
5. The application runs on the released/supported runtime.
6. No duplicate entry names or abnormal archive names exist.
7. Output files are built from controlled source revisions and dependency versions.

### 18.2. Timestamps and reproducible builds

When creating archives, entry timestamps and ordering/compression can affect output bytes. The `jar` tool supports `--date` to specify a timestamp for entries during creation or update:

~~~shell
jar --create --date=2026-11-01T00:00:00Z --file dist/hello.jar --main-class com.example.app.Main -C build/classes . -C resources .
~~~

This is **only one factor** supporting reproducibility. Producing byte-identical artifacts across machines also requires pinning JDK versions, dependencies, class/resource generation, metadata, and build tools. Do not claim that merely setting `--date` guarantees identical checksums across every build.

### 18.3. JARs and digital signatures

A JAR can contain signature entries under `META-INF`. Digital signatures authenticate provenance and integrity under the corresponding signing mechanism, which is **different** from merely checking ZIP structure or running `jar --validate`.

If distribution requires verifiable artifacts, establish proper signing and verification processes and protect signing keys. When updating entries inside a signed JAR, re-sign the artifact per release procedures; do not assume old signatures remain valid.

## 19. Common errors when creating executable JARs

| Symptom | Common cause | Fix |
|---|---|---|
| `no main manifest attribute, in app.jar` | Missing `Main-Class` in manifest | Rebuild with `--main-class` or valid manifest |
| `Could not find or load main class ...` | Wrong class name, missing class, wrong package structure | Check `jar --list` and `Main-Class` name |
| `ClassNotFoundException` or `NoClassDefFoundError` | Missing dependency on runtime class path | Place libraries properly, configure `Class-Path`, or use module path |
| Resource returns `null` | Resource not packaged or wrong path | Add `-C resources .`, verify entry path |
| `UnsupportedClassVersionError` | Running classes built for a newer Java version than the runtime | Pick compatible runtime or compile with appropriate `--release` |
| Running with `-jar` ignores `-cp` | `-jar` mode ignores class path provided by `-cp` | Use manifest `Class-Path` or `java -cp ... MainClass` |
| Manifest has `Main-Class` yet JVM fails to read it | Wrong name/encoding/manifest syntax or missing trailing newline | Inspect actual manifest and generate via standard tools |
| JAR lacks resources even though `build/classes` has classes | Resources were not copied/packaged into archive | Add resource root to `jar` command |
| `InvalidModuleDescriptorException` | Invalid module descriptor/package/module graph | Inspect `module-info.java`, recompile, and repackage |
| `FindException` when running module | Module or dependency not found on module path | Check `--module-path` and `jar --describe-module` |
| Runtime lacks compatible Java | Target machine missing runtime, incompatible JDK/JRE | Document runtime requirements or package via `jpackage`/`jlink` |
| JAR works on dev machine but fails elsewhere | Missing library, resource, runtime option, or OS difference | Test distribution bundle as an independent unit |
| JAR contains nested library JARs yet fails to load classes | Nested JARs are not automatically on the class path | Use a dedicated launcher, thin JAR, or proper uber JAR |
| `jar --validate` reports error | Abnormal entry, duplicate name, or multi-release issue | Identify root cause and rebuild artifact |

### 19.1. Quick debugging workflow

When `java -jar app.jar` fails, check in sequence:

~~~text
Can the JAR be opened?
    |
    v
jar --list --file app.jar
    |
    v
Does META-INF/MANIFEST.MF exist?
    |
    v
Does Main-Class have the exact full name?
    |
    v
Is the corresponding class inside the archive?
    |
    v
Are resources and dependencies available?
    |
    v
Does the runtime support the classes/APIs?
    |
    v
Run with java -jar and read the actual stack trace
~~~

Prefer fixing the root cause according to the packaging model, rather than randomly adding class path entries or bypassing JDK checks.

## 20. Choosing an appropriate distribution model

| Requirement | Appropriate approach |
|---|---|
| Small library for other applications | Library JAR with clear API/packages |
| Simple CLI with no external dependencies | Executable JAR using `jar --main-class` |
| CLI needing a few dependent JARs | Thin JAR + manifest `Class-Path` or explicit class path |
| Want one artifact containing app and dependency classes | Uber/shaded JAR via an appropriate build plugin |
| Application with JPMS dependencies | Modular JAR and `java --module-path --module` |
| Want a bundle with an embedded runtime | `jlink` / `jpackage` depending on application type |
| Library needing to run on multiple JDK versions | Appropriate `--release`; multi-release JAR if truly required |
| Need verifiable distribution | Control dependencies, checksums, and digital signatures per release policy |

**Core takeaway:** An executable JAR only solves selecting the startup class. Supplying the runtime, dependency libraries, configuration, resources, OS permissions, and version control still must be designed deliberately.

## 21. Practice exercises

### Exercise 1: Create a library JAR

From the `hello-project` example:

1. Compile classes into `build/classes`.
2. Create `dist/hello-library.jar` **without** a main class.
3. List contents and confirm `com/example/app/Main.class` exists.
4. Run using `java -cp ... com.example.app.Main` with resources on the class path.

**Question:** Why can `java -jar dist/hello-library.jar` not run if the manifest has no `Main-Class`?

### Exercise 2: Create an executable JAR

1. Package the classes and `app/banner.txt` into a JAR.
2. Specify `--main-class com.example.app.Main`.
3. Run `java -jar dist/hello.jar An`.
4. Edit the resource contents, repackage, and observe the output.

**Question:** If the JAR contains classes without `banner.txt`, does the error occur at compile time or runtime? Why?

### Exercise 3: Dependencies outside the JAR

1. Create `greeter.jar` as in the `Class-Path` section example.
2. Compile `Runner` with `--class-path`.
3. Package `app.jar` and declare `Class-Path: lib/greeter.jar`.
4. Run and verify output.
5. Rename or temporarily move the dependency library and observe the error.

**Question:** When switching to `java -cp ... com.example.cli.Runner`, is the `Main-Class` value in the manifest still used to pick the entry point?

### Exercise 4: Modular JAR

1. Create `module-info.java` and class `Main`.
2. Compile and create a modular JAR.
3. Run `jar --describe-module` to inspect metadata.
4. Run `java --module-path ... --module ...`.

**Question:** What is the difference between `Main-Class` in a manifest and a main class recorded for a module? By what mechanism can a JAR without `module-info.class` appear on the module path?

## 22. Pre-release JAR checklist

- [ ] JAR contains classes at the correct package paths.
- [ ] Resources are packaged at the paths expected by Java code.
- [ ] `Main-Class` entry point is accurate if distributing an executable JAR for `-jar`.
- [ ] Manifest is properly formatted, has a trailing newline, and has no encoding errors.
- [ ] Dependencies are completely supplied, not accidentally relying on the dev machine.
- [ ] `-jar`, `-cp`, and `--module-path` are clearly distinguished.
- [ ] If a modular JAR, `module-info.class` is in place with accurate metadata.
- [ ] If supporting multiple runtimes, `--release` and compatible dependencies are configured.
- [ ] Archive has been checked with `jar --list` and `jar --validate`.
- [ ] Tested on an environment matching the target machine.
- [ ] Artifact versions, dependency information, and provenance are controlled.
- [ ] Signature/checksum verification strategy exists if required by release scope.

## 23. Summary

- **A JAR is a ZIP archive for packaging Java classes, resources, and metadata.**
- `jar --create --file ... -C directory .` packages classes under the proper package directory structure.
- `--main-class` creates an executable JAR; `java -jar` relies on manifest `Main-Class` to launch.
- The manifest resides at `META-INF/MANIFEST.MF` and has its own syntax, including continuation lines and a 72-UTF-8-byte line limit.
- Manifest `Class-Path` references dependent libraries via relative URLs and does not download dependencies automatically.
- When running `java -jar`, do not expect `-cp` to add application dependencies; pick an appropriate class-path strategy.
- **Library JAR, executable JAR, and modular JAR** are overlapping concepts rather than mutually exclusive ones.
- `module-info.class` defines an explicit module; `Automatic-Module-Name` only names an automatic module when appropriate.
- Do not mistake a nested JAR for a dependency automatically loaded by the Java launcher.
- Ensure bytecode, resources, and dependencies match supported runtimes.
- Verify and release JARs as reproducible, provenance-tracked, and tested artifacts.

## Official Java SE 27 documentation

- [The jar Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html)
- [The java Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [The javac Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [JAR File Specification — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/jar/jar.html)
- [JarFile API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/jar/JarFile.html)
- [Manifest API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/jar/Manifest.html)
- [Module System — java.lang.Module API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html)
- [The jdeps Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html)
- [The jlink Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html)
- [The jpackage Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html)
