# The `.mvn` Directory and Project-Level Configuration Files in Maven

## 1. Why Does a Maven Project Include a `.mvn` Directory?

When first learning Maven, you typically see `pom.xml`, `src/main/java`, `src/test/java`, and `target/`. However, a team project also needs answers to other questions: **which Maven version should be used, what default options should Maven commands carry, what configuration does the JVM running Maven need, and how will people without Maven installed build the project?** Many of those settings can travel alongside source code inside the hidden `.mvn/` directory.

Distinguish three categories of configuration right away:

- **`pom.xml`**: describes the Maven project and build process: artifact coordinates, dependencies, plugins, profiles, modules, and the Java version for compilation.
- **`.mvn/` at the project root**: holds options **for launching/running Maven for this project**, Maven Wrapper configuration, and optional Maven extension mechanisms. Files here **are not mandatory in every project**.
- **User's `~/.m2/`**: typically where personal `settings.xml`, the dependency cache (`repository/`), and Maven distributions downloaded by Wrapper (`wrapper/dists/`) reside. This is machine/user-specific data, not the `.mvn` directory inside the project.

This article focuses on **project structure and file responsibility boundaries**, using Maven 3.9.x and JDK 17 as the practical environment. The examples are written so learners can create a small project, run it, and observe behavior directly.

Objectives after this lesson: explain the purpose of `.mvn/maven.config`, `.mvn/jvm.config`, `.mvn/extensions.xml`, `.mvn/wrapper/maven-wrapper.properties`, `mvnw`, and `mvnw.cmd`; distinguish project configuration from user settings; know which files to commit; and diagnose common startup/configuration errors.

## 2. Reading the Directory Layout Before Examining Each File

A single Java project with accompanying configuration may look like this:

~~~text
config-demo/
├── pom.xml
├── mvnw
├── mvnw.cmd
├── .mvn/
│   ├── maven.config
│   ├── jvm.config
│   └── wrapper/
│       └── maven-wrapper.properties
├── src/
│   ├── main/java/vn/example/configdemo/App.java
│   └── test/java/vn/example/configdemo/AppTest.java
└── target/                          # Generated during build
~~~

This is **an illustrative structure**, not a requirement that every project contain all these files. If a project needs no custom JVM flags, `jvm.config` is unnecessary. If it uses no core extensions, `extensions.xml` is unnecessary. Modern Maven Wrapper with the `only-script` type also **does not need** `.mvn/wrapper/maven-wrapper.jar`.

| File or directory | Who uses it? | Primary role | Always required? |
| --- | --- | --- | --- |
| `pom.xml` | Maven | Project model and build rules | Yes for standard Maven projects |
| `.mvn/maven.config` | Launcher / Maven CLI | Project-default Maven CLI options | No |
| `.mvn/jvm.config` | Maven launcher script | JVM arguments for running **Maven itself** | No |
| `.mvn/extensions.xml` | Maven Core | Declares core extensions loaded at startup | No |
| `.mvn/wrapper/maven-wrapper.properties` | Maven Wrapper | Maven distribution, download URL, checksum if configured | Yes when using Wrapper |
| `mvnw` | Shell on Linux/macOS, etc. | Runs Maven Wrapper on Unix systems | Yes when using Wrapper |
| `mvnw.cmd` | Windows CMD/PowerShell | Runs Maven Wrapper on Windows | Yes when using Wrapper |
| `.mvn/wrapper/maven-wrapper.jar` | Certain Wrapper types | Maven Wrapper bootstrap code when using matching type | **Depends on Wrapper type** |
| `target/` | Maven plugins | Holds compiled outputs, test reports, artifacts | Created during build |
| `~/.m2/settings.xml` | Maven | User settings: mirrors, proxies, server credentials, repositories, etc. | No; and lives outside the project |

**The leading dot in `.mvn`** makes it a hidden directory under Unix conventions. In an IDE or File Explorer, you may need to enable showing hidden files. The `mvnw`/`mvnw.cmd` files sit **at the same level as `pom.xml`**, not inside `.mvn/`.

## 3. `.mvn/maven.config`: Default Arguments for Maven Commands

This file defines **CLI options** that should be applied consistently across a project. For instance, a team may want readable CI logs without forcing everyone to type extra flags on every command.

Example contents of `config-demo/.mvn/maven.config`:

~~~text
-B
--no-transfer-progress
~~~

When running from the project root:

~~~bash
mvn clean verify
~~~

Maven applies the options configured in `maven.config` alongside arguments typed in the terminal. `-B` enables non-interactive (batch) mode; `--no-transfer-progress` suppresses dependency download progress bars. Neither option **changes Java output or produces extra artifacts**.

**Syntax rule to remember:** starting in **Maven 3.9.0**, **each Maven argument must be on its own line** in `.mvn/maven.config`. The following is the proper way to specify multiple options:

~~~text
-B
-U
--fail-at-end
~~~

`-U` instructs Maven to check for snapshot updates and certain related metadata; `--fail-at-end` mainly affects multi-module reactors by continuing to build remaining modules before failing at the end. Do not enable `-U` or `--fail-at-end` out of habit unless the project genuinely needs them. Since Maven **3.9.3**, lines starting with `#` act as comments in this file; Maven 3.8.x and earlier **do not support comments in the same way**. For cross-version compatibility, the examples in this article omit comments from the file.

You can pass `-Dname=value` as one argument per line to supply a Maven property, though be aware it may alter profiles, plugins, or tests depending on the project. In particular, **do not** hardcode `-DskipTests`, `-o` (offline), `-q` (quiet), or high-impact options in `maven.config` without team consensus on purpose and consequences.

**How to test:** create `.mvn/maven.config` as above, then run `mvn -version` and `mvn clean verify` from the project root. If an option causes an error, temporarily remove just that line to isolate the cause. Do not confuse it with `.mvn/jvm.config`: `-B` and `--no-transfer-progress` are **Maven options**, not JVM options like `-Xmx`.

## 4. `.mvn/jvm.config`: Configuring the JVM Running Maven

Maven itself is a Java program. The Maven launcher (`mvn`/`mvn.cmd` or Maven Wrapper) starts a **JVM to run Maven** before Maven reads the POM and executes plugins. `.mvn/jvm.config` is for those JVM arguments.

Example `config-demo/.mvn/jvm.config`:

~~~text
-Xmx1024m -Djava.awt.headless=true
~~~

Explanation:

- `-Xmx1024m` caps the maximum heap size of the **JVM running Maven** at roughly 1 GiB.
- `-Djava.awt.headless=true` sets a Java system property for that JVM. This is merely an example of passing a property, not a universal project requirement.

`jvm.config` accepts JVM arguments as supported by the Maven launcher; a single line of space-separated arguments is a simple approach for Maven 3. **Do not put flags such as `mvn clean`, `-pl`, or `-B` here**: those are Maven CLI arguments. In Maven 3, **do not add comment lines starting with `#` in `jvm.config`**; comments are supported specifically in Maven 4, whereas Maven 3 may pass `#` as an invalid argument when launching the JVM.

`jvm.config` settings are typically applied alongside the `MAVEN_OPTS` environment variable. If you need flags tailored solely to your local machine, user environment settings are better than committing changes that affect all teammates.

**Distinguishing compilation Java level from the JVM running Maven.** These two settings solve different problems:

~~~text
.mvn/jvm.config               → -Xmx1024m
pom.xml (compiler settings)  → <maven.compiler.release>17</maven.compiler.release>
~~~

`maven.compiler.release` tells the Maven Compiler Plugin to compile application code for Java 17. It **does not select or install the JDK running Maven**. `jvm.config` configures heap for Maven; it **does not guarantee the application you run afterward gets the same heap**, and does not automatically apply to forked test/plugin JVMs spawned by plugins. When encountering "release version 17 not supported", inspect `mvn -version`/`./mvnw -version` and `JAVA_HOME`.

## 5. `.mvn/wrapper/` and the `mvnw` / `mvnw.cmd` Scripts

### 5.1. What Problem Does Maven Wrapper Solve?

If a project requires a specific Maven version, you should not rely solely on whatever `mvn` happens to be installed on a machine. **Maven Wrapper** bundles scripts and configuration specifying the Maven distribution; when needed, it downloads and runs the chosen Maven version. This keeps developer machines and CI on the same tool version.

Make sure to distinguish: **Wrapper manages the Maven version; it does not install a JDK or fix `JAVA_HOME`.** The host machine still must have a suitable JDK (or CI must install the JDK in a prior setup step).

Typical files:

~~~text
config-demo/
├── mvnw
├── mvnw.cmd
└── .mvn/
    └── wrapper/
        └── maven-wrapper.properties
~~~

In `maven-wrapper.properties`, the key property is `distributionUrl`: the URL pointing to the Maven distribution to use. Advanced configurations may include `distributionSha256Sum` to verify the SHA-256 of the downloaded Maven distribution, and `wrapperSha256Sum` for the wrapper JAR when the Wrapper type uses one.

### 5.2. Installing the Wrapper into an Existing POM Project

If Maven is already working on your machine, open a terminal **in the project root directory** and run:

~~~bash
mvn wrapper:wrapper -Dmaven=3.9.14 -Dtype=only-script
~~~

This invokes the `wrapper` goal of the Maven Wrapper Plugin, configuring Maven 3.9.14 in this example and selecting the `only-script` type. It needs network access the first time to download the plugin if not cached. You do not need to re-run the initialization command on every build; afterward, use the wrapper scripts added to the project.

The `only-script` type uses the script itself to download the Maven distribution directly and **does not require `maven-wrapper.jar`**. This is the default type in modern Maven Wrapper versions. Other types include:

| Wrapper type | Common extra files | Mechanism |
| --- | --- | --- |
| `only-script` | No wrapper JAR needed | Script downloads Maven distribution and runs Maven directly |
| `bin` | `.mvn/wrapper/maven-wrapper.jar` | Bootstraps using a wrapper JAR committed in the project |
| `script` | May download `maven-wrapper.jar` when needed | Script downloads wrapper JAR first |
| `source` | `.mvn/wrapper/MavenWrapperDownloader.java` | Source helper to download wrapper JAR, depending on environment |

Do not assume "the project is missing files" simply because `.mvn/wrapper/maven-wrapper.jar` is absent. Check the **generated Wrapper type** and actual scripts. Avoid copying a wrapper JAR from another project without understanding its version and provenance.

### 5.3. Running on Windows and Linux/macOS

From `config-demo`, on **Windows PowerShell**:

~~~powershell
.\mvnw.cmd -version
.\mvnw.cmd clean verify
~~~

On **Windows CMD**:

~~~bat
mvnw.cmd -version
mvnw.cmd clean verify
~~~

On **Linux/macOS**:

~~~bash
./mvnw -version
./mvnw clean verify
~~~

On Linux/macOS, if the script lacks execute permissions, grant permission to `mvnw` once:

~~~bash
chmod +x mvnw
~~~

When storing the project in Git, preserve the execute bit on `mvnw` so teammates do not have to fix permissions manually. When Wrapper runs for the first time, Maven is downloaded to a cache, typically under `~/.m2/wrapper/dists/`, and used for the build. Subsequent runs reuse the cached distribution.

**Do not confuse** `mvn clean verify` with `./mvnw clean verify`: the first uses whatever Maven is on `PATH`, while the second uses the project's Wrapper. When guiding teammates or CI, prefer the Wrapper command when the project has adopted it.

### 5.4. Updating the Wrapper Properly

When changing the Maven version, you can re-run the Wrapper goal with the desired Maven version or update `distributionUrl` per Wrapper documentation. After updating, test `./mvnw -version`/`.\mvnw.cmd -version`, then run a full `clean verify` in a supported environment. Consider adding checksums published from trusted distribution sources; **never fill in a guessed SHA-256 string**.

The Wrapper standardizes the Maven version, but **does not guarantee completely reproducible builds** if plugins/dependencies use dynamic versions, CI runs a different JDK, or repository contents change. You still need to control the POM, JDK, repositories, and CI environment.

## 6. `.mvn/extensions.xml`: Core Extensions, Use Only When Truly Needed

Maven supports **core extensions** to extend Maven behavior at the build-system level rather than just running a plugin goal in a phase. `.mvn/extensions.xml` can declare a list of `<extension>` elements, each identified by `<groupId>`, `<artifactId>`, and `<version>`; Maven resolves the artifacts from configured repositories.

**There is no need to create `extensions.xml` in an ordinary Java/Maven project.** Add it only when the project genuinely requires a specific core extension and compatibility with the Maven version in use has been verified.

Distinguish clearly:

- `pom.xml → <build><plugins>`: plugins executing goals (such as compiler, surefire); not the same as core extensions.
- `pom.xml → <build><extensions>` or a plugin with `<extensions>true</extensions>`: build extension mechanisms supported by Maven, distinct from early **core extension** loading via `.mvn/extensions.xml`.
- `.mvn/extensions.xml`: loads core extensions for the project, which can affect how Maven starts up or processes builds, so coordinates and versions must be chosen deliberately.

Never insert nonexistent extension coordinates into an example just to fill a file. A project that needs no extensions **will not have this file**, and Maven will run normally.

## 7. Hands-On Practice: Setting Up a Project Using `.mvn` and Wrapper

The example below creates a small Java 17 project and adds project-level configuration files. You can create the files manually in an IDE or text editor. Run commands from the directory containing `pom.xml`.

### Step 1 — Create `pom.xml`

Create `config-demo/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>config-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Do not add heap arguments to `pom.xml` just because the JVM running Maven needs them; those belong in `jvm.config` or launcher environment settings. `maven.compiler.release=17` specifies the Java level of the product code.

### Step 2 — Create Runnable Java Code

File `config-demo/src/main/java/vn/example/configdemo/App.java`:

~~~java
package vn.example.configdemo;

public final class App {
    private App() {
    }

    public static String message() {
        return "Maven project config OK";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

File `config-demo/src/test/java/vn/example/configdemo/AppTest.java`:

~~~java
package vn.example.configdemo;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void returnsExpectedMessage() {
        assertEquals("Maven project config OK", App.message());
    }
}
~~~

The JUnit test will run via Surefire in the `test` phase. If you change the string in `App.message()` without updating the expectation, the test fails: this proves the test is genuinely executed rather than being a nominal check.

### Step 3 — Create Two Configuration Files Inside `.mvn`

File `config-demo/.mvn/maven.config`:

~~~text
-B
--no-transfer-progress
~~~

File `config-demo/.mvn/jvm.config`:

~~~text
-Xmx1024m -Djava.awt.headless=true
~~~

These are two **plain UTF-8 text files**; do not include `~~~text` markers or filenames inside their contents. One file defines **Maven CLI options**; the other defines **JVM options for running Maven**. There is no need to create `.mvn/extensions.xml` because the example uses no core extensions.

### Step 4 — Generate Wrapper and Build

You need `mvn` installed to run the **initial Wrapper generation**:

~~~bash
mvn wrapper:wrapper -Dmaven=3.9.14 -Dtype=only-script
~~~

Verify the new files: `mvnw`, `mvnw.cmd`, and `.mvn/wrapper/maven-wrapper.properties`. Inspect `distributionUrl` in the properties file to confirm the Maven version chosen by the project.

Then, **on Linux/macOS**:

~~~bash
./mvnw -version
./mvnw clean verify
java -cp target/config-demo-1.0.0.jar vn.example.configdemo.App
~~~

Or **on Windows PowerShell**:

~~~powershell
.\mvnw.cmd -version
.\mvnw.cmd clean verify
java -cp target\config-demo-1.0.0.jar vn.example.configdemo.App
~~~

If the build succeeds, Maven creates `target/config-demo-1.0.0.jar`. Running the `java -cp` command above prints **exact output**:

~~~text
Maven project config OK
~~~

Why use `java -cp` instead of `java -jar`? Because this POM has not configured `Main-Class` in the manifest; a default JAR cannot necessarily be run with `java -jar`. Here the application has no runtime dependencies outside the JDK, so putting one JAR on the classpath suffices.

A successful `clean verify` run with the test above normally reports something like "Tests run: 1, Failures: 0, Errors: 0, Skipped: 0". Exact seconds, ordering, and Maven log details may vary; check test reports in `target/surefire-reports/` and verify the JAR exists rather than relying on verbatim full log matching.

### Step 5 — Proving Each File's Role

Perform each experiment **one change at a time**:

1. Open `.mvn/maven.config`, temporarily remove only the `--no-transfer-progress` line, then run a Maven command that downloads an artifact. Download logs may differ; restore the line right after observing. If artifacts are already cached, the difference may not be obvious.
2. Open `.mvn/jvm.config`, change `-Xmx1024m` to `-Xmx768m`, and re-run `./mvnw -version` and `./mvnw test`. The application still uses `maven.compiler.release=17`; you adjusted the heap of the JVM running Maven, **not the Java release**. Restore `-Xmx1024m` if keeping the sample configuration.
3. Inspect `.mvn/wrapper/maven-wrapper.properties` to verify `distributionUrl`. Compare `mvn -version` against `./mvnw -version`; if the pre-installed Maven differs from the Wrapper version, the outputs will show the difference.
4. Delete **only `target/` after saving source files**, then run `./mvnw clean verify` to prove `target/` is reproducible output; never delete `.mvn/` or Wrapper scripts to "clean a build".
5. Temporarily break an assertion in `AppTest.java`, run `./mvnw test`, and inspect `target/surefire-reports/`. Restore the test and rebuild so the final state passes.

**All experimental changes must be reverted** before committing to a shared project.

## 8. Multi-Module Projects

In larger projects, keep a single `.mvn/` configuration and Wrapper set **at the reactor root** to unify how all modules build:

~~~text
shop/
├── pom.xml                   # packaging pom, with <modules>
├── .mvn/
│   ├── maven.config
│   ├── jvm.config
│   └── wrapper/
│       └── maven-wrapper.properties
├── mvnw
├── mvnw.cmd
├── core/pom.xml
└── app/pom.xml
~~~

Run from the root:

~~~bash
./mvnw clean verify
./mvnw -pl :app -am test
~~~

The first command builds the reactor per parent/child configuration; the second selects `app` plus the reactor modules `app` depends on to build. Configuration in `.mvn` governs **how Maven runs for the entire project**, but **does not declare module dependency relationships**. Those relationships remain in the POMs via `<modules>`, `<parent>`, and `<dependencies>`.

When working inside a subdirectory or invoking another Maven executable directly, root detection and config loading can be affected by how Maven is launched. To avoid ambiguity in exercises and CI, **run Wrapper from the reactor root** and verify the actual Maven version with `./mvnw -version`.

## 9. Comparing `.mvn`, `.m2`, `settings.xml`, and Related Configurations

| Location | Typically belongs to | Used for | Recommendation |
| --- | --- | --- | --- |
| `<project>/.mvn/` | Project / team | CLI conventions, JVM config, core extensions, Wrapper | Commit safe configuration needed by the team |
| `<project>/pom.xml` | Project / team | Coordinates, dependencies, plugins, versions, modules, profiles | Always version-control |
| `<project>/mvnw` and `mvnw.cmd` | Project / team | Cross-platform Maven Wrapper entrypoints | Commit if using Wrapper |
| `<user-home>/.m2/settings.xml` | User / CI environment | Mirrors, proxies, server credentials, active profiles | Never put passwords/tokens into Git |
| `<user-home>/.m2/repository/` | Local cache | Downloaded artifacts, POMs, plugins | Do not commit to project repo |
| `<user-home>/.m2/wrapper/dists/` | Local cache | Maven distributions downloaded by Wrapper | Do not commit |
| `<user-home>/.m2/toolchains.xml` | Local / CI environment | JDK/toolchain configuration for supporting plugins | Typically configured per machine/CI |
| `<project>/target/` | Build output | Classes, test reports, JARs | Typically ignored in Git |

**Version note:** Maven **4** also supports project-level `.mvn/settings.xml`; do not assume this behavior applies to **Maven 3.9.x** in this lesson. For Maven 3, the common user environment settings file is `~/.m2/settings.xml`; you can pass `-s <path>` to point to a specific settings file if needed, though sensitive credentials still should not go into the repo.

Maven Wrapper **does not replace** `settings.xml`: Wrapper selects and runs the **Maven distribution**, while `settings.xml` configures download repositories, proxies, servers, and access credentials. `.mvn/maven.config` **does not replace** the POM: it adds CLI options, whereas the POM describes the build model. `.mvn/jvm.config` **does not replace** Maven Toolchains: one configures the JVM running Maven, while the other lets plugins choose a different JDK per toolchain configuration.

## 10. Git Conventions, CI, and Configuration Security

A reliable Wrapper setup should be version-controlled with the exact files required by the chosen Wrapper type. For `only-script`, the minimum typically includes:

~~~text
pom.xml
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.properties
.mvn/maven.config          # if used by the team
.mvn/jvm.config            # if used by the team
~~~

Do not blindly delete `maven-wrapper.jar` if the project actually uses the `bin` type; it is part of the bootstrap in that case. Conversely, do not drop in a JAR downloaded from an untrusted source just because an old blog tutorial mentioned it.

A useful `.gitignore` snippet:

~~~gitignore
target/
*.log
~~~

These rules avoid committing Maven outputs and log files, while **not carelessly ignoring `.mvn/` or all `*.jar` files**: the `bin` type may require tracking the wrapper JAR. On Linux/macOS, the `mvnw` script must preserve its executable permission in Git.

In CI, a minimal workflow typically checks out source code, installs a supported JDK, builds with the project's Wrapper, runs tests, and archives results/reports. Example commands (on a Unix runner):

~~~bash
java -version
./mvnw -version
./mvnw clean verify
~~~

Do not commit credentials into `.mvn/maven.config`, `.mvn/jvm.config`, `maven-wrapper.properties`, `pom.xml`, or Maven download URLs. Use CI secrets, user/runner configurations, and organization-managed internal repositories. When using Wrapper, prefer HTTPS, trusted distribution sources, and valid SHA-256 checksums for the distribution whenever possible.

Across multi-environment teams, align on: minimum JDK version, Maven version via Wrapper, plugin/dependency versions in the POM, test rules, and how settings/secrets are supplied to CI. Wrapper alone does not ensure identical artifacts across every machine if other inputs vary.

## 11. Common Errors and Root-Cause Identification

| Symptom | What to check and how to handle |
| --- | --- |
| Cannot see `.mvn` in IDE/Explorer | Enable showing hidden files/folders; verify you opened the right project root |
| Running `mvnw` or `mvnw.cmd` says "file not found" | Scripts sit at project root; stand in the right directory and use `./mvnw` (Unix) or `.\mvnw.cmd` (PowerShell) |
| `Permission denied` on `./mvnw` | Missing execute bit; check permissions and run `chmod +x mvnw` on Unix environments |
| Cannot see `maven-wrapper.jar` | Likely using `only-script`; verify the files created by Wrapper Plugin and the distribution type |
| Wrapper fails to download Maven | Check network, proxy, URL in `maven-wrapper.properties`, internal mirror/repository, and checksum if configured |
| `mvn -version` differs from `./mvnw -version` | The two commands select Maven differently; Wrapper uses the version declared by the project |
| Maven reports option error loading `maven.config` | Maven 3.9 requires one argument per line; do not combine `-B -U` on a single line |
| Maven 3 reports `Could not find or load main class #` | Likely a `#` comment line inside `.mvn/jvm.config`; remove such comments |
| `Unrecognized VM option` or JVM fails to start | Invalid flag in `jvm.config` or unsupported by the current JDK |
| `release version 17 not supported` | Maven is running on too old a JDK; check `mvn -version`/`./mvnw -version` and `JAVA_HOME` |
| `NoClassDefFoundError` when running artifact | Runtime classpath/JAR is missing dependencies; Wrapper and `jvm.config` do not create a fat JAR |
| Build fails immediately at startup after adding `.mvn/extensions.xml` | Verify coordinates, version, and compatibility of the core extension; remove experimental extensions when unneeded |
| CI succeeds on machine A but fails on machine B | Compare JDK, Wrapper version, `settings.xml`/mirrors, profiles, environment variables, and plugin/dependency versions |
| `target` still contains a JAR after `compile` | Could be a JAR from an earlier build; run `./mvnw clean compile` to compare from a clean state |

Diagnostic tip: errors happening **before Maven executes any plugin** usually relate to JVM startup, `.mvn` files, Wrapper, or extension loading; errors in `compile`/`test` phases typically involve the POM, plugins, or source code. Identifying the first failing stage points you directly to the right layer.

## 12. End-of-Lesson Exercises and Self-Check Criteria

**Exercise A — File Classification:** In the `config-demo` layout, identify which files sit at the project root, which live in `.mvn`, which live in `~/.m2`, and which are generated by the build. Explain why `maven.config` cannot replace `pom.xml`.

**Exercise B — CLI Configuration:** Create `.mvn/maven.config` with `-B` and `--no-transfer-progress` on two lines. Run `./mvnw clean verify`. Explain how Maven 3.9 parses each line and why `-DskipTests` should not be set as a default while learning builds.

**Exercise C — JVM Configuration:** Create `.mvn/jvm.config` as in the sample and inspect `maven.compiler.release` in the POM. State clearly which one affects the heap of the JVM running Maven and which affects the Java target level during compilation.

**Exercise D — Wrapper:** From a clean checkout containing `mvnw`, `mvnw.cmd`, and `maven-wrapper.properties`, run `./mvnw -version`/`.\mvnw.cmd -version` to confirm the Maven version. Explain where the selected Maven version is defined and why the Wrapper still requires a JDK.

**Exercise E — Build Verification:** Run `clean verify`, observe a passing test, and run the JAR with `java -cp`. Temporarily break the test to observe `BUILD FAILURE`, then restore the test and rebuild successfully.

You have completed the lesson when you can **read a Maven directory tree and state the exact responsibility of each file**, configure `maven.config`/`jvm.config`, use the Wrapper across operating systems, distinguish `.mvn` from `.m2`, and troubleshoot common Maven startup errors.

## 13. Official References

- [Apache Maven — Configuring Maven](https://maven.apache.org/configure): explains `.mvn/maven.config`, `.mvn/jvm.config`, `.mvn/extensions.xml`, `MAVEN_OPTS`, and `settings.xml`.
- [Apache Maven Wrapper](https://maven.apache.org/tools/wrapper/): how to generate the Wrapper, types `only-script`/`bin`/`script`/`source`, and using `mvnw`.
- [Apache Maven Wrapper Plugin](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/wrapper-mojo.html): parameters `-Dmaven`, `-Dtype`, and distribution verification.
- [Using Extensions](https://maven.apache.org/guides/mini/guide-using-extensions.html): distinguishing core extensions and build extensions.
- [Maven 3.9.0 Release Notes](https://maven.apache.org/docs/3.9.0/release-notes.html): changes in how arguments in `.mvn/maven.config` are parsed.
