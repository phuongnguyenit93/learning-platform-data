# Managing Multiple JDKs on Developer Machines and in CI

A developer machine may need multiple JDKs at the same time: the current project uses Java 21, another service still maintains Java 17, and a pipeline needs to verify compatibility with a newer JDK. If you only change `JAVA_HOME` manually, the shell, IDE, Gradle, Maven, and CI configurations can easily drift out of sync.

Java 21 remains a widely used LTS release. The goal of this guide is to select the right JDK for each project, keep all team members and CI machines following the same rules, and identify accurately which JDK is running the build, compilation, and tests.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between the JDKs installed on a machine, the shell's default JDK, and the JDK selected by the build tool for a project.
- Install, switch, and pin JDK versions using an appropriate version manager.
- Declare a Java toolchain in Gradle or Maven so builds do not depend on the machine's default JDK.
- Configure CI to install the right JDK, configure appropriate caching, and test across multiple versions when needed.
- Diagnose errors caused by mismatches among `JAVA_HOME`, `PATH`, the IDE, the Gradle daemon, or Maven toolchains.

## 1. Why Manage Multiple JDKs?

An organization often maintains multiple applications with different lifecycles. A new project may use Java 21, an operational application may still require another Java line, and a library team may need to verify that source code is compatible with a newer JDK. Installing a single JDK and swapping it every time you switch projects creates several risks:

- A build may succeed on one team member's machine but fail on another's because they are using a different JDK.
- The IDE may use one JDK while the terminal uses another.
- Maven or Gradle may run on one JVM while invoking the compiler or test launcher from a different JDK.
- CI may accidentally pick up the latest version instead of the version the project was tested against.
- Security patch upgrades may alter build outcomes if the JDK version is not managed explicitly.

Managing multiple JDKs allows each project to declare its own requirements. Developers can switch projects without uninstalling the previous project's JDK; build tools and CI will select the right toolset according to the agreed-upon configuration.

## 2. Distinguishing Java Configuration Layers

Before installing or switching versions, distinguish these four layers:

| Layer | Role | Examples |
|---|---|---|
| Distribution and installed JDKs | Provide the compiler, runtime, and development tools | Eclipse Temurin 21, Amazon Corretto 21, Azul Zulu 21 |
| Process default JDK | Determines which `java`, `javac`, and Java tools are invoked from the shell | `JAVA_HOME` and directory order in `PATH` |
| Project toolchain | Selects the JDK for compile, test, javadoc, or corresponding build tasks | Gradle Java toolchain, Maven Toolchains |
| Build tool runtime JVM | Runs Gradle or Maven itself and their daemons | Gradle JVM in the IDE, JVM shown by `mvn -v` |

These layers are related, but they do not replace one another. Changing `JAVA_HOME` usually changes the JVM used to launch Maven or Gradle, yet the project's toolchain configuration can still pick a different JDK for the compiler and tests. Similarly, setting `--release 21` only constrains the target language, bytecode, and Java APIs; it does not install or select JDK 21.

```mermaid
flowchart TD
    A[Machine with multiple installed JDKs] --> B[Version manager or JAVA_HOME and PATH]
    B --> C[JVM launching Gradle or Maven]
    A --> D[Toolchain declared in the project]
    D --> E[JDK used to compile, test, and generate documentation]
    E --> F[Artifacts and test results]
    C --> D
```

A full JDK includes both `java` and `javac`. A runtime-only environment can run an application but cannot fulfill compilation needs. Developer machines and build machines should install a JDK that matches the project's requirements.

## 3. Installing and Switching JDKs

### 3.1. Choosing a Distribution

Many vendors publish OpenJDK builds, such as Eclipse Temurin, Amazon Corretto, Azul Zulu, Microsoft Build of OpenJDK, and Oracle JDK. When choosing, consider:

- The vendor's security update policy and support timeline.
- The operating system, CPU architecture, and required package type.
- The organization's licensing terms and support requirements.
- Whether the project requires a specific vendor for build reproducibility.

For a Java 21 project, explicitly select the JDK 21 line and standardize on a vendor across the team if that matters for your deployment environment. Avoid floating aliases like `latest` in release build pipelines because the same configuration could select a different major version later.

### 3.2. Using mise for Per-Project Version Management

`mise` has a Java backend that can install JDKs from multiple vendors and set `JAVA_HOME` per project configuration. In the project directory, run:

```bash
mise use java@temurin-21
mise exec -- java -version
mise exec -- javac -version
```

The `mise use` command records the selection in `mise.toml`. Explicitly specifying `temurin-21` keeps all team machines aligned on the same vendor and major version rather than relying on each machine's default vendor. If you also need to lock a specific patch update, generate or update the lockfile and install from it:

```bash
mise lock
mise install --locked
```

A lockfile ensures that machines use the exact same resolved JDK build. When you want to apply a patch update, the team updates the lockfile intentionally, tests it, and commits the change to the repository. You can view available Temurin versions with `mise ls-remote java temurin-21`.

### 3.3. Using SDKMAN on Unix-Like Environments

SDKMAN fits Linux, macOS, and WSL environments running Bash or Zsh. List installable Java versions:

```bash
sdk list java
```

Pick a version identifier shown in the list to install and switch to it in the current shell:

```bash
sdk install java <version-id>
sdk use java <version-id>
sdk current java
```

To set a default version for new shells, use `sdk default java <version-id>`. So that anyone working on a repository can restore the right JDK, create a `.sdkmanrc` file with `sdk env init`, verify the `java=...` line in the file, and run:

```bash
sdk env
sdk env install
```

`sdk env` switches the current shell to the versions declared in `.sdkmanrc`; `sdk env install` installs any missing versions. Team members should use the same version identifier committed in the repository.

### 3.4. Installing on Windows

On Windows, you can install multiple JDKs using vendor installers or an organization-approved package manager. Keep each installation in its own directory, such as `C:\Java\temurin-21` and `C:\Java\corretto-21`. Then choose the terminal's default JDK using `JAVA_HOME` and `PATH`, or let the build tool pick it via a toolchain.

Do not hardcode personal machine absolute paths into `build.gradle`, `pom.xml`, or committed configuration files. Installation paths can differ across team members' machines; toolchains should select by version and vendor, while machine-specific paths belong in local or CI environment configuration.

## 4. Setting `JAVA_HOME` and `PATH`

`JAVA_HOME` should point to the JDK root directory, not the `bin` directory. Place the JDK's `bin` directory at the front of `PATH` so `java` and `javac` invoke the intended installation.

On Linux or macOS, you can set them temporarily in the current shell:

```bash
export JAVA_HOME=/opt/jdks/temurin-21
export PATH="$JAVA_HOME/bin:$PATH"
```

In PowerShell, you can set them temporarily in the current terminal session:

```powershell
$env:JAVA_HOME = 'C:\Java\temurin-21'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
```

For persistent configuration on Windows, update user or system environment variables through Windows Settings or your organization's management tools. On Linux/macOS, configure them in the appropriate shell startup file if you are not using a version manager.

Verify both the compiler and runtime as well as the actual executable locations:

```bash
java -version
javac -version
echo "$JAVA_HOME"
command -v java
command -v javac
```

In PowerShell:

```powershell
java -version
javac -version
$env:JAVA_HOME
Get-Command java | Select-Object -ExpandProperty Source
where.exe java
```

If `java` and `javac` come from two different JDK directories, the `PATH` order is inconsistent. Fix `JAVA_HOME` and `PATH`, open a new terminal, and check again. Running only `java -version` is not sufficient to confirm that the compiler uses the same JDK.

## 5. Selecting the JDK with Gradle Java Toolchains

Gradle Java Toolchains let you declare the JDK required by the project independently of the default JDK used to launch Gradle. For a Java 21 project, configure `build.gradle` as follows:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
}
```

`languageVersion` tells Gradle to locate JDK 21 for the corresponding Java tasks. `options.release` instructs the compiler to conform to Java 21 APIs and output format. When a project compiles using a newer JDK while still producing Java 21-compatible artifacts, `--release` prevents accidentally calling APIs introduced only in newer Java releases.

You can declare a vendor when the project needs distribution consistency:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
```

Set a vendor only when the project truly requires that constraint. Otherwise, Gradle can pick any matching discovered JDK 21.

### 5.1. Inspecting Toolchains Found by Gradle

Run the built-in task to see which JDKs Gradle detects and their detection sources:

```bash
./gradlew -q javaToolchains
./gradlew -version
```

`javaToolchains` lists the toolchains available to the project. `-version` shows the JVM running Gradle. These two can differ: the Gradle daemon may run on one JDK while compilation and tests use JDK 21 selected via the toolchain.

In the IDE, check both the Gradle JVM and the Project SDK separately. For example, IntelliJ IDEA has a Gradle JVM setting in its Gradle configuration; Eclipse has a Gradle JDK setting. Selecting the Project SDK does not automatically guarantee that the Gradle daemon and all build tasks use the same JDK.

### 5.2. Automatically Downloading Missing JDKs

Gradle can automatically download a matching JDK if the project has configured a toolchain download repository. A common option is the Foojay Toolchains Resolver. Declare the plugin in `settings.gradle`:

```groovy
plugins {
    id 'org.gradle.toolchains.foojay-resolver-convention' version '1.0.0'
}
```

With a resolver configured, Gradle can locate and download a JDK matching the toolchain requirement if the machine does not already have one installed. Without a repository resolver configured, declaring `languageVersion` alone does not mean Gradle will automatically download a JDK from the Internet. In enterprise environments, control download sources, allowed vendors, and JDK caching according to internal policy.

After changing toolchain configuration or JDK locations, if Gradle retains stale state, stop the daemon and re-run:

```bash
./gradlew --stop
./gradlew -q javaToolchains
```

### 5.3. When Should the Gradle Runtime JVM and Project JDK Be Separated?

The JVM running Gradle must satisfy the requirements of your Gradle version and plugins. The toolchain JDK satisfies the requirements of your project's source code and Java tasks. These two versions can be the same or different.

For example, a project might run Gradle on an organization-supported JDK for the build tool, while using JDK 21 to compile, test, and generate Javadoc. Configure the Gradle JVM in the IDE or use the Daemon JVM criteria mechanism when you need to standardize the JVM running Gradle across the whole team. Do not confuse this setting with `java.toolchain` in the build script.

## 6. Selecting the JDK with Maven Toolchains

Maven also separates two concepts: the JVM running Maven and the JDK used by toolchain-aware plugins. `mvn -v` shows the JVM running Maven; Maven Toolchains allow the compiler, Surefire, Failsafe, and compatible plugins to use the JDK required by the project.

### 6.1. Declaring Java 21 Compatibility Level

In `pom.xml`, declare `release` and explicitly manage the compiler plugin version:

```xml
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
```

`maven.compiler.release` configures `javac --release 21`: the compiler enforces the syntax, bytecode, and Java SE APIs the program is allowed to use. This property does not automatically select a different JDK 21 directory from the JVM running Maven.

### 6.2. Selecting a Different JDK from the Maven Runtime JVM

To instruct compatible plugins to use Temurin JDK 21, add the Maven Toolchains Plugin to `pom.xml`:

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
                <version>21</version>
                <vendor>temurin</vendor>
            </jdk>
        </toolchains>
    </configuration>
</plugin>
```

Next, declare the installed JDK path in `~/.m2/toolchains.xml` on the build machine:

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
            <jdkHome>/path/to/temurin-21</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

Replace `/path/to/temurin-21` with the actual JDK path on each machine. This file typically belongs to local user or CI configuration; do not commit a single developer's machine-specific path into the repository. The Maven Toolchains Plugin looks for an entry whose `version` and `vendor` properties match the POM requirements; if no matching entry exists, the build reports that no toolchain was found.

Since Maven Toolchains Plugin 3.2.0, the plugin also provides auto-discovery for JDKs in well-known locations. You can list discovered JDKs with:

```bash
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains
```

To use automatic JDK selection, see the `toolchains:select-jdk-toolchain` goal in the plugin documentation and configure suitable selection criteria. In environments with custom installation paths, `toolchains.xml` remains an explicit, easy-to-verify declaration.

### 6.3. Checking Which JDK Maven Is Using

```bash
mvn -v
mvn verify
```

`mvn -v` shows which Java Maven is running on and where `Java home` is located. When a build configures a toolchain, inspect the Maven Toolchains Plugin log output to confirm which JDK was chosen. If Maven starts on the right JDK but the compiler uses the wrong one, check `toolchains.xml`, the `version`/`vendor` criteria in the POM, and whether the plugin being used supports toolchains.

## 7. Configuring JDKs in CI

CI machines should install the JDK according to configuration committed alongside the project. The following example uses GitHub Actions to build a Gradle project with Temurin 21 and cache dependencies:

```yaml
name: Java 21 CI

on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7

      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '21'
          cache: gradle

      - name: Verify JDK
        run: |
          java --version
          javac --version

      - name: Build and test
        run: ./gradlew --no-daemon clean check
```

`actions/setup-java` installs the requested JDK, configures `JAVA_HOME` and `PATH`, and can cache Gradle or Maven dependencies. The project should use the Gradle Wrapper so the Gradle version is also controlled by the repository. The wrapper and the JDK are two separate settings: the wrapper pins the build tool, while `java.toolchain` determines the JDK for Java tasks.

For a Maven project, adjust the cache setting and build command as follows:

```yaml
- uses: actions/setup-java@v6
  with:
    distribution: temurin
    java-version: '21'
    cache: maven

- run: ./mvnw --batch-mode --no-transfer-progress verify
```

If the POM uses Maven Toolchains and `actions/setup-java` installs the JDK, the action can generate the corresponding Maven Toolchains configuration. When installing multiple JDKs in the same job, `setup-java` supports specifying multiple lines in `java-version`; the last JDK becomes the default in `PATH`, while the others receive their own environment variables and are recorded in the Maven Toolchains configuration. Select the toolchain explicitly in the POM rather than relying on installation order.

### 7.1. Testing Across Multiple JDKs with a Matrix

If a library or application must be verified on both Java 21 and Java 25, you can set up a matrix. With Gradle, parameterize the toolchain so each job actually uses its corresponding JDK; if the build script hardcodes toolchain 21, changing `JAVA_HOME` in the matrix will not automatically switch the compiler and tests to 25.

Example in `build.gradle`:

```groovy
def selectedJdk = providers.gradleProperty('jdkVersion')
    .map { it.toInteger() }
    .getOrElse(21)

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(selectedJdk)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
}
```

Workflow matrix:

```yaml
jobs:
  verify:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        jdk: ['21', '25']
    steps:
      - uses: actions/checkout@v7

      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: ${{ matrix.jdk }}
          cache: gradle

      - run: ./gradlew --no-daemon -PjdkVersion=${{ matrix.jdk }} check
```

In this example, `release = 21` keeps the target API and bytecode level at Java 21, while the toolchain is chosen per job to test the compiler and runtime on JDK 21 or 25. The matrix should reflect the versions the project commits to supporting; there is no need to test every existing JDK if the product has no such requirement.

With Maven, you can use a similar matrix and pass the version into toolchain selection criteria, ensuring each job has the matching JDK in `toolchains.xml`. If you want to test multiple runtimes within a single job, install multiple JDKs and explicitly configure the JDK for Surefire/Failsafe; simply installing multiple Java versions does not automatically execute multiple test runs.

## 8. Synchronizing the IDE, Terminal, and Build Tool

When a project runs cleanly from the terminal but fails when clicking Build in the IDE, check the following in order:

1. Does the IDE's Project SDK match the major version required by the project?
2. Is the JVM running Gradle or Maven in the IDE compatible with the build tool version?
3. Does the build script declare its own toolchain; if so, is that JDK installed or allowed to auto-download?
4. Do the application and test run configurations use the intended runtime JDK?
5. Does the IDE's integrated terminal load the same shell profile or version manager as the external terminal?

After changing JDKs, you may need to restart the terminal or IDE so they reload environment variables. With Gradle, use `./gradlew --stop` to stop the old daemon before re-verifying toolchains.

## 9. Diagnosing Common Errors

| Symptom | Common Cause | How to Check and Fix |
|---|---|---|
| `java -version` is right, but compiling reports a missing compiler | The machine points to a runtime, or `javac` is not in `PATH` | Check `javac -version`, `JAVA_HOME`, and executable paths; install a full JDK |
| `java` and `javac` report two different versions | Multiple Java directories exist in `PATH` with an incorrect priority order | Use `command -v`/`where.exe`, move `JAVA_HOME/bin` earlier, and open a new terminal |
| `mvn -v` shows an unexpected JDK | Maven was launched using a different `JAVA_HOME` or `PATH` | Check `Java home` in `mvn -v`; check terminal and IDE configurations |
| Gradle runs on a different JDK than the compile JDK | Confusing the Gradle JVM with the project toolchain | Compare `./gradlew -version` and `./gradlew -q javaToolchains` |
| Gradle reports it cannot find JDK 21 | Matching JDK is not installed, Gradle does not detect the path, or no resolver is configured | Install the JDK, configure the location or a toolchain resolver, then run `./gradlew --stop` |
| Maven reports it cannot find a toolchain | `version`, `vendor`, or `jdkHome` mismatch | Compare the POM requirements with the entries in `~/.m2/toolchains.xml` and verify the JDK directory exists |
| CI passes, but a local machine fails | The local machine selects a different JDK, is missing a JDK, or has a different IDE configuration | Compare version logs, toolchains, and wrappers between the two environments |

When investigating, record at least `java -version`, `javac -version`, `JAVA_HOME`, `mvn -v` or `./gradlew -version`, and the toolchain listing output. This information helps pinpoint whether the issue lies in the installation layer, the build tool launcher layer, or the project toolchain.

## 10. Team Operating Guidelines

- **Pin major version and vendor when needed.** Use project configuration so new team members can install the right JDK line without asking around.
- **Lock exact builds when strict reproducibility is required.** You can use a version manager's lockfile or exact JDK versions in the pipeline. When pinning only the major version, proactively apply security patches and re-test.
- **Do not use `latest` for release builds.** That alias changes over time and can pull a new major version into the pipeline unexpectedly.
- **Do not commit personal machine JDK paths.** Keep paths in local machine or CI configuration; the repository stores version and vendor requirements.
- **Keep IDE and build tools synchronized.** Onboarding documentation should specify the Project SDK, Gradle JVM, or Maven JVM if the project has specific requirements.
- **Log versions in CI.** Print `java --version`, `javac --version`, and the build tool version so logs remain traceable.
- **Update JDKs in a controlled manner.** Monitor vendor security advisories, update patch versions in a reviewable change, and re-run tests before releasing.
- **Separate build requirements from deployment runtime.** The JDK used for compilation, the JVM running tests, and the production JVM may differ; test on the runtime the product commits to supporting.

## 11. Sample Workflow When Adding a Java 21 Project

1. Choose a JDK 21 vendor according to your support policy and install it via a version manager or package manager.
2. Record the project version in `mise.toml`, `.sdkmanrc`, or whichever environment management mechanism the team agreed upon.
3. Declare `java.toolchain` in Gradle or Maven Toolchains in Maven; declare `--release 21` to enforce target APIs and bytecode.
4. Configure the IDE to use the right Project SDK and build tool runtime JVM.
5. Configure CI to install the same vendor and major version, run the wrapper, print JDK versions, and execute `check` or `verify`.
6. If the product must remain compatible with a newer JDK, add a matrix job and configure the toolchain for each matrix version.
7. When upgrading JDK patches, update the lockfile or CI configuration, review the change, and re-run all relevant tests.

## References

- [Gradle — Toolchains for JVM projects](https://docs.gradle.org/current/userguide/toolchains.html): configuring Java toolchains, `--release`, JDK detection, and automatic toolchain downloads.
- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains): declaring JDKs in the POM and `toolchains.xml`.
- [Apache Maven — Setting the `--release` of the Java Compiler](https://maven.apache.org/components/plugins/maven-compiler-plugin/examples/set-compiler-release.html): constraining language, bytecode, and APIs by Java release.
- [Apache Maven Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/): JDK toolchain discovery and selection mechanisms.
- [GitHub Actions — actions/setup-java](https://github.com/actions/setup-java): installing multiple JDKs, configuring Maven Toolchains, and caching dependencies in CI.
- [mise — Java](https://mise.jdx.dev/lang/java.html): managing JDKs per project, selecting vendors, and using lockfiles.
- [SDKMAN! — Usage](https://sdkman.io/usage/): installing, switching, and declaring per-project SDK versions with `.sdkmanrc`.
