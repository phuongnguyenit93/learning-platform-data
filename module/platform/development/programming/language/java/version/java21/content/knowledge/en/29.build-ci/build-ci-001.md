# Declaring Reproducible JDK Versions and Toolchains

## Objective

A reliable Java build must clearly specify which JDK is used to compile, run tests, and package artifacts. Merely setting `JAVA_HOME` or documenting "use Java 21" is not enough: developer machines, CI runners, and release environments may be using different JDK vendors or update releases.

Java 21 provides the foundation for modern projects, but build reproducibility also depends on the build tool, wrapper, compiler options, dependencies, and how CI provisions the JDK. This lesson explains how to declare toolchains for Gradle and Maven, pin build tool versions, distinguish the JDK running the build from the JDK used for compilation/tests, and verify the actual configuration.

## 1. Distinguishing the Build-Running JDK and the JDK Toolchain

A build pipeline can use multiple JDKs in different roles:

| Component | Role |
|---|---|
| JDK running Maven/Gradle | Runs the build tool itself and its plugins |
| Java compiler toolchain | Provides `javac` used to compile sources |
| Java launcher toolchain | Provides the JVM that runs tests or Java tasks |
| Deployment runtime | The JVM that executes the artifact in production |

These roles may share the same JDK installation, but you should not assume they are always identical. For example, Gradle can run on a JDK pre-installed on CI while using a Java 21 toolchain for compilation and testing. Maven can also run on one JDK and select a separate compiler JDK via Maven Toolchains.

For a reproducible build, explicitly declare:

- The required Java feature version, such as 21.
- The required vendor or distribution if mandated by the organization.
- The version and distribution of Maven/Gradle.
- The compile release target, such as `--release 21`.
- How CI installs and verifies the correct JDK.
- Dependency and plugin versions pinned according to project policy.

## 2. Why Setting `JAVA_HOME` Alone Is Not Enough

`JAVA_HOME` and `PATH` determine which JDK the shell typically invokes when running `java`, `javac`, or a build tool. They do not constitute a complete toolchain declaration for every project.

For example, two developers may both point `JAVA_HOME` to Java 21, while one uses Temurin and the other uses Oracle JDK. Both share the same feature version but differ in vendor, update release, build metadata, or packaging. A CI runner can also automatically change its default JDK when its image is updated.

In addition:

- The build tool may be launched by a different JDK than the compiler selected for the project.
- Some tasks may use a separate Java launcher to run tests or tools.
- `JAVA_HOME` does not pin the Maven/Gradle version.
- `JAVA_HOME` does not pin dependencies, plugins, or the contents of a container image.

Therefore, using `JAVA_HOME` to select a JDK for the build process is necessary, but the project should still declare toolchains and wrappers to express requirements explicitly.

## 3. Declaring a Java 21 Toolchain in Gradle

With the Gradle Java Plugin, declare the toolchain in `build.gradle.kts`:

```kotlin
import org.gradle.jvm.toolchain.JvmVendorSpec

plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 21
}
```

In this configuration:

- `languageVersion` requires a JDK with Java feature version 21.
- `vendor` restricts the vendor according to project requirements; for example, using Eclipse Temurin via the Gradle vendor spec `ADOPTIUM`.
- `options.release = 21` restricts the source language, class-file target, and Java SE API to Java 21.

If the project does not mandate a specific vendor, `vendor` can be omitted so Gradle selects a local JDK matching the toolchain requirement. Even so, CI should clearly specify the JDK source so each runner does not unexpectedly pick a different distribution.

The Java toolchain is used by the Java Plugin for standard Java tasks such as compile, test, and Javadoc. For custom tasks or third-party plugins, verify whether the task actually uses the Gradle toolchain or looks up `JAVA_HOME`/`java` on `PATH` directly.

## 4. Selecting a Separate Java Launcher for Tests or Specific Tasks

A toolchain can provide a launcher for tasks that need to run a JVM. For example, explicitly configuring a `Test` task to use Java 21:

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.withType<Test>().configureEach {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

In a typical project, the `java.toolchain` configuration in the previous section is sufficient for the Java Plugin to choose the appropriate compiler and launcher. Only declare a separate launcher when a task needs to run on a different Java version from the project default, or when the test configuration needs to be explicit.

Do not configure each task individually and repetitively if all of them use the same toolchain. Centralized configuration prevents compiling with Java 21 while accidentally running tests on a different runtime.

## 5. Distinguishing Toolchain Feature Version from Exact JDK Update

`JavaLanguageVersion.of(21)` pins Java feature version 21. It does not necessarily pin the exact update release, such as 21.0.x, build number, or vendor patch level.

If the requirement is simply "use Java 21", the feature version may suffice. If consistent build results across runners are required, also control:

- The vendor/distribution, such as Temurin or Oracle JDK.
- The specific JDK update approved by the organization.
- The download source and checksum of the JDK archive, or an immutable container image digest.
- The security update policy and JDK upgrade schedule.

Do not pin an old JDK version indefinitely just to keep builds identical. Apply security patches through a tested process, then record the new version in the CI configuration. Reproducibility means knowing exactly what the build uses and being able to recreate the same configuration while maintaining a secure update policy.

By default, Gradle detects JDKs already installed on the machine. Automatically downloading a matching JDK when no toolchain is found requires configuring a corresponding toolchain resolver/repository; merely declaring `languageVersion` does not mean Gradle always downloads a JDK from the Internet. If using a resolver, pin and manage the resolver plugin/repository as part of the build configuration.

## 6. Declaring Toolchains in Maven

Maven provides the Toolchains mechanism to select a compiler JDK different from the JDK running Maven. JDK installation paths are typically declared in the user file `~/.m2/toolchains.xml`; you should not commit paths specific to an individual developer's machine to the repository.

Example `toolchains.xml` for JDK 21:

```xml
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
```

`jdkHome` must point to an actual JDK on the machine or CI runner. The value `/opt/jdks/temurin-21` is only an example; each environment must provision the JDK to a known path and create the corresponding toolchain mapping.

In `pom.xml`, declare the toolchain requirement and compile release:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <maven-toolchains-plugin.version>3.2.0</maven-toolchains-plugin.version>
    <maven-compiler-plugin.version>3.13.0</maven-compiler-plugin.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-toolchains-plugin</artifactId>
            <version>${maven-toolchains-plugin.version}</version>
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
                        <vendor>temurin</vendor>
                    </jdk>
                </toolchains>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>${maven-compiler-plugin.version}</version>
            <configuration>
                <release>${maven.compiler.release}</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The Maven Toolchains Plugin selects a matching JDK from `toolchains.xml`. The Maven Compiler Plugin can use the selected toolchain to run the compiler. `maven.compiler.release` still needs to be declared to control the Java SE API and class-file target; merely selecting JDK 21 does not replace the release configuration.

The plugin versions in the example should be managed centrally and updated according to project policy. When upgrading plugins, verify Maven/JDK requirements and re-run the pipeline.

## 7. The JDK Running Maven Still Needs Control

Maven Toolchains selects a JDK for toolchain-aware plugins, but Maven core and other plugins still run in the JVM that launched Maven. Therefore, `toolchains.xml` does not make every plugin automatically run on JDK 21.

Check the Maven runtime with:

```bash
./mvnw -version
```

The output shows the Maven version and the Java runtime currently in use. If the project requires Maven to run on Java 21, CI must launch the wrapper with JDK 21. If the compiler toolchain is also Java 21, verify separately that the Maven Compiler Plugin has selected that JDK.

Do not mistake `mvn -version` showing Java 21 as sole proof that the compiler, test launcher, and every plugin all use the same JDK. Check the build logs or the corresponding task/plugin configuration.

## 8. Pinning the Build Tool Version with a Wrapper

Toolchains pin the JDK, while a Wrapper pins the build tool version. Projects should commit the required wrapper files so developers and CI invoke the exact same version of Maven or Gradle.

For Gradle, use:

```bash
./gradlew --version
./gradlew clean test build
```

Typical wrapper files to commit include `gradlew`, `gradlew.bat`, the `gradle/wrapper/` directory, and `gradle-wrapper.properties`. In `gradle-wrapper.properties`, declare the distribution URL and checksum:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-<approved-version>-bin.zip
distributionSha256Sum=<official-distribution-sha256>
```

Replace the placeholders with the approved Gradle version and SHA-256 from the official release source. The checksum lets the Wrapper verify that the downloaded distribution matches the expected contents.

For Maven, use Maven Wrapper:

```bash
./mvnw --version
./mvnw clean verify
```

Maven Wrapper stores the Maven version in `.mvn/wrapper/maven-wrapper.properties`. You can pin the distribution checksum using the `distributionSha256Sum` property if your project's Wrapper version supports it:

```properties
distributionUrl=https\://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/<approved-version>/apache-maven-<approved-version>-bin.zip
distributionSha256Sum=<official-distribution-sha256>
```

Do not use globally installed `mvn` or `gradle` commands in CI if the goal is to ensure every runner uses the build tool pinned in the repository. Use `./mvnw` or `./gradlew` (on Windows you can use `mvnw.cmd` or `gradlew.bat`).

## 9. Provisioning the JDK Consistently in CI

CI must install or obtain the JDK from a deterministic source before running the build. A pipeline can follow these steps:

1. Select an image/runner with an approved JDK distribution and patch level.
2. Verify `java -version` and `javac -version`.
3. Set `JAVA_HOME` and `PATH` for the JDK running the build.
4. If using Maven Toolchains, generate `toolchains.xml` pointing to the installed compiler JDK.
5. Run the repository's Maven/Gradle Wrapper.
6. Verify the compiler/launcher toolchain actually selected by the build tool.
7. Run tests and package artifacts.

With CI containers, use an immutable image digest when you need to lock the exact image, rather than relying only on tags that can be updated. If using a JDK installation action or task, specify the distribution and version explicitly rather than relying on runner-dependent defaults.

Do not commit secrets, credentials, or personal machine JDK installation paths. Environment configuration files like `toolchains.xml` can be generated in CI from environment variables or the JDK provisioning step.

## 10. Verifying the Actual Toolchain

Do not just read the configuration—confirm that the build tool actually selects the right JDK.

Basic verification commands:

```bash
java -version
javac -version
./gradlew --version
./mvnw --version
```

Run the commands appropriate for your project's build tool. With Gradle, you can use diagnostic tasks or compile/test task logs to inspect the selected compiler/launcher. With Maven, check the Maven Toolchains Plugin and compiler plugin logs to confirm the selected JDK.

After compiling, check the class-file major version:

```bash
javap -verbose -classpath build/classes/java/main com.example.Main
```

With Maven, the default output path is typically `target/classes`; with the Gradle Java Plugin it is typically `build/classes/java/main`. Substitute the classpath and class name for your project. Java 21 produces class-file major version 65.

Checking the class-file version confirms the bytecode target, but does not prove tests ran on the right JVM. Verify the launcher separately and run tests on the target runtime.

## 11. Reproducible Builds Need More Than a JDK Toolchain

Pinning the JDK and Wrapper is an important foundation, but it is not enough to guarantee two builds produce byte-for-byte identical artifacts. Other factors can alter the output:

- Dependencies or plugins using version ranges, dynamic versions, or snapshots whose contents change.
- Repository mirrors returning different artifacts or artifacts without checksum verification.
- Builds depending on system time, timezone, locale, or file ordering.
- Archives recording timestamps or metadata that vary between builds.
- Build scripts reading undeclared environment variables or local files.
- Annotation processors, code generators, or native tools without pinned versions.

To improve reproducibility:

1. Pin plugin and dependency versions; avoid dynamic versions in release builds.
2. Use dependency locking/verification appropriate to your build tool.
3. Pin the Wrapper distribution and verify its checksum.
4. Provision the JDK from a source with an explicit version/checksum or image digest.
5. Declare encoding, locale, and timezone if the build depends on them.
6. Avoid letting the build read files or tools outside the managed dependency list.
7. If byte-for-byte reproducibility is required, configure archive timestamps/ordering and compare artifact hashes across two independent builds.

Build reproducibility is a matter of degree. A build with pinned toolchains reproduces the compiler/runtime environment; achieving byte-for-byte identical artifacts requires controlling all build inputs as well.

## 12. Choosing a Vendor and Update Policy

Java toolchains can restrict the vendor. Gradle provides `JvmVendorSpec` to choose common vendors; Maven Toolchains uses `provides` attributes to match requirements against JDKs registered in `toolchains.xml`.

Only pin a vendor when there is a specific operational or certification reason, such as:

- The organization has standardized on a single JDK distribution.
- Reproducing production environment behavior is required.
- Vendor support, compliance, or certification requirements apply.
- A native provider/tool depends on a particular distribution.

Without such requirements, pinning a vendor can reduce flexibility without meaningfully improving reliability. Whichever vendor you choose, maintain a process to apply security patches and run compatibility tests before upgrading.

Do not treat "Java 21" as a single installation. Record the full output of `java -version`, vendor, runtime build, and compiler toolchain in CI logs for traceability when discrepancies arise.

## 13. Common Configuration Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Setting only `JAVA_HOME` | Compiler/test tasks may use a different JDK | Declare Gradle/Maven toolchains and verify actual tasks |
| Declaring only Java 21 toolchain | Does not pin patch level or build tool version | Manage JDK distribution and Wrapper separately |
| Using `sourceCompatibility`/`targetCompatibility` without setting release | Code may use APIs newer than the minimum runtime | Set `options.release` or `maven.compiler.release` |
| Committing `toolchains.xml` with personal machine paths | Build breaks on other developers' machines or CI | Provision JDKs and generate mappings per environment |
| Using global `mvn`/`gradle` in CI | Build tool version varies across runners | Use Maven/Gradle Wrapper |
| Using mutable container tags | Same pipeline may pull a different image over time | Pin image digest or JDK archive checksum |
| Assuming all Gradle tasks automatically use toolchain | Custom plugins/tasks may invoke JDK on PATH | Inspect task implementation and launcher |
| Assuming Maven Toolchains changes the JVM running Maven | Maven core/plugins still run on the JVM that launched Maven | Control both the JDK running Maven and compiler toolchain |
| Pinning an old JDK without updating | Missing security patches | Maintain an update schedule and run compatibility tests |

## 14. Reproducible Java 21 Build Checklist

Before merging or releasing, confirm:

1. Are the build-running JDK version and vendor defined?
2. Does the compiler toolchain explicitly require Java 21?
3. Is compile release set to `21` if the artifact only supports Java 21?
4. Does the test launcher run on the target runtime?
5. Have the Gradle/Maven Wrapper and distribution checksum been committed/configured?
6. Does Maven Toolchains select the right JDK on every CI runner?
7. Does CI verify `java -version`, compiler, and build tool versions?
8. Is the JDK patch level or container image digest controlled as required?
9. Are dependencies, plugins, and annotation processors version-pinned?
10. Is there a process to apply JDK security patches and re-verify the build?
11. If byte-for-byte reproducible artifacts are required, are hashes compared across two independent builds?

## Conclusion

A reproducible Java 21 build requires explicitly declaring the JDK toolchain, compile release, build tool Wrapper, and how CI provisions the runtime. Gradle uses `java.toolchain`; Maven can use Maven Toolchains to select the compiler JDK while the JDK running Maven must still be controlled separately. `JAVA_HOME` is part of the environment, not a substitute for toolchain declarations. Pin appropriate versions/vendors, verify checksums or image digests when needed, inspect the actual compiler and test launcher, and maintain a security patch update process. These steps help developers and CI produce consistent, traceable, and reproducible builds.
