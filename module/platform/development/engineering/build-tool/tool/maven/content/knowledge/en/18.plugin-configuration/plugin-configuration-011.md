# Verifying Effective Configuration Before Running a Goal in Maven

## 1. Why Verify Before Execution?

In a Java project, a Maven plugin's configuration can live in multiple places: parent POM, module POM, `pluginManagement`, `plugins`, profiles, `executions`, or properties passed from the CLI. The goal you are about to run may not use the exact value visible in an isolated `pom.xml` snippet.

For instance, a team may believe the Compiler Plugin is targeting Java 17 while a CI profile activates differently from a developer's laptop; or JAR Plugin is configured to set `Main-Class`, yet invoking `jar:jar` directly can use a different execution/context than the goal bound at the `package` phase. Reading a single POM fragment is not enough to draw conclusions.

**Verifying effective configuration before running a goal** means checking systematically:

1. **Project model:** what does the POM contain after applying inheritance, profiles, and plugin management?
2. **Plugin descriptor:** which parameters does the goal actually support, along with their data types, default values, and user properties?
3. **Mojo execution:** for the specific invocation and execution, which actual parameters is the plugin loaded with?
4. **Artifact/output:** after running, does the output reflect the expected values?

No single Maven command guarantees displaying all these layers accurately for every plugin. This lesson explains how to combine the **Maven Help Plugin**, POM inspection, controlled debug commands, and verifying actual outputs.

Lesson objectives:

- Distinguish source POM, **effective POM**, and **runtime configuration of a goal/Mojo**.
- Verify Maven profiles, plugin versions, properties, `pluginManagement`, `executions`, and goals.
- Know how to use `help:effective-pom`, `help:active-profiles`, `help:evaluate`, `help:describe`, `help:effective-settings`.
- Understand some reasons why `mvn package` and `mvn jar:jar` do not carry the same semantics.
- Practice with Java 17 using Maven Compiler Plugin and JAR Plugin, verifying manifest entries.
- Diagnose wrong JDK, wrong profile, wrong execution, or overridden configs without guessing at POM edits.

Scope: Maven 3.x and POM model 4.0.0, Java 17. Plugin versions in this article are pinned for reproducibility, not claimed to be the latest releases.

## 2. Four Configuration Layers to Distinguish

| Layer | Source | Question Answered | Limitation |
| --- | --- | --- | --- |
| **Source POM** | Module `pom.xml`, parent POM. | What did the team declare in the file? | Does not fully account for inheritance, profiles, CLI, and descriptors. |
| **Effective POM** | `help:effective-pom`. | What model did Maven merge from POM/parent/profiles? | Not a complete dump of all parameters of a Mojo at execution time. |
| **Plugin/goal descriptor** | `help:describe` and plugin docs. | What parameters, defaults, `User Property`, and requirements does the goal have? | Describes parameters generally, not necessarily the injected values of this invocation. |
| **Mojo execution + output** | Redacted `mvn -X` log; goal artifacts or effects. | What configuration did the goal actually run with, and what did it do? | Not every plugin logs all values clearly; contains sensitive data. |

**Key concept:** `effective POM` is the **combined model**, whereas a Mojo's configuration can also depend on the **plugin descriptor**, Maven expressions, user properties, execution ID, and invocation-time state/options. Looking solely at POM XML and declaring every goal parameter verified can rest on incomplete evidence.

### Flow diagram

~~~text
Parent POM + module pom.xml + super POM
                  │
           active Maven profiles
                  │
                  ▼
          Effective project model
                  │
         pluginManagement / plugins
                  │
        selected goal/execution/phase
                  │
       Plugin descriptor + expressions
                  │
            Maven user properties
                  │
                  ▼
           Mojo parameter values
                  │
                  ▼
         Plugin goal executes
                  │
                  ▼
        JAR / classes / reports / log
~~~

The diagram shows contributing sources **conceptually**, not a linear priority table valid for every parameter. A user property only affects a parameter if the goal/plugin actually uses that property or configures that expression.

## 3. Phase and Goal: Confirming Exactly What You Are About to Run

First, distinguish:

~~~bash
mvn compile
mvn compiler:compile
mvn package
mvn jar:jar
~~~

- `mvn compile`: requests running the default lifecycle up to the `compile` phase; Maven also runs goals bound to earlier phases.
- `mvn compiler:compile`: invokes the `compile` goal of Maven Compiler Plugin directly; does not automatically run all earlier phases.
- `mvn package`: runs the lifecycle up to `package` per project packaging, including applicable goals like compile, test, and jar.
- `mvn jar:jar`: directly invokes one goal of JAR Plugin; not a replacement for all of `package`.

One goal can be bound in multiple executions with different configurations. When invoked directly, Maven also uses the concept of a **CLI execution**; selecting an execution's configuration for a direct call should not be guessed from a phase name or from another execution's configuration.

**Verification must match the real invocation.** If CI runs `mvn -Pprod clean verify` while you only inspect `mvn help:effective-pom` without `-Pprod`, the two invocations no longer share the same context.

## 4. Finding the Right Maven Project and Active Profiles

Before inspecting plugins, verify Maven/JDK and project:

~~~bash
mvn --version
java -version
mvn help:active-profiles
~~~

`mvn --version` shows Maven and the JDK Maven uses; `java -version` shows the current `java` command on your terminal. On machines with multiple JDKs, the two commands do not necessarily point to the same installation. Compiler Toolchains can select yet another JDK if configured.

If using a multi-module Maven reactor, identify **the module to investigate**. Example:

~~~bash
mvn -f service/pom.xml help:effective-pom -Doutput=service-effective.xml
~~~

The command above is a **conditional example**, run only when the real project has `service/pom.xml`. `-f` specifies the target POM. A goal on module `service` does not necessarily receive the same configuration as the aggregator parent or module `web`.

### Profiles must match the actual run

Check separately:

~~~bash
mvn -Pdev help:active-profiles
mvn -Pprod help:active-profiles
~~~

A POM profile can alter properties, plugins, or executions. Profiles in `settings.xml` can also add repositories and properties. Per Maven mechanics, effects of active profiles are merged into the model; **inactive profiles do not participate**.

Do not state in a report "The plugin is running production config" simply because a profile with ID `prod` is **declared**. You must verify it **is active in that invocation**.

## 5. `help:effective-pom` — The Foundational Tool

Minimal command:

~~~bash
mvn help:effective-pom
~~~

In practice, it is usually better to export to a file:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

This command generates the **effective POM** for the current build after applying active profiles. The output file lets you locate:

- `<properties>` after the model is combined.
- `<build><plugins>` and `<build><pluginManagement>`.
- Declared/managed plugin versions.
- Plugin `<configuration>`, `<executions>`, and their ID/phase/goals.
- Other configuration contributed by parent/super POM and profiles.

### Tracing where configuration came from with verbose

Maven Help Plugin 3.5.2 supports the `verbose` option to insert source-location comments for XML elements:

~~~bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-verbose.xml
~~~

When inherited configurations are hard to follow, source comments in this file help trace which element originated from a parent, the current POM, or a specific profile. Comment content and granularity depend on the Help Plugin; do not treat comments as a stable API for script parsing.

### What effective POM does **not** promise

`help:effective-pom` is not a readout of all parameter values **after the plugin container injects them into the Mojo**. Some defaults are defined in the **goal descriptor** or resolved via Maven expressions when the goal runs.

For example, `<configuration><release>17</release></configuration>` in the effective POM is evidence of a declared configuration. Yet to know whether the compiler goal in an actual invocation uses that value, you still must check:

- Are the plugin/goal versions right?
- Does an execution-specific config apply?
- Does a user property/toolchain alter the parameter?
- Do compilation logs or output bytecode reflect the right Java release?

**Do not automatically infer** that any parameter absent from the effective POM is unset: the plugin descriptor also has default values.

## 6. `help:describe` — Goal Parameter Definitions

An accurate way to query a plugin/goal:

~~~bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0 -Dgoal=compile -Ddetail=true
~~~

The goal description can reveal:

- Goal name and purpose.
- Valid parameters and their data types.
- Required status and default values.
- **User Property** if exposed by the plugin.
- Project/lifecycle/phase requirements when documented by the descriptor.

Compared to the effective POM:

| Question | Appropriate Tool |
| --- | --- |
| "Does the effective POM declare `release`?" | `help:effective-pom` |
| "Does goal `compile` support `release`?" | `help:describe` or Compiler Plugin docs for the exact version |
| "Which user property can assign parameter `release`?" | `help:describe` / goal docs |
| "Which value did the compiler receive during this run?" | Redacted `-X` log and actual bytecode/command verification |
| "Which JDK does the application run on?" | Runtime JDK, toolchain, deployment config |

`help:describe` **does not execute the described goal**. It is a Help Plugin goal used to inspect metadata of another plugin.

### Avoid guessing from property names

A common example in Compiler Plugin is `maven.compiler.release`. Yet not every parameter of every plugin has a user property, and not every `-DsomeName=value` overrides XML configuration. You must inspect the goal's own descriptor/documentation.

Even when a user property exists, explicit `<configuration>` and Maven expressions can interact differently from assuming "every `-D` always wins." Verify results in the intended invocation.

## 7. `help:evaluate` — Inspecting a Specific Maven Expression

Instead of reading the whole effective POM, you can evaluate a single expression:

~~~bash
mvn help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn help:evaluate -Dexpression=maven.compiler.release -q -DforceStdout
~~~

On a valid project with matching properties, the first command prints `artifactId`, and the second prints the `release` property. It **does not automatically verify** that a plugin/goal used that property.

Notes:

- `-q` reduces Maven logging, and `-DforceStdout` instructs Help Plugin to print the result even in quiet mode.
- If a property is missing or an expression cannot be resolved, output may be unexpected; do not expect all Maven versions to print identical failure strings.
- `-D...` properties can be passed via CLI to test predictions, though results only reflect expression evaluation in that command's context.
- `help:evaluate` does not execute `compiler:compile` or `jar:jar`.

### Useful values to check

For a typical Java build, useful expressions include:

~~~text
project.groupId
project.artifactId
project.version
project.packaging
project.build.directory
maven.compiler.release
~~~

However, **not all plugin parameters map to queryable Maven properties**. Sometimes they are only declared inside plugin `<configuration>`. In those cases, effective POM, goal descriptors, and debug logs are more appropriate.

## 8. `pluginManagement` vs. `plugins`

A common source of confusion:

~~~xml
<build>
    <pluginManagement>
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
    </pluginManagement>
</build>
~~~

This is a **POM snippet**, not a standalone XML file. `pluginManagement` only provides **management rules** (versions/configs) for a plugin when used in the project or child modules.

Meanwhile:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

declares a plugin used in the build. Version/config can be merged from `pluginManagement` and `<plugins>`, or from a parent. When a plugin is already bound by lifecycle packaging, management can also affect that plugin.

**Point to verify:** a plugin appearing in `pluginManagement` does not mean an arbitrary goal of that plugin will run in the lifecycle; there must be an appropriate binding, execution, or invocation.

### When parent and module both declare

The parent POM can lock versions and shared settings, while a child module adds or overrides plugin parameters. `help:effective-pom` must be run on the **target module being built** to check the merged result.

If the child module itself sets `<inherited>false</inherited>`, `combine.self`, or `combine.children` where applicable, merge results can change. Do not apply a blanket rule "child always overrides everything" because plugin configuration is normally **merged by XML structure**, and inheritance policies/execution IDs matter too.

## 9. Plugin-Level Config vs. Execution-Specific Config

A plugin can have shared configuration:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <configuration>
        <encoding>UTF-8</encoding>
    </configuration>
</plugin>
~~~

And in other cases, the plugin adds `<executions>`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <configuration>
        <encoding>UTF-8</encoding>
    </configuration>
    <executions>
        <execution>
            <id>copy-extra</id>
            <phase>generate-resources</phase>
            <goals>
                <goal>copy-resources</goal>
            </goals>
            <configuration>
                <outputDirectory>${project.build.directory}/extra</outputDirectory>
                <resources>
                    <resource>
                        <directory>src/extra-resources</directory>
                    </resource>
                </resources>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is an **illustrative configuration snippet**. It only makes sense if `src/extra-resources` exists and is created as part of the project. For the `copy-resources` goal, `outputDirectory` and `resources` sit inside the configuration for execution `copy-extra`.

**Points to remember:** a goal can run via:

- An execution bound to a lifecycle phase.
- A specific execution requested by the user using appropriate syntax in supporting Maven versions.
- A direct goal invocation from the CLI.

Different invocations can have different contexts/configurations. Read the exact **execution ID, phase, and goal** in the effective POM, not just plugin-level `<configuration>`.

### Why does execution ID matter?

Parent/child POMs can merge executions with matching `id`. Lifecycle-created execution IDs (such as `default-compile` or `default-jar` in matching packaging) also carry default-binding semantics. An execution you named `verify-docs` is not guaranteed to be picked when running `mvn plugin:goal` directly.

When configuring an important goal:

1. Identify which plugin the goal belongs to.
2. Identify whether invocation is via lifecycle or CLI.
3. Identify the relevant execution ID.
4. Locate plugin-level and execution-level `<configuration>`.
5. Inspect logs and actual output.

**Do not assume** every `jar:jar` invocation uses the `default-jar` execution in every context.

## 10. Java 17 Hands-on Practice: Plugin Configuration with Verifiable Output

We will create a JAR whose **manifest contains a main class and a `Build-Channel` field**. This field's value is configured in Maven JAR Plugin and populated from a Maven property. Switching between `dev` and `prod` profiles lets you observe:

1. Active profile and effective property.
2. JAR Plugin configuration in the effective POM.
3. The actual value written into the JAR's manifest.
4. Stdout of the Java application running from the JAR.

Directory tree:

~~~text
plugin-effective-config-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── App.java
~~~

### 10.1. Complete POM with `pluginManagement`, `plugins`, and `profiles`

Create `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>plugin-effective-config-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <demo.channel>local</demo.channel>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
                    <configuration>
                        <release>${maven.compiler.release}</release>
                    </configuration>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <configuration>
                    <showWarnings>true</showWarnings>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>com.example.App</mainClass>
                        </manifest>
                        <manifestEntries>
                            <Build-Channel>${demo.channel}</Build-Channel>
                        </manifestEntries>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>dev</id>
            <properties>
                <demo.channel>dev</demo.channel>
            </properties>
        </profile>
        <profile>
            <id>prod</id>
            <properties>
                <demo.channel>prod</demo.channel>
            </properties>
        </profile>
    </profiles>
</project>
~~~

**POM analysis:**

- `maven.compiler.release=17` locks Java 17. Compiler Plugin is managed at version `3.13.0` with `<release>${maven.compiler.release}</release>`.
- In `<build><plugins>`, Compiler Plugin only adds `<showWarnings>true</showWarnings>`; the `release` config is merged from `pluginManagement`.
- JAR Plugin gets version `3.4.2` from `pluginManagement` and archive configuration from `<plugins>`.
- `Main-Class` allows running the JAR via `java -jar`.
- `Build-Channel` is a **custom manifest field**, whose value Maven interpolates from property `demo.channel` at build time.
- Base property `local` applies when neither `dev` nor `prod` is activated.
- Profiles `dev` and `prod` provide different values for `demo.channel`. **Neither profile is active by default** in the sample POM.

**Note:** fragments like `${...}` above are shown in Markdown using exact Maven syntax such as `${demo.channel}` (dollar sign + curly braces). The Maven POM must contain the literal dollar sign. Do not put a space between the dollar sign and opening brace.

### 10.2. Java class reading the entry written into the manifest

Create `src/main/java/com/example/App.java`:

~~~java
package com.example;

import java.io.IOException;
import java.io.InputStream;
import java.util.jar.Manifest;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws IOException {
        try (InputStream input =
                     App.class.getResourceAsStream("/META-INF/MANIFEST.MF")) {
            if (input == null) {
                throw new IllegalStateException(
                        "JAR manifest was not found on classpath");
            }

            Manifest manifest = new Manifest(input);
            String channel = manifest.getMainAttributes()
                    .getValue("Build-Channel");

            if (channel == null) {
                throw new IllegalStateException(
                        "Build-Channel attribute is missing");
            }

            System.out.println("Build channel: " + channel);
            System.out.println("Effective plugin configuration demo");
        }
    }
}
~~~

This is pure Java 17 using the JDK's `java.util.jar.Manifest`. When run from the JAR via `java -jar`, `getResourceAsStream` locates `META-INF/MANIFEST.MF` and reads the custom field.

Because the sample POM produces **a single simple JAR**, reading the manifest from the classpath in this program is appropriate. In multi-JAR/multi-classloader applications, multiple `META-INF/MANIFEST.MF` files can exist, so production applications wanting their own artifact's metadata generally need a more precise way to locate the source. This example is strictly for **observing JAR Plugin output**.

### 10.3. Verifying before building with the `dev` profile

In the project directory:

~~~bash
mvn --version
mvn -Pdev help:active-profiles
mvn -Pdev help:evaluate -Dexpression=demo.channel -q -DforceStdout
mvn -Pdev help:effective-pom -Doutput=effective-dev.xml
~~~

Results to confirm:

- `help:active-profiles` shows profile `dev` active.
- `help:evaluate` on this POM is expected to print `dev`.
- `effective-dev.xml` contains plugin management and JAR Plugin configuration showing `Build-Channel` using the expected value, depending on how Help Plugin formats interpolated expressions.

**Do not look at only one of the three steps.** An active profile does not prove every plugin expression was used; expression evaluation does not prove the plugin ran.

When inspecting the effective POM, look for:

~~~xml
<artifactId>maven-compiler-plugin</artifactId>
<version>3.13.0</version>
<release>17</release>
<showWarnings>true</showWarnings>
~~~

The elements above may **not be adjacent** in the XML: plugin version, plugin configuration, and entries in `pluginManagement`/`plugins` can appear in different sections. These are **lines to look for**, not a standalone XML snippet to paste into a POM.

For JAR Plugin, look for:

~~~xml
<artifactId>maven-jar-plugin</artifactId>
<version>3.4.2</version>
<mainClass>com.example.App</mainClass>
<Build-Channel>dev</Build-Channel>
~~~

If Help Plugin displays an expression not fully expanded in one place, verify the value via `help:evaluate`, debug context, or the actual artifact rather than guessing.

### 10.4. Building and comparing output

After inspecting the configuration, build:

~~~bash
mvn -Pdev clean package
~~~

Run the program:

~~~bash
java -jar target/plugin-effective-config-demo-1.0-SNAPSHOT.jar
~~~

**Exact application stdout:**

~~~text
Build channel: dev
Effective plugin configuration demo
~~~

Maven prints `BUILD SUCCESS` and other logs during the build; **the two lines above are solely Java stdout**.

Since JAR Plugin writes the manifest, you can use JDK tools to confirm `META-INF/MANIFEST.MF` exists:

~~~bash
jar tf target/plugin-effective-config-demo-1.0-SNAPSHOT.jar
~~~

Find `META-INF/MANIFEST.MF`. `jar tf` only lists entry names, **without reading contents**. The Java program above is one concrete way to read its contents.

### 10.5. Same POM, `prod` profile

Verify first:

~~~bash
mvn -Pprod help:active-profiles
mvn -Pprod help:evaluate -Dexpression=demo.channel -q -DforceStdout
mvn -Pprod help:effective-pom -Doutput=effective-prod.xml
~~~

The property is expected to be `prod`. Next:

~~~bash
mvn -Pprod clean package
java -jar target/plugin-effective-config-demo-1.0-SNAPSHOT.jar
~~~

**Exact stdout:**

~~~text
Build channel: prod
Effective plugin configuration demo
~~~

**The difference is not in Java code**: Maven/JAR Plugin configuration itself produced a different manifest. Even though the JAR filename stays `plugin-effective-config-demo-1.0-SNAPSHOT.jar`, its content differs because the profile changed the property.

This is why you must record **active profiles and configuration** for release builds: if CI builds with `prod` while a developer locally inspects the effective POM for `dev`, both sides are not analyzing the same artifact.

### 10.6. Trying user property `-D`

Keep profile `dev` while passing a property on the CLI:

~~~bash
mvn -Pdev -Ddemo.channel=qa help:evaluate -Dexpression=demo.channel -q -DforceStdout
~~~

With the sample POM and Maven CLI user-property semantics, the expected value is `qa`. To verify **how JAR Plugin actually uses this value**, run:

~~~bash
mvn -Pdev -Ddemo.channel=qa clean package
java -jar target/plugin-effective-config-demo-1.0-SNAPSHOT.jar
~~~

Expected output:

~~~text
Build channel: qa
Effective plugin configuration demo
~~~

This is a direct test of the `${demo.channel}` expression used inside JAR Plugin. Do not generalize that `-Dfoo=bar` always overrides every plugin parameter: only parameters/expressions referencing it are affected. For other goals, inspect descriptor docs and explicit configurations.

**Security note:** sensitive data must never be placed inside manifests. This lesson uses only labels `dev`, `prod`, and `qa`. Do not turn this example into a way to embed passwords/tokens into JARs.

## 11. Cross-Checking Execution Config with Debug Logs

If runtime effects differ from the effective POM, you can run Maven with debug output:

~~~bash
mvn -Pdev -X package
~~~

Maven can print plugin goal configurations in debug lines, including parameters passed into the Mojo. Some versions/plugins print lines like `(f) release = 17`, `(f) showWarnings = true`, or other configured values.

**There is no guarantee all plugins/versions print all parameters identically.** This is a **diagnostic tool**, not a stable structured contract to parse in scripts. Do not rely solely on logs to assert a plugin built the right artifact when you can inspect the output directly.

### What sensitive information can logs contain?

`-X` logs can contain:

- Internal repository URLs, proxies, personal file paths.
- Maven user property values.
- File paths and environment details.
- Plugin configurations/access keys if a project mismanages secrets.

Therefore, only share log excerpts **after reviewing and redacting sensitive information**. Avoid passing passwords on the command line `-Dpassword=...` when safer secret management options exist.

### There is no universal `dry-run` for every Maven goal

Some plugins have a `dryRun` parameter or dedicated check goals, but Maven has no rule that **every `plugin:goal` supports `-DdryRun=true`**. That flag can be silently ignored if the plugin does not read a `dryRun` user property.

Before running a goal with side effects (deploy, release, publish, resource deletion):

1. Check configuration and scope as instructed.
2. Read the goal descriptor to see which dry-run/safe parameters are actually supported.
3. Use a test environment and appropriate permissions.
4. Avoid executing production goals just to "preview config."

## 12. Verifying `help:effective-settings` When Repositories/Settings Matter

A plugin may need to download artifacts, metadata, credentials, or connect to repositories. Having the right effective POM is still insufficient if Maven uses unintended settings.

Command:

~~~bash
mvn help:effective-settings
~~~

helps inspect merged settings (global/user settings). It differs from `help:effective-pom` because settings govern items such as:

- Mirrors/repositories and relevant plugin repositories.
- Profiles in settings and properties/repositories activated by those profiles.
- Proxy/server IDs per Maven settings structure.
- Local repository path.

**Do not share raw `help:effective-settings` output** without checking for sensitive data. Even if some tools mask passwords, never assume every version/plugin/log hides all secrets.

For errors where a plugin goal fails to download, `help:effective-pom` may not be enough. Inspect **effective settings**, plugin repositories, mirrors, and network connectivity too.

## 13. Commonly Misunderstood Precedence Orders

### 13.1. There is no "CLI always highest" table applying in all situations

Maven uses multiple configuration layers. Distinguish:

- **Model properties:** `${name}` expressions in POM/plugin configuration can reference project properties, `-D` user properties, or other sources per context.
- **Goal user properties:** a Mojo parameter is only controlled directly via a property if the plugin/descriptor supports it or configuration contains a matching expression.
- **Plugin-level vs. execution-level configuration:** execution-specific config can supplement or replace values at plugin level.
- **Parent vs. child configuration:** Maven merges XML per model rules and `combine.*` attributes when present.
- **Profile activation:** only active profiles participate; elements contributed by active profiles merge into the model.

Thus, "I passed `-Drelease=17`" does not prove Compiler Plugin received `17`; the common property is `maven.compiler.release`, and how it applies depends on POM/plugin. Another explicit way is `<release>${maven.compiler.release}</release>` in plugin configuration as shown in the example.

### 13.2. A profile existing in source does not mean it is active

Two invocations of the exact same POM:

~~~bash
mvn help:effective-pom -Doutput=base.xml
mvn -Pprod help:effective-pom -Doutput=prod.xml
~~~

can produce different models. If profile `prod` was not active in the first command, its contributions are not applied. **Always use the exact same `-P`/`-D` flags as the goal invocation you intend to verify.**

### 13.3. Editing the POM after generating an effective POM file

`effective-pom.xml` is a **snapshot report from when the command ran**, not a live-updating file. If you change parent/profile/CLI without re-running Help Plugin, the old report no longer represents the new invocation.

### 13.4. Plugin version absent from source POM

A plugin version can be managed in a parent, bound by packaging defaults, or resolved by Maven plugin version resolution. Therefore, if the current POM omits `<version>`, do not conclude the plugin "has no version." Check the effective POM and execution logs, and pin plugin versions for critical builds.

## 14. Multi-Module Maven Case

Example reactor:

~~~text
parent/
├── pom.xml
├── api/pom.xml
└── service/pom.xml
~~~

The parent manages Compiler Plugin Java 17; module `service` overrides part of the config. To inspect module `service`, do not just run `help:effective-pom` at the root and stop there.

You can use:

~~~bash
mvn -f service/pom.xml help:effective-pom -Doutput=service-effective.xml
~~~

Or when running inside a reactor by module, use an appropriate `-pl` option, noting that Help Plugin goals can act as aggregators and output file placement can differ by invocation/selector. When in doubt, specify `-f` explicitly and verify the project reported inside the XML.

### Signs worth checking

- Parent uses `pluginManagement`, module uses `plugins`.
- Same plugin with different configs across modules.
- Matching execution ID between parent/child.
- `<inherited>false</inherited>` or plugin configuration XML with `combine.self` / `combine.children`.
- Different profiles across parent, module, or settings.
- Each module having its own packaging (JAR, WAR, POM), hence different lifecycle bindings.

**An effective POM for one module is not a summary of all modules.** In CI, archive reports or validation for the exact module producing each artifact.

## 15. Common Errors and How to Handle Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Compiler uses unexpected Java release. | Different parent/profile/plugin config or property. | `help:evaluate`, `effective-pom`, `help:describe`, `-X`, and bytecode version. |
| Ran `-Pprod` yet JAR has `Build-Channel=local`. | Wrong profile, wrong POM, overridden property/entry, or stale JAR. | `help:active-profiles`, `help:evaluate`, effective POM, clean build, inspect manifest. |
| Plugin version differs on CI machine. | Unpinned parent or plugin version. | `mvn --version`, effective POM, pin plugin version. |
| `<pluginManagement>` has config yet goal does not run. | Management does not bind/create executions by itself. | Check `<plugins>`, executions, and lifecycle bindings. |
| `mvn compiler:compile` differs from `mvn compile`. | Direct goal vs. lifecycle phase. | Check earlier phases/goals and execution ID. |
| Goal receives config differing from POM. | Execution-level config or descriptor default/CLI property. | Compare plugin-level/execution-level config, `help:describe`, `-X`. |
| `-Dfoo=bar` does not change output. | Plugin does not read property or XML picks another value. | Check goal user property/parameter, test actual output. |
| `help:evaluate` prints expected value yet artifact differs. | Value exists only in project model, goal ignores it, or stale artifact. | Check plugin config, clean build, manifest/classes. |
| Checked effective POM of wrong module. | Terminal is in aggregator or `-f` points to wrong POM. | Specify the exact POM of the module under investigation. |
| Plugin download fails despite valid POM config. | Plugin repository, mirror, proxy, credentials, or offline mode. | `help:effective-settings`, plugin repositories, Maven log. |
| XML from `help:effective-pom` lacks all defaults. | Defaults live in the plugin descriptor, not the POM model. | `help:describe` and verify goal execution. |
| `-X` does not show expected parameter. | Different plugin/Maven version logging or parameter not logged. | Verify artifact and plugin docs; do not brittle-parse logs. |
| `mvn package` produces JAR that fails `java -jar`. | Manifest lacks `Main-Class` or wrong JAR/manifest used. | Check JAR Plugin config and `META-INF/MANIFEST.MF`. |
| Build succeeds yet configuration is wrong. | Goal can succeed with a different default than expected. | Write output verification before promoting/deploying. |

## 16. Verification Checklist Before Goals with Impact

Before an important goal, verify:

- [ ] On the exact project/module/POM and exact Maven/JDK/toolchain.
- [ ] Whether the command is a lifecycle phase or plugin goal, with exact prefix/coordinates and version.
- [ ] `-P`, `-D`, settings, and environment of the check match the real invocation.
- [ ] Active profiles have been verified, not merely seen in the source POM.
- [ ] Effective POM shows exact plugin GA/version/configuration and relevant executions.
- [ ] `help:describe` confirms the parameter actually exists, along with user property and default.
- [ ] Plugin-level and execution-level configs are clearly distinguished.
- [ ] If output depends on a property, `help:evaluate` or an appropriate test confirms the expression.
- [ ] Sensitive parameters are not printed into logs, POMs, manifests, or artifacts.
- [ ] If needed, `-X` is inspected with sensitive-data controls.
- [ ] Goal impact is understood; never assume all goals have a dry-run mode.
- [ ] Output/test verification exists for critical behavior, not relying solely on `BUILD SUCCESS`.

**Key takeaway:** before running a goal capable of releasing/deploying, verify intended values using read-only/diagnostic goals **that produce no production side effects**, then execute according to team workflow.

## 17. Exercises and Self-Check Answers

### Exercise A — Verify the sample project

1. Create the exact POM and `App.java` from Section 10.
2. Run `mvn -Pdev help:active-profiles`; explain why this profile is used.
3. Run `mvn -Pdev help:evaluate -Dexpression=demo.channel -q -DforceStdout`; record the value.
4. Generate `effective-dev.xml` and locate Compiler Plugin, JAR Plugin, versions, and `Build-Channel`.
5. Build with `mvn -Pdev clean package` then run `java -jar ...`; compare stdout with prediction.
6. Repeat with profile `prod`, comparing manifest/stdout.
7. Try `-Ddemo.channel=qa` to observe a Maven user property affecting the expression in JAR Plugin.
8. Use `help:describe` to describe JAR Plugin goal `jar` and compare with `-X` in the practice environment.
9. Explain why `help:effective-pom` is insufficient to prove all goal defaults.

### Exercise B — Analysis without running a build

Given the POM excerpt:

~~~xml
<pluginManagement>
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
</pluginManagement>
~~~

Answer:

- Is `pluginManagement` alone enough to guarantee the `compile` goal will run in every project?
- If the project has `packaging=pom` and no Java sources, is it identical to `jar` packaging?
- If a child adds `<showWarnings>true</showWarnings>` under `<plugins>`, what tool checks the merged configuration?
- If the `compile` goal is invoked directly instead of the `compile` phase, is it guaranteed earlier phases ran?
- If another profile overrides `release`, what evidence is needed before building?

### Exercise C — Diagnosing a CI context

CI runs `mvn -Pprod -Ddemo.channel=release clean package`, while dev machines run `mvn -Pdev clean package`. State:

1. Which configuration sources differ.
2. Which two Help Plugin commands should run to compare active profiles and effective expressions.
3. How to inspect JAR Plugin configuration for each invocation.
4. How to verify the manifest of the actual artifact.
5. Why you should not reuse the same release artifact version with differing content without recording provenance.

### Self-assessment questions

- Does the effective POM already include plugin descriptor defaults after Mojo injection?
- Does `help:describe` execute Compiler Plugin's `compile` goal or only describe it?
- Why is `pluginManagement` not equivalent to `<plugins>`?
- Does user property `-Dfoo=bar` guarantee altering every parameter named `foo`?
- Does `-Pprod` in the sample POM automatically embed production passwords or URLs?
- Is `mvn jar:jar` equivalent to `mvn package`?
- In a multi-module reactor, which module's effective POM should you inspect?
- When should you read `help:effective-settings` instead of only `help:effective-pom`?
- If the artifact differs from expectations despite `BUILD SUCCESS`, which other sources need inspection?

## 18. Summary

**Effective configuration before running a Maven goal cannot be verified merely by glancing at a snippet of `pom.xml`.** You must combine:

1. **Right invocation/context**: Maven/JDK, POM/module, `-P`, `-D`, settings.
2. **Effective POM**: merged declarations from parent, profiles, `pluginManagement`, `plugins`, and `executions`.
3. **Goal descriptor**: valid parameters, user properties, defaults, and Mojo requirements.
4. **Execution validation**: controlled debugging and real outputs such as JARs, class files, and reports.

The Java 17 example shows how the exact same JAR Plugin configuration can write `Build-Channel=dev`, `prod`, or `qa` depending on Maven context. However, **seeing a Maven property does not prove a plugin used it**; only build outputs and goal checks confirm behavior.

When stable builds matter, pin plugin versions, align CI profiles/settings, run Help Plugin goals before impactful operations, and **do not treat `help:effective-pom` as a complete dump of all runtime execution parameters**.

## Official Documentation

- Apache Maven Help Plugin — effective-pom: https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html
- Apache Maven Help Plugin — describe: https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html
- Apache Maven Help Plugin — evaluate: https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html
- Apache Maven Help Plugin — active-profiles: https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html
- Apache Maven Help Plugin — effective-settings: https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html
- Apache Maven — POM Reference: https://maven.apache.org/pom.html
- Apache Maven — Introduction to the Build Lifecycle: https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html
- Apache Maven — Introduction to Build Profiles: https://maven.apache.org/guides/introduction/introduction-to-profiles.html
- Apache Maven JAR Plugin — Manifest Customization: https://maven.apache.org/plugins/maven-jar-plugin/examples/manifest-customization.html
