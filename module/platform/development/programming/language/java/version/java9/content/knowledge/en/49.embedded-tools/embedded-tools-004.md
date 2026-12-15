# Module Locations via `getLocationForModule` and `listLocationsForModules`

## 1. Why Do Embedded Java Tools Need to Understand Module Locations?

When writing a tool that runs the **Java compiler directly inside an application**, such as a submission grader, source code analyzer, build plugin, or documentation generator, the `javax.tools.JavaCompiler` API works with source files and class files through **`javax.tools.JavaFileManager`**. The file manager determines where the tool looks for or writes those files.

Since Java 9, the Java Platform Module System (JPMS) allows programs to contain multiple **named modules**. In this model, knowing only a flat search path like `CLASS_PATH` is no longer enough. The same package name may need to be resolved inside a specific module; the compiler must know:

- Where is the `java.base` module located among the **system modules**?
- Where is the `demo.greetings` module located on the **module path**?
- Which module does a `JavaFileObject` belong to?
- Which modules exist inside a location that groups multiple modules?
- After selecting the right module, how do you read `com.example.Service` or `module-info.class`?

Two core methods remain available in current Java SE:

```java
JavaFileManager.Location getLocationForModule(
        JavaFileManager.Location location, String moduleName)
        throws IOException;

JavaFileManager.Location getLocationForModule(
        JavaFileManager.Location location, JavaFileObject file)
        throws IOException;

Iterable<Set<JavaFileManager.Location>> listLocationsForModules(
        JavaFileManager.Location location)
        throws IOException;
```

The signatures above are **API excerpts**, not a standalone program. They are **default methods** added to `JavaFileManager` in Java 9; the default implementations may throw `UnsupportedOperationException`. The JDK's standard file manager supports module awareness, whereas a custom file manager must provide corresponding implementations if modular compilation tools are expected to work properly.

**Lesson goal:** accurately understand the difference between a location holding **multiple modules** and a location representing **a single module**, use both methods in Java 17+, combine them with `inferModuleName` and file-reading APIs, and properly handle file manager provider limitations.

## 2. What Is a “Location” in `javax.tools`?

`JavaFileManager.Location` is an **object representing a logical location** recognized by the compiler/file manager. It is not directly synonymous with `java.nio.file.Path`, is not necessarily a physical directory, and should not be processed by splitting `getName()` strings and manually concatenating paths.

A location has the following characteristics:

- `getName()`: logical name of the location as defined by the file manager.
- `isOutputLocation()`: whether the location is intended for the tool to write outputs.
- `isModuleOrientedLocation()`: whether the location is structured as **module → package → class/file** or only **package → class/file**.

Picture the two kinds:

```text
Module-oriented location
    SYSTEM_MODULES / MODULE_PATH / MODULE_SOURCE_PATH
           |
           +-- module A
           |      +-- package x.y -> ClassA.class
           |
           +-- module B
                  +-- package z.t -> ClassB.class

Package-oriented location of a single module
    getLocationForModule(MODULE_PATH, "module A")
           |
           +-- package x.y -> ClassA.class
           +-- package x.z -> ClassC.class
```

**Key relationship:** a *module-oriented* parent location helps locate/select a module. The result of `getLocationForModule(...)` is a location specific to that module, typically **package-oriented** for use with `list(...)`, `getJavaFileForInput(...)`, and other file manager APIs.

For example, you cannot treat `StandardLocation.MODULE_PATH` as an ordinary package location and call `getJavaFileForInput(MODULE_PATH, "demo.api.Service", CLASS)` as if all modules shared one namespace. First, you must obtain the location of the module containing `Service`.

### Relevant `StandardLocation` Constants

| StandardLocation | Current Meaning | Usage Approach |
| --- | --- | --- |
| `SYSTEM_MODULES` | JDK system modules | Module-oriented; can locate `java.base` |
| `MODULE_PATH` | Locates compiled user modules | Module-oriented; requires an appropriate module path |
| `MODULE_SOURCE_PATH` | Locates source code of modules | Module-oriented; used in multi-module compilation |
| `ANNOTATION_PROCESSOR_MODULE_PATH` | Locates modules containing annotation processors | Module-oriented; serves annotation processing tools |
| `UPGRADE_MODULE_PATH` | Locates upgradeable modules allowed under module system rules | Module-oriented; use only when genuinely required |
| `CLASS_PATH` | Locates classes on the classpath | Package-oriented; not valid as parent of `getLocationForModule` |
| `SOURCE_PATH` | Locates ordinary sources | Package-oriented |
| `CLASS_OUTPUT` | Output location for class files | Output location; `getLocationForModule` can return a per-module output location |
| `SOURCE_OUTPUT` | Output location for generated source files | Output location |

This table is meant to guide location selection. Do not grab every `StandardLocation` constant and assume all of them have configured modules. In particular, `MODULE_PATH` on a freshly created file manager may **not be configured yet**, whereas `SYSTEM_MODULES` can be discovered from the JDK runtime without requiring user-supplied JARs or directories.

## 3. `getLocationForModule(location, moduleName)`: Finding a Module by Name

Signature:

```java
JavaFileManager.Location getLocationForModule(
        JavaFileManager.Location parent, String moduleName)
        throws IOException;
```

Where:

- `parent`: a location managing **a set of modules**, such as `StandardLocation.SYSTEM_MODULES`, `MODULE_PATH`, `MODULE_SOURCE_PATH`, or an appropriate **output location**.
- `moduleName`: the module name (such as `java.base` or `demo.greetings`), not a package name or class name.
- Return value: a logical location belonging to **that specific module**, typically package-oriented if the parent is module-oriented; if the parent is an output location, the result is an output location.

Example call:

```java
JavaFileManager.Location javaBase =
        fileManager.getLocationForModule(
                StandardLocation.SYSTEM_MODULES,
                "java.base");
```

This is an **illustrative code snippet**, requiring a valid `fileManager` variable. The returned `javaBase` is not automatically a `Path` to a JAR file. In a modern JDK, system module classes may be stored inside the runtime image; always use the file manager API rather than guessing physical paths.

**Do not mix up names:** `java.base` is a *module name*, whereas `java.lang` is a *package name* and `java.lang.String` is a *binary class name*. After obtaining the location for `java.base`, use `"java.lang.String"` with `getJavaFileForInput(...)`.

### When a Location Is Invalid or a Provider Does Not Support It

Per the `JavaFileManager` contract:

- `IOException` may be thrown when an I/O error occurs while accessing data.
- `UnsupportedOperationException` may be thrown if the file manager does not implement module location lookup.
- `IllegalArgumentException` may be thrown when the passed location is neither module-oriented nor an output location.
- With a concrete file manager, inspect the result and handle the case where the module is not found; do not assume every module exists on every machine or module path.

That final point is critical: vendor-specific add-on modules, custom modules, or library JARs cannot be assumed to exist everywhere. Only `java.base` is the foundational module required by every modular JDK.

## 4. `getLocationForModule(location, JavaFileObject)`: Finding the Module Owning a File

Second overload:

```java
JavaFileManager.Location getLocationForModule(
        JavaFileManager.Location parent, JavaFileObject file)
        throws IOException;
```

Unlike the `String` overload, here you already have a `JavaFileObject` (source file, class file, etc.) and want to identify **which module owns that file** within a known parent location.

Example on system modules:

```java
JavaFileManager.Location base =
        fileManager.getLocationForModule(
                StandardLocation.SYSTEM_MODULES, "java.base");

JavaFileObject stringClass =
        fileManager.getJavaFileForInput(
                base, "java.lang.String",
                JavaFileObject.Kind.CLASS);

JavaFileManager.Location owner =
        fileManager.getLocationForModule(
                StandardLocation.SYSTEM_MODULES, stringClass);

String name = fileManager.inferModuleName(owner);
```

This is an **illustrative code snippet**, requiring a valid `fileManager` and `stringClass`. With the JDK's standard file manager, `name` is `java.base`.

**Why is the file-based overload needed?** An analysis tool may receive a file object without knowing its module name upfront. It can ask the file manager “within this set of modules, which module owns this file?” and then use the returned location to resolve related files. Do not guess the module from directory names or by slicing URI paths: the physical layout of a module path, JAR, runtime image, or custom file manager may vary.

Both overloads require a suitable **parent location**; do not pass a package-oriented location and expect it to find modules outside it.

## 5. `listLocationsForModules`: Listing All Module Locations

Signature:

```java
Iterable<Set<JavaFileManager.Location>> listLocationsForModules(
        JavaFileManager.Location parent)
        throws IOException;
```

The return value is **a sequence of sets of locations**. It is neither a `List<String>` of module names nor a flat `Set<Location>`. To iterate over all module locations, you must use **two loops**:

```java
for (Set<JavaFileManager.Location> group
        : fileManager.listLocationsForModules(parent)) {

    for (JavaFileManager.Location moduleLocation : group) {
        String moduleName =
                fileManager.inferModuleName(moduleLocation);
        System.out.println(moduleName);
    }
}
```

The snippet above requires importing `java.util.Set`, a valid `fileManager`, and a configured `parent`. It demonstrates how to handle the return type properly; it is not a standalone application.

Things to keep in mind:

1. Each `Set<Location>` group contains **module locations**, not arbitrary file names.
2. The number of groups, number of locations per group, group ordering, and module ordering have no “fixed or sorted” contract; do not write algorithms that depend on iteration order.
3. When a stable list is needed for a UI or report, **extract module names using `inferModuleName(...)` and sort them yourself**.
4. When you need *one* specific module, call `getLocationForModule(parent, moduleName)` directly instead of scanning everything just to pick one name.
5. Custom file managers may not implement this operation; the interface's default implementation throws `UnsupportedOperationException`.

### Why Is `inferModuleName` Also Needed?

`JavaFileManager.inferModuleName(moduleLocation)` translates a single-module location into a **logical module name**. It works on locations returned by `getLocationForModule` or `listLocationsForModules`.

```java
JavaFileManager.Location moduleLocation =
        fileManager.getLocationForModule(
                StandardLocation.SYSTEM_MODULES, "java.base");
String moduleName =
        fileManager.inferModuleName(moduleLocation);
```

Do not call `moduleLocation.getName()` and slice the string to recover `java.base`. Location names may contain internal file-manager metadata; `inferModuleName` is the API designed to express “module name”.

## 6. Complete Example 1: Locating `java.base` and Listing System Modules

The following program runs on **JDK 17+** and requires no external libraries or modular project setup. It uses `ToolProvider.getSystemJavaCompiler()` to obtain the JDK compiler, then uses its `StandardJavaFileManager`.

Create **`ModuleLocationsDemo.java`**:

```java
import javax.tools.JavaCompiler;
import javax.tools.JavaFileManager;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.StandardLocation;
import javax.tools.ToolProvider;
import java.util.Locale;
import java.util.Set;

public class ModuleLocationsDemo {
    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "Run on a JDK providing the system Java compiler");
        }

        try (StandardJavaFileManager files =
                     compiler.getStandardFileManager(
                             null, Locale.ROOT, null)) {

            JavaFileManager.Location root =
                    StandardLocation.SYSTEM_MODULES;

            JavaFileManager.Location base =
                    files.getLocationForModule(root, "java.base");
            if (base == null) {
                throw new IllegalStateException(
                        "Required module java.base not found");
            }

            System.out.println("rootModuleOriented="
                    + root.isModuleOrientedLocation());
            System.out.println("module="
                    + files.inferModuleName(base));
            System.out.println("childPackageOriented="
                    + !base.isModuleOrientedLocation());

            JavaFileObject stringClass =
                    files.getJavaFileForInput(
                            base,
                            "java.lang.String",
                            JavaFileObject.Kind.CLASS);

            System.out.println("StringClassFound="
                    + (stringClass != null));

            if (stringClass == null) {
                throw new IllegalStateException(
                        "java.lang.String class file not found");
            }

            JavaFileManager.Location owner =
                    files.getLocationForModule(root, stringClass);

            System.out.println("ownerFromFile="
                    + files.inferModuleName(owner));

            boolean listed = false;
            for (Set<JavaFileManager.Location> group
                    : files.listLocationsForModules(root)) {

                for (JavaFileManager.Location each : group) {
                    if ("java.base".equals(
                            files.inferModuleName(each))) {
                        listed = true;
                    }
                }
            }
            System.out.println("javaBaseListed=" + listed);
        }
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 17 ModuleLocationsDemo.java
java ModuleLocationsDemo
```

When run with the **JDK's standard file manager** on a standard modular JDK, the output is:

```text
rootModuleOriented=true
module=java.base
childPackageOriented=true
StringClassFound=true
ownerFromFile=java.base
javaBaseListed=true
```

Meaning of each line:

1. `SYSTEM_MODULES` is a **module-oriented location**.
2. `getLocationForModule(SYSTEM_MODULES, "java.base")` returns the location of the named module `java.base`.
3. The location **for `java.base` alone** is package-oriented.
4. Using the location narrowed to `java.base`, `getJavaFileForInput(...)` finds `java.lang.String` of kind `CLASS`.
5. The `getLocationForModule(root, stringClass)` overload resolves back the module owning the `JavaFileObject`.
6. `listLocationsForModules(SYSTEM_MODULES)` includes `java.base`; the program checks membership without relying on iteration order.

**Verified behavior on OpenJDK 24:** `rootModuleOriented`, `module`, `childPackageOriented`, `StringClassFound`, `ownerFromFile`, and `javaBaseListed` match the output above. The example relies only on APIs introduced in Java 9 and compiles cleanly with `--release 17`.

### Why Use `try-with-resources`?

`StandardJavaFileManager` implements `Closeable`/`AutoCloseable`; closing the file manager after operations finish releases internal resources that the compiler/file manager may hold. File objects and module locations obtained from it also fall under the file manager's lifecycle; **do not attempt to keep using locations or file objects after the file manager is closed** unless an API contract explicitly allows it.

## 7. Complete Example 2: Scanning `MODULE_PATH` of a Custom Module

The first example uses built-in system modules. The next example shows how to **configure `MODULE_PATH` and look up a compiled named module**, which is closer to real-world embedded build/compiler tools.

### 7.1. Create a Sample Module

Create the directory structure:

```text
workspace/
  src/
    demo.greetings/
      module-info.java
      demo/
        greetings/
          api/
            Greeter.java
```

**`src/demo.greetings/module-info.java`:**

```java
module demo.greetings {
    exports demo.greetings.api;
}
```

**`src/demo.greetings/demo/greetings/api/Greeter.java`:**

```java
package demo.greetings.api;

public final class Greeter {
    private Greeter() { }

    public static String hello() {
        return "Hello from a named module";
    }
}
```

From the `workspace` directory, produce the compiled module:

```bash
javac --release 17 --module-source-path src -d mods -m demo.greetings
```

This creates the module directory `mods/demo.greetings/` and its class files (including `module-info.class`). `mods` is now ready to be placed on a module path. `javac` prints nothing to stdout on success; if the directory layout or source code is invalid, the compiler reports errors.

### 7.2. Using `StandardJavaFileManager` to Inspect the Module Path

Create **`ModulePathScan.java`** in the `workspace` directory:

```java
import javax.tools.JavaCompiler;
import javax.tools.JavaFileManager;
import javax.tools.StandardJavaFileManager;
import javax.tools.StandardLocation;
import javax.tools.ToolProvider;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public class ModulePathScan {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.out.println(
                    "Usage: java ModulePathScan <module-path-root>");
            return;
        }

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "Run on a JDK providing the system Java compiler");
        }

        try (StandardJavaFileManager files =
                     compiler.getStandardFileManager(
                             null, Locale.ROOT, null)) {

            files.setLocationFromPaths(
                    StandardLocation.MODULE_PATH,
                    List.of(Path.of(args[0])));

            JavaFileManager.Location module =
                    files.getLocationForModule(
                            StandardLocation.MODULE_PATH,
                            "demo.greetings");

            System.out.println("found=" + (module != null));
            if (module == null) {
                return;
            }

            System.out.println("module="
                    + files.inferModuleName(module));
            System.out.println("moduleLocationPackageOriented="
                    + !module.isModuleOrientedLocation());

            boolean listed = false;
            for (Set<JavaFileManager.Location> group
                    : files.listLocationsForModules(
                            StandardLocation.MODULE_PATH)) {

                for (JavaFileManager.Location each : group) {
                    if ("demo.greetings".equals(
                            files.inferModuleName(each))) {
                        listed = true;
                    }
                }
            }
            System.out.println("listed=" + listed);
        }
    }
}
```

Run:

```bash
javac --release 17 ModulePathScan.java
java ModulePathScan mods
```

With the module compiled in Section 7.1:

```text
found=true
module=demo.greetings
moduleLocationPackageOriented=true
listed=true
```

If `mods` does not contain `demo.greetings`, the outcome depends on how the file manager reflects a search path lacking the module. Therefore, the code checks `module != null` and does not use an unverified location.

**Explanation:**

- `setLocationFromPaths(MODULE_PATH, List.of(Path.of("mods")))` sets the search path for **this file manager**. It does not alter `java.class.path` or the module path of the running JVM itself.
- `getLocationForModule(MODULE_PATH, "demo.greetings")` searches only the **configured module path**, without mixing in `SYSTEM_MODULES`.
- `inferModuleName(...)` retrieves the module name from the location; there is no need to guess the module from the folder name.
- `listLocationsForModules(MODULE_PATH)` lists the module locations currently recognized on the module path; different applications may see different module counts and orderings.
- A JAR placed on the **classpath** does not automatically become a module on the compiler's **module path**. To inspect a modular JAR or automatic module, configure an appropriate module path entry.

This example works with **compiled modules**; if you want to compile multiple modules from source from scratch, you typically use `MODULE_SOURCE_PATH` for sources and `CLASS_OUTPUT` for generated class files.

## 8. `MODULE_SOURCE_PATH` and `CLASS_OUTPUT` When Embedding the Compiler

In a build tool or embedded compiler, you may need all three locations:

```text
MODULE_SOURCE_PATH --> select source modules
          |
          v
JavaCompiler compiles JavaFileObjects
          |
          v
CLASS_OUTPUT --> per-module class files
          |
          v
MODULE_PATH --> locate compiled modules used as dependencies
```

The order in this diagram shows functional roles, not the required API call sequence. For a compiler task, sources, outputs, and dependencies must be configured consistently so the compiler can resolve `requires`, package imports, and module descriptors.

### Configuring the Module Source Path

Illustrative example when a file manager has been created and the directory exists:

```java
files.setLocationFromPaths(
        StandardLocation.MODULE_SOURCE_PATH,
        List.of(Path.of("src")));
```

This is an **excerpt** and does not compile the whole module by itself. Once configured, `getLocationForModule(StandardLocation.MODULE_SOURCE_PATH, "demo.greetings")` can locate the module's source location under layouts supported by the compiler/file manager.

To actually compile a module in an embedded tool, besides configuring the file manager, you must invoke `JavaCompiler.getTask(...)` with consistent sources and options. `getLocationForModule(...)` itself **does not read/compile sources, check dependencies, or generate class files**.

### Configuring Output per Module

`StandardJavaFileManager.setLocationForModule(...)` lets you assign a module-specific search/output path at a **module-oriented location** or **output location**:

```java
files.setLocationForModule(
        StandardLocation.CLASS_OUTPUT,
        "demo.greetings",
        List.of(Path.of("mods/demo.greetings")));
```

This illustrative snippet assumes `files` is a `StandardJavaFileManager` and that `mods/demo.greetings` **already exists**. For an output location, the API may throw `IOException` if the output path is not an existing directory. Setting the location does not create source or class files; the compiler still must be invoked to compile.

Two common pitfalls:

1. `setLocationForModule(...)` overrides the module-specific association at the specified location; use it carefully if the compiler already derives paths from a general search path.
2. **Calling** `setLocation(...)` or `setLocationFromPaths(...)` again on the parent module-oriented/output location **clears prior module-specific associations** per the `StandardJavaFileManager` contract. Establish a clear configuration order and avoid calling the general `setLocation` after module-specific overrides.

Do not call `setLocationForModule(CLASS_PATH, ...)` because classpath is neither a module-oriented location nor an appropriate output location.

## 9. When to Use `getLocationForModule`, `listLocationsForModules`, and `inferModuleName`?

| Practical Task | Primary API | Expected Result |
| --- | --- | --- |
| Know the module name and need a file inside it | `getLocationForModule(parent, name)` | Location dedicated to that module |
| Already have a `JavaFileObject` and need the owning module | `getLocationForModule(parent, file)` | Module location containing the file |
| Need to iterate all modules present in parent | `listLocationsForModules(parent)` | `Iterable<Set<Location>>` |
| Have a module location, need displayable module name | `inferModuleName(moduleLocation)` | Names like `java.base`, `demo.greetings`, etc. |
| Need to read a known class inside a module | `getJavaFileForInput(moduleLocation, binaryName, CLASS)` | `JavaFileObject` for the class |
| Need to list `JavaFileObject`s by package | `list(moduleLocation, packageName, kinds, recurse)` | Files in the selected package |
| Need to set physical parent search path | `StandardJavaFileManager.setLocationFromPaths(...)` | Location bound to a list of `Path`s |
| Need to override path for one module | `StandardJavaFileManager.setLocationForModule(...)` | Per-module association |

**Distinguishing three names:**

- `java.base`: **module** name.
- `java.lang`: **package** name.
- `java.lang.String`: **class** name as a binary name.

In the class-reading API, after obtaining `javaBaseLocation`, pass `"java.lang.String"` and `JavaFileObject.Kind.CLASS`. Passing a module name to the class name parameter or a package name to the module name parameter will not yield the right result.

## 10. Why Does `listLocationsForModules` Return `Iterable<Set<Location>>`?

The return type is designed so a file manager can express **groups** of module locations. With multiple module sources, a file manager may organize locations across multiple search entries. Therefore, the portable usage pattern is to iterate **every group and every location in each group**; do not assume:

- There is only a single set.
- Every set contains only one module.
- The returned order matches alphabetical order or the order in which the user wants to compile.
- `getName()` is the module's directory path.
- Counting total locations equals the number of usable named modules in every setup, regardless of duplicates or provider rules.

If you want a stable order for a UI, build a list of names via `inferModuleName` and sort it yourself; if you want to look up a single known module, prefer `getLocationForModule(parent, name)`.

In a **custom `JavaFileManager`**, preserve the grouping structure required by your implementation, return valid locations representing each module, and implement `inferModuleName` consistently; do not flatten class files from all modules into a single classpath namespace, as that breaks module resolution.

## 11. Boundaries to Maintain in Embedded Compiler Tools

### 11.1. File Manager Location Is Not a Runtime Module

`JavaFileManager.Location` is an object for **compilers/tools**. It **differs from** `java.lang.Module` and `java.lang.ModuleLayer` in the runtime JPMS. Finding `demo.greetings` on `MODULE_PATH` does not mean the current JVM has loaded that module or that its classes can be called via reflection.

If the goal is to inspect or resolve modules already loaded at runtime, the right APIs belong to `java.lang.Module`/`ModuleLayer`. If the goal is to manage where a compiler reads/writes source and class files, use `javax.tools.JavaFileManager`.

### 11.2. Do Not Treat a Location as a Physical `Path`

System modules in a JDK may live inside the **runtime image**. A location's name may be an internal string specific to the file manager and may not map cleanly to a `File` on disk. Use `JavaFileManager.getJavaFileForInput(...)` or `list(...)` to read files from the appropriate package-oriented location.

`StandardJavaFileManager.getLocationAsPaths(...)` can yield `Path`s when supported by the implementation, but that does not guarantee every generic `JavaFileManager.Location` corresponds to an ordinary directory or JAR path. Do not concatenate `moduleLocation.getName() + "/module-info.class"` to read data.

### 11.3. Named Modules Differ from Classpath / Unnamed Modules

The methods described above are intended for **module-aware** locations. A regular library on `CLASS_PATH` is not automatically listed as a named module on `MODULE_PATH`. JARs on the module path may be explicit named modules or automatic modules under module system rules; therefore, do not guess a module name from an artifact filename without checking its descriptor and how the file manager handles it.

If the user has not configured `MODULE_PATH`, failing to see library modules is not necessarily a Java 9 API bug; the compiler may currently know only about `SYSTEM_MODULES` and the classpath.

### 11.4. The Compiler API Is Not Guaranteed in Every Runtime Image

`ToolProvider.getSystemJavaCompiler()` may return `null` if the runtime does not include a system compiler. Code running an embedded compiler tool should run on a JDK/runtime image that includes `jdk.compiler`, or provide a supported compiler solution; do not assume every runtime image contains a compiler.

In strict modular configurations, `javax.tools` resides in the `java.compiler` module; depending on your build setup and the tool's module descriptor, you may need to declare `requires java.compiler;` to access the API.

## 12. Error Handling and Result Verification

| Symptom | What to Check | Resolution |
| --- | --- | --- |
| `ToolProvider.getSystemJavaCompiler() == null` | Runtime lacks the system compiler | Run the tool on a JDK/runtime image containing `jdk.compiler` |
| `UnsupportedOperationException` on module methods | Custom file manager does not implement Java 9 module methods | Use the standard file manager or add compatible overrides |
| `IllegalArgumentException` during module lookup | Parent is not a module-oriented/output location | Choose `MODULE_PATH`, `MODULE_SOURCE_PATH`, `SYSTEM_MODULES`, or a valid output location |
| Application module not found | `MODULE_PATH` empty/incorrect, module uncompiled, or wrong module name | Check input search paths and `module-info.class` artifact layout |
| `IOException` | I/O error, invalid path, or file manager failure | Log the cause, check file permissions/state and configuration |
| `inferModuleName` fails | Module location is not managed by that file manager or provider lacks support | Pass a location returned by the same file manager |
| Lookup after `close()` fails or behaves unexpectedly | File manager lifecycle has ended | Use an open file manager; close only at the end of the tool scope |
| Earlier `setLocationForModule` lost its effect | `setLocationFromPaths` was subsequently called on the parent | Configure parent paths first, per-module overrides afterward |
| Module is listed, yet imports/`requires` still fail | Compiler task configured inconsistently; wrong exports/reads policy | Inspect module graph, source/output paths, descriptor, and compiler diagnostics |

Test on a simple module like `demo.greetings` before integrating into a complex build. In production tools, retain compiler diagnostics (via `DiagnosticCollector` or a listener) and logical module/location names for debugging; **do not rely** on `getName()` as an absolute physical path.

## 13. Common Mistakes

**Mistake 1 — Calling `getLocationForModule` with `CLASS_PATH`.** That is a package-oriented location, not a valid module-oriented or output location. Choose `MODULE_PATH` when reading compiled named modules.

**Mistake 2 — Calling `getLocationForModule(parent, "java.lang")`.** `java.lang` is a package, not a module. To locate `String.class`, get `java.base` first and then use `"java.lang.String"`.

**Mistake 3 — Iterating `listLocationsForModules` as `Iterable<Location>`.** The actual return type is `Iterable<Set<Location>>`; two nested loops are required.

**Mistake 4 — Trusting `moduleLocation.getName()` as the module name.** Location names are logical/provider-specific representations. Use `inferModuleName(...)` to obtain the module name.

**Mistake 5 — Calling `getJavaFileForInput` directly with `MODULE_PATH`.** A module-oriented location is not meant for reading classes by package. Narrow down to the module location first.

**Mistake 6 — Expecting module lookup to automatically load or compile modules.** These methods only return locations; compilation and module graph management belong to the compiler/tool.

**Mistake 7 — Confusing a file-manager location with `ModuleLayer`/runtime modules.** A module found in compiler inputs is not necessarily loaded in the JVM.

**Mistake 8 — Failing to close `StandardJavaFileManager`.** This can leave resources held open by the compiler/file manager; use `try-with-resources` when the scope ends.

**Mistake 9 — Overwriting with `setLocationFromPaths` after per-module mappings.** This can wipe out mappings set by `setLocationForModule`; establish a clear configuration order.

**Mistake 10 — Assuming default methods are supported in every custom file manager.** The signatures have existed since Java 9, but default implementations may throw `UnsupportedOperationException`.

## 14. Knowledge Self-Check

1. **Which Java version introduced `getLocationForModule`?** Java 9; still used in current Java SE.
2. **How do `MODULE_PATH` and `CLASS_PATH` differ?** `MODULE_PATH` is module-oriented, whereas `CLASS_PATH` is package-oriented.
3. **To retrieve `java.lang.String.class` from system modules, what do you do first?** Call `getLocationForModule(SYSTEM_MODULES, "java.base")`.
4. **If you already have a `JavaFileObject` and do not know its module, what do you use?** The `getLocationForModule(parent, JavaFileObject)` overload.
5. **Does `listLocationsForModules` return a `List<String>` of module names?** No; it returns `Iterable<Set<Location>>`.
6. **To obtain the module name from a module location, what do you call?** `inferModuleName(moduleLocation)`.
7. **Does `getLocationForModule` automatically invoke `javac`?** No; it only looks up logical locations in the file manager.
8. **Are modules on the classpath automatically included in `MODULE_PATH`?** No; appropriate module path entries must be configured.
9. **Is it inherently safe to keep using an old module location after closing the file manager?** No; avoid using locations once the file manager lifecycle has ended.
10. **What happens when calling `setLocationFromPaths(parent)` after `setLocationForModule`?** Previously configured module-specific associations may be cleared.
11. **Is `ToolProvider.getSystemJavaCompiler` guaranteed to be non-null?** No; the runtime must supply a system compiler.
12. **Why shouldn't you parse the module name from `Location.getName()`?** Because location names are implementation-defined; `inferModuleName` is the dedicated API.
13. **To list modules on a module path, what is needed?** Configure `MODULE_PATH`, call `listLocationsForModules`, iterate two levels, and extract names via `inferModuleName`.
14. **Can another file manager throw `UnsupportedOperationException` on these module APIs?** Yes; they are default methods whose default implementation is not required to support them.
15. **Is a single-module location obtained from a module-oriented parent still module-oriented?** Normally no; the location returned for an individual module is package-oriented.

## 15. Application Checklist for Embedded Compilers

- [ ] Run on a JDK with a system compiler; check `ToolProvider.getSystemJavaCompiler()`.
- [ ] Use `StandardJavaFileManager` unless custom file handling is specifically needed.
- [ ] Choose the right parent: `SYSTEM_MODULES`, `MODULE_PATH`, or `MODULE_SOURCE_PATH`.
- [ ] Distinguish module/package/class names and logical locations vs. physical `Path`s.
- [ ] Configure `setLocationFromPaths` before looking up specific module paths.
- [ ] If using `setLocationForModule`, control call ordering and overwrite behavior.
- [ ] Use `getLocationForModule` to narrow down to a single module before looking up classes.
- [ ] Iterate `Iterable<Set<Location>>` with two loops, without relying on ordering.
- [ ] Retrieve module names via `inferModuleName`, not by parsing `getName()`.
- [ ] Handle `IOException`, `IllegalArgumentException`, and `UnsupportedOperationException` according to their causes.
- [ ] Retain compiler diagnostics if executing a compilation task.
- [ ] Close the file manager properly at lifecycle end and retest when changing JDKs, providers, or module-path layouts.

## Official Reference Documentation

- Java SE 26 — `JavaFileManager` (both `getLocationForModule` overloads, `listLocationsForModules`, `inferModuleName`): https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaFileManager.html
- Java SE 26 — `JavaFileManager.Location` (module-oriented and package-oriented): https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaFileManager.Location.html
- Java SE 26 — `StandardJavaFileManager` (`setLocationFromPaths`, `setLocationForModule`): https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/StandardJavaFileManager.html
- Java SE 26 — `StandardLocation` (`SYSTEM_MODULES`, `MODULE_PATH`, `MODULE_SOURCE_PATH`): https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/StandardLocation.html
- Java SE 26 — `JavaCompiler`: https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html
- OpenJDK JEP 261 — Module System: https://openjdk.org/jeps/261

**Main takeaway:** `getLocationForModule(...)` narrows the search location from a multi-module set down to a single module; `listLocationsForModules(...)` lets you iterate all module locations; `inferModuleName(...)` returns the corresponding name. Using the proper parent location and file manager lifecycle enables compilers/tools to resolve sources and classes by named module without depending on the physical layout of the JDK or libraries.