# `profiles` and `activeProfiles` in Maven `settings.xml`

## 1. Goal: Selecting Environment Configuration Without Editing the POM

A Maven project may be built on a personal laptop, a CI machine, or inside an organization's internal network. Those environments can differ in dependency servers, proxies, repository mirrors, and properties used during the build. Instead of modifying `pom.xml` every time the environment changes, Maven provides **profiles** to activate groups of settings conditionally or via explicit selection.

In `settings.xml`, the two key sections are:

- **`<profiles>`**: where profiles are **defined**, each with an `<id>` and permitted configuration groups.
- **`<activeProfiles>`**: where IDs of profiles that should **always be activated** when Maven reads that settings file are listed.

Definition and activation are **two separate steps**. A profile written inside `<profiles>` does not take effect automatically; it must be activated via `<activeProfiles>`, `-P`, or a matching `<activation>` condition.

After this lesson, you will be able to create a sample settings file, check which profiles are active, use properties from settings in a Java 17 build, and distinguish settings profiles from `pom.xml` profiles. You will also understand the risks when profiles reference repositories/mirrors or contain data that should not be public.

**Scope:** examples use Maven 3.x and a Java 17 project. Diagnostic details can vary by Maven/Help Plugin version; always note `mvn --version` in your real environment.

## 2. Where Is `settings.xml` Located and How Does Maven Read It?

Maven commonly uses two settings levels:

| Configuration level | Typical location | Scope |
| --- | --- | --- |
| Global settings | `<MAVEN_HOME>/conf/settings.xml` | Configuration for a Maven installation, applicable across users. |
| User settings | `~/.m2/settings.xml` | Configuration for the user account running Maven. |

On Windows, `~` refers to the user's home directory; verify the real path rather than copying Linux paths verbatim. Maven Wrapper, IDEs, or CI may use a separate Maven installation or settings file.

When both global and user settings exist, Maven merges them per the settings model; **user settings generally takes precedence for overlapping items**. Do not treat the two files as plain text concatenation.

You can specify an alternative **user settings** file for a single invocation:

~~~bash
mvn -s settings-lab.xml validate
~~~

The `-s` (or `--settings`) flag selects a replacement user settings file. It does not automatically merge everything from `~/.m2/settings.xml` into your test file; therefore, in a company with custom mirrors/proxies/credentials, running `-s` with a sample file lacking network settings can cause plugin downloads to fail. Maven also provides `-gs`/`--global-settings` to specify global settings for administrative purposes.

**Distinction:** `settings.xml` describes environment-specific Maven configuration, whereas `pom.xml` describes the project and things that belong with source code. Normally, never commit user settings containing tokens or passwords to Git.

## 3. Structure of `profiles` and `activeProfiles`

Example of a valid `settings.xml` file narrowed down to the relevant sections:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.0.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.0.0 https://maven.apache.org/xsd/settings-1.0.0.xsd">

    <profiles>
        <profile>
            <id>lab</id>
            <properties>
                <demo.message>Hello-from-settings-profile</demo.message>
            </properties>
        </profile>
    </profiles>

    <activeProfiles>
        <activeProfile>lab</activeProfile>
    </activeProfiles>
</settings>
~~~

Meaning of each part:

1. `<settings>` is the root element of the **Maven settings model**, not `<project>` from a POM.
2. `<profiles>` holds one or more `<profile>` definitions.
3. `<id>lab</id>` identifies the profile. Choose meaningful IDs like `dev`, `company-repo`, or `ci` rather than vague names.
4. `<properties>` declares properties Maven can use during model processing and in plugins supporting interpolation.
5. `<activeProfiles>` sits at the **same level** as `<profiles>` directly under `<settings>`, not inside a profile.
6. `<activeProfile>lab</activeProfile>` references an already-declared ID; it does not create a new profile.

Multiple `<activeProfile>` entries are allowed:

~~~xml
<activeProfiles>
    <activeProfile>company-repo</activeProfile>
    <activeProfile>dev</activeProfile>
</activeProfiles>
~~~

This snippet is only a **configuration fragment** and works as intended only if matching profile definitions exist within Maven's search scope. When two profiles define the same property or repository ID, merging/precedence depends on the model and context; **do not design systems assuming the order of `activeProfile` entries guarantees who wins**. Avoid collisions and inspect the effective configuration for the exact invocation.

### How Do `profiles` and `activeProfiles` Differ?

| `profiles` | `activeProfiles` |
| --- | --- |
| **Defines** profile contents. | **Selects/activates** profiles by ID. |
| Can contain `id`, `activation`, `properties`, `repositories`, `pluginRepositories`. | Holds a list of `activeProfile` elements, typically containing only IDs. |
| A profile can exist without being active. | Does not directly declare properties, repositories, or plugins. |
| Can be activated through mechanisms other than `activeProfiles`. | Activates profiles whenever Maven reads that settings file. |
| Placed inside root `settings`. | Also placed directly under root `settings`. |

**Common syntax trap:** placing `<activeProfile>lab</activeProfile>` inside `<profiles>` without a `<profile>` wrapper, or placing `<activeProfiles>` inside a `<profile>`. Neither is valid settings XML.

## 4. What Is a Settings Profile Allowed to Configure?

A profile in `settings.xml` is **not as broad as a profile in `pom.xml`**. In settings, the primary allowed configuration groups are:

| Component | Purpose |
| --- | --- |
| `id` | Unique profile name within the relevant profile group. |
| `activation` | Activation condition for the profile. |
| `properties` | Supplies environment-specific build values. |
| `repositories` | Declares repositories for resolving dependencies. |
| `pluginRepositories` | Declares repositories for finding plugins. |

For example, an internal network profile may reference a private repository:

~~~xml
<profiles>
    <profile>
        <id>company-repo</id>
        <repositories>
            <repository>
                <id>company-public</id>
                <url>https://repo.example.org/maven/public</url>
                <releases>
                    <enabled>true</enabled>
                </releases>
                <snapshots>
                    <enabled>false</enabled>
                </snapshots>
            </repository>
        </repositories>
        <pluginRepositories>
            <pluginRepository>
                <id>company-plugins</id>
                <url>https://repo.example.org/maven/plugins</url>
            </pluginRepository>
        </pluginRepositories>
    </profile>
</profiles>
~~~

This is an **illustrative XML fragment**, not a live repository endpoint. Replace it only with URLs provided by your administrator; never put `example.org` directly into real CI. When using a repository manager as a mirror for all sources, you normally configure **`<mirrors>` at the settings level** outside profiles rather than merely adding `<repository>`.

### Do Not Put POM Build Configuration Inside a Settings Profile

Items such as the following **do not belong in a settings profile**:

- `<dependencies>` and `<dependencyManagement>`.
- `<build>`, `<plugins>`, and `<pluginManagement>`.
- `<modules>`, `<packaging>`, or complex compiler execution configurations.

Those belong in the POM, parent POM, or a POM profile. For instance, a `pom.xml` profile can alter test execution or configure Maven Compiler Plugin, whereas a `settings.xml` profile normally only supplies properties and repositories consumed by the POM and already-defined plugins.

**A settings profile does not automatically toggle Java features or execute plugin goals.** Adding `<demo.message>...` to settings makes that property available to Maven in the appropriate context; packaged Java code cannot read that property automatically without an explicit mechanism (such as resource filtering or JVM runtime arguments).

## 5. Ways to Activate a Profile

### 5.1. Always Active via `activeProfiles`

The easiest environment configuration to verify is:

~~~xml
<activeProfiles>
    <activeProfile>lab</activeProfile>
</activeProfiles>
~~~

When Maven reads settings with this configuration, profile ID `lab` is activated by settings. You do not need to repeat `-Plab` on every command. An ID without a matching profile definition generates no configuration; verify with `help:active-profiles` instead of assuming listing the name suffices.

### 5.2. Selecting on the Command Line with `-P`

If profile `lab` is **defined** but not listed in `activeProfiles` and has no automatic activation, you can run:

~~~bash
mvn -s settings-lab.xml -Plab validate
~~~

Depending on the shell, `-P lab` may also work. This is helpful when a single machine needs to switch build modes without editing settings each time.

To activate two profiles via arguments:

~~~bash
mvn -s settings-lab.xml -Plab,another-profile validate
~~~

Here `another-profile` is meaningful only if a matching definition actually exists. Do not assume this runs cleanly as-is against a sample file that only declares `lab`.

Some Maven versions allow **deactivating a profile** with a `!` or `-` prefix in the `-P` list; on shells that treat `!` specially, quote the argument like `'-P!lab'`. Before using it in scripts or CI, verify syntax against your Maven version and shell. When learning the basics, managing `activeProfiles` or passing `-P` explicitly is clearest.

### 5.3. Conditions Inside `activation`

A settings profile can use conditions inside `<activation>`, for example:

~~~xml
<profile>
    <id>env-lab</id>
    <activation>
        <property>
            <name>env.DEMO_ENV</name>
            <value>lab</value>
        </property>
    </activation>
    <properties>
        <demo.message>Environment-profile-active</demo.message>
    </properties>
</profile>
~~~

This is a **profile fragment** to place inside `<profiles>`, not a full settings file. It illustrates activating a profile when Maven detects environment variable `DEMO_ENV` equals `lab` via property name `env.DEMO_ENV`. Example in Bash:

~~~bash
DEMO_ENV=lab mvn -s settings-lab.xml help:active-profiles
~~~

In PowerShell:

~~~powershell
$env:DEMO_ENV = "lab"
mvn -s settings-lab.xml help:active-profiles
~~~

To test this mechanism in isolation, **add the `env-lab` definition to settings** and ensure no `activeProfiles` entry is already forcing it active. Do not conclude environment-based activation works if `activeProfiles` turned the profile on beforehand.

Activation conditions can also check JDK, OS, or file existence/non-existence depending on Maven version and settings model capabilities. Activation configuration should always be verified with `help:active-profiles` because different IDEs, CI runners, and shells supply different environment variables and JDKs.

### 5.4. `activeByDefault`

A profile may declare:

~~~xml
<activation>
    <activeByDefault>true</activeByDefault>
</activation>
~~~

This uses Maven's default activation mechanism and **is not equivalent to an explicit `activeProfile` at the settings root**. Activating other profiles, where profiles are defined, and container settings can cause `activeByDefault` behavior to differ from expectations. When you want a user-settings configuration to always apply, explicit IDs in `activeProfiles` are easier to audit; when switching by environment, use conditional activation or `-P`.

## 6. Complete Lab: Settings Profile Affecting a Java 17 Build

Let us create a Java project without any frameworks. The settings profile sets property `demo.message`, Maven Resources Plugin uses it to **filter** a resource file at build time, and Java reads the packaged file. This lets you distinguish:

1. Property supplied by the **Maven settings profile**.
2. Value substituted into the resource at **build time**.
3. Java reading the **packaged output**, rather than reading `settings.xml` at runtime.

### 6.1. Directory Structure

~~~text
settings-profile-demo/
├── pom.xml
├── settings-lab.xml
└── src/
    └── main/
        ├── java/
        │   └── com/
        │       └── example/
        │           └── ProfileApp.java
        └── resources/
            └── config.properties
~~~

`settings-lab.xml` is only for the exercise and is passed via `-s`; it is not `pom.xml`, and Maven does not automatically read it merely because it sits in the same folder. Never store tokens in exercise files. After creating the directories, save the three XML/Java files and resource with the contents below.

### 6.2. `settings-lab.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.0.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.0.0 https://maven.apache.org/xsd/settings-1.0.0.xsd">
    <profiles>
        <profile>
            <id>lab</id>
            <properties>
                <demo.message>Hello-from-settings-profile</demo.message>
            </properties>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>lab</activeProfile>
    </activeProfiles>
</settings>
~~~

This is a **complete file** using the settings model namespace. `demo.message` is a Maven property when profile `lab` is active. This file declares no mirror or proxy; if your environment requires them, use settings suited to your environment or obtain a safely configured network lab file from an administrator.

### 6.3. `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>settings-profile-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <includes>
                    <include>**/*.properties</include>
                </includes>
                <filtering>true</filtering>
            </resource>
        </resources>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Why does the POM need `<filtering>true</filtering>`? By default, Maven does not replace placeholders in every resource. This example explicitly turns filtering on for `.properties` so Maven property `demo.message` gets substituted into the resource contents. If an application has binary files like images or archives, **never enable filtering on them** because text substitution can corrupt binary data. When declaring `<resources>` like this, the include filter selects only `.properties`; to package other file types too, configure appropriate resource groups.

Plugin versions in the POM are pinned for reproducible examples, not claimed to be the latest. The first build may require Internet access to download them.

### 6.4. `src/main/resources/config.properties`

~~~properties
message=@demo.message@
~~~

`@demo.message@` is a placeholder that Maven Resources Plugin can process during resource filtering. It is **not** a Java expression and is not automatically substituted when opening the file in an IDE or running the JVM. Here the value contains only ASCII characters, so `Properties.load(InputStream)` in the Java code below avoids encoding issues. For UTF-8 Vietnamese resources, use `Properties.load(Reader)` with an explicit charset.

### 6.5. `src/main/java/com/example/ProfileApp.java`

~~~java
package com.example;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class ProfileApp {
    private ProfileApp() {
    }

    public static void main(String[] args) throws IOException {
        Properties properties = new Properties();

        try (InputStream input =
                     ProfileApp.class.getResourceAsStream("/config.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Missing config.properties on the classpath");
            }
            properties.load(input);
        }

        System.out.println("Message: " + properties.getProperty("message"));
    }
}
~~~

This is a complete Java program using no dependencies outside the JDK. `getResourceAsStream("/config.properties")` reads the file Maven packaged onto the classpath. `Properties.load(InputStream)` suffices for the ASCII content here; do not generalize that it detects UTF-8 for arbitrary `.properties` files.

### 6.6. Checking Profile and Property Before Building

From inside `settings-profile-demo`, run:

~~~bash
mvn --version
mvn -s settings-lab.xml help:active-profiles
mvn -s settings-lab.xml help:evaluate -Dexpression=demo.message -q -DforceStdout
~~~

`help:active-profiles` should show ID `lab` as active. **The output of the final `help:evaluate` command** must be:

~~~text
Hello-from-settings-profile
~~~

These commands are three separate invocations. `help:active-profiles` logs may include extra details; do not expect its stdout to match a fixed single template.

### 6.7. Building and Running Java

~~~bash
mvn -s settings-lab.xml clean package
~~~

Once successful, inspect `target/classes/config.properties`. Expected filtered contents:

~~~properties
message=Hello-from-settings-profile
~~~

The source file `src/main/resources/config.properties` **still contains** `message=@demo.message@`; Maven only replaces placeholders in the output resource copy without modifying source files.

Run:

~~~bash
java -cp target/settings-profile-demo-1.0-SNAPSHOT.jar com.example.ProfileApp
~~~

**Exact stdout:**

~~~text
Message: Hello-from-settings-profile
~~~

In the `java` command, **there is no `-s` and no `-P`**. The value entered the application via a resource filtered by Maven **at build time**. The program can run from another directory or another machine as long as the classpath points to the JAR and the JVM satisfies Java requirements.

The JAR produced by this POM does not configure `Main-Class`, so run `java -cp ... com.example.ProfileApp` rather than assuming `java -jar` works directly.

### 6.8. Testing Profile Selection with `-P` Instead of `activeProfiles`

To observe the difference clearly:

1. **Keep** the `lab` profile definition inside `<profiles>` of `settings-lab.xml`.
2. **Completely remove** `<activeProfiles>...lab...</activeProfiles>` in your exercise settings file.
3. Run `mvn -s settings-lab.xml help:active-profiles`. Now nothing in the sample file automatically activates `lab`.
4. Re-run with `-Plab`:

~~~bash
mvn -s settings-lab.xml -Plab help:active-profiles
mvn -s settings-lab.xml -Plab help:evaluate -Dexpression=demo.message -q -DforceStdout
mvn -s settings-lab.xml -Plab clean package
~~~

The property and Java output should return to the exact values from Section 6.7 if all other files remained unchanged. **Never rely on old build artifacts to infer a profile worked**: always re-run `clean package` after changing configuration to inspect the filtered output in `target/classes/config.properties`.

## 7. How Do Profiles in `settings.xml` Differ from Profiles in `pom.xml`?

Both profile types have IDs, activation, and can contribute to effective configuration, yet their scopes and intent differ:

| Criterion | Settings profile | POM profile |
| --- | --- | --- |
| Location | `~/.m2/settings.xml`, global settings, or `-s` file. | Inside project's `pom.xml` or parent POM. |
| Scope | Machine/user/Maven-environment configuration. | Project configuration that can travel with source code. |
| Properties | Can provide `properties`. | Can provide `properties`. |
| Repositories | Can declare `repositories` and `pluginRepositories`. | Can also declare repositories per POM rules. |
| Plugins/dependencies | Cannot directly declare build/plugins/dependencies. | Can configure build, dependencies, and many other model elements within POM profile limits. |
| Sharing | Never commit user settings containing secrets. | POM is normally committed for build reproducibility. |

Example POM profile fragment:

~~~xml
<profiles>
    <profile>
        <id>fast-tests</id>
        <properties>
            <skip.optional.tests>true</skip.optional.tests>
        </properties>
    </profile>
</profiles>
~~~

**Note:** the property `skip.optional.tests` in this example **does not automatically make Maven skip tests**. To alter test behavior, the test plugin or build configuration must explicitly reference that property. Do not assume any descriptive property name acts as a built-in Maven switch.

Maven Help Plugin helps distinguish which active profiles come from the project versus settings. In large systems, identical profile IDs across multiple sources can create confusion; choose clear IDs per responsibility, inspect effective models, and avoid relying on brittle precedence edge cases.

### Which Environment Does `activeProfiles` Apply To?

A profile declared in user settings on machine A **does not automatically exist** on machine B. If machine B uses different settings or lacks that ID, Maven commands on the same project can resolve different repositories and properties.

Conversely, a POM profile is shared with source code, yet it is not necessarily active for everyone. Configuration mandatory to build the project should live directly in the POM/parent; environment-dependent values like internal repository URLs, tokens, and proxies belong in settings/CI.

## 8. Repository Profiles, Mirrors, and Authentication: Three Independent Concepts

A settings profile can add a repository, which is not the same as configuring a **mirror** or credentials.

| Component | Common location | Effect |
| --- | --- | --- |
| `<profiles><profile><repositories>` | Settings profile or POM profile | Declares logical repositories for Maven to download dependencies. |
| `<profiles><profile><pluginRepositories>` | Settings profile or POM profile | Declares repositories for downloading Maven plugins. |
| `<mirrors>` | Root `settings.xml` | Redirects requests for repositories matched by `mirrorOf`. |
| `<servers>` | Root `settings.xml` | Supplies authentication info matching the active server/repository/mirror ID. |
| `<proxies>` | Root `settings.xml` | Configures environment network proxies. |

Minimal **illustrative** mirror configuration:

~~~xml
<mirrors>
    <mirror>
        <id>company-mirror</id>
        <mirrorOf>*</mirrorOf>
        <url>https://repo.example.org/maven/all</url>
    </mirror>
</mirrors>
~~~

This is an **XML fragment under `<settings>`**, not inside `<profile>`. `mirrorOf=*` causes Maven to route requests for all matching repositories to the mirror, easily breaking builds if the URL is fake or the mirror lacks artifacts. Do not apply the sample fragment to a working machine without a verified repository manager.

Example `servers` skeleton without secrets:

~~~xml
<servers>
    <server>
        <id>company-mirror</id>
        <username>provided-by-admin</username>
    </server>
</servers>
~~~

The `server` `<id>` must match the actual ID Maven uses for authentication; **when accessing through a mirror, that is normally the mirror ID**. Provisioning passwords/tokens should be handled by administration tooling, a CI secret store, or an approved credential mechanism. Never put real tokens in lessons, print full `settings.xml` containing secrets to public logs, or commit credentials.

### Repository Profiles Are Not Upload Configuration

`<repositories>` and `<pluginRepositories>` primarily serve **downloading** dependencies/plugins. **Publishing artifacts** belongs to the deploy/publisher workflow with its own permissions and destination, typically tied to POM `distributionManagement` or publish plugins. Activating a settings profile containing a download repository **does not grant `mvn deploy`** to that repository.

## 9. Viewing Effective Configuration and Why a Profile Was Activated

Commands to know:

~~~bash
mvn -s settings-lab.xml help:active-profiles
mvn -s settings-lab.xml help:effective-settings
mvn -s settings-lab.xml help:effective-pom -Doutput=effective-pom.xml
mvn -s settings-lab.xml help:evaluate -Dexpression=demo.message -q -DforceStdout
~~~

Meaning:

- **`help:active-profiles`:** reports which profiles are active from project/settings in the current invocation. Use this before guessing which profile supplied a repo or property.
- **`help:effective-settings`:** shows settings after merging global/user settings for that command context. Use it to inspect profile definitions, active profiles, mirrors/proxies, and repository configs; **never publish output without reviewing for secrets**.
- **`help:effective-pom`:** shows the effective POM after combining model, parent, and active profiles; identifies final effects on properties and build configuration.
- **`help:evaluate`:** evaluates a specific expression. Here, when `lab` is active, `demo.message` evaluates to `Hello-from-settings-profile`.

Add `-X` when debugging is needed:

~~~bash
mvn -s settings-lab.xml -X validate
~~~

Debug mode helps trace repository/mirror sources and profile selection, yet logs can include internal addresses, machine paths, config info, and sensitive values. Share only reviewed excerpts.

### Do Not Mistake Which Settings File Is Used

A CLI command run with `-s settings-lab.xml` will not necessarily behave identically inside an IDE or CI:

- The IDE may use a different Maven installation, user settings, or auto-activated profiles.
- CI may supply settings via CLI flags or a temporary file generated from a secret store.
- Maven Wrapper `./mvnw` selects the project's Maven version, though you must still verify which settings/CLI options are passed.
- Two Maven versions can differ in plugin versions, profile handling, or repository rules.

When reporting or analyzing issues, record **Maven version, Java version, POM, active user/global settings, active profiles, and the exact command**, rather than just pasting a snippet of `pom.xml`.

## 10. Notes on Precedence and Conflicts

A system can define the same property in multiple places:

- `<properties>` directly in `pom.xml`.
- Properties in a parent POM.
- A POM profile.
- An active settings profile.
- A command-line user property such as `-Ddemo.message=...`.
- A plugin's own configuration or default value.

Do not rely on folk rules like "whichever profile is written last always wins" across every configuration group and Maven version. Properties from an active settings profile enter model processing when activated; other sources can affect the final value depending on expression type and how a plugin reads configuration.

For deterministic builds, good practice is **naming properties uniquely for their specific purpose**, avoiding conflicting definitions of the same property across profiles. Then verify with `help:evaluate`:

~~~bash
mvn -s settings-lab.xml help:evaluate -Dexpression=demo.message -q -DforceStdout
~~~

When passing `-Ddemo.message=from-cli`, Maven commonly prioritizes CLI user properties during interpolation. Still, verify concrete behavior using `help:evaluate` and **actual plugin output** rather than guessing from property names.

## 11. Common Errors and How to Handle Them

| Symptom | Likely cause | Check/Resolution |
| --- | --- | --- |
| `help:active-profiles` does not list `lab` | Wrong settings file, mismatched ID, `activeProfiles` missing entry, or activation condition unmet. | Check `-s` flag, `<id>`, `<activeProfile>`; inspect effective settings. |
| `<profiles>` exists but property has no effect | Profile is defined but not activated. | Add `activeProfiles` or pass `-Plab`; verify with Help Plugin. |
| Maven reports invalid or unparseable settings XML | `activeProfiles` at wrong level, missing closing tag, invalid POM tags inside settings profile. | Compare against sample XML structure and error line number. |
| Settings property is invisible to Java when running JAR | Maven properties do not automatically become Java system properties. | Use resource filtering or pass JVM args/runtime config mechanisms. |
| `@demo.message@` remains literally in `target/classes/config.properties` | Profile inactive, property undefined, or resource filtering not enabled/matched. | Check `help:evaluate`, POM `<resources>`, build logs, and output file. |
| Changed settings, ran app, still see old message | Running a JAR from a previous build or wrong file in shell. | Re-run `mvn -s ... clean package` and check `target/classes`/JAR. |
| `-s settings-lab.xml` breaks plugin downloads | Sample file omits mirrors/proxies/credentials from normal user settings. | Use environment-appropriate settings; check repositories and network. |
| Added repository but Maven still hits another mirror | Root-level `<mirrors>` redirects repository requests. | Check effective settings and resolution logs. |
| Repository HTTP 401/403 | Missing permissions or server ID/credential mismatch with active endpoint. | Check `servers`/mirror ID and permissions; never put tokens in POM. |
| `-Plab` fails to activate profile | Typo in ID or profile undefined in current scope; shell mangled arguments. | Verify `id`, Help Plugin output, and exact command run. |
| Personal machine build differs from CI with same POM | Different settings, active profiles, env vars, Maven/JDK, or mirrors. | Capture effective configs and logs from both environments. |
| Multiple profiles define `demo.message` | Property collision makes final value unclear. | Reduce duplication; verify with `help:evaluate`. |
| Put token inside `<properties>` of a settings profile | Property may be logged, filtered into artifacts, or exposed in effective config. | Move to proper secret mechanism, rotate exposed token, audit artifacts/logs. |

### Effective Diagnostic Sequence

When results differ from expectations, follow this order:

1. **Verify which settings file is read:** does the command use `-s`, or does IDE/CI use another file?
2. **Verify active profiles:** `mvn ... help:active-profiles`.
3. **Verify property value:** `mvn ... help:evaluate -Dexpression=...`.
4. **Verify a plugin actually uses the property:** inspect `pom.xml`, resource filtering/goals/configuration.
5. **Verify newly built artifacts:** re-run the build when needed, inspect `target/classes` and JAR contents.
6. **If network errors occur:** check logical repositories, mirrors, proxies, and server IDs; do not edit unrelated Java code.

Do not delete `~/.m2/repository` or toggle profiles blindly before identifying the cause. Changes to settings can affect **every Maven project under the same account**.

## 12. Self-Verification Practice

Follow along using project `settings-profile-demo` from Section 6:

1. Create `settings-lab.xml`, `pom.xml`, `ProfileApp.java`, and `config.properties` as shown.
2. Run `mvn -s settings-lab.xml help:active-profiles`. Verify ID `lab` is active due to `activeProfiles`.
3. Run `help:evaluate` on `demo.message` and verify the exact string `Hello-from-settings-profile`.
4. Run `mvn -s settings-lab.xml clean package`. Verify placeholders were replaced in `target/classes/config.properties`.
5. Run `java -cp target/settings-profile-demo-1.0-SNAPSHOT.jar com.example.ProfileApp`; verify `Message: Hello-from-settings-profile`.
6. Remove `<activeProfiles>` from the exercise settings file and run `help:active-profiles`; observe the profile is no longer auto-activated.
7. Re-run with `-Plab`, inspect the property, and rebuild to compare.
8. Try changing `demo.message` to `New-message` in the profile, rebuild, and verify Java prints `Message: New-message`; explain why editing settings without rebuilding leaves the old JAR unchanged.
9. Write a comparison table of the three layers—`settings.xml`, `pom.xml`, and Java runtime—explaining which level owns properties, where credentials belong, and which step produces the artifact.

**Self-assessment questions:** How do `<profiles>` and `<activeProfiles>` differ? Why must IDs in `activeProfile` match defined profiles? Can a settings profile declare `<build><plugins>`? How do `-s` and `-P` differ? Do mirrors belong inside a profile or at the root of settings? Why does Java running from a JAR not automatically read `demo.message` from Maven settings?

### Conclusion

**`profiles` describes environment configuration choices; `activeProfiles` selects which profiles stay enabled in that settings file.** Settings profiles typically carry properties and repositories, while compilation/dependency/plugin configuration belongs in the POM and POM profiles. Settings values affect artifacts only when a build step actually consumes them; Java applications do not automatically inherit Maven user settings.

Remember the verification chain: **selected settings → active profile → effective property/repository → plugin usage → newly built artifact**. That is how to master environment-based profiles without turning `settings.xml` into a second POM.

## Official Documentation

- Apache Maven — Settings Reference: https://maven.apache.org/settings.html
- Apache Maven — Introduction to Build Profiles: https://maven.apache.org/guides/introduction/introduction-to-profiles.html
- Maven Help Plugin — Active Profiles: https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html
- Maven Help Plugin — Effective Settings: https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html
- Maven Resources Plugin — Filtering: https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html
