# Using help:active-profiles and Effective POM to Diagnose Maven Profiles

## 1. Problem: Same Project, Why Do Two Machines Build Differently?

Maven profiles allow modifying part of the build configuration by environment. With profiles, the same `pom.xml` can use different properties, repositories, plugins, or build settings on a developer machine, CI, and a test environment. However, this is also a source of hard-to-find bugs:

- Machine A builds successfully, while Machine B uses a different dependency version or plugin configuration.
- `mvn package` produces a resource with `LOCAL`, while CI produces `CI`.
- The POM author believes profile `dev` is always on, yet it gets disabled when another profile activates.
- A profile resides in one machine's user `settings.xml`, so teammates do not see it in the POM.
- A multi-module project has different effective configurations between the parent and individual modules.
- A user passes `-Pci` without knowing whether Maven actually applied it.

The most effective diagnostic approach is to **separate two questions**:

1. **Which profiles are active?** Run `mvn help:active-profiles`.
2. **What is the actual POM configuration after applying those profiles?** Run `mvn help:effective-pom`.

Both goals belong to the **Maven Help Plugin**. They are tools for *reading/explaining the build model*; invoking them is not equivalent to running compile/test/package and does not modify the POM.

## 2. Quick Comparison of Diagnostic Commands

| Command | Question Answered | Key Thing to Understand |
| --- | --- | --- |
| `mvn help:active-profiles` | Which profiles are activated in the current Maven invocation? | Lists profile IDs/sources; does not show the full configuration contributed by each profile |
| `mvn help:all-profiles` | Which profiles are declared/available in the project context? | Useful when an expected profile is not active |
| `mvn help:effective-pom` | What does the effective project POM look like after inheritance, defaults, and active profiles? | Used to inspect `properties`, `dependencies`, `build/plugins`, repositories, etc. |
| `mvn help:effective-pom -Dverbose=true` | Can effective elements be traced back to source files/locations? | On Help Plugin versions supporting `verbose`, adds XML comments indicating element sources |
| `mvn help:evaluate -Dexpression=app.mode -q -DforceStdout` | What value does Maven evaluate for a specific expression/property? | Faster than reading the full effective POM when only one value is needed |
| `mvn help:effective-settings` | What is the merged settings configuration? | Distinct from effective POM; may contain private data that must be protected |
| `mvn -version` | Which Maven, JVM, Java home, and OS are in use? | Essential when suspecting JDK/OS-based profile activation |

Note on invocation: `help:active-profiles` and `help:effective-pom` are plugin **goals**, not default lifecycle phases like `test` or `verify`. To accurately diagnose a specific build's configuration, use the exact same POM, settings, JDK, user properties, and relevant `-P`/`-D` options as that build.

## 3. Where Are Profiles Defined and Activated?

Common profile sources:

| Source | Where Defined | Common Pitfall |
| --- | --- | --- |
| Project profile | `<profiles>` in `pom.xml` | Existing in the file does not mean it is active |
| User settings profile | `~/.m2/settings.xml` | Applies only in environments reading those settings |
| Global settings profile | `conf/settings.xml` of the Maven installation | Easily differs across machines or Maven Wrapper |
| Parent POM profile | Profile in a parent POM | Profiles are not inherited verbatim; configurations **applied by active profiles** can enter the inherited model |
| CLI | `-Pprofile-id` | Explicitly activates by ID if the profile exists in the applicable context |

Beyond `-P`, Maven supports `<activation>` conditions such as `activeByDefault`, JDK, OS, system/CLI properties, and file existence. Profiles in settings can also be selected via `<activeProfiles>`.

**An active profile does not mean every module receives the same result.** Each POM has its own inheritance context, property evaluation, and profile application. When comparing multi-module builds, inspect the model of the exact module having the issue.

### 3.1. Example Default-Enabled Profile

~~~xml
<profile>
    <id>local</id>
    <activation>
        <activeByDefault>true</activeByDefault>
    </activation>
    <properties>
        <app.mode>LOCAL</app.mode>
    </properties>
</profile>
~~~

`activeByDefault` is the default state **within that POM's profile container**. When another profile in the same POM is activated (via CLI or matching activation), the `local` profile in active-by-default mode is typically deactivated. This is a common reason default values disappear when running `-Pci`.

### 3.2. Example Activation When a CLI Property Is Present

~~~xml
<profile>
    <id>ci</id>
    <activation>
        <property>
            <name>build.ci</name>
            <value>true</value>
        </property>
    </activation>
    <properties>
        <app.mode>CI</app.mode>
    </properties>
</profile>
~~~

This configuration allows enabling `ci` with `-Dbuild.ci=true`, **without** `-Pci`. If `-Dbuild.ci=false` is passed, `value=true` is not satisfied, so this profile is not activated by that property condition.

Conversely, passing `-Pci` requests explicit activation of `ci`; `build.ci` does not need to exist to satisfy implicit activation.

## 4. Java 17 Hands-On Project: Seeing Profile Changes Clearly

Create the project directory:

~~~text
profile-diagnostics/
├── pom.xml
└── src/
    └── main/
        ├── java/example/ProfileApp.java
        └── filtered-resources/build.properties
~~~

We want Maven to transform `build.properties` at build time so Java reads the configuration selected by the profile. This lesson uses the `@name@` delimiter in resource filtering to avoid confusion between build-time Maven tokens and runtime framework placeholders.

### 4.1. Complete `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>profile-diagnostics</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <app.banner>BASE</app.banner>
        <app.mode>base</app.mode>
    </properties>

    <build>
        <resources>
            <resource>
                <directory>src/main/filtered-resources</directory>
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
                <configuration>
                    <delimiters>
                        <delimiter>@</delimiter>
                    </delimiters>
                    <useDefaultDelimiters>false</useDefaultDelimiters>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>local</id>
            <activation>
                <activeByDefault>true</activeByDefault>
            </activation>
            <properties>
                <app.banner>LOCAL</app.banner>
                <app.mode>local</app.mode>
            </properties>
        </profile>
        <profile>
            <id>ci</id>
            <activation>
                <property>
                    <name>build.ci</name>
                    <value>true</value>
                </property>
            </activation>
            <properties>
                <app.banner>CI</app.banner>
                <app.mode>ci</app.mode>
            </properties>
        </profile>
    </profiles>
</project>
~~~

Explanation:

- Project-level `app.banner=BASE` and `app.mode=base` act as fallbacks when no profile overrides them.
- `local` activates by default and sets `LOCAL/local`; `ci` sets `CI/ci` when activated.
- `<maven.compiler.release>17</maven.compiler.release>` selects Java 17 language/API target for the Compiler Plugin. Requires JDK 17+ and a compatible Maven version.
- The Resources Plugin filters only `build.properties`; it does not rewrite literal strings inside Java code. Plugin versions are pinned to keep the example stable, without implying they are the latest releases.
- `app.mode` is a project-named property, not a built-in Maven execution mode; the application simply reads the filtered value.

### 4.2. Resource File Before Maven Filtering

Create `src/main/filtered-resources/build.properties`:

~~~properties
banner=@app.banner@
mode=@app.mode@
version=@project.version@
~~~

In the source file, these are placeholders. When Maven runs `process-resources` or a later phase such as `package`, the plugin writes `target/classes/build.properties` after filtering. `@project.version@` is replaced by the current project version.

If built without `ci`, the expected target file is:

~~~properties
banner=LOCAL
mode=local
version=1.0.0
~~~

If `ci` is activated, the expected target file is:

~~~properties
banner=CI
mode=ci
version=1.0.0
~~~

### 4.3. Java 17 Reading the Filtered Resource

Create `src/main/java/example/ProfileApp.java`:

~~~java
package example;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class ProfileApp {
    private ProfileApp() {
    }

    public static void main(String[] args) throws IOException {
        Properties props = new Properties();

        try (InputStream input =
                     ProfileApp.class.getResourceAsStream("/build.properties")) {
            if (input == null) {
                throw new IllegalStateException("Missing build.properties");
            }
            try (InputStreamReader reader =
                         new InputStreamReader(input, StandardCharsets.UTF_8)) {
                props.load(reader);
            }
        }

        System.out.println("banner=" + props.getProperty("banner"));
        System.out.println("mode=" + props.getProperty("mode"));
        System.out.println("version=" + props.getProperty("version"));
    }
}
~~~

Using `Properties.load(Reader)` with UTF-8 explicitly controls encoding; the legacy `InputStream` overload uses different decoding rules. In this example all output is ASCII, yet this approach remains safe if the banner later contains Unicode characters.

The application never queries Maven about active profiles. It only sees the file Maven generated on the classpath. Thus running Java checks **which configuration reached the artifact/resource**, whereas `help:active-profiles` and `effective-pom` determine **what Maven selected during the build**.

## 5. Run 1: Diagnosing the Default Build

From the directory containing `pom.xml`, run:

~~~bash
mvn -version
mvn -B -ntp help:active-profiles
~~~

With the sample POM and assuming no settings/CLI activate other profiles, look for profile ID **`local`** in the `help:active-profiles` output. Project name, INFO lines, and message formatting depend on the Maven Help Plugin, so do not memorize log excerpts by line number.

Next, write the effective POM to a file:

~~~bash
mvn -B -ntp help:effective-pom -Doutput=effective-local.xml
~~~

Open `effective-local.xml` and locate `<properties>`; expect to find result properties like:

~~~xml
<app.banner>LOCAL</app.banner>
<app.mode>local</app.mode>
~~~

This is an **excerpt** of the effective POM, not standalone XML. An effective POM is typically much longer than the source POM because it includes the Super POM, parent inheritance, defaults, and plugin configurations resolved by Maven.

Then build and run the program:

~~~bash
mvn -B -ntp clean package
java -cp target/classes example.ProfileApp
~~~

**Exact stdout of just the `java` command under the default setup in the example**:

~~~text
banner=LOCAL
mode=local
version=1.0.0
~~~

`mvn package` does not invoke `ProfileApp.main`. The evidence to cross-check is that `local` is active, the effective POM shows `LOCAL/local`, the filtered resource contains matching values, and Java prints those exact two values.

## 6. Run 2: Activating `-Pci` and Comparing

In the same project context, just add `-Pci`:

~~~bash
mvn -B -ntp -Pci help:active-profiles
mvn -B -ntp -Pci help:effective-pom -Doutput=effective-ci.xml
mvn -B -ntp -Pci clean package
java -cp target/classes example.ProfileApp
~~~

Expected results when no other profiles are unintentionally activated:

- `help:active-profiles` lists **`ci`**, and no longer lists `local` as active-by-default in the same POM.
- `effective-ci.xml` has `app.banner=CI` and `app.mode=ci` in the effective model.
- Maven regenerates `target/classes/build.properties` after `clean package` with `CI/ci`.
- Java prints exactly:

~~~text
banner=CI
mode=ci
version=1.0.0
~~~

**Pitfall to avoid:** if you run `mvn -Pci help:active-profiles` and then `mvn package` **without `-Pci`**, inspecting profiles in the first command **does not save that profile for the second command**. The `-P` flag applies only to the invoked Maven process; it does not modify `pom.xml` or create persistent terminal state.

Therefore, when debugging a CI build, take **the exact command line CI ran** and pass the same `-P`, `-D`, and `-s` flags to the Help Plugin commands.

## 7. Run 3: Profile Enabled by `-D`, Without `-P`

In the example, the `ci` profile has the condition:

~~~xml
<activation>
    <property>
        <name>build.ci</name>
        <value>true</value>
    </property>
</activation>
~~~

Run:

~~~bash
mvn -B -ntp -Dbuild.ci=true help:active-profiles
mvn -B -ntp -Dbuild.ci=true help:effective-pom -Doutput=effective-property.xml
mvn -B -ntp -Dbuild.ci=true clean package
java -cp target/classes example.ProfileApp
~~~

Expected result: `ci` is active, `local` is disabled because another profile in the same POM activated, and Java again prints:

~~~text
banner=CI
mode=ci
version=1.0.0
~~~

Change `-Dbuild.ci=true` to `-Dbuild.ci=false` and check again: `ci` is not activated by the `value=true` condition; assuming no other triggers, `local` returns.

**Distinguish clearly:**

- `-Pci`: instructs Maven to select the **profile with ID `ci`**.
- `-Dbuild.ci=true`: sets a **user property**; the `ci` profile in this example happens to use this property as its activation condition.
- `-Dapp.banner=CLI`: sets a property; it **does not automatically** activate `ci` because the POM has no activation condition checking `app.banner`.

For a property-activated profile, check the exact **key name and value** inside `<activation>`, not just the profile name.

## 8. `help:active-profiles`: How to Read the Output Correctly

The goal lists profiles **currently active for the present build**, often with information about declaration source. A simplified sample output:

~~~text
The following profiles are active:
 - ci (source: ...)
~~~

The lines above only **illustrate format**, with no guarantee every Maven version prints the exact same text. When reading the output, answer:

1. **Which IDs are active?** E.g., `local`, `ci`, or a profile from settings.
2. **Where does each profile come from?** Project POM, settings, or the source reported by the Help Plugin. The same ID appearing in two places may not mean identical configuration.
3. **Did I reproduce the exact command?** Compare `-P`, `-D`, `-s`, JDK, working directory, and settings profiles.
4. **Did the command run on the right module?** In multi-module builds, `help:active-profiles` behaves as an aggregator-style goal; pay attention to output per project/context rather than assuming all modules share the same active profiles.
5. **Does the expected profile exist?** If missing, run `mvn help:all-profiles` and inspect relevant config files.

You can save the output instead of only reading stdout. The Help Plugin's `active-profiles` goal accepts an `output` parameter:

~~~bash
mvn -B -ntp -Pci help:active-profiles -Doutput=active-ci.txt
~~~

`active-ci.txt` is handy for comparing two runs or filing a reviewed bug report. Even though it mainly lists profile IDs, project names, paths, or infrastructure details in surrounding logs may still be internal data.

**Do not conclude a profile "did not activate" just because the final value matches the default.** It might be active without overriding the property you checked, or another profile might have overridden it. Conversely, do not conclude a profile is active just because a property has a similar name. Use `help:active-profiles` output to confirm the ID directly.

## 9. `help:effective-pom`: Observing the Actual Configuration

Basic command:

~~~bash
mvn help:effective-pom
~~~

Maven computes the **effective POM** from the project model: current POM, parent, Super POM, plugin/dependency management, active profiles, and defaults. The Help Plugin docs describe this goal as displaying the effective POM for the build, factoring in active profiles.

For easier reading, write it to a file:

~~~bash
mvn -B -ntp -Pci help:effective-pom -Doutput=effective-ci.xml
~~~

Do not copy an effective POM back into `pom.xml` as a final edit: it is a **diagnostic output** containing expanded defaults and inherited configurations that vary by environment.

### 9.1. Sections to Inspect in the Effective POM

| Symptom | XML Section to Inspect | Question |
| --- | --- | --- |
| App gets wrong property | `<properties>` | What values do `<app.mode>` and `<app.banner>` have? |
| Build uses wrong Java version | `<properties>`, `<build><plugins>` | Are `maven.compiler.release` and compiler plugin config right? |
| Plugin execution exists only on CI | `<build><plugins><plugin><executions>` | Are the execution and goal actually present in the effective model? |
| Dependency uses strange version | `<dependencies>`, `<dependencyManagement>` | Does the version come from direct declaration, parent, or BOM? |
| Repository changed | `<repositories>`, `<pluginRepositories>` | Did a profile/settings add a repository? |
| Test parameters changed | `<plugin><configuration>`, skip properties | Are `skipTests` or Surefire/Failsafe configs accurate? |
| Resource filtering did not happen | `<build><resources>`, Resources Plugin | Are directory, filtering, and delimiters actually applied? |

**Limitations of the effective POM:** the effective model is not a log of executed goals. Seeing a plugin declaration does not prove a check goal ran; check lifecycle bindings, executions, build logs, and actual reports. Nor is the effective POM a complete dump of all values computed dynamically by CLI, environment, transport, or plugins at execution time.

### 9.2. Using `-Dverbose=true` to Trace Origins

Per Maven Help Plugin docs, `verbose` adds comments indicating the source of XML elements:

~~~bash
mvn -B -ntp -Pci help:effective-pom -Dverbose=true -Doutput=effective-ci-verbose.xml
~~~

On Help Plugin versions supporting `verbose` (version 3.5.2 docs list this parameter), XML comments can point out whether an element originated from the current POM, parent, or default sources. This is a **source-tracing aid**, not proof that a profile activated for a single reason or that every property overrode properly.

For high reproducibility, invoke the plugin with an explicit version:

~~~bash
mvn -B -ntp -Pci org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-ci-verbose.xml
~~~

The advantage here is independence from how Maven resolves the `help` prefix across environments; however, you still need to compare JDK, Maven, settings, parent/dependencies, and other inputs.

Do not treat `-Dverbose=true` as a global flag forcing **all** plugins to print debug output. In this example, it is a `verbose` parameter handled by the Help Plugin. To debug Maven itself, `-X` serves a different purpose and risks exposing sensitive data in logs.

## 10. When You Only Need One Value: `help:evaluate`

To inspect a single property, you often do not need to read thousands of lines of XML. On the project above:

~~~bash
mvn -q -Pci help:evaluate -Dexpression=app.mode -DforceStdout
~~~

Expected main output for the expression:

~~~text
ci
~~~

Under the default configuration:

~~~bash
mvn -q help:evaluate -Dexpression=app.mode -DforceStdout
~~~

Expected result:

~~~text
local
~~~

You can also inspect built-in model values:

~~~bash
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
mvn -q help:evaluate -Dexpression=project.artifactId -DforceStdout
~~~

In this example, they return `1.0.0` and `profile-diagnostics` respectively. Run the two commands **separately**; each invocation answers one expression. Depending on the Help Plugin version, initial plugin download logs and quiet-mode behavior may affect console output, so focus on the evaluated value.

A correctly evaluated property does not prove a plugin used it. To diagnose program output, trace `help:evaluate` → `effective-pom` → `target/classes/build.properties` → Java runtime as shown in the example.

## 11. Distinguishing Effective POM from Effective Settings

A common mistake: the effective POM looks right, yet Maven still downloads artifacts from another repository or uses unexpected credentials. The cause may lie in **settings**, not just the POM.

- `help:effective-pom` explains the **project model**: properties, dependencies, build, plugins, profile effects, etc.
- `help:effective-settings` explains **merged settings**: mirrors, servers, proxies, activeProfiles, and user/global settings configuration.

Command:

~~~bash
mvn help:effective-settings
~~~

If CI uses a dedicated settings file:

~~~bash
mvn -s path/to/ci-settings.xml help:effective-settings
mvn -s path/to/ci-settings.xml -Pci help:active-profiles
mvn -s path/to/ci-settings.xml -Pci help:effective-pom -Doutput=effective-with-ci-settings.xml
~~~

In all three commands, Maven is instructed to use the **same user settings**. If you omit `-s` during diagnostics when CI passed `-s`, the comparison will be misleading.

**Security:** `effective-settings` and `settings.xml` can contain internal repositories, server IDs, account names, and sensitive data. Some Help Plugin versions mask passwords by default, yet **you cannot assume the entire output is safe to publish**. Never enable `showPasswords=true`, never share raw settings files, and never paste tokens in logs. When asking for help, share only reviewed excerpts and redact internal hosts/paths/credentials.

## 12. Profile Activation Types to Review

`help:active-profiles` shows the result; to understand **why** a profile activated, inspect activation conditions and the environment.

### 12.1. By JDK

Illustrative profile snippet (**not a complete POM file**):

~~~xml
<profile>
    <id>jdk17plus</id>
    <activation>
        <jdk>[17,)</jdk>
    </activation>
    <properties>
        <build.jdk.group>modern</build.jdk.group>
    </properties>
</profile>
~~~

Range `[17,)` means JDK 17 or newer. To check the JDK running Maven, run `mvn -version`; `JAVA_HOME`, Maven Toolchains, and the compiler JDK can introduce differences to analyze. `jdk` activation checks the JDK running Maven, not merely `maven.compiler.release` in the POM.

### 12.2. By OS

~~~xml
<profile>
    <id>windows-only</id>
    <activation>
        <os>
            <family>Windows</family>
        </os>
    </activation>
    <properties>
        <build.platform>windows</build.platform>
    </properties>
</profile>
~~~

Check the OS and active profile names with `mvn -version` and `help:active-profiles`. Linux and Windows CI runners can activate different profiles even with identical POM and source code.

### 12.3. By Property

~~~xml
<profile>
    <id>run-analysis</id>
    <activation>
        <property>
            <name>analyze</name>
        </property>
    </activation>
    <properties>
        <analysis.enabled>true</analysis.enabled>
    </properties>
</profile>
~~~

With this setup, `-Danalyze` activates the profile based on **property presence**, unlike the exact `true` value check in the `build.ci` example.

Do not use properties declared inside the POM's own `<properties>` as a circular self-activation mechanism. Maven evaluates property activation early from eligible sources (like system/CLI properties), rather than activating a profile simply because a key is declared inside it.

### 12.4. By File Existence

~~~xml
<profile>
    <id>local-config</id>
    <activation>
        <file>
            <exists>local.build.flag</exists>
        </file>
    </activation>
    <properties>
        <local.config.detected>true</local.config.detected>
    </properties>
</profile>
~~~

This snippet illustrates a user-managed marker file. If the file exists where Maven evaluates the condition, the profile activates; otherwise, it stays inactive under that condition. Diagnostics must check relative/absolute paths, CI checkout/cleanup behavior, filenames, and file permissions. Do not assume Maven creates `local.build.flag` itself.

**Warning about interpolation in file activation:** at profile activation time, many POM properties are not yet available; do not rely on `${project.build.directory}` inside `<activation><file>` to compute paths. For stability, use explicit paths or variable sources documented by Maven.

### 12.5. Default Profiles, Multiple Profiles, and Declaration Order

If `local` uses `activeByDefault=true` and `ci` activates in the **same POM**, the default profile turns off. If two profiles **are both active** and set the same property, Maven follows ordering/precedence rules when merging; declaration order within the same source can dictate the final value. Do not guess with intuition like "later `-P` flag wins": verify with `help:active-profiles` and `effective-pom` using the exact same command.

When multiple profiles are active, they are **merged** into the project model; a later profile does not necessarily erase the entire prior profile. Each element category (properties, plugins, repositories) has its own merge rules.

## 13. Settings Activation and Cross-Machine Differences

User settings may contain:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <profiles>
        <profile>
            <id>corp-repo</id>
            <repositories>
                <repository>
                    <id>team-deps</id>
                    <url>https://repo.example.org/repository/internal</url>
                </repository>
            </repositories>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>corp-repo</activeProfile>
    </activeProfiles>
</settings>
~~~

This is an **illustrative** file; `repo.example.org` only represents an internal repository and cannot be used for a live build without substituting a working server. A settings profile can add repositories, pluginRepositories, and properties within Maven's allowed scope. It cannot edit the entire POM like a project profile; for instance, you cannot arbitrarily put a complete `<build>` section into a settings profile.

When Machine A uses user settings containing `corp-repo` and Machine B does not, both can resolve from different repositories despite checking out the same commit.

Verification commands:

~~~bash
mvn help:active-profiles
mvn help:effective-settings
mvn help:effective-pom -Doutput=effective.xml
~~~

If CI uses a separate settings file, repeat with `-s` pointing to that file. Never assume a `settings.xml` inside the repository is automatically read as user settings; the default path is usually `~/.m2/settings.xml` unless `-s` is passed.

## 14. In Multi-Module Projects: Inspect the Right POM

Suppose:

~~~text
company-project/
├── pom.xml
├── core/
│   └── pom.xml
└── service/
    └── pom.xml
~~~

The parent POM has `<modules>`, and each module can declare its own parent and profiles. A `ci` profile defined in the parent **does not automatically exist as an independently activatable profile in child POMs** simply because they inherit from the parent. Maven processes profiles early and can inherit the **effects** of active profiles, not monolithic profile definitions.

Separate two questions:

1. "Is profile ID `ci` active in the target project/module?"
2. "What plugins/properties does module `service` end up with after inheritance and profile effects?"

Example check from project root:

~~~bash
mvn -f service/pom.xml -Pci help:effective-pom -Doutput=service-effective.xml
~~~

This command only **illustrates targeting a specific POM**; ensure parent paths/dependencies are resolvable, profile `ci` exists in a valid context, and the environment matches the real build. In reactor builds using `-pl service` or `-am`, module selection and profile options also affect scope; do not equate `help:active-profiles` run at the aggregator root with results inside every module.

When using `-f service/pom.xml`, check actual `-Doutput=...` paths and the working directory; do not guess output file locations intuitively when Maven changes the project context. Read logs or specify explicit paths when needed.

## 15. Technique for Diffing Two Effective POMs

A common issue is "CI resolves different dependencies than local". A reproducible workflow:

~~~bash
mvn -B -ntp help:active-profiles -Doutput=profiles-local.txt
mvn -B -ntp help:effective-pom -Doutput=effective-local.xml

mvn -B -ntp -Pci help:active-profiles -Doutput=profiles-ci.txt
mvn -B -ntp -Pci help:effective-pom -Doutput=effective-ci.xml
~~~

Then compare:

- **Active ID lists** in `profiles-local.txt` vs. `profiles-ci.txt`.
- **`<properties>`**: keys for Java, dependency/plugin versions, and environment.
- **`<dependencies>` / `<dependencyManagement>`**: whether declared dependencies or managed versions differ.
- **`<build><plugins>`**: how plugins/executions/configurations changed.
- **`<repositories>` / `<pluginRepositories>`**: whether any profile added extra download sources.
- **`<build><resources>`**: whether paths, filtering, or delimiters changed.
- **`<profiles>`** in source files: whether activation conditions differ from assumptions.

Use your OS or IDE diff tool to compare the two XMLs. Because the effective POM includes comments and defaults, focus on **elements relevant to the bug** rather than expecting identical files when build targets differ.

To trace where a field came from, export the verbose version:

~~~bash
mvn -B -ntp -Pci help:effective-pom -Dverbose=true -Doutput=effective-ci-verbose.xml
~~~

One crucial caveat: **the effective POM only reflects the model for that invocation**. If the actual build included `-DskipTests`, `-Dmaven.compiler.release=21`, or a different Maven `settings.xml`, diffing without those inputs is inconclusive. Record all affecting factors, redacting secrets before saving or sharing.

## 16. Diagnosing Common Symptoms

### 16.1. `-Pci` Does Not Change Configuration

1. Run `mvn -Pci help:active-profiles` to confirm the ID.
2. Run `mvn help:all-profiles` if you suspect a typo or profile in another file.
3. Open `effective-ci.xml` to see which properties/plugins actually changed.
4. If the ID is active yet config did not change, verify whether the profile actually declares the target element, whether another profile overrides it, or whether any build/plugin consumes it.
5. Check that the actual build command also includes `-Pci`.

### 16.2. Local Uses `local`, CI Uses `ci`

1. Compare `-P`, `-Dbuild.ci=true`, environment, and settings.
2. Check `local`'s `<activeByDefault>` and `ci`'s `<activation>`.
3. Run `help:active-profiles` in both environments; **do not run on one machine and guess the other**.
4. Export effective POMs with identical inputs and compare relevant properties/plugins.

### 16.3. Profile Is Active Yet the JAR Still Contains Old Values

1. Read `help:effective-pom` to confirm the final property value.
2. Run `mvn clean package` **with the exact profile flags** to clear old artifacts.
3. Verify `target/classes/build.properties` is the filtered file.
4. Check resource directory, `<filtering>true</filtering>`, and `@...@` delimiters.
5. Verify you are executing the right classpath/JAR rather than an older artifact.
6. Inspect stdout; in the example, `banner=CI` should appear when built with `-Pci`.

### 16.4. Dependency or Plugin Versions Differ

1. Inspect `<properties>`, `<dependencyManagement>`, and `<pluginManagement>` in the effective POM.
2. Check parents/BOMs and profiles in the current POM or settings.
3. Distinguish the **declared** dependency version from the final **resolved** version. For the actual graph, use tools like Maven Dependency Plugin `dependency:tree`; the effective POM alone does not reveal all transitive dependency conflicts.
4. Inspect actual plugin executions via build logs and corresponding reports.

### 16.5. JDK or OS Profile Activates Incorrectly

1. Run `mvn -version` inside the exact failing shell/container/runner.
2. Compare `<activation><jdk>` or `<activation><os>` against real system info.
3. Do not assume `<maven.compiler.release>17</maven.compiler.release>` activates `<jdk>[17,)</jdk>` if Maven runs on another JVM.
4. If Toolchains are used, check both the toolchain JDK used to build and the JVM running Maven.

### 16.6. Confusing Mirrors and Repositories

1. Inspect `help:effective-pom` to see repositories contributed by the project model.
2. Inspect `help:effective-settings` to see mirrors, activeProfiles, servers, and proxies in environment config.
3. Remember a mirror can redirect where requests actually go, even though the effective POM still shows the original repository.
4. Check sanitized logs to see which repository ID was selected.
5. Do not alter credentials or disable TLS before identifying the root cause.

## 17. Distinguishing "Profile Exists", "Profile Is Active", and "Effect Applied"

Three verification levels are frequently confused:

| Level | Primary Evidence | What Remains Unproven |
| --- | --- | --- |
| **Declared** | `<profile><id>ci</id>` exists or `help:all-profiles` lists it | Does not prove the profile is active |
| **Activated** | `help:active-profiles` lists `ci` | Does not show how final properties/plugins were merged or overridden |
| **Entered effective model** | `effective-pom` shows the expected configuration | Does not prove goals executed or runtime artifacts contain the right values |
| **Executed/Packaged** | Build log, test reports, filtered resources, actual artifact | Does not prove all production scenarios pass |

When debugging, proceed in order. Reading only the source POM and skipping `active-profiles` can easily blame a profile that never activated. Reading only `active-profiles` without `effective-pom` hides which field won when multiple profiles contributed configuration.

## 18. Common Pitfalls and How to Avoid Them

| Reasoning Error | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| "Profile is in the POM so it's enabled" | Profile may be inactive | `help:active-profiles` |
| "`activeByDefault` is guaranteed always on" | Turns off when another profile in the same POM activates | Check activation + real output |
| "Running Help Plugin once remembers the profile for later commands" | `-P`/`-D` apply only to that invocation | Pass all flags on every invocation |
| "Effective POM is the source POM to commit" | It is a merged diagnostic output | Keep source POM; edit only needed parts |
| "Identical effective POMs guarantee identical builds" | JDK, settings, environment, CLI, and repositories still affect it | Record all conditions |
| "`help:active-profiles` shows which plugins ran" | It only lists active profiles | Check build logs/executions |
| "Parent profile definitions are inherited verbatim by children" | Maven only inherits applied effects of active profiles | View child module's effective POM |
| "`-Dbuild.ci=false` still triggers `value=true`" | Condition checks value equality | Inspect activation XML |
| "Resource updates automatically if `app.banner` is right" | Resource requires proper filtering | Check `<resources>` and `target/classes` |
| "Can paste raw effective settings when asking for help" | Output may contain private data | Review and redact before sharing |

A subtler pitfall is **identical profile IDs across different sources**. Do not conclude from the ID name: settings profiles and project profiles cannot declare the same fields; inspect both the source and final effect in the model.

## 19. Standard Diagnostic Workflow for a Profile-Related Build Failure

You can follow this workflow during pair programming or CI debugging:

1. **Record the concrete symptom:** which module, output file, plugin, dependency, or test differs from expectations.
2. **Capture context:** commit/source revision, `mvn -version`, Maven Wrapper (if any), working directory, `-f`, `-pl`, `-am`, `-P`, `-D`, and `-s`.
3. **Identify active profiles:** run `help:active-profiles` with the **exact** flags of the failing build.
4. **Identify available profiles:** run `help:all-profiles` if needed.
5. **Inspect final configuration:** run `help:effective-pom -Doutput=...`, adding `-Dverbose=true` if tracing sources.
6. **Evaluate specific keys:** run `help:evaluate` if a particular property is central.
7. **Inspect settings if repositories/credentials/mirrors are involved:** run `help:effective-settings` securely.
8. **Cross-check with the real build:** examine plugin executions, test reports, filtered files, and artifacts. Do not rely solely on the model.
9. **Fix the root cause at the source:** profile activation, properties, parent, plugin configuration, settings, or CI command.
10. **Re-run under the same conditions:** confirm results changed at both layers — model and actual output.

Sample commands on the example project when an issue occurs in profile `ci`:

~~~bash
mvn -version
mvn -B -ntp -Pci help:active-profiles -Doutput=profiles-ci.txt
mvn -B -ntp -Pci help:effective-pom -Dverbose=true -Doutput=effective-ci.xml
mvn -q -Pci help:evaluate -Dexpression=app.mode -DforceStdout
mvn -B -ntp -Pci clean package
java -cp target/classes example.ProfileApp
~~~

Save diagnostic files outside directories deleted by `clean` if you want to keep them after building. `-B` is batch mode and `-ntp` suppresses transfer progress; they do not select profiles in place of `-P`.

## 20. Limitations and Safety When Using Diagnostic Tools

`help:effective-pom` can generate large XML files; `help:effective-settings` can contain repository/mirror hostnames, usernames, and private configuration. In organizations with internal infrastructure:

- Share only **relevant excerpts**, not entire files unnecessarily.
- Redact URLs/tokens, internal paths, usernames, and sensitive data per policy.
- Never enable password-display flags in settings tools.
- If `-X` must be used, remember debug logs expose much more info than normal logs; review before sharing.
- Do not commit `effective-*.xml` or settings dumps generated by CI unless explicitly cleared for publication.
- Avoid passing secrets in `-Dsecret=...` arguments as they can leak via shell history, process lists, and logs.
- Treat diagnostic outputs as snapshots of **a specific Maven invocation**, not guarantees about subsequent runs.

For missing profiles, Maven 4 enforces stricter rules when `-P` references an unresolvable ID; it provides `?` syntax in the ID list to mark optional profiles. Do not port this syntax to all Maven 3 versions assuming identical support. When investigating, check the exact Maven version running and its corresponding docs.

## 21. Self-Check Questions

1. **Which command reveals whether the `ci` profile is actually enabled?** `mvn -Pci help:active-profiles`.
2. **To know whether effective `app.mode` is `local` or `ci`, what should you use?** `help:effective-pom` or `help:evaluate -Dexpression=app.mode` with the same build flags.
3. **Why does `local` active-by-default turn off when running `-Pci`?** Because another profile in the same POM became active.
4. **How does `-Dbuild.ci=true` differ from `-Pci`?** The first creates a user property satisfying an activation condition; the second requests activating a profile by ID.
5. **Why does running `mvn -Pci help:active-profiles` followed by `mvn package` still yield `LOCAL`?** The `package` invocation omitted `-Pci`, reverting to default activation.
6. **Does `effective-pom` prove whether a test goal actually ran?** Not completely; inspect build logs and test reports.
7. **Should you diagnose CI using local settings when CI runs `-s ci-settings.xml`?** No; use the same settings to reproduce.
8. **Why does Java print `banner=CI` after `-Pci clean package`?** Maven filtering replaced `@app.banner@` in the resource before Java read it from the classpath.
9. **Does a profile defined in the parent automatically become a profile definition in every child module?** No; Maven applies profiles early and only applicable effects are inherited.
10. **When `help:active-profiles` is right yet the artifact is wrong, what is the next step?** Inspect effective POM, resource filtering, plugin executions, the exact JAR/classpath, and rebuild cleanly with the same flags.

## 22. Checklist Before Concluding the Root Cause

- [ ] Checked `mvn -version`, JDK, working directory, project/module, and exact command.
- [ ] Listed active profiles with `help:active-profiles` in the right context.
- [ ] If a profile is missing, checked `help:all-profiles` and activation conditions.
- [ ] Exported `help:effective-pom` with the exact `-P`, `-D`, `-s` flags and inspected relevant elements.
- [ ] When tracing parent/profile origins, enabled `-Dverbose=true` on a supported Help Plugin.
- [ ] Distinguished POM profiles, settings profiles, and inherited **effects** only.
- [ ] Checked specific values with `help:evaluate` where appropriate.
- [ ] Compared effective settings if mirrors/repositories/credentials are involved.
- [ ] Verified actual goal/build execution and fresh artifacts/resources/test reports.
- [ ] Avoided sharing secrets or unnecessary internal output.
- [ ] Fixed the actual configuration source and re-ran under reproducible conditions.

## Official Documentation

- [Apache Maven Help Plugin — active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html): goal listing active profiles and `output` parameter.
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): effective POM, `output`, `verbose`, and element sources.
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html): profile sources, activation, inheritance, activeByDefault, and multi-profile notes.
- [Apache Maven Help Plugin — Plugin Details](https://maven.apache.org/plugins/maven-help-plugin/plugin-info.html): roles of `active-profiles`, `all-profiles`, `effective-pom`, `effective-settings`, `evaluate`.
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): project model, inheritance, and how Maven forms the effective POM.
- [Apache Maven — Guide to Filtering Resources](https://maven.apache.org/guides/mini/guide-filtering-resources.html): injecting build properties into resource files in a controlled way.

**Remember:** `help:active-profiles` answers **"Which profiles did Maven enable?"**; `help:effective-pom` answers **"How do those profiles together with parent/defaults form the final project configuration?"**. For a complete diagnosis, continue cross-checking against **actual build commands, reports, and the real artifact** — always using the exact same environment context at every step.
