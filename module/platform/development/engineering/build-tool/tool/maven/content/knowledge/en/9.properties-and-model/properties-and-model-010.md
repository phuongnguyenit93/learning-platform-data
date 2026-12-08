# Project-Scoped Configuration in `.mvn/maven.config` and `.mvn/jvm.config`

## 1. Why Does Maven Have Two Configuration Files Inside `.mvn`?

Within a development team, different people may invoke Maven differently: one person runs `mvn -B clean verify`, another forgets `-B`; CI needs heap limits to avoid exhausting RAM; one machine turns on a build property while another does not. When such settings are a **repository's shared policy**, Maven lets you place them inside the `.mvn/` directory at the project root:

- **`.mvn/maven.config`**: holds **Maven CLI arguments** (options normally typed after `mvn`), such as `-B`, `-Ddemo.mode=ci`, `-Pprofile-name`, `-T1`.
- **`.mvn/jvm.config`**: holds **startup arguments for the JVM running Maven** (options normally placed in `MAVEN_OPTS`), such as `-Xmx512m`, `-Djava.awt.headless=true`, `-XX:+UseG1GC` when compatible with the JDK.

Both files sit alongside or below `pom.xml` in the project configuration area:

```text
project-root/
├── .mvn/
│   ├── maven.config
│   └── jvm.config
├── pom.xml
└── src/
    └── ...
```

Maven has supported project-level configuration via these files since Maven **3.3.1**. They can be committed to Git so team members and CI share the same defaults, instead of everyone having to remember a long command line. However, **not every Maven setting belongs in these two files**: dependencies and plugins belong in the POM; mirrors/credentials generally belong in `settings.xml`; secrets should never go into Git.

The core takeaway of this lesson is understanding **scope of effect**: "arguments to the Maven program" differ from "arguments to the JVM used to run Maven", and both differ from "JVM configuration of the built application afterward".

## 2. Comparing the Two Files by Where Configuration Goes

| Criterion | `.mvn/maven.config` | `.mvn/jvm.config` |
| --- | --- | --- |
| Recipient | Maven command-line argument parser | JVM launching Maven itself |
| Value form | Maven CLI options, notably `-B`, `-P...`, `-D...`, `-T...` | Java launcher options, such as `-Xms...`, `-Xmx...`, `-D...`, `--add-opens=...` when needed |
| When applied | When Maven parses arguments and orchestrates the build | When the Java process running Maven is created |
| Appropriate examples | `-B`, `--fail-at-end`, `-Ddemo.channel=staging` | `-Xmx768m`, `-Djava.awt.headless=true` |
| Misplaced examples | `-Xmx768m` is not a Maven CLI option | `-B` is not a JVM option |
| Modifies `pom.xml` on disk? | No | No |
| Can affect plugins? | Yes, when a plugin reads the corresponding option/user property | Yes, when a plugin/Maven reads the JVM system property or hits resource limits |
| Auto-applied to Java app run after build? | No | No |
| Typical sharing level | Repository/project root | Repository/project root |

**Two kinds of `-D` look similar yet are not identical.** `-Ddemo.flag=value` in `maven.config` is a Maven argument setting a **Maven user property**. The same string in `jvm.config` is processed by the Java launcher into a **JVM system property** on the Maven process. Some Maven/plugin mechanisms can access both types via configuration expressions; that does not convert a user property into a system property and does not make every child Java process inherit it automatically. Maven 3.9 also changed/improved separation between user properties and system properties, so avoid relying on the assumption that they are always interchangeable.

## 3. `.mvn/maven.config`: Shared Options When Calling Maven

### 3.1. A Working Example for Maven 3.9+

Suppose a project wants batch mode, a build-time application property enabled, and console log color disabled. Contents of `.mvn/maven.config`:

```text
-B
-Ddemo.label=from-maven-config
-Dstyle.color=never
```

With this file, standing in the project and running:

```bash
mvn clean verify
```

gives Maven additional options equivalent in meaning to:

```bash
mvn -B -Ddemo.label=from-maven-config -Dstyle.color=never clean verify
```

This explains the added arguments, **not a complete specification of internal precedence order** across all Maven versions. When the same property is passed again directly on the command line, such as `-Ddemo.label=from-terminal`, modern Maven allows the caller's option to override that project-level default. Verify with your actual Maven version when designing override policies with high CI impact.

- `-B`/`--batch-mode`: mode suited for CI and non-interactive logs.
- `-Ddemo.label=...`: user property usable by the POM, plugins, or resource filtering if configured.
- `-Dstyle.color=never`: example disabling console ANSI colors as supported by Maven; unrelated to JVM heap options.

**Not every `-D...` property has a default effect.** If the POM/plugins do not read `demo.label`, adding this property only defines a configuration value; it does not make the Java program change behavior automatically.

### 3.2. Syntax Differences Across Maven Versions

Starting in **Maven 3.9.0**, each line in `.mvn/maven.config` is parsed as **a single argument**. Therefore, you must write:

```text
-B
-U
--fail-at-end
```

Do not put multiple arguments on a single line out of old habit:

```text
-B -U --fail-at-end
```

In Maven 3.9+, that line can be treated as one invalid long argument instead of three separate arguments. This is an incompatible change compared to some Maven 3.8.x and earlier configurations. When a team uses multiple Maven versions, standardize the Maven/Wrapper version, choose the matching format, and verify on a clean CI run.

**Comment lines also differ across versions**:

- Maven **3.9.3 and later** supports lines starting with `#` in `maven.config` as comments.
- Maven **3.8.x and earlier** does not support such comments.
- For older Maven versions or broad compatibility, avoid comments in this file until supported versions are confirmed.

`maven.config` should generally hold **general options**, avoiding hardcoding `clean package`, `deploy`, or side-effectful goals into every single invocation. Let callers pick goals and phases per context.

### 3.3. Options Requiring Careful Thought Before Committing

| Option | Useful When | Risk If Always Enabled |
| --- | --- | --- |
| `-B` | CI and team want stable logs | Some interactive prompts are no longer usable |
| `-T1C` | Multi-module build and plugins support parallel execution | Non-thread-safe plugins, interleaved logs, resource contention |
| `-U` | Need to check snapshot/metadata updates per policy | More network calls, harder reproducibility if snapshots shift |
| `-o` | Offline environment with pre-populated cache | Fails whenever a plugin/dependency/metadata is absent from local repo |
| `-DskipTests` | Specific intermediate step with clear justification | Masks quality issues if tests are skipped project-wide by default |
| `-Pprofile-id` | Team-approved default profile | Build changes silently if the profile alters dependencies or plugins |

Do not treat inclusion in `maven.config` as proof that an option is safe. For example, a project with critical tests should not commit `-DskipTests` as a default just to build faster; it misleads the team into thinking tests ran when they were skipped.

## 4. `.mvn/jvm.config`: Configuring the JVM Running Maven

### 4.1. Purpose and Example

Maven runs inside a JVM. Heap size, headless mode, module access, and certain system properties of that process must be set **before the JVM starts**. `.mvn/jvm.config` might contain:

```text
-Xms128m
-Xmx512m
-Ddemo.jvm.marker=from-jvm-config
```

Meaning:

- `-Xms128m`: sets the requested initial heap for the JVM running Maven.
- `-Xmx512m`: sets the requested maximum heap limit for the JVM running Maven; it does not limit total process memory or the whole machine to 512 MB.
- `-Ddemo.jvm.marker=...`: creates a **Java system property** inside the Maven process for demonstration and for components that actually read this property.

Memory values are merely examples; tune them for reactor size, plugin characteristics, and available environment RAM. Do not blindly bump heap to fix every build error: compilation errors, dependency errors, memory leaks, and test fork errors have distinct causes.

In Maven 3, **do not put lines starting with `#` in `jvm.config`**: the Maven 3 launcher does not support this comment syntax and can fail to start Java. Maven 4 docs add support for comment lines, yet if a project must run on Maven 3 as well, keep the file strictly to valid JVM options without comments. Argument splitting in `jvm.config` feeds the JVM launcher; **do not mechanically apply the "one Maven CLI argument per line" rule** from `maven.config`. For options without spaces, one option per line remains readable and safe.

### 4.2. Where Does It Apply and Where Does It Not Apply?

When `mvn` is launched via the standard Maven script and detects the project root, `.mvn/jvm.config` configures the **JVM executing Maven**. This can affect POM resolution, plugins, and goals running inside the Maven process.

However, distinguish three JVMs in a Java workflow:

1. **JVM running Maven:** launched by `mvn` or Maven Wrapper; reads `jvm.config` via the corresponding launcher mechanism.
2. **JVMs forked by plugins:** e.g., isolated test processes spawned by Maven Surefire, or Java processes launched by a plugin. Maven JVM heap settings **do not automatically transfer to every forked JVM**. For Surefire, dedicated settings like `argLine` and fork policies control those test JVMs.
3. **JVM running the application after build:** e.g., running `java -cp target/classes ...`, launching from an IDE, or running a JAR in a container. They have their own Java arguments; `.mvn/jvm.config` **does not pass `-Xmx` or `-D` to this JVM**.

Similarly, `-Dmaven.compiler.release=17` (or compiler config in the POM) does not install or select a new JDK. Which JDK Maven runs on relates to `JAVA_HOME`, the launcher, and Maven Toolchains if configured; the Java version that code compiles to is a separate concern from Maven's heap size.

### 4.3. Comparison with `MAVEN_OPTS`

`MAVEN_OPTS` is an environment variable carrying JVM options for Maven at the **user, shell, or CI agent** scope. `.mvn/jvm.config` stores the same kind of information at the **project** scope, to share via version control.

Example environment setting:

```bash
export MAVEN_OPTS="-Xmx1g"
mvn --version
```

The `export` syntax is for POSIX shells and will not run verbatim in PowerShell/Command Prompt. In Windows PowerShell, you can set `$env:MAVEN_OPTS = "-Xmx1g"` and then invoke Maven.

Apache Maven configuration documentation notes that **precedence when the same JVM option is declared in both places can differ by major version**: Maven 3 typically takes the value from `MAVEN_OPTS`, whereas Maven 4 gives priority to `.mvn/jvm.config` according to current documentation. To avoid unpredictable behavior across operating systems and versions, **do not declare conflicting heap options in both places**. Pick one authoritative source and verify on the project's exact launcher/version.

Meanwhile, options like `MAVEN_ARGS` (supported since Maven 3.9) carry **Maven CLI arguments**, not JVM options. Do not confuse `MAVEN_ARGS` with `MAVEN_OPTS`.

## 5. Complete Java 17 Example: Distinguishing Maven and JVM Properties in One Project

This example uses a small Java 17 project. When Maven builds, the Maven Resources Plugin copies and **filters** a resource file, taking a user property from `maven.config` and a system property from `jvm.config`. Next, we run the application in a new JVM to show that the application JVM **does not automatically inherit** the Maven process's system property.

Prerequisites: JDK 17+, compatible Maven (Maven 3.9.3+ recommended when practicing the sample syntax), ability to download plugins on first run from an allowed repository.

### 5.1. Directory Tree

```text
config-scope-demo/
├── .mvn/
│   ├── maven.config
│   └── jvm.config
├── pom.xml
└── src/
    └── main/
        ├── java/demo/config/ConfigApp.java
        └── resources/build.properties
```

Create `.mvn/maven.config`:

```text
-B
-Ddemo.label=from-maven-config
```

Create `.mvn/jvm.config`:

```text
-Xms128m
-Xmx512m
-Ddemo.jvm.marker=from-jvm-config
```

Both files use options with no spaces in values to avoid quoting/splitting differences across launchers and shells. Comments are omitted to focus on parameter type differences.

### 5.2. Complete POM

File `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>config-scope-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
                <includes>
                    <include>build.properties</include>
                </includes>
            </resource>
        </resources>

        <plugins>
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
        </plugins>
    </build>
</project>
```

In this POM, the Resources Plugin uses available properties when filtering `build.properties`. Note that `<filtering>true</filtering>` is enabled solely for the illustrative text file. Do not enable filtering broadly on binary files or files that must remain byte-exact; never put production secrets into packaged resource files.

### 5.3. Resource Filtered During Build

Source file `src/main/resources/build.properties`:

```properties
demo.label=${demo.label}
demo.jvm.marker=${demo.jvm.marker}
```

These two `${...}` expressions are not Java runtime variables. They are **Maven Resources Plugin placeholders processed during the resources step**, expected to be substituted with build-time configuration values. In the example:

- `${demo.label}` is resolved from user property `-Ddemo.label=from-maven-config` supplied to the Maven command by `maven.config`.
- `${demo.jvm.marker}` is resolved from system property `-Ddemo.jvm.marker=from-jvm-config` supplied to the Maven JVM by `jvm.config`.

After the build, `target/classes/build.properties` is expected to contain:

```properties
demo.label=from-maven-config
demo.jvm.marker=from-jvm-config
```

This is the **resource result already processed by Maven**, not raw contents queried directly by the application from `.mvn`.

### 5.4. Java 17 Code Reading the Processed File

File `src/main/java/demo/config/ConfigApp.java`:

```java
package demo.config;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class ConfigApp {
    private ConfigApp() {
    }

    public static void main(String[] args) throws IOException {
        Properties properties = new Properties();

        try (InputStream input =
                     ConfigApp.class.getResourceAsStream("/build.properties")) {
            if (input == null) {
                throw new IllegalStateException("Missing build.properties");
            }
            properties.load(input);
        }

        System.out.println("Build label: "
                + properties.getProperty("demo.label"));
        System.out.println("Build JVM marker: "
                + properties.getProperty("demo.jvm.marker"));
        System.out.println("App JVM marker: "
                + System.getProperty("demo.jvm.marker", "(unset)"));
    }
}
```

The code uses Java 17's `Properties` class to read the resource from the classpath. It needs only standard Java to run and does not require the application to depend on Maven APIs.

### 5.5. Run and Verify Results

From `config-scope-demo/`:

```bash
mvn clean compile
java -cp target/classes demo.config.ConfigApp
```

If the files match the example, no overriding configuration exists, and the build succeeds, **stdout of the second `java` command** is:

```text
Build label: from-maven-config
Build JVM marker: from-jvm-config
App JVM marker: (unset)
```

Interpretation:

1. `maven.config` sets a **Maven user property** used for resource filtering.
2. `jvm.config` sets a **system property on the Maven JVM**, which can also be used by filtering.
3. After Maven finishes, `java -cp ...` spawns **a different JVM**: the `demo.jvm.marker` system property does not carry over automatically, so `System.getProperty` returns the fallback `(unset)`. The application still reads the values filtered and saved **inside the output resource**.

To observe overriding at the **Maven CLI level**:

```bash
mvn clean compile -Ddemo.label=from-terminal
java -cp target/classes demo.config.ConfigApp
```

In modern Maven versions following normal override policies, the `Build label` line changes to `from-terminal`; the other lines stay unchanged if the environment stays the same. This direct test is better than guessing precedence order across configuration sources.

If you want to set that system property on the **application JVM itself**, pass it explicitly:

```bash
java -Ddemo.jvm.marker=from-app -cp target/classes demo.config.ConfigApp
```

Then the last line prints `App JVM marker: from-app`; the two values from the filtered resource do not change simply by passing `-D` when launching Java.

With Maven Wrapper, replace `mvn ...` with `./mvnw ...` on Linux/macOS or `.\mvnw.cmd ...` in Windows PowerShell when the project has a valid Wrapper. Maven Wrapper selects the Maven distribution; `.mvn/maven.config` and `.mvn/jvm.config` continue serving their project configuration roles per supported launcher behavior.

## 6. Scope in Multi-Module Projects and When Changing the Working Directory

Suppose the project tree is:

```text
multi-project/
├── .mvn/
│   ├── maven.config
│   └── jvm.config
├── pom.xml
├── core/pom.xml
└── app/pom.xml
```

When executing a Reactor build from the root, options in `multi-project/.mvn/` configure **that Maven run**, so they can affect both `core` and `app`. This is not a POM `<parent>` relationship: both modules do not need `<parent>` pointing to the root for CLI options of a Reactor run to apply to them.

Do not think of it as "each module inherits `maven.config` like POM inheritance". These files are discovered based on the **project root/session and launcher** of the Maven invocation; running from a subdirectory or using `-f` from another location can change discovery context depending on Maven version and invocation style. When certainty is needed, run from the root with the same Maven Wrapper and verify in practice. Do not place separate `.mvn/` folders inside every module expecting Maven to aggregate them recursively down the tree.

If the goal is for only module `app` to target Java release 21 or add compiler flags, that belongs in **the module's POM or plugin/compiler/toolchain configuration**, not as a global JVM option on the build root. If the goal is merely enabling a profile for one CI job, pass CLI arguments in that job instead of committing defaults applied to every developer.

## 7. Comparison with Other Configuration Sources

| Source | Scope/Function | Do Not Confuse With |
| --- | --- | --- |
| `pom.xml` | Project model: dependencies, plugins, version, resources, build phases | Heap options to start the Maven JVM |
| `.mvn/maven.config` | Project-shared Maven CLI arguments | Java launcher startup arguments |
| `.mvn/jvm.config` | JVM arguments for running Maven | Runtime options of the built program |
| `settings.xml` | Per-user/installation Maven config: mirrors, server credentials, proxies, repositories/profiles as applicable | Shared committed POM or app logic config file |
| `MAVEN_OPTS` | JVM options in shell/CI environment | `MAVEN_ARGS` |
| `MAVEN_ARGS` | Maven CLI arguments via environment variable (since Maven 3.9) | `MAVEN_OPTS` |
| `JAVA_HOME` | Specifies the JDK the Maven launcher can use | Compiler Plugin Java release target property |
| `.mvn/wrapper/*` | Maven Wrapper files: selected Maven distribution and launch script | `maven.config`/`jvm.config` files |
| Surefire `argLine` | JVM arguments for forked test processes per Surefire config | Main JVM running Maven |

One common confusion: `-Ddemo.label=value` in `maven.config` can be used in `pom.xml` via `${demo.label}`, yet it does not insert a new `<property>` element into the source POM. Likewise, a JVM system property in `jvm.config` belongs to the Maven process; it **does not become an environment variable** and is not guaranteed to appear as a property of the deployed program.

`settings.xml` is essential for proxies, mirrors, and credentials; `.mvn` files are **not a valid place to commit passwords or tokens**. Since Git is typically shared and Maven logs can print some configuration values, keep sensitive data inside CI secret mechanisms or properly managed user configuration.

## 8. Common Errors and How to Diagnose Them

### 8.1. "Maven reports Unrecognized option when adding `-Xmx`"

`-Xmx512m` is a **JVM argument**, while `-X` is a **Maven CLI option enabling debug logging**. Putting `-Xmx512m` into `maven.config` causes Maven to reject the argument. Move heap settings to `jvm.config` or `MAVEN_OPTS`; use Maven's `-X` only when debugging.

### 8.2. "Multiple arguments on one line worked on older Maven, failed on Maven 3.9"

Maven 3.9 requires each **Maven argument** in `maven.config` to sit on its own line. Split `-B -U` into two lines `-B` and `-U`; then check the Maven version with `mvn --version`. Do not blame the POM or JDK when the config file syntax is wrong.

### 8.3. "Added a comment to `jvm.config` and Maven refused to start"

In Maven 3, `jvm.config` does not support `# ...` comment lines. Remove those lines; place documentation in a README or team guide. Maven 4 adds support, so if Maven 3 compatibility is required, avoid comments.

### 8.4. "Increased Maven heap, yet forked tests still throw `OutOfMemoryError`"

`jvm.config` affects the Maven JVM, not automatically the heap of JVMs forked by Surefire to run tests. Inspect Surefire/Failsafe configuration, fork settings, and `argLine`, as well as actual CI RAM. Do not set `-Xmx` too high if the container lacks sufficient total RAM.

### 8.5. "`-D` is declared, yet the Java app does not see it"

`-D` in `maven.config` is a Maven user property. It does not automatically become a system property on the app JVM invoked later with `java`. To pass values to the application, choose an explicit mechanism: controlled resource filtering, runtime config file, runtime environment variable, or `java -D...` at startup. Never store secrets via resource filtering just because variable substitution is handy.

### 8.6. "Personal machine differs from CI even though both files are committed"

Verify whether Maven actually ran in the right project root with the same Maven/Wrapper; whether options of the same name were passed via CLI, `MAVEN_OPTS`, or `MAVEN_ARGS`; whether files were ignored by Git; and whether profiles or settings differ. Read the actual Maven command invoked in CI instead of relying solely on a README.

### 8.7. "Maven uses the right heap yet fails with `UnsupportedClassVersionError`"

This is a class/JDK or plugin version issue, not a heap shortage. Check `mvn --version` to see which Java runtime Maven is using, and inspect `maven.compiler.release`, Toolchains config, and target Java runtime. `jvm.config` cannot download or install a compatible JDK.

### 8.8. "Adding `-o` to `maven.config` prevents teammates from downloading dependencies"

`-o` enables Maven offline mode. Committing it as a repository default causes errors for anyone whose local repository lacks a plugin or artifact. Use it only as an intentional policy for environments with pre-seeded caches; for a single job's needs, pass the CLI flag in that job.

## 9. Adoption Workflow for Teams and CI

1. **Standardize the Maven version**: use Maven Wrapper when appropriate, noting Maven 3.9+ and especially the one-argument-per-line rule in `maven.config`.
2. **Separate parameter types properly**: options after `mvn` → `maven.config`; Maven JVM startup flags → `jvm.config`; build/plugin/dependency config → POM.
3. **Choose safe shared defaults**: `-B` or explicit non-sensitive user properties are good examples; avoid committing `skipTests`, `offline`, or `deploy` as unreviewed mandatory behavior.
4. **Keep secrets outside the repository**: put credentials/mirrors in properly managed config sources; never commit tokens into `-D` or resource filters.
5. **Account for Maven 3/4 differences**: comments in `jvm.config`, precedence between `MAVEN_OPTS` and `jvm.config`, and per-line argument handling in `maven.config`.
6. **Run clean builds locally and on CI**: `mvn clean verify`; inspect Maven/JDK versions, effective POM, test results, and resource usage.
7. **Verify at the right scope**: if tuning the Maven JVM, do not inspect only the Java app; if controlling a plugin with a user property, confirm the plugin actually reads it; if only one module needs a change, prefer module-level POM configuration.

When managing project policies, `.mvn` files should serve as **readable, reviewable, verifiable defaults**. The goal is not moving every script flag into files, but making clear what belongs to **Maven CLI**, what belongs to the **JVM running Maven**, and what belongs to the **POM model or application**.

## 10. Key Takeaways and Official References

- `.mvn/maven.config` supplies **Maven CLI arguments** shared by the project. Starting in Maven 3.9, put each argument on its own line.
- `.mvn/jvm.config` supplies **JVM arguments for the Maven process**, not automatically forwarded to the Java app or forked test JVMs.
- `-D` in the two files starts from different mechanisms (Maven user property vs. Java system property), though both can influence POM/plugin/resource processing.
- Neither file replaces the POM, `settings.xml`, Maven Wrapper, or security setup; nor are they inherited per module.
- Use a real runnable example to verify both build-time filtered values and separate runtime JVM behavior.

Official sources:

- [Apache Maven — Configuring Apache Maven](https://maven.apache.org/configure.html)
- [Apache Maven — Maven 3.9.0 release notes and `maven.config` syntax changes](https://maven.apache.org/docs/3.9.0/release-notes.html)
- [Apache Maven — Maven 3.9.3 release notes](https://maven.apache.org/docs/3.9.3/release-notes.html)
- [Apache Maven — Maven 4 configuring (JVM, launcher, properties)](https://maven.apache.org/ref/4-LATEST/configuring.html)
- [Apache Maven — Maven Resources Plugin: Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html)
- [Apache Maven — Maven Surefire Plugin: Fork Options](https://maven.apache.org/surefire/maven-surefire-plugin/examples/fork-options-and-parallel-execution.html)
