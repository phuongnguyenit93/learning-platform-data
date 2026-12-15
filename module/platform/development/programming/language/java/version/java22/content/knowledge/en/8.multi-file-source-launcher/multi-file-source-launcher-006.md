# Combining Source Code with Libraries on the Classpath and Detecting Class Conflicts

Starting in Java 22, the `java` launcher can run a program consisting of multiple `.java` files without manually compiling each file beforehand. In source-file mode, the launcher automatically locates and compiles the required source files in the program's directory tree. You can also pass libraries packaged as JARs via `--class-path` so the source code can use external classes.

This feature was standardized in JEP 458 and remains an official feature on current JDKs, including JDK 27. It is not a preview or incubator API. This lesson focuses on combining source files with JARs on the classpath and identifying class name collision cases that can cause the program to fail to compile or run incorrectly.

## 1. Source-File Mode and the Multi-File Source Launcher

Source-file mode is selected when the first non-option argument to `java` is a path to a `.java` file, or when `--source` is used. For example:

```bash
java Main.java
```

With JEP 458 in Java 22, the launcher extends source-file execution so it can automatically find other source files referenced by the main class. Source files must follow the package structure in the directory tree. The launcher compiles them in memory and loads the compiled classes to run the program.

For example, if the main class declares `package demo;` and is located at `src/demo/Main.java`, the `src` directory is the source root. A `demo.MessageHelper` class referenced from `Main` will be looked up at `src/demo/MessageHelper.java`.

```text
project/
├── src/
│   └── demo/
│       ├── Main.java
│       └── MessageHelper.java
└── lib/
    └── commons-lang3.jar
```

The launcher uses the source root as the source path to locate dependent source files. There is no need to list `MessageHelper.java` in the launch command, provided the file resides at the correct package path and is referenced from the program.

## 2. Adding JAR Libraries to the Classpath

`--class-path` (abbreviated `-cp`, also available as `-classpath`) accepts a list of directories, JARs, or ZIPs containing the classes to use. In source-file mode, the launcher applies this option to both the compilation environment and the runtime environment. Therefore, required libraries must be present on the classpath when invoking `java`.

For example, suppose the program uses `StringUtils` from Apache Commons Lang. The JAR file has been placed at `lib/commons-lang3.jar`.

`src/demo/Main.java`:

```java
package demo;

public class Main {
    public static void main(String[] args) {
        String name = args.length == 0 ? "java" : args[0];
        MessageHelper helper = new MessageHelper();
        System.out.println(helper.greeting(name));
    }
}
```

`src/demo/MessageHelper.java`:

```java
package demo;

import org.apache.commons.lang3.StringUtils;

final class MessageHelper {
    String greeting(String name) {
        if (StringUtils.isBlank(name)) {
            return "Hello, guest";
        }

        return "Hello, " + StringUtils.capitalize(name.trim());
    }
}
```

Run from the `project` directory on Linux or macOS:

```bash
java --class-path "lib/commons-lang3.jar" src/demo/Main.java java
```

On Windows:

```powershell
java --class-path "lib\commons-lang3.jar" src\demo\Main.java java
```

Output:

```text
Hello, Java
```

In the command above:

- `--class-path` helps the compiler find `org.apache.commons.lang3.StringUtils` in the JAR and helps the application class loader load that class when the program runs.
- `src/demo/Main.java` is the launched source file. From package `demo` and the file location, the launcher determines `src` as the source root.
- `MessageHelper.java` is located automatically because `Main` references `MessageHelper` in the same package.
- `java` after the source file name is an argument passed to `main(String[] args)`, not a launcher option.

Launcher options such as `--class-path` must be placed before the source file. Arguments placed after the source file are passed to the program. If you place `--class-path` after `Main.java`, it becomes an application argument and no longer configures the classpath.

### Multiple Libraries on the Classpath

Classpath entries are separated by a colon (`:`) on Linux/macOS and a semicolon (`;`) on Windows:

```bash
# Linux/macOS
java --class-path "lib/commons-lang3.jar:lib/json.jar" src/demo/Main.java
```

```powershell
# Windows
java --class-path "lib\commons-lang3.jar;lib\json.jar" src\demo\Main.java
```

You can use a wildcard to include all JARs in a directory on the classpath:

```bash
java --class-path "lib/*" src/demo/Main.java
```

The wildcard only includes JARs directly inside the `lib` directory; it does not search subdirectories recursively. The expansion order of JARs from a wildcard is not guaranteed. If the application has multiple versions of a library or JARs containing classes with duplicate names, list each JAR explicitly in order instead of relying on `lib/*`.

`--class-path` overrides the value from the `CLASSPATH` environment variable. If no classpath is passed and the `CLASSPATH` variable is not set either, the default classpath is the current directory (`.`).

## 3. How Source Classes and Classpath Classes Are Loaded

In source-file mode, classes compiled from the source tree are loaded by a dedicated class loader. This class loader delegates class lookup to the application class loader, which is the loader that normally loads classes from the classpath. This creates a clear visibility direction for dependencies:

```mermaid
flowchart TD
    Source[Source class loader] -->|delegates class lookup| App[Application class loader]
    App --> Jars[Libraries on classpath]
    Source --> Memory[Classes compiled from source tree]
    Main[Main.java and source dependencies] --> Source
    Main -->|can reference| Jars
    Jars -.->|cannot reference back| Memory
```

Because the source class loader delegates to the application class loader:

- Source code compiled in the source tree can reference classes in JARs on the classpath.
- Classes inside a JAR on the application classpath cannot reference back to classes declared only in source files of that run. When the library JAR was compiled, the in-memory compiled source classes did not yet exist on the library's classpath.
- Source classes are compiled in memory and are not written as `.class` files to the project directory.

This model is suitable for small programs, learning examples, command-line utilities, or API experiments. If a library needs to call back into application classes, package the shared API into a library visible to both sides, or use a standard build workflow to compile mutually dependent parts.

## 4. Detecting Class Name Collisions

A class is identified at runtime by its binary name and the class loader that defined it. Because source-file mode uses a dedicated class loader for source classes, having the same class name appear in multiple places can lead to errors or cause the program to use the wrong version.

### 4.1. Collision with the Launched Class Name

Suppose a source file declares `package demo;` and the launched class is `demo.Main`. If a directory or JAR on the application classpath also contains the `demo.Main` class, the launcher reports an error. This case is explicitly specified by source-file mode: the classpath must not contain a class with the same name as the class launched from a source file.

Example of a problematic structure:

```text
project/
├── src/demo/Main.java
└── lib/legacy-app.jar
    └── demo/Main.class
```

If `legacy-app.jar` contains `demo.Main`, the following command will fail to launch:

```bash
java --class-path "lib/legacy-app.jar" src/demo/Main.java
```

Change the package or name of the launched class, or remove the JAR containing the duplicate class from the classpath. If you need to run the `demo.Main` class packaged inside the JAR, use the appropriate class/JAR execution mode instead of source-file mode for the same class name.

### 4.2. Collision Between a Source Dependency and a JAR

For example, the source tree contains `demo.MessageHelper.java`, while a JAR on the classpath also contains `demo.MessageHelper`. You should not rely on an assumption that the source file always overrides the class in the JAR. The source class loader delegates to the application class loader; the classpath can provide the identically named class before the source loader defines that class itself. The launcher only specifies an explicit error for collisions with the launched class; do not rely on a general override rule for all source dependencies.

To avoid hard-to-diagnose bugs:

- Do not declare the same fully qualified class name in both the source tree and a library JAR.
- If you want to use the source version, remove the JAR containing the same class from the classpath or rename the package of the source class.
- If you want to use the version in the JAR, delete or rename the duplicate source dependency.

### 4.3. Class Collisions Across Multiple JARs

The classpath may contain multiple JARs defining the same fully qualified class name, such as two different versions of a library. The application class loader only defines one class per name within that loader; classpath order affects which copy is found. If the program was compiled against the API of one version but runtime loads another version, errors such as `NoSuchMethodError`, `NoSuchFieldError`, or `AbstractMethodError` can occur.

Example:

```text
lib/
├── library-v1.jar   # com.example.Client has method send(String)
└── library-v2.jar   # com.example.Client has method send(String, int)
```

If both JARs are on the classpath, the program may load a version incompatible with the one expected by the source code. The fix is to choose a single version, remove the duplicate dependency, or intentionally adjust the classpath order. Do not use a wildcard when a directory contains multiple versions of the same library because the JAR expansion order is unspecified.

### 4.4. Checking Where a Class Is Actually Loaded From

You can ask the JVM to log class loading using Unified Logging:

```bash
java -Xlog:class+load=info --class-path "lib/*" src/demo/Main.java
```

Search the log for the suspicious class name and check its load source. This is useful when the program runs but uses the wrong version of a class.

You can check a class's class loader directly inside the program:

```java
import org.apache.commons.lang3.StringUtils;

System.out.println(StringUtils.class.getClassLoader());

var codeSource = StringUtils.class.getProtectionDomain().getCodeSource();
System.out.println(
    codeSource == null ? "Unknown source" : codeSource.getLocation()
);
```

`getClassLoader()` indicates the loader that defined the class. `getProtectionDomain().getCodeSource()` usually reports the JAR or directory location containing the class; the value can be `null` depending on how the class was loaded. You can use `jar --list --file path/to/library.jar` to check whether a JAR contains a class path such as `demo/MessageHelper.class`.

## 5. Limitations to Know When Using the Source Launcher

The source launcher is convenient for concise programs, but it does not replace a full build workflow:

- The launcher automatically searches for dependent sources within the source root computed from the launched file's package. Source files outside this tree are not automatically found by adding an arbitrary directory as when configuring `javac --source-path`.
- Annotation processing is disabled in source-file mode, equivalent to `-proc:none`. Therefore, you cannot expect annotation processors on the classpath to generate source code during this run.
- The launcher provides no way to pass arbitrary compiler options such as `-processor` or `-Werror`.
- If `module-info.java` is present at the source root, classes in the source tree are placed in a named module. If not, they run in an unnamed module. The examples in this lesson use the classpath and do not declare `module-info.java`.
- `-jar` uses the specified JAR as the source of user classes and ignores other classpath settings. When launching a source file with dependent libraries, use `--class-path` as shown in the examples rather than `-jar`.

If a project needs annotation processing, multiple source roots, compiler flags, packaging, or complex dependency management, use `javac` with a build tool such as Maven or Gradle. The source launcher remains useful for quickly running a small group of source files with prebuilt JARs.

## 6. Error Troubleshooting Guide

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| `package ... does not exist` or `cannot find symbol` for a library class | JAR is not on the classpath, path is wrong, or transitive dependency is missing | Check `--class-path`, JAR location, and dependent JARs. |
| Cannot find dependent source class | Source file is at the wrong package path or outside the source root | Place the file according to the package structure under the launched class's source root. |
| Launcher reports that the launched class already exists on the classpath | A JAR/directory has the same fully qualified name as the class run from the source file | Rename/repackage or remove the duplicate class from the classpath. |
| `NoSuchMethodError` or `NoSuchFieldError` | Runtime loaded a library version incompatible with the API used by the source code | Remove duplicate JARs, choose the right version, and check classpath order. |
| A JAR on the classpath needs to call a class in the source tree | Dependency direction is reversed relative to the source launcher's class loader model | Package the shared API as a library or switch to a standard build workflow. |

## 7. Takeaways

JEP 458 allows `java Main.java` to automatically find and compile source dependencies from the source root, while `--class-path` provides the JAR libraries needed for both compile time and runtime. Place the classpath option before the source file, keep the source tree aligned with the package structure, and include only the necessary JARs on the classpath.

When checking for collisions, watch out for three cases: a launched class colliding with a class on the application classpath causes an error; a source dependency colliding with a class in a JAR may be resolved via the parent class loader; and multiple JARs containing the same class can cause runtime to load the wrong version. Use an explicit classpath, avoid duplicate definitions of fully qualified names, and inspect `-Xlog:class+load=info` when you need to determine a class's origin.

The multi-file source launcher is a stable feature as of Java 22 and continues to be available in JDK 27. There is no need to enable preview flags or use incubator APIs. Use it for small programs, experiments, and simple utilities; for applications requiring build control, annotation processing, modules, or complex dependencies, switch to a full compilation and packaging workflow.

## References

- [JEP 458: Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458)
- [The `java` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [ClassLoader — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ClassLoader.html)
- [The `javac` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Launching Simple Source-Code Programs — dev.java](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/)
