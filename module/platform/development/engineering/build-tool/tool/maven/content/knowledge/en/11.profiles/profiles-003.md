# Explicit Activation with -P and Checking Active Profiles in Maven

## 1. What Problem Do Profiles Solve?

A Java project using Apache Maven may be built in multiple contexts: a personal machine, CI, a test environment, or a specialized audit run. These contexts may require different properties, dependencies, plugins, and packaging configurations. A **build profile** is a set of configurations applied by Maven when that profile is activated.

For example, a POM might define:
- `dev`: selects configuration values for development;
- `ci`: selects configuration when an automated pipeline builds;
- `audit`: adds a property or a specialized inspection plugin;
- `local-default`: a default profile when no other profile in the same POM is activated.

**A profile's contents are decided by the project.** The name `dev` does not automatically make Maven enable debug mode, start a server, or skip tests. You must read the POM to know which values the profile modifies.

This lesson has two direct goals: **explicit activation using `-P`** and **viewing active profiles using `help:active-profiles`**. Sample commands:

```bash
mvn -Pdev clean verify
mvn -Pdev help:active-profiles
```

The first command runs the build with the `dev` profile in that Maven session; the second queries the list of active profiles in **a new Maven session using the same `-Pdev` option**. Maven does not "remember" the profile selection from the previous command.

Do not confuse three concepts: `-Pdev` is a flag selecting a **profile**, `-Denv=dev` is an argument setting a **user property**, and `verify` is a Maven lifecycle **phase**. A user property can activate a profile if the POM declares a matching condition, but `-Denv=dev` is not implicitly equivalent to `-Pdev`.

## 2. Where Are Profiles Declared?

A profile has an ID and configuration sections. In a `pom.xml`, it lives under `<project><profiles>`:

```xml
<profiles>
    <profile>
        <id>dev</id>
        <properties>
            <app.mode>development</app.mode>
        </properties>
    </profile>
    <profile>
        <id>ci</id>
        <properties>
            <app.mode>continuous-integration</app.mode>
        </properties>
    </profile>
</profiles>
```

This is an **illustrative XML snippet**, not a complete POM: it lacks the root `<project>` element and Maven coordinates. The `dev` profile overrides the `app.mode` property with `development` when effective; `ci` provides a different value.

Three common places to configure profiles:

| Source | Location | Meaning |
| --- | --- | --- |
| Project POM | `pom.xml` | Project-bound profiles; can declare various build configurations |
| User settings | `${user.home}/.m2/settings.xml` | Profiles and activeProfiles for the account running Maven |
| Global settings | `${maven.home}/conf/settings.xml` | Configuration tied to the Maven installation |

Profiles in `settings.xml` support a more restricted set of elements than POM profiles, primarily `properties`, `repositories`, and `pluginRepositories`. POM profiles can additionally configure supported dependencies/plugins and build sections. Do not arbitrarily place all POM elements into settings profiles.

Additionally, Maven has **auto-activated profiles** based on JDK, OS, properties, files, or `activeByDefault`. Thus, passing `-Pdev` does not guarantee that only the `dev` profile is active.

## 3. Exact Syntax of -P

Maven accepts both the short flag `-P` and the long flag `--activate-profiles`:

```bash
mvn -Pdev verify
mvn -P dev verify
mvn --activate-profiles dev verify
```

All three commands request activation of profile ID `dev` (provided Maven can find that profile). Write the ID with exact casing, without inventing environment suffixes or extra spaces.

To enable **multiple profiles simultaneously**, use a comma-separated list of IDs:

```bash
mvn -Pdev,audit verify
mvn -P dev,audit verify
```

Do not write `-Pdev audit` to mean two profiles: `audit` may be interpreted as a separate phase or plugin goal. Nor should you write `-Pdev;ci`, since a semicolon is a shell operator in many environments.

| Scenario | Correct Command |
| --- | --- |
| Only load the POM to check the dev profile | `mvn -Pdev validate` |
| Compile with the ci profile | `mvn -Pci compile` |
| Run tests with dev | `mvn -Pdev test` |
| Automated verify with ci | `mvn -B -ntp -Pci clean verify` |
| Enable dev along with extra audit profile | `mvn -Pdev,audit clean verify` |
| List active profiles when specifying dev | `mvn -Pdev help:active-profiles` |
| Compare effective POM of ci | `mvn -Pci help:effective-pom` |

In Bash/macOS/Linux, if the repository has a Maven Wrapper, you can replace `mvn` with `./mvnw`:

```bash
./mvnw -Pdev,audit clean verify
./mvnw -Pdev,audit help:active-profiles
```

In Windows PowerShell:

```powershell
.\mvnw.cmd '-Pdev,audit' clean verify
.\mvnw.cmd '-Pdev,audit' help:active-profiles
```

The Wrapper examples assume `mvnw`/`mvnw.cmd` have been generated and committed to the project. The Wrapper only chooses how to launch Maven; it does not add profiles or alter profile IDs.

## 4. Seeing Exactly Which Profiles Are Active

The Maven Help Plugin provides the goal:

```bash
mvn help:active-profiles
```

This goal lists the profiles **currently active for the present build**. To verify `-Pdev`, you must pass the same flag to the inspection command:

```bash
mvn -Pdev help:active-profiles
mvn -Pci help:active-profiles
mvn -Pdev,audit help:active-profiles
```

An example of how the output looks:

```text
The following profiles are active:

 - dev (source: pom)
 - audit (source: pom)
```

This is only **illustrative output** for activating `dev,audit` from the POM; ordering, log lines, and exact formatting vary by Maven Help Plugin version and actual configuration.

The key details to read are the profile **ID** and **source**. If another profile like `company-repos (source: settings.xml)` appears, it may come from user/organization settings rather than the sample POM.

If the plugin prefix `help` cannot be resolved, invoke the goal with full, pinned coordinates:

```bash
mvn -Pdev org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
```

You can save the list to a file for comparison:

```bash
mvn -Pdev help:active-profiles -Doutput=active-profiles.txt
```

Here `-Doutput` is a parameter of **help:active-profiles**, not a global flag to redirect all Maven logs to a file. The file is created in the project's working directory (or specified path) and must be opened from the right location.

**Distinguishing four Help Plugin commands:**

| Goal | Question Answered |
| --- | --- |
| `help:active-profiles` | Which profiles are active **in the current Maven invocation**? |
| `help:all-profiles` | Which profiles exist in the project's configuration set, including inactive ones? |
| `help:effective-pom` | After applying inheritance/profiles, what is the final POM configuration? |
| `help:evaluate` | What is the value of a specific Maven property/expression? |

`help:all-profiles` is not proof that every declared profile is active. `help:active-profiles` tells you **which profiles are enabled**, but is not sufficient to prove that a plugin actually used their configuration.

## 5. Runnable Practice with Maven and Java 17

We will create a Maven project with four profiles: `local-default`, `dev`, `ci`, and `audit`. The project uses the Maven Resources Plugin to **filter** a property in `app.properties`, and Java reads the generated resource. This lets learners verify changes in the **actual output**, not just in the active-profiles list.

Exact structure:

```text
profile-activation-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/example/profile/App.java
        └── resources/
            └── app.properties
```

Requires JDK 17+ and Apache Maven able to resolve the needed plugins. The example POM pins versions of the relevant plugins so results depend less on default versions.

### 5.1. Complete pom.xml

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>profile-activation-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <app.mode>base</app.mode>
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
                <version>3.14.1</version>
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
            <id>local-default</id>
            <activation>
                <activeByDefault>true</activeByDefault>
            </activation>
            <properties>
                <profile.marker>default-only</profile.marker>
            </properties>
        </profile>
        <profile>
            <id>dev</id>
            <properties>
                <app.mode>development</app.mode>
            </properties>
        </profile>
        <profile>
            <id>ci</id>
            <properties>
                <app.mode>continuous-integration</app.mode>
            </properties>
        </profile>
        <profile>
            <id>audit</id>
            <properties>
                <audit.enabled>true</audit.enabled>
            </properties>
        </profile>
    </profiles>
</project>
```

Key points:
- `app.mode=base` is the baseline value in `<project><properties>`.
- `local-default` has `activeByDefault=true`; it adds `profile.marker=default-only` when no other profile in the same POM is activated.
- `dev` changes `app.mode` to `development`.
- `ci` changes `app.mode` to `continuous-integration`.
- `audit` only adds `audit.enabled=true`; the POM **does not configure any audit plugin yet**, so it does not automatically run a security scan.
- `<filtering>true</filtering>` instructs the Maven Resources Plugin to substitute properties when copying resources.
- The Compiler Plugin uses Java release 17; no dependencies outside the JDK are needed.

### 5.2. src/main/resources/app.properties

```properties
app.mode=${app.mode}
```

This is the **source file**. After Maven executes `process-resources`, `target/classes/app.properties` is created, and the `${app.mode}` expression is replaced with the value Maven computed from the POM and active profiles.

For example, building with `-Pdev` produces content equivalent to:

```properties
app.mode=development
```

A Maven profile does not automatically become a Java system property. This example **deliberately passes the value from the build to the application via resource filtering**. Do not confuse build configuration with runtime configuration without such a bridge.

### 5.3. src/main/java/com/example/profile/App.java

```java
package com.example.profile;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws IOException {
        Properties props = new Properties();
        try (InputStream in = App.class.getResourceAsStream("/app.properties")) {
            if (in == null) {
                throw new IOException("app.properties not found");
            }
            props.load(in);
        }
        System.out.println("Profile mode: " + props.getProperty("app.mode"));
    }
}
```

The `App.java` filename matches the public class name; the `com.example.profile` package matches the directory structure. This is a Java 17 example that **compiles and runs** when the POM and resource file are created properly. The property content in the example uses ASCII, making it compatible with `Properties.load(InputStream)`.

### 5.4. Building Without Passing -P

In the directory containing the POM:

```bash
mvn -B -ntp clean package
mvn help:active-profiles
java -cp target/classes com.example.profile.App
```

Under normal conditions without conflicting external profiles/settings, `local-default` is active and `app.mode` remains `base` from project properties. **Exact stdout of the final Java command:**

```text
Profile mode: base
```

Maven produces its own INFO lines; do not merge them with the Java program's stdout. The `target/classes` path is generated by the Maven build and is distinct from the source resource file.

### 5.5. Building with dev

```bash
mvn -B -ntp -Pdev clean package
mvn -Pdev help:active-profiles
java -cp target/classes com.example.profile.App
```

For this project:
- `dev` is active.
- `local-default` is disabled because another profile in the **same POM** was activated.
- Resource filtering creates `target/classes/app.properties` with `app.mode=development`.
- **Java stdout:**

```text
Profile mode: development
```

The `help:active-profiles` command must pass **`-Pdev` again**. If omitted, that is a new Maven invocation and `local-default` may become active again; Maven does not persist the `dev` selection from the previous build.

### 5.6. Building with ci

```bash
mvn -B -ntp -Pci clean package
mvn -Pci help:active-profiles
java -cp target/classes com.example.profile.App
```

**Java stdout:**

```text
Profile mode: continuous-integration
```

`clean package` deletes/rebuilds the `target` directory; after this command, `target/classes/app.properties` and the JAR generated for the CI run have **replaced** the dev run's outputs. To keep both artifacts for comparison, copy the artifact to another name or directory before rebuilding.

### 5.7. Enabling Both dev and audit Simultaneously

```bash
mvn -B -ntp -Pdev,audit clean package
mvn -Pdev,audit help:active-profiles
java -cp target/classes com.example.profile.App
```

The expected list includes `dev` and `audit` from the POM. `audit` does not override `app.mode`, so **Java stdout** remains:

```text
Profile mode: development
```

Having `audit` active does not mean any audit tool ran. A profile that only contains a new property will not run additional plugin goals unless the POM declares a mechanism using it.

## 6. Inspecting the Configuration Actually Applied

`help:active-profiles` proves which IDs are active; it **does not necessarily prove the final values of plugins/properties**. With the sample project, there are three ways to verify.

### 6.1. Viewing the Effective POM

```bash
mvn -Pdev help:effective-pom -Doutput=effective-dev.xml
mvn -Pci help:effective-pom -Doutput=effective-ci.xml
```

Open both files and search for `<app.mode>` inside `<properties>`. The matching results will be `development` and `continuous-integration` respectively. The effective POM is **the model combining inheritance, active profiles, and Maven configurations**, not a source file to edit.

If you need to trace configuration origins, use a Help Plugin version that supports verbose mode:

```bash
mvn -Pdev org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-dev-verbose.xml
```

XML comments in verbose mode can help identify which POM/module/parent a value came from. Do not edit the output to change the original POM.

### 6.2. Checking a Property with help:evaluate

```bash
mvn -q -Pdev help:evaluate -Dexpression=app.mode -DforceStdout
mvn -q -Pci help:evaluate -Dexpression=app.mode -DforceStdout
mvn -q -Pdev,audit help:evaluate -Dexpression=audit.enabled -DforceStdout
```

In the example, the values shown should be `development`, `continuous-integration`, and `true` respectively. `-q` reduces logging; `-DforceStdout` is a Help Plugin parameter to print the evaluated expression to stdout in quiet mode. If a plugin/repository error occurs, check the exit code and logs first instead of mistaking an error message for a property value.

### 6.3. Inspecting the Filtered File and Java Program

After `mvn -Pdev clean package`:

```bash
cat target/classes/app.properties
java -cp target/classes com.example.profile.App
```

Expected resource output:

```properties
app.mode=development
```

Java stdout will be `Profile mode: development`. This proves that the profile was not only **active** but also **applied to the resource processing step**. To verify other plugins, you must inspect the specific output/goals of those plugins rather than inferring from the Java example.

## 7. Explicit, Implicit, and activeByDefault

Maven supports several activation mechanisms:

| Activation Type | Example | Key Difference |
| --- | --- | --- |
| **Explicit CLI** | `mvn -Pdev verify` | ID is directly specified in the run |
| **Explicit Settings** | `<activeProfiles><activeProfile>id</activeProfile></activeProfiles>` | User/global configuration, active across related runs |
| **Property-based** | `<activation><property>...` | Activates when a system/CLI property satisfies the condition |
| **JDK-based** | `<activation><jdk>...` | Depends on the JDK running Maven |
| **OS-based** | `<activation><os>...` | Depends on OS/architecture |
| **File-based** | `<activation><file>...` | Depends on presence/absence of a file |
| **Active by default** | `<activeByDefault>true</activeByDefault>` | Enables when no other profile in the same POM activates |

Example **XML snippet inside `<profiles>`** for property-based activation:

```xml
<profile>
    <id>ci-auto</id>
    <activation>
        <property>
            <name>env</name>
            <value>ci</value>
        </property>
    </activation>
    <properties>
        <app.mode>continuous-integration</app.mode>
    </properties>
</profile>
```

If this snippet is added to the POM, `mvn -Denv=ci verify` can activate `ci-auto`. This is **implicit activation via property**, distinct from calling `mvn -Pci-auto verify` directly. Without that `<activation>`, `-Denv=ci` does not implicitly activate a profile named `ci`.

Example **`settings.xml` snippet**:

```xml
<activeProfiles>
    <activeProfile>company-repos</activeProfile>
</activeProfiles>
```

This snippet requests activation of ID `company-repos` via settings, though a profile with that ID still needs to be defined within Maven's resolved scope. It does not automatically create `repositories` or properties if the profile is undefined.

**Note on activeByDefault:** Profiles marked `activeByDefault` in a POM do not remain active by default when another profile in the same POM is activated via CLI or condition. In the example, enabling `dev` or `ci` causes `local-default` to become inactive. Do not interpret "default" as enabled at all times.

## 8. Disabling a Profile and Maven 4 Optional Profiles

Maven also supports profile deactivation using the `!` or `-` prefix. One way to avoid CLI parsing issues when a value starts with a minus sign:

```bash
mvn -P=-local-default help:active-profiles
```

This command requests disabling `local-default` for the run. In Bash/Zsh, using `!` requires quoting or escaping because the shell may treat it as history expansion:

```bash
mvn -P '!local-default' help:active-profiles
```

This is a **per-run** action and does not delete the profile from `pom.xml`. In real systems where a profile must be disabled constantly, review the activation design rather than forcing every CI job to carry a disable flag.

**Maven version difference:** Maven 4 validates more strictly when `-P` references an unresolvable profile. In Maven 4, you can mark a profile **optional** with the `?` prefix:

```bash
mvn '-Pdev,?optional-check' help:active-profiles
```

Do not assume optional syntax behaves identically in older Maven 3 versions. To avoid silently ignoring profile typos, it is best to declare explicit IDs, use a consistent Maven Wrapper/version, and verify active profiles.

## 9. Enabling Multiple Profiles: Conflicts and Merge Order

`-Pdev,ci` **does not mean Maven picks only one of the two**. Both `dev` and `ci` are requested for activation. In the sample POM, both set `app.mode` to different values, so the result must be verified via the effective POM or `help:evaluate`.

In particular, **do not assume the last profile in the CLI list always wins**. Maven processes active profiles according to model rules and declaration/merge order, and settings or parent POMs may also have an impact. Good design avoids pairs of profiles modifying the same property if they might be enabled together.

When encountering a suspicious command like `mvn -Pdev,ci package`:

1. Run `mvn -Pdev,ci help:active-profiles` to see if both IDs are active.
2. Run `mvn -q -Pdev,ci help:evaluate -Dexpression=app.mode -DforceStdout` to inspect the actual result.
3. Check the POM/settings and relevant plugin configurations to trace the override source.
4. Standardize scripts to select **one primary environment profile** (`dev` or `ci`), adding independent profiles like `audit` only as needed.

Adding a profile does not replace testing: **an active profile does not guarantee a successful build**, nor does it guarantee that any particular plugin goal executed.

## 10. Parent POMs, Settings, and Multi-Module Reactors

**Parent POM:** Maven does not simply copy a parent's profile definitions verbatim into child POMs and re-evaluate them by the same ID in every module. It evaluates profiles in the context that declares them; **the effects of active profiles** can be inherited under Maven rules. If parent and child share a profile name, do not assume they are automatically a single entity.

**Settings:** User/global `settings.xml` can activate additional profiles. `help:active-profiles` output may show `dev (source: pom)` alongside `company-repos (source: settings.xml)`. `-Pdev` does not mean only `dev` is active. Settings profiles and POM profiles follow precedence/merge rules; check the effective POM to know the final property value.

**Multi-module:** In a multi-module reactor, IDs/profiles declared in each project can differ. To diagnose a specific module, run from that module's directory or use `-f`:

```bash
mvn -f module-a/pom.xml -Pdev help:active-profiles
mvn -f module-a/pom.xml -Pdev help:effective-pom -Doutput=module-a-effective.xml
```

Both commands assume a `module-a` module exists and the relative path from the current directory is valid. Verify the `groupId:artifactId:version` coordinates in the effective POM to avoid misreading the parent/aggregator output. If the Maven Help Plugin is invoked as an aggregator goal, reactor scope can also affect which projects are reported.

## 11. CI/CD Integration and Reproducibility

A **simple** build step example (vendor-agnostic):

```bash
./mvnw -B -ntp -Pci help:active-profiles
./mvnw -B -ntp -Pci clean verify
```

Principles to follow:
- Pin Maven using the Wrapper and manage versions of key plugins.
- Use the **same profile list** for diagnostic commands and build commands.
- Record the actual Maven/JDK versions if CI and developer machines yield different results.
- Do not alter deployment/credential configurations just by enabling `-Pprod` without understanding what that profile does.
- Do not put tokens/passwords in `pom.xml` or Git-committed profiles. Use proper secrets/`settings.xml` mechanisms.
- When investigating, save the active profile list and effective POM in access-controlled artifacts/logs; outputs may expose internal repository URLs or configuration values.
- Do not confuse a `BUILD SUCCESS` line from `help:active-profiles` with a `clean verify` result: they are two different commands with different purposes.

### A Profile Can Change Plugins, Dependencies, and Repositories

A project profile is not limited to properties. It can activate dependencies, configure the compiler, enable plugin goals, or declare repositories as allowed by the Maven POM schema. Therefore, `-P` can have major effects on a build: execution time, artifacts, network access, and publishing targets. Inspect a profile before combining it with `deploy` or workflows with external side effects. The `audit` profile in the sample POM does **not** do any of those yet; it only sets a property.

## 12. Common Errors and How to Fix Them

| Symptom | Likely Cause to Check | How to Fix |
| --- | --- | --- |
| `help:active-profiles` lacks `dev` | Forgot `-Pdev` in the check command, wrong ID, or reading wrong POM | Pass `-Pdev`, check `help:all-profiles` and `pom.xml` path |
| `dev` profile is declared but inactive | Not activated and no matching implicit condition | Run `mvn -Pdev help:active-profiles` |
| `local-default` disappears when `dev` is enabled | Active-by-default is disabled when another profile in the same POM activates | This is Maven's behavior by design |
| After `-Pdev`, Java still prints `Profile mode: base` | Resources not re-filtered, stale output used, wrong classpath chosen | Run `mvn -Pdev clean package`; inspect `target/classes/app.properties` |
| `-Denv=dev` does not activate `dev` | POM does not define property activation for it | Use `-Pdev` or declare explicit activation |
| `-Pdev,ci` yields an unexpected value | Multiple profiles write to the same property | Use `help:evaluate`/`effective-pom` and avoid enabling conflicting profiles |
| Help Plugin reports profile not found | Nonexistent ID, version mismatch, or Maven 4 strict checks | Verify via `help:all-profiles`, fix ID; use optional only when appropriate |
| Another profile appears even when only `-Pdev` was passed | Auto activation or `activeProfiles` in settings | Check source in `help:active-profiles`, inspect settings/activation conditions |
| IDE and terminal builds differ | IDE uses different Maven/settings/JDK or passes different flags | Compare actual command, `mvn -version`, active profiles, and effective POM |
| Plugin configuration does not execute | Profile only sets a property or pluginManagement, lacking a bound goal/execution | Check plugin bindings, lifecycle, and build logs |
| `-Pdev` worked in the previous command but is missing in the new check command | `-P` is not persistent project state | Pass `-Pdev` again in the exact command you want to inspect |
| Build fails despite correct profile | Dependency/JDK/plugin/test/network error | Read the actual error and exit code; an active profile does not guarantee success |

## 13. Checklist and Self-Check Exercises

Before concluding a profile works properly, confirm:

- The profile name is declared in the actual project's `pom.xml` or settings.
- `-P` accompanies **the Maven command that needs the profile**; do not rely on a prior command.
- `help:active-profiles` displays the expected ID and source.
- `help:effective-pom` or `help:evaluate` confirms the **final value** of key properties.
- To see the actual effect, check plugin/resource outputs or run the built program.
- No two conflicting environment profiles are accidentally enabled together.
- `activeByDefault` and other auto-activated profiles are understood.
- The exact Maven version, JDK, POM/module, and settings are used in CI.

Review questions:

1. How does `-Pdev` differ from `-Denv=dev`?
2. Why can `mvn -Pdev package` followed by `mvn help:active-profiles` show a different profile list than the first command?
3. Which command proves that both `dev` and `audit` are active?
4. How does `help:all-profiles` differ from `help:active-profiles`?
5. Why is `local-default` disabled when `dev` is active in the sample POM?
6. Why should `-Pdev,ci` not be used if both profiles set `app.mode`?
7. How can you prove `target/classes/app.properties` received the profile's value?
8. If `help:active-profiles` output includes a profile from settings, can you conclude `-Pdev` was ignored?
9. Why should sensitive configuration stay in settings/CI rather than in profiles committed to Git?

**Conclusion:** `-P` explicitly activates profiles by **ID per Maven invocation**; multiple IDs are comma-separated. `help:active-profiles` confirms active profiles, while `help:effective-pom` and `help:evaluate` verify the applied configuration. Final build outcomes must still be verified via plugin outputs, exit codes, and relevant tests.

## Official Documentation

- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Apache Maven Help Plugin — help:active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html)
- [Apache Maven Help Plugin — help:all-profiles](https://maven.apache.org/plugins/maven-help-plugin/all-profiles-mojo.html)
- [Apache Maven Help Plugin — help:effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven Help Plugin — help:evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html)
- [Apache Maven Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html)
