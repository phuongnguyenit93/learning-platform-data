# Using Maven Wrapper, Batch Mode, and Machine-Independent Configuration

## 1. Goal: One Consistent Build Command from IDE to CI

A Java project may build successfully on the author's machine yet fail on a teammate's machine or CI despite having the exact same source code. Common causes include: different Maven versions, the JDK running Maven differing from the expected JDK, unpinned plugin versions, JARs manually installed in a local repository, differing user proxies/`settings.xml`, absolute paths in the POM, OS-dependent encoding/timezone, or a pipeline hanging on an interactive prompt.

A **portable** build aims to establish an **explicit execution contract**: from a specific commit, anyone knows which JDK is required, which Maven version is used, where dependencies come from, which command to run, and how success is verified. Three core tools for this topic:

1. **Maven Wrapper:** the `mvnw`/`mvnw.cmd` launchers checked into the repository, downloading and running the **selected Maven version** instead of relying on whatever Maven sits on `PATH`.
2. **Batch mode and stable logs:** `-B`/`--batch-mode` enables non-interactive execution, `-ntp`/`--no-transfer-progress` reduces download progress noise in CI, combined with exit-code checking.
3. **Project-bound, machine-independent configuration:** `pom.xml`, `.mvn/maven.config`, `.mvn/jvm.config`, version pinning, and Enforcer; environment-specific settings, credentials, and JDK installations are supplied externally via a documented interface.

**Important distinction:** the Wrapper pins the **Maven runtime**; it does not automatically install the Java JDK, secure the supply chain, make every JAR reproducible, or force every IDE to use the Wrapper. Each layer must be configured explicitly.

### 1.1. Input Map

```text
Code repository (should be committed)
  pom.xml                       build, plugins, Java target
  mvnw, mvnw.cmd                Wrapper launchers
  .mvn/wrapper/maven-wrapper.properties
                                Maven version/distribution URL
  .mvn/maven.config             Shared CLI arguments
  .mvn/jvm.config               Shared JVM startup options
  src/main, src/test            Java code / tests

Machine or CI environment
  JDK / JAVA_HOME               actual Java tooling
  network/proxy/CA              fetch Maven and artifacts
  settings.xml                  approved mirrors, credentials
  toolchains.xml                local JDK installation paths
  local .m2 repository          cache and installed artifacts
  secrets / timeout             infrastructure-managed, never committed
```

Do not copy a developer's `~/.m2` directory as "build configuration." A local Maven repository can contain caches and manually installed artifacts; it is not a substitute for source repositories or provenance.

| Requirement | Primary solution | Limitation |
| --- | --- | --- |
| Consistent Maven version | Checked-in Wrapper | Requires bootstrapping the Maven distribution |
| Clear Java target | `maven.compiler.release=17` | Does not provision the JDK |
| Verify build tool versions | Maven Enforcer | Only fails if wrong; does not install tools |
| Non-interactive CI | `-B`, CI timeout | Custom plugins might still read stdin |
| Avoid progress bar spam | `-ntp` | Does not switch Maven to offline mode |
| Shared CLI configuration | `.mvn/maven.config` | Never put secrets or test-bypass flags here |
| JVM startup config | `.mvn/jvm.config`, `MAVEN_OPTS` | Heap/OS resources can still vary |
| Credentials / mirrors | CI-provisioned `settings.xml` | Must never commit passwords |
| Reproducible archives | Plugin versions, `outputTimestamp` | Still depends on JDK, newlines, resources, environment |

## 2. Maven Wrapper: Setup and Proper Usage

### 2.1. How Does the Wrapper Work?

The Maven Wrapper is initialized once by the Wrapper Plugin. Afterwards, the repository contains these core files:

```text
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.properties
```

When `./mvnw` or `mvnw.cmd` is invoked, the script identifies the Maven distribution specified by `distributionUrl`. If not already present in the Wrapper cache, it is downloaded and unpacked according to the type/bootstrap strategy; subsequent runs normally reuse the cached distribution. The new Maven process then runs goals and resolves build plugins/dependencies.

**A checked-in Wrapper runs even without a global Maven installation**, though you still need a JDK and either download access or a cached Maven distribution. When *generating* the Wrapper for the first time, the convenient approach is running `wrapper:wrapper` with an installed Maven.

### 2.2. Generating a Specific Wrapper Version

Example initializing a new project using **Maven Wrapper Plugin 3.3.4**, pinning **Apache Maven 3.9.11**:

```bash
mvn -version
mvn -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper -Dmaven=3.9.11 -Dtype=only-script
```

- `-N`/`--non-recursive` runs the goal only on the root (useful when the reactor has submodules).
- Uses full plugin coordinates instead of relying on plugin-prefix resolution.
- `-Dmaven=3.9.11` specifies the desired Maven distribution version.
- `-Dtype=only-script` selects the bootstrap strategy; this is the default in modern Wrapper setups per current docs.
- This is a **real Apache-released milestone version**, not a claim that it is the latest version at all times.

When a repo already has a Wrapper, **do not regenerate it arbitrarily**: check the existing files/version and only update via a reviewed pull request. The Wrapper Plugin may preserve the old type during updates if `-Dtype` is omitted.

### 2.3. Distribution URL

In `.mvn/wrapper/maven-wrapper.properties`, the main line may look like:

```properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.11/apache-maven-3.9.11-bin.zip
```

This is an **illustrative excerpt**, not a claim that the plugin-generated file only contains one line. Keep other valid fields generated by the plugin. Pin the version in the URL so the launcher does not fetch different Maven versions over time.

In enterprise environments, you can host the Maven distribution in an **approved repository manager** and configure the Wrapper URL/`MVNW_REPOURL` per Apache guidelines. Never switch to an unvetted mirror just to "go faster"; the Maven distribution is an executable tool that runs in CI.

### 2.4. Running on Each Operating System

Linux/macOS:

```bash
./mvnw --version
./mvnw -B -ntp clean verify
```

Windows PowerShell:

```powershell
.\mvnw.cmd --version
.\mvnw.cmd -B -ntp clean verify
```

Windows Command Prompt:

```bat
mvnw.cmd --version
mvnw.cmd -B -ntp clean verify
```

`--version` should display Maven 3.9.11 per the selected properties. The Java version, vendor, OS, and Maven home lines vary by machine; never copy a fake log as "exact stdout for every platform."

On Unix, `mvnw` must have the executable bit set in Git. If you encounter `Permission denied`, check the file mode and checkout behavior rather than recursively changing permissions across the entire repository.

### 2.5. Wrapper Types: Four Bootstrap Strategies

| Type | Included files | Bootstrap mechanism | Pros / cons |
| --- | --- | --- | --- |
| `only-script` | `mvnw`, `mvnw.cmd`, properties | `curl`/`wget` on Unix or PowerShell on Windows downloads the Maven distribution directly | Minimal; no Wrapper JAR required |
| `script` | Scripts + properties | Scripts download `maven-wrapper.jar` and execute bootstrap | Requires an extra step to fetch the JAR |
| `bin` | Scripts + properties + `maven-wrapper.jar` | Bootstrap JAR lives in the source tree | Avoids downloading Wrapper JAR, but commits a binary |
| `source` | Scripts + properties + `MavenWrapperDownloader.java` | Compiles downloader source to fetch Wrapper JAR | Keeps downloader code in tree; more bootstrap steps |

**Do not equate `only-script` with offline mode**: the first run may still need to download the Maven zip. **Not every Wrapper has `.mvn/wrapper/maven-wrapper.jar`**; the absence of that JAR is normal for `only-script`.

Commands for choosing other types (pick **one**; do not run sequentially to overwrite the same project):

```bash
mvn -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper -Dmaven=3.9.11 -Dtype=script
mvn -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper -Dmaven=3.9.11 -Dtype=bin
mvn -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper -Dmaven=3.9.11 -Dtype=source
```

### 2.6. Pinning SHA-256 and Securing Bootstrap

The Wrapper supports these properties:
- `distributionSha256Sum`: expected SHA-256 of the Maven distribution.
- `wrapperSha256Sum`: expected SHA-256 of the Wrapper JAR when using a JAR-based type.

**Only record real checksums verified from a trusted source**; never put a fake hash string as an "illustration" in a file someone might copy and run. When using `only-script`, the key checksum is for the Maven distribution; this type uses no Wrapper JAR.

Protection workflow:
1. Choose an approved Maven version and bootstrap type.
2. Verify the HTTPS source and checksum/signature through a trusted channel.
3. Commit the plugin-generated launchers/properties.
4. Review every change to `mvnw`/`mvnw.cmd`/`.mvn/wrapper/*` as executable code.
5. Test the build on a clean environment or with a verified cached distribution.
6. Never disable hash/TLS verification when a proxy/download fails; fix the certificate, network, or repository manager instead.

**Wrapper scripts run before Maven**; an untrusted PR modifying `mvnw` can execute dangerous commands before Enforcer or plugin security checks ever run. Never provide release secrets to untrusted PR jobs.

## 3. Batch Mode and CI Logs

### 3.1. `-B`/`--batch-mode`

Batch mode configures Maven for **non-interactive execution**; use it in CI and automation:

```bash
./mvnw -B clean verify
```

Purpose: prevent Maven/plugins from waiting on interactive prompts in batch-aware workflows. However:
- `-B` **does not set a CI job timeout**.
- It does not automatically supply usernames/passwords, GPG passphrases, or SCM credentials.
- A custom plugin that reads `stdin` directly might still ignore batch mode.
- It does not run tests if you invoke a goal that bypasses the lifecycle.
- It does not necessarily mean logs will be short.

A proper pipeline provides configs/credentials up front and **fails clearly** if required input is missing.

### 3.2. `-ntp`/`--no-transfer-progress`

`-ntp` suppresses progress bars while Maven transfers artifacts, keeping CI logs clean:

```bash
./mvnw -B -ntp clean verify
```

`-ntp` **does not** disable downloads, switch Maven to offline mode, or verify dependency source trust. Use `-o` when you want offline mode and have already pre-cached the Wrapper distribution, Maven plugins, and project dependencies.

### 3.3. CLI Options to Understand Properly

| Option | Effect | Note |
| --- | --- | --- |
| `-B` | Batch/non-interactive | Recommended for CI |
| `-ntp` | Hides transfer progress | Keeps logs concise |
| `-V` | Prints version then continues build | Useful for provenance |
| `-e` | Stack traces on errors | Used for investigation |
| `-X` | Debug logging | May expose sensitive configs; avoid by default |
| `-q` | Quiet log | Can hinder troubleshooting |
| `-o` | Offline | Does not download Maven distribution for the Wrapper |
| `-U` | Refreshes missing releases/updated snapshots per Maven resolver | Does not fix repository policy |
| `-T 4` | Parallel reactor | Only if plugins/tests are thread-safe |
| `-fae` | Fail at end | Runs remaining independent modules, still fails at the end |
| `-fn` | Fail never | **Do not use** for required quality gates |
| `-DskipTests` | Skips executing tests in Surefire | **Do not use** for release gates |
| `-Dmaven.test.skip=true` | May skip both test compilation and execution | Do not use when testing is required |

**`-fae` and `-fn` are not the same.** `-fae` helps gather more test results across independent modules, while `-fn` can make CI falsely green.

### 3.4. Propagating the Exit Code to CI

POSIX shell:

```bash
./mvnw -B -ntp clean verify
status=$?
echo "maven_exit=$status"
exit "$status"
```

PowerShell:

```powershell
.\mvnw.cmd -B -ntp clean verify
$code = $LASTEXITCODE
Write-Output "maven_exit=$code"
exit $code
```

**Note:** in both code blocks above, the `$` signs in the Bash example are written as `$` characters, and PowerShell's `$code` appears literally in the Markdown. Always rely on the exit status rather than grepping for `BUILD SUCCESS`; `|| true` or `continue-on-error: true` can mask failures. In `set -e` scripts, stop immediately on Maven failure rather than continuing to release.

## 4. `.mvn/maven.config`: Project CLI Options

The `.mvn/maven.config` file sits at the project root and holds commonly used Maven CLI arguments. **In Maven 3.9.0+, each CLI argument must be on its own line**. Valid example:

```text
-ntp
-Dstyle.color=never
```

If you want batch mode on every run:

```text
-B
-ntp
-Dstyle.color=never
```

Do not write them on one line:

```text
-B -ntp
```

with Maven 3.9.x; it may be parsed as a single CLI argument instead of two options. The Apache Maven Configuring Guide specifies one argument per line starting in 3.9.0; starting in 3.9.3, lines beginning with `#` are treated as comments in `maven.config`. Maven 3.8.x and earlier do not support those comments correspondingly. This project pins Maven 3.9.11, so avoid mixing syntax from tutorials written for older versions.

**What belongs in this file?**
- Flags that do not alter release semantics and suit both local and CI, e.g., `-ntp`.
- `-B` may be included if the whole team agrees on non-interactive defaults.
- Never put `-DskipTests`, `-fn`, `deploy` goals, release credentials, or local absolute directories here.
- Never force a personal user profile as the default when multiple contributors and CI share the repo.

In this lab, we keep `-ntp` and `-Dstyle.color=never` for clean output, while CI still passes `-B` explicitly.

### 4.1. How Does `.mvn/jvm.config` Differ?

`.mvn/jvm.config` contains **JVM startup options** for the Maven process, for example:

```text
-Dfile.encoding=UTF-8
```

On machines with sufficient memory, you may add `-Xmx1024m` if the workload requires it, though this is a **resource-limit choice**, not a mandatory default for every laptop or CI container.

| Configuration | Right place |
| --- | --- |
| Batch, transfer progress | CLI / `maven.config` |
| JVM heap, JVM system properties | `jvm.config` / `MAVEN_OPTS` |
| Java source target | `pom.xml` Compiler Plugin |
| Maven runtime version | Wrapper properties |
| Maven repository mirror | `settings.xml` |
| Machine JDK path | `JAVA_HOME` / `toolchains.xml` |
| Secret tokens/passwords | CI secret store, never committed |

**Never use `.mvn/jvm.config` to set Maven goals.** Never use `.mvn/maven.config` to pass `-Xmx` as a Maven CLI flag.

### 4.2. `MAVEN_OPTS` and `MAVEN_ARGS`

- `MAVEN_OPTS`: JVM options for Maven, e.g., heap/encoding.
- `MAVEN_ARGS`: since **Maven 3.9.0**, prepends arguments before CLI arguments; may contain `-B -ntp`.

Linux/macOS:

```bash
export MAVEN_OPTS="-Xmx1024m -Dfile.encoding=UTF-8"
export MAVEN_ARGS="-B -ntp"
./mvnw clean verify
```

PowerShell:

```powershell
$env:MAVEN_OPTS = "-Xmx1024m -Dfile.encoding=UTF-8"
$env:MAVEN_ARGS = "-B -ntp"
.\mvnw.cmd clean verify
```

These variables live on the **machine or runner**. If a build only passes because `MAVEN_ARGS` or `MAVEN_OPTS` is silently set in a personal shell profile, it is not portable. Document essential requirements in the repo/CI config and verify the actual runtime. Apache Maven docs also note that the precedence between `MAVEN_OPTS` and `jvm.config` differs between Maven 3 and Maven 4; avoid setting the same option in both places.

## 5. Java JDK, Compiler, Enforcer, and Toolchains

### 5.1. The Wrapper Does Not Download a JDK

Run:

```bash
java -version
javac -version
./mvnw --version
```

or in PowerShell:

```powershell
java -version
javac -version
.\mvnw.cmd --version
```

Check **the Java version used by the Maven process**, not just `java` on the shell. An IDE may select a different Maven runner JDK than the terminal, and a CI action may point to a JDK different from `JAVA_HOME`.

### 5.2. Compiling Java 17 APIs Properly

POM:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

On a JDK supporting `--release 17`, the compiler checks Java language level, bytecode target, and standard Java APIs accordingly. It does not download JDK 17. Use the right Compiler Plugin version and test on a Java 17 runtime if that is the minimum supported Java.

### 5.3. Enforcer Fails Early When Maven/JDK Is Wrong

Enforcer Plugin example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.6.3</version>
    <executions>
        <execution>
            <id>enforce-build-tools</id>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <requireMavenVersion>
                        <version>[3.9.0,4.0.0)</version>
                    </requireMavenVersion>
                    <requireJavaVersion>
                        <version>[17,)</version>
                    </requireJavaVersion>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This is **the snippet used in the complete lab POM**, so it does not need to be pasted twice:
- Maven 3.8.x is rejected.
- Maven 4.x is not automatically allowed without compatibility testing.
- Java 11 running Maven is rejected.
- Java 21 running Maven **is allowed**, while the compiler still targets Java 17. To restrict strictly to Java major 17, use `[17,18)`.
- The rule **does not install** the right Maven/JDK version; it only checks and fails.

### 5.4. Toolchains When the Compiler JDK Differs from Maven's JVM

The Maven Toolchains Plugin lets a project describe JDK requirements without hardcoding JDK paths in the POM. **Optional snippet** (not part of the default lab):

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.3.0</version>
    <executions>
        <execution>
            <goals><goal>toolchain</goal></goals>
        </execution>
    </executions>
    <configuration>
        <toolchains>
            <jdk>
                <version>[17,18)</version>
            </jdk>
        </toolchains>
    </configuration>
</plugin>
```

Machine-local `toolchains.xml` usually resides at `~/.m2/toolchains.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>17</version>
        </provides>
        <configuration>
            <jdkHome>/path/to/installed/jdk-17</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

`/path/to/installed/jdk-17` is only an **illustrative placeholder to replace on each machine**; never commit a hardcoded path into a shared POM. Toolchain-aware plugins can use this JDK to compile/test/document; not every plugin supports toolchains. Enforcer's `requireJavaVersion` rule checks the **JDK running Maven**, and does not automatically switch to the toolchain-selected JDK.

## 6. Repositories, Settings, and Secret Management

### 6.1. `settings.xml` Should Not Be a Secret in Git

Settings can contain mirrors, proxies, servers, profiles, and local repository paths. Each environment should generate settings from a template/secret manager or inject them outside source control. Never commit usernames/passwords/tokens, and never put credentials into `maven.config`, `distributionUrl`, or CI logs.

Sample `ci/settings.example.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <mirrors>
        <mirror>
            <id>company-approved</id>
            <mirrorOf>*</mirrorOf>
            <url>https://repo.example.invalid/repository/maven-approved/</url>
        </mirror>
    </mirrors>
</settings>
```

**`example.invalid` intentionally does not work.** Never copy this file as live CI settings before replacing the URL with an approved repository-manager endpoint. `mirrorOf=*` routes repository requests through the mirror, yet **does not automatically separate private vs. public GAVs**; the repository manager must enforce routing/security policies to prevent fetching from the wrong source.

When CI provisions real settings:

```bash
./mvnw -B -ntp -s ci/settings.xml clean verify
```

`-s` selects alternate user settings; it does not automatically clear global settings, environment variables, toolchains, or credentials from other jobs. Never assume a build is machine-independent simply because settings moved into a file containing an absolute path.

### 6.2. Do Not Store Repository Caches in Source Control

The Maven local repository `~/.m2/repository` can hold:
- Artifacts downloaded from remotes.
- Artifacts installed locally via `mvn install`.
- Metadata/caches keyed by repository ID.
- Plugin dependencies and older versions.

Do not copy entire `.m2` folders between developer machines or upload them as a "dependency source" for CI. Organizations can cache Maven artifacts per repository policy, provided origin, retention, and integrity are controlled. The Maven Wrapper distribution cache is also a separate layer from the local artifact repository.

### 6.3. Host-Dependent Configurations

Avoid things such as:
- `<systemPath>C:\Users\Alice\libs\internal.jar</systemPath>` in a project POM.
- A repository URL pointing to `localhost:8081` that only developer A runs.
- A single person's committed `JAVA_HOME` path.
- Profile activation tied to a personal username or local directory.
- Tests reading `C:\Users\Alice\Desktop\fixture.json`.
- Unpinned plugin versions downloading newer releases over time.
- A build passing only because local `install:install-file` installed a JAR missing from the repository.

Replace these with GAV dependencies in an approved repository, classpath resources under `src/main/resources` or `src/test/resources`, provisioned environments, and relative paths anchored to the project root.

## 7. Complete Java 17 Lab

**Lab objective:** from a clean repository, the Wrapper uses Maven 3.9.11, Enforcer verifies Maven/JDK, Compiler targets Java 17, Surefire runs 3 tests, and the app prints stable stdout. No machine-dependent database or endpoint; no `deploy` call.

Structure:

```text
portable-maven-lab/
├── pom.xml
├── mvnw                             (generated by Wrapper Plugin)
├── mvnw.cmd                         (generated by Wrapper Plugin)
├── .mvn/
│   ├── wrapper/maven-wrapper.properties
│   ├── maven.config
│   └── jvm.config
└── src/
    ├── main/java/dev/training/portable/
    │   ├── GreetingService.java
    │   └── App.java
    └── test/java/dev/training/portable/
        └── GreetingServiceTest.java
```

Requirements:
- JDK 17+.
- Pre-installed Maven **only for whoever initializes the Wrapper the first time**; afterwards use checked-in `mvnw`.
- Valid network/mirror to download the Maven zip, JUnit, and plugins if not cached.
- Write permissions for project `target` and the Wrapper distro cache.
- No Docker, Maven Central account, or production credentials required.

### 7.1. Creating Directories

Linux/macOS:

```bash
mkdir -p portable-maven-lab/src/main/java/dev/training/portable
mkdir -p portable-maven-lab/src/test/java/dev/training/portable
mkdir -p portable-maven-lab/.mvn
cd portable-maven-lab
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "portable-maven-lab/src/main/java/dev/training/portable" | Out-Null
New-Item -ItemType Directory -Force -Path "portable-maven-lab/src/test/java/dev/training/portable" | Out-Null
New-Item -ItemType Directory -Force -Path "portable-maven-lab/.mvn" | Out-Null
Set-Location portable-maven-lab
```

Create the following files at the exact paths; build commands run inside `portable-maven-lab`.

### 7.2. Complete `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.training.portable</groupId>
    <artifactId>portable-maven-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.11.4</junit.version>
        <project.build.outputTimestamp>2026-11-10T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.3</version>
                <executions>
                    <execution>
                        <id>enforce-build-tools</id>
                        <goals><goal>enforce</goal></goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.9.0,4.0.0)</version>
                                </requireMavenVersion>
                                <requireJavaVersion>
                                    <version>[17,)</version>
                                </requireJavaVersion>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Analysis:
- `groupId:artifactId:version` is `dev.training.portable:portable-maven-lab:1.0.0`.
- `maven.compiler.release=17` enforces the compile target.
- Enforcer enforces Maven version in `[3.9.0,4.0.0)` and Maven Java runtime at least 17.
- JUnit Jupiter is strictly `test` scope, not an application runtime dependency.
- Compiler, Surefire, and Jar plugins are pinned.
- `project.build.outputTimestamp` enables deterministic ZIP entry timestamps on supporting plugins; it does not promise identical hashes across every OS.
- No `systemPath`, local hostname, credentials, or `distributionManagement`.

### 7.3. `GreetingService.java`

File `src/main/java/dev/training/portable/GreetingService.java`:

```java
package dev.training.portable;

import java.util.Locale;

public final class GreetingService {

    private GreetingService() {
    }

    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name is required");
        }
        return "Hello, " + name.strip() + "!";
    }

    public static String normalizeTag(String tag) {
        if (tag == null || tag.isBlank()) {
            throw new IllegalArgumentException("tag is required");
        }
        return tag.strip().toLowerCase(Locale.ROOT);
    }
}
```

`String.strip` and `String.isBlank` exist in JDK 17. `Locale.ROOT` avoids default-locale sensitivity when normalizing machine-readable tags. Calling `String.toLowerCase()` without a locale can alter string identifiers in certain locales.

### 7.4. `App.java`

File `src/main/java/dev/training/portable/App.java`:

```java
package dev.training.portable;

public final class App {

    private App() {
    }

    public static void main(String[] args) {
        System.out.println(
            "message=" + GreetingService.greet("  Maven  "));
        System.out.println(
            "tag=" + GreetingService.normalizeTag(" RELEASE "));
    }
}
```

**Exact stdout of the Java app (two-line content):**

```text
message=Hello, Maven!
tag=release
```

`println` uses the platform newline (LF on Unix, typically CRLF on Windows); the line contents remain identical. Do not confuse these two lines with the full Maven build log, which varies by Maven/JDK/OS.

### 7.5. `GreetingServiceTest.java`

File `src/test/java/dev/training/portable/GreetingServiceTest.java`:

```java
package dev.training.portable;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingServiceTest {

    @Test
    void trimsWhitespaceAroundName() {
        assertEquals(
            "Hello, Maven!",
            GreetingService.greet("  Maven  "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
            IllegalArgumentException.class,
            () -> GreetingService.greet(" \t "));
    }

    @Test
    void normalizesTagIndependentlyOfDefaultLocale() {
        assertEquals(
            "release",
            GreetingService.normalizeTag(" RELEASE "));
    }
}
```

**There are three JUnit Jupiter tests**, and the class name `GreetingServiceTest` matches Surefire's discovery pattern. Test failures must fail `verify` and the CI job; never pass `-DskipTests` in a required check.

### 7.6. Initializing the Wrapper in the Lab

From the root containing the POM:

```bash
mvn -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper -Dmaven=3.9.11 -Dtype=only-script
```

The plugin generates launcher scripts and properties. **Do not hand-write a fake shell script pretending to be a Wrapper.** After initialization, check `distributionUrl` and review the commit. The Maven wrapper plugin and distribution download from approved repositories just like other build tools.

### 7.7. `.mvn/maven.config`

Create the file:

```text
-ntp
-Dstyle.color=never
```

These are two **Maven CLI arguments on two lines**, valid for Maven 3.9.11. Do not add `-DskipTests`. If the IDE wants colored logs, the team can commit only `-ntp` and set color flags in CI without affecting Java code.

### 7.8. `.mvn/jvm.config`

Create the file:

```text
-Dfile.encoding=UTF-8
```

Do not hardcode `-Xmx4096m` for every machine unnecessarily. The POM already sets `project.build.sourceEncoding=UTF-8`, as JVM startup properties and source encoding are separate layers.

### 7.9. Running and Verifying

Linux/macOS:

```bash
./mvnw --version
./mvnw -B -ntp clean verify
java -cp target/classes dev.training.portable.App
```

Windows PowerShell:

```powershell
.\mvnw.cmd --version
.\mvnw.cmd -B -ntp clean verify
java -cp "target\classes" dev.training.portable.App
```

If the build and tests succeed:
- The Maven version in the Wrapper is `3.9.11`.
- Surefire runs 3 tests, failures/errors = 0.
- The JAR appears at `target/portable-maven-lab-1.0.0.jar`.
- The Java application prints the two lines shown earlier.

Expected Surefire test summary:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
```

Do not claim that represents the entire Maven output. **Do not run `java -jar` unless a `Main-Class` manifest entry is configured**; the lab uses `java -cp target/classes`.

### 7.10. Testing Wrong-Version Cases

**Different Maven:** running global `mvn` 3.8.x on `validate` will be rejected by Enforcer, whereas the Wrapper uses Maven 3.9.11. **JDK 11:** the Wrapper still tries to bootstrap Maven, yet Enforcer/compilation requires JDK 17+ and fails. **JDK 21:** Enforcer `[17,)` passes and Compiler targets Java 17; however, CI should still test on JDK 17 if that is the minimum supported runtime.

**Offline:** `./mvnw -o verify` only succeeds if the Wrapper Maven distribution and all dependencies/plugins are already cached; `-o` does not supply the Maven zip if the launcher hasn't downloaded it yet.

## 8. Maven from the IDE and Multi-Module Reactor

### 8.1. The IDE May Use a Maven Other Than the Wrapper

IntelliJ IDEA, Eclipse/m2e, NetBeans, and other IDEs have their own Maven integration/configuration. An IDE may use:
- Bundled Maven (different version).
- An external Maven at a local path.
- The project's Maven Wrapper if the IDE supports and selects it.

**Do not assume the IDE uses the Wrapper simply because the repository contains `mvnw`.** Check the Maven home/runtime, the JDK used for project import, the JDK running Maven goals, and the Project SDK. An IDE may import using JDK 11 even when `java -version` in the terminal is 17.

Use `./mvnw -B clean verify` as the **reference baseline**. If the IDE build differs, compare:
1. Maven version / Wrapper selection.
2. Maven runner JDK / `JAVA_HOME`.
3. Active Maven profiles.
4. Effective settings / mirror / proxy.
5. `.mvn/maven.config` and `.mvn/jvm.config`.
6. Annotation processor / generated source settings.

Do not change the project POM to "fit person A's laptop" when the real cause is a misconfigured IDE runtime.

### 8.2. Root Wrapper for Multi-Module Projects

A reactor:

```text
platform/
    pom.xml                 aggregator
    mvnw
    mvnw.cmd
    .mvn/
    api/pom.xml
    app/pom.xml
```

Place **a single Wrapper at the root** so the entire reactor uses the same Maven version. Build all modules from the root:

```bash
./mvnw -B -ntp clean verify
```

Select the `app` module and its Maven reactor dependencies:

```bash
./mvnw -B -ntp -pl :app -am verify
```

`-pl` selects the project, and `-am` includes modules that `app` depends on in the reactor. Releasing the full reactor requires a full build/QA; never report "all modules passed" after running only a subset.

## 9. CI Pipeline: Stable Commands Without Exposing Secrets

A pipeline should:
1. Check out the exact source commit/tag.
2. Provision JDK 17+, with the Java vendor per policy.
3. Use the checked-in Wrapper, verifying checksum/URL during bootstrap.
4. Supply approved settings/credentials from the CI secret manager.
5. Run `./mvnw -B -ntp clean verify`.
6. Preserve the actual exit code.
7. Archive test reports and artifact provenance without logging secrets.
8. Publish only after quality gates and approvals pass.

### 9.1. POSIX Shell CI Script

```bash
#!/usr/bin/env sh
set -eu

java -version
./mvnw --version
./mvnw -B -ntp clean verify
test -f target/portable-maven-lab-1.0.0.jar
java -cp target/classes dev.training.portable.App
```

`set -e` stops the script if Maven or test checks fail. `test -f` only verifies the JAR file exists; test passage still depends on the Maven/Surefire exit status and reports.

### 9.2. Windows PowerShell CI

```powershell
.\mvnw.cmd -B -ntp clean verify
$code = $LASTEXITCODE
if ($code -ne 0) {
    exit $code
}
java -cp "target\classes" dev.training.portable.App
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
```

Take care when porting shell snippets: the Windows classpath delimiter is typically `;`, whereas Unix uses `:`. This lab uses a single `target/classes` directory, so joining dependency runtime paths is unnecessary.

### 9.3. Illustrative GitHub Actions YAML

This is just an example CI host; **no GitHub account is required** to learn Maven:

```yaml
name: Maven CI

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Maven Wrapper verify
        run: ./mvnw -B -ntp clean verify
      - name: Java output smoke test
        run: java -cp target/classes dev.training.portable.App
```

Production workflows may require pinning GitHub Actions to a **reviewed commit SHA** instead of a floating tag, restricting token permissions, using an approved Maven mirror, and withholding release secrets from untrusted PRs. Caching improves speed; it does not verify artifact origin. On Windows runners, adapt the shell commands to PowerShell/`mvnw.cmd`.

## 10. Reproducible Builds and Subtle Environmental Dependencies

The Maven Wrapper only pins the Maven runtime. A JAR's hash can still depend on:
- JDK major/vendor/version.
- Maven plugin versions.
- Dependency version ranges/SNAPSHOTs and source repositories.
- ZIP timestamps, resource timestamps, and manifest entries.
- Source encoding and line endings.
- Default locale and timezone.
- Dynamically fetched network resources.
- Source generation and annotation processors.
- Username, directory, or OS when a tool embeds metadata.

The lab POM includes:

```xml
<project.build.outputTimestamp>2026-11-10T00:00:00Z</project.build.outputTimestamp>
```

`outputTimestamp` helps supporting archive plugins write reproducible timestamps. It does not guarantee every project build is bit-for-bit identical. To verify, build independently and compare checksums:

Linux/macOS:

```bash
sha256sum target/portable-maven-lab-1.0.0.jar
```

Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -Path "target/portable-maven-lab-1.0.0.jar"
```

Never invent a fake checksum, as actual build bytes depend on many inputs. If hashes differ, compare JDKs, resources, ZIP entries, plugin versions, and generated files before blaming the Wrapper.

### 10.1. Encoding, Locale, and Timezone

- In the POM, declare `project.build.sourceEncoding=UTF-8`.
- In code handling identifiers, use `Locale.ROOT` instead of the default locale where appropriate.
- For time logic, inject a `Clock` in tests or use `Instant`/UTC.
- For generated files, decide on an LF vs. CRLF newline policy.
- Avoid tests asserting exact ANSI/color/progress lines in Maven console logs.
- If a test requires a specific default timezone, configure it explicitly in the test JVM rather than relying on the author's machine timezone.

### 10.2. Absolute Paths and System-Scope Dependencies

Do not use:

```xml
<dependency>
    <groupId>dev.training</groupId>
    <artifactId>local-utils</artifactId>
    <version>1.0.0</version>
    <scope>system</scope>
    <systemPath>C:\Users\Alice\libs\local-utils.jar</systemPath>
</dependency>
```

This is an **anti-pattern**, not part of the lab POM. That path does not exist on a Linux runner and lacks proper provenance. Replace it with a Maven GAV in an approved repository or build that module inside the reactor. JDK paths in `toolchains.xml` are **machine-local** and acceptable when each runner provisions its own, unlike hardcoded paths in a shared POM.

### 10.3. Resources and Config

Do not read a fixed path like `C:\Users\Alice\Desktop\config.json` from Java code. If it is a static app resource, place it under `src/main/resources` and read via `ClassLoader.getResourceAsStream` or `App.class.getResourceAsStream`. If it is a secret, supply it via a secret manager or deployment environment rather than bundling it in the JAR.

Never commit a developer's `.m2` into Git. Sample `.gitignore`:

```gitignore
/target/
/out/
/.idea/
*.iml
.classpath
.project
.settings/
```

**Do not ignore all of `.mvn/`**: it holds the project-owned Wrapper and configs that must be committed and reviewed.

## 11. Offline, Proxy, Maven Wrapper Bootstrap, and Security

### 11.1. Offline Does Not Mean Zero Preparation

```bash
./mvnw -B -ntp -o verify
```

`-o` tells Maven Resolver to use only artifacts in the local repository. However, the Wrapper launcher **runs before Maven starts**; if the Maven distribution is not cached, it still needs a source to download from. Build plugins, JUnit, and dependencies must also already be cached.

Therefore, do not invoke `-o` as a "fix" when CI hits a 401, 429, or TLS error. Provision valid sources, credentials, and caches properly.

### 11.2. Wrapper Proxy vs. Resolver Proxy

With `only-script`, bootstrap uses `curl`/`wget`/PowerShell; Maven Resolver later uses JVM HTTP transport. `settings.xml` proxy rules apply to the resolver, not necessarily the Wrapper bootstrap download. Diagnose at the right layer:
- Wrapper distribution URL/cache and checksum.
- Shell outbound HTTPS/proxy settings.
- JVM truststore, proxy/server settings.
- Corporate repository manager/mirror.
- CA certificate chain, DNS, and firewall.

**Never disable certificate verification** to "fix" SSL errors in CI. Never embed passwords in a committed `distributionUrl`.

### 11.3. Debug Logs and Credentials

`-X` prints extensive configurations, URLs, and headers. `help:effective-settings` hides passwords by default; **never pass `-DshowPasswords=true` in shared logs**. Even with passwords masked, logs can leak internal URLs/usernames. Collect verbose logs only with restricted access and sanitize before sharing.

### 11.4. Dependency Sources Must Also Be Pinned/Trusted

A build with the right Maven version can still pull plugins/dependencies from unapproved repositories. Use mirrors/repository managers with routing policies, pin plugin/dependency versions, verify approved artifact provenance, and avoid snapshot/dynamic versions in releases. The Wrapper does not replace these controls.

## 12. Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `./mvnw: Permission denied` | `mvnw` lost executable bit | Fix file mode and checkout |
| PowerShell won't run `./mvnw` | Invoked Unix launcher | Use `.\mvnw.cmd` |
| Wrapper fails to download Maven | URL/TLS/proxy/credentials/checksum | Check Wrapper properties and approved network |
| Different Maven version in IDE | IDE bundled/external Maven | Select Wrapper / right Maven runtime |
| Right Maven version, old Java | Wrapper does not download JDK | Provision JDK 17+; check Maven runtime Java |
| `release version 17 not supported` | Compiler JDK too old | Use JDK 17+ or matching toolchain |
| Enforcer `requireJavaVersion` fails | Wrong JVM running Maven | Update CI/IDE Maven JDK |
| `-B -ntp` in `maven.config` errors | Two tokens on one line in Maven 3.9+ | Put each option on its own line |
| JVM says `Could not find or load main class #` | Comment line in `jvm.config` unsupported in Maven 3 | Remove comments from the file |
| Passes locally, fails CI on dependency | Cache/local install or different settings | Use approved repo, check sources |
| CI log flooded with progress | Missing `-ntp` or `-X` enabled | Reduce noise, keep error details |
| `BUILD SUCCESS` with no tests | `skipTests` or wrong naming/config | Inspect Surefire test results |
| Maven hangs indefinitely | Network or interactive plugin | `-B`, CI timeout, inspect plugin/config |
| Offline mode fails | Missing distro/plugins/dependencies in cache | Provision cache legitimately |
| 401/403 | Server credentials/permissions | Check server ID/proxy/policy |
| PKIX certificate error | JVM/proxy CA trust | Install trusted CA properly |
| JAR hashes differ | JDK/plugins/timestamps/line endings | Reproducibility analysis |
| Maven misses module | Wrong CWD/`-f`/`-pl`/`-N` | Run Wrapper from root, inspect reactor |
| CI exits 0 despite test failure | Shell masked exit code / `-fn` | Fix script/job policy |

### 12.1. Diagnostic Command Sequence

Linux/macOS from root:

```bash
java -version
javac -version
./mvnw --version
./mvnw -B -ntp -e validate
```

Next, when authorized: inspect `.mvn/maven.config`, `.mvn/jvm.config`, effective settings, CI environment variables, and Maven repository manager logs. Never paste secret/token values into public tickets.

## 13. Applied Exercises

**Exercise 1.** One person uses Maven 3.8, another uses 3.9.11. Which command should be the baseline?

**Answer:** Checked-in `./mvnw`/`mvnw.cmd`; the Maven version is pinned in the Wrapper distribution. Enforcer should enforce the minimum/range.

**Exercise 2.** The Wrapper runs Maven 3.9.11, yet the JDK is 11—why does a Java 17 build fail?

**Answer:** The Wrapper does not supply a JDK; Maven Enforcer and Compiler require Java 17+. Provision a JDK or toolchain.

**Exercise 3.** Are `-B` and `-ntp` the same option?

**Answer:** No. `-B` is batch/non-interactive mode; `-ntp` hides transfer progress.

**Exercise 4.** `.mvn/maven.config` contains the single line `-B -ntp` on Maven 3.9.x. Why is that wrong?

**Answer:** Maven 3.9 reads one argument per line, so `-B` and `-ntp` must be split onto separate lines.

**Exercise 5.** Where should Maven CLI options vs. JVM startup options be placed?

**Answer:** Maven CLI options in `maven.config` or CLI args; JVM options like `-Xmx` in `jvm.config` or `MAVEN_OPTS`.

**Exercise 6.** Since which Maven version does `MAVEN_ARGS` work per Apache docs?

**Answer:** Maven 3.9.0 and later.

**Exercise 7.** Why shouldn't local JDK paths from `toolchains.xml` be committed to a shared POM?

**Answer:** JDK installation paths vary by environment; the POM declares requirements while the runner/local toolchain supplies paths.

**Exercise 8.** Does Enforcer `requireJavaVersion [17,)` reject Java 21?

**Answer:** No. It requires Java at least 17. To restrict to major 17, use `[17,18)`.

**Exercise 9.** Which lines does the lab app print?

**Answer:** `message=Hello, Maven!` and `tag=release`.

**Exercise 10.** How many unit tests are in the lab?

**Answer:** 3 tests: trim, blank rejection, and locale-independent normalization.

**Exercise 11.** Does Wrapper `only-script` mean a 100% offline build?

**Answer:** No. On the first run, the Maven distribution needs to be downloaded/cached; Maven plugins and dependencies must also be available.

**Exercise 12.** A project uses `scope=system` pointing to a JAR under someone's home directory. How do you fix it?

**Answer:** Publish the GAV to an approved repository or build the module in the reactor instead of hardcoding a local path.

**Exercise 13.** Does `mirrorOf=*` by itself prevent dependency confusion?

**Answer:** No. The repository manager must enforce approved upstreams and routing policies, especially preventing private namespaces from falling back to public repos.

**Exercise 14.** Should `-fn` be used in required release CI?

**Answer:** No. It can mask failures and make a job falsely succeed; rely on true exit codes.

**Exercise 15.** Do the Wrapper and `outputTimestamp` guarantee bit-for-bit identical JARs on every machine?

**Answer:** No. JDK, plugins, resources, line endings, and generated inputs also matter; independent rebuild verification is required.

**Exercise 16.** Why do changes to Wrapper files require code review?

**Answer:** Launcher scripts execute before Maven goals and can affect CI security.

**Exercise 17.** When the IDE's Maven version differs from the CLI, should you edit the POM to match the IDE or configure the IDE?

**Answer:** Align the IDE Maven runner/JDK/settings with the project Wrapper baseline; never turn the POM into a laptop-specific config.

**Exercise 18.** If CI uses a Maven cache, do we still need source provenance?

**Answer:** Yes. Caching optimizes speed; it does not authenticate artifact origin.

**Exercise 19.** Why isn't `./mvnw -o` a valid fix for a broken proxy?

**Answer:** If artifacts or the Maven distro are missing from the cache, offline mode fails; fix and provision networking and mirrors properly.

**Exercise 20.** What does `-pl :app -am` do in a reactor?

**Answer:** Selects the `app` module and the upstream modules `app` depends on within the reactor; it does not prove the full reactor passes.

## 14. Production Adoption Checklist

- [ ] Repo root contains committed and reviewed `mvnw`, `mvnw.cmd`, and Wrapper properties.
- [ ] Maven version is explicitly pinned, not relying on Maven on `PATH`.
- [ ] Wrapper distribution HTTPS source is approved, with checksums verified where needed.
- [ ] Maven Wrapper scripts are executable/working on Linux and Windows as required.
- [ ] JDK version is provisioned in developer setups and CI.
- [ ] Enforcer rules enforce realistic Maven/JDK ranges.
- [ ] Compiler `release` targets the minimum supported Java API/runtime.
- [ ] Plugins and critical dependencies have pinned versions.
- [ ] `.mvn/maven.config` puts one argument per line for Maven 3.9.x.
- [ ] `.mvn/jvm.config` contains valid JVM flags with no user-specific paths.
- [ ] No secrets, local `settings.xml`, or hardcoded `toolchains.xml` committed.
- [ ] CI has an approved mirror/repository manager with source controls.
- [ ] CI uses `-B`, `-ntp`, timeouts, and preserves exit codes.
- [ ] No `-fn` or skipped tests in required gates.
- [ ] Unit tests and actual outputs are verified on the minimum supported JDK.
- [ ] No system-scope or absolute file dependencies exist.
- [ ] IDE import/sync uses Maven/JDK matching the Wrapper baseline.
- [ ] Local caches are never used to mask artifacts missing from remotes.
- [ ] Timestamps, encoding, locale, and timezone are controlled when reproducibility is needed.
- [ ] CI artifact logs contain no secrets and include build provenance.
- [ ] Bootstrapping on clean Windows/Linux runners is tested as needed.
- [ ] Releases are never published solely on a local `BUILD SUCCESS`; QA and approval are required.

## 15. Official Documentation

- [Apache Maven Wrapper](https://maven.apache.org/tools/wrapper/): creating and running `mvnw`/`mvnw.cmd`, types, checksums.
- [Apache Maven Wrapper Plugin — wrapper:wrapper](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/wrapper-mojo.html): `-Dmaven`, `-Dtype`, distribution URL.
- [Apache Maven Wrapper Plugin — Usage](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/usage.html): four distribution strategies.
- [Maven Wrapper Distribution](https://maven.apache.org/tools/wrapper/maven-wrapper-distribution/): components of Wrapper types.
- [Configuring Apache Maven](https://maven.apache.org/configure.html): `MAVEN_OPTS`, `MAVEN_ARGS`, `maven.config`, `jvm.config`, and version rules.
- [Maven CLI Options Reference](https://maven.apache.org/ref/3-LATEST/maven-embedder/cli.html): `-B`, `-ntp`, `-o`, `-s`, `-fae`, `-fn`.
- [Maven Settings Reference](https://maven.apache.org/settings.html): settings, mirrors, servers, profiles.
- [Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html): `mirrorOf` and repository managers.
- [Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html): JDK requirements in POM and local `toolchains.xml`.
- [Maven Enforcer — requireMavenVersion](https://maven.apache.org/enforcer/enforcer-rules/requireMavenVersion.html): Maven version rules.
- [Maven Enforcer — requireJavaVersion](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html): JDK runtime rules.
- [Maven Compiler Plugin — Setting release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html): targeting Java APIs/bytecode.
- [Configuring Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html): `outputTimestamp`, comparing builds.
- [Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): compile/test/verify/install/deploy.
- [Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor semantics.
