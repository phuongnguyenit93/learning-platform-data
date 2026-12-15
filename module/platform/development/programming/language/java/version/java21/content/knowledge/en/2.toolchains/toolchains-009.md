# Verifying JDK 21 Support for Plugins, Libraries, and Annotation Processors

A project truly supports JDK 21 only when the entire build chain and application execution work on this JDK. Setting `source` or `target` to 21 is not enough: build plugins may fail to run on the Gradle or Maven JVM, libraries may require bytecode or APIs newer than Java 21, and annotation processors may be incompatible with the `javac` version in use.

This article explains how to verify each layer, how to interpret common errors, and how to confirm the outcome with a clean build on JDK 21.

## 1. Distinguishing Compatibility Layers

When evaluating a project, separate at least these four questions:

| Component | What to Confirm | JVM or Execution Environment |
|---|---|---|
| Build tool and plugins | Can Maven/Gradle and its plugins start and execute tasks on JDK 21? | JVM running Maven or the Gradle daemon |
| Compiler and toolchain | Which JDK compiles the source code, and is the output at the Java 21 level? | JDK selected for the compiler |
| Libraries and dependencies | Are the bytecode, Java APIs, and runtime behavior of each dependency compatible with JDK 21? | JVM running the application or tests |
| Annotation processors | Can the processor be loaded, run, and generate code properly with the compiler in use? | JVM running `javac` |

These environments can differ. For instance, the Gradle daemon may run on one JDK while the Java toolchain uses JDK 21 to compile and run tests. Similarly, Maven can run on one JDK and select a different compiler JDK via toolchains or fork configuration. Therefore, always identify the actual JVM for each step before concluding compatibility.

## 2. Identifying Which JDK Is Being Used

Run the following commands in the actual build environment, preferring the wrapper committed with the project:

```bash
java -version
javac -version
mvn -version
./mvnw -version
./gradlew --version
```

On Windows, use `mvnw.cmd` and `gradlew.bat`. `mvn -version` and `./gradlew --version` show the JVM running Maven or Gradle. Cross-check the output against `JAVA_HOME`, `PATH`, and CI configuration to catch cases where a local machine uses JDK 21 while the pipeline uses a different JDK.

With Gradle, you can inspect the JDKs discovered for toolchains with:

```bash
./gradlew javaToolchains
```

With Maven, also check Maven Toolchains configuration if the project uses a separate compiler JDK. The JDK running Maven plugins remains Maven's JVM; choosing a compiler toolchain does not automatically switch the plugin execution JVM.

### Configuring the Toolchain and Java 21 Compilation Level

With Gradle Kotlin DSL (`build.gradle.kts`), declare the toolchain and target API level:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 21
}
```

The toolchain selects the JDK for toolchain-aware Java tasks. It does not change the JVM running the Gradle daemon; therefore, Gradle plugins must still be compatible with the daemon's JVM. Check the Gradle Wrapper version against the current Java compatibility matrix. Per Gradle's matrix, JDK 21 is supported as a toolchain starting in Gradle 8.4 and can run Gradle starting in Gradle 8.5; re-check the matrix when upgrading the wrapper because support limits change across versions.

With Maven, set the release level in the project-managed Maven Compiler Plugin configuration:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

Ensure the project uses a supported Maven Compiler Plugin version compatible with your Maven and JDK versions. If using Maven Toolchains or compiler forking, verify the actual compiler selected. `maven.compiler.release` corresponds to the `javac --release 21` option.

`--release 21` enforces language syntax, Java SE APIs, and bytecode format for Java 21. It is the right choice to lock the platform level when building with JDK 21 or a newer JDK. It does not check compatibility of third-party libraries, build plugins, or annotation processors; those components must be verified separately.

## 3. Checking Maven and Gradle Plugins

Build plugins are Java (or other JVM language) code loaded and executed inside the build process. Consequently, a plugin can fail even before application source code is compiled.

For each plugin in use, check:

1. Whether the plugin version is still maintained and documents JDK 21 support in its documentation or release notes.
2. Whether the minimum Maven/Gradle version required by the plugin matches the project's wrapper.
3. Whether the plugin has its own dependencies requiring bytecode, APIs, or a JVM newer than Java 21.
4. Whether the plugin relies on internal JDK APIs, internal Gradle/Maven APIs, or unsupported reflective access.
5. Whether all plugin tasks used for building, testing, packaging, and quality checks run cleanly under the JDK 21 configuration.

With Gradle, check plugin lists and versions in the `plugins` block, version catalogs, and shared build scripts. Check each plugin's compatibility docs alongside [Gradle's Java compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html). That table clearly distinguishes the Java version running Gradle from the Java version used as a toolchain.

With Maven, inspect `build/plugins`, `pluginManagement`, and plugins inherited from parent POMs. You can run `mvn help:effective-pom` to view the effective configuration. Check the release notes for each Maven plugin; Maven starting successfully does not prove all plugins are compatible.

Do not conclude a plugin supports JDK 21 just because it declares `source` or `target` as 21. What needs confirmation is that the plugin code itself and its dependencies can run in the build JVM and call the APIs of the build tool version in use.

## 4. Checking Libraries and Dependencies

### Inspecting the Full Resolved Dependency Tree

First, retrieve the actual dependency tree rather than reading only direct declarations in build files:

```bash
# Maven
./mvnw dependency:tree

# Gradle
./gradlew dependencies
```

When tracing why a specific version was selected, use Maven's `dependency:tree` with appropriate filters or Gradle's `dependencyInsight`. Inspect transitive dependencies, optional dependencies, the runtime classpath, and the test classpath. Two libraries providing the same API at different versions can cause a build to compile cleanly and then fail at runtime.

For each key library, check support documentation and release notes to confirm:

- That version supports running on Java 21, not just compiling application code against it with `--release 21`.
- The selected artifact contains bytecode readable by JVM 21.
- The library does not require Java APIs introduced after Java 21.
- Transitive dependencies, optional modules, drivers, and bundled native libraries also support the deployment environment.
- If using the Java Platform Module System, module descriptors and module requirements can be resolved on JDK 21.

### Checking Bytecode and JDK APIs

Java 21 uses class-file major version `65`. You can inspect a class's bytecode version using `javap`:

```bash
javap -verbose -classpath path/to/library.jar com.example.SomeType
```

In the output, look for the `major version` line. A value greater than `65` indicates the class was compiled for a class file format newer than Java 21 and cannot be loaded directly by JVM 21. For multi-release JARs, inspect the classes designated for Java 21; one JAR can contain distinct class versions for multiple Java releases.

Use JDK 21's `jdeps` to find references to internal JDK APIs:

```bash
jdeps --multi-release 21 --jdk-internals path/to/library.jar
```

You can add `--missing-deps` and `--class-path` when searching for missing dependencies:

```bash
jdeps --multi-release 21 --missing-deps --recursive \
  --class-path "path/to/dependencies/*" path/to/application.jar
```

`jdeps` detects static dependencies and internal API references, but it cannot prove all runtime behavior. Code paths invoked via reflection, service loading, external configuration, or native code still need to be verified with real tests.

## 5. Checking Annotation Processors

Annotation processors execute inside the compiler process, not in the application runtime JVM. Therefore, confirm that each processor is compatible with the JDK running `javac` and properly handles Java 21 source code.

Check each processor against these points:

- The processor version and its dependencies can be loaded on the JDK running the compiler.
- The processor supports the Java 21 source constructs used by the project and declares an appropriate `SourceVersion`.
- The processor is declared on a dedicated processor path or configured explicitly, rather than relying on happening to sit on the compile classpath.
- The `META-INF/services/javax.annotation.processing.Processor` service provider file lists valid processor class names if relying on auto-discovery.
- Generated code compiles and runs on Java 21 without referencing APIs available only in newer JDKs.

Some processors depend on internal `javac` implementation details, such as classes in `com.sun.tools.javac`. These processors can be affected by JDK or compiler changes. Prefer maintained processors using standard `javax.annotation.processing` and `javax.lang.model` APIs; always check release notes for the specific version.

### Note on Discovery Changes Starting in JDK 23

Starting in JDK 23, `javac` no longer runs annotation processors automatically merely because a processor is found on the classpath. Annotation processing must be requested explicitly by specifying processors, a processor path/module path, or the corresponding processing option. In JDK 21 and 22, `javac` already emits notices when detecting that a project relies on this implicit mechanism.

This still matters for projects targeting Java 21 while building on a newer JDK: `--release 21` does not revert the compiler to JDK 21's behavior. Declare processors explicitly so builds stay consistent across JDKs.

With Gradle, declare processors using the `annotationProcessor` configuration:

```kotlin
dependencies {
    annotationProcessor("com.example:example-processor:<version>")
}
```

With Maven and Maven Compiler Plugin 3.x, declare processors in `annotationProcessorPaths`:

```xml
<configuration>
    <release>21</release>
    <annotationProcessorPaths>
        <path>
            <groupId>com.example</groupId>
            <artifactId>example-processor</artifactId>
            <version>${example.processor.version}</version>
        </path>
    </annotationProcessorPaths>
</configuration>
```

Keep processor versions in dependency management or a shared property so they can be controlled and updated consistently. If the project uses Maven 4 with Compiler Plugin 4.x, follow that plugin line's processor dependency declaration syntax; the 3.x processor path configuration was replaced in the 4.x line.

When direct diagnostics are needed, you can ask `javac` to print processing rounds and invoked processors:

```bash
javac --release 21 \
  --processor-path path/to/processor.jar \
  -processor com.example.ExampleProcessor \
  -XprintRounds -XprintProcessorInfo \
  -d out src/main/java/com/example/App.java
```

After building, inspect the generated sources directory, confirm that the generated classes contain expected content, and verify they are included in compilation/tests. A build that succeeds while a processor silently fails to run can still produce an artifact missing generated code.

## 6. Verifying with a Clean Build and Tests on JDK 21

After checking configuration and versions, perform a clean build using the wrapper in an environment explicitly configured with JDK 21:

```bash
# Maven
./mvnw clean verify

# Gradle
./gradlew clean check
```

On Windows, substitute `mvnw.cmd clean verify` or `gradlew.bat clean check`. A clean build prevents false positives caused by class files, generated sources, or caches produced by a different JDK.

Next, run the application and key integration tests on JVM 21. Prioritize testing real flows involving reflection, serialization, service loading, JDBC/drivers, native libraries, modules, or custom plugin tasks. If the product is packaged as a container, also inspect the JDK/JRE in the deployment image because that environment may differ from the build environment.

In CI, intentionally pin the JDK and build wrapper, recording the vendor, patch update version, operating system, and architecture. Running the same build/test steps on JDK 21 catches discrepancies between developer machines and the pipeline early.

## 7. Reading Errors to Isolate the Root Cause

| Symptom | Common Cause | How to Investigate |
|---|---|---|
| `UnsupportedClassVersionError` | A class was compiled with a class-file version newer than the running JVM. | Inspect `major version`, identify the artifact containing that class, and choose a version supporting Java 21. |
| `NoSuchMethodError` or `NoSuchFieldError` | The library version at runtime differs from the version the code compiled against. | Inspect the dependency tree and runtime classpath; align compatible versions. |
| `ClassNotFoundException` or `NoClassDefFoundError` | Missing dependency, wrong scope/classpath, or module not included at runtime. | Check transitive dependencies, scopes, module path, and packaging configuration. |
| `InaccessibleObjectException` or `IllegalAccessError` | Plugin/library performs reflective or internal API access that is no longer permitted. | Upgrade the component to a JDK 21-compatible version and review API usage; do not treat broad module-opening flags as the default fix. |
| No source code generated | Processor was not loaded, not activated, or does not handle the annotations used. | Check the processor path, processor declarations, service provider file, and JDK 23+ discovery changes. |
| Build plugin fails before compilation | Plugin or plugin dependency is incompatible with the JVM running Maven/Gradle or the build tool API. | Identify the build daemon JVM, check the compatibility matrix, and review plugin release notes. |

Do not blame every runtime error on JDK 21. Isolate whether the failure layer is the build tool, plugin, compiler, processor, dependency, or application before upgrading or changing configuration.

## 8. Final Verification Checklist

Mark a project as verified for JDK 21 support only when all relevant items pass:

- [ ] The JVM running Maven/Gradle and the actual JDK toolchain have been identified.
- [ ] The wrapper and all build plugins support the build JVM and the Maven/Gradle version in use.
- [ ] The compiler is configured with `--release 21` or an equivalent verified configuration.
- [ ] The dependency tree has been checked, including transitive dependencies and runtime/test classpaths.
- [ ] Dependency bytecode can load on JDK 21; internal JDK references have been evaluated.
- [ ] Annotation processors are declared explicitly, compatible with the compiler JVM, and generate valid Java 21 code.
- [ ] Clean build, tests, and key plugin tasks succeed on JDK 21.
- [ ] The application or final artifact has been test-run on the target JDK/JRE 21 deployment environment.

If an item has not been verified, document the component, version, environment, and observed error. Do not extrapolate full project JDK 21 support from compiling a single module successfully.

## References

- [The `javac` Command — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html): `--release` option, processor path, and annotation processor execution environment.
- [The `jdeps` Command — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeps.html): analyzing dependencies, missing dependencies, and internal JDK references.
- [JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): policy change for enabling annotation processing in `javac`.
- [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): distinguishing the JDK running Gradle from the toolchain JDK.
- [Apache Maven Compiler Plugin — Compile Goal](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html): configuring compiler, release, and annotation processors for Maven.
- [Apache Maven Compiler Plugin 4.x — Compile Goal](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/compile-mojo.html): declaring processors in the 4.x plugin line.
