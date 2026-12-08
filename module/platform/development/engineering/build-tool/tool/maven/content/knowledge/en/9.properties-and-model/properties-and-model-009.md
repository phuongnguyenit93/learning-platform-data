# Maven Properties and Model: Avoiding Circular References and Machine-Specific Configuration

## 1. Goal: Shared POM, Reproducible Build

In Maven, `pom.xml` describes the **Project Object Model (POM)**. You can declare `<properties>` and use expressions like `${property.name}` to avoid repeating values such as Java versions, resource names, or output directories. Maven can also pull values from the project model (`${project.version}`), Java system properties (`${java.home}`), environment variables (`${env.NAME}`), settings, and command-line arguments.

This convenience brings two major risks:

1. **Circular references:** A uses B, and B uses A; or a property defines itself in terms of its own value. The interpolation chain has no clear termination point, which can cause model construction errors, unresolved expressions, or results depending on plugin/evaluation behavior.
2. **Machine-specific configuration:** The POM contains paths such as `C:\Users\Alice\...`, `/Users/alice/...`, one person's Java home, a username, credentials, private server addresses, or files existing only on one laptop. The build passes on the author's machine yet fails on CI or a teammate's machine.

The goal is not to ban all environment variables or dynamic properties. The goal is to **separate shared configuration that should be fixed in the project** from **environment inputs that must be explicitly declared, provisioned, and verified**, while keeping the **dependency graph among properties acyclic**.

After this lesson, you will know how to spot reference cycles, design one-way properties, avoid absolute paths, keep secrets out of the POM, use profiles intentionally, and verify with `effective-pom`, `help:evaluate`, and clean builds.

## 2. Value Sources Maven Can Interpolate

Inside a POM, Maven supports several kinds of expressions. These examples are expressions placed in **positions permitting interpolation**, not standalone commands.

| Source | Example Expression | Meaning and Notes |
| --- | --- | --- |
| Custom property in `<properties>` | `${maven.compiler.release}`, `${app.message}` | Shared project values; can be declared in parent, child, or profile |
| Project model fields | `${project.groupId}`, `${project.version}`, `${project.build.directory}` | References components of the effective POM |
| Project directory | `${project.basedir}` or `${basedir}` | Anchored to the module's POM location, not tied to developer machine paths |
| Java system property | `${java.home}`, `${user.home}` | Provided by the JVM and environment running Maven; can vary across machines |
| Environment variable | `${env.JAVA_HOME}`, `${env.BUILD_MODE}` | Provided by OS/CI; may not exist |
| Settings info | `${settings.offline}` | Depends on effective settings content and interpolation context |
| User properties via CLI | `-Dapp.message=CI_OK` | Customized input for a single Maven run; should not carry secrets on CLI |

**Distinguish the POM model from values in a Java program:** Maven typically interpolates expressions at **build time**. By contrast, `System.getenv("APP_MODE")` in Java runs at **runtime**. If you want the application to receive a value at runtime, choose an appropriate way to pass/provide runtime config instead of accidentally baking build environment specifics into the artifact.

### 2.1. Interpolation Happens After Inheritance, Yet Still Has Limits

A child POM can inherit properties from its parent; after inheritance, variables are used in the model according to Maven rules. For example, if the parent declares `<java.release>17</java.release>`, the child can use `${java.release}` in a plugin configuration or redeclare the property with a different value. When properties are used across parent/child/profile levels, inspect the **effective POM** instead of guessing by eye.

Not every position in a POM allows every kind of expression or is evaluated at the same time. Model-identifying fields such as `groupId:artifactId:version` coordinates and profile activation conditions have special constraints; do not try to "work around" them with self-referencing variables. Specifically, never use `${project.version}` to define the project's own `<version>`.

### 2.2. Do Not Confuse POM Syntax with Shell Syntax

In the POM:

~~~xml
<properties>
    <app.message>Hello from POM</app.message>
</properties>
~~~

Where Maven/plugins support interpolation, the corresponding expression is `${app.message}`. In the terminal, `-Dapp.message=CI_OK` is a Maven argument, not an environment variable named `app.message`. Environment variables set by the shell can be read by Maven via the `env.` prefix when the corresponding name exists.

On Windows, environment variable names are typically normalized to uppercase by Maven. Therefore use `${env.JAVA_HOME}`, `${env.BUILD_MODE}` consistently rather than mixing cases arbitrarily.

## 3. What Is a Circular Reference?

Properties can be modeled as a **directed graph**: each property is a node, and whenever one property references another, that is a directed edge. A healthy set of properties has concrete source values and edges pointing **in one direction**, forming no cycles.

### 3.1. Direct Cycle: A References A Itself

This is a **counterexample**; do not add it to a real POM:

~~~xml
<properties>
    <output.dir>${output.dir}/generated</output.dir>
</properties>
~~~

The intent might be "take the previous path and append `/generated`", yet here there is no base source value for `output.dir`: the formula uses the very name being defined.

Do not expect Maven to interpret this as an in-place variable update like an imperative programming language. Depending on interpolation position and version/plugin, the result can be an unresolvable cycle, an invalid model, or an intact expression; **there is no single guaranteed error message for every case**.

Fix: use a source variable that **does not depend back** on `output.dir`:

~~~xml
<properties>
    <output.dir>${project.build.directory}/generated</output.dir>
</properties>
~~~

`project.build.directory` defaults to the module's `target` directory and is not redefined from `output.dir` in this configuration. If Maven runs from a different checkout location, the path still anchors to the project's build directory.

### 3.2. Indirect Cycle: A → B → A

**Counterexample**:

~~~xml
<properties>
    <shared.dir>${generated.dir}</shared.dir>
    <generated.dir>${shared.dir}</generated.dir>
</properties>
~~~

`shared.dir` and `generated.dir` have no independent final value. Adding a third property will not fix it either if it ultimately points back to the first property.

**Fix with a clear dependency direction:**

~~~xml
<properties>
    <workspace.dir>${project.build.directory}</workspace.dir>
    <generated.dir>${workspace.dir}/generated-sources</generated.dir>
    <shared.dir>${generated.dir}/shared</shared.dir>
</properties>
~~~

The dependency chain is `project.build.directory → workspace.dir → generated.dir → shared.dir`. There is no edge pointing back to an earlier node. However, **do not lengthen alias chains unnecessarily**: shorter configuration is easier to inspect, e.g., simply using `generated.dir=${project.build.directory}/generated-sources`.

### 3.3. Indirect Cycle Across Parent, Child, or Profile

A reference cycle does not have to sit inside the same `<properties>` block. Example:

**Parent POM (fragment):**

~~~xml
<properties>
    <output.dir>${base.dir}/outputs</output.dir>
</properties>
~~~

**Child POM (fragment):**

~~~xml
<properties>
    <base.dir>${output.dir}</base.dir>
</properties>
~~~

After Maven merges inherited configurations, the two properties depend back on each other. When a profile actively changes one of the two properties, the dependency graph can also shift per build.

Fix by establishing a single "source of truth":

~~~xml
<properties>
    <base.dir>${project.build.directory}</base.dir>
    <output.dir>${base.dir}/outputs</output.dir>
</properties>
~~~

If you want a child to vary the root location, it is better to expose a configuration variable that **never references the derived variable**, e.g., `<base.dir>target</base.dir>` (if the project truly needs it), and build paths one-way from there.

### 3.4. Cycle Through a Project Model Field

Another **counterexample**:

~~~xml
<build>
    <directory>${project.build.directory}/custom</directory>
</build>
~~~

The snippet above uses the value of `project.build.directory` to define the **`build.directory` field** itself being resolved. Unlike **reading** `${project.build.directory}` inside a plugin parameter, this **redefines** the field in terms of itself. Do not do this.

If you only need a custom path for one plugin, keep the default build directory and use:

~~~xml
<configuration>
    <outputDirectory>${project.build.directory}/custom</outputDirectory>
</configuration>
~~~

This is a plugin fragment, **only** meaningful when `<configuration>` belongs to a goal/plugin that has a valid `outputDirectory` parameter. If you truly want to change `build.directory` for the entire project, use a separate value that does not refer back to `project.build.directory`, such as `<directory>build-output</directory>`, and account for impacts on plugins/IDE/CI.

### 3.5. Technique for Finding Cycles Before Running a Build

When facing a long chain of properties:

1. List all property names **defined** (in parent, child, profiles, and plugin config).
2. For each property, note which other properties/model fields its value references.
3. Starting at a suspect property, follow reference edges; if you revisit a node you already passed, you have found a **cycle**.
4. Replace the root node with a **ground value**: a literal version, an un-overridden `project.build.directory`, or a well-documented external input.
5. Re-run `mvn validate`, evaluate the property, and compare the effective POM.

Example diagram:

~~~text
Bad:
  output.dir ───> generated.dir
      ^                 |
      |_________________|

Good:
  project.build.directory
            |
            v
       generated.dir
            |
            v
         output.dir
~~~

Software or plugins can process some expressions differently, so **merely seeing `BUILD SUCCESS` is not enough**: inspect the final value of the path/plugin in real output.

## 4. Machine-Specific Dependencies: Anti-Patterns to Avoid

A POM committed to Git is the entire team's build contract, not a snapshot of the author's personal machine setup. Examples like the following **should not appear in a shared POM**:

~~~xml
<properties>
    <custom.jdk.path>C:\Users\Alice\jdk-17</custom.jdk.path>
    <vendor.jar.path>/Users/alice/Downloads/vendor.jar</vendor.jar.path>
    <release.out>/home/alice/Desktop/releases</release.out>
    <local.server>http://localhost:8080</local.server>
</properties>
~~~

These values might exist on one laptop yet fail on Linux CI, another Windows machine, or macOS. Usernames, drive letters, folder structures, shells, proxies, locales, and installed tools differ. Hardcoded paths can also leak internal machine layouts into artifacts/logs.

| Red Flag | Consequence on Other Machines | Better Alternative |
| --- | --- | --- |
| `C:\Users\Alice\...`, `/Users/alice/...`, `/home/alice/...` | File/directory does not exist | Project-relative paths via `project.basedir`/`project.build.directory` |
| `C:\Program Files\Java\...` for compiler | Wrong OS, JDK installed elsewhere | Provision JDK in CI, `maven.compiler.release`, Maven Toolchains when needed |
| `<scope>system</scope>` + `<systemPath>...` | Dependency only exists on the author's machine | Publish dependency to a managed repository and declare via GAV |
| Hardcoding passwords/tokens directly in `pom.xml` | Sensitive data leaked in Git/artifacts/logs | CI secrets or access-controlled `settings.xml` |
| Relying on `env.HOME` to find source code | `HOME` differs across OS/users | Keep sources in repo, use module paths |
| Profile activated by a file existing only on a laptop | CI uses a different build configuration | Explicit `-Pprofile-id` or consistent activation rules |
| Uncontrolled `SNAPSHOT`/changing version ranges | Today's build differs from tomorrow's | Pin/control dependency and plugin versions |
| Generating files containing username/absolute path/current time | Artifacts differ across machines/runs | Avoid leaking environment data, configure reproducible output |

**One nuance to distinguish:** using `${user.home}` or `${env.JAVA_HOME}` **does not automatically make a build portable**. It merely hides a machine path behind a variable. If a build step *requires* a directory at that location, other machines must still satisfy the exact same environment contract or have a verified alternative configuration.

## 5. Portable Paths: Anchored to the Project, Not the Machine

### 5.1. Properties to Use

| Expression | Role | When Appropriate |
| --- | --- | --- |
| `${project.basedir}` | Root directory of the module being evaluated | Config files inside the repository/module |
| `${project.build.directory}` | Module output directory, default `target` | Generated sources, reports, temporary outputs |
| `${project.build.outputDirectory}` | Main class output, default `target/classes` | Plugins processing classes |
| `${project.build.testOutputDirectory}` | Test class output, default `target/test-classes` | Plugins processing tests |
| `${project.version}` | Effective project version | Manifest metadata, resource filtering |
| `${project.build.sourceEncoding}` | Content encoding when supported by plugins | Maintaining consistent UTF-8 |

A **valid** snippet inside a POM:

~~~xml
<properties>
    <generated.sources.dir>${project.build.directory}/generated-sources/mytool</generated.sources.dir>
    <report.dir>${project.build.directory}/reports/mytool</report.dir>
</properties>
~~~

If your plugin has matching output parameters, derive paths from those properties. When the project is checked out into a different folder, Maven still computes paths relative to the module.

### 5.2. Relative Paths Do Not Mean Every Build Is Byte-for-Byte Identical

A build can succeed on both Windows and Linux yet produce different artifacts due to line endings (CRLF/LF), timestamps, archive entry ordering, encoding, JDK, plugins, locale, or environment variables. A **portable build** means it runs via the same process anywhere; a **reproducible build** in the stricter sense means given identical controlled inputs/environments, it produces byte-for-byte identical artifacts.

Do not embed **absolute paths** in JAR metadata, resource files, or generated code unless it is explicitly designed runtime output. Files under `target` are usually **not committed** to Git because they can be regenerated from inputs and configuration.

### 5.3. Problems with `system`-Scope Dependencies

**Anti-pattern**:

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>vendor-lib</artifactId>
    <version>1.0</version>
    <scope>system</scope>
    <systemPath>C:\Users\Alice\libs\vendor-lib.jar</systemPath>
</dependency>
~~~

This bypasses normal dependency resolution and depends on a machine-local file. It also makes transitive dependency management difficult. The proper approach is to upload legitimate libraries into a managed repository and use:

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>vendor-lib</artifactId>
    <version>1.0</version>
</dependency>
~~~

This is an **illustrative dependency fragment**: artifact `org.example:vendor-lib:1.0` must actually exist in a repository the build is permitted to access. Do not assume it is available on Maven Central.

## 6. Complete Java 17 Example: One-Way Properties, Username-Independent Build

This example demonstrates practical property usage: defining a **default value in the POM**, **filtering a resource during the build**, and **allowing intentional overrides** via the Maven CLI. The project contains no absolute paths or secrets. Every file can go into Git; Maven produces outputs under `target`.

### 6.1. Project Structure

~~~text
portable-maven/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── org/
        │       └── example/
        │           └── App.java
        └── resources/
            └── app.properties
~~~

### 6.2. Complete POM

Create `portable-maven/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>portable-maven</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <app.message>Portable Maven build</app.message>
    </properties>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
                <includes>
                    <include>app.properties</include>
                </includes>
            </resource>
        </resources>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>org.example.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Why is this POM portable?**

- Target Java version is declared in one place via `maven.compiler.release=17`; the build machine needs a **JDK supporting release 17**, without hardcoding the JDK location.
- `src/main/resources/app.properties` is filtered in the `process-resources` phase, before `compile` and `package`. No absolute paths are used; Maven follows the standard directory layout.
- Core plugins have explicit versions, reducing drift when upgrading toolchains.
- The JAR Plugin declares `Main-Class` so `java -jar` works; the example has no external runtime libraries.
- `app.message` is a **one-way** config value used to generate the resource, never referencing back into resource content or itself.

**Scope of the example:** It demonstrates a project with no external dependencies and one simple text resource. If you have resources sensitive to framework `${...}` markers, restrict filtering to exact files and delimiters; never turn on filtering blindly for binaries or every config file.

### 6.3. Java Code: `src/main/java/org/example/App.java`

~~~java
package org.example;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class App {
    public static void main(String[] args) throws IOException {
        Properties properties = new Properties();

        try (InputStream stream =
                     App.class.getResourceAsStream("/app.properties")) {
            if (stream == null) {
                throw new IllegalStateException("Missing app.properties");
            }
            properties.load(stream);
        }

        System.out.println(properties.getProperty("app.message"));
    }
}
~~~

Java reads the resource via the **classpath**. Even when the program runs outside the project directory, the config file packaged inside the JAR remains readable. `Properties.load(InputStream)` follows Java properties conventions; the sample value uses only ASCII characters so results stay accurate across environments.

### 6.4. Resource: `src/main/resources/app.properties`

~~~properties
app.message=@app.message@
~~~

The Maven Resources Plugin supports the `@app.message@` placeholder when filtering is enabled; at build time, `<app.message>Portable Maven build</app.message>` from the POM is injected into the resource. The filtered file at `target/classes/app.properties` will contain:

~~~properties
app.message=Portable Maven build
~~~

Choosing the `@...@` delimiter separates it cleanly from many frameworks' runtime placeholders, though you should still check the plugin's delimiter configuration when a project has custom plugins/filters.

### 6.5. Building and Running in Practice

From the directory containing `pom.xml`:

~~~bash
java -version
javac -version
mvn -version
mvn clean package
java -jar target/portable-maven-1.0.0.jar
~~~

**Exact stdout of the `java -jar` command:**

~~~text
Portable Maven build
~~~

Maven may download plugins from repositories on the first run. Maven build logs are not the program's stdout.

Try overriding a **non-sensitive** value right on the command line:

~~~bash
mvn clean package -Dapp.message=CI_OK
java -jar target/portable-maven-1.0.0.jar
~~~

Stdout is now:

~~~text
CI_OK
~~~

This is an **intentional input** for the build, not a secret path or credential. `target/classes/app.properties` or the JAR contents will change because the property is **interpolated during packaging**. Do not call these two artifacts byte-for-byte reproducible when CLI inputs differ; they are two distinct build configurations.

You can inspect the archive:

~~~bash
jar tf target/portable-maven-1.0.0.jar
~~~

Look for `org/example/App.class`, `app.properties`, and `META-INF/MANIFEST.MF`. To see the filtered value, open `target/classes/app.properties` with a text editor/terminal. If the JAR reports a missing Main-Class, check the manifest and the Maven JAR Plugin configuration.

## 7. Profiles: Controlled Customization Without Surprising Environment Activation

Maven profiles are appropriate when **the same POM needs intentional build configurations** such as integration testing, release environments, or CI settings. They should not make it hard for readers to tell when the project uses which configuration.

Example fragment added inside `<project>` of the sample POM (not a new complete POM):

~~~xml
<profiles>
    <profile>
        <id>ci</id>
        <properties>
            <app.message>Portable Maven CI build</app.message>
        </properties>
    </profile>
</profiles>
~~~

Run:

~~~bash
mvn clean package -Pci
java -jar target/portable-maven-1.0.0.jar
~~~

Stdout:

~~~text
Portable Maven CI build
~~~

This is an **explicitly enabled profile**, easy to reproduce in CI and on other machines. In real projects, if a CI profile changes the **application artifact** rather than just verification steps, redesign how build-time and runtime configs are separated.

**Avoid abusing auto-activated profiles:**

- `activeByDefault` can lose effect whenever another profile in the same POM is activated; do not rely on it as an unchanging constant.
- Activation by JDK, OS, environment variables, or **disk file existence** can pick different configurations between a dev machine and CI.
- Inside a profile's `activation.file`, project model/properties expressions do not work like normal plugin config; Maven documentation explicitly notes specific limits. Do not expect `${project.build.directory}` to always interpolate in file activation.
- Profiles in `settings.xml` belong to the personal environment; profiles in the POM belong to project configuration. Do not assume profiles with the same ID but different definitions will behave as desired.

If OS/JDK activation is unavoidable (e.g., native plugins), document the support matrix and run builds on every OS. For choices like `ci` or `integration-test`, explicit profile names and activation flags are generally preferred.

### 7.1. Checking Which Profiles Are Enabled

~~~bash
mvn help:active-profiles
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

These commands use the Maven Help Plugin; machines without cached plugins may need to download them on the first run. `effective-pom.xml` lets you compare `app.message` and plugin configuration after profiles are applied. To check when the CI profile is enabled, add `-Pci` to the corresponding Maven command.

**Do not check profiles solely by opening the source POM:** a value can come from parent, profile, CLI, or settings; inspect the **effective** configuration in the actual build session.

## 8. Separating Project Configuration from Environment-Specific Information

Place each type of information where it belongs:

| Type of Information | Preferred Location | Commit? |
| --- | --- | --- |
| Project coordinates, Java release, plugin versions | `pom.xml` and shared parent POM | Yes |
| Resources/source code needed for the build | `src/main/...` under version control | Yes |
| Non-sensitive parameters with default values | `<properties>` or sample config files | Yes, if shared values |
| Profile IDs, server/mirror names (no secrets) | POM or appropriate docs | Yes, if non-sensitive |
| Proxies, custom local repository, user mirrors/credentials | `~/.m2/settings.xml` or global settings | Normally do not commit personal settings |
| Deploy tokens/passwords, signing secrets | CI secret store or protected settings | Never commit values |
| Machine-specific JDK install directory | Environment toolchain/settings, `JAVA_HOME` | Never hardcode in POM |
| Build files, reports, generated sources | `target/` | Normally do not commit |

### 8.1. What Is `settings.xml` Used For?

Maven keeps user settings in `~/.m2/settings.xml`; global settings live in the Maven installation. This file can contain environment-specific **proxies**, **mirrors**, **localRepository**, **servers**, and **profiles**. Those items generally should not be duplicated directly into a shared POM.

Minimal **settings.xml** example for a deploy server whose ID matches a release configuration:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <servers>
        <server>
            <id>company-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

`MAVEN_REPO_USER` and `MAVEN_REPO_TOKEN` are **illustrative environment variable names**, containing no real secrets in this documentation. To actually deploy, the project also needs repository/`distributionManagement` configuration and a server with a matching ID; the example only illustrates separating credentials from the POM.

**Security:** Use CI secret stores and secure secret injection, restricting read permissions on settings. Maven 3 password encryption only reduces accidental exposure and **does not replace a secret manager**. Never print effective settings, debug logs, or commands containing tokens publicly; some tools mask passwords, but you should not treat masking as an absolute guarantee.

### 8.2. Maven Toolchains When Selecting a JDK

Setting `<maven.compiler.release>17</maven.compiler.release>` only sets the **compilation target**, and does not download or locate a JDK on disk. When multiple modules need different JDKs or Maven runs on a separate JDK, **Maven Toolchains** can help supported plugins use a matching JDK without hardcoding `C:\...\jdk` in the POM.

A toolchain request belongs to the project; the actual JDK path can come from toolchain setup on the machine/CI. Not all plugins support toolchains equally; check plugin documentation. If you do not need that complexity, running Maven with a JDK supporting the target `release` is usually sufficient.

## 9. Analyzing Reference Cycles and Fixing Them Intentionally

### 9.1. Broken Configuration from Copy/Paste

**Do not use:**

~~~xml
<properties>
    <cache.dir>${work.dir}/cache</cache.dir>
    <work.dir>${cache.dir}/work</work.dir>
</properties>
~~~

Cyclic structure: `cache.dir → work.dir → cache.dir`. Saying "but I declared both of them" does not solve it because **neither has an independent base value**.

**Use:**

~~~xml
<properties>
    <work.dir>${project.build.directory}/work</work.dir>
    <cache.dir>${work.dir}/cache</cache.dir>
</properties>
~~~

Both properties can now be computed from the build directory with no backward reference.

### 9.2. Configuration Dependent on the Builder's Username

**Do not use:**

~~~xml
<properties>
    <generator.input>/home/developer/schema/api.yaml</generator.input>
</properties>
~~~

**Use instead if the schema lives in the repository:**

~~~xml
<properties>
    <generator.input>${project.basedir}/src/main/schema/api.yaml</generator.input>
</properties>
~~~

Do not merely replace it with `${user.home}/schema/api.yaml` and assume the build is now reproducible: that schema file may still not exist in CI. If the input truly comes from an external system, establish a clear download/sync step with versioning/checksums and proper access permissions.

### 9.3. Misconfiguring Environment Variables in the POM

**Risk:**

~~~xml
<properties>
    <api.endpoint>${env.API_ENDPOINT}</api.endpoint>
</properties>
~~~

If `API_ENDPOINT` is not set on a machine, a plugin may receive the unreplaced string, an empty value, or fail when using it. This depends on where interpolation occurs and on the plugin, so **do not rely on a uniform Maven message**.

**Controlled options:**

- For **runtime** configuration, have the application read runtime env/config instead of baking a production endpoint into the JAR at build time.
- For **required build-time inputs**, declare the CI contract needing `API_ENDPOINT` and validate presence/format at the appropriate build step.
- For **non-sensitive** values that can share a default, place the default in `<properties>` and allow intentional overrides via profiles or `-D`, documenting the impact on the artifact.
- For credentials, never store values directly in the POM; use secrets/settings mechanisms.

Avoid creating cycles like `<api.endpoint>${api.endpoint}</api.endpoint>` just to "wait for an external variable override". A build without an override should have a clear state: either use a real default, or fail early with a meaningful error.

### 9.4. When Parent, Child, and CLI All Define the Same Property

Consider this scenario:

- Parent defines `<app.message>Base</app.message>`.
- Child defines `<app.message>Child</app.message>`.
- Profile `ci` defines `<app.message>CI</app.message>`.
- The Maven command may pass `-Dapp.message=CLI_OK`.

Do not guess the final value solely from the first POM fragment you see. Run the **exact intended command**, then inspect using Maven Help Plugin and check the filtered file. In particular, avoid splitting cyclic property definitions across POM/profile layers; post-inheritance merging can create cycles that individual files alone do not reveal.

## 10. How to Verify Interpolated Values and the Real Build

In the directory containing `pom.xml`, helpful diagnostic commands:

~~~bash
mvn -version
mvn validate
mvn help:evaluate -Dexpression=project.build.directory -q -DforceStdout
mvn help:evaluate -Dexpression=app.message -q -DforceStdout
mvn help:effective-pom -Doutput=effective-pom.xml
mvn help:active-profiles
mvn clean verify
~~~

**Meaning:**

1. `mvn -version` confirms Maven, Java, and Java home of the running process; if a build fails due to JDK, check here first.
2. `mvn validate` verifies whether Maven can build the model and run the `validate` phase. It does not automatically check properties only used in later goals.
3. `help:evaluate` evaluates **a single expression**, useful for spotting lingering `${...}` placeholders or mispointed paths.
4. `help:effective-pom` exports the computed model after inheritance and profiles. The output file is for **investigation**, not guaranteed to match every run if flags/profiles differ.
5. `help:active-profiles` explicitly lists effective profiles.
6. `mvn clean verify` verifies the project from a clean state, covering compile/test/package and goals bound up to `verify`.

For the sample project in section 6, after `mvn clean package`, inspect:

~~~text
target/classes/app.properties
target/portable-maven-1.0.0.jar
~~~

`app.properties` in `target/classes` must contain the exact filtered value; if it still says `@app.message@`, check resource filtering and `includes` scope. If the value contains an unexpected username/path, trace the property and its override source.

### 10.1. Find the Property's Source, Not Just Its Value

`help:evaluate` returns the final value; it does not necessarily tell you **who set that value**. When suspecting an override:

- Inspect the current `pom.xml`, parent POMs, active profiles, and `-D` user properties on the exact build command.
- Inspect `settings.xml` **of the exact user/CI process** when values come from settings.
- Inspect env vars and the JDK of the actual process. An IDE's integrated terminal, a regular terminal, and a CI runner can receive different environments.
- Check the plugin goal consuming the property, as the plugin may have its own defaults or expressions.
- Compare the effective POM and artifacts/output produced with **identical flags**; never use an effective POM generated with `-Pdev` to explain an artifact built with `-Pci`.

If the model cannot even be constructed due to a circular reference, `help:evaluate` may fail too. In that case, read the error from `mvn validate -e`, inspect declarations directly, and draw the property graph first; do not keep trying to run POM-inspection plugins while the model remains invalid.

### 10.2. Testing Portability in a Clean Environment

A practical habit: after building on a dev machine, re-run in a **clean checkout** or a CI/container environment with a pinned JDK/Maven, a separate/minimal local repository cache, and no stray files outside Git. If the build only succeeds when `/home/developer` exists, that is a sign of a leaked machine dependency.

Note that a fresh environment may require Internet access to fetch dependencies/plugins and may have its own mirror/settings configuration. That is **not automatically a POM bug**; distinguish structured network inputs (repositories) from accidental dependencies on files in a home directory.

## 11. Checklist Toward Reproducible Builds

A reliable Maven project should have:

1. **Acyclic properties.** Every interpolation chain terminates at a literal or well-defined model/input value; never redefine a field in terms of itself.
2. **Version-controlled project inputs.** Required schemas, templates, sources, and resources reside in the repo or have a clear versioned download mechanism.
3. **Project/module-anchored paths.** Prefer `project.basedir`, `project.build.directory`, and standard directory layout over home/Downloads/Desktop.
4. **Controlled versions.** Pin plugin/dependency versions appropriately, avoiding unintended SNAPSHOTs/version ranges.
5. **Explicit JDK and Maven.** Specify the Java target, use Wrapper/CI toolchains when appropriate; avoid implicitly relying on the author's local JDK.
6. **Transparent profile activation.** Use `-Pci`, `-Pintegration-test` when truly needed; avoid profiles turning on silently from accidental files/OS.
7. **No secrets in POM/Git.** Put credentials in CI secret stores or protected settings; avoid echoing/logging tokens.
8. **Builds from a clean state.** CI runs `mvn clean verify`/appropriate checks on a fresh checkout rather than relying on leftover generated files.
9. **Stable artifact inputs.** Avoid embedding usernames, absolute paths, current timestamps, or unordered file lists into artifacts.
10. **Reproducible artifacts when byte-for-byte identity is required.** Use plugins supporting reproducible output, configure `project.build.outputTimestamp` if needed/supported, and actually compare artifacts across two environments.

**About `outputTimestamp`:** Maven documentation supports the `project.build.outputTimestamp` property to control timestamps when packaging plugins support it, for example:

~~~xml
<properties>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
~~~

This is an illustrative snippet added to a POM; pick a stable timestamp per release workflow instead of setting `now()` on every run. Reproducible output is **not just a timestamp**: it depends on JDK version, plugins, line endings, encoding, and environmental data baked into the artifact by the build. In newer Maven versions, some reproducible modes are enabled by default; still verify actual artifacts rather than guessing every plugin's behavior.

## 12. Troubleshooting Table

| Symptom | Possible Cause | Priority Action |
| --- | --- | --- |
| Build fails while interpolating properties | Self-referencing property or cycle across multiple properties | Draw dependency graph; set independent base value; never define a field using itself |
| `${...}` placeholder remains in effective output | Value undefined in that context, cycle, or interpolation unsupported | Check property name, POM/profile/CLI, and usage site |
| `mvn validate` PASSES yet a later plugin phase FAILS | Property is only read by plugin in a later phase | Run actual phase, check goal and plugin configuration |
| Builds on laptop, CI reports file not found | Absolute path or source file outside repo | Use project-relative path or controlled input generation/fetch step |
| Works on Windows, fails path on Linux | Drive letter/backslash, OS profile, shell tool, or case-sensitive filenames | Use portable Maven plugins/layout; test on supported OSes |
| `systemPath` points to a library in Downloads | Dependency outside repository and tied to machine | Publish library to repo and use GAV dependency |
| `env.*` property present sometimes, missing other times | Env differs across shells, IDEs, or CI runners | Define env contract, validate var before build; avoid baking runtime secrets |
| Profile silently activates on some machines | `activeByDefault`, OS, JDK, property, or file activation | Use `help:active-profiles`; enable explicitly with `-P` |
| POM uses plaintext credentials | Secret config mixed into source control | Remove from POM, move to secret manager/settings; rotate exposed tokens |
| Build uses unexpected JDK | Different `JAVA_HOME`/PATH/IDE Maven runner | Check `mvn -version`; use consistent toolchain/CI setup |
| Project writes files to `/Users/...` | Hardcoded plugin `outputDirectory` | Use `project.build.directory` and check directory permissions |
| Output JAR differs byte-for-byte between two machines | Timestamps, file ordering, JDK, plugins, or environment leaks | Configure reproducible output and use artifact diff tools |
| Child POM changes property and parent/plugin runs differently | Override after inheritance/profile/CLI changed interpolation | Compare effective POM of exact build; design short, one-way properties |
| `@app.message@` not replaced in resource | Filtering disabled or wrong delimiter/resource path | Check `<resources>`, plugin, and `target/classes/app.properties` |
| `java -jar` reports no `Main-Class` | JAR Plugin did not set entry point in manifest | Check `META-INF/MANIFEST.MF`, plugin config, and rebuild |

## 13. Self-Check Exercises

**Question 1.** `<properties>` has `<a>${b}</a>` and `<b>${a}</b>`. What is the core mistake?  
**Answer:** The property graph has a cycle `a → b → a` with no root value; set one independent value and derive the remaining properties from it.

**Question 2.** Is replacing `/Users/alice/lib/client.jar` with `${user.home}/lib/client.jar` portable?  
**Answer:** Not necessarily. Although the path varies by user, `client.jar` still must exist on every machine. A more sustainable approach is publishing the dependency to a repository and declaring its GAV.

**Question 3.** Do `${project.build.directory}/generated` and `<build><directory>${project.build.directory}/generated</directory></build>` mean the same thing?  
**Answer:** No. The first *reads* the build directory to configure output for another purpose. The second **redefines `build.directory` itself in terms of itself**, risking self-reference.

**Question 4.** An app needs a production endpoint at runtime. Should Maven filter `${env.PROD_URL}` into the JAR at build time?  
**Answer:** Usually not if the same artifact will be deployed across multiple environments. Separate runtime configuration from the build and supply the endpoint at run/deploy time.

**Question 5.** Build passes on a personal machine yet CI fails with `Could not find artifact` on a `systemPath` JAR. How to fix?  
**Answer:** Avoid personal system-scoped files, publish the dependency to a managed Maven repo, declare the dependency by GAV, and configure repository access for CI.

**Question 6.** Why is reading `pom.xml` alone not enough to determine the actual `app.message`?  
**Answer:** The value can be altered by parent/child, profiles, or `-D`; check the effective POM, command arguments, and the filtered output file.

**Question 7.** If a build runs on both Windows and Linux, is it guaranteed to produce the same JAR hash?  
**Answer:** No. The hash is also affected by timestamps, encoding/line endings, JDK, plugins, and content embedded in the artifact. Reproducible builds must be designed and verified explicitly.

**Question 8.** Why doesn't `<maven.compiler.release>17</maven.compiler.release>` solve provisioning the JDK on CI?  
**Answer:** It specifies the compilation target, not installing the JDK. CI needs a suitable JDK or managed toolchain/plugin setup.

## 14. Conclusion

Two habits keep Maven projects maintainable: **one-way properties** and **POMs free of accidental ties to the author's machine**. When referencing properties, verify the base value and avoid cycles even across multiple POMs/profiles. When configuring paths, use project/build directories; when needing environment variables, profiles, or settings, distinguish what is shared build config, what is environment-specific input, and what is a secret.

The final verification step is not merely `mvn package` on one laptop, but **reading the effective POM**, checking active profiles, building from a clean state in another environment, and confirming actual outputs/paths/versions.

## Official References

- [Apache Maven — POM Reference, Properties](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to the POM, Interpolation](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Configuring Maven](https://maven.apache.org/guides/mini/guide-configuring-maven.html)
- [Apache Maven Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html)
- [Apache Maven — Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html)
- [Apache Maven — Password Encryption / Security Notes](https://maven.apache.org/guides/mini/guide-encryption.html)
