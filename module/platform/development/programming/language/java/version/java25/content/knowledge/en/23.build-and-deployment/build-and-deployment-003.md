# Configuring --release and Distinguishing It from source, target, and Bytecode Version

A Java project can be compiled with a newer JDK while still needing to run on an older JDK. For example, a development team uses JDK 27 to build, while the deployment environment is standardized on Java 25. In that case, setting only the syntax version and bytecode version is not enough: the source code can still accidentally call an API that only appeared in JDK 27.

The **`--release`** option of `javac` solves this problem by combining three constraints in a single configuration: the language rules of the target release, the Java SE/JDK APIs published in that release, and the corresponding class file format. This is the recommended approach when cross-compiling for a Java version different from the JDK running the compiler.

This lesson belongs to the **Build and Deployment** chapter of the **JAVA_VERSION_JAVA25** module, focusing on **configuring --release and distinguishing it from source, target, and bytecode version**. Examples use Java 25 as the target version, JDK 25/27 as the compiler, and Maven Compiler Plugin or Gradle toolchains as the build tool.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Distinguish the JDK running the compiler, the source language version, the permitted platform APIs, the class-file version, and the JDK running the application.
2. Explain the exact roles of `--source`, `--target`, and `--release`.
3. Understand why the `--source`/`--target` pair does not guarantee API compatibility with an older runtime.
4. Configure `javac --release 25`.
5. Configure the Java release in the current Maven Compiler Plugin.
6. Combine Java toolchains with `options.release` in Gradle.
7. Read the class-file major version and recognize `UnsupportedClassVersionError`.
8. Distinguish bytecode compatibility from compatibility of dependencies, APIs, native libraries, and runtime behavior.
9. Properly handle the limits of preview features during build and deployment.
10. Design CI checks to detect usage of APIs newer than the target runtime.

## 2. Five concepts to separate

When saying an application is "built with Java 25" or "targets Java 25," you need to clarify which aspect is meant.

| Concept | Meaning | Example |
|---|---|---|
| JDK running compiler | The JDK distribution providing javac and build tools | JDK 27 |
| Source level | Syntax and language rules accepted by the compiler | Java 25 |
| Platform API level | Java SE/JDK APIs that source code is allowed to reference | Java 25 APIs |
| Target bytecode | The class file format version produced | Major version 69 |
| Runtime JDK | The JVM executing the application in the deployment environment | JDK 25 or newer |

These concepts are related but not synonymous.

For example, a CI machine can use JDK 27 to run the compiler and produce Java 25–compatible class files. When properly configured with `--release 25`, the compiler checks source against Java 25, restricts platform APIs to Java 25, and generates bytecode with major version 69.

~~~mermaid
flowchart TD
    A["JDK running javac: 27"] --> B["javac --release 25"]
    B --> C["Check Java 25 syntax"]
    B --> D["Check Java 25 APIs"]
    B --> E["Emit major 69 class files"]
    C --> F["Artifact"]
    D --> F
    E --> F
    F --> G["Java 25 or newer runtime"]
~~~

`--release` does not select a JDK installed on the machine, nor does it configure the production JVM. Selecting the compiler JDK and runtime JDK still needs to be managed separately via toolchains, CI images, container base images, or deployment configuration.

## 3. Role of --source

`--source` specifies which Java version's syntax and language rules the compiler accepts.

Example:

~~~bash
javac --source 25 Main.java
~~~

The command tells the compiler to accept source following Java 25 rules. It does not guarantee that the class files will have the Java 25 format, nor does it restrict all referenced APIs down to Java 25.

If `--target` is not specified, the compiler generates class files using the default of the running compiler. If the compiler is JDK 27, the default bytecode may have the JDK 27 format.

`--source` is useful when syntax control is needed in specialized compilation workflows. For cross-compiling an application to run on a specific JDK, using `--source` alone is insufficient.

## 4. Role of --target

`--target` specifies the class-file format version the compiler generates.

Example:

~~~bash
javac --source 25 --target 25 Main.java
~~~

The goal is to produce class files that a Java 25 JVM can understand. However, `--target` does not restrict which APIs source code can call.

The compiler can still see APIs from the running JDK. If JDK 27 provides a method not yet present in JDK 25, source code can compile successfully when only setting target bytecode 25. When running on Java 25, the program may encounter `NoSuchMethodError` or `NoClassDefFoundError`.

`--target` also does not replace choosing the source level. When combining the two separate options, target must be equal to or newer than source.

## 5. Why source and target alone are not enough

Suppose an application needs to run on Java 17, but a developer is using JDK 25. Java 21 added the `List.getFirst()` method. This method is still visible to the JDK 25 compiler even if both source and target are set to 17.

Example:

~~~java
import java.util.List;

class ApiCompatibilityExample {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Binh");
        System.out.println(names.getFirst());
    }
}
~~~

Compiling with JDK 25 using source and target 17:

~~~bash
javac --source 17 --target 17 ApiCompatibilityExample.java
~~~

The compiler can accept the `getFirst()` call because the API being referenced is the JDK 25 API. The class file is generated in Java 17 format, but `List.getFirst()` does not exist in Java 17. When run on Java 17, the program fails when linking the method.

If compiled with the same source using:

~~~bash
javac --release 17 ApiCompatibilityExample.java
~~~

The compiler rejects the `getFirst()` call because that method does not belong to the Java 17 API. The error is caught immediately during the build rather than waiting until runtime.

This is the most important difference between `--release` and manually pairing `--source` with `--target`.

## 6. --release combines three constraints

`--release N` instructs the compiler to:

1. Compile source according to the language rules of Java release N.
2. Check source against the Java SE and JDK APIs published for release N.
3. Generate class files compatible with release N.

Example:

~~~bash
javac --release 25 -d out src/com/example/Main.java
~~~

If running JDK 27, the compiler still generates Java 25 target bytecode and checks APIs against Java 25. Thus, code cannot accidentally call an API introduced in Java 26/27 if that API does not exist in Java 25.

This option was introduced in javac in JDK 9 and is the preferred approach for cross-compilation on modern JDKs.

### 6.1. --release cannot be combined with --source or --target

The following commands are invalid:

~~~bash
javac --release 25 --source 25 Main.java
javac --release 25 --target 25 Main.java
~~~

`--release` already encompasses the roles of both source level and target bytecode. There is no need to redeclare them.

### 6.2. Which APIs does --release check?

The compiler checks the Java SE and JDK APIs defined for the target release, including packages exported by modules of that release. For earlier releases, the API set corresponds to that historical release.

`--release` does not allow using export-opening options to bypass the API set defined for the target release. Nor is it a mechanism to check every API of third-party libraries.

## 7. Bytecode version and class-file major version

Every class file has a pair of major and minor version numbers. The JVM uses them to determine whether the class file format is supported.

Some common versions:

| Java release | Class-file major version |
|---|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

Java 25 generates class files with major version **69**. JDK 27 generates class files with major version **71**.

If a Java 27 class file is placed into an application running on Java 25, the Java 25 JVM does not understand major version 71 and may throw:

~~~text
java.lang.UnsupportedClassVersionError:
... class file version 71.0, this version of the Java Runtime only recognizes class file versions up to 69.0
~~~

This is a different error from `NoSuchMethodError`:

- `UnsupportedClassVersionError`: the JVM does not support the class file format.
- `NoSuchMethodError`: the class file loads, but the referenced method does not exist in the runtime class/API version.

### 7.1. Checking major version with javap

After building:

~~~bash
javap -verbose -classpath out com.example.Main
~~~

In the output, look for the line:

~~~text
major version: 69
~~~

If it shows 69, the class file was generated in Java 25 format. If it shows 71, the artifact contains Java 27 format class files.

Note: checking a single representative class is not enough to prove the entire artifact is compatible. Dependency JARs, generated classes, and other modules may also contain newer class files.

## 8. Example javac configuration for Java 25

Suppose the source structure is:

~~~text
project/
  src/
    com/
      example/
        Main.java
  out/
~~~

Using JDK 25 or a newer JDK that supports release 25:

~~~bash
javac --release 25 -encoding UTF-8 -d out src/com/example/Main.java
~~~

Running on Java 25:

~~~bash
java -cp out com.example.Main
~~~

If using JDK 27 to compile and wanting to check the selected compiler:

~~~bash
javac -version
java -version
~~~

In CI, you must verify the JDK path the build tool actually uses; a developer terminal's result is not necessarily the same as the Maven/Gradle daemon JVM.

## 9. Configuring --release in Maven

Maven Compiler Plugin supports configuring release via the `maven.compiler.release` property or the `release` element in plugin configuration. The current plugin published in Apache documentation is version 3.16.0.

Example configuration in `pom.xml`:

~~~xml
<project>
    <properties>
        <maven.compiler.release>25</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

In the configuration above:

- `maven.compiler.release` passes release 25 to the compiler.
- The plugin version is explicitly locked for reproducible builds.
- Maven uses javac corresponding to the selected JDK/toolchain.
- Source, APIs, and bytecode are verified against Java 25.

You can place `<release>25</release>` directly in the plugin's `<configuration>` section if the project prefers keeping configuration inside the plugin. Choose one configuration approach as the single source of truth to avoid conflicting values.

### 9.1. Running Maven Wrapper

Use the project's Maven Wrapper to lock the Maven version:

~~~bash
./mvnw clean verify
~~~

On Windows:

~~~powershell
.\mvnw.cmd clean verify
~~~

Check the JDK Maven is running on:

~~~bash
./mvnw -v
~~~

Maven Compiler Plugin uses the compiler JDK provided by Maven/toolchains. If you need to compile specifically with JDK 25 to use a Java 25 preview feature, you must choose JDK 25 for the compiler; merely setting release 25 on a JDK 27 compiler does not turn a Java 25 preview feature into a valid JDK 27 preview feature.

## 10. Configuring --release in Gradle

Gradle provides two mechanisms with separate roles:

- Java toolchains select the JDK distribution used for compile/test/Javadoc tasks.
- `options.release` passes the release option to javac to restrict source, APIs, and bytecode.

Example with `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 25
}
~~~

Groovy DSL example in `build.gradle`:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 25
}
~~~

In this example, the toolchain selects JDK 25 to execute Java tasks and `options.release` explicitly confirms the target platform release. If an organization uses JDK 27 as the compiler but wants to produce Java 25 artifacts, it can select toolchain 27 and keep `options.release = 25`; verify the supported Gradle and compiler versions in the build environment.

### 10.1. Toolchains do not replace --release

Configuring only toolchain 25 means the build uses JDK 25. It is not a complete way to express cross-compile requirements when the compiler may be replaced with a different JDK in the future.

Conversely, configuring only `options.release = 25` restricts how the compiler processes source code, but does not select the JDK running Gradle or the JDK used for other tasks.

Combining toolchains and release allows the build to clearly express both the selected JDK and the compatibility target.

## 11. --release does not guarantee full application runtime compatibility

`--release` checks the source being compiled against the APIs of the target JDK release. It does not automatically make every component of the application a compatible artifact.

Check separately:

| Component | Does `--release` check directly? | Required action |
|---|---|---|
| Java source of the module being compiled | Yes | Select the right release |
| Java SE/JDK APIs referenced by source | Yes | Avoid APIs newer than target |
| Generated class files | Yes | Check major version |
| Third-party libraries in dependency graph | Not guaranteed | Choose versions supporting the target runtime |
| Generated classes from annotation processors | Should not be assumed | Check compiler/plugins and generated bytecode |
| Native libraries/JNI | No | Build and test per OS/architecture/runtime |
| Reflection, service loading, resources | Not completely | Run integration tests on the target runtime |
| API behavior changes across JDKs | No | Run tests on the target JDK |
| Container configuration and JVM flags | No | Check image and runtime command |

For example, your source may compile to Java 25 class files, yet a dependent library contains Java 27 class files. When the application runs on Java 25, the JVM will still fail when loading that dependency.

Similarly, a library might have older class files yet invoke new APIs via reflection or load native libraries that only support certain environments. Therefore, compatibility targets must be verified across the entire dependency graph and runtime image.

## 12. Preview features and version limits

Preview features have their own lifecycle and are enabled with `--enable-preview` at both compile time and runtime.

If source uses a Java 25 preview feature, the workflow must use the JDK 25 compiler:

~~~bash
javac --release 25 --enable-preview -d out src/com/example/Main.java
java --enable-preview -cp out com.example.Main
~~~

Class files using Java 25 preview features have major version 69 and minor version 65535. They are only loaded by a Java 25 JVM when preview is enabled.

You cannot use a JDK 27 compiler to enable Java 25 preview features by setting `--release 25`. Preview features are tied to the compiler/runtime's own release; preview classes from an older release are not compatible artifacts to carry over to a new JDK.

If the application does not use preview features, do not enable `--enable-preview` just because you are building with a newer JDK. Keeping builds on finalized APIs reduces constraints when upgrading the runtime.

## 13. Choosing build and runtime JDKs

A pipeline can use a JDK newer than the target runtime to take advantage of modern compilers and tools, provided the target is controlled.

| Goal | Compiler JDK | Release target | Test/production runtime |
|---|---|---|---|
| Standard Java 25 application | JDK 25 | 25 | JDK 25 |
| Cross-compile Java 25 with newer compiler | JDK 27 | 25 | JDK 25 |
| Application using Java 25 preview feature | JDK 25 | 25 + preview | JDK 25 + preview |
| Java 27 application | JDK 27 | 27 | JDK 27 |

Do not infer the target runtime solely from the compiler version. Explicitly declare the runtime JDK in the container image, deployment manifest, or environment configuration.

## 14. Verification in CI/CD

A reliable build pipeline needs to verify multiple layers:

1. Print the JDK version actually used by Maven/Gradle.
2. Build with the release target declared in the repository.
3. Run unit tests using the target runtime.
4. Run integration tests against real dependencies or an equivalent environment.
5. Inspect the artifact's class-file version.
6. Check whether dependencies require a higher JDK than the target runtime.
7. Package and test-run the exact production container image.

Example basic verification steps:

~~~bash
java -version
javac -version
./mvnw -v
./mvnw clean verify
~~~

With Gradle:

~~~bash
java -version
./gradlew --version
./gradlew clean test
~~~

After building, use `javap -verbose` to inspect several representative classes. For multi-module applications, also inspect dependency JARs and generated output; a single class with the right version does not prove all classes are correct.

## 15. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| `invalid flag: --release` | Compiler is too old or not the right javac | Check JDK running compiler; `--release` is supported by javac from JDK 9 |
| `release version 25 not supported` | Compiler JDK does not support release 25 | Use JDK 25 or newer that supports target 25 |
| Source uses new syntax but fails to compile | Source level is lower than the syntax used | Raise release/source within the allowed target runtime |
| `cannot find symbol` when using new API | API does not exist in the selected release | Check API availability; do not lower target just to silence errors |
| `UnsupportedClassVersionError` | A class file is newer than the runtime JVM | Find the high major-version class file and rebuild/align the dependency |
| `NoSuchMethodError` | Class file loads, but runtime API lacks the method | Use `--release` and inspect actual dependencies/APIs |
| Maven uses a different JDK than terminal | Maven Wrapper/IDE/CI picks a different JVM | Check `mvnw -v`, Maven toolchains, and CI image |
| Gradle uses a different JDK than expected | Gradle daemon and Java toolchain are separate choices | Check `./gradlew --version` and toolchain |
| Using `--release` with `--source` or `--target` is rejected | Overlapping responsibilities | Keep only `--release` |
| Preview class does not run on another JDK | Preview is tied to the exact release | Compile and run with the same JDK release having that preview |
| App targets right version but dependency fails to load | Dependency bytecode/API requires a newer JDK | Upgrade/downgrade dependency version and test on target runtime |
| Some modules are right, others are wrong | Inconsistent compiler configuration | Set release in parent/build conventions and verify all compile tasks |

## 16. Hands-on exercises

**Exercise 1 — Comparing source and target:** use JDK 25 to compile the example calling `List.getFirst()` with `--source 17 --target 17`. Run on JDK 17 and explain the method linkage error.

**Exercise 2 — Using release:** compile the same example with `--release 17`. Observe the compiler error and explain why the error surfaces early.

**Exercise 3 — Java 25 target:** use JDK 27 to compile a regular application with `--release 25`. Check the major version using `javap -verbose`.

**Exercise 4 — Maven:** configure `maven.compiler.release` to 25, run Maven Wrapper, and verify the JDK Maven uses.

**Exercise 5 — Gradle:** configure toolchain 25 along with `options.release = 25`. Verify that compile tasks and test tasks use the right toolchain.

**Exercise 6 — Dependencies:** add a library requiring a newer runtime than the target. Determine why source still builds yet the application fails on the older runtime.

**Exercise 7 — Preview:** try compiling a Java 25 preview feature with JDK 25 and with JDK 27. Note the limitations of `--enable-preview`.

**Exercise 8 — CI:** create steps to verify JDK version, release target, class-file major version, and runtime tests.

## 17. Completion checklist

- [ ] Distinguish compiler JDK, source level, platform API, bytecode target, and runtime JDK.
- [ ] Understand that `--source` only controls language rules.
- [ ] Understand that `--target` controls class-file version.
- [ ] Understand why source/target do not restrict platform APIs.
- [ ] Use `--release 25` for Java 25 cross-compilation.
- [ ] Know that `--release` cannot be combined with `--source` or `--target`.
- [ ] Know that Java 25 has class-file major version 69.
- [ ] Know that JDK 27 has class-file major version 71.
- [ ] Inspect bytecode with `javap -verbose`.
- [ ] Configure Maven Compiler Plugin release.
- [ ] Combine Gradle Java toolchain and `options.release`.
- [ ] Check dependencies and generated classes separately.
- [ ] Understand that preview classes require compiler/runtime from the same release.
- [ ] Run tests on the actual runtime JDK.
- [ ] Have compatibility checks in CI/CD.

## Official references

- [The javac Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): definitions of `--release`, `--source`, `--target`, and restrictions when compiling for another release.
- [The javac Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): current semantics of compiler options and cross-release support.
- [JEP 247 — Compile for Older Platform Versions](https://openjdk.org/jeps/247): design of `--release`.
- [Java SE 25 — ClassFile](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.html): Java 25 major version 69 and minor version for preview classes.
- [Java SE 27 — ClassFile](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html): JDK 27 major version 71.
- [JVM Specification — Class File Format](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html): class file structure and versions.
- [Preview Features — Java 25](https://docs.oracle.com/en/java/javase/25/language/preview-language-vm-features.html): enabling preview in compiler/runtime and compatibility limits across releases.
- [Apache Maven Compiler Plugin — Setting the --release](https://maven.apache.org/components/plugins/maven-compiler-plugin/examples/set-compiler-release.html): configuring release with Maven Compiler Plugin.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): combining toolchains with the release flag and distinguishing from source/target compatibility.

## Conclusion

`--source` controls the accepted Java syntax, `--target` controls the generated class file format, and **`--release` combines source level, platform APIs, and bytecode target in a single consistent configuration**. Therefore, when building a Java 25 application with JDK 25 or a newer JDK to run on Java 25, prefer `--release 25`.

Toolchains select the right JDK for the compiler and build tasks; the release flag controls source and bytecode compatibility; runtime tests verify that the artifact and its dependencies actually work in the deployment environment. **These three layers of control must be explicitly represented in build configuration and CI/CD to prevent compatibility errors that only appear after release.**
