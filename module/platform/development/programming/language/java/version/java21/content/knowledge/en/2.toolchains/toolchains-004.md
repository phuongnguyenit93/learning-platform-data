# Configuring Java Toolchains for Maven and Gradle

In a Java 21 project, toolchain configuration ensures that every developer machine and CI environment selects the right JDK for compilation, testing, and documentation generation tasks. As a result, build outcomes do not depend solely on whichever JDK is set in `JAVA_HOME` or whichever JDK the IDE uses to launch the build tool.

Both Maven and Gradle support toolchains, though their declarations differ. Before configuring them, distinguish the three Java versions that can appear within a single build:

| Component | Meaning | Example |
|---|---|---|
| Build tool runtime JVM | JDK/JVM used to launch Maven or the Gradle daemon | Maven running on JDK 17 |
| JDK toolchain | JDK providing `javac`, `java`, or `javadoc` for project tasks | Compiling and running tests with JDK 21 |
| Target Java release | Language version, Java APIs, and bytecode format that source code is allowed to use | `--release 21` |

These three values are related, not synonymous. For instance, Maven can run on JDK 17, use JDK 21 as its toolchain, and compile source code targeting Java 21. If you need to build a library that runs on Java 17, you can still use JDK 21 as the compiler toolchain while setting the target release to 17.

## Why Are Toolchains Needed?

Without a toolchain declaration, the compiler typically uses the JDK running the build tool. Two developers with different `JAVA_HOME` settings could inadvertently compile with different JDKs. A build might pass locally on a personal machine but fail on CI, or emit bytecode and call APIs incompatible with the deployment environment.

Toolchains solve JDK selection at the project level. In Gradle, Java toolchain configuration applies to toolchain-aware compilation, test, and Javadoc tasks. In Maven, `maven-toolchains-plugin` passes the selected JDK into the build session for toolchain-aware plugins to use; therefore, verify which plugins actually support this mechanism.

A toolchain does not automatically replace target release configuration. Use a toolchain to pick the toolset, and use `--release` to restrict the language, Java APIs, and output bytecode. For a Java 21 project, the standard setup is JDK toolchain 21 combined with `release` 21.

## Maven Configuration

### Selecting JDK 21 via Auto-Discovery

Starting from version 3.2.0, `maven-toolchains-plugin` can discover JDKs installed in well-known locations or declared via environment variables. Version 3.3.0 provides the `select-jdk-toolchain` goal to pick a matching JDK without requiring you to write `toolchains.xml` manually.

The following example requests a JDK in the Java 21 branch and sets the compilation release to 21. Plugin versions are pinned explicitly so build behavior does not change silently when the Maven environment changes.

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <toolchain.jdk.version>[21,22)</toolchain.jdk.version>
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

The `[21,22)` property is a Maven version range used to match JDK 21, including patch updates such as 21.0.x while excluding Java 22. You can add `toolchain.jdk.vendor` if your organization requires standardizing the JDK vendor; the value must match the vendor information discovered by the plugin.

Before building, inspect the JDKs visible to the plugin:

```bash
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains
```

If no matching JDK appears in the output, install JDK 21 or configure the JDK path through an environment variable discoverable by the plugin. The `select-jdk-toolchain` goal only chooses among discovered JDKs or declared toolchains; it does not guarantee automatic JDK downloads to the machine.

### Declaring the JDK Path with `toolchains.xml`

In environments where auto-discovery does not find the JDK, or when you want to declare installation paths explicitly, create a `toolchains.xml` file at `${user.home}/.m2/toolchains.xml` on each machine.

Example:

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
            <jdkHome>/absolute/path/to/jdk-21</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

Replace `/absolute/path/to/jdk-21` with the actual JDK 21 directory on the machine. This path is local configuration; do not commit it to `pom.xml` or share it verbatim across Windows, Linux, and macOS.

When using this file, configure the plugin in `pom.xml` with the `toolchain` goal and the matching version/vendor criteria:

```xml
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
                <version>[21,22)</version>
                <vendor>temurin</vendor>
            </jdk>
        </toolchains>
    </configuration>
</plugin>
```

Maven matches the `version` and `vendor` values in the POM against the `provides` section of `toolchains.xml`. The `[21,22)` range is helpful when the local file records a full version like `21.0.2` rather than just `21`. If the criteria do not match, Maven reports that no matching toolchain was found.

### Maven Scope and Verification

The selected toolchain can be used by toolchain-aware Maven plugins, such as `maven-compiler-plugin`, Surefire, Failsafe, and Javadoc in their respective toolchain-capable versions. A plugin that does not support toolchains can still fall back to its default JVM or tool. Additionally, a `jdkToolchain` parameter configured directly inside a plugin such as the Maven Compiler Plugin can override the shared toolchain for that specific plugin.

The following commands help distinguish the JDK running Maven from the JDK selected for the project:

```bash
# Display Maven and the JVM currently running Maven
mvn -v

# List JDKs discovered by the Maven Toolchains Plugin
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains

# Run the build and observe toolchain selection details in the logs
mvn -X clean verify
```

`mvn -v` only tells you the JVM running Maven. To verify the JDK used by the compiler, inspect the logs of the toolchain selection step and the compiler plugin.

## Gradle Configuration

Gradle declares the Java toolchain directly inside the `java` block. Project-level configuration causes Java tasks such as compile, test, and Javadoc to use the same toolchain version.

### Groovy DSL — `build.gradle`

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
}
```

### Kotlin DSL — `build.gradle.kts`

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

`languageVersion = JavaLanguageVersion.of(21)` tells Gradle to select JDK 21 as the toolchain. `options.release = 21` instructs the compiler to conform to the Java 21 specification, use Java 21 APIs, and produce Java 21-compatible bytecode.

Gradle automatically detects installed JDKs. If a matching JDK is not found, Gradle will only auto-download one when the build has configured a toolchain download repository via a resolver plugin; if no such mechanism is configured, JDK 21 must be installed on the machine or CI. Do not assume that declaring `languageVersion` alone causes Gradle to download the JDK.

### Distinguishing the Gradle Runtime JDK and Toolchain JDK

`java.toolchain` selects the JDK for project tasks. The JVM running the Gradle daemon is chosen separately and is usually influenced by the launch environment, IDE, or daemon JVM settings. These two JVMs can differ.

For Java 21, pay attention to the Gradle Wrapper version:

- Gradle 8.4 supports using Java 21 via toolchains to compile, test, and run Java programs.
- Gradle 8.5 and later support running Gradle itself on a Java 21 JVM.

Therefore, if CI or the IDE runs Gradle on JDK 21, the Wrapper must be 8.5 or later. Check the Gradle version and the JVM running Gradle with:

```bash
./gradlew --version
```

On Windows, you can use `gradlew.bat --version`. This command displays Gradle's JVM; to verify the project toolchain, check the toolchain details in the build log or run the `javaToolchains` task when the Java plugin is applied:

```bash
./gradlew javaToolchains
```

## Choosing `--release` for Your Deployment Version

The toolchain and release can use two different versions. For example, a library may need to be compiled with a JDK 21 compiler while still running on Java 17:

**Maven:**

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <toolchain.jdk.version>[21,22)</toolchain.jdk.version>
</properties>
```

**Gradle Kotlin DSL:**

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 17
}
```

The JDK 21 toolchain provides the JDK 21 compiler and tools; release 17 restricts the syntax, Java APIs, and class file format to Java 17. The machine running the application still requires a JVM compatible with the output bytecode—in this example, Java 17 or later.

## Common Configuration Mistakes

| Symptom | Common Cause | How to Fix |
|---|---|---|
| `maven.compiler.release=21` is set, yet Maven reports the compiler does not support Java 21 | The actual JDK used by the compiler is older than 21, or Maven did not select the toolchain | Check `mvn -v`, the discovered JDK list, and toolchain selection logs |
| Maven reports no toolchain found | The JDK is not installed/discovered, or `version`/`vendor` do not match | Inspect discovery output; use the `[21,22)` range; verify `jdkHome` and `provides` metadata if using `toolchains.xml` |
| Gradle reports it cannot find a Java 21 toolchain | The machine lacks JDK 21 and no resolver is configured to download JDKs | Install JDK 21 or configure an appropriate toolchain download repository |
| Gradle fails to start when `JAVA_HOME` points to JDK 21 | The Gradle Wrapper is too old to run on Java 21 | Use Wrapper 8.5 or later if Gradle itself runs on JDK 21 |
| Build passes on a personal machine but fails in CI | JDK, vendor, or toolchain configuration differs across environments | Declare versions explicitly, standardize vendor when needed, install the JDK in CI, and commit the Maven/Gradle Wrapper |

Do not use `sourceCompatibility` and `targetCompatibility` as the primary way to select a JDK. Those two properties only set language and bytecode levels; they do not force the build to use a specific JDK and do not restrict APIs the way `--release` does. For modern Java projects, prefer toolchains combined with `--release` when you need to define both the JDK in use and the target Java platform explicitly.

## Adoption Workflow for a Java 21 Project

1. Install JDK 21 on developer machines and CI environments, or configure a resolver so the build tool can provision a matching JDK.
2. Pick a supported Maven/Gradle Wrapper version and commit the Wrapper files to the repository.
3. Declare JDK toolchain 21 in the POM or Gradle build script.
4. Set the target release to 21 if the product requires running on Java 21; choose a lower release if backward compatibility is needed.
5. Run the build and check logs to confirm the selected JDK. Also verify test and Javadoc tasks if the project uses them.
6. Align CI and IDE configurations with the project's requirements while keeping machine-specific JDK installation paths in local configuration.

## Official References

- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
- [Apache Maven — JDK Toolchain Discovery Mechanism](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk-discovery.html)
- [Apache Maven — Guide to Targeting a Java Version](https://maven.apache.org/guides/mini/guide-java-target.html)
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html)
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html)
- [Oracle — The `javac` Command for JDK 21](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html)
