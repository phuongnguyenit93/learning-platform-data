# Setting the Target Java Version and Verifying Compatibility

A JVM library can compile successfully on a developer's machine yet still fail to run in a user's application. For instance, a publisher builds with JDK 21 and inadvertently produces bytecode that only runs on Java 21, while a consumer deploys on Java 17. The consumer downloads the JAR from Maven Central but encounters **UnsupportedClassVersionError** at startup.

To avoid this situation, the release team must clearly define the **minimum Java version the library supports**, configure the compiler to generate bytecode and restrict APIs to that exact version, and then test on the runtimes consumers actually use. This is an essential part of preparing a JVM library before publishing an artifact with a stable GAV.

This lesson belongs to the **Library Preparation** chapter, focusing on setting the Java target, distinguishing the JDK used for building from the Java runtime needed by consumers, and verifying compatibility across Maven, Gradle, and CI/CD.

## 1. Three Java versions to distinguish

When saying “the library supports Java 17”, the meaning must be made clear. Three distinct concepts can exist within a pipeline:

| Concept | Meaning | Example |
|---|---|---|
| **Build JDK** | The JDK installed on the machine or runner to execute Maven/Gradle and the compiler | JDK 21 |
| **Java target/release** | The bytecode level and Java API set that the compiler is permitted to use for the artifact | --release 17 |
| **Consumer minimum runtime** | The lowest Java version an application can use to run the library | Java 17 |

For example, the build JDK is 21, the compiler uses --release 17, and the library is tested on Java 17 and 21. This is a sound setup if the library's support policy specifies Java 17 as the minimum level.

**A newer build JDK does not automatically mean the artifact only runs on that JDK.** Conversely, setting target=17 does not automatically guarantee the library runs on Java 17 if the code uses APIs introduced in Java 21 or if transitive dependencies require a newer runtime.

~~~mermaid
flowchart TD
    A["Build JDK 21<br/>runs Maven/Gradle"] --> B["Compiler --release 17"]
    B --> C["Bytecode and Java API baseline 17"]
    C --> D["Test on Java 17 runtime"]
    C --> E["Test on Java 21 runtime"]
    D --> F["Artifact verified for declared baseline"]
    E --> F
~~~

In practice, dependent libraries, JNI/native libraries, operating systems, and environment-specific features must also be considered. The Java target is part of the compatibility contract, not the entire contract.

## 2. Defining the Java baseline before building

The **Java baseline** is the lowest Java version the team commits to supporting for a release line. This is a product/technical decision that must be published and maintained consistently.

Before choosing a baseline, consider:

- **Current consumers:** are applications using the library running on Java 8, 11, 17, 21, or another version?
- **Required APIs:** does the library need newer APIs such as records, virtual threads, or platform APIs only present in newer JDKs?
- **Dependencies:** do external libraries support that same baseline?
- **Testing cost:** can the team maintain CI on the lowest Java version as well as currently supported versions?
- **Support window:** when does the team plan to drop an older version and how will breaking changes be announced?

Illustrative policy example:

| Library line | Minimum Java | CI runtimes to test |
|---|---:|---|
| 1.x branch | 17 | 17, 21 |
| 2.x branch after a baseline bump | 21 | 21, 25 |

This is only a policy example. There is no universal rule that a library must pick Java 17 or 21. Choose the baseline based on users and practical maintainability.

### 2.1. Stating the compatibility policy clearly

Project documentation and release notes should clearly state:

- Minimum supported Java version.
- Runtimes that have been tested.
- Minimum dependency versions if there are special requirements.
- When the baseline changes and which library version applies it.
- How to upgrade if that change forces consumers to upgrade their JDK.

Do not leave users to infer the baseline merely from the JDK the publisher uses to build. Explicit disclosure helps consumers decide whether they can adopt that release in their environment.

### 2.2. Raising the baseline is an impactful change

If the 1.x branch supports Java 17 and the 2.x branch requires Java 21, a consumer running Java 17 cannot simply bump the dependency to 2.x and expect it to keep working. This can be an incompatible change at the runtime environment level, even when the public Java API has not changed.

Treat it as a major change in compatibility policy:

1. Identify the library version where the new Java requirement begins.
2. Document it clearly in release notes and upgrade guides.
3. Maintain the older branch for the committed period if needed.
4. Test consumers on both old and new baselines during the transition period.
5. Avoid releasing a JAR with a higher baseline without clearly communicating that requirement.

## 3. Bytecode and class file versions

The Java compiler converts source code into class files. Each class file contains a bytecode format version field. The JVM uses this information to determine whether it understands the class format.

Common class file major versions:

| Java release | Class file major version |
|---|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 25 | 69 |

If a class is compiled with a major version higher than the JVM supports, the runtime may reject loading the class and throw **UnsupportedClassVersionError**.

For example: an artifact has class file major version 65 (Java 21), while a consumer running Java 17 only supports up to major version 61. The application can resolve the dependency successfully yet fail to run.

### 3.1. Inspecting generated bytecode

You can use javap bundled with the JDK:

~~~bash
javap -verbose -classpath target/classes com.example.parser.Parser
~~~

In the output, look for the major version field. For Java 17, the expected value is 61. The command requires compiled classes and the fully qualified class name; replace com.example.parser.Parser with an actual project class.

This is a useful bytecode check, though inspecting a single class does not prove every class and dependency shares the same baseline. Check multiple classes or the entire artifact with appropriate tools and combine with runtime tests.

## 4. Why source and target alone are not enough

Maven Compiler Plugin provides corresponding options:

- **source:** the Java language syntax version accepted by the compiler.
- **target:** the class file version produced by the compiler.
- **release:** the target Java release version, while also restricting the platform Java APIs the program is allowed to reference.

If you only set source=17 and target=17 while using JDK 21, the compiler may accept references to APIs added in Java 21, even though the generated bytecode carries Java 17 format. When running on Java 17, those APIs do not exist and can cause linkage or runtime failures.

The --release 17 option solves this by compiling against the language, bytecode, and platform API set corresponding to Java 17 (based on platform data provided by the JDK compiler).

**For JDK 9 and later, prefer --release when targeting a specific Java release.** If an older build workflow must be supported, understand the limits of source/target settings and test with the actual target JDK.

## 5. Configuring the Java release in Maven

In the library's pom.xml, Maven Compiler Plugin can be configured via the maven.compiler.release property:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Or configure it directly in the plugin to make the target explicit:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

The example uses release 17. In a real project, declare the plugin version chosen and tested by the team in pom.xml or a parent POM; do not rely implicitly on whichever plugin version happens to be on a machine.

### 5.1. Controlling the JDK used to build

Setting release=17 does not automatically install JDK 17. Maven still needs a JDK to run and execute the compiler. If the team wants to build with a specific JDK, Maven Toolchains can be used to select the right JDK on developer machines or CI.

Example toolchain configuration in ~/.m2/toolchains.xml of the build environment:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>21</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/temurin-21</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
~~~

The JDK path and vendor above are examples only. Each environment must configure actual paths. Maven Toolchains Plugin helps select the declared toolchain; Maven Compiler Plugin must be configured compatibly with the toolchain mechanism.

A setup can use JDK 21 as the build JDK while the compiler still uses release=17. These two facts do not conflict: one is the tool executing the build, and the other is the Java level of the artifact.

### 5.2. Inspecting the effective POM and environment

Helpful commands:

~~~bash
# Check which Java version Maven is running on
mvn -version

# View the POM after inheritance and profile application
mvn help:effective-pom

# Run a clean build with the declared configuration
mvn clean verify
~~~

If the POM inherits from a parent, compiler properties may be defined in the parent. Inspect the effective POM to confirm the final value Maven uses. Do not inspect only the child POM file if actual settings are inherited or overridden by profiles.

## 6. Configuring Java toolchains and release in Gradle

Gradle provides Java Toolchains to select the JDK for compiling, testing, and related Java tasks.

In build.gradle.kts:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

In the example:

- The toolchain selects JDK 21 to run the compiler.
- options.release instructs the compiler to produce a Java 17-compatible artifact and restricts platform Java APIs to release 17.

Just like Maven, distinguish the **selected JDK** from the **bytecode release**. If you declare toolchain 21 without constraining release, the project may compile against Java 21 APIs/bytecode.

### 6.1. Verifying the test runtime

Gradle normally uses the toolchain to pick the Java launcher for corresponding test tasks. Still, when custom task configurations or test matrices exist, verify the actual runtime rather than looking only at java.toolchain.

You can check:

~~~bash
./gradlew -version
./gradlew clean test
./gradlew dependencies
~~~

The dependencies command displays the dependency graph for the selected configuration; it does not prove Java runtime compatibility. Combine it with executing tests on the minimum JDK.

### 6.2. Avoid conflicting Maven and Gradle configurations

If the library supports both Maven and Gradle consumers, both build configurations must align:

| Property | Maven | Gradle |
|---|---|---|
| Select build JDK | Maven Toolchains or runner JDK | Java Toolchains |
| Java release | Maven Compiler Plugin release | JavaCompile.options.release |
| Verify runtime | CI matrix / appropriate forked test JVM | Test task with matching launcher/toolchain |
| Inspect dependencies | mvn dependency:tree | ./gradlew dependencies |

If Maven builds the artifact with release 17 while an auxiliary Gradle task compiles modules at release 21, the two release paths can yield inconsistent results. Maintain a centrally managed baseline policy and verify it in the pipeline.

## 7. Compatible bytecode is not enough: APIs and dependencies must also be compatible

A JAR with class file major version 61 can still fail on Java 17 if it references APIs only present in Java 21. This is why --release is useful. However, it only restricts **platform Java APIs** known to the compiler; it does not automatically check external libraries.

Distinguish at least four compatibility layers:

| Compatibility type | Question | Example failure |
|---|---|---|
| **Source compatibility** | Does consumer source code still compile when upgrading the library version? | Removing or changing a public method signature |
| **Binary compatibility** | Does already-compiled consumer bytecode link with the new library version? | NoSuchMethodError, NoSuchFieldError |
| **Runtime/platform compatibility** | Can the target JVM load and run the classes/APIs used by the library? | UnsupportedClassVersionError, NoClassDefFoundError |
| **Behavioral compatibility** | Do behavior and functional contracts still align? | Changing how data is parsed or errors are handled |

A change that does not alter the class file major version can still break binary compatibility or behavioral compatibility. Conversely, keeping the API stable will not help consumers run a JAR compiled for a JDK newer than their runtime.

### 7.1. Checking transitive dependencies

Suppose your library uses http-core version 4.0.0, and that dependency only supports Java 21. Even if your code compiles with --release 17, a consumer running Java 17 can still fail when Maven downloads and puts http-core on the runtime classpath.

Therefore, you need to:

- Check the Java baseline declared by critical dependencies.
- Test resolving the actual dependency graph.
- Test a consumer application on the minimum Java version.
- Monitor version and metadata changes in transitive dependencies.
- Avoid upgrading a dependency to a version requiring a newer JDK without assessing the impact on the library's baseline.

With Maven, use mvn dependency:tree; with Gradle, use ./gradlew dependencies and insight commands for the appropriate configurations.

## 8. Multi-release JAR: supporting multiple Java versions in one artifact

A library may want to provide a base implementation for older Java and an optimized implementation for newer runtimes. Java supports **multi-release JARs**: a single JAR with base classes and Java-version-specific alternative classes inside the META-INF/versions/ directory.

Example structure:

~~~text
library.jar
  META-INF/
    MANIFEST.MF          # Multi-Release: true
    versions/
      17/
        com/example/FastParser.class
      21/
        com/example/FastParser.class
  com/
    example/
      FastParser.class   # Base implementation
~~~

The manifest must declare:

~~~text
Multi-Release: true
~~~

JVMs supporting multi-release JARs can select the implementation matching the runtime version. However, this packaging requires tight control:

- Classes in the base section must adhere to the lowest committed baseline.
- Code in META-INF/versions/17/ must only use APIs suitable for Java 17 and above.
- The versions/21/ classes must never accidentally be loaded on a lower runtime.
- JAR structure and manifest must be accurate.
- Tests must run on each target runtime to confirm the JVM selects the expected implementation.

A multi-release JAR is not a way to automatically turn a Java 21 library into a Java 8 library. It is only useful when the team designs and tests each implementation separately. Without a clear need, a single baseline is usually easier to release and maintain.

## 9. Building a Java test matrix in CI/CD

Tests running solely on the build JDK can miss issues at the minimum runtime. For example, compiling on JDK 21 with --release 17 while also running all tests on JDK 21 does not prove the program works on Java 17.

Separate two questions:

1. **Compile target:** does the compiler produce an artifact with the declared bytecode/API baseline?
2. **Runtime matrix:** does the artifact run on every Java runtime included in the support policy?

Example library declaring support for Java 17 and 21:

| CI job | JDK used to run Maven/Gradle | Compile release | Test runtime | Goal |
|---|---:|---:|---:|---|
| test-java17 | 17 | 17 | 17 | Verify lowest baseline |
| test-java21 | 21 | 17 | 21 | Verify newer runtime in the same support line |
| consumer-check | 17 or 21 | Per consumer | Per job | Download GAV from repository and build an independent app |

An equivalent CI matrix can be used:

~~~yaml
strategy:
  matrix:
    java: [17, 21]

steps:
  - name: Set up Java
    uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: ${{ matrix.java }}
      cache: maven

  - name: Verify
    run: ./mvnw --batch-mode clean verify
~~~

The example illustrates workflow syntax; in real projects, pin actions according to the organization's supply-chain policy. The POM must set compile release to 17. Each job runs tests on the matrix JDK, so the Java 17 job genuinely tests the Java 17 runtime.

If the build JDK and test runtime differ, configure toolchains or forked test JVMs accordingly. Simply listing a JDK matrix in a workflow is insufficient if the actual test tasks are configured to run with a different launcher.

### 9.1. Independent consumer test after publishing

To confirm the public artifact matches the baseline:

1. Publish the release through the configured Maven Central workflow.
2. Wait for Central to confirm the release is ready for resolution.
3. Create an independent Maven/Gradle consumer project with no publisher modules in the reactor.
4. Use a fresh local repository or clean runner so a prior mvn install cannot mask errors.
5. Declare the published release GAV and build/test on the minimum Java version.
6. Inspect transitive dependencies and record results alongside the source commit/tag.

Consumer checks catch issues that publisher unit tests may miss: missing POM dependencies, wrong scopes, missing JAR classes, wrong baseline, or releases not actually reachable yet.

## 10. Pre-release artifact verification

Before publishing, targeted checks can be performed:

| Check | How to perform | What to confirm |
|---|---|---|
| Build JDK | mvn -version, ./gradlew -version | Build runs on the chosen JDK |
| Effective POM | mvn help:effective-pom | Compiler release matches baseline |
| Bytecode | javap -verbose on representative classes or artifact scanner | Class file version does not exceed baseline |
| Platform Java APIs | Compiler --release | No references to Java APIs newer than target release |
| Dependency graph | mvn dependency:tree, Gradle dependencies | Transitive dependencies align with baseline |
| Runtime | CI test matrix | Tests run on minimum JDK and supported runtimes |
| Consumer | Independent project using published GAV | POM/JAR download and work outside reactor |
| Documentation | Release notes and project page | Java baseline is clearly stated |

You can add API/binary compatibility tools such as Revapi or japicmp to compare the new release's API with prior versions. These tools help detect certain API-surface changes; they do not replace runtime tests, behavioral tests, and dependency checks.

## 11. Common errors and how to handle them

### Error 1: UnsupportedClassVersionError

**Cause:** A class in the artifact or a dependency was compiled for a newer Java version than the consumer's runtime.

**Inspection:** Read the major version in the stack trace, inspect bytecode and the dependency graph, and confirm the actual Java version running the application.

**Fix:** Lower the compile release if code and dependencies still support the older baseline; or upgrade the consumer runtime and clearly publish the new baseline. Do not try to fix it by only changing a version property in the POM if bytecode remains unchanged.

### Error 2: Low target set yet NoSuchMethodError still occurs

**Cause:** Bytecode may carry the older class file version while code references a newer Java API or the resolved dependency is incompatible.

**Inspection:** Use --release, inspect called APIs, dependency mediation, and the actual runtime.

**Fix:** Recompile with the right --release, choose compatible dependencies, and run tests on the baseline.

### Error 3: Build succeeds on a newer JDK yet tests do not run on the minimum JDK

**Cause:** CI only installs one latest JDK or the test task uses a different launcher than expected.

**Fix:** Add a runtime matrix, verify the actual launcher, and run tests on the declared minimum Java version.

### Error 4: Maven and Gradle produce artifacts with different baselines

**Cause:** Maven Compiler Plugin and Gradle JavaCompile have separate release configs, or one build omitted the setting.

**Fix:** Manage the baseline centrally, explicitly configure release in both systems, inspect bytecode, and test consumers with both Maven/Gradle if supported.

### Error 5: Library compiles to the right target yet a dependency requires newer Java

**Cause:** --release only controls platform Java APIs of the code currently being compiled; it does not downgrade bytecode or APIs of pre-packaged dependencies.

**Fix:** Choose a compatible dependency version, or intentionally raise the baseline and notify consumers.

## 12. Scenario exercise

A team releases the report-client library with these choices:

- Build runner has JDK 21 installed.
- POM declares maven.compiler.target as 17.
- CI runs tests only on JDK 21.
- The pdf-engine dependency was just upgraded to a new version, without verifying its minimum Java version.
- Documentation states “Requires Java 17+”.

Evaluate:

1. Does merely declaring target=17 on JDK 21 guarantee the compiler will not use APIs added in Java 21?
2. Why does passing tests on JDK 21 not prove the artifact runs on Java 17?
3. What details of the pdf-engine dependency must be checked?
4. How should the compiler configuration be changed to explicitly enforce Java release 17?
5. Which jobs should CI have to verify the baseline?
6. If the dependency only supports Java 21, what options does the team have?

**Hints:** source/target alone do not fully restrict platform APIs; use release=17 or options.release=17. Actual Java 17 runtime tests, bytecode checks, and dependency graph checks are required. If the dependency does not support 17, either pick a compatible version or raise the library's baseline and announce it as a runtime requirement change.

Before publishing a JVM library to Maven Central, treat the **Java baseline as part of your contract with consumers**. Compiler settings are only the first step; a reliable release requires accurate bytecode, matching platform APIs, compatible transitive dependencies, runtime tests on the minimum version, and an independent consumer project that can download and use the artifact.
