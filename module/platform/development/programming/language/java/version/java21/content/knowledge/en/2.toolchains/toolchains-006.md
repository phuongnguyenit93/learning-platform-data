# Synchronizing JDKs Across the IDE, Build Tools, Test Runners, and Production

A Java 21 project truly has a consistent configuration only when the source code is compiled for Java 21, tests run on the designated JDK, the IDE uses the right SDK, the build tool selects the right compiler/test launcher, and the production environment provides a compatible runtime. Simply setting `JAVA_HOME` to JDK 21 does not guarantee all of those, because the IDE, Gradle, Maven, and the application may launch using different JVMs.

This article presents how to establish a repeatable Java 21 baseline across developer machines, CI, and production. The examples use current Gradle and Maven; pin the wrapper and plugin versions that your project has verified as compatible.

## 1. Distinguishing JDKs/JVMs in a Project

Before configuring, identify which Java installation each process uses. A machine can have multiple JDKs installed simultaneously, and each tool has its own selection.

| Component | What Is the JVM/JDK Used For? | Where to Configure |
|---|---|---|
| IDE Project SDK | Code analysis, API suggestions, compiling, or running directly from the IDE | Project SDK and language level |
| IDE build-tool JVM | Launching Gradle or Maven when the IDE delegates builds to that tool | Gradle JVM or Maven Runner JRE |
| Gradle daemon / Maven process | Running the build tool itself and its plugins | JVM launching the wrapper, or appropriate daemon/tool settings |
| Compiler toolchain | Running `javac` to compile source code | Gradle Java toolchain or Maven Toolchains |
| Test launcher | Running forked JVMs to execute unit/integration tests | Gradle test toolchain or toolchain-aware Maven plugins |
| Production runtime | Running the packaged application | JDK/JRE on the server or runtime image |

Two common points of confusion:

- **The JVM running the build tool is not necessarily the compiler JDK.** For example, the Gradle daemon can run on a JDK compatible with the Gradle version in use, while the Java toolchain selects JDK 21 to compile and run tests.
- **Bytecode compatibility level does not automatically select the test JVM.** Configuring the compiler to target Java 21 controls the allowed language features, bytecode, and APIs; the test launcher still needs to be configured or verified separately.

For a project with a Java 21 baseline, the technical contract should be stated clearly:

1. Source code is compiled with JDK 21.
2. The compiler restricts language features and APIs to Java 21 via `--release 21`.
3. Unit tests and integration tests run on Java 21, unless the project intentionally tests across multiple runtimes.
4. CI uses the project's wrapper and selects JDK 21 following the same rules.
5. Production runs on Java 21 or a newer runtime that has been tested and approved.
6. The JDK distribution and patch update policy are agreed upon across the team.

Java 21 is an LTS release. When choosing a JDK to install, use an organization-supported distribution, such as Eclipse Temurin, Amazon Corretto, Azul Zulu, or Oracle JDK. Every team member does not strictly need the same vendor in all cases, but you should standardize the distribution for CI and production; if the application depends on vendor-specific behavior, test on that exact distribution.

## 2. Configuring the IDE

IDEs typically have multiple independent Java settings. Check the project SDK, the JVM running the build tool, and the JRE in Run/Debug configurations.

### Project SDK and Language Level

Set the Project SDK to JDK 21 and the language level to Java 21. This ensures the IDE understands the syntax, types, and APIs of the project baseline.

If the IDE supports syncing configuration from Gradle or Maven, refresh/reimport the project after changing build files. The IDE configuration should reflect the repository's build configuration to avoid situations where the IDE reports valid code while CI compiles with a different Java level.

### JVM Running Gradle or Maven in the IDE

- For Gradle, set **Gradle JVM** to a JDK compatible with the Gradle Wrapper version. If the wrapper supports running on Java 21, you can use JDK 21 to minimize differences between developer machines and CI.
- For Maven, check **Maven Runner JRE** or the JRE setting used to run Maven. This JVM launches Maven; Maven Toolchains can select a different JDK for the compiler and toolchain-aware plugins.
- For Run/Debug configurations running the application directly from the IDE, set the JRE to JDK 21 or the project SDK configuration. This is a separate choice; do not assume it always follows the test toolchain.

If the project uses Gradle or Maven as the primary build source of truth, configure the IDE to delegate builds and tests to that tool. This ensures IDE actions use the same tasks, compiler options, and test runtime as CI. If the team intentionally uses the IDE's built-in compiler/test runner, align the equivalent Java settings and document them clearly in the development guide.

Menu names and locations may vary by IDE version; the items to check remain Project SDK, language level, Gradle JVM/Maven Runner JRE, and the JRE of Run/Debug configurations.

## 3. Configuring the Gradle Java Toolchain

The Java toolchain tells Gradle which JDK Java tasks should use. With the Java plugin, toolchain configuration applies to compilation, test, and Javadoc tasks accordingly.

Example with Kotlin DSL in `build.gradle.kts`:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 21
}
```

The configuration above serves two purposes:

- `languageVersion = 21` instructs Gradle to locate JDK 21 as the toolchain for Java tasks.
- `options.release = 21` instructs the compiler to conform to Java 21 APIs and bytecode format. This is an explicit way to establish the source code compatibility baseline.

If the project has custom test tasks or needs an explicit launcher for a special task, you can configure the launcher as follows:

```kotlin
tasks.withType<Test>().configureEach {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

For standard `Test` tasks created by the Java plugin, the configured toolchain is typically used automatically by Gradle. Explicit launcher configuration is useful when controlling custom test tasks, such as an additionally registered integration test task. Apply the same rule to any custom JVM-executing tasks created by the project.

### JVM Running the Gradle Daemon

The toolchain is not synonymous with the JVM running the Gradle daemon. The daemon's JVM must fall within the compatibility range supported by your Gradle Wrapper version. You can inspect Gradle's JVM with:

```bash
./gradlew --version
```

List the toolchains Gradle detects with:

```bash
./gradlew -q javaToolchains
```

If Gradle cannot find JDK 21, install JDK 21 or configure a toolchain resolution/download mechanism permitted by your organization. Do not assume every Gradle setup automatically downloads a JDK when a toolchain is missing; auto-provisioning depends on resolver configuration and the environment's network policy.

Keep the Gradle Wrapper in the repository and require team members/CI to run `./gradlew` instead of a globally installed Gradle. The wrapper standardizes the build tool version; the toolchain standardizes the JDK used by Java tasks. These two configurations solve different problems.

## 4. Configuring Maven Compiler and Test Toolchains

With Maven, distinguish the JVM running Maven from the JDK used by plugins. `JAVA_HOME` usually determines the JVM launching Maven. Maven Toolchains allow Maven to pick a specific JDK for toolchain-aware plugins, such as Maven Compiler Plugin and Maven Surefire/Failsafe Plugin.

### Setting the Java Release

In `pom.xml`, declare the baseline:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

Ensure the project pins a current Maven Compiler Plugin version that supports the `maven.compiler.release` property. The `release` property passes the corresponding option to the compiler, restricting syntax, bytecode, and allowed Java API references to Java 21.

Setting release alone does not mean Maven automatically runs tests on JDK 21. To choose the JDK for toolchain-aware plugins, configure the Maven Toolchains Plugin.

### Declaring JDK 21 for Maven Toolchains

Example plugin section in `pom.xml`:

```xml
<build>
    <plugins>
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
                        <version>21</version>
                    </jdk>
                </toolchains>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Maven Toolchains Plugin 3.3.0 still supports the `toolchain` goal together with a `toolchains.xml` file as shown above. The plugin also provides the `select-jdk-toolchain` goal to auto-discover locally installed JDKs and select by version/vendor; you can use that goal when your build environment permits auto-discovery. For CI pipelines requiring strict control over JDK paths, explicit toolchain declaration makes selection more predictable.

Maven needs to know where JDK 21 resides on each machine. Declare the toolchain in the user's `~/.m2/toolchains.xml` file or generate this file in CI:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>21</version>
        </provides>
        <configuration>
            <jdkHome>/absolute/path/to/jdk-21</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

Replace the sample path with the environment's actual JDK 21 directory. Do not commit personal machine-dependent absolute paths to the repository. CI must install JDK 21 and provide the corresponding toolchains file before running Maven.

Once a toolchain is selected, toolchain-aware plugins can use that JDK. Maven Compiler Plugin uses it to compile; Surefire and Failsafe can use the toolchain to run unit tests and integration tests. Check the plugin versions your project pins and the build logs to confirm they actually pick up the toolchain.

The following command shows the JVM running Maven:

```bash
./mvnw -version
```

This output does not prove by itself that the compiler or test fork uses the same JDK. When diagnosing toolchain selection, run the build with verbose logging:

```bash
./mvnw -X test
```

Use the Maven Wrapper (`./mvnw`) to pin the Maven version across personal machines and CI. Do not rely on a globally installed Maven because each machine may have a different version.

## 5. Synchronizing Test Runners

The test runner is an independent configuration point that needs verification. A project can compile with JDK 21 yet run tests on a different JVM if a custom test task, IDE runner, or Maven plugin does not use the expected toolchain.

With Gradle, the Java toolchain applies to `Test` tasks managed by the Java plugin. Check any integration test tasks, test tasks created by other plugins, and custom tasks. If a task spawns its own JVM, specify the JDK 21 launcher explicitly.

With Maven, confirm that the toolchain is selected and that the Surefire/Failsafe versions in use support it. If tests are executed directly by the IDE, verify the JRE in the test configuration or switch test execution to Gradle/Maven according to repository standards.

A simple diagnostic check inside a test is logging the runtime version:

```java
System.out.println("Test runtime: " + Runtime.version());
```

Use this information when investigating environment issues; you do not necessarily need to keep print statements in every test. If the team intentionally tests across multiple Java versions, declare that runtime matrix in CI and document which version is the production baseline.

## 6. Synchronizing CI with Developer Machines

CI should execute the same workflow the team uses locally:

1. Check out the repository and use the committed Gradle Wrapper or Maven Wrapper.
2. Install the JDK 21 distribution according to organizational policy.
3. Set `JAVA_HOME` and `PATH` so the wrapper launches on an appropriate JVM.
4. Provide Maven `toolchains.xml` if the project uses Maven Toolchains.
5. Run the build and tests through the wrapper.
6. Inspect logs to confirm that compiler/test tasks selected the intended JDK.

Example verification commands with Gradle:

```bash
java -version
javac -version
./gradlew --version
./gradlew -q javaToolchains
./gradlew clean test
```

Example with Maven:

```bash
java -version
javac -version
./mvnw -version
./mvnw -B -ntp clean verify
```

`java -version` and `javac -version` reflect the executables resolved in the current shell environment. `gradlew --version` or `mvnw -version` shows the JVM running the build tool. Combined with toolchain reports and task logs, they help detect when a machine is using the wrong JDK.

Do not check only once in the setup step and assume the entire pipeline is consistent. Submodules, custom tasks, and integration test jobs may have their own settings. If CI uses a multi-JDK matrix to check compatibility, keep additional compatibility jobs separate from the job verifying the Java 21 baseline.

## 7. Choosing the Production Runtime

An application compiled for Java 21 requires a runtime compatible with the bytecode and APIs it uses. With `--release 21`, class files are generated at the Java 21 level; runtimes older than Java 21 cannot execute these class files. If production runs an older runtime, the failure can appear as an `UnsupportedClassVersionError`.

For container deployments, you can use a JDK image in the build stage and a Java 21 runtime image in the final stage. Illustrative example with Maven and Eclipse Temurin:

```dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace
COPY . .
RUN ./mvnw -B -ntp clean package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /workspace/target/app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Replace `target/app.jar` with the project's actual artifact name. If the application needs JDK tools in production for defined operational tasks, pick a runtime image that includes those tools; if it only runs the application, a smaller runtime image is usually preferable.

To keep release environments reproducible:

- Use an organization-approved Java 21 runtime image.
- Pin the image by specific tag and digest in release workflows when reproducibility is required.
- Apply security patch updates regularly rather than keeping an old image indefinitely.
- Check the Java version inside the deployment image or environment itself, not only the JDK in the build stage.
- Run smoke tests or integration tests on the exact major runtime and distribution used in production.

If production runs on virtual machines or bare-metal servers, perform the same `java -version` check under the exact user, service unit, and launch environment used by the application. A service may receive a different `PATH` or `JAVA_HOME` than an administrator's login shell.

## 8. Detecting and Resolving JDK Mismatch Errors

| Symptom | Common Cause | How to Check and Fix |
|---|---|---|
| IDE does not recognize Java 21 syntax/APIs | Project SDK or language level is lower than 21 | Set Project SDK and language level to 21, then re-sync the project |
| IDE runs fine, but CI fails to compile | IDE uses a different compiler/JDK than the repository's build tool | Run the build locally with the wrapper; check toolchain and compiler release |
| Gradle fails to start after switching JDKs | Gradle daemon JVM is incompatible with the Gradle Wrapper version | Run `./gradlew --version`, check the compatibility matrix, and configure the daemon JVM |
| Maven runs on the desired JDK, but the compiler uses another JDK | The Maven process and Maven Toolchains are two separate selections | Check `mvnw -version`, `toolchains.xml`, and toolchain selection logs |
| Build succeeds, but tests run on a different Java version | IDE test runner or test task/plugin does not pick up the toolchain | Check the test launcher, Surefire/Failsafe, and the actual runtime inside tests |
| Application fails with `UnsupportedClassVersionError` in production | Production runtime is older than the compiled bytecode level | Check Java in the actual deployment environment and upgrade the runtime to a compatible level |
| Application compiles, but fails when calling a new API | Compiler only sets source/target without restricting APIs via release | Use `--release 21` via Gradle `options.release` or Maven `maven.compiler.release` |

When switching JDKs, restart the IDE or daemon if the tool still holds onto an old JVM process. With Gradle, you can stop the daemon using:

```bash
./gradlew --stop
```

Then re-run the wrapper and check the JVM version. With Maven, each wrapper invocation typically starts a new process; if Maven is invoked from an IDE or long-lived service, verify the JVM held by that process.

## 9. Checklist Before Merging or Releasing

- [ ] Repository pins the Gradle Wrapper or Maven Wrapper.
- [ ] Project SDK and language level in the IDE are set to Java 21.
- [ ] The JVM running Gradle/Maven is compatible with the pinned build tool version.
- [ ] The compiler toolchain selects JDK 21.
- [ ] The compiler uses `--release 21` to restrict APIs and bytecode.
- [ ] Unit tests and integration tests run on JDK 21 according to the project baseline.
- [ ] CI installs the right JDK distribution, provides toolchain configuration, and runs the wrapper.
- [ ] Run/Debug configurations in the IDE use the agreed-upon runtime.
- [ ] Production images or servers run a compatible Java 21 runtime.
- [ ] JDK patches and runtime images have a clear update, testing, and release schedule.

When doing a quick check, verify each layer in order: IDE SDK → wrapper/daemon JVM → compiler toolchain → test launcher → production runtime. Recording the version at each layer helps locate the exact mismatch instead of randomly changing `JAVA_HOME`.

## Official References

- [Gradle: Toolchains for JVM projects](https://docs.gradle.org/current/userguide/toolchains.html)
- [Maven: Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
- [Apache Maven Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/)
- [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Maven Surefire Plugin: Using Toolchains](https://maven.apache.org/surefire/maven-surefire-plugin/examples/toolchains.html)
- [Oracle: Java SE 21 Documentation](https://docs.oracle.com/en/java/javase/21/)
