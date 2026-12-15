# Modular vs. Class-Path Application Inputs When Packaging with jpackage

## Objectives

`jpackage` is a JDK tool for creating an **application image** or installer package for a target operating system. To package successfully, you first need to know whether the application launches via the **class path** or the **Java Platform Module System (JPMS)**. Both styles can use `.jar` files, but **how inputs, entry points, and dependencies are specified differs**.

After this lesson, you will be able to:

- Identify a class-path application without `module-info.class` and an explicit named module with `module-info.class`.
- Correctly use `--input`, `--main-jar`, and `--main-class` for non-modular applications; and `--module-path` and `--module` for modular applications.
- Prepare a JAR or module from Java source before packaging; test-run with `java -jar` or `java --module`.
- Understand why `--main-jar` and `--module` **cannot both be specified** as the entry point; and when `--module-path` is still useful for a class-path application.
- Distinguish the source directory `--input`, the output directory `--dest`, and the Java runtime created by `jlink`.
- Verify the presence and loadability of dependency libraries, resources, module providers, and JNI.
- Build and run two application image examples on modern Java.

**Versions:** `jpackage` was incubated in Java 14 (JEP 343) and became an official, production-ready tool starting in **Java 16** (JEP 392). This content uses **current Java 17+ syntax**, without the old incubator module or `--enable-preview`. Examples were compiled with `javac --release 17`, packaged, and run via launchers using JDK 24's `jpackage` on Windows. Option choices were also cross-checked against Oracle JDK 25 documentation.

## 1. What Are the Actual Inputs to jpackage?

`jpackage` generally **does not take a `.java` file and build the entire project itself**. Before packaging, you have already compiled the code with `javac` or a build tool (Maven/Gradle), producing JARs, modular JARs, or a compiled module tree.

~~~text
Java Source Code
   |
   v
javac / Maven / Gradle
   |
   +-- executable classpath JAR
   |       |
   |       v
   |  --input <directory> --main-jar <jar>
   |       |
   |       v
   |    jpackage
   |
   +-- explicit named module
           |
           v
      --module-path <modules> --module <name[/Main]>
           |
           v
         jpackage
              |
              v
    Application image (launcher + Java runtime + app)
              |
              v
      Native installer (if needed)
~~~

Using `--type app-image` first is very helpful because you can **open the generated launcher and test it** without installing a native installer. Packages such as `exe`/`msi` (Windows), `dmg`/`pkg` (macOS), and `deb`/`rpm` (Linux) are OS-dependent. **jpackage does not cross-build native installers for another operating system**: you must build and test on the appropriate platform.

## 2. Distinguishing Class Path and Module Path

### 2.1. Class-Path Application (Non-Modular)

An application JAR without `module-info.class` is typically run via `java -jar app.jar` or `java -cp ... pkg.Main`. These classes belong to the **unnamed module** when loaded from the class path. Basic packaging command:

~~~bash
jpackage --type app-image \
  --name ClassicHello \
  --input input/classic \
  --main-jar classic.jar \
  --dest images
~~~

Explanation:

- `--input input/classic` specifies the **directory containing the application payload** to be packaged.
- `--main-jar classic.jar` specifies the main JAR, resolved **relative to the `--input` directory**.
- `--main-class pkg.Main` is only needed when the entry point cannot be read from `Main-Class` in the JAR's manifest; it can also be specified explicitly if desired.
- `--dest images` is where **the output is placed**, not where input JARs are read from.
- `--name ClassicHello` is the application/launcher name, not a Java module name.

If the JAR is located at `input/classic/lib/classic.jar`, the correct value is `--main-jar lib/classic.jar`. Do not pass a path outside `--input` as the main JAR and expect the tool to copy it into the image automatically.

### 2.2. Modular Application (Explicit Named Module)

A true modular application has a `module-info.java` file compiled into `module-info.class`. The module has its **own name** and can declare dependencies with `requires` and access rules with `exports`/`opens`.

~~~bash
jpackage --type app-image \
  --name ModuleHello \
  --module-path mods \
  --module demo.mod/demo.mod.Main \
  --dest images
~~~

- `--module-path mods` specifies where **named modules** (such as modular JARs) are located.
- `--module demo.mod/demo.mod.Main` specifies the **main module** `demo.mod` and **main class** `demo.mod.Main`.
- If the main module already contains metadata declaring the main class, you can use `--module demo.mod`.
- Do not specify `--main-jar` for the same entry point; the application uses the **module launcher**.

**Key point:** A JAR does not become an explicit module merely by placing it in `mods` or on the module path. Always inspect the actual descriptor, especially when libraries are automatic modules.

### 2.3. Comparison Table

| Aspect | Class-Path Application | Modular Application |
|---|---|---|
| Entry point | Main JAR | Main named module |
| Option deciding launch mode | `--main-jar` | `--module` |
| Primary input | `--input` | `--module-path` |
| Main class | Manifest `Main-Class` or `--main-class` | `--module name/class` or main class in module metadata |
| Pre-packaging verification | `java -jar app.jar` | `java --module-path mods --module name/class` |
| Module descriptor | Not required | Has `module-info.class` for an explicit module |
| Dependencies | Class path and required JARs | `requires`, module graph, and named modules |
| Final output | App image/native installer | App image/native installer |

**Do not dismiss the class path as obsolete.** `jpackage` officially supports both modes. Choose based on your application structure and the libraries you use.

## 3. Rules for Choosing Options

| Option | Meaning | Warning |
|---|---|---|
| `--input` / `-i` | Directory of application files copied into the image | Every file in the input directory is packaged; exclude secrets/unneeded files |
| `--main-jar` | JAR containing the main class of a non-modular app | Path relative to `--input` |
| `--main-class` | Startup class name | In `jpackage`, only used with `--main-jar` |
| `--module-path` / `-p` | Path to search for modules during resolution/linking | Can contain directories or modular JARs; path separator is OS-dependent |
| `--module` / `-m` | Main module, with optional main class after `/` | Do not use simultaneously with `--main-jar` |
| `--name` | App/launcher name | Not a module name |
| `--type app-image` | Creates an app image before creating an installer | Easy to test the launcher and runtime |
| `--dest` | Output directory | Different from `--input` |
| `--add-modules` | Adds modules to the jlink-created runtime | Only add when genuinely required |
| `--runtime-image` | Uses a pre-built runtime image | You must ensure it has all needed modules and matches OS/CPU |
| `--java-options` | Passes options to the JVM when the launcher runs | Distinct from app `--arguments` |
| `--arguments` | Default arguments for `main(String[] args)` | Can be overridden by user arguments |
| `--verbose` | Displays detailed packaging logs | Useful for troubleshooting |

**Two commonly confused rules:**

1. **`--module` and `--main-jar` are mutually exclusive.** You cannot use both in the same command to select two main applications.
2. **`--module-path` is not only meaningful when using `--module`.** An app using `--main-jar` can still specify a module path to assist `jlink` when building the runtime; doing so **does not turn the application into a modular launcher**.

Similarly, `--input` is where the payload comes from; using `--input` does not declare a module. For a modular launcher, the main module is still determined by `--module`.

## 4. Practice A: Creating a Class-Path JAR and Packaging It

### Step A1. Write the Source Code

File **`src-classic/demo/classic/Main.java`**:

~~~java
package demo.classic;

public final class Main {
    public static void main(String[] args) {
        System.out.println("launch=classpath");
        System.out.println("message=hello from JAR");
    }
}
~~~

This is a minimal standalone program. **There is no `module-info.java`**.

### Step A2. Compile and Create the Executable JAR

The following commands use **Bash** terminal syntax on Linux/macOS. On Windows, create the directories using PowerShell and run the corresponding `javac`/`jar` commands; trailing `\` in Bash is not PowerShell's line-continuation character.

~~~bash
mkdir -p build/classic-classes input/classic images

javac --release 17 -encoding UTF-8 \
  -d build/classic-classes \
  src-classic/demo/classic/Main.java

jar --create \
  --file input/classic/classic.jar \
  --main-class demo.classic.Main \
  -C build/classic-classes .
~~~

The `--main-class` option on the **`jar` command** writes `Main-Class` to the manifest. It is not an application launch command. Test the JAR:

~~~bash
java -jar input/classic/classic.jar
~~~

Output:

~~~text
launch=classpath
message=hello from JAR
~~~

### Step A3. Package the App Image

~~~bash
jpackage --type app-image \
  --name ClassicHello \
  --input input/classic \
  --main-jar classic.jar \
  --dest images
~~~

Because the JAR has `Main-Class` in its manifest, `--main-class` is not needed in `jpackage`. If the JAR lacks that entry, declare it explicitly:

~~~bash
jpackage --type app-image \
  --name ClassicHello \
  --input input/classic \
  --main-jar classic.jar \
  --main-class demo.classic.Main \
  --dest another-output
~~~

These two commands are **two alternative approaches**, not meant to overwrite the same output. If an app image with the same name already exists in `--dest`, the tool may refuse because the destination exists.

**Verify the packaged launcher** per platform:

~~~text
Windows: images\ClassicHello\ClassicHello.exe
Linux:   images/ClassicHello/bin/ClassicHello
macOS:   images/ClassicHello.app/Contents/MacOS/ClassicHello
~~~

Console applications on Windows need `--win-console` added to the `jpackage` command to see interactive stdout in a console. `--win-console` is **Windows-only**; do not use it on Linux/macOS.

**Actual test:** After using `--win-console` on Windows, the launcher from the image printed the exact same two lines `launch=classpath` and `message=hello from JAR` as running `java -jar` before packaging.

## 5. Practice B: Creating an Explicit Module and Packaging It

### Step B1. Prepare the Two Files

Source tree:

~~~text
src-mod/
    module-info.java
    demo/
        mod/
            Main.java
~~~

File **`src-mod/module-info.java`**:

~~~java
module demo.mod {
}
~~~

File **`src-mod/demo/mod/Main.java`**:

~~~java
package demo.mod;

public final class Main {
    public static void main(String[] args) {
        System.out.println("launch=module");
        System.out.println("message=hello from module");
    }
}
~~~

`demo.mod` is the **named module** name. You do not need `requires java.base;` because every module implicitly reads `java.base`. The example has no public API to export, so an empty module descriptor is valid.

### Step B2. Compile and Create the Modular JAR

~~~bash
mkdir -p build/mod-classes mods images

javac --release 17 -encoding UTF-8 \
  -d build/mod-classes \
  src-mod/module-info.java \
  src-mod/demo/mod/Main.java

jar --create \
  --file mods/demo.mod.jar \
  --main-class demo.mod.Main \
  -C build/mod-classes .
~~~

The resulting JAR contains **`module-info.class`** and main-class metadata. Inspect with:

~~~bash
jar --describe-module --file mods/demo.mod.jar
jar --list --file mods/demo.mod.jar
~~~

`jar --describe-module` displays module information, while `jar --list` shows the classes inside the file. A JAR can still be just an **automatic module** even if tools print a module name; therefore, check whether a **real descriptor** exists.

Test-run from the module path:

~~~bash
java --module-path mods \
  --module demo.mod/demo.mod.Main
~~~

Output:

~~~text
launch=module
message=hello from module
~~~

### Step B3. Package the App Image for the Module

~~~bash
jpackage --type app-image \
  --name ModuleHello \
  --module-path mods \
  --module demo.mod/demo.mod.Main \
  --dest images
~~~

If the modular JAR already records the main class, `--module demo.mod` can be used; however, the explicit `module/mainClass` syntax is usually clearer when learning or debugging.

Do not pass `--main-jar` or a separate `--main-class` in modular mode. To change the main class, specify it after `/` in `--module`.

**Actual test:** On Windows, after creating the image with `--win-console`, the launcher `ModuleHello.exe` printed the exact same two lines `launch=module` and `message=hello from module`.

## 6. Application and Module Dependencies: Ensuring All Data Is in the Image

### 6.1. Class-Path Application with Multiple JARs

For example, an application depending on `helper.jar`:

~~~text
input/classic/
    classic.jar
    lib/
        helper.jar
~~~

`jpackage --input input/classic` **copies the contents of the input directory** into the app image. However, **a JAR appearing inside the image does not prove the JVM launcher can load it**. You must still verify that the classpath, manifest `Class-Path`, launcher configuration, or actual build layout lets the code locate `helper.jar`.

With fat/uber JARs or Spring Boot-style JARs containing nested JARs and custom loaders, do not assume `jpackage` handles every such structure like a flat executable JAR. Verify the JAR entry point, launcher configuration, and test the **launcher after packaging**.

### 6.2. Modular Application with Multiple Named Modules

Example:

~~~text
mods/
    demo.mod.jar
    demo.core.jar
    vendor.api.jar
~~~

In `module-info.java`, a module might declare `requires demo.core;`. `jpackage` together with `jlink` must **resolve the full module graph** from the supplied module paths. If a dependency is missing, you may encounter `Module ... not found`, duplicate modules, split packages, or errors related to `exports`/`opens`.

**An automatic module is not the same as an explicit module.** A standard JAR placed on the module path may be inferred as an automatic module, but `jlink` **does not link automatic modules like explicit named modules**. When encountering this error, consider modularizing the dependency, replacing it, or using classpath deployment instead of merely renaming directories.

### 6.3. Runtime Image Created by jpackage

If `--runtime-image` is omitted, `jpackage` uses **`jlink`** to create the attached Java runtime:

- For a **modular app**, the main module and its module dependencies are linked according to the module graph.
- For a **non-modular app**, the tool selects a default set of JDK modules suitable for a class-path launcher per JDK rules.
- When an application dynamically loads modules, classes via reflection, service providers, or JNI, the inferred runtime set may be **insufficient**; consider `--add-modules`/`--jlink-options` and test real startup.

Example adding a module:

~~~bash
jpackage --type app-image \
  --name ClassicHello \
  --input input/classic \
  --main-jar classic.jar \
  --add-modules java.logging \
  --dest with-logging
~~~

This is an **illustration**, not a requirement for Hello World. Only add `java.logging` if the real application requires that module.

Another configuration can use a custom-built runtime:

~~~bash
jpackage --type app-image \
  --name ModuleHello \
  --module-path mods \
  --module demo.mod/demo.mod.Main \
  --runtime-image path/to/runtime-image \
  --dest custom-runtime-image
~~~

`path/to/runtime-image` is an illustrative path to a **Java runtime image properly prepared with jlink**, not just any directory containing `java.exe`. When supplying a pre-built runtime, the packager is responsible for its module list, native libraries, architecture, and OS.

**Currently applicable version note:** Starting in **JDK 25**, `jpackage` **no longer automatically adds service bindings** by default when creating a runtime as it did earlier. If an application relies on providers via module services, inspect the image and consider `--jlink-options --bind-services` per Oracle guidance. When specifying `--jlink-options` yourself, cross-check `jpackage`'s other default options; this change can affect dependency closure when upgrading JDKs.

## 7. Things Not to Confuse

| Misconception | Why It Is Wrong | Correct Practice |
|---|---|---|
| Having a `.jar` extension means it is always a module | Both classpath and modular modes use JARs | Check `module-info.class` and launch mode |
| Moving a JAR into `mods` makes it an explicit module | A descriptor may not exist | Modularize source and compile `module-info.java` |
| `--input` is where the package is output | `--input` specifies the payload directory | Use `--dest` for the output location |
| `--main-jar` accepts any arbitrary path outside input | The main JAR must be specified relative to input | Organize directories and supply the right name/path |
| Using `--module` and `--main-jar` together | The two entry points are mutually exclusive | Choose one mode |
| Using `--main-class` for a module without a main JAR | `jpackage` restricts this option to `--main-jar` | Use `--module module/class` |
| Having `--module-path` means the launcher is definitely modular | Module path can serve runtime linking for non-modular apps | Check `--main-jar` vs. `--module` |
| `--input` copying extra JARs guarantees the JVM loads them | Payload copying and classpath resolution are separate | Verify classpath and run the packaged launcher |
| A JAR with an automatic module name can definitely be linked by jlink | Automatic modules are not equivalent to explicit modules | Inspect descriptors/module graph |
| A successful build means the app works | Runtime modules, JNI, services/resources can still fail | Launch the actual app image |
| A Windows installer can be built on Linux | Native packages are platform-specific | Build on the target OS |
| `--win-console` works on every OS | The option is Windows-only | Add only on Windows |
| Every JDK release includes the same runtime module set | Defaults and service bindings can change | Check docs for the JDK and test the package |
| Any file looking like an app resource is safe to copy | Input may contain secrets or temporary files | Include only artifacts truly needed for distribution |

## 8. Verification and Debugging Workflow

### Before Packaging

1. Run `java -version`, `javac -version`, and `jpackage --version` to confirm the toolchain.
2. Determine whether the app launches via **`java -jar` or `java --module`**.
3. For class path, verify **`--input` contains the main JAR** and manifest `Main-Class` or `--main-class`.
4. For modular apps, verify **`module-info.class`**, module name, `--module-path`, and `requires` relations.
5. Check dependency JARs, native libraries, resource files, and required configurations.

### During Packaging

1. Choose exactly one of **`--main-jar`** and **`--module`**.
2. Use `--type app-image` first for easier diagnosis.
3. Choose a separate `--dest`; do not put temporary artifacts or passwords into `--input`.
4. On failure, add `--verbose`, and read the message carefully regarding main class, JAR, module, runtime, or OS tools.
5. Do not mix Bash `\` line-continuation examples into PowerShell; on Windows use a single line or PowerShell backticks.

### After Packaging

1. Run the actual launcher from the image, not just the JAR in the build directory.
2. Test every feature needing external libraries, resources, JNI, and module service providers.
3. Test on the OS/architecture you will distribute to; native installers may require additional system tools and signing.
4. Compare results before and after packaging. If only the main class runs while other features fail, inspect the dependency closure.
5. Add a CI step that launches the packaged image on each supported OS if the project releases regularly.

**Example errors and troubleshooting:**

- **Main JAR not found:** check where the file is inside `--input` and fix `--main-jar` to the right relative path.
- **Main class not found:** inspect the manifest/JAR contents, verify package names, and check the `java -jar` invocation.
- **Module not found / resolution failure:** check the module path, module name/descriptor, and `requires`; test `java --module-path ... --module ...` first.
- **NoClassDefFoundError when running the launcher:** a library JAR may not have been properly placed on the classpath/package.
- **Missing module/provider after JDK upgrade:** inspect `--add-modules`, `--jlink-options`, and service binding changes in that JDK release.
- **No stdout on Windows:** for console apps, build the launcher with `--win-console`.

## 9. Practice Questions

**Q1.** `app.jar` has no `module-info.class`, and its manifest has `Main-Class: com.example.Main`. Which primary option pair should you choose?

**Answer:** `--input <directory> --main-jar app.jar`. Adding `--main-class` is optional if the manifest is valid.

**Q2.** A modular JAR `org.demo.app.jar` contains module descriptor `org.demo.app` and main class `org.demo.Main`. Which input options do you choose?

**Answer:** `--module-path <directory-containing-jar> --module org.demo.app/org.demo.Main`.

**Q3.** Why is `--input jars --main-jar ../outside.jar` not a recommended declaration?

**Answer:** The main JAR must reside inside the input payload and be referenced relative to `--input`. Place the JAR inside the input directory and specify its path inside it.

**Q4.** Is a command containing both `--main-jar app.jar` and `--module org.demo.app` valid?

**Answer:** No. They are mutually exclusive entry points; pick either the class-path or modular launcher.

**Q5.** Is having only `Automatic-Module-Name` in the manifest enough for `jlink` to treat a JAR as an explicit named module?

**Answer:** No. An automatic module lacks a real descriptor and is not equivalent to an explicit module for module linking.

**Q6.** Why must you still run the packaged launcher after `jpackage` returns success?

**Answer:** Because the artifact may be created yet still fail to load dependencies, resources, or runtime modules. Success of the image-creation command does not replace testing the packaged app.

**Q7.** A non-modular program uses reflection to load a provider. After upgrading the toolchain to JDK 25, the provider is missing from the runtime. What should you check?

**Answer:** Check whether the module/provider is in the image, the module set built by `jlink`, and `jpackage` service binding changes; consider adding modules or `--bind-services` as needed per that JDK's documentation.

## Official Documentation

- [Oracle Java 25 — Packaging Tool: Basic Packaging](https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html): basic workflow for class-path and modular applications.
- [Oracle Java 25 — jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): options, constraints, and syntax.
- [Oracle Java 25 — Packaging Overview](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): application image, `jlink` runtime, dependencies, platforms, and service bindings.
- [Oracle Java 17 — jpackage Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jpackage.html): syntax in JDK 17.
- [Oracle Java 25 — java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `java -jar`, `java --module`, class path, and module path.
- [Oracle Java 25 — jar Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html): creating JARs, `--main-class`, `--describe-module`.
- [Oracle Java 25 — jlink Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html): creating runtime images.
- [OpenJDK JEP 392 — Packaging Tool](https://openjdk.org/jeps/392): Java 16 official feature milestone.
- [Oracle Java 16 Release Notes](https://www.oracle.com/java/technologies/javase/16-relnote-issues.html): distinguishing the Java 14 incubator milestone from production-ready Java 16.
- [OpenJDK JEP 261 — Module System](https://openjdk.org/jeps/261): foundation of the module path and Java modules.

**Key takeaway:** First determine the **entry point**: class path uses **`--input` + `--main-jar`**, whereas explicit named modules use **`--module-path` + `--module`**. Never use both `--module` and `--main-jar`. After preparing the proper inputs, always compile, run directly, build `--type app-image`, and **run the launcher from the image** to fully verify compatibility.
