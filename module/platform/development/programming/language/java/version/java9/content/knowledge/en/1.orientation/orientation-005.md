# Testing on Supported JDKs and Verifying Language Levels

## 1. Objectives

A Java project must clearly define three things: which JDK is used to compile, which Java release's syntax/APIs the source code is allowed to use, and which JDK runtimes the application must run on. Without pinning these factors, local machines, IDEs, and CI may compile or run with different versions, causing bugs to appear only in one environment.

A reliable workflow is to declare the target release in the build configuration, select the JDK using a toolchain, and then run builds and tests on every runtime listed in the product's support matrix.

## 2. Distinguishing JDK, Language Level, Release, and Runtime

| Concept | Meaning | How to Verify |
|---|---|---|
| Build-running JDK | The JDK running the Maven or Gradle process | `mvn --version`, `./gradlew --version` |
| Compiler JDK | The JDK providing the `javac` actually used by the build | Build logs or toolchain configuration |
| Language level | The set of Java syntax accepted by the compiler | `--release` option |
| Platform API level | The Java/JDK APIs the source code is allowed to call | `--release` option |
| Bytecode target | The generated class file format | `javap -verbose` |
| Runtime JDK | The JVM actually running the application and tests | `java --version`, `Runtime.version()` |

These values are related but not synonymous. For instance, you can use the compiler from JDK 25 to compile code targeting Java 21, producing bytecode that runs on Java 21, and then run the same artifact on both JDK 21 and JDK 25.

### Why Use `--release`

Starting with JDK 9, `javac` provides the `--release` option. This option simultaneously constrains language syntax, platform APIs, and bytecode version to the selected release. It provides more complete compatibility control than setting only `source` and `target`.

If you set only `source` and `target`, the compiler can still see newer APIs of the running JDK. Source code may therefore compile successfully yet fail on an older runtime because it calls an API that does not exist on that runtime. `--release` helps the compiler catch this class of error right at compile time.

For example, when compiling with JDK 25 using `--release 21`, source code can only use syntax and APIs supported in Java 21; class files are generated in the Java 21 format. Do not combine `--release` with `source` or `target` in the same compilation.

`--release` only controls Java platform APIs. It does not guarantee that third-party libraries, native libraries, agents, or frameworks are compatible with every runtime. Those components still need to be verified by running tests on each JDK.

## 3. Determining Which JDKs Are Still Supported

Do not assume the latest version is supported by every application or every vendor. A support matrix must be based on:

- The support policy of the JDK vendor you use.
- The minimum JDK the product commits to supporting.
- The versions of frameworks, application servers, drivers, agents, and libraries in use.
- Operating systems, CPU architectures, and deployed container images.
- Security update requirements, support timelines, and licensing terms.

As of 06-11-2026, Oracle's roadmap lists Java 17, 21, and 25 as LTS branches; Java 25 is the latest LTS and Java 27 is the latest feature release. This is Oracle's classification and support schedule, not a universal support commitment across all OpenJDK distributions. Other vendors may have different update timelines and terms. Always verify the roadmap of the exact vendor and binary distribution selected by your organization.

A support matrix should specify at least:

| Component | Example |
|---|---|
| JDK distribution | Eclipse Temurin |
| Supported JDK runtimes | 21 and 25 |
| Java release used for compilation | 21 |
| Build tool | Pinned Maven Wrapper or Gradle Wrapper |
| OS / architecture | The platforms the product actually ships on |
| Required testing | Build, unit tests, integration tests, and smoke tests |
| Updates | JDK patch version and date last verified |

The example of 21 and 25 in this article merely illustrates a matrix with two runtimes. Real projects must substitute the versions specified in their own support policies.

## 4. Checking Which JDK Is Being Used

Run the following commands in the same terminal used for building:

~~~bash
java --version
javac --version
mvn --version
./mvnw --version
./gradlew --version
~~~

On Windows, use `mvnw.cmd` and `gradlew.bat` instead of scripts with forward slashes.

- `java --version` shows the runtime found on `PATH`.
- `javac --version` shows the compiler found on `PATH`.
- `mvn --version` or `./mvnw --version` shows the JVM running Maven.
- `./gradlew --version` shows the JVM running Gradle and the Gradle Wrapper version.

The output of these commands is not necessarily the JDK used by a project's dedicated toolchain. Maven Toolchains and Gradle Java Toolchains can select a different JDK from the one running the build process. Therefore, also check the build configuration and toolchain selection logs.

Do not rely solely on `JAVA_HOME` or IDE JDK settings to determine the project's language level. Those settings can differ between developer machines and CI.

## 5. Testing Compilation and Execution Across Multiple Runtimes

Create the file `src/main/java/demo/LanguageLevelCheck.java`:

~~~java
package demo;

public class LanguageLevelCheck {
    record BuildTarget(int release) {}

    public static void main(String[] args) {
        var target = new BuildTarget(21);
        System.out.println("target=" + target.release());
        System.out.println("runtime=" + Runtime.version().feature());
    }
}
~~~

This example uses `record` and local-variable type inference, and reads the JVM's feature version at runtime. All of these syntax features and APIs fall within Java 21.

Assume JDK 25 is the compiler and Java 21 is the target release. Before compiling, create the `out` directory if it does not already exist.

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out
~~~

On macOS/Linux:

~~~bash
mkdir -p out
~~~

Then compile:

~~~bash
javac --release 21 -d out src/main/java/demo/LanguageLevelCheck.java
~~~

After compiling, run that exact class directory with each supported runtime:

~~~bash
/opt/jdks/jdk-21/bin/java -cp out demo.LanguageLevelCheck
/opt/jdks/jdk-25/bin/java -cp out demo.LanguageLevelCheck
~~~

Output when running with JDK 21:

~~~text
target=21
runtime=21
~~~

Output when running with JDK 25:

~~~text
target=21
runtime=25
~~~

Both runs use the same class files. The `target` value remains 21; the `runtime` value changes according to the executing JVM.

You can inspect the bytecode with:

~~~bash
javap -verbose -classpath out demo.LanguageLevelCheck
~~~

For Java 21, the class file header shows major version 65. This is a way to verify the generated bytecode format; it does not replace running the application on the target runtime.

### Checking Whether APIs Match the Release

A newer compiler can see APIs that an older runtime does not have. For instance, `List.getFirst()` belongs to the Java 21 API. When compiling code that calls this API using a JDK 25 compiler with `--release 17`, the compiler must report an error because that API does not belong to Java 17.

This demonstrates that `--release` checks platform APIs as well, not just syntax. Even after compilation succeeds, you still must run tests on the lowest runtime the product commits to supporting.

## 6. Configuring Maven

Set the target release in `pom.xml` and pin the Maven Compiler Plugin version so build results do not depend on an environment's default plugin version:

~~~xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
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
~~~

This configures release 21. The Maven Compiler Plugin translates this property into the `--release` option of `javac`. When changing the target release, update that single value according to your project's support matrix.

### Selecting the Compiler JDK with Maven Toolchains

Toolchains allow Maven to use a project JDK independently of the JDK running Maven. Configure toolchain selection in `pom.xml`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.3.0</version>
    <executions>
        <execution>
            <goals>
                <goal>toolchain</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <toolchains>
            <jdk>
                <version>25</version>
                <vendor>temurin</vendor>
            </jdk>
        </toolchains>
    </configuration>
</plugin>
~~~

On the build machine, create `~/.m2/toolchains.xml` with the paths to installed JDKs:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>25</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/temurin-25</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
~~~

The `version` and `vendor` values in `pom.xml` must match a toolchain declared on the build machine. The `jdkHome` path is an example; each environment must point to its actual JDK directory.

Run the build:

~~~bash
./mvnw clean verify
~~~

Maven Toolchains can supply the same JDK to toolchain-aware plugins such as compiler and Surefire/Failsafe. When testing multiple runtimes is required, configure CI so each job selects that job's exact runtime JDK; do not assume one compilation has tested every runtime.

## 7. Configuring Gradle

With Gradle Kotlin DSL, declare the toolchain and release separately:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
}
~~~

The configuration above uses JDK 25 for the project's Java tasks and constrains source code/APIs/bytecode to release 21.

Test tasks use the project's toolchain by default. You can create a separate task to verify the Java 21 runtime:

~~~kotlin
tasks.register<Test>("testOn21") {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(21))
    })
}
~~~

Run:

~~~bash
./gradlew clean check
./gradlew testOn21
./gradlew -q javaToolchains
~~~

The `testOn21` task runs tests using JDK 21; other Java tasks continue using the project-level toolchain. JDK 21 must be preinstalled or configured so Gradle can provision the corresponding toolchain.

Java Toolchain controls the compiler, test launcher, and Java tools used by Gradle tasks. It does not automatically decide the JVM running the Gradle Daemon. The Gradle Wrapper version and the JDK running Gradle must still be compatible with each other. Check both when building locally and in CI.

## 8. Designing Testing in CI

A solid pipeline must verify both the buildability and runtime execution of the artifact.

1. **Build matrix:** run the build on each compiler JDK allowed by the support matrix. This catches differences in compilers, annotation processors, plugins, and build tools.
2. **Runtime matrix:** run the same artifact compiled for the target release on each JDK runtime supported by the product. At minimum test the lowest and newest runtimes; if the product commits to multiple branches, test each branch.
3. **Integration tests:** verify database connections, drivers, TLS, serialization, reflection, module loading, native libraries, and runtime-dependent components when such functionality exists in the product.
4. **Packaging tests:** test the actual JAR or container image. The JDK on the CI runner may differ from the JRE/JDK inside the deployment image.
5. **Patch updates:** rerun the pipeline after updating JDK patches or key dependencies; do not track only the major version.

For example, a pipeline can use a runtime matrix of 21 and 25, install the approved distribution in each job, and run the Maven Wrapper or Gradle Wrapper. The compile release stays at 21 if that is the lowest version the product commits to supporting. If the product supports JDK 27, add JDK 27 to the matrix; otherwise, do not treat that feature release as a supported runtime.

For reproducible results, commit the Maven Wrapper or Gradle Wrapper, pin plugin/build tool versions, lock dependencies where appropriate, and log the JDK distribution along with patch version in CI logs.

## 9. Common Errors and Troubleshooting

| Symptom | Common Cause | How to Check |
|---|---|---|
| `invalid source release` | Running compiler is too old or the release is unsupported by the compiler | Check `javac --version` and toolchain |
| `UnsupportedClassVersionError` | Runtime is older than the class bytecode version | Check runtime and major version with `javap` |
| `cannot find symbol` when calling an API | API is not in the configured release or dependency is missing | Check `--release` and dependencies |
| `NoSuchMethodError` or `NoClassDefFoundError` | Library version at runtime differs from compile time, or classpath conflict | Check dependency tree and runtime classpath |
| Works in IDE but fails in CI | IDE and build tool are using different JDKs/toolchains | Check IDE project SDK, wrapper, and toolchain |
| Maven/Gradle runs with an unexpected JDK | `JAVA_HOME`, `PATH`, or build daemon JVM differs from expected | Check `mvn --version`, `gradlew --version`, and toolchain logs |

Do not fix errors by arbitrarily lowering the release or swapping the developer machine's JDK. First determine which runtimes the product truly commits to supporting, then align the compiler, toolchain, and CI to the same support matrix.

## 10. Acceptance Checklist

- [ ] Support matrix specifies JDK distribution, supported runtime majors, patch policy, and supported OSes.
- [ ] Target release is declared in the build file.
- [ ] Maven/Gradle plugin and wrapper versions are pinned.
- [ ] Compiler is selected via toolchain when separated from the build-running JDK.
- [ ] IDE syncs configuration from the Maven/Gradle project.
- [ ] Builds and unit tests succeed on each required JDK.
- [ ] Artifact runs on every runtime in the support matrix.
- [ ] Bytecode is inspected when target release verification is needed.
- [ ] Integration tests and container images are run in an environment close to production.
- [ ] JDK patch version and latest verification date are recorded.

## References

- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — Oracle's LTS classification and support schedule.
- [Oracle Java Downloads](https://www.oracle.com/java/technologies/downloads/) — current JDK downloads.
- [The javac Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html) — meaning of `--release` and compiler options.
- [Maven: Guide to Targeting a Java Version](https://maven.apache.org/guides/mini/guide-java-target.html) — configuring release in Maven Compiler Plugin.
- [Maven: Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html) — selecting a JDK independently of the JVM running Maven.
- [Gradle: Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html) — Java toolchains and `--release`.
