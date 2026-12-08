# Using Wrappers and Toolchains Consistently Between Local Machines and CI

A Java project may build successfully on a developer's machine yet fail in CI, or vice versa. Often the cause is not in the source code itself, but in environmental differences: the local machine uses a different Gradle/Maven version, a different JDK, a different compiler, resolves dependencies differently, or the IDE launches builds with a different Java runtime than the terminal.

To reduce discrepancies, a project needs to explicitly manage two groups of tools:

- **Wrapper:** pins the build tool version everyone uses to execute builds.
- **Toolchain:** specifies the JDK/compiler used for Java tasks such as compilation, testing, and documentation generation.

These two mechanisms complement each other. The Gradle Wrapper does not automatically dictate every JDK the project uses; a Java toolchain does not automatically pin the Gradle version. With Maven, the Maven Wrapper pins the Maven distribution, while Maven Toolchains helps select the JDK for toolchain-aware plugins. Both layers must be configured, and CI must run the exact wrapper along with the project's Java policy.

## 1. Why Can Local Machines and CI Build Differently?

A command like `build` or `verify` depends on many components:

| Component | Impact |
|---|---|
| Gradle/Maven version | How build scripts/POMs are read, task/lifecycle behavior, dependency resolution, and plugin behavior |
| JDK running build tool | The JVM launching Gradle/Maven, plugins, and certain child processes |
| JDK compiler/toolchain | Supported Java syntax, target bytecode, and target APIs |
| Java runtime for tests | Ability to execute tests and compiled dependencies |
| Plugin version | Compiler, test runner, packaging, code generation, and other build steps |
| Dependency version | APIs, bytecode, and behavior of used libraries |
| Repository/cache | Which artifacts are downloaded, which metadata is used, and resolution timing |
| IDE/terminal/CI configuration | JDK, properties, profiles, environment variables, and working directory |

For example, a developer's machine might have Gradle 8.x and JDK 21, while CI invokes an older pre-installed Gradle with JDK 17. Even on the exact same commit, the build script may use a Gradle API that does not exist in the CI version, or the Gradle daemon cannot start on the selected JDK.

Another case: both environments use the same Gradle Wrapper, but the local machine compiles with JDK 21 while CI uses JDK 17. If the project requires release 21, CI reports a compiler error. If the project requires release 17, both may compile, yet dependencies, plugins, and test runtimes still need checking.

## 2. What Is a Wrapper?

A Wrapper is a set of scripts and metadata included with the repository to launch a build tool version specified by the project. Users run the project's wrapper instead of relying on a globally installed Gradle or Maven on the machine.

Main benefits:

- Every machine uses the same build tool version per committed configuration.
- CI does not depend on pre-installed Gradle/Maven versions on the runner.
- New contributors can build the project after installing Java without manually installing the exact build tool first.
- Upgrading the build tool becomes a reviewable change in source control.
- Documentation, scripts, and CI can use the exact same command.

The Wrapper does not pin the JDK, dependencies, or plugin versions. It only controls downloading and launching the build tool distribution. Therefore, the Wrapper is the foundation for consistent builds, not the entire solution.

## 3. Gradle Wrapper

### 3.1. Gradle Wrapper Files

A Gradle project typically contains these files:

~~~text
order-service/
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
~~~

Role of each file:

- **gradlew:** launch script for Linux/macOS and Unix-compatible environments.
- **gradlew.bat:** launch script for Windows.
- **gradle-wrapper.jar:** Java component that performs downloading and launching of the Gradle distribution.
- **gradle-wrapper.properties:** distribution configuration, download location, and Wrapper settings.

The wrapper scripts, JAR, and properties must be committed to the repository. Each developer should not be required to generate the Wrapper on their own machine.

### 3.2. Configuring the Gradle Version

Example `gradle/wrapper/gradle-wrapper.properties`:

~~~properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https://services.gradle.org/distributions/gradle-8.10.2-bin.zip
networkTimeout=10000
validateDistributionUrl=true
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
~~~

The most important property is **distributionUrl**. It specifies the Gradle distribution that the Wrapper downloads and uses. The `-bin` suffix usually contains what is needed to run Gradle; `-all` also includes sources and documentation useful for development or reference.

When a user runs the Wrapper for the first time, it checks for the distribution in the user cache. If absent, it downloads the distribution from the configured URL, extracts it, and launches it. Subsequent runs can reuse the downloaded copy.

### 3.3. Running Builds with the Wrapper

Linux/macOS:

~~~bash
./gradlew build
./gradlew test
./gradlew --version
~~~

Windows:

~~~bat
gradlew.bat build
gradlew.bat test
gradlew.bat --version
~~~

In project documentation, CI scripts, and developer guides, use the project's Wrapper. Invoking `gradle build` can use a globally installed Gradle and bypass the version pinned by the project.

### 3.4. Creating or Upgrading the Gradle Wrapper

When Gradle needs updating, a build maintainer can use an existing Gradle installation to generate the Wrapper or use the current Wrapper to update the distribution:

~~~bash
gradle wrapper --gradle-version 8.10.2 --distribution-type bin
~~~

If the project already has a Wrapper, you can run:

~~~bash
./gradlew wrapper --gradle-version 8.10.2 --distribution-type bin
~~~

Afterward, review the modified files in `gradle/wrapper/` and the wrapper scripts. Do not simply edit a URL manually and assume all Wrapper components are updated properly.

Upgrading the Wrapper is a build infrastructure change. Before merging, run builds and tests with the new version, confirm plugin compatibility, and check the JVM requirements of that Gradle version.

### 3.5. Verifying Distribution Integrity

The Gradle Wrapper supports the `distributionSha256Sum` property in `gradle-wrapper.properties`:

~~~properties
distributionUrl=https://services.gradle.org/distributions/gradle-8.10.2-bin.zip
distributionSha256Sum=<verified-distribution-sha256>
~~~

The checksum value must be obtained from a trusted release source and verified before committing. The Wrapper can verify that the downloaded distribution matches the configured checksum. Never enter a guessed value or one from an untrusted source.

In CI, you can add wrapper JAR validation using a tool or action suited to the CI platform. This helps detect unintended modifications to the wrapper JAR. Inspect validation results and update the wrapper through a controlled process.

### 3.6. Execution Permissions and Line Endings

On Linux/macOS, the `gradlew` file needs executable permission. If after cloning the script reports `Permission denied`, check the executable bit in Git:

~~~bash
git ls-files --stage gradlew
~~~

The mode typically needs to be `100755`. To fix permissions:

~~~bash
chmod +x gradlew
git add gradlew
~~~

On Windows, use `gradlew.bat`. If Unix scripts fail with shell errors due to line endings or edited files, check `.gitattributes` and checkout settings.

## 4. Maven Wrapper

### 4.1. Maven Wrapper Files

A Maven project may contain:

~~~text
order-service/
├── mvnw
├── mvnw.cmd
└── .mvn/
    └── wrapper/
        ├── maven-wrapper.jar
        └── maven-wrapper.properties
~~~

Depending on the generated Wrapper type, certain files or bootstrap implementations may differ. The core components are the launch scripts and configuration specifying the Maven distribution.

### 4.2. Configuring the Maven Distribution

Example `.mvn/wrapper/maven-wrapper.properties`:

~~~properties
wrapperVersion=3.3.2
distributionType=only-script
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
~~~

**distributionUrl** specifies the Maven version the Wrapper downloads and runs. **wrapperVersion** refers to the Maven Wrapper implementation version; it differs from the Maven distribution version. **distributionType** specifies the Wrapper type generated as supported by the Wrapper version.

Do not confuse the Maven Wrapper version with the Maven version. A project can use Wrapper implementation version 3.x to download Maven distribution 3.9.x.

### 4.3. Running with the Maven Wrapper

Linux/macOS:

~~~bash
./mvnw --version
./mvnw test
./mvnw verify
~~~

Windows:

~~~bat
mvnw.cmd --version
mvnw.cmd test
mvnw.cmd verify
~~~

CI and developer guides should use `./mvnw` or `mvnw.cmd` instead of invoking global `mvn`. The Wrapper ensures a consistent Maven distribution per repository configuration.

### 4.4. Creating or Upgrading the Maven Wrapper

The Maven Wrapper can be generated using Maven's wrapper plugin. For example, with Maven installed locally:

~~~bash
mvn wrapper:wrapper -Dmaven=3.9.9
~~~

After generating, review `mvnw`, `mvnw.cmd`, and `.mvn/wrapper/`. Exact syntax and options depend on the Maven Wrapper Plugin version; use the plugin version specified in the project's workflow.

When updating the Maven distribution, modify the Wrapper configuration via the plugin or follow official instructions for the version in use, then run `./mvnw --version` to confirm the exact Maven distribution.

### 4.5. Verifying the Maven Distribution

The Maven Wrapper supports configuring a distribution checksum in supported Wrapper versions, such as the `distributionSha256Sum` property in `maven-wrapper.properties`:

~~~properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
distributionSha256Sum=<verified-maven-distribution-sha256>
~~~

Check the documentation of the Maven Wrapper version used by the project to confirm supported properties and behavior. Obtain the checksum from a trusted release source, record the exact value, and review the change. Do not use example placeholders as actual values.

## 5. Wrappers Pin the Build Tool, Not Java

A common misconception is thinking that committing `gradlew` or `mvnw` guarantees identical builds across all machines. A Wrapper only pins the Gradle/Maven distribution. Builds still depend on the JVM launching the build tool and the compiler/toolchain.

Example:

~~~text
Developer laptop                  CI runner
----------------                  ---------
Gradle Wrapper 8.10.2             Gradle Wrapper 8.10.2
Gradle JVM: JDK 21                Gradle JVM: JDK 17
Compile toolchain: JDK 21         Compile toolchain: JDK 21
~~~

Both environments use the same Gradle distribution and compiler JDK, yet their daemon JVMs differ. The build only works if Gradle 8.10.2 supports both JVMs and plugins are compatible. If an environment uses a JDK unsupported by Gradle to run its daemon, the build may fail before compilation starts.

A consistent setup must define:

1. The Wrapper version.
2. Minimum/supported JVM to run the build tool.
3. JDK/toolchain used for compilation and testing.
4. Java release the artifact must remain compatible with.
5. JDK/runtime used in steps running the application or integration tests.

## 6. Java Toolchains in Gradle

### 6.1. Selecting the JDK for Compilation and Testing

With the Gradle Java plugin, toolchains can be declared in `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
~~~

Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

Gradle uses the matching toolchain for toolchain-aware Java tasks, such as compile, test, and javadoc. This lets the project require JDK 21 for Java work even though the Gradle daemon might run on a different Gradle-compatible JDK.

### 6.2. Toolchains Do Not Automatically Download JDKs

Gradle can detect JDKs already installed on the machine. Auto-downloading/provisioning JDKs requires configuring a resolver or provisioning mechanism compatible with the Gradle version and project policy.

In CI, a simple and controllable approach is installing required JDKs before invoking the Wrapper, then letting Gradle toolchain select that JDK. If using auto-provisioning, configure download sources and checksum/trust policies explicitly.

### 6.3. Separating Toolchain from Target Java Release

The toolchain selects the JDK/compiler used. `options.release` determines the Java release whose bytecode and Java SE APIs must be compatible.

Example compiling with JDK 21 while producing an artifact supporting Java 17:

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

This only restricts Java SE APIs and bytecode to Java 17. External dependencies, annotation processors, and runtime libraries must still support Java 17. Run tests on the target runtime if that environment is committed as supported.

### 6.4. Gradle JVM and Toolchain JDK Are Two Distinct Settings

The Gradle daemon JVM is the JVM running Gradle. The Java toolchain is the JDK selected for Java tasks. They can differ:

~~~text
Gradle Wrapper
      |
      v
Gradle daemon (JDK 17)
      |
      +---- JavaCompile toolchain (JDK 21)
      |
      +---- Test task JavaLauncher (JDK 21)
~~~

If the Gradle daemon fails to start due to an incompatible JDK, the toolchain cannot fix that error because toolchains are selected only after Gradle is running. Choose a supported JVM for Gradle first, then choose the toolchain for Java tasks.

### 6.5. Inspecting Detected Toolchains

With the Java plugin, you can run:

~~~bash
./gradlew javaToolchains
~~~

This task lists the Java toolchains detected by Gradle. If the desired toolchain does not appear, check JDK installation paths, `JAVA_HOME`, Gradle toolchain resolver configuration, and CI runner permissions.

## 7. Maven Toolchains

### 7.1. Maven JVM and Compiler JDK

The Maven Wrapper pins the Maven distribution, yet the Maven process still needs a JDK to run. By default, the Maven Compiler Plugin typically uses the compiler from the JDK running Maven. To use a different JDK, configure Maven Toolchains and toolchain-aware plugins.

For example, the Maven process runs on JDK 21, while the project wants a JDK 17 compiler. Maven Toolchains can select JDK 17 for the compiler plugin while Maven continues running on JDK 21.

### 7.2. Declaring JDKs in toolchains.xml

Toolchain installations are typically declared in the user file `~/.m2/toolchains.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>17</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/temurin-17</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
~~~

The path `/opt/jdks/temurin-17` is only an example. On developer machines, paths may differ; on Windows, it may reside in the corresponding JDK install directory. Never commit a personal machine's absolute path into a shared POM.

### 7.3. Selecting a Toolchain in POM

Example Maven Toolchains Plugin configuration:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-toolchains-plugin</artifactId>
            <version>3.2.0</version>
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
                        <version>17</version>
                    </jdk>
                </toolchains>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

The plugin looks for a matching toolchain in local configuration and sets it as the selected toolchain for supporting plugins. Ensure the JDK is declared, version/vendor match, and plugins like compiler/test runner actually honor the toolchain.

### 7.4. Configuring Java Release for the Compiler

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

The toolchain selects the compiler JDK; `release` specifies the target Java API/bytecode. If the compiler JDK does not support the specified release, compilation will fail. External dependencies must also be compatible with that release.

### 7.5. Limitations of Maven Toolchains

Not every Maven plugin automatically uses the toolchain. Plugins must support Maven Toolchains or be configured to use the appropriate JDK/executable. The Maven process still runs under the JVM selected by the environment/CI. Therefore, check every key plugin and test runtime if the project requires multiple different JDKs.

## 8. Building a Unified Java Policy for the Team

A project should explicitly document three Java levels:

| Level | Question | Policy Example |
|---|---|---|
| Build JVM | Which JDK is eligible to run Gradle/Maven and plugins? | JDK 17 or JDK 21 per selected Gradle/Maven version |
| Compiler toolchain | Which JDK is used for compile/test tasks? | JDK 21 |
| Runtime target | What is the lowest runtime supported by the app/library? | Java 17 |

If the build and runtime target are both Java 21, configuration can be simpler. Still, clarify which JDK the build tool can run on and which launcher tests use.

### 8.1. Documenting Policy in README or Contributing Guides

Developer documentation should state:

- Required JDK to run the build tool.
- JDK/toolchain used for compilation and testing.
- Java release supported by the artifact.
- Wrapper commands on Windows and Unix.
- How to check versions.
- How to update the Wrapper/toolchain.
- Any required environment variables or IDE settings.

Example:

~~~text
Build tool: Gradle Wrapper (version pinned in gradle-wrapper.properties)
Build JVM: JDK 17 or newer, subject to the selected Gradle version
Java toolchain: JDK 21
Java release target: 17

Linux/macOS: ./gradlew build
Windows:     gradlew.bat build
~~~

This is an illustrative template. Projects must state their real versions and compatibility requirements, avoiding vague terms like "newer" where plugins or runtimes need explicit bounds.

### 8.2. IDEs Must Use the Proper Wrapper and JDK

IDEs may have separate Project SDK and Gradle JVM/Maven importer JDK settings. When building via an IDE:

- Select the Project SDK matching development requirements.
- Configure the IDE to use the project's Gradle Wrapper rather than a global Gradle.
- Choose a Gradle JVM compatible with the Gradle version.
- For Maven, enable using the Maven Wrapper if supported by the IDE and select an appropriate importer/runner JDK.
- Re-sync the project after changing the Wrapper, toolchain, or dependencies.
- If the IDE runs its own compiler, verify that language level and annotation processing match the build tool.

If terminal builds succeed while the IDE reports errors, compare SDK settings and build delegation before altering POMs/build scripts.

## 9. Configuring CI to Use Wrappers and Toolchains

CI should execute steps in a predictable order:

1. Check out the exact commit.
2. Install the JDK used to run the build tool.
3. Install or provision the JDK/toolchain required by the project.
4. Verify wrapper files and execution permissions.
5. Run the wrapper to confirm the build tool version.
6. Run build/tests using the exact documented commands.
7. Save test reports and artifacts.

### 9.1. Generic Gradle Pipeline Example

~~~yaml
steps:
  - name: Checkout source
    run: checkout-current-commit

  - name: Set up build JDK
    run: install-jdk 17

  - name: Set up Java toolchain
    run: install-jdk 21

  - name: Show build environment
    run: |
      java -version
      ./gradlew --version
      ./gradlew javaToolchains

  - name: Verify
    run: ./gradlew build

  - name: Publish test reports
    run: upload-test-reports
~~~

This is pseudoconfiguration showing step order and intent, not a YAML file runnable directly on a specific CI provider. Commands like `checkout-current-commit`, `install-jdk`, and `upload-test-reports` must be replaced with the corresponding actions/tasks of the CI system.

If the build JVM and compiler toolchain share the same JDK, installing one appropriate JDK suffices. If they differ, install both and confirm Gradle toolchain actually picks the intended JDK.

### 9.2. Generic Maven Pipeline Example

~~~yaml
steps:
  - name: Checkout source
    run: checkout-current-commit

  - name: Set up Maven build JVM
    run: install-jdk 21

  - name: Set up compiler toolchain JDK
    run: install-jdk 17

  - name: Configure Maven toolchain
    run: create-user-toolchains-xml

  - name: Show environment
    run: |
      java -version
      ./mvnw --version

  - name: Verify
    run: ./mvnw -B -ntp verify

  - name: Publish reports
    run: upload-test-reports
~~~

This is also pseudoconfiguration. The step generating `toolchains.xml` must write the exact JDK path on the runner and never commit personal machine paths into the repository.

### 9.3. Running the Correct Wrapper in CI

Do not install Gradle/Maven globally and invoke them directly:

~~~bash
gradle build
mvn verify
~~~

Instead, use:

~~~bash
./gradlew build
./mvnw -B -ntp verify
~~~

For Windows runners, use `gradlew.bat` and `mvnw.cmd`. This guarantees CI gets the build tool version from the repository just like a developer's machine.

### 9.4. Do Not Disable Tests to Make Pipelines Green

Do not use `-x test`, `-DskipTests`, or `-Dmaven.test.skip=true` as a default workaround for CI failures. Those flags can make a pipeline report success while tests were never executed or compiled. Address the cause of test failures and skip tests only in explicitly designed jobs that have alternative verification policies.

## 10. Caching in CI While Preserving Consistency

Wrappers and toolchains solve versioning, while caches reduce time spent downloading distributions, dependencies, and build outputs. Caches should not alter build requirements.

### 10.1. Gradle Caching

Gradle has distinct cache areas:

- Gradle distributions downloaded by the Wrapper.
- Dependency cache in Gradle User Home.
- Build cache for cacheable task outputs.
- Configuration cache for build configuration results.

CI can cache Gradle User Home or use the platform's built-in cache mechanism. Cache keys should reflect influencing factors such as OS, Wrapper, JDK, or dependency lock/configuration per project policy.

Do not arbitrarily cache build output directories without understanding input/output relationships and how incremental tasks work. The Gradle build cache is designed to reuse task outputs by cache key, which differs from blindly copying an old `build` directory across runners.

### 10.2. Maven Caching

Maven typically stores downloaded dependencies and plugins in the local repository, defaulting to `~/.m2/repository`. CI can cache this local repository to reduce re-downloading artifacts.

Cache keys can be based on OS, JDK, POMs, and dependency/plugin management files. When dependencies change, caches still need validation against metadata/repositories; do not treat an artifact's presence in cache as proof that its version or contents are always correct.

### 10.3. Caching Does Not Replace Wrappers/Toolchains

A runner may restore a dependency cache from a previous job yet still must use the proper Wrapper and JDK. Caching is strictly a performance optimization. On a cache miss, the build must still run properly from declared configuration and repositories.

When suspecting a cache causes wrong results, try building in a clean environment or intentionally disabling the cache to diagnose, recording conditions and comparing outputs. Do not wipe an organization's shared cache without reason and proper permissions.

## 11. Local and CI Verification Matrix

A simple checklist helps catch discrepancies:

| Component | Local Machine | CI | Must Match? |
|---|---|---|---|
| Wrapper distribution | Read from repository | Read from same repository | Yes |
| Build JVM | JDK meeting build tool requirement | JDK meeting same requirement | Must be compatible; vendor/patch may differ if policy allows |
| Compiler toolchain | Per build configuration | Per same build configuration | Should match version/vendor for high stability |
| Java release target | Per build file/POM | Per same build file/POM | Yes |
| Plugin version | Per build file/POM | Per same build file/POM | Yes |
| Dependency graph | Per constraints/locks | Per same constraints/locks | Yes |
| OS/architecture | Per dev machine | Per runner | Can differ, but must be tested if native dependencies exist |
| Environment variables | Local values | CI values | Need same semantics, not necessarily identical values |
| Secrets | Retrieved via secure local mechanism | Retrieved from CI secret store | Never commit or print to logs |

Not every machine needs the same OS or identical JDK patch level in every project. However, every difference that can affect compilation, tests, or artifacts must be understood and documented. If the goal is byte-for-byte reproducibility, tighter environmental control is needed compared to targeting build/test compatibility.

## 12. Upgrading Wrappers and Toolchains by Process

Upgrading Gradle/Maven or the JDK can impact plugins, dependencies, compilers, test engines, and bytecode. Avoid changing multiple versions simultaneously, which makes it hard to identify which change broke things.

Recommended process:

1. Select target versions based on plugin/framework requirements and JDK support.
2. Check whether that Gradle/Maven version runs on the intended build JVM.
3. Update Wrapper files via the standard procedure.
4. Update toolchain and release target if changed.
5. Run `--version` and verify the actual JDK.
6. Run compile, test, and verify on a personal machine.
7. Run the exact same commands on CI.
8. Review warnings/deprecations, plugin compatibility, and dependency graph.
9. Save Wrapper/toolchain changes in a clearly described commit or pull request.

If possible, separate build tool upgrades from Java release upgrades. That scopes the change and reduces potential root causes of errors.

## 13. Diagnosing Common Errors

| Message/Symptom | Possible Cause | How to Check |
|---|---|---|
| `JAVA_HOME is set to an invalid directory` | `JAVA_HOME` points wrongly or directory is not a valid JDK | Print `JAVA_HOME`, inspect `bin/java` and `bin/javac` |
| Gradle fails to start on current JDK | Gradle Wrapper version does not support the JVM running Gradle | `./gradlew --version`, compare against Gradle's JVM requirements |
| `invalid source release` | Compiler JDK is older than requested Java release | Check toolchain and compiler release |
| Matching toolchain not found | JDK not installed or Gradle fails to detect it | `./gradlew javaToolchains`, check installation paths/resolver |
| Maven runs a different JDK than desired compiler | Maven toolchain not configured or not found | `./mvnw --version`, `toolchains.xml`, toolchain-aware plugins |
| Local builds work, CI compiler fails | CI installed wrong JDK or toolchain not provisioned | Print versions, inspect setup step and toolchain config |
| IDE builds work, terminal fails | IDE uses different JDK/build tool | Compare Project SDK, Gradle JVM/Maven importer, and Wrapper |
| CI uses different Gradle/Maven than project | Pipeline invokes global executable | Replace with `./gradlew` or `./mvnw` |
| Wrapper cannot download distribution | URL, proxy, TLS, checksum, or network | Check `distributionUrl`, network, and source checksum |
| `Permission denied` on `gradlew`/`mvnw` | Missing executable bit on Unix | Check Git mode and `chmod +x` |
| Maven compiler still uses unintended JDK | Plugin ignores toolchain or forks separate executable | Inspect plugin config and toolchain support |
| Cache restores yet build re-downloads | Cache key mismatch or cache lacks needed artifacts | Check cache key, cache logs, and dependency resolution |

### 13.1. Troubleshooting Local vs. CI Differences

When a local build succeeds but CI fails:

1. Confirm CI checked out the exact commit.
2. Check whether CI called the Wrapper or a global build tool.
3. Print build tool version with `./gradlew --version` or `./mvnw --version`.
4. Print Java version and verify the selected JDK/toolchain.
5. Compare compiler release, plugin versions, and dependency graph.
6. Check profiles, project properties, environment variables, and working directory.
7. Check network, repositories, credentials, and caches.
8. Re-run the exact command in an environment equivalent to CI.

Do not immediately change Java versions or wipe caches. Gather evidence first to determine whether the difference lies in the Wrapper, JVM, toolchain, or dependencies.

## 14. Complete Example: Gradle Wrapper and Java Toolchain

Assume a project requires Gradle 8.10.2, uses JDK 21 to compile/test, and supports a Java 17 runtime.

### 14.1. Wrapper

`gradle/wrapper/gradle-wrapper.properties`:

~~~properties
distributionUrl=https://services.gradle.org/distributions/gradle-8.10.2-bin.zip
distributionSha256Sum=<verified-checksum>
~~~

The files `gradlew`, `gradlew.bat`, and `gradle-wrapper.jar` are committed to the repository.

### 14.2. Build Configuration

`build.gradle.kts`:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
    options.encoding = "UTF-8"
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
~~~

### 14.3. Local Machine

A developer's machine needs a compatible JDK to run Gradle 8.10.2 and JDK 21 for the compile/test toolchain. If JDK 21 is installed yet undetected by Gradle, configure installation paths or a toolchain resolver per project policy.

Run:

~~~bash
./gradlew --version
./gradlew javaToolchains
./gradlew build
~~~

### 14.4. CI

The runner installs an appropriate JDK to run Gradle and JDK 21 for the toolchain. Then invoke:

~~~bash
./gradlew --version
./gradlew javaToolchains
./gradlew build
~~~

CI does not need to install Gradle 8.10.2 globally because the Wrapper downloads the exact distribution. If the build JVM is also JDK 21, a single JDK installation may suffice.

Even when builds succeed in both environments, still verify tests and the Java 17 runtime target using an appropriate runtime environment. A JDK 21 toolchain does not itself prove the application runs on Java 17.

## 15. Complete Example: Maven Wrapper and Maven Toolchains

Assume a project requires Maven 3.9.9, runs the Maven process on JDK 21, uses JDK 17 for the compiler, and supports Java 17 for artifacts.

### 15.1. Maven Wrapper

`.mvn/wrapper/maven-wrapper.properties`:

~~~properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
distributionSha256Sum=<verified-checksum>
~~~

The scripts and Wrapper files must be committed. Verify that the checksum property is supported by the Wrapper version in use.

### 15.2. Compiler Release

`pom.xml`:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

### 15.3. Toolchain Installation

On each machine, configure `~/.m2/toolchains.xml` to point to the installed JDK 17. CI generates an equivalent file from the JDK path on the runner. The POM only requests version/vendor and does not depend on any specific machine's absolute path.

### 15.4. Running and Verifying

~~~bash
java -version
./mvnw --version
./mvnw -B -ntp verify
~~~

`./mvnw --version` confirms the Maven process is running on the intended JDK. Toolchain configuration and compiler logs should be inspected to verify that Maven Compiler Plugin actually uses JDK 17. Then run tests on the target runtime if Java 17 execution compatibility must be ensured.

## 16. Security and Reliability of Wrappers

Wrappers are executable code run during build bootstrap. Therefore, changes to wrapper files must be reviewed just like changes to build scripts or dependencies.

Principles:

- Commit the project's wrapper scripts, JAR, and properties.
- Review changes to `distributionUrl`, the Wrapper JAR, and scripts.
- Use HTTPS and trusted distribution sources.
- Configure checksums when supported by the Wrapper version and official checksums exist.
- Validate the wrapper JAR in CI if the organization has such a process.
- Do not run a Wrapper from an untrusted pull request with high-privilege secrets.
- Restrict CI token permissions and separate untrusted build jobs from release jobs.
- Never print credentials or secrets in build logs.

Verifying the distribution checksum confirms the downloaded file matches the reference value. It does not replace reviewing the source of the Wrapper JAR or protect the entire pipeline if the checksum source is compromised. The repository, distribution sources, and CI permissions must all be protected.

## 17. Common Mistakes

- **Invoking global `gradle`/`mvn` in CI.** Builds may use a different version than the repository; use the project's Wrapper.
- **Assuming the Wrapper pins the JDK.** Wrappers only pin the build tool distribution; build JVM and compiler toolchain must be configured separately.
- **Assuming toolchain selects the JVM running Gradle.** Toolchains serve Java tasks; the Gradle daemon needs its own compatible JVM.
- **Only checking `java -version`.** The IDE, daemon, compiler, and test workers can use different JDKs.
- **Setting source/target without checking target APIs.** Use `--release` or appropriate release settings when Java SE compatibility is required.
- **Committing absolute JDK paths from personal machines.** Use shared toolchain metadata and configure local/CI installations separately.
- **Assuming Gradle auto-downloads every JDK.** Pre-install them or configure resolvers/provisioning.
- **Assuming every Maven plugin automatically honors toolchains.** Check plugin support and the actual executable used.
- **Only updating `distributionUrl`.** Review all Wrapper files and check versions after updating.
- **Disabling tests to fix CI errors.** That masks problems and lowers verification confidence.
- **Treating caches as mandatory for build success.** Builds must run properly on cache misses.
- **Using placeholder checksums in configuration.** Only commit verified checksums from trusted sources.

## 18. Practice Exercise

A Gradle project builds on a personal machine, yet CI fails with `Unsupported class file major version`. The personal machine uses `./gradlew` and JDK 21; CI installs Gradle globally, calls `gradle build`, and uses JDK 17. The build file specifies Java toolchain 21.

Determine:

1. Which repository mechanism is CI bypassing?
2. How does the Wrapper solve the Gradle versioning problem?
3. Why might installing JDK 21 for the toolchain still be insufficient if the Gradle daemon runs on an incompatible JDK?
4. What should `./gradlew --version` and `./gradlew javaToolchains` be inspected to confirm?
5. If you want to build with JDK 21 while supporting a Java 17 runtime, how do you configure `options.release`?
6. Which two layers do Maven Wrapper and Maven Toolchains solve?
7. Why should absolute JDK paths not be committed in `toolchains.xml` or POMs?
8. Which JDKs does CI need to install if the Maven process runs on JDK 21 while the compiler toolchain uses JDK 17?
9. Which Gradle Wrapper/Maven Wrapper files need to be committed?
10. Which components do distribution checksums and wrapper validation protect?
11. Why do caches not replace Wrappers and toolchains?
12. If the IDE still uses a different JDK than the terminal, which settings should be checked?

You can practice with a small Gradle project: commit the Wrapper, configure a toolchain, print `--version` and `javaToolchains`, then run the exact same commands from terminal and CI. With Maven, generate the Wrapper, configure compiler release and Maven Toolchains, and confirm the Maven JVM differs from the compiler JDK as intended.

## 19. Standardization Workflow for Development Teams

A simple workflow applicable to any project:

1. Create and commit the Gradle Wrapper or Maven Wrapper.
2. Select a build tool version compatible with plugins/frameworks and supported JDKs.
3. Determine the JDK running the build tool.
4. Configure toolchain/compiler JDK and Java release target.
5. Document JDK installation instructions, Wrapper commands, and IDE configuration.
6. Configure CI to install the right JDKs, then invoke the Wrapper.
7. Print build tool version and Java version in CI logs.
8. Check dependency/plugin versions and cache policies.
9. Run identical tasks/phases on local machines and CI.
10. Upgrade Wrappers/JDKs through reviewed and tested changes.

## 20. Long-Term Maintenance Principles

- Use the committed Wrapper as the primary entry point for local builds and CI.
- Pin the build tool distribution and verify distribution integrity when possible.
- Distinguish the JVM running Gradle/Maven from the compiler/toolchain JDK.
- Configure Java toolchains or Maven Toolchains to select compilers intentionally.
- Set an explicit release target and verify dependencies support that target.
- Align IDEs with the project's Wrapper and JDK policy.
- Install required JDKs in CI before running builds.
- Never commit machine-specific JDK paths or secrets into the repository.
- Use caches as performance optimizations, not prerequisites for correct builds.
- Inspect versions, toolchains, and dependency graphs whenever local and CI outcomes diverge.
- Upgrade build tools and JDKs through a process with review, testing, and documentation.

Consistent builds begin with everyone using the same Wrapper and the same Java policy. The Wrapper pins the Gradle/Maven distribution; the toolchain selects the JDK for the compiler and Java tasks; the release target defines the Java level the artifact must support. When these three elements are explicitly documented and CI executes the repository's exact scripts, differences between local machines and CI become far easier to detect, explain, and control.
