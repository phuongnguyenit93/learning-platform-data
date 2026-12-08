# Selecting Language Level and Bytecode with `source`, `target`, and `release`

When compiling a Java project with Apache Ant, you need to decide which language features the source code is allowed to use and which Java version the generated `.class` files can run on. These are two related but distinct requirements.

Ant's `<javac>` task provides the `source`, `target`, and `release` attributes to configure compilation compatibility levels:

- `source` selects the Java language level accepted by the compiler.
- `target` selects the bytecode (class file) format generated.
- `release` selects a target Java SE version and simultaneously restricts the platform APIs allowed to be used.

With JDK 9 and later, `--release` is usually the most suitable option when compiling for a Java version older than the JDK in use. If you only set `source` and `target`, source code can accidentally use APIs that only exist in the newer JDK, leading to errors when running on older Java.

After this lesson, you will be able to:

- Distinguish language level, bytecode format, and platform APIs.
- Configure `source` and `target` in the `<javac>` task.
- Use `release` to compile for a specific Java version.
- Understand the limitations of `source`/`target` when compiling with a newer JDK.
- Choose compatibility settings appropriate for your project's JDK and Ant versions.
- Recognize incompatible class file version errors when running an application.

## 1. Three Concepts to Distinguish

To choose the right configuration, separate three questions:

1. **Which Java syntax and language features may the source code be written with?** This is the role of `source`.
2. **Which Java version's format should the compiler use to generate bytecode?** This is the role of `target`.
3. **Which Java SE APIs may the source code reference?** This is what `release` controls alongside language level and bytecode.

For example, you might use JDK 17 to compile an application that needs to run on Java 11. The goal is not just to produce class files readable by a Java 11 JVM; the source code must also avoid calling APIs introduced only in Java 17 or later.

### 1.1. `source`: Language Level

The `-source` option of `javac` defines the Java language version the compiler uses to check source code. It affects the syntax and language features accepted.

For example, when set to Java 8 language level, source code cannot use syntax introduced in later Java versions.

In Ant:

```xml
<javac srcdir="src"
       destdir="build/classes"
       source="1.8"
       includeantruntime="false" />
```

The `source` attribute is passed to the compiler corresponding to the language level option. The value must be supported by the JDK in use.

`source` does not by itself guarantee that the program can run on the corresponding Java version. It primarily restricts the language accepted during compilation.

### 1.2. `target`: Bytecode Format

The `-target` option instructs `javac` to generate class files in the format of a target Java version. The JVM reads the class file format to load and execute classes.

In Ant:

```xml
<javac srcdir="src"
       destdir="build/classes"
       source="1.8"
       target="1.8"
       includeantruntime="false" />
```

Here, `target="1.8"` requests generating bytecode in Java 8 format. A Java 8 JVM can read this format, whereas an older JVM does not necessarily support it.

`target` does not automatically restrict the APIs source code is allowed to call. If using a newer JDK and only setting `source="1.8"` and `target="1.8"`, source code still risks referencing APIs added after Java 8. When running on Java 8, the class may load but fail when calling a nonexistent API.

### 1.3. `release`: Complete Java Release Level

The `--release` option of `javac` was introduced in JDK 9. It combines the constraints needed to compile for a supported Java SE version:

- Language level corresponding to the target version.
- Bytecode format corresponding to the target version.
- The public Java SE API set of the target version.

In Ant, use the `release` attribute of the `<javac>` task when supported by the Ant version and compiler:

```xml
<javac srcdir="src"
       destdir="build/classes"
       release="11"
       encoding="UTF-8"
       includeantruntime="false" />
```

The semantically equivalent command is:

```bash
javac --release 11 -d build/classes src/Main.java
```

With this configuration, a newer JDK rejects source code that calls Java SE APIs introduced only after Java 11, rather than merely producing older bytecode while still referencing newer APIs.

`release` is a clearer way to express compatibility targets when building with JDK 9 or later. Do not combine `release` with `source` or `target` in the same `javac` invocation; these options represent different ways of specifying compilation levels and `javac` does not allow using them together with `--release`.

## 2. Comparing `source`, `target`, and `release`

| Ant Attribute | `javac` Option | Controls | Main Limitation |
|---|---|---|---|
| `source` | `-source` | Accepted syntax and language features. | Does not fully determine platform APIs or target bytecode format. |
| `target` | `-target` | Bytecode/class file format generated. | Does not automatically restrict platform APIs that can be referenced. |
| `release` | `--release` | Language level, bytecode, and Java SE APIs of the target version. | Requires JDK 9 or later and target version must be within the JDK's supported range. |

You can remember them by asking three questions:

```text
source  -> Which Java language level is it written in?
target  -> Which format should class files be generated in?
release -> Which specific Java release is it compiled as?
```

## 3. Why Setting Only `source` and `target` May Not Be Enough

Suppose you use JDK 17 to compile a program that needs to run on Java 11:

```xml
<javac srcdir="src"
       destdir="build/classes"
       source="11"
       target="11"
       includeantruntime="false" />
```

The two attributes above restrict the language level and bytecode format. However, the compiler still sees the platform library of JDK 17. If source code calls a method added only in Java 17, the compiler may accept that call while still generating class files in Java 11 format.

When running on Java 11, the JVM can load the class file but will fail to find the newly used method or class. Depending on when linking occurs, the application may encounter errors such as `NoSuchMethodError` or `NoClassDefFoundError`.

Example illustrating the issue:

```java
public class Example {
    public static void main(String[] args) {
        // Suppose the called API only exists starting in a JDK newer than the target runtime version.
        // Older source/target does not automatically exclude newer APIs from the JDK library in use.
    }
}
```

You do not need to memorize a specific API to understand the problem. What matters is remembering that compatible bytecode does not equate to compatible APIs.

### 3.1. How `--release` Solves the API Problem

With JDK 17, replace the `source`/`target` configuration with `release`:

```xml
<javac srcdir="src"
       destdir="build/classes"
       release="11"
       includeantruntime="false" />
```

At this point, the compiler uses the Java SE API set for Java 11. If source code references an API only present in Java 17, compilation reports an error. Thus, API compatibility errors are caught right during the build step instead of waiting until execution on an older JVM.

`--release` applies to Java SE platform APIs. It does not automatically verify every third-party library. If the project uses an external library, you still must choose a library version compatible with the target Java version and configure dependencies appropriately.

## 4. Bytecode and JVM Compatibility

A `.class` file has a structured format and a version number represented by a major version number. The JVM uses this information to determine whether it supports the class file.

Common values:

| Java Version | Class File Major Version |
|---|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |

A newer Java version's JVM can generally read class files from older versions, within the compatibility range supported by that JVM. An older JVM cannot read class files generated for a newer version.

For example, if a class is compiled into a Java 17 class file and then run with Java 11, the Java 11 JVM may report:

```text
java.lang.UnsupportedClassVersionError
```

The message typically states that the class file has a newer version than the version supported by the runtime.

### 4.1. Class File Version Is Not the Installed JDK Version

The JDK used to compile and the JVM used to run can be two different versions. For example:

```text
Build machine: JDK 17
Compilation level: Java 11
Runtime machine: JVM 11
```

This is a valid situation if the program and all dependent libraries are compatible with Java 11. Using a newer JDK to build does not force the product to require that exact JDK version, provided compilation level and APIs are properly constrained.

### 4.2. Checking Class File Version

The `javap` tool can display class file version information:

```bash
javap -verbose build/classes/com/example/Main.class
```

In the output, look for the `major version` line. For example, `major version: 55` corresponds to Java 11 class file format.

You can also check the runtime version:

```bash
java -version
```

If the application reports `UnsupportedClassVersionError`, compare the class's major version against what the running JVM supports.

## 5. Configuring `source` and `target` in Ant

With JDKs that do not support `--release`, or when separate control over language level and bytecode is needed, `source` and `target` can be used:

```xml
<project name="source-target-demo" default="compile" basedir=".">
    <property name="src.dir" location="src" />
    <property name="classes.dir" location="build/classes" />

    <target name="compile">
        <mkdir dir="${classes.dir}" />
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               source="1.8"
               target="1.8"
               encoding="UTF-8"
               includeantruntime="false" />
    </target>
</project>
```

When running `ant compile`, Ant invokes the compiler with Java 8 language level and Java 8 bytecode format.

### 5.1. `source` and `target` Should Be Set to the Same Level

In most projects, the two values should be identical:

```xml
<javac source="11" target="11" ... />
```

If `source` is set higher than `target`, you may allow syntax or language features that the target bytecode format cannot represent. `javac` has its own restrictions on valid version pairs and may reject unsupported configurations.

If `source` is set lower than `target`, the buildfile may produce bytecode newer than the required language level, reducing compatibility with older JVMs. Unless there is a special reason, keep both values equal or use `release`.

### 5.2. Restricting APIs When Using Older JDKs

When using `source` and `target` to compile for a platform older than the current JDK, ensure the compiler references the target platform's APIs properly. If only the installed JDK's library is used, source code can still call newer APIs.

Prior to JDK 9, the common approach was using `bootclasspath` pointing to the target JDK's platform libraries, when that JDK provided appropriate libraries. Conceptual example:

```xml
<javac srcdir="src"
       destdir="build/classes"
       source="7"
       target="7"
       bootclasspath="${java7.home}/jre/lib/rt.jar"
       includeantruntime="false" />
```

The `rt.jar` path only applies to older JDKs with that layout. Starting with JDK 9, the module system changed how platform libraries are organized and `rt.jar` no longer exists in the old way. With JDK 9 and later, prefer `release` over manually configuring bootclasspath to simulate platform APIs.

## 6. Using `release` in the `<javac>` Task

If the build machine uses JDK 9 or later and the Ant version supports the `release` attribute, this is usually the preferred configuration:

```xml
<project name="release-demo" default="compile" basedir=".">
    <property name="src.dir" location="src" />
    <property name="classes.dir" location="build/classes" />
    <property name="java.release" value="17" />

    <target name="compile">
        <mkdir dir="${classes.dir}" />
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               release="${java.release}"
               encoding="UTF-8"
               includeantruntime="false" />
    </target>
</project>
```

Here, the `java.release` property allows changing the target Java version in one place. Another level can be passed at runtime:

```bash
ant -Djava.release=11 compile
```

The buildfile will instruct the compiler to compile for Java 11. The target version must be within the `--release` range supported by the JDK in use.

### 6.1. Ant and JDK Version Requirements

`--release` is a `javac` option available since JDK 9. The `release` attribute of the `<javac>` task is available in Ant versions that support this feature (Ant 1.9.8 and later). If Ant is too old, it may not recognize the `release` attribute.

Check tool versions:

```bash
ant -version
javac -version
```

If `release` is needed but the Ant version in use does not support the attribute yet, upgrade Ant. Another option is configuring an appropriate compiler argument, but only use this when you thoroughly understand the compiler adapter and how Ant passes arguments to `javac`.

### 6.2. Do Not Mix `release` with `source`/`target`

Do not write configurations like this:

```xml
<javac srcdir="src"
       destdir="build/classes"
       source="11"
       target="11"
       release="11" />
```

`javac` does not allow combining `--release` with `-source` or `-target`. Choose one of the two approaches:

```xml
<!-- Approach 1: JDK 9+ and Ant supports release -->
<javac srcdir="src" destdir="build/classes" release="11" />
```

```xml
<!-- Approach 2: use source and target -->
<javac srcdir="src" destdir="build/classes" source="11" target="11" />
```

With JDK 9 and later, the first approach generally ensures better API compatibility targets.

## 7. Choosing Configuration Based on the Build Environment

Not every project uses the same JDK or Ant version. Choose the configuration based on available tools and the lowest Java version the application must support.

| Compilation Environment | Appropriate Configuration | Notes |
|---|---|---|
| JDK 8, building for Java 8 | `source="1.8" target="1.8"`. | JDK 8 only has Java 8 APIs so there are no newer APIs to call accidentally. |
| JDK 8, building for older Java | `source` + `target` and target JDK's bootclasspath. | Requires the exact platform library of the target Java version. |
| JDK 11/17/21, building for a supported Java version | `release="N"`. | Constrains language, bytecode, and Java SE APIs. |
| Newer JDK, Ant does not support `release` attribute | Upgrade Ant or configure controlled compiler arguments. | Do not assume older Ant understands newer attributes. |

### 7.1. Project Supporting Only One Java Version

If the application only supports Java 17, you can set `release="17"` as the default in the buildfile:

```xml
<property name="java.release" value="17" />
```

Then all compilation targets share this property. This prevents modules from accidentally using different Java levels.

### 7.2. Project Supporting Multiple Java Versions

If releasing multiple variants for different runtimes, create separate build configurations or pass the target property for each build. For example:

```bash
ant -Djava.release=11 compile
ant -Djava.release=17 compile
```

Each build should write outputs to a separate directory if two variants need to coexist:

```xml
<property name="build.dir" value="build" />
<property name="classes.dir" value="${build.dir}/java-${java.release}/classes" />
```

If using the same class output directory for multiple releases, files generated from the previous run may remain and cause confusion. Clean or separate outputs by version.

## 8. Checking and Troubleshooting Compatibility Errors

### 8.1. `UnsupportedClassVersionError`

This error typically occurs when the running JVM is older than the class file format required by the program.

Example message:

```text
java.lang.UnsupportedClassVersionError:
... has been compiled by a more recent version of the Java Runtime
```

Resolution:

1. Identify the actual JVM running via `java -version`.
2. Inspect the class file using `javap -verbose`.
3. Lower `release` to the runtime version to support, if supported by the current JDK.
4. Or upgrade the runtime if the application is permitted to require newer Java.
5. Recompile all modules and check dependent libraries as well.

### 8.2. `NoSuchMethodError` or `NoClassDefFoundError`

These errors can occur when a class file is loaded by the JVM but running code references an API or class not present in the actual runtime. A common cause is using older `source`/`target` while compiling on a newer JDK without restricting APIs.

Resolution:

- Use `release` when possible.
- Check whether third-party libraries are compatible with the target Java version.
- Check the classpath and actual dependency versions at runtime.
- Avoid mixing JARs compiled for incompatible Java levels.

### 8.3. Compiler Does Not Support Requested Level

If the JDK in use is too old, `javac` may report that it does not support the requested `source`, `target`, or `release`. Check `javac -version` and the supported levels list of the compiler itself.

Not every JDK can generate bytecode for every old Java version. For example, a newer JDK may have dropped support for generating class files for very old versions. When the target level falls outside the supported range, use an appropriate JDK or adjust runtime requirements.

### 8.4. Ant and javac Are Not on the Same JDK

In some environments, Ant is launched using one JRE/JDK while the compiler is selected via another configuration or invoked in a separate process. When results do not match expectations, check:

```bash
ant -version
java -version
javac -version
```

On Windows, you can inspect the program paths:

```powershell
where.exe java
where.exe javac
```

On macOS/Linux:

```bash
which java
which javac
```

Make sure Ant is using the expected JDK, and do not confuse the `java` version on `PATH` with the compiler actually invoked by the task.

## 9. Complete Buildfile Example

The following example uses JDK 17 to compile a project for Java 11. Source code and outputs are placed in separate directories:

```xml
<project name="java-release-demo" default="compile" basedir=".">
    <property name="src.dir" location="src" />
    <property name="build.dir" location="build" />
    <property name="java.release" value="11" />
    <property name="classes.dir" location="${build.dir}/java-${java.release}/classes" />

    <target name="clean">
        <delete dir="${build.dir}" />
    </target>

    <target name="init">
        <mkdir dir="${classes.dir}" />
    </target>

    <target name="compile" depends="init">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               release="${java.release}"
               encoding="UTF-8"
               includeantruntime="false"
               debug="true" />
    </target>
</project>
```

Run:

```bash
ant clean compile
```

Or compile for another level supported by the JDK:

```bash
ant -Djava.release=17 clean compile
```

With this configuration, output is organized by Java level:

```text
build/
└── java-11/
    └── classes/
        └── ... .class files ...
```

When switching to Java 17, output goes into `build/java-17/classes`, avoiding mixing class files of two release levels.

## 10. Hands-On Exercise

Create a small Java project:

```text
java-release-lab/
├── build.xml
└── src/
    └── Hello.java
```

`src/Hello.java` file:

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello from Ant");
    }
}
```

Perform the steps:

1. Check `ant -version`, `java -version`, and `javac -version`.
2. Create a `compile` target using `javac` with `source="1.8"` and `target="1.8"`.
3. If using JDK 9 or later and supported by Ant, change the configuration to `release="8"`.
4. Compile the program and use `javap -verbose` to inspect the major version of `Hello.class`.
5. Run the program using a Java 8 runtime if that runtime is available in the environment.
6. Change `release` to a higher Java level, recompile into a separate directory, and compare class files.
7. Try setting `release` together with `source`/`target`, observe the compiler error, and explain why only one configuration approach must be chosen.

Suggested buildfile:

```xml
<project name="java-release-lab" default="compile" basedir=".">
    <property name="src.dir" location="src" />
    <property name="build.dir" location="build" />
    <property name="java.release" value="8" />
    <property name="classes.dir" location="${build.dir}/java-${java.release}" />

    <target name="compile">
        <mkdir dir="${classes.dir}" />
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               release="${java.release}"
               encoding="UTF-8"
               includeantruntime="false" />
    </target>
</project>
```

If the environment does not have JDK 9 or later or Ant does not support the `release` attribute yet, practice with `source`/`target` and note the API limitations of that configuration approach.

### Self-Test Questions

1. What does `source` control during compilation?
2. Which part of a `.class` file does `target` affect?
3. Why can `source="1.8" target="1.8"` when compiling with JDK 17 still generate code calling APIs that do not exist on Java 8?
4. How does `release="8"` differ from the pair `source="1.8" target="1.8"`?
5. Can `release` be used at the same time as `source` and `target`?
6. Why might an older JVM report `UnsupportedClassVersionError`?
7. If `NoSuchMethodError` occurs on an older runtime, what should be checked besides bytecode version?
8. When building for multiple Java versions, why should class output directories be separated?

### Suggested Answers

- `source` specifies the accepted Java syntax and language feature level.
- `target` specifies the generated bytecode/class file format.
- Because `source`/`target` do not automatically restrict the platform APIs provided to the compiler by a newer JDK.
- `release` simultaneously constrains language, bytecode, and Java SE APIs of the target version.
- No. `javac` does not allow combining `--release` with `-source` or `-target`.
- Because the class file was compiled for a newer version than the format supported by the older JVM.
- Check Java SE APIs, third-party libraries, the classpath, and runtime dependency versions.
- To avoid mixing class files across multiple bytecode levels and ensure clear build outputs.

## Conclusion

`source` selects the language level, `target` selects the bytecode format, and `release` combines both with the Java SE APIs of the target version. When using JDK 9 or later, prefer `release` if you need to produce applications compatible with an older Java version. If using `source`/`target`, remember that older bytecode alone is not enough to guarantee API compatibility. Configuring the right Java level in the `<javac>` task, checking JDK/Ant versions, and separating output directories when building multiple releases helps catch compatibility errors right during the build process.
