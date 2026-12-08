# Configuring javac with srcdir, destdir, and Package Structure

In Apache Ant, the `javac` task invokes the Java compiler to convert `.java` source code into `.class` bytecode. For the compiler to find the right source code and write results to the right location, the buildfile needs to clearly configure the source directory (`srcdir`), output directory (`destdir`), and the package structure of the Java code.

These three parts are directly related: `srcdir` defines one or more source roots; the `package` declaration in each Java file defines the fully qualified class name; `destdir` is the root where Ant writes package directories and `.class` files. Understanding this relationship properly makes it possible to organize maintainable source code, compile multiple packages, and reuse configurations across different targets.

## 1. What Does the javac Task Do?

`javac` is Ant's built-in Java compilation task. The task identifies the source files to compile, prepares the classpath, and invokes the compiler adapter corresponding to the JDK in use.

Minimal example:

```xml
<target name="compile">
    <mkdir dir="build/classes" />

    <javac
        srcdir="src"
        destdir="build/classes"
        includeantruntime="false" />
</target>
```

In this example:

- `srcdir="src"` defines the root directory containing the Java source code.
- `destdir="build/classes"` defines the root directory to write bytecode.
- `mkdir` ensures the destination directory exists before compilation.
- `includeantruntime="false"` avoids automatically adding Ant's runtime libraries to the compilation classpath.

If `destdir` is not specified, the compiler may write `.class` files alongside the source files. For a project with separate build output, `destdir` should be specified to keep the source tree and the output tree separate.

## 2. srcdir Is the Source Root

`srcdir` specifies the root directory that Ant uses to search for source files. The path in `srcdir` is not the path to a specific package; it is the starting point of the package tree.

Example source code structure:

```text
project/
├── build.xml
└── src/
    └── com/
        └── example/
            └── app/
                ├── Main.java
                └── service/
                    └── GreetingService.java
```

In `Main.java`:

```java
package com.example.app;

import com.example.app.service.GreetingService;

public class Main {
    public static void main(String[] args) {
        GreetingService service = new GreetingService();
        System.out.println(service.greet("Ant"));
    }
}
```

In `GreetingService.java`:

```java
package com.example.app.service;

public class GreetingService {
    public String greet(String name) {
        return "Hello, " + name;
    }
}
```

The source root is `src`. From that root, the path `com/example/app/Main.java` corresponds to the package `com.example.app`; the path `com/example/app/service/GreetingService.java` corresponds to the package `com.example.app.service`.

Declaring `srcdir="src"` helps Ant find source files in this directory tree. If `srcdir` is set directly to `src/com/example/app`, Ant treats that directory as the new root; this setting can make searching for subpackages or dependent sources no longer match the project structure.

## 3. Package Determines the Fully Qualified Class Name

In Java, a package is defined by the `package` statement at the top of the source file. For example:

```java
package com.example.app.service;

public class GreetingService {
}
```

The fully qualified class name is `com.example.app.service.GreetingService`. Dots in the package name correspond to directory levels when storing source and class files in the standard package structure:

```text
com.example.app.service.GreetingService
                 ↓
com/example/app/service/GreetingService.java
```

The Java compiler uses the package declaration to determine the class name. The source directory tree should reflect the package so that source code is easy to find, so that the compiler can locate dependent sources via the source path, and so that build tools and IDEs all follow a consistent structure.

If a file does not have a `package` declaration, the class belongs to the default package. In that case, the source file usually resides directly under the source root and the class file is written directly under `destdir`. For real-world applications, classes should be placed in clearly named packages rather than leaving application classes in the default package.

## 4. destdir Is the Root of the Class Output Tree

`destdir` specifies the root directory where the compiler writes `.class` files. Package levels are created beneath this directory according to the class's package declaration.

With the source structure above and the configuration:

```xml
<javac srcdir="src" destdir="build/classes" />
```

Expected result:

```text
project/
├── src/
│   └── com/example/app/
│       ├── Main.java
│       └── service/GreetingService.java
└── build/
    └── classes/
        └── com/example/app/
            ├── Main.class
            └── service/GreetingService.class
```

`build/classes` is the classpath root for the newly compiled classes. When running the application, the JVM needs the classpath pointing to `build/classes`, not directly to `build/classes/com/example/app`.

Example of running the main class:

```shell
java -cp build/classes com.example.app.Main
```

The package path is inferred by the JVM from the fully qualified class name. Therefore, when packaging a JAR, the contents inside `build/classes` are typically placed into the archive so that the package paths are preserved.

## 5. Distinguishing srcdir, destdir, and classpath

These three configurations serve different purposes and are not interchangeable:

| Attribute | What is it used for? | Example |
|---|---|---|
| `srcdir` | Locate `.java` source files to compile | `src/main/java` |
| `destdir` | Write compiled `.class` bytecode | `build/classes` |
| `classpath` | Provide classes and libraries referenced by source code during compilation | `lib/api.jar` or `build/classes` |

For example, an application uses an external library `lib/greeting-api.jar`:

```xml
<path id="compile.classpath">
    <fileset dir="lib">
        <include name="*.jar" />
    </fileset>
</path>

<target name="compile">
    <mkdir dir="build/classes" />

    <javac
        srcdir="src"
        destdir="build/classes"
        classpathref="compile.classpath"
        includeantruntime="false"
        encoding="UTF-8" />
</target>
```

`classpathref` references a Path declared with an `id`. A nested `<classpath>` element can be used instead of `classpathref` if you want to place the configuration directly inside the task:

```xml
<javac srcdir="src" destdir="build/classes" includeantruntime="false">
    <classpath>
        <fileset dir="lib">
            <include name="*.jar" />
        </fileset>
    </classpath>
</javac>
```

If source code references classes in a previously compiled module, that module's output directory can be added to the classpath. It is important to distinguish the source root from the classpath: the source root provides `.java` source code; the classpath provides compiled classes or libraries that the compiler needs to look up to resolve references.

## 6. Compiling from Multiple Source Roots

A project may split source code into multiple source roots, such as main code, generated code, or supplemental code:

```text
project/
├── src/main/java/
├── src/generated/java/
└── build/classes/
```

Multiple source directories can be passed through the `srcdir` attribute in path form or by using nested `<src>` elements:

```xml
<javac destdir="build/classes" includeantruntime="false">
    <src path="src/main/java" />
    <src path="src/generated/java" />
</javac>
```

Each directory is an independent source root. For example, if `src/generated/java` contains `com/example/model/Customer.java` declaring `package com.example.model;`, the class is written under `build/classes/com/example/model/Customer.class` alongside classes from the main source root.

When using multiple source roots, avoid having the same class or the same source path appear in multiple places. If two files declare the same fully qualified class name, the compiler may report a duplicate class error or the outcome may depend on how sources are passed into the compilation.

## 7. Selecting Source Files with includes and excludes

The `javac` task supports include and exclude patterns to restrict which source files are compiled. By default, Ant searches for Java files matching `**/*.java` inside the source root.

Example of skipping test code and generated code:

```xml
<javac
    srcdir="src"
    destdir="build/classes"
    includes="**/*.java"
    excludes="**/test/**,**/generated/**"
    includeantruntime="false" />
```

Patterns are evaluated relative to the source root. `*` matches characters within a single path segment; `**` can span across multiple directory levels. If there are multiple source groups that need to be compiled with different policies, separate targets or appropriate nested source/path elements can be used.

Do not arbitrarily exclude a package just because its directory name contains the word `test` or `generated`. Ensure that exclusion patterns match the actual structure and do not accidentally exclude code that the application needs.

## 8. Encoding and Compilation Options

When source code contains Vietnamese or non-ASCII characters, the `encoding` attribute helps the compiler read files using the charset used when saving them:

```xml
<javac
    srcdir="src"
    destdir="build/classes"
    encoding="UTF-8"
    includeantruntime="false" />
```

If the encoding does not match, the compiler may report illegal character errors or misinterpret literals in the source code. UTF-8 should be standardized for source code and `encoding="UTF-8"` should be explicitly configured in the buildfile.

Other commonly used attributes:

| Attribute | Meaning |
|---|---|
| `debug` | Request generation of debug information in bytecode |
| `deprecation` | Display information about usage of deprecated APIs |
| `nowarn` | Disable compiler warnings as supported by the compiler adapter |
| `source` | Accepted source language/syntax version |
| `target` | Target bytecode version |
| `includeantruntime` | Whether to include Ant's runtime libraries in the compilation classpath |

Configuration example:

```xml
<javac
    srcdir="src"
    destdir="build/classes"
    encoding="UTF-8"
    debug="true"
    deprecation="true"
    source="17"
    target="17"
    includeantruntime="false" />
```

The `source` and `target` values must match the JDK/compiler being run and the application's compatibility requirements. With modern JDKs, consider the `--release` mechanism if you want to constrain both the language version and the platform API; support for passing this option depends on the Ant version and compiler adapter. Do not assume `source`/`target` automatically restricts all APIs of a newer JDK.

## 9. Complete Buildfile Example

The example below compiles main source code and generated source code into the same class output directory. JAR libraries in `lib` are added to the classpath.

```xml
<project name="javac-package-example" default="compile">

    <property name="main.src" value="src/main/java" />
    <property name="generated.src" value="src/generated/java" />
    <property name="classes.dir" value="build/classes" />

    <path id="compile.classpath">
        <fileset dir="lib">
            <include name="*.jar" />
        </fileset>
    </path>

    <target name="clean">
        <delete dir="build" />
    </target>

    <target name="compile" depends="clean">
        <mkdir dir="${classes.dir}" />

        <javac
            destdir="${classes.dir}"
            encoding="UTF-8"
            debug="true"
            includeantruntime="false">

            <src path="${main.src}" />
            <src path="${generated.src}" />
            <classpath refid="compile.classpath" />
        </javac>
    </target>

</project>
```

Suppose the source tree is:

```text
src/main/java/com/example/app/Main.java
src/main/java/com/example/app/service/GreetingService.java
src/generated/java/com/example/model/Customer.java
```

And the package in each file matches its path:

```java
// Main.java
package com.example.app;

// GreetingService.java
package com.example.app.service;

// Customer.java
package com.example.model;
```

After running `ant compile`, the class output tree looks like:

```text
build/classes/
└── com/
    └── example/
        ├── app/
        │   ├── Main.class
        │   └── service/
        │       └── GreetingService.class
        └── model/
            └── Customer.class
```

Both source roots are compiled into the same `destdir`. The package structure is preserved, so the application can run with `build/classes` as the classpath root.

## 10. Incremental Compilation and Cleaning Output

Ant's `javac` task can avoid recompiling source files whose corresponding class files are considered newer. The comparison is based on file metadata and the compilation rules of the task/compiler adapter. This is a basic incremental mechanism, not a complete dependency analysis system like some modern build tools.

If the classpath, compiler version, or compilation configuration changes, old classes may no longer accurately reflect the new configuration. In that case, a `clean` target that deletes old output before compiling helps avoid retaining stale bytecode.

```xml
<target name="clean-classes">
    <delete dir="build/classes" />
</target>

<target name="compile-clean" depends="clean-classes">
    <mkdir dir="build/classes" />
    <javac
        srcdir="src/main/java"
        destdir="build/classes"
        encoding="UTF-8"
        includeantruntime="false" />
</target>
```

It is not necessary to clean before every compile if incremental builds are required. You can keep two separate targets: `compile` for routine compilation and `compile-clean` to force regenerating all class output when configuration changes or a clean build check is needed.

## 11. Common Errors When Configuring javac

| Symptom | Common Cause | Resolution |
|---|---|---|
| Ant does not find source files | `srcdir` points to the wrong source root or includes exclude the files | Check source directory, include/exclude patterns, and directory structure |
| Imported package or class not found | Missing library on the classpath or missing required source root | Check `classpath`, nested `src`, and compilation dependencies |
| Class files placed next to source files | `destdir` is not configured | Specify a separate output directory and create it before compiling |
| Class not found when running application | Wrong classpath root used, pointing to a subpackage directory instead of output root | Set classpath to `destdir`, e.g., `build/classes` |
| Class files located in unexpected package | `package` declaration in source does not match expected structure | Check the package statement and corresponding directory tree |
| Vietnamese characters corrupted or compiler reports illegal character | Source encoding does not match encoding used by compiler | Declare `encoding` matching the source, usually UTF-8 |
| Ant includes unwanted classes in classpath | Ant runtime is automatically added to compilation classpath | Set `includeantruntime="false"` and declare required dependencies explicitly |
| Old classes remain after renaming packages or deleting source | Incremental compile does not delete all stale outputs | Run a clean target before recompiling |
| Incompatible Java version error | Incompatible `source`/`target` or JDK compiler | Align JDK version and compilation configuration; consider `--release` when needed |

When troubleshooting, check in order: source root, package statement, classpath, destdir, encoding, and compiler version. This helps determine whether the error occurs at source discovery, dependency resolution, or bytecode output.

## 12. Workflow for Organizing srcdir, destdir, and Packages

When configuring compilation for a Java project with Ant, follow this sequence:

1. Define one or more source roots, typically `src/main/java` and `src/generated/java`.
2. Ensure Java files declare packages matching the directory structure beneath the source root.
3. Choose a separate `destdir`, such as `build/classes`, as the classpath root of compilation outputs.
4. Declare the classpath for libraries and modules referenced by the source code.
5. Set encoding and compiler options appropriate for the target JDK.
6. Restrict sources with include/exclude when the project has multiple distinct code groups.
7. Separate the clean target from the compile target so you can choose between incremental builds and clean compilation.
8. Inspect the class output tree and run the main class using the classpath root to confirm packages are preserved properly.

`srcdir` defines where Ant looks for source code; the package statement defines the fully qualified class name; `destdir` defines the root for storing bytecode by package structure. When these three parts are consistent, subsequent tasks can clearly use the class output directory to run the application or package a JAR.
