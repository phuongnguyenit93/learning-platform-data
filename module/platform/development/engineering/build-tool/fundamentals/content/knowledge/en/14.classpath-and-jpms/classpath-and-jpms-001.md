# What the Classpath Is and How the JVM Finds Classes from Directories or JARs

When running a Java program, the JVM needs to locate the classes that the program uses. A class may reside in a directory containing compiled `.class` files, in a JAR file, or in a library added to the runtime environment by a build tool. The list of locations that Java uses to search for classes and resources is called the **classpath**.

The classpath is a critical part of the Java compilation and execution environment. If a library is present on the compile classpath but missing from the runtime classpath, the source code may compile successfully yet the application will fail at runtime. If the wrong root directory is declared, the JVM may fail to find a class even though the `.class` file exists on disk. If multiple JARs contain the same class, the outcome can also depend on classpath order and how the class loader loads classes.

## 1. What is the classpath?

The classpath is a list of locations that a Java class loader can use to find bytecode and resources. Each element in the list is typically:

- A root directory containing a package directory tree and `.class` files.
- A JAR file containing classes and resources.
- A ZIP file with an appropriate structure to be used as a classpath entry.

For example, consider a program with the following structure:

```text
my-app/
├── out/
│   └── classes/
│       └── com/
│           └── example/
│               └── Main.class
└── libs/
    └── helper.jar
```

The classpath may consist of two entries:

```text
out/classes
libs/helper.jar
```

The first entry is the directory containing the application classes. The second entry is a JAR containing a supporting library.

The classpath is not a list of `.java` files. The JVM executes compiled bytecode. During compilation, `javac` also accepts a classpath to locate classes referenced by the source code.

## 2. From class name to file path

Java identifies an ordinary class by its binary name. For example:

```java
package com.example;

public class Main {
    public static void main(String[] args) {
        System.out.println("Hello Java");
    }
}
```

The fully qualified class name is:

```text
com.example.Main
```

When searching for this class on the classpath, the package name is converted into a directory path and the class name becomes the `.class` file name:

```text
com.example.Main
       |
       v
com/example/Main.class
```

If the classpath entry is `out/classes`, the class loader looks for:

```text
out/classes/com/example/Main.class
```

If the classpath entry is `libs/application.jar`, the JAR must contain the entry:

```text
com/example/Main.class
```

Key point to remember: the classpath points to the **root directory of the package tree**, not directly to the package directory containing the `.class` file.

For example, if the file is located at:

```text
build/classes/java/main/com/example/Main.class
```

then the classpath entry is:

```text
build/classes/java/main
```

Not:

```text
build/classes/java/main/com/example
```

If it points to the `com/example` package directory, the class loader will look for `com/example/Main.class` beneath it and fail to find the class named `com.example.Main`.

## 3. How does a class loader find classes?

The JVM uses class loaders to load class definitions into the runtime. In a typical Java application, the application class loader (*application/system class loader*) can search for classes and resources from the application's classpath. A class loader can also delegate the lookup to its parent class loader under the delegation model.

General process:

```text
Application needs class com.example.Main
             |
             v
    Class loader receives request
             |
             v
  Check if class is already loaded
             |
             v
  Delegate along class-loader hierarchy
             |
             v
 Search for class definition from managed sources
             |
       +-----+-----+
       |           |
     Found     Not found
       |           |
       v           v
 Load and link   Report appropriate error
       |
       v
  JVM executes bytecode
```

With standard built-in class loaders, parent delegation is typically used: a child class loader asks its parent class loader first before searching the sources it manages itself. This mechanism helps ensure that platform classes and classes already loaded at the parent level remain consistent within the loader hierarchy.

Do not assume that the JVM always scans every directory and JAR from scratch on every use of a class. The class loader manages loading and caches already-loaded classes; a class is normally loaded only when needed. Beyond the default class loaders, an application or framework can also create custom class loaders to load plugins, sub-applications, or isolated components.

## 4. Multi-entry classpaths and search order

A classpath can contain multiple directories and JARs:

```text
out/classes
libs/logging.jar
libs/json.jar
libs/database-driver.jar
```

When an unloaded class needs to be found from the classpath of the same class loader, entry order can affect the result. If two entries both contain a class with the same binary name, the class found first according to the loader's rules will be used.

For example:

```text
classpath = old-library.jar : new-library.jar
```

Suppose both JARs contain:

```text
com/example/util/Formatter.class
```

If the loader finds the class in `old-library.jar` first, the application may use the old definition even though `new-library.jar` is also on the classpath.

This is a common cause of confusing errors after upgrading a library: the build file may have added the new JAR while an old JAR still appears earlier on the classpath.

### Avoid having two libraries contain the same class

Two dependencies should not package the same binary class without an explicit reason. These situations can cause:

- Running the wrong old implementation.
- `NoSuchMethodError` when code is compiled against the new API but the runtime loads the old class.
- Inconsistent behavior between development environments and CI due to differing dependency order.
- Type or serialization errors when components have mismatched versions.

When duplicate classes are suspected, inspect the contents of the JARs and the dependency graph rather than simply prepending or appending the new JAR to the classpath.

## 5. Separating entries by operating system

A classpath value is a list of paths. The separator character differs by operating system:

| Operating system | Separator character |
|---|---|
| Windows | Semicolon `;` |
| Linux | Colon `:` |
| macOS | Colon `:` |

Windows example:

```powershell
java -cp "out\classes;libs\helper.jar" com.example.Main
```

Linux/macOS example:

```bash
java -cp "out/classes:libs/helper.jar" com.example.Main
```

If a path contains spaces, wrap the entire classpath value in quotes so the shell passes it as a single argument. Be sure to use the separator appropriate for the running environment; `:` is not a classpath separator on Windows.

## 6. Using `-cp` or `-classpath` when running Java

The Java launcher allows specifying the classpath with either `-cp` or `-classpath`. These two options are equivalent.

Example:

```bash
java -cp out/classes com.example.Main
```

The command tells Java to look for the main class `com.example.Main` in `out/classes` and the specified classpath sources.

If the application needs an additional JAR:

```bash
java -cp "out/classes:libs/helper.jar" com.example.Main
```

On Windows:

```powershell
java -cp "out\classes;libs\helper.jar" com.example.Main
```

When there are many dependencies, you can list each JAR individually or use a wildcard for JARs directly inside a directory.

### Wildcard for a directory containing JARs

The Java launcher supports the `*` wildcard in the classpath to include all JAR files in a directory in the list:

```bash
java -cp "out/classes:libs/*" com.example.Main
```

On Windows:

```powershell
java -cp "out\classes;libs\*" com.example.Main
```

This wildcard applies to JARs directly inside the `libs` directory; it does not recursively scan subdirectories. The order in which JARs are expanded from a wildcard should not be relied upon as a version-selection mechanism. If multiple JARs have duplicate classes, eliminate the conflict or declare the classpath explicitly.

## 7. The CLASSPATH environment variable

The Java launcher can pick up a default classpath from the `CLASSPATH` environment variable when the command does not specify `-cp` or `-classpath`. If this variable is not set, the default user classpath is usually the current directory (`.`).

Example on PowerShell:

```powershell
$env:CLASSPATH = 'out\classes;libs\helper.jar'
java com.example.Main
```

Example on Linux/macOS:

```bash
export CLASSPATH="out/classes:libs/helper.jar"
java com.example.Main
```

However, configuring the classpath globally via an environment variable makes it easy for projects to interfere with one another. A terminal may retain a stale value, causing a program to run on a personal machine but fail in another terminal or on CI.

In application launch scripts, it is best to specify the classpath explicitly with `-cp`, or let the build tool construct the runtime classpath. This approach makes it clear to readers exactly which libraries the application requires.

## 8. Compiling and running a program with the classpath

The classpath has two common roles:

- During compilation, `javac` uses the classpath to find classes referenced by the source code.
- At runtime, the Java launcher passes the classpath to the runtime environment so the class loader can locate classes and resources.

Suppose a project has the following structure:

```text
sample/
├── src/
│   └── com/example/Main.java
├── libs/
│   └── helper.jar
└── out/
```

The `Main.java` source code uses a class from `helper.jar`:

```java
package com.example;

import com.vendor.Helper;

public class Main {
    public static void main(String[] args) {
        System.out.println(Helper.message());
    }
}
```

### Compiling on Linux/macOS

```bash
mkdir -p out/classes
javac -cp libs/helper.jar -d out/classes src/com/example/Main.java
```

`-cp` provides the JAR required by the compiler. `-d` specifies the directory to store compiled classes. Because `Main` belongs to package `com.example`, the resulting file is placed at:

```text
out/classes/com/example/Main.class
```

### Running on Linux/macOS

```bash
java -cp "out/classes:libs/helper.jar" com.example.Main
```

The runtime classpath needs to contain both the compiled application classes and the libraries the application uses.

### Compiling and running on Windows PowerShell

```powershell
New-Item -ItemType Directory -Force out\classes | Out-Null
javac -cp "libs\helper.jar" -d "out\classes" "src\com\example\Main.java"
java -cp "out\classes;libs\helper.jar" com.example.Main
```

Successful compilation does not guarantee the run command will succeed if the runtime classpath is missing a JAR. The two classpaths may be identical, but they do not have to be: the compiler may need annotation processors or compile-only libraries, while runtime needs the libraries actually required for execution.

## 9. Packaging classes into a JAR

A JAR is an archive containing classes and resources organized by path structure. For example, from the `out/classes` directory, you can create a JAR:

```bash
jar --create --file app.jar -C out/classes .
```

The resulting JAR may contain:

```text
app.jar
├── META-INF/
│   └── MANIFEST.MF
└── com/
    └── example/
        └── Main.class
```

When putting `app.jar` on the classpath:

```bash
java -cp app.jar com.example.Main
```

The class loader can locate `com/example/Main.class` inside the JAR.

You can inspect the contents of a JAR with:

```bash
jar --list --file app.jar
```

This command is useful when you suspect a JAR is missing classes or has an incorrect internal package structure.

## 10. Differences between `-cp` and `-jar`

The Java launcher supports two common launch modes:

**Running a main class with an explicit classpath:**

```bash
java -cp "app.jar:libs/helper.jar" com.example.Main
```

You explicitly specify the main class name and the entire classpath to use.

**Running a JAR with a manifest:**

```bash
java -jar app.jar
```

In this case, the JAR's manifest needs to declare `Main-Class`, for example:

```text
Manifest-Version: 1.0
Main-Class: com.example.Main
```

When using `-jar`, the Java launcher reads the main class from the manifest. Other user classpath settings such as `-cp` are not used to supplement the classpath for this launch mode. If the application needs supporting JARs, the manifest can declare the `Class-Path` attribute, or the application must be packaged in a distribution format that includes and loads those dependencies.

Example of a manifest with relative dependencies:

```text
Manifest-Version: 1.0
Main-Class: com.example.Main
Class-Path: libs/helper.jar libs/logging.jar
```

The URLs in the manifest `Class-Path` are resolved relative to the location of the JAR containing the manifest. Therefore, if `app.jar` is at the root directory and the helpers are in `libs/`, the distribution structure must preserve the corresponding paths:

```text
distribution/
├── app.jar
└── libs/
    ├── helper.jar
    └── logging.jar
```

If you move the JAR without moving the dependencies in the corresponding structure, the launcher may fail to find them.

## 11. Nested JARs inside a JAR are not automatically on the classpath

One JAR can contain another JAR as a resource file:

```text
application.jar
├── com/example/Main.class
└── libs/
    └── helper.jar
```

The standard classpath does not automatically open `application.jar`, find JAR files nested inside it, and add them to the classpath. It only processes classpath entries provided through mechanisms supported by the launcher and class loader.

To distribute an application with its dependencies, you can:

- Distribute the application JAR alongside a `libs/` directory and declare the manifest `Class-Path`.
- Build a unified JAR (*fat JAR* or *uber JAR*) containing the application classes and dependency classes in an appropriate structure.
- Use a plugin or launcher framework capable of loading nested JARs via its own mechanism.
- Let a build tool or deployment system construct the runtime classpath and launch the application.

Do not assume that simply copying JARs into `application.jar/libs/` allows the Java launcher to find them.

## 12. Finding resources on the classpath

The classpath is not only for finding `.class` files. A class loader can also locate resources such as:

- `application.properties`.
- Sample JSON or XML files.
- HTML templates.
- Images, schemas, or static data.

Example structure:

```text
out/classes/
├── com/example/Main.class
└── config/
    └── application.properties
```

The application can read the resource through a class loader:

```java
import java.io.InputStream;

public class ConfigLoader {
    public InputStream openConfig() {
        return getClass()
            .getClassLoader()
            .getResourceAsStream("config/application.properties");
    }
}
```

The path passed to `ClassLoader.getResourceAsStream` is resolved from the classpath root and typically does not start with `/`.

`Class.getResource(...)` has slightly different rules:

```java
// Absolute path from the classpath root
var rootResource = ConfigLoader.class.getResource("/config/application.properties");

// Relative path to ConfigLoader's package
var packageResource = ConfigLoader.class.getResource("application.properties");
```

With a leading `/`, `Class.getResource` searches from the root. Without `/`, the path is resolved relative to the calling class's package.

If the resource is not present in any directory or JAR on the runtime classpath, the result may be `null`. A common mistake is having a file in `src/main/resources` that the build process fails to copy into the output directory or JAR.

## 13. Classpath in Maven and Gradle

When using a build tool, you usually do not assemble the JAR list manually. Java plugins and dependency configurations construct the appropriate classpath for each task.

### Gradle: compile classpath and runtime classpath

With the Java plugin, common configurations include:

- `compileClasspath`: dependencies needed when compiling the main source code.
- `runtimeClasspath`: dependencies needed when running the main application or component.
- `testCompileClasspath`: dependencies needed when compiling test code.
- `testRuntimeClasspath`: dependencies needed when running tests.

You can inspect the dependency graph:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

The inputs/outputs of tasks like `compileJava` and `test` are wired from the corresponding source sets and dependency configurations. If you create a custom task to run Java, use the runtime classpath provider from the source set or the application plugin rather than manually scanning a `libs` directory.

### Maven: dependency classpath

The Maven Compiler Plugin uses the appropriate dependencies for compilation. Plugins that run the application or tests also construct classpaths based on scopes and configurations. You can view the dependency graph with:

```bash
mvn dependency:tree
```

If you need to print the actual classpath for a script, the Maven Dependency Plugin provides the `build-classpath` goal, for example:

```bash
mvn dependency:build-classpath -Dmdep.outputFile=target/classpath.txt
```

The output can be used for diagnostics or integration with other tools. In a normal application, let Maven plugins or packaging plugins manage how dependencies are run and distributed.

## 14. Classpath and module path in JPMS

Starting in Java 9, the Java Platform Module System (JPMS) introduced the concept of the module path. Both the classpath and the module path can supply classes to an application, but they have different semantics.

| Classpath | Module path |
|---|---|
| Supplies classes and resources using the traditional classpath model | Supplies modules identified by a module descriptor or automatic module rules |
| Application classes typically belong to the class loader's unnamed module | Classes belong to a named module or an automatic module |
| Does not enforce full `exports`/`requires` boundaries like named modules | JPMS checks module relationships, exports, and readability |
| Main class commonly launched with `-cp` | Modules can be launched with `--module-path` and `--module` |

Classpath example:

```bash
java -cp "app.jar:libs/*" com.example.Main
```

Module path example:

```bash
java --module-path mods -m com.example.app/com.example.Main
```

With the module path, modules usually have a `module-info.java` or are recognized via the automatic module mechanism. Do not confuse `--module-path` with `-cp`: the way Java locates and validates classes differs between the two models.

A legacy application can continue running on the classpath even if its dependencies are not modularized. When migrating to JPMS, you need to consider module names, `requires`, `exports`, split packages, and library compatibility.

## 15. Classpath and custom class loaders

In typical applications, the classpath provided by the launcher or build tool is sufficient. However, some applications require dynamic class loading:

- IDEs loading plugins.
- Application servers isolating individual web applications.
- Plugin systems loading extensions from dedicated directories.
- Script runners or test tools creating separate class loaders.

Java allows creating custom class loaders. A class loader can load classes from custom directories or sources, but it must adhere to principles of delegation, identity, and lifecycle.

Two classes with the same binary name defined by two different class loaders are treated as two distinct runtime types. Therefore, if a plugin and the main application both load a copy of an API class using two independent loaders, a cast error can occur even though the class names are identical.

This is why in plugin or application server environments, identifying which class loader owns a class is just as important as checking whether the classpath contains the JAR.

## 16. Common classpath errors

### `Could not find or load main class`

Common causes:

- The main class name is misspelled.
- The classpath points to the wrong root directory.
- The `.class` file has not been compiled or is not in the expected package structure.
- The run command is missing the output directory or JAR.

For example, if the file is at `out/classes/com/example/Main.class`, use:

```bash
java -cp out/classes com.example.Main
```

Do not use `com/example/Main.class` as the main class name.

### `ClassNotFoundException`

This error typically appears when the application requests loading a class by name, for example via `Class.forName(...)`, and the class loader cannot find the class definition. Check the class name, the runtime classpath, and the class loader performing the request.

### `NoClassDefFoundError`

This error occurs when the runtime needs a class definition that cannot be used. A common case is a class that was present at compile time but missing at runtime. It can also happen if the class previously failed initialization or an earlier linkage error rendered the class unusable.

Check the runtime classpath and dependency graph, and read the `Caused by` section in the stack trace.

### `NoSuchMethodError` or `NoSuchFieldError`

These errors usually indicate that the runtime loaded a different version of a class than the one the code was compiled against. Possible causes include two JARs containing the same class, a transitive dependency selecting an older version, or an unexpected classpath order.

Check the dependency graph, JAR contents, and classpath order. Simply adding a new JAR without removing the old one may not resolve the error.

### `ClassCastException` with two classes of the same name

If the same binary class is loaded by two different class loaders, the two runtime types are not necessarily cast-compatible. The error message may show two classes with the same name along with different loader information. Inspect the class loader architecture and avoid redundantly loading shared APIs across independent loaders unless intentional.

## 17. How to inspect JARs and the classpath when errors occur

When you suspect a class is missing from a JAR, you can inspect its contents:

```bash
jar --list --file libs/helper.jar
```

Look for the entry by package path, for example:

```text
com/vendor/Helper.class
```

If you want to determine which source a class is loaded from, you can enable JVM class-loading logs:

```bash
java -Xlog:class+load=info -cp "out/classes:libs/*" com.example.Main
```

On Windows:

```powershell
java -Xlog:class+load=info -cp "out\classes;libs\*" com.example.Main
```

This log shows the loaded classes and their associated sources. It is helpful when there are many JARs or custom class loaders. Output can be very verbose, so you can filter by the class name or package under investigation.

In Java code, you can check a class's class loader:

```java
System.out.println(Main.class.getClassLoader());
System.out.println(Main.class.getResource("Main.class"));
```

`getResource` can return a URL indicating which directory or JAR the class came from. This is useful for diagnosing classes loaded from an unexpected source.

## 18. Classpath troubleshooting workflow

When an application reports a missing class or uses the wrong version, check in sequence:

1. **Identify the class's binary name.** For example, `com.example.Main` corresponds to `com/example/Main.class`.
2. **Locate the actual file.** Is the file in an output directory or a JAR?
3. **Verify the classpath root.** For a directory, the entry must be the root directory above the package portion; for a JAR, the JAR must contain the proper entry.
4. **Check the run command.** Are `-cp` or `-classpath` present? Is the separator right for the OS? Is `-jar` causing an external classpath to be ignored?
5. **Check compile and runtime separately.** Is the dependency on the compile classpath but missing from the runtime classpath?
6. **Check order and duplicate classes.** Do multiple JARs contain the same binary class?
7. **Check the class loader.** Is the class loaded by a custom loader or a parent loader?
8. **Inspect logs and the dependency graph.** Use `-Xlog:class+load=info`, `gradle dependencies`, or `mvn dependency:tree` to identify the source.

Do not solve errors by randomly copying extra JARs into directories or adding every JAR on the machine to the classpath. Doing so may make the build run temporarily, but it leaves dependencies unmanaged and hard to reproduce.

## 19. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Classpath points directly to the package directory | Classpath points to the root of the package tree, above `com/`, `org/`, etc. |
| JVM searches for `.java` files at runtime | JVM loads `.class` bytecode and resources; source code must be compiled beforehand. |
| `import` in Java automatically adds libraries | `import` only helps reference class names; the build must supply the dependency on the classpath. |
| Having a JAR on disk means the JVM finds it automatically | The JAR must be placed on the classpath or loaded by an appropriate loader. |
| `-cp` and `-jar` can be combined arbitrarily | When using `-jar`, the user classpath from `-cp` is not used as an additional classpath. |
| Wildcard `libs/*` finds JARs in all subdirectories | The wildcard only expands JARs directly inside the specified directory. |
| A JAR nested inside a JAR is found automatically | The standard classpath does not load nested JARs automatically; packaging or loader support is required. |
| Compile classpath and runtime classpath are always identical | Each stage has different needs and build tools manage separate configurations. |
| Classpath and module path are the same | The module path applies the JPMS model with named/automatic modules and module rules. |

## 20. Principles to remember

- Place classpath entries at the root directory containing the package tree or specify JARs directly.
- Use the fully qualified class name when running a main class, e.g., `com.example.Main`.
- Use `-cp`/`-classpath` to make the launch command's classpath explicit.
- Use the right classpath separator: `;` on Windows, `:` on Linux/macOS.
- Check both the compile classpath and the runtime classpath.
- Avoid having multiple JARs contain the same binary class.
- Do not rely on wildcard expansion order to select versions.
- Use manifest `Class-Path` or appropriate packaging/launchers when distributing a JAR with dependencies.
- Do not assume nested JARs are loaded by the standard classpath.
- Distinguish the traditional classpath from the JPMS module path.
- Use class-loading logs and dependency graphs to identify class origins when errors occur.

The classpath is the list of sources a class loader uses to locate bytecode and resources. Understanding how class names map to paths, how directories and JARs are placed on the classpath, and how the launcher and class loaders interact helps you accurately diagnose missing-class errors, wrong-version loads, and differences between compile and runtime environments.
