# Synchronizing JDK, Maven, Settings, and Profiles Between IDE and Terminal

## 1. Why Do the IDE and Terminal Build Differently with the Same `pom.xml`?

In a Java project using Maven, a common scenario is that the terminal runs `mvn clean verify` successfully while the IDE reports import errors, uses the wrong JDK, fails to download a dependency, or a test only breaks when launched via the IDE's Run button. The reverse also happens: the IDE is green while CI is red, even though all three environments open the exact same `pom.xml`.

The root cause usually lies not in the Java source code, but in the **Maven execution context**:

- **JDK running Maven**: the JVM that starts Maven, affecting plugins, TLS, system properties, and JDK-based profile activation rules.
- **Compiler JDK**: the actual JDK/`javac` used by the Compiler Plugin or Maven Toolchains.
- **JDK running tests and the app**: may differ from the importer, compiler, and Maven runner JDKs.
- **Maven version**: system Maven, the version bundled with the IDE, or the Maven Wrapper in the repository.
- **Maven settings**: user/global `settings.xml`, mirrors, repositories, proxies, server credentials, offline mode, and local repository.
- **Maven profiles**: activated via `-P`, `settings.xml`, JDK, OS, properties, environment, file existence, or `activeByDefault`.
- **Maven command-line and JVM options**: `.mvn/maven.config`, `.mvn/jvm.config`, `MAVEN_OPTS`, `MAVEN_ARGS`, and Run Configuration-specific `-D...` flags.
- **Working directory and scope**: aggregator root versus a child module; Maven Runner build versus native IDE compilation/Run.

The goal is not to force every machine to have identical absolute paths, but to ensure **the parameters that affect builds and tests are identical per project policy**, while documenting permissible differences: JDK paths, local Maven cache locations, repository accounts, and machine-specific settings.

In this lesson, we use **Java 17, Maven 3.9.x**, a single-module Maven project, two profiles `local`/`ci`, a Maven-filtered resource, and four JUnit 5 tests. The lab verifies that **the IDE Maven Runner, terminal, and CI** select the intended profile rather than relying on a generic `BUILD SUCCESS` status.

## 2. Comparison Matrix Before Changing Configuration

| Component | Where does the terminal usually get it? | What might the IDE use differently? | Verification |
| --- | --- | --- | --- |
| JDK running Maven | `JAVA_HOME`, PATH, launcher | JDK for importer / Maven runner JRE | `mvn -version` in both contexts |
| Compiler JDK | Maven runtime JDK or Toolchain | Project SDK / native IDE compiler | Compiler release, Toolchains logs, test bytecode |
| JDK running tests | Surefire JVM/toolchain | Native JUnit Run Configuration JRE | Distinguish Maven test vs. native JUnit runner |
| Maven binary | `mvn` on PATH or `./mvnw` | Bundled Maven / Custom Maven / Wrapper | `mvn -version`, IDE Maven home |
| User settings | `${user.home}/.m2/settings.xml` or `-s` | Separate user settings file override | Safe `help:effective-settings` |
| Global settings | `${maven.home}/conf/settings.xml` or `-gs` | Global settings of the IDE's selected Maven | Maven home + effective settings |
| Local repository | Default or `-Dmaven.repo.local` | Local repository override | Actual path, dependency tree |
| Active profiles | `-P`, settings, activation | Ticked IDE Profiles, runner options | `help:active-profiles` |
| Maven CLI flags | Shell, `MAVEN_ARGS`, `.mvn/maven.config` | Different IDE runner options | Exact Maven command executed |
| Maven JVM flags | `MAVEN_OPTS`, `.mvn/jvm.config` | Importer/runner VM options | JVM logs, system properties |
| Dependency resolution | settings, mirrors, repos, offline | Different cache, different proxy, offline toggle | Dependency tree and transfer logs |
| Build goal | `clean verify`, `test`, `package` | Native Build Project or a different goal | Run the exact same Maven goals before comparing |

**Do not equate "Project SDK = JDK running Maven."** An IDE can use JDK 17 for Java code analysis while using JVM 21 to run Maven; the compiler may still emit Java 17 bytecode thanks to `maven.compiler.release=17`. If a plugin has a different JDK constraint, the two builds can still diverge.

## 3. Four Kinds of Java Versions to Distinguish

### 3.1. JDK Running Maven

Commands from the terminal:

```bash
java -version
javac -version
mvn -version
```

`java -version` shows the `java` executable found by the shell; `javac -version` shows the compiler on PATH; while **`mvn -version` displays the Java version and Java home of the JVM actually running Maven**. This is the most important evidence when comparing the terminal with the Maven Runner.

If `java -version` reports 17 while `mvn -version` reports 21, `JAVA_HOME` and PATH likely disagree. Conversely, `javac -version` reporting 21 while Maven runs on JDK 17 can also happen.

### 3.2. JDK Used to Compile

In the POM:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

When Maven Compiler Plugin supports `--release`, this setting selects Java 17 as the target language/API. It **does not download a JDK 17**, does not mean Maven is running on JDK 17, and does not set the JRE for the IDE's Run button. If `javac` is too old to support release 17, the build still fails.

### 3.3. JDK Running Unit Tests

The Maven Surefire Plugin runs tests using the Java chosen by Maven or the test fork configuration. Maven Toolchains and Surefire-specific options can change the JVM used for tests. In an IDE, clicking Run on a test class may launch the **IDE JUnit runner**, bypassing Surefire and missing Maven profiles/system properties.

Therefore, distinguish two forms of evidence:

- `./mvnw -Pci ... test` runs **Maven Surefire**.
- Clicking Run next to `@Test` runs the **IDE test runner** unless the IDE is configured to delegate build/test to Maven.

Do not take a native IDE JUnit PASS as proof that a Maven profile was activated.

### 3.4. JDK Running the Application

A Run Configuration can pick its own JRE, separate from the compiler and Maven. An app compiled for release 17 can still fail at runtime with `UnsupportedClassVersionError` if run under JRE 11.

When debugging errors, specify the **Maven / compiler / test / application** JDK explicitly, rather than vaguely saying "the project uses Java 17."

## 4. Synchronizing the Maven Binary with the Maven Wrapper

A shell might invoke Maven 3.9.x while an IDE uses a different bundled Maven version; behavior of Maven core, the plugin resolver, the model builder, and profile activation can differ.

The Maven Wrapper provides commands stored in the repository:

```bash
./mvnw -version
./mvnw -B clean verify
```

On Windows PowerShell:

```powershell
.\mvnw.cmd -version
.\mvnw.cmd -B clean verify
```

The Wrapper enforces the **pinned Maven distribution** in `.mvn/wrapper/maven-wrapper.properties`. It does not automatically install an appropriate JDK on every machine, nor does it synchronize `settings.xml`, environment variables, or the local repository. Those must be configured separately.

### 4.1. Initialize the Wrapper Once and Review in Git

For example, when a project does not yet have a Wrapper and system Maven is installed:

```bash
mvn -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.2:wrapper -Dmaven=3.9.9
```

This is a **project setup** command; run it once per procedure, review the generated files, and commit the necessary Wrapper components. Maven 3.9.9 in the example is a **pinned version for learning**, not a claim that it is the latest release.

Once the Wrapper is present, terminal, IDE, and CI should all select **Maven Wrapper**, rather than each environment using a different bundled/system Maven. Use `./mvnw -version` as the reference check.

### 4.2. What to Check When the Wrapper Fails

- Are the Wrapper scripts `mvnw`, `mvnw.cmd`, and `.mvn/wrapper/maven-wrapper.properties` all present in the checkout?
- Does the Unix script have execute permission? If the repository did not preserve the file mode, fix it properly in Git.
- Does `distributionUrl` use HTTPS/a trusted source and pass through firewalls/proxies?
- Do mirror/settings allow downloading the Maven distribution and plugins?
- Did the IDE actually select the Wrapper, or did it detect it while still using a different Maven home?
- Does `./mvnw -version` print the pinned Maven version?
- The Maven Wrapper does not turn `JAVA_HOME` into JDK 17; check `Java home` separately.

Do not bypass checksums or disable TLS verification/repository security just to debug Wrapper downloads. Organizations may require downloading through an approved artifact mirror.

## 5. Maven Settings: Two Source Files and Override Precedence

Per Apache Maven, common settings locations are:

```text
${maven.home}/conf/settings.xml        global settings
${user.home}/.m2/settings.xml         user settings
```

Maven merges settings from both levels, with **user settings taking precedence** on conflicting values. When an IDE uses a different Maven home, it may also pick up **different global settings**. IDEs also allow overriding the **user settings file** and **local repository**, so the same user account can still resolve dependencies differently.

Use the CLI when an environment-specific settings file is provided:

```bash
./mvnw -s /path/to/approved-settings.xml -B clean verify
```

On Windows PowerShell:

```powershell
.\mvnw.cmd -s 'C:\path\to\approved-settings.xml' -B clean verify
```

Paths `/path/to/...` and `C:\path\to\...` are **environment path placeholders** and must be replaced with real files. Never commit a settings file containing credentials to the repository.

### 5.1. What Can Settings Configure?

| Element | Role |
| --- | --- |
| `<localRepository>` | Where artifacts are cached/downloaded |
| `<servers>` | Credentials and server config keyed by ID |
| `<mirrors>` | Mirror/proxy repository destinations |
| `<proxies>` | Network proxies used by Maven |
| `<profiles>` | Properties, repositories, pluginRepositories, and activation permitted in settings |
| `<activeProfiles>` | Profile IDs enabled by default in settings |
| `<offline>` | Maven offline state |
| `<pluginGroups>` | Plugin groups used when invoking goals by prefix |

Settings profiles **do not have the full capabilities of POM build profiles**: do not put build plugin/execution configurations directly into settings as if it were a POM. Core configurations like Maven Compiler Plugin, resource filtering, and test configuration belong in the project `pom.xml`.

### 5.2. Secret-Free Mirror Example

An **illustrative-only** settings snippet:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <mirrors>
        <mirror>
            <id>approved-cache</id>
            <mirrorOf>central</mirrorOf>
            <url>https://repo.example.invalid/maven/public</url>
        </mirror>
    </mirrors>
</settings>
```

The domain `example.invalid` is **not a real repository**. Using it as-is will cause dependency download failures; only replace the URL when your organization provides a valid mirror. Never embed usernames/passwords/tokens in a POM or shared example.

If the IDE uses settings containing a corporate mirror while the terminal uses defaults, the terminal may hit 401/403, PKIX/TLS errors, timeouts, or fetch different artifacts. In that case, editing `pom.xml` is usually **not the right fix**.

### 5.3. Local Repository Is Not a Remote Repository

The default Maven local repository is `${user.home}/.m2/repository`. You can specify a path for verification:

```bash
./mvnw -Dmaven.repo.local=/path/to/qa-m2 -B clean verify
```

This changes the local cache location; it **does not** alter GAV coordinates or automatically add a remote repository. Different IDE local repository overrides vs. terminal `-Dmaven.repo.local` can explain why one side already has a cached dependency while the other must download it.

Do not delete all of `~/.m2` just to fix an IDE import error. Compare versions, repo paths, mirrors, and POM first; only purge specific cached artifacts when backed by evidence and proper permissions.

## 6. Inspecting Effective Settings Without Exposing Credentials

The Maven Help Plugin supports `effective-settings` to display settings after merging global and user configs. For example:

```bash
./mvnw -B org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-settings -DshowPasswords=false
```

`showPasswords=false` is the default for that goal in this plugin. **Do not use `-DshowPasswords=true` in CI or shared logs.** Even with passwords hidden, effective settings may still expose internal URLs, hostnames, repository paths, usernames, or other sensitive details; review before uploading or attaching to tickets.

To compare the IDE with the terminal:

1. Check the Maven home and user settings file selected in the IDE.
2. Check `mvn -version`/Wrapper version and global settings belonging to that Maven home.
3. Run the exact `effective-settings` goal inside the **IDE Maven Runner**, not just in the IDE terminal.
4. Compare mirror IDs, repository URLs, offline flag, and local repository.
5. Do not compare secret contents between files by printing plaintext to chat/logs.

If the CLI uses a custom `-s`, every comparison command must pass the same flag; forgetting it causes `help:effective-settings` to report something different from the failing build.

## 7. Where Do Maven Profiles Live and How Are They Activated?

Maven profiles can be defined in the project `pom.xml`, user settings, or global settings. They are activated through several mechanisms:

- Explicitly with `-PprofileId`.
- The `<activeProfiles>` list in settings.
- `activeByDefault` in the POM.
- Conditions on JDK, OS, system/user properties, environment variables, packaging, or file existence depending on plugin/Maven version.

Illustrative commands:

```bash
./mvnw -Plocal clean verify
./mvnw -Pci clean verify
```

If each profile alters dependencies, resource filtering, or compiler options, the two commands can produce different artifacts from the exact same Java source.

### 7.1. `activeByDefault` Can Cause Subtle Divergence

When a profile in the POM uses:

```xml
<activation>
    <activeByDefault>true</activeByDefault>
</activation>
```

it is typically only active if **no other profile in the same POM is activated**. If the IDE enables `ci` while the terminal enables nothing, a default profile may be deactivated and properties/dependencies shift.

This lab **does not** use `activeByDefault`. Instead, it always requires explicit `-Plocal` or `-Pci`; when no profile is selected, the value defaults to `unselected` so tests catch the omission.

### 7.2. Same Profile ID in Settings and POM

Profile activation is evaluated per model container; a profile in settings and a profile in the POM cannot simply be treated as a single "global profile object." Properties can also be affected by precedence between user/CLI/POM/profile levels. Therefore, avoid reusing the same profile ID with different meanings in settings and POM; inspect the actual **active profile list and effective POM**.

### 7.3. Environment-Based Profiles Can Be Surprising

Example POM profile fragment:

```xml
<activation>
    <property>
        <name>env.BUILD_FLAVOR</name>
        <value>ci</value>
    </property>
</activation>
```

If the CI process has `BUILD_FLAVOR=ci`, Maven activates the profile. An IDE launched before that environment variable was updated might **not** see the variable in its process environment.

The snippet above is **only an activation fragment**, not a complete POM. For reproducible builds, pass `-Pci` and required user properties explicitly rather than relying on incidental machine environment variables.

## 8. Checking Active Profiles and Effective POM

Three essential commands:

```bash
./mvnw -B org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
./mvnw -B org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
./mvnw -B org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=maven.compiler.release -q -DforceStdout
```

When inspecting a specific profile:

```bash
./mvnw -Plocal -B org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
./mvnw -Pci -B org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
```

`active-profiles` shows which profiles are active in that context; `effective-pom` shows the project model after inheritance, profiles, and configurations are applied. The `evaluate` command prints a Maven expression/property in the project, though it does not prove which JVM is running Maven if the expression is only the compiler release.

**Do not run `mvn help:active-profiles` in the IDE terminal and assume the IDE's Maven Runner uses the same settings.** The integrated terminal is a shell; the IDE's Maven import/build runner may use a separate Maven binary, JDK, settings file, or profiles.

### 8.1. Recording Reports from Maven Commands Without Leaking Secrets

A concise comparison template:

```text
Field                      IDE Maven Runner       Terminal
Maven version              ...                    ...
Java home (Maven runtime)  ...                    ...
User settings path         ...                    ...
Global Maven home          ...                    ...
Local repository           ...                    ...
Active Maven profiles      ...                    ...
compiler.release           ...                    ...
Dependency resolution      ...                    ...
Test count/result          ...                    ...
```

Fill in **actual verified values** from each environment. Never commit an effective-settings output containing credentials or internal addresses if the document will be public.

## 9. `.mvn/maven.config` and `.mvn/jvm.config`: Different Purposes

When a project uses Maven 3.9.x, shared CLI flags can be stored in `.mvn/maven.config`:

```text
--no-transfer-progress
--fail-at-end
```

**Maven 3.9.0+ requires each argument in `.mvn/maven.config` to be on its own line.** Starting in Maven 3.9.3, `#` lines can be treated as comments in this file; do not assume that holds for older Maven versions.

`.mvn/jvm.config` holds **JVM startup options** for the Maven launcher, for example:

```text
-Xmx768m
-Dfile.encoding=UTF-8
```

Do not put `-Xmx768m` in `.mvn/maven.config` and do not put `-Pci` in `.mvn/jvm.config`: the first file holds Maven CLI args, and the second holds JVM args.

Both can be committed to Git if they **contain no secrets or personal absolute paths** and everyone agrees on the defaults.

### 9.1. Why Not Commit `-Pci` as a Default Profile?

If `.mvn/maven.config` contains `-Pci`, the terminal automatically activates the CI profile for every command. The IDE might have a "Use settings from .mvn/maven.config" toggle or handle imports differently, making it hard to tell why profiles diverge.

In this lab, keep `.mvn/maven.config` **limited to harmless flags**, and choose `-Plocal` or `-Pci` explicitly in both the IDE and terminal.

### 9.2. `MAVEN_OPTS`, `MAVEN_ARGS`, `JAVA_TOOL_OPTIONS`

- `MAVEN_OPTS`: JVM options when the Maven launcher starts the JVM, e.g., `-Xmx1g`.
- `MAVEN_ARGS`: since Maven 3.9.0, prepends Maven CLI args before user-supplied arguments.
- `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS`: applied by the Java launcher/JVM itself, affecting many Java processes beyond Maven.
- `.mvn/jvm.config`: per-project JVM options passed via the Maven launcher.

A terminal with `MAVEN_ARGS=-Pci` while the IDE process did not inherit that variable can cause profile divergence. An IDE launched from a desktop icon typically does not pick up environment variables set later in a new shell. Before comparing profiles, inspect the environment of **the process actually executing Maven**.

Do not dump the entire environment into tickets since it may contain tokens/secrets. Inspect only relevant variables and redact before sharing.

## 10. Hands-On Java 17 Project: Catching Profile Mismatches with Tests

The project has a single-module POM, two Maven profiles, a filtered resource, and four JUnit 5 test cases.

Structure:

```text
env-parity-lab/
├── pom.xml
├── .mvn/
│   ├── maven.config
│   └── jvm.config
├── src/
│   ├── main/
│   │   ├── java/dev/parity/
│   │   │   ├── BuildInfo.java
│   │   │   └── Main.java
│   │   └── resources/build-info.properties
│   └── test/java/dev/parity/
│       ├── BuildInfoTest.java
│       └── MainTest.java
└── target/                     (generated after Maven build)
```

**Note:** Wrapper files are not pre-created in this layout. After running the wrapper goal in section 4, `mvnw`, `mvnw.cmd`, and `.mvn/wrapper/...` are added. If you haven't created the Wrapper yet, substitute `mvn` for `./mvnw` in the lab commands. For long-term parity, review and commit the Wrapper per policy.

In this demo, the POM enforces Maven 3.9.x and JDK 17 for the **JVM running Maven** via the Enforcer Plugin. Section 19 on Toolchains later explains an alternative design when the Maven runtime and compiler JDK are allowed to differ.

## 11. Complete POM: Pinning Toolchain Requirements, Resource Filtering, Surefire, and Profiles

File `env-parity-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.parity</groupId>
    <artifactId>env-parity-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <demo.active.profile>unselected</demo.active.profile>
        <expectedFlavor>UNSET</expectedFlavor>
    </properties>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
                <includes>
                    <include>build-info.properties</include>
                </includes>
            </resource>
        </resources>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <expectedFlavor>${expectedFlavor}</expectedFlavor>
                    </systemPropertyVariables>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.5.0</version>
                <executions>
                    <execution>
                        <id>check-maven-and-jdk</id>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireJavaVersion>
                                    <version>[17,18)</version>
                                </requireJavaVersion>
                                <requireMavenVersion>
                                    <version>[3.9,4.0)</version>
                                </requireMavenVersion>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>local</id>
            <properties>
                <demo.active.profile>local</demo.active.profile>
            </properties>
        </profile>
        <profile>
            <id>ci</id>
            <properties>
                <demo.active.profile>ci</demo.active.profile>
            </properties>
        </profile>
    </profiles>
</project>
```

**Notable technical details:**

1. `demo.active.profile=unselected` in default properties makes an omitted profile immediately detectable.
2. The `local` or `ci` profile overrides this property when enabled.
3. Resource filtering replaces `${demo.active.profile}` with the effective profile value during `process-resources`.
4. Surefire passes an **independent `expectedFlavor` from the command** to the test JVM so tests can compare the CI/developer expectation against the filtered resource. This detects IDE/CLI profile mismatches.
5. `expectedFlavor=UNSET` is a sentinel; if `-DexpectedFlavor=...` is omitted, tests fail intentionally, preventing a false green build.
6. Enforcer `requireJavaVersion [17,18)` requires the Maven JVM to run Java 17.x; `requireMavenVersion [3.9,4.0)` requires Maven 3.9.x. If you use Java 21 for the Maven runtime even with compiler release 17, the demo **intentionally fails** to demonstrate the distinction.
7. Plugin versions are pinned in the POM so IDE, terminal, and CI do not silently pick different default plugin versions.
8. Enforcer `enforce` binds to phase `validate` by default when no other phase is specified, so environment errors fail fast before compilation.
9. Toolchains are not used in the demo POM; if you need the Maven runtime JDK to differ from the compile JDK, see section 19 and adjust the Enforcer policy.
10. There are no repository credentials, absolute paths, corporate environments, or real URLs in the POM.

Do not treat `${project.version}` or `${maven.compiler.release}` as shell variables; they are **Maven model properties** expanded when Maven processes the POM/resources.

## 12. Maven-Filtered Resource: `build-info.properties`

File `src/main/resources/build-info.properties`:

```properties
profile=${demo.active.profile}
java.target=${maven.compiler.release}
artifact=${project.groupId}:${project.artifactId}:${project.version}
```

After:

```bash
mvn -Plocal -DexpectedFlavor=local clean verify
```

if the build succeeds, the filtered file is at `target/classes/build-info.properties` with expected contents:

```properties
profile=local
java.target=17
artifact=dev.parity:env-parity-lab:1.0.0
```

After:

```bash
mvn -Pci -DexpectedFlavor=ci clean verify
```

the file at the same path in the build output contains:

```properties
profile=ci
java.target=17
artifact=dev.parity:env-parity-lab:1.0.0
```

These are **two expected outputs from two separate build runs**. In practice, inspect the file after each command. You need `clean` or a clear resource-processing policy to avoid reading stale output from a prior run.

If the IDE only runs its native Java compiler without Maven resource filtering, the file may still contain literal `${demo.active.profile}`. When verifying a Maven build, run the **Maven goal inside the IDE** rather than running native Build Project and assuming filtering ran.

## 13. Java 17 Model Reading the Resource: `BuildInfo.java`

File `src/main/java/dev/parity/BuildInfo.java`:

```java
package dev.parity;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public record BuildInfo(
        String profile, String javaTarget, String artifact) {

    public static BuildInfo load() throws IOException {
        try (InputStream input = BuildInfo.class.getResourceAsStream(
                "/build-info.properties")) {
            if (input == null) {
                throw new IOException("Missing build-info.properties");
            }
            Properties properties = new Properties();
            properties.load(input);
            return new BuildInfo(
                    properties.getProperty("profile"),
                    properties.getProperty("java.target"),
                    properties.getProperty("artifact"));
        }
    }
}
```

This is a **Java 17 record** whose constructor and accessors are generated by the Java compiler. `Properties.load(InputStream)` is suitable because all filtered values in the example use ASCII. If real resources contain Unicode characters outside Latin-1, store them with proper encoding and consider using a UTF-8 `Reader` instead of the `Properties.load(InputStream)` default.

`BuildInfo.load()` does not know whether the IDE or terminal ran Maven. It only reads **the resource bytes packaged onto the classpath**; this is precisely what lets tests detect which profile Maven selected in the build output.

## 14. `Main.java` and Expected Stdout

File `src/main/java/dev/parity/Main.java`:

```java
package dev.parity;

import java.io.IOException;

public final class Main {
    private Main() {
    }

    public static String description() throws IOException {
        BuildInfo info = BuildInfo.load();
        return "Profile=" + info.profile()
                + ";JDK=" + info.javaTarget()
                + ";Artifact=" + info.artifact();
    }

    public static void main(String[] args) throws IOException {
        System.out.println(description());
    }
}
```

With the `local` profile:

```text
Profile=local;JDK=17;Artifact=dev.parity:env-parity-lab:1.0.0
```

With the `ci` profile:

```text
Profile=ci;JDK=17;Artifact=dev.parity:env-parity-lab:1.0.0
```

This is the stdout **of Java Main alone**, not the full Maven log. The `JDK=17` string here is the **filtered `maven.compiler.release`**, not proof that runtime `java.home` points to JDK 17. Enforcer and `mvn -version` verify the JVM running Maven.

### 14.1. Running Main After a Maven Build

From the project root, after `mvn ... clean verify`:

```bash
java -cp target/classes dev.parity.Main
```

The project uses only the Java standard library at runtime, so no external JARs are needed on the classpath. Output depends on the profile selected in **the most recent build**. If you just built `ci`, `java -cp` will read `profile=ci`.

Running `java -cp` does not start Maven, does not activate a Maven profile, and does not regenerate filtered resources. When switching profiles, run Maven `process-resources`/build first before running Main.

## 15. JUnit Jupiter Tests Detecting Profile Mismatches and Build Config

File `src/test/java/dev/parity/BuildInfoTest.java`:

```java
package dev.parity;

import java.io.IOException;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class BuildInfoTest {

    @Test
    void matchesProfileExpectedByCaller() throws IOException {
        String expected = System.getProperty("expectedFlavor");
        assertNotNull(expected,
                "Pass -DexpectedFlavor=local or -DexpectedFlavor=ci");
        assertTrue(Set.of("local", "ci").contains(expected),
                "A concrete expected profile is required");
        assertEquals(expected, BuildInfo.load().profile());
    }

    @Test
    void recordsJavaTarget() throws IOException {
        assertEquals("17", BuildInfo.load().javaTarget());
    }

    @Test
    void recordsProjectCoordinates() throws IOException {
        assertEquals("dev.parity:env-parity-lab:1.0.0",
                     BuildInfo.load().artifact());
    }
}
```

File `src/test/java/dev/parity/MainTest.java`:

```java
package dev.parity;

import java.io.IOException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MainTest {

    @Test
    void describesTheChosenBuildProfile() throws IOException {
        String expected = System.getProperty("expectedFlavor");
        assertEquals(
                "Profile=" + expected
                    + ";JDK=17;Artifact=dev.parity:env-parity-lab:1.0.0",
                Main.description());
    }
}
```

Total **4 tests** across two test classes:

- `matchesProfileExpectedByCaller`: compares the Maven-filtered profile against the caller's **independent** expectation.
- `recordsJavaTarget`: resource records target 17.
- `recordsProjectCoordinates`: resource has the correct GAV.
- `describesTheChosenBuildProfile`: API output matches the expected profile.

If the terminal runs `-Pci -DexpectedFlavor=ci` while the IDE runs `-Plocal -DexpectedFlavor=ci`, the test will **fail** because the resource carries `local` while the expectation is `ci`. This turns a profile mismatch into clear QA evidence.

**Note on the native IDE JUnit runner:** it may bypass Surefire and omit `systemPropertyVariables` from the POM. To test this condition properly, run the **Maven test goal** from the Maven tool window/runner. The native runner must be configured with its own system property if you intentionally want an additional comparison.

## 16. Running Both Profiles and Verifying Results

If the project has the Wrapper and uses JDK 17:

```bash
./mvnw -version
./mvnw -B -Plocal -DexpectedFlavor=local clean verify
./mvnw -B -Pci -DexpectedFlavor=ci clean verify
```

If you do not have the Wrapper yet, you can use system `mvn` during practice, provided its version is within `[3.9,4.0)` and the JDK is within `[17,18)` to pass Enforcer.

On Windows PowerShell:

```powershell
.\mvnw.cmd -version
.\mvnw.cmd -B -Plocal -DexpectedFlavor=local clean verify
if ($LASTEXITCODE -ne 0) { throw 'local verification failed' }
.\mvnw.cmd -B -Pci -DexpectedFlavor=ci clean verify
if ($LASTEXITCODE -ne 0) { throw 'ci verification failed' }
```

Expected test summary for each run:

```text
BuildInfoTest: 3 tests
MainTest:      1 test
----------------------
Total:         4 tests
Failures:      0
Errors:        0
Skipped:       0
```

This output is **not a fixed verbatim Surefire log**; inspect the files at:

```text
target/surefire-reports/TEST-dev.parity.BuildInfoTest.xml
target/surefire-reports/TEST-dev.parity.MainTest.xml
```

Because `clean` runs before each profile, the reports belong to the current run, reducing the risk of stale files. The total test executions across **two separate commands** is 4 + 4, though **each build has 4 tests**, not a single Maven run of 8 tests.

### 16.1. Testing a Profile Mismatch Error

```bash
./mvnw -B -Plocal -DexpectedFlavor=ci clean test
```

Expect `BuildInfoTest.matchesProfileExpectedByCaller` and `MainTest.describesTheChosenBuildProfile` to **fail intentionally**, because the resource `profile=local` differs from expected `ci`. Maven must return a non-zero exit code if Surefire is working properly.

Do not "fix" the test by removing assertions when verifying parity. Adjust the Maven profile or expected parameter so both reflect the same workflow.

### 16.2. Testing a Missing Profile

```bash
./mvnw -B clean test
```

The POM defaults `demo.active.profile=unselected` and `expectedFlavor=UNSET`, so `matchesProfileExpectedByCaller` fails by design. This lab **intentionally has no default profile** so forgetting `-P` is caught instead of silently picking an arbitrary environment.

### 16.3. Testing Wrong Java/Maven Versions

If the IDE Maven Runner executes Maven under JDK 21 while Enforcer requires JDK 17, the build fails at `validate` before unit tests. If you use Maven 4 when `[3.9,4.0)` is required, it also fails intentionally.

This is a **demo policy**, not a claim that every project must run Maven 3.9/Java 17. For a system requiring Maven 4 or JDK 21, update the policy via review and keep the test matrix consistent.

## 17. Comparing in IntelliJ IDEA

IntelliJ has multiple Maven/JDK options that do not necessarily align with Project SDK. Menu names may vary slightly by IDEA version, but key settings are usually under **Settings/Preferences → Build, Execution, Deployment → Build Tools → Maven**.

### 17.1. Choosing the Right Maven Home

In Maven settings, check **Maven home path**:

- Maven Wrapper from `.mvn/wrapper/maven-wrapper.properties` (preferred when the project has a verified Wrapper).
- Custom Maven installation matching the approved version.
- Bundled Maven only if its version actually matches policy.

Do not rely on `mvn -version` in the integrated terminal to conclude the IDE Maven Runner's Maven home is right; the terminal may pick Maven from the shell's PATH.

### 17.2. Distinguishing Project SDK / Importer JDK / Maven Runner JRE

Check:

1. **Project SDK** in Project Structure.
2. **JDK for importer** under Maven Importing: the JDK used when importing/resolving the Maven project.
3. **JRE for Maven Runner**: the JDK used when running Maven goals from the IDE.
4. **JRE for Java/Unit Test Run Configurations**: the JDK used when running native apps/tests, which can differ from the Runner.

For the demo POM, select JDK 17 for **Maven Runner** to pass Enforcer; importer and Project SDK should also be set appropriately for Java 17; if you want to compare native tests as well, set the Run Configuration to Java 17 and pass the matching expected property.

### 17.3. Synchronizing User Settings, Local Repo, and Maven Config

In Maven settings, find **User settings file** and **Local repository**. If the terminal uses `-s /path/to/approved-settings.xml`, IDEA must use the same file or an approved equivalent; if there is a local repository override, note the difference.

Check the **Use settings from `.mvn/maven.config`** option if your IDE version offers it. Do not assume every IDE version applies `.mvn` options identically to the terminal.

### 17.4. Enabling the Right Maven Profile and Running Maven Goals

In the Maven tool window, select/check the `local` or `ci` profile (depending on IntelliJ version). Then run the Maven command via the Runner with the user property:

```text
-Pci -DexpectedFlavor=ci clean verify
```

or:

```text
-Plocal -DexpectedFlavor=local clean verify
```

Read the **Maven Runner** console output, verifying Maven/Java versions, active profiles, and the Surefire test summary. If the IDE enables a profile via checkbox while the command also specifies `-P`, avoid accidentally enabling two profiles that set the same property; for clean QA, use a single clear source of profile control.

### 17.5. Reimport/Reload After Changing POM/Settings

After changing settings, active profiles, dependencies, or JDK, trigger **Reload/Reimport Maven Projects** in the IDE so the dependency model stays synchronized. Sometimes IDE indexes retain stale state; do not wipe IDE caches before checking Maven goals and reimporting.

If native IDE Run passes while Maven Runner fails, inspect runner/profiles/settings differences first. If Maven Runner passes while the editor still shows import errors, check the importer JDK, Maven reload, and project modules/content roots.

## 18. Eclipse/m2e, VS Code, and Other IDEs

Other IDEs have the same synchronization points under different menu names:

### 18.1. Eclipse with m2e

- Check Maven Installations: whether external/wrapper Maven is supported or embedded Maven is used.
- Check Maven User Settings, global settings, local repository, and active profiles.
- Check Installed JREs, Project JRE/JDK, and Java Compiler compliance.
- Run **Maven Build** with `-Plocal`/`-Pci` and `-DexpectedFlavor` selected, not just Project → Build.
- Use **Maven → Update Project** whenever POM/profiles/settings change.

m2e has its own lifecycle mappings; an IDE builder does not necessarily run every plugin execution identically to the Maven CLI. When discrepancies arise, reproduce the issue with the exact same Maven goals and JDK.

### 18.2. VS Code with Java/Maven Extensions

- Check the JDK configured for the Java extension/runtime and the JDK process executing Maven.
- Check the Maven executable/Wrapper used by the extension.
- Check user settings/repository/profiles passed by Maven tasks.
- Run Maven goals from the Maven Explorer/tasks with the exact required flags.
- Do not assume the JDK used by the Java language server is the JDK running Maven without verifying.

Extension keys/settings can change across versions. Refer to the documentation of your installed extension version and `mvn -version`/Maven logs instead of hardcoding an unverified setting key.

## 19. Synchronizing JDK via Toolchains When Runtime and Compiler Differ

The POM sample in section 11 **deliberately forces Maven to run on Java 17** and compile for target 17. Some projects need Maven to run on JVM 21 while compiling code with JDK 17. In that case, Maven Toolchains is the official mechanism to select a JDK for toolchain-aware plugins.

### 19.1. Toolchain Concept

- The JVM running Maven can be one JDK.
- `maven-toolchains-plugin` selects a different JDK matching declared requirements.
- Compiler Plugin, Surefire, and certain other plugins can use the selected toolchain, depending on plugin/version and config.
- User-level `${user.home}/.m2/toolchains.xml` maps requirements to `jdkHome` on each machine.
- The toolchains file **does not** install a JDK or verify the machine has one installed; paths must be valid.

### 19.2. POM Toolchain Fragment

**This is an ALTERNATIVE approach** to the strict runtime JDK policy in the runnable POM; do not blindly add it to the demo and expect Enforcer to suddenly allow Java 21 to run Maven.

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
                <version>[17,18)</version>
            </jdk>
        </toolchains>
    </configuration>
</plugin>
```

A developer's toolchains file (substitute a real path):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>17</version>
        </provides>
        <configuration>
            <jdkHome>/path/to/jdk-17</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

JDK `version` can be declared as a full patch version like `17.0.x`; use the version range `[17,18)` in the requirement so it matches both `17` and patch releases of major 17 per Maven Toolchains documentation. If a vendor requirement is added, it must match the provided vendor metadata.

### 19.3. Enforcer and Toolchains Are Not the Same Mechanism

The runnable POM has:

```xml
<requireJavaVersion>
    <version>[17,18)</version>
</requireJavaVersion>
```

This rule checks **the Java running Maven**, and is not replaced by selecting Toolchains. If a project allows Maven runtime JDK 21 while compiling with JDK 17, you must **review the Enforcer rule**, ensure Compiler/Surefire use the right toolchain, and test on supported JDKs. Do not merely add a toolchain and ignore an Enforcer build failure.

### 19.4. Do Not Expose Personal Paths

`toolchains.xml` contains each machine's absolute JDK home path, so it is usually managed outside the project. The POM only declares requirements like Java 17. CI must install the corresponding JDK and provide a valid toolchain; never commit a single developer's local JDK paths.

## 20. Configuring CI to Use the Same Build Contract

CI must use the same version source and commands:

```bash
./mvnw -version
./mvnw -B -Pci -DexpectedFlavor=ci clean verify
```

If the Wrapper has not been created yet, use a CI-provisioned Maven 3.9.x, verifying against Enforcer and `mvn -version`. CI must install JDK 17, not merely set the compiler release.

A pipeline includes:

```text
Checkout the same commit
       |
       v
Install / select JDK 17 per build policy
       |
       v
Use the pinned Maven Wrapper
       |
       v
Provide user settings/mirror/credentials securely
       |
       v
./mvnw -version
       |
       v
./mvnw -B -Pci -DexpectedFlavor=ci clean verify
       |
       v
Read Surefire XML and expected 4 tests
       |
       v
Store artifacts/reports/provenance per policy
```

Do not commit a `settings.xml` containing passwords or use developer credentials in CI. Use CI secret management, limit log/debug verbosity, and avoid printing `help:effective-settings` output containing internal details unless necessary.

### 20.1. Comparing Evidence Across Terminal / IDE / CI

| Check | IDE Maven Runner | Terminal | CI |
| --- | --- | --- | --- |
| Maven distribution | Wrapper | Wrapper | Wrapper |
| Maven runtime JDK | 17 | 17 | 17 |
| Compiler release | 17 | 17 | 17 |
| Profile | `ci` or `local` per target | Same profile when comparing | `ci` |
| `expectedFlavor` | Same profile | Same profile | `ci` |
| Plugin versions | From POM | From POM | From POM |
| User settings | Provided file | Equivalent file | Secret-injected file |
| Repository mirror | Per policy | Per policy | Per policy |
| Unit tests | 4 expected | 4 expected | 4 expected |
| Resource `profile` | Matches chosen profile | Matches | `ci` |

The local repository path does not need to be string-identical across all three machines. For QA, what matters is that dependency artifact versions/bytes resolve consistently and repository policy is verifiable.

### 20.2. Saving Reports from the Same Build

Surefire reports:

```text
target/surefire-reports/TEST-dev.parity.BuildInfoTest.xml
target/surefire-reports/TEST-dev.parity.MainTest.xml
```

If Maven fails at Enforcer `validate` due to a wrong JDK/Maven, **no new test XMLs exist**. Do not mark tests as passing just because old files remain from a previous run. CI must record the exit code alongside the commit, Maven/JDK/profiles, and read the corresponding fresh reports.

## 21. When the IDE Is Green but the Terminal Is Red: Investigation Workflow

### Step 1. Reproduce the Exact Same Maven Goal

From the project root, run the command with the same profile and expected property:

```bash
./mvnw -B -Pci -DexpectedFlavor=ci clean verify
```

Run the exact same goal/options from the **IDE Maven Runner**, not just the IDE terminal or native Build Project.

### Step 2. Compare Versions

Check `mvn -version`/`mvnw -version` in the actual environments. If they differ:

- Maven runtime JDK?
- Maven distribution?
- Maven home/global settings?
- Compiler release/toolchain?
- Maven flags such as `MAVEN_ARGS`?

### Step 3. Compare Maven Settings

Check user settings path, mirrors, servers, proxies, local repository, and offline mode. For effective settings, keep `showPasswords=false` and review before sharing.

### Step 4. Compare Active Profiles

```bash
./mvnw -B -Pci org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
```

If the IDE activates two profiles or a different settings profile, project properties/repositories may be overridden.

### Step 5. Compare Effective POM / Resource Output

```bash
./mvnw -Pci -B org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
```

Read `target/classes/build-info.properties` after `clean verify`. If the profile is `ci` yet the resource says `local`, determine which profile the Maven runner selected or whether stale output/IDE-native filtering is involved.

### Step 6. Compare Dependency Tree and Test Runner

Run the exact Maven test goal in both contexts and compare fresh Surefire reports; do not run native JUnit on one side and Surefire on the other and treat the results as equivalent.

### Step 7. Fix the Root Cause, Not Just the Symptom

If the IDE misses a dependency due to a different mirror/settings, fix the Maven settings/IDE configuration rather than weakening repository security or arbitrarily editing the POM. If the Maven JDK differs, fix the Runner JRE or use Toolchains per policy. If only the IDE editor shows errors, reload the Maven project once the terminal build has proven the POM is valid.

## 22. Common Issues and Fixes

| Symptom | Common source of divergence | Where to check |
| --- | --- | --- |
| IDE compiles Java 17, Maven reports invalid target release | Maven is running an older JDK | `mvn -version`, Runner JRE, Toolchains |
| Terminal passes, IDE Enforcer fails Java version | Maven Runner uses JDK 21/11 | Runner JRE; Project SDK is not enough |
| Different Maven version with same POM | IDE bundled Maven vs. terminal system Maven | Use Wrapper and verify actual version |
| IDE fails to download dependency | Different user settings/mirror/proxy/repo | Effective settings, offline toggle, logs |
| Repository 401/403 error | Different server ID/credentials/permissions | Appropriate settings file, secret manager |
| `PKIX path building failed` | Different truststore/JDK/mirror TLS | Java home, CA trust, proxy; never disable TLS |
| IDE reports offline resolution | IDE Maven Offline toggle enabled | Disable offline when downloads are needed |
| Terminal build uses old artifact | Different local `.m2` cache | Repo path, selected versions, dependency tree |
| `help:active-profiles` differs | IDE checkboxes/Run Config/activation | Match `-P`, settings, environment |
| `activeByDefault` silently turns off | Another profile in the same POM is active | Specify explicit profiles clearly |
| Resource still contains `${demo.active.profile}` | Native IDE build skipped Maven filtering | Run Maven `process-resources`/`verify` |
| Built locally yet app reports `ci` profile | `.mvn/maven.config` or `MAVEN_ARGS` contains `-Pci` | Check actual flags, IDE config |
| Maven run passes, native JUnit test fails | Native runner lacks `expectedFlavor` | Use Maven test goal or configure JVM property |
| Surefire finds no tests | Class name, plugin config, skip flags | Surefire XML + `failIfNoTests` |
| `UnsupportedClassVersionError` | Runtime JDK lower than compiled bytecode | Runtime Run Configuration/JDK |
| Enforcer fails when Toolchains selects JDK 17 | Enforcer checks a different Maven runtime JDK | Adjust runtime JDK policy, not just toolchain |
| `.mvn/maven.config` is not applied | IDE import/runner mode reads differently than launcher | Check IDE option and Maven Runner command |
| `#` line in `.mvn/jvm.config` breaks Maven 3 | Maven 3 does not support that comment syntax | Remove comments from `jvm.config` |
| Effective settings differ | Different global Maven home/user settings override | Maven home, `-s`, `-gs` |
| CI misses artifact present in IDE | Clean CI repo, different network/repo policy | POM dependency, mirror, and credentials |
| Build Project green but `mvn verify` red | Native IDE builder does not run Maven lifecycle | Use Maven `verify` as the build gate |
| `0 tests` yet build is green | Skip/no tests discovered | `failIfNoTests`, minimum test counts |
| Changed JDK env var, IDE doesn't see it | IDE process did not inherit new environment | Relaunch IDE or update Runner JRE |
| Different parent POM | Different `-f`/root module/settings | Same project root, effective POM |
| `-Pci` yet test sees `local` | Multiple active profiles override property | Active profiles + resource + effective POM |

### 22.1. Do Not Troubleshoot by Blindly Deleting Caches

Deleting `.idea`, workspace metadata, `.m2`, or system-wide caches wastes time and wipes unrelated data. A better order is:

1. Compare command/JDK/Maven.
2. Compare active profiles/settings.
3. Check dependency tree and resource output.
4. Reload the Maven project.
5. Only purge specific cache entries or outputs when there is evidence of staleness and proper permissions.

A TLS or credentials error will never be solved by deleting thousands of dependency JARs.

## 23. Distinguishing Build Parity from Total Environment Parity

The IDE, terminal, and CI environments do not need to be **completely identical**. They may legitimately have:

- `JAVA_HOME` at three different paths all pointing to an approved JDK 17.
- Different `user.home` and different local Maven repo paths.
- Different credential files that share the same repository permissions.
- Different proxies depending on internal network vs. CI.
- Different `MAVEN_OPTS` heap sizes appropriate to memory budgets.
- IDE-specific indexers/language servers that do not affect Maven artifacts.

What must be compatible:

1. Maven core version per policy.
2. Maven/Compiler/Test/Runtime JVMs meeting JDK constraints.
3. Project/parent/plugin/dependency versions resolved consistently.
4. Profiles and user properties matching the intended target.
5. Effective POM and filtered resources having identical semantics.
6. Surefire tests and output artifacts meeting standards.
7. Valid repository/security settings, not relying on accidental cache hits.

Therefore, do not force copying a `settings.xml` containing secrets from one person's machine to another. Use environment-appropriate independent configurations and compare the **effective outcomes** that matter.

## 24. Self-Check Questions

**1. If `java -version` reports 17, is Maven guaranteed to run Java 17?**

No. The Maven launcher may use `JAVA_HOME` or an IDE's separate runner JDK. Check `mvn -version` in the actual environment.

**2. Does `maven.compiler.release=17` automatically install JDK 17?**

No. It specifies the compiler target; it does not supply a JDK for Maven or a JVM to run the application.

**3. Does the Maven Wrapper synchronize both Maven and Java with one command?**

The Wrapper pins the Maven distribution; JDK, settings, profiles, and credentials still need to be configured and verified separately.

**4. Why might the IDE terminal PASS while the IDE Maven Runner FAILS?**

The integrated terminal and the Maven Runner may use different Maven binaries, JDKs, user settings, and active profiles.

**5. Does `dependencyManagement` in a POM or profile automatically put a dependency on the classpath?**

No. Management controls metadata/versions; actual `<dependencies>` entries are required. A profile can add dependencies when activated, so inspect the profile's effective POM.

**6. Should `.mvn/jvm.config` contain `-Pci`?**

No. `-Pci` is a Maven CLI option belonging in `.mvn/maven.config` or the runner command; `.mvn/jvm.config` holds JVM startup options.

**7. What happens in the demo with `-Plocal -DexpectedFlavor=ci clean test`?**

Profile-checking tests intentionally fail because the built resource carries `local` while the expected property is `ci`.

**8. Should `activeByDefault` be used to silently enable the CI profile?**

Not if clear parity is the goal; it is deactivated whenever another profile in the same POM is enabled. CI commands should pass `-Pci` explicitly.

**9. Is `help:effective-settings` safe to post publicly verbatim?**

Not by default. Passwords are masked by default, but internal URLs, usernames, paths, and configurations can still be sensitive. Review before sharing.

**10. Are Enforcer `requireJavaVersion` and Toolchains the same mechanism?**

No. The Enforcer rule checks the JVM running Maven; Toolchains selects JDKs for supporting plugins. Design both according to policy.

## 25. Pre-Merge Synchronization Checklist

- [ ] Do the IDE Maven Runner, terminal, and CI run the same Maven goals/flags when comparing?
- [ ] Does `mvnw -version` confirm the right Maven distribution and Java home?
- [ ] Are `java -version`, `javac -version`, and `mvn -version` properly distinguished?
- [ ] Are Project SDK, Importer JDK, Maven Runner JRE, and Run Configuration JRE checked individually?
- [ ] Are compiler `release`, test runtime JDK, and Enforcer/Toolchains policies consistent?
- [ ] Is the Maven Wrapper pinned/committed and actually selected in the IDE?
- [ ] Are user/global settings, mirrors, proxies, and local repo confirmed?
- [ ] Have `-s`/`-gs`/`maven.repo.local` overrides not been overlooked in any environment?
- [ ] Are credentials, truststore passwords, or tokens kept out of POMs and logs?
- [ ] Are POM/settings profiles active as expected, with no unexpected `activeByDefault` or env activation?
- [ ] Do `.mvn/maven.config` and `.mvn/jvm.config` contain the right categories of options?
- [ ] Are there no hidden `MAVEN_ARGS`/`MAVEN_OPTS`/environment variables silently altering builds?
- [ ] Have `help:active-profiles` and effective POM been compared on each Maven runner?
- [ ] Are resources Maven-filtered with the intended profile, without reading stale output?
- [ ] Do all four Surefire tests run with zero errors, failures, or skips in the demo?
- [ ] When native IDE tests differ from Maven Surefire, have the runner and system properties been accounted for?
- [ ] Does CI build from the same commit with an approved JDK/Maven/toolchain?
- [ ] Do logs/reports preserve necessary provenance without leaking internal details?
- [ ] Is "full parity" not concluded solely from a single `BUILD SUCCESS` label?
- [ ] Where environments legitimately differ, are constraints and reasons documented?

**Conclusion:** synchronizing Maven between an IDE and the terminal is not just picking Java 17 in Project SDK. You must accurately align the **JDK running Maven, compiler/test runtime JDKs, Maven binary/Wrapper, user/global settings, local repository, profiles, and CLI/JVM options**. Use `mvn -version`, the Help Plugin, effective POM/settings, explicit Maven profile selection, and a resource-filtering test to detect build drift. Only when the IDE Maven Runner, terminal, and CI share **the same build contract** and QA actually runs can results be reproducible.

### References

- [Apache Maven — Configuring Maven](https://maven.apache.org/configure.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/mavenwrapper.html)
- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
- [Apache Maven Help Plugin — active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html)
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven Help Plugin — effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html)
- [Apache Maven Compiler Plugin — Setting the -source and -target](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-source-and-target.html)
- [Apache Maven Surefire Plugin — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Apache Maven Enforcer Plugin — Built-in Rules](https://maven.apache.org/enforcer/enforcer-rules/)
- [IntelliJ IDEA — Maven](https://www.jetbrains.com/help/idea/maven.html)
- [IntelliJ IDEA — Maven Run/Debug Configuration](https://www.jetbrains.com/help/idea/run-debug-configuration-maven.html)
