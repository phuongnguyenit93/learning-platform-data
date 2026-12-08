# Profiles in POM, Settings, and Maven's Scope of Impact

## 1. Objective and Nature of a Maven Profile

A Java project often has one shared `pom.xml` yet needs different build configurations: running fast tests on a developer's machine, full tests on CI, downloading libraries from an internal repository, or using OS-appropriate parameters. A Maven **build profile** lets you group named configurations and activate them via commands or conditions.

A profile is a **configuration mechanism at the time Maven builds the model and runs the build**. It is not a Java runtime profile when the program is running, does not automatically create a Spring profile, does not automatically start a database, and does not configure a plugin unless a valid configuration is declared. When active, a profile contributes Maven-allowed elements to the effective model.

Two key definition locations:

- **POM profile:** resides in `pom.xml` and is managed as part of the project's configuration. It can modify properties, dependencies, plugins, and many allowed build elements.
- **Settings profile:** resides in installation-level or user-level `settings.xml`. It mainly supplies environment-specific properties, repositories, and pluginRepositories.

The goal of this lesson is to understand **where profiles are declared**, **activation conditions**, **scope of impact**, **precedence rules**, and **how to verify** them with Maven. We will also build a Java 17 example to observe both profile types working together.

## 2. POM Profiles: Project-Owned Configuration

A POM profile goes under `<project><profiles>`. A simple structure:

```xml
<profiles>
    <profile>
        <id>qa</id>
        <properties>
            <demo.profile.mode>qa</demo.profile.mode>
        </properties>
    </profile>
</profiles>
```

This is a **snippet**, not a standalone POM. When running `mvn -P qa verify` in a project containing that profile, Maven applies `demo.profile.mode=qa` to the project's build model.

A POM profile can affect allowed elements in the Maven model, such as:

- `<properties>`: values for interpolation, compiler/test/plugin/resource settings;
- `<dependencies>`: libraries actually added to the classpath in the appropriate scope;
- `<dependencyManagement>`: dependency version and configuration management;
- `<build><plugins>` or `<pluginManagement>`: plugin goals, configurations, and executions;
- `<build><resources>` / `<testResources>`: resource processing rules;
- `<repositories>` and `<pluginRepositories>`: locations to resolve artifacts/plugins;
- `<modules>`: the set of modules an aggregator collects in certain build scenarios;
- other valid elements such as reporting/distributionManagement.

**Not every element of `<project>` can be placed in a profile**. For example, do not use `<artifactId>` in a profile to arbitrarily change a project's GAV. You cannot put `<build>` items outside Maven's supported subset into a profile and expect the POM to remain valid. Maven may report `Malformed POM` if the structure is invalid.

**Use a POM profile when the variation is a project build rule that can be shared and reviewed via Git**, such as an integration test suite, quality-check plugins, or dependencies for an experimental feature. Anything that needs to be consistently reproducible on every machine should be placed outside profiles or defined as an explicit default in the POM/parent.

## 3. Settings Profiles: Installation- or User-Level Configuration

### 3.1. Two `settings.xml` Locations in Maven 3

```text
Global settings: ${maven.home}/conf/settings.xml
User settings:   ${user.home}/.m2/settings.xml
```

**Global settings** belong to the Maven distribution currently running; using the Maven Wrapper or a Maven installation in a different path may point to a different global file. **User settings** belong to the operating system account running the Maven process; in CI, that is typically the runner account.

If both exist, Maven **merges** them, with **user settings taking precedence on conflicts**. Content present only in global settings can still remain effective. The user settings file is not required to exist.

A typical settings profile:

```xml
<profiles>
    <profile>
        <id>company-network</id>
        <properties>
            <demo.profile.region>office</demo.profile.region>
        </properties>
    </profile>
</profiles>
<activeProfiles>
    <activeProfile>company-network</activeProfile>
</activeProfiles>
```

This is a **snippet inside the root `<settings>`**, not a complete file. `<activeProfiles>` lists IDs to activate via settings. A settings profile can be active even when no POM profile shares its name.

### 3.2. What Exactly Can a Settings Profile Contain?

A settings profile has only a subset compared to a POM profile: **`<activation>`, `<properties>`, `<repositories>`, `<pluginRepositories>`**, along with the `<id>` identifier. A settings profile **cannot directly declare** `<build>`, `<dependencies>`, `<dependencyManagement>`, or `<plugins>`.

Note the distinction between **settings profiles** and the **entire settings file**: sections like `<servers>` (credentials), `<mirrors>`, and `<proxies>` are defined at the **root level of settings**, not inside a `<profile>`. A settings profile can add a repository, but passwords must not be stuffed into a POM structure or Java resource.

Properties in a settings profile **can indirectly affect the build** if the POM or plugins use them as interpolation variables. For instance, a POM configured with `<filtering>true</filtering>` can read an environment property from a settings profile and write it into a `.properties` file. However, a settings profile still cannot attach plugin executions directly.

### 3.3. Comparing the Scope of the Two Profile Types

| Attribute | POM profile | Settings profile |
| --- | --- | --- |
| Storage location | Project/parent `pom.xml` | Global or user `settings.xml` |
| Usually in Git? | Yes, when POM is committed | Personal settings should not be committed |
| Declare properties | Yes | Yes |
| Declare repository/pluginRepository | Yes | Yes |
| Add dependencies | Yes | Not directly |
| Adjust plugins/build | Yes, via valid elements | Not directly |
| Activate with `-P` | Yes | Yes |
| JDK/OS/property/file conditions | Yes | Yes |
| Scope of use | Project / applicable inherited model | Maven session using those settings |
| Recommended use | Project build behavior | Network, environment, or user specifics |

**Principle:** information describing how to build the product belongs in the POM, while information specific to a machine or environment belongs in settings. This keeps source code portable and limits credential exposure.

## 4. Ways to Activate Profiles

### 4.1. Explicit Activation with `-P`

`-P` accepts an ID or a comma-separated list of IDs:

```bash
mvn -P qa clean verify
mvn -P qa,extra-checks verify
```

The first command enables the `qa` profile for the current Maven invocation; the second requests both. `-P` does not create new profiles, does not edit the POM or settings, and does not keep profiles active in subsequent runs if the flag is omitted.

You can deactivate a profile using negation syntax, for example:

```bash
mvn -P=-local-default verify
```

The `-P=-id` form avoids shell issues when an argument begins with `!` or `-`. In Maven 4, specifying a nonexistent profile ID may cause the build to be rejected; the `?` prefix allows marking a profile as optional in Maven 4 syntax. Check the documentation for the **Maven version you are running** instead of relying on invalid profile IDs being ignored.

### 4.2. Automatic Activation with `<activation>`

A POM profile can activate based on a property supplied via CLI:

```xml
<profile>
    <id>experimental</id>
    <activation>
        <property>
            <name>enableExperimental</name>
            <value>true</value>
        </property>
    </activation>
    <properties>
        <demo.feature.experimental>true</demo.feature.experimental>
    </properties>
</profile>
```

This is a **snippet inside `<profiles>`**. The command:

```bash
mvn -DenableExperimental=true verify
```

activates `experimental` because it matches `<activation><property>`. **`-D` by itself only supplies a property**; without a matching activation block, passing `-Dfoo=bar` does not automatically activate a profile named `foo`. Do not confuse a property declared inside the POM with a property already available to activate a profile during the same model-building pass.

Other automatic activations:

- **JDK:** matches the version or version range of the JDK running Maven;
- **OS:** matches name/family/architecture/version;
- **file:** file exists (`exists`) or is missing (`missing`);
- **activeByDefault:** active when no other profile causes the default to be disabled;
- **packaging:** in Maven 3.9+, packaging can be matched via an activation property where applicable.

Activation conditions inspect the actual environment; they are not arbitrary feature flags Maven guesses from code. When multiple **types** of conditions appear in a single activation, all conditions must be satisfied simultaneously. Do not add multiple conditions of the same type expecting OR logic.

### 4.3. `activeByDefault` Does Not Mean Always Enabled

A POM profile can have:

```xml
<activation>
    <activeByDefault>true</activeByDefault>
</activation>
```

If another profile in the same POM is activated via an applicable mechanism, the activeByDefault profile can automatically turn off. Therefore, do not place critical configurations **only** inside an activeByDefault profile without verifying their effect in other modes. If something is required for every build, consider moving it to the base POM/parent.

### 4.4. `<activeProfiles>` in Settings

At the root of `<settings>`:

```xml
<activeProfiles>
    <activeProfile>company-network</activeProfile>
</activeProfiles>
```

This list activates the profile ID declared in settings and/or resolved by Maven according to the applicable model. As a result, any project invoked with those settings can receive the repositories/properties of the active profile without every project's POM duplicating the settings profile.

You can use `-P qa` to enable a POM profile **simultaneously** with another active settings profile. Profiles from the two sources do not follow a "one source at a time" rule.

### 4.5. Selecting a Different Settings File via CLI

```bash
mvn -s my-user-settings.xml help:active-profiles
mvn -gs my-global-settings.xml help:active-profiles
```

- `-s` / `--settings` selects **user settings** instead of the default path.
- `-gs` / `--global-settings` selects **global settings** instead of the default path.
- Specifying a file at one level does not mean Maven automatically drops settings at the other level.
- In CI and IDEs, verify which settings file and Maven distribution are actually selected.

## 5. Inheritance Scope and Determining Precedence

### 5.1. Profile Definitions Are Not Automatically Inherited via Parent

This is a very common misconception: **profile definitions are not automatically inherited by child POMs**. Maven processes profiles quite early when building the model. **The effects of an active parent profile**—such as plugin configurations or properties added to the parent's effective POM—can be inherited under normal rules. However, the child does not receive a "new" profile definition to evaluate different activations solely through the `<parent>` relationship.

Conceptually:

```text
parent/pom.xml:
  profiles:
    id=quality       (only takes effect when active in the parent model)
    when active: plugin or property configuration

child/pom.xml:
  <parent>...parent...</parent>
  does not automatically own profile id=quality
```

Sharing the same profile ID in parent and child also does not mean an activation condition on the child automatically activates the profile in the parent. Implicit activation is bound to its declaration scope, not a reactor-wide broadcast mechanism.

### 5.2. Settings Profiles Are Tied to the Maven Environment, Not the Parent

A profile in user/global settings can affect every project in a build using those settings. It is not passed through `<parent>`. When another team member clones Git, **POM profiles travel with the project**, whereas user settings profiles may be completely absent.

Therefore, when a build is not reproducible on CI, the first question is not "Does Maven support profiles?" but **which profile is defined in which source, whether it is active on this machine, and how the resulting effective POM differs?**

### 5.3. Precedence Rules to Know

1. **Base POM + active POM profile:** valid elements in the profile can override or extend base elements, depending on model merging.
2. **Multiple active profiles in the same POM or same external file:** for conflicting attributes, a profile **defined later** takes precedence over one defined earlier; do not assume precedence from the order of IDs in `-P a,b`.
3. **Global settings + user settings:** when contents overlap, user settings take precedence when merging the two settings files.
4. **Settings profile and POM profile with the same ID:** the Settings Reference notes that an active settings profile can override the corresponding values of a POM profile with the same ID. Avoid reusing the same ID across both sources unless intentionally designed and verified.
5. **CLI `-D` and other property sources:** these properties also affect interpolation and the build. Avoid assuming a "single universal precedence order" for all element types (properties, repositories, plugins, dependencies) without checking the merge type and Maven version.

Important: **precedence is not activation**. An inactive profile contributes none of its values, regardless of its ID or declaration position seeming to have "priority". Check in order: **profile exists → active → allowed to modify that element → how the effect merged**.

### 5.4. `dependencyManagement` Differs from `dependencies` Even Inside Profiles

A POM profile can put libraries in `<dependencies>` or only declare versions in `<dependencyManagement>`. The dependencyManagement section **does not automatically add a library to the classpath**. Snippet example:

```xml
<profile>
    <id>managed-versions</id>
    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.17.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</profile>
```

This snippet **is not a standalone POM**. If the profile is active, dependency management applies when a dependency is actually declared. **Do not put** this snippet in a settings profile because settings do not support dependencyManagement.

## 6. Runnable Java 17 Example: POM and Settings Profiles Working Together

We create a Maven project **without external dependencies** for simplicity. The POM profile controls the `demo.profile.mode` property; the settings profile provides the `demo.profile.region` property. The Maven Resources Plugin filters `app.properties` during the build. Java 17 reads the filtered file to display the output.

This example illustrates **build-time configuration**, not a Java API querying Maven profiles. It also embeds no secrets.

### 6.1. File Structure

```text
profile-lab/
├── pom.xml
├── settings-demo.xml
└── src/
    └── main/
        ├── java/
        │   └── com/example/profilelab/App.java
        └── resources/
            └── app.properties
```

Requires Maven 3.9.x, JDK 17+, and the ability to download plugins on first run. Open a terminal in the `profile-lab` directory.

### 6.2. The `pom.xml` File

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>profile-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <demo.profile.mode>base</demo.profile.mode>
    </properties>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>qa</id>
            <properties>
                <demo.profile.mode>qa</demo.profile.mode>
            </properties>
        </profile>
        <profile>
            <id>release-check</id>
            <properties>
                <demo.profile.mode>release-check</demo.profile.mode>
            </properties>
        </profile>
    </profiles>
</project>
```

The base POM declares `demo.profile.mode=base`. Two project profiles allow changing the value to `qa` or `release-check`. The example **intentionally enables only one mode at a time**; enabling both requires checking the profile ordering rules.

`<filtering>true</filtering>` instructs the Maven Resources Plugin to substitute placeholders in text resource files. Do not enable resource filtering indiscriminately on images/JARs or binary files as it can corrupt the data.

### 6.3. The `settings-demo.xml` File

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <profiles>
        <profile>
            <id>lab-machine</id>
            <properties>
                <demo.profile.region>lab</demo.profile.region>
            </properties>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>lab-machine</activeProfile>
    </activeProfiles>
</settings>
```

This file simulates **user settings** when using the `-s settings-demo.xml` flag without modifying real settings in `~/.m2`. The settings profile contains no plugins or dependencies—only an environment property. Real Maven global settings can still contribute configuration; if an organizational mirror/proxy exists, plugin downloads depend on them.

### 6.4. The `src/main/resources/app.properties` File

```properties
demo.profile.mode=${demo.profile.mode}
demo.profile.region=${demo.profile.region}
```

This is the **input** resource. After Maven filters it successfully with the `qa` profile and demo settings, `target/classes/app.properties` contains:

```properties
demo.profile.mode=qa
demo.profile.region=lab
```

If you only run Java without rebuilding, the program still reads the resource generated by the previous build; changing `-P` only takes effect when running Maven to regenerate the output.

### 6.5. The `src/main/java/com/example/profilelab/App.java` File

```java
package com.example.profilelab;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws IOException {
        Properties properties = new Properties();

        try (InputStream input = App.class.getResourceAsStream("/app.properties")) {
            if (input == null) {
                throw new IllegalStateException("Missing app.properties");
            }
            properties.load(input);
        }

        System.out.println("mode=" + properties.getProperty("demo.profile.mode"));
        System.out.println("region=" + properties.getProperty("demo.profile.region"));
    }
}
```

This Java 17 program simply reads a classpath resource via `getResourceAsStream`. It has no direct awareness of which Maven profile was active; the property text was chosen and written to disk by Maven at **build time**.

### 6.6. Run 1: Settings Profile Active, POM Mode at Default

```bash
mvn -version
mvn -s settings-demo.xml clean package
java -cp target/classes com.example.profilelab.App
```

The **exact output of the final Java command**:

```text
mode=base
region=lab
```

Explanation: the POM does not enable `qa` or `release-check`, so `demo.profile.mode=base` from the base POM is used. The settings profile `lab-machine` is active via `<activeProfiles>` and supplies `demo.profile.region=lab`.

### 6.7. Run 2: Simultaneously Enabling POM Profile `qa`

```bash
mvn -s settings-demo.xml -P qa clean package
java -cp target/classes com.example.profilelab.App
```

Java stdout:

```text
mode=qa
region=lab
```

`mode=qa` comes from the POM profile, while `region=lab` comes from the settings profile. Enabling a POM profile via `-P` does not deactivate an already active settings profile.

### 6.8. Run 3: Selecting Another Mode

```bash
mvn -s settings-demo.xml -P release-check clean package
java -cp target/classes com.example.profilelab.App
```

Java stdout:

```text
mode=release-check
region=lab
```

**Important release note:** under the same `groupId:artifactId:version`, you can produce different JARs/resources if built with different profiles. For reproducible artifacts, CI must control active profiles, plugin versions, and the environment; do not publish binaries with different contents under the same release coordinates without clear governance.

### 6.9. Checking Which Profiles Are Actually Effective

```bash
mvn -s settings-demo.xml -P qa help:active-profiles
mvn -s settings-demo.xml -P qa help:effective-pom
mvn -s settings-demo.xml help:effective-settings -DshowPasswords=false
```

- **`help:active-profiles`:** shows active profiles and their sources (POM/settings) for the build; in this example you should see `qa` and `lab-machine`.
- **`help:effective-pom`:** shows what properties, dependencies/plugins, and POM elements the project actually has after merging. Look for `demo.profile.mode` and `maven-resources-plugin`.
- **`help:effective-settings`:** shows merged global/user settings and environment configurations; it does not replace the effective POM.
- **`-DshowPasswords=false`:** avoids requesting passwords to be shown in settings output. Even so, logs can still expose hostnames, repository IDs, home paths, or infrastructure details.

If the Maven Help Plugin is not yet downloaded, these goals may require access to an appropriate repository. Another option is to invoke the plugin with full, pinned coordinates: `org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles`.

## 7. Choosing Profiles for Real-World Scenarios

### 7.1. Changing Tests or Build Plugins → POM Profile

Suppose a project runs integration tests only on CI. You can create a POM profile `integration-check` binding the Maven Failsafe Plugin to the lifecycle and run:

```bash
mvn -P integration-check clean verify
```

This **only works if the POM actually configures the plugin and tests**. `-P` does not automatically generate tests or spin up a database. Do not put `<build><plugins>` inside a settings profile trying to achieve the same effect: the settings schema does not permit it.

### 7.2. Corporate Network Repository → Settings Profile

A settings profile can hold an internal repository, for example this **illustrative non-runnable XML snippet** because the URL is intentionally `example.invalid`:

```xml
<profile>
    <id>company-network</id>
    <repositories>
        <repository>
            <id>company-releases</id>
            <url>https://repo.example.invalid/releases</url>
        </repository>
    </repositories>
</profile>
```

In practice, use the official URL and verify mirror/repository policies and credentials. `<servers>` holding login details is a **root element of settings**, not an element inside a profile. Do not put passwords into the POM or filtered resources inside a JAR.

### 7.3. OS/JDK-Dependent Configuration

A POM profile can activate based on JDK/OS to configure native build tools or an appropriate compiler. However, build portability can suffer: two developers with the same source code in different environments will see different profile effects. For products requiring a fixed JDK, combine Maven Toolchains/Enforcer with standardized CI images to keep control.

### 7.4. Multi-Module and Parent POMs

A parent POM can contain profiles shared across modules; however, remember that **effects are inherited, not profile definitions themselves**. If an aggregator changes `<modules>` per profile, reactor ordering and the dependency graph still matter. Use `-pl`/`-am` appropriately when selecting modules; do not treat enabling a profile as a fix for dependency cycles.

## 8. Common Errors and Diagnostic Workflow

| Symptom | Investigation Direction |
| --- | --- |
| `-P qa` does not change the value | Check profile ID, active-profiles, effective-pom, whether another profile overrides it, or whether resources were rebuilt |
| Settings profile has a repository but dependencies fail to download | Check activeProfiles, actual URL, mirror/mirrorOf, releases/snapshots, proxy, permissions |
| Putting `<dependencies>` in a settings profile causes an error | That configuration belongs in a POM profile; settings only supports properties/repositories/pluginRepositories |
| `activeByDefault` profile disappears when another profile is enabled | Expected behavior within the same POM; inspect active-profiles |
| `-Dflag=true` does not activate the profile | Needs a matching property activation or direct `-P` |
| Parent has a profile but child does not see the profile ID | Profile definitions are not inherited; check active effects in the effective parent POM |
| Two active profiles compete on a property | Check declaration order and model merge; do not rely on `-P` order as a general rule |
| Java still prints the mode from the previous build | Run `clean package` with the right profile, check `target/classes/app.properties` |
| CI and developer machine use the same POM with different results | Compare Maven version, user/global settings, profile activation, and environment |
| Maven 4 rejects a missing profile ID | Check the ID or Maven 4 optional syntax |
| `help:effective-settings` contains sensitive data | Do not share raw output; redact IDs/URLs/paths and never expose credentials |

Concise diagnostic workflow:

1. Run `mvn -version` (or Maven Wrapper) to check Maven/JDK versions.
2. Inspect the exact POM/settings in use, including `-s`/`-gs` arguments from terminal/IDE/CI.
3. Run `mvn help:active-profiles` with the **exact same options** that caused the unexpected behavior.
4. Inspect `help:effective-pom` to determine effective build values; inspect `help:effective-settings` for repositories/settings profiles.
5. Check outputs after `clean package`, test reports, and filtered resources.
6. If deep debugging is needed, use `-e` or `-X` selectively; sanitize credentials/logs before sharing.

`mvn -U` only forces re-checking snapshots/missing releases during resolution; it **does not automatically activate, fix, or prioritize a profile**. Do not use this flag to cure profile configuration issues.

## 9. Practice Exercises

**Exercise 1:** Run the three commands in Section 6, predicting `mode` and `region` before running `java`. Explain which file each value comes from.

**Exercise 2:** You need to add a testing plugin when CI runs. Where should the profile live? Answer: **POM profile**, because settings profiles do not support `<build><plugins>`.

**Exercise 3:** You need to specify an internal repository when working on the corporate network. Where should the profile live? Usually a **settings profile**, with URL/credentials per policy, because this is environment-specific information.

**Exercise 4:** A POM profile with `activeByDefault` is active, and then you enable the `qa` profile in the same POM. Why can the default profile turn off? Because activating another profile can disable `activeByDefault`.

**Exercise 5:** The parent has a `quality` profile, and the child points to that parent without defining a `quality` profile. Does the child automatically receive the profile to activate it independently? **No**; it can only inherit the effects of an already active parent profile.

**Exercise 6:** Machine A builds successfully while Machine B reports a missing artifact despite identical source code. Compare user/global settings, `help:active-profiles`, mirrors, repositories, Maven version, and permissions before changing dependency coordinates.

**Conclusion:** POM profiles describe **how to build the project**, while settings profiles supply **environment information for the Maven session**. Understanding where they are declared along with activation and precedence rules helps you build readable, reproducible builds and minimize discrepancies between developer machines and CI.

### Official Documentation

- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Maven Help Plugin — active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html)
- [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Maven Help Plugin — effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html)
- [Maven Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html)
