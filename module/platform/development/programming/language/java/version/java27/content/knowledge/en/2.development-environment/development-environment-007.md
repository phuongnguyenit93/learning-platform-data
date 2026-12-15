# Reproducing Environments with Toolchains and Project Configuration

When multiple people develop a Java application together, the same build command must use the same tool versions, the same JDK, and the same defined set of dependencies. If a developer's machine uses one JDK, CI uses another JDK, or each machine picks its own Gradle/Maven version, build results can diverge even with identical source code.

Reproducing the development environment means declaring key requirements directly in the project configuration so new team members, IDEs, and CI can set up and run builds according to the same conventions. With Java 27, it is necessary to distinguish the JDK version used to run the build tool, the JDK used to compile, and the Java version the product must support.

## 1. Components That Must Be Pinned

A Java environment has multiple layers. Each layer solves a separate problem and needs to be configured in the right place.

| Component | Role | Typical Configuration |
| --- | --- | --- |
| Build tool | Determines the Gradle or Maven version executing build tasks | Gradle Wrapper or Maven Wrapper |
| JVM running the build tool | JVM running the Gradle Daemon or Maven process | Gradle Daemon JVM criteria; JVM launching Maven |
| JDK toolchain | JDK providing `javac`, `java`, and `javadoc` for compile, test, and related tasks | Gradle Java Toolchains or Maven Toolchains |
| Target Java version | Limits Java syntax, bytecode, and APIs that source code may use | `--release` or `maven.compiler.release` |
| Dependencies and plugins | Determines libraries and plugins participating in the build | Explicit version declarations, dependency locking, and verification |
| Operating system environment | Affects native tools, CPU architecture, paths, locale, and environment variables | CI image/container and environment configuration |

The wrapper pins the build tool. The toolchain selects the JDK for Java tasks. `--release` restricts the Java version the source code targets. These three configurations complement rather than replace each other.

For example, a project can run Gradle 9.9.2 on JDK 27, use Java Toolchain 27 to compile and test, and set `options.release` to 27. If the product needs to run on Java 25, you can still use JDK 27 to build while setting the target version to 25, provided the source code does not use features or APIs introduced only in Java 26/27.

## 2. Choosing the Build-Running JDK and Project JDK

### Build Tool Runtime JDK

This is the JVM launching Gradle or Maven. This JVM must satisfy the requirements of the build tool version in use. With Gradle, distinguish between the client JVM and the Daemon JVM: the client launches the wrapper, while the Daemon executes the build and maintains state across runs.

Starting from Gradle 9.8.0, JDK 27 is supported for running Gradle and serving as a Java Toolchain. When building a Java 27 project, choose a supported Gradle version and check the compatibility matrix before upgrading. Current compatibility documentation lists Java 27 starting from Gradle 9.8.0.

Maven is launched using the JVM from the process environment, typically selected via `JAVA_HOME` or `PATH`. Maven Toolchains can select a different JDK for toolchain-aware plugins. Therefore, Maven running on JDK 21 does not mean the compiler must use JDK 21.

### Project JDK Toolchain

The toolchain describes the JDK that tasks need to use. For Java, the compiler uses `javac`, tests and execution tasks use `java`, and Javadoc uses `javadoc`. Declaring the toolchain at the project level lets the build tool pick the right JDK without hardcoding each machine's local installation path in the build file.

If you need to constrain the JDK vendor as well, you can declare a vendor. For example, a team can standardize on Eclipse Temurin or an organization-approved distribution. Specify a vendor only when there is a specific compatibility or policy requirement; otherwise, vendor constraints reduce the pool of JDKs that satisfy the configuration.

A toolchain specifying only major version 27 does not lock the exact patch and build number. If every machine must use the exact same distribution and JDK update, manage the JDK via digest-pinned images/containers or an internal artifact repository, and verify the full version in CI.

### Target Java Version

Toolchain and target version answer two different questions:

- Toolchain answers: which JDK will the compiler and Java tasks run with?
- `--release` answers: which Java version's syntax and APIs may the source code use, and which version is the bytecode generated for?

Use `--release` when strict compatibility control is needed. Setting the toolchain to JDK 27 alone does not prevent source code from using APIs newer than the runtime version supported by the product. Conversely, setting `--release 25` does not automatically select JDK 25 to run the build.

## 3. Configuring a Project with Gradle

### Locking the Gradle Version with the Wrapper

Commit the Gradle Wrapper to the repository so everyone uses the exact Gradle version chosen by the project. The wrapper consists of build runner scripts and configuration in `gradle/wrapper/gradle-wrapper.properties`.

Example configuration using Gradle 9.9.2:

```properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-9.9.2-bin.zip
distributionSha256Sum=<SHA-256-of-Gradle-9.9.2-package>
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
```

Obtain the checksum from Gradle's official checksums page rather than computing it yourself from a freshly downloaded archive and treating that as an independent source of verification. When updating the Wrapper, verify the URL, distribution checksum, and the checksum of `gradle-wrapper.jar`. The Wrapper JAR runs before the build script, so it should be treated as an important part of the software supply chain.

Use the Wrapper script instead of invoking a globally installed Gradle:

```bash
./gradlew clean build
```

On Windows:

```powershell
.\gradlew.bat clean build
```

### Locking the JVM Running the Gradle Daemon

If you want every machine and CI to use the same major version for the Gradle Daemon, generate a JVM criteria file in the repository:

```bash
./gradlew updateDaemonJvm --jvm-version=27
```

This command creates or updates `gradle/gradle-daemon-jvm.properties`. Commit this file with the project so the Gradle client locates a matching JVM and starts the Daemon according to the declared criteria. You can add a vendor if the team needs to standardize the JDK vendor.

This feature requires configuring a toolchain download source if you want Gradle to auto-provision the JDK when it is not pre-installed on the machine. One option documented by Gradle is the Foojay Toolchains Resolver Convention Plugin in `settings.gradle`:

```groovy
plugins {
    id 'org.gradle.toolchains.foojay-resolver-convention' version '1.0.0'
}
```

Enable automatic JDK downloads only when the repository and download source align with project policy. In enterprise environments, you can use an internal repository or pre-install the JDK on runners. If no resolver is configured, ensure a suitable JDK is already installed on each machine.

### Declaring the Java Toolchain and Release

For Gradle projects using Groovy DSL, configure `build.gradle`:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 27
}
```

Declaring the toolchain at the Java project level makes compile, test, and Javadoc tasks created by the Java plugin use the matching JDK. `options.release` sets the Java API and bytecode limit for compilation tasks.

If the project uses JDK 27 yet must emit Java 25-compatible bytecode, you can set `options.release = 25`. In that case, syntax or APIs introduced only in Java 26/27 must not be used. Configure this consistently across all source sets and any additional compile tasks created by other plugins.

You can inspect the JDKs detected by Gradle with:

```bash
./gradlew -q javaToolchains
```

The output shows version, vendor, architecture, installation path, and discovery source. If you just changed toolchain configuration and the Daemon retains stale state, stop the Daemon and re-run the build:

```bash
./gradlew --stop
./gradlew clean check
```

### Locking Dependencies and Verifying Artifacts

Toolchain configuration does not pin library versions. Declare dependency and plugin versions explicitly, centralize versions with a version catalog when appropriate, and avoid dynamic selectors like `1.+`, `latest.release`, or snapshot dependencies in release builds.

Gradle supports dependency locking. You can enable it for all configurations in `build.gradle`:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Then run tasks that trigger resolution to generate or update the lock state:

```bash
./gradlew dependencies --write-locks
```

Commit `gradle.lockfile` to source control and update it intentionally when upgrading dependency versions. For projects requiring artifact integrity checks, you can generate verification metadata:

```bash
./gradlew --write-verification-metadata sha256
```

The `gradle/verification-metadata.xml` file records checksums to verify in subsequent builds. Carefully review the bootstrap result before committing; checksums generated from the current repository do not by themselves prove the initial artifacts were trustworthy.

## 4. Configuring a Project with Maven

### Locking the Maven Version with the Maven Wrapper

Maven Wrapper brings the required Maven version into the project configuration. Wrapper files reside in `.mvn/wrapper`, while the build runner scripts are `mvnw` and `mvnw.cmd`.

Create or update the Wrapper using Maven Wrapper Plugin:

```bash
mvn wrapper:wrapper -Dtype=bin
```

In `.mvn/wrapper/maven-wrapper.properties`, declare the URL of a specific Maven version and its corresponding checksums:

```properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/<maven-version>/apache-maven-<maven-version>-bin.zip
distributionSha256Sum=<SHA-256-of-Maven-package>
wrapperSha256Sum=<SHA-256-of-maven-wrapper.jar>
```

The wrapper generation command above selects the `bin` type, so the project includes a Wrapper JAR and can verify both checksums. If the project uses the default `only-script` type, there is no Wrapper JAR, so omit `wrapperSha256Sum`. Replace placeholders with versions and checksums approved by the team. When using an internal repository mirror, configure the mirror URL per organizational policy and verify artifact provenance.

Run the build using the Wrapper:

```bash
./mvnw clean verify
```

On Windows:

```powershell
.\mvnw.cmd clean verify
```

### Selecting a JDK with Maven Toolchains

Maven Toolchains allow a project to request a JDK for toolchain-aware plugins, independent of the JDK running Maven. Maven Toolchains Plugin 3.3.0 provides the `select-jdk-toolchain` goal to discover installed JDKs and pick a matching one.

In `pom.xml`, declare the target Java version and toolchain requirement:

```xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <toolchain.jdk.version>27</toolchain.jdk.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-toolchains-plugin</artifactId>
            <version>3.3.0</version>
            <executions>
                <execution>
                    <goals>
                        <goal>select-jdk-toolchain</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
        </plugin>
    </plugins>
</build>
```

The `select-jdk-toolchain` goal picks a matching JDK from discovered JDKs and declared toolchains. You can add the `toolchain.jdk.vendor` property if you need to restrict the vendor. Maven plugins that support JDK toolchains, such as Compiler, Surefire, Failsafe, and Javadoc, can use the selected JDK.

If auto-discovery cannot locate the JDK, you can declare per-machine installation paths in `~/.m2/toolchains.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>27</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/path/to/jdk-27</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

Paths in this file are local, so each machine may need a different value. Do not put personal machine absolute paths into `pom.xml`. The POM should only describe the JDK requirement; the machine's toolchains file is responsible for mapping that requirement to where the JDK is installed.

### Distinguishing the Maven JVM from the Compiler JDK

Maven Wrapper pins the Maven version. `JAVA_HOME` determines the JVM launching Maven. Maven Toolchains select the JDK for compatible plugins. `maven.compiler.release` restricts the Java version produced by the compiler.

For a Java 27 project, you can set both `toolchain.jdk.version` and `maven.compiler.release` to 27. If releasing for Java 25, use JDK 27 to build while setting `maven.compiler.release` to 25. Ensure the compiler plugin and selected JDK support that release.

Pin plugin versions in `pluginManagement` or declare them directly in the POM. Dependencies should use explicit versions or a managed BOM. Do not rely on implicit default plugin versions from each machine's Maven environment.

## 5. Synchronizing IDEs and CI

The configuration in the POM or Gradle build file is the source of project requirements. IDEs still maintain their own JVM options, so verify that running actions in the IDE yields the same results as running commands from the terminal.

For Gradle projects:

- Open the IDE's Gradle settings and choose a Gradle JVM compatible with the project's Daemon criteria.
- Set the Project SDK and Java language level according to project requirements.
- Import the project using the Gradle Wrapper, then run the same `check` or `build` task as CI.

For Maven projects:

- Select a Maven Runner JRE compatible with the requirements for running Maven.
- Choose an appropriate JDK for the Maven importer so importing and syncing do not use an unexpected JVM.
- Use the Maven Wrapper and keep `pom.xml` as the place declaring compiler/toolchain settings.

In CI, use the same Wrapper and designated JDK. For example, a Gradle job might run:

```bash
./gradlew --version
./gradlew clean check
```

A Maven job might run:

```bash
./mvnw --version
./mvnw -B -ntp clean verify
```

Include the version check step in CI logs so that when a build fails, you can identify which Maven/Gradle and JVM the runner used. If the project depends on native libraries, C/C++ tools, browser drivers, or architecture-specific images, also pin the operating system, CPU architecture, and corresponding tools. You can use digest-pinned container images to control the OS layer.

Project configuration files that should be committed include the Wrapper, build files, version catalogs, lockfiles, dependency verification metadata, and Gradle Daemon JVM criteria if used by the project. Do not commit caches, passwords, tokens, personal config files, or JDK installation paths valid only on a single machine. Repository credentials should be passed via CI secrets or your organization's secret management mechanism.

## 6. Procedure for Setting Up a New Environment

You can apply the following procedure when a new team member clones the repository or when provisioning a new CI runner:

1. Read the project documentation to identify the build tool, JDK major version, vendor, and target Java version.
2. Install the required JDK or configure the project-approved provisioning source.
3. Run `java --version` and `javac --version` to verify the local JDK.
4. Run the Wrapper to check the build tool version; do not rely on a globally installed Gradle/Maven.
5. Inspect discovered toolchains and confirm compile/test use the right JDK.
6. Run the build and tests from the terminal.
7. Open the project in the IDE, align the IDE's JVM with the project configuration, and re-run a verification task.
8. Run the same build command in CI and compare version logs, dependency resolution, and test results.

Some useful diagnostic commands:

| Goal | Gradle | Maven |
| --- | --- | --- |
| Check build tool and build-running JVM | `./gradlew --version` | `./mvnw --version` |
| View discovered JDK toolchains | `./gradlew -q javaToolchains` | `./mvnw org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains` |
| Run primary verification | `./gradlew clean check` | `./mvnw -B -ntp clean verify` |

If terminal commands succeed while the IDE fails, inspect the IDE, importer, and runner JVMs. If the IDE succeeds while CI fails, compare Wrapper versions, JDK vendor/build, runner architecture, environment variables, and repository mirrors.

## 7. Common Errors and How to Resolve Them

### Build Runs on a Different JDK than the Compile JDK

The cause is usually confusing the JVM running the build tool with the toolchain. Check `--version` of the Wrapper, toolchain selection logs, and `JAVA_HOME` configuration. For Gradle, also inspect Daemon JVM criteria; for Maven, check toolchain requirements in the POM and JDK discovery output.

### Gradle Cannot Find JDK 27

Verify the JDK is properly installed and `bin/java` is executable. Run `./gradlew -q javaToolchains` to see what Gradle detects. If you want automatic JDK downloads, configure a toolchain download resolver; if using pre-installed JDKs, declare the source or path per Gradle documentation. Also check the Gradle version: Gradle 9.8.0 or newer is required to run on JDK 27.

### Maven Cannot Select a Toolchain

Run the `display-discovered-jdk-toolchains` goal to see which JDKs Maven discovers. Ensure the version and vendor in the POM match the JDK installed on the machine. If not using discovery, check `~/.m2/toolchains.xml` and the `jdkHome` value. Confirm that the required plugins support Maven Toolchains.

### Passes on a Personal Machine but Fails in CI

Check whether CI uses the repository's Wrapper or calls a pre-installed build tool. Compare JDK major version, vendor, build number, operating system, architecture, environment variables, and repository sources. If stricter locking than major version is needed, use a managed and verified JDK image or tool repository.

### Same Source Code, Yet Dependencies Change

Check the version catalog, plugin versions, BOM, and lockfile. Remove dynamic selectors from release builds. Enable dependency verification if the project requires verifying artifact checksums or signatures. When updating libraries, review changes to lockfiles and verification metadata as part of the code change.

### Wrapper Download Fails Due to Checksum

Do not delete the checksum to bypass the error. Check the URL, distribution version, and checksum published from the official source. If using a mirror, verify the mirror has synced the artifact matching the approved release. Only update the Wrapper after verifying the script, JAR, and properties file.

## 8. Limits of Reproducibility

Toolchains and Wrappers help standardize build tools, but they do not automatically guarantee every output file is byte-for-byte identical. Outputs can still depend on the operating system, CPU architecture, native libraries, locale, timezone, timestamps inside archives, environment variables, data fetched over the network, and non-deterministic build code.

For builds requiring artifact-level reproducibility, additionally control timestamps, packaging order, dependency provenance, native tools, and OS images. Any dependencies or plugins downloaded during the build also need trusted sources and stable versions. When a project requires a higher level of assurance, incorporate these checks into the pipeline rather than relying solely on JDK configuration.

## 9. Official References

- [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html)
- [Gradle Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html)
- [Gradle Daemon and Daemon JVM criteria](https://docs.gradle.org/current/userguide/gradle_daemon.html)
- [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html)
- [Securing the Gradle Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html)
- [Gradle Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html)
- [Gradle Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html)
- [Apache Maven Wrapper](https://maven.apache.org/tools/wrapper/)
- [Apache Maven Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains)
- [Apache Maven Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/)
- [Apache Maven Guide to Targeting a Java Version](https://maven.apache.org/guides/mini/guide-java-target.html)
- [Apache Maven Available Plugins](https://maven.apache.org/plugins/)
