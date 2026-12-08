# Avoiding Untraceable Artifact Differences Caused by Machine-Dependent Maven Profiles

## 1. Problem: Same Source Code, Same Version, Two Different JARs

A team uses Maven to build a Java application. Developer A runs `mvn clean package` on a laptop and gets `profile-variant-demo-1.0.0.jar`. CI runs the exact same command on the exact same commit and produces a file with the same name, yet its SHA-256 checksum differs. In environment A, the application reports `mode=workstation`; on CI, it reports `mode=standard`. Because both artifacts carry the same Maven coordinates `groupId:artifactId:version`, operators cannot tell which build was actually deployed.

A common root cause is **environment-activated Maven profiles**. `pom.xml` can declare profiles that auto-enable based on environment variables, JDK version, OS, a file existing only on one machine, or configurations inside `settings.xml`. Whenever a profile alters properties, resource filtering, dependencies, or plugins, **the same build command on the same commit is not guaranteed to yield identical artifact contents**.

The goals of this lesson are:

1. Identify all activation types that can make a Maven profile machine-dependent.
2. Demonstrate a difference **inside the JAR contents themselves**, not merely in logs or filenames.
3. Use `help:active-profiles`, `help:effective-pom`, resource inspection, and checksums to trace the discrepancy.
4. Redesign the build so **one release version corresponds to one verifiable artifact content**; runtime environment configuration never silently modifies the released file.
5. Establish CI verification rules, artifact handoff practices, and troubleshooting steps when two machines build different outputs.

This lesson uses Maven **3.9.x**, JDK **17 or newer**, and JUnit Jupiter examples. The code intentionally demonstrates a flawed design first and then fixes it. **Never deploy the machine-dependent profile from the initial experiment into a real system.**

## 2. Distinguishing Profiles from Releases and Runtime Environments

A **profile** is a set of Maven configurations that can be activated to adjust the *effective POM* of a build invocation. A profile is not an automatic runtime application environment, nor is it a release identifier.

~~~text
Source commit + pom.xml + JDK/Maven + active profiles
                           |
                           v
                    Effective POM
                           |
                           v
                    Maven build
                           |
                           v
                artifact (.jar/.war)
                           |
                           v
                  deploy and run
                           |
                   runtime settings
                (env, secret, config)
~~~

Configuration can take effect at very different stages:

| Configuration Type | Examples | Should It Change Bytes of the Same Released Artifact? |
| --- | --- | --- |
| **Build-time** | `maven.compiler.release`, dependencies, plugins, resource filtering, source code generation | If changed, the output can be a **different** artifact; treat it as an identifiable build variant |
| **Runtime** | Service URLs, runtime feature flags, logging levels, secrets, run mode | Normally configure **outside** the artifact to reuse the exact same file across environments |
| **Build infrastructure** | Mirrors, proxies, caches in `settings.xml` | Should not alter artifact logic/content when targeting the same release; drifting repository/plugin versions can still cause differences |
| **Release identity** | Commit, version, classifier, hash, build provenance | Used to trace the exact artifact that was released |

A strong operational principle is **build once, promote the same artifact**: CI builds, tests, and stores **one artifact**, then promotes that exact verified file across environments. If a team genuinely needs two distinct build variants, assign **intentional separate identifiers** and clear publishing rules; never publish two different byte streams under identical GAV coordinates without a distinguishing mechanism.

## 3. Sources of Machine-Dependent Activation

Maven profiles can live in `pom.xml`, `~/.m2/settings.xml`, or Maven's global settings. POM profiles can modify the project's build section; settings profiles are narrower, mainly configuring repositories, pluginRepositories, and properties. Active **properties from settings** can still influence the POM and plugins.

### 3.1. Explicitly Enabled Profiles

~~~bash
mvn -Pci clean verify
mvn -Pfast,checks clean package
~~~

`-P` requests activation of existing profile IDs. While this makes the intent of a build **visible on the command line**, by itself it **does not guarantee two artifacts have identical bytes**: `-Pci` and `-Pfast` can produce different dependencies/configs. CI and release documentation must agree on which profiles are permitted.

### 3.2. Profiles Auto-Activated by Environment Variable or Property

Example:

~~~xml
<profile>
    <id>machine-workstation</id>
    <activation>
        <property>
            <name>env.BUILD_FLAVOR</name>
            <value>workstation</value>
        </property>
    </activation>
    <properties>
        <app.mode>workstation</app.mode>
    </properties>
</profile>
~~~

In Maven, the environment variable `BUILD_FLAVOR` can be referenced as property `env.BUILD_FLAVOR`. The profile above activates automatically **only when that variable has the matching value**. Even two terminals on the same machine can have different environments; for example, one terminal launched by an IDE or wrapper script might set this variable.

Environment variable names on Windows are normally normalized to uppercase when read by Maven. `-Dbuild.flavor=...` is a **CLI user property distinct** from `env.BUILD_FLAVOR`; do not confuse the two names and mistakenly conclude the profile is broken.

Another example reacts only when the user passes `-Drelease.mode=true`:

~~~xml
<activation>
    <property>
        <name>release.mode</name>
        <value>true</value>
    </property>
</activation>
~~~

Running `mvn -Drelease.mode=true package` satisfies that condition. Even when explicit on the CLI, record the value used in the build record.

### 3.3. Profiles Auto-Activated by JDK

~~~xml
<activation>
    <jdk>[17,21)</jdk>
</activation>
~~~

This specifies a **version range for the JDK running Maven**, not necessarily the Java level the project compiles to. A laptop using JDK 17 activates the profile; a CI runner using JDK 21 does not. Even with `<maven.compiler.release>17</maven.compiler.release>` in the POM, two different JVMs running Maven can result in **different active profiles**. Range `[17,21)` includes 17 and excludes 21 per Maven version-range syntax.

If JDK differences are solely for **compatibility checks**, enforce and pin the JDK in the pipeline (using Maven Toolchains or Enforcer appropriately) instead of letting a profile silently change application contents per machine.

### 3.4. Profiles Auto-Activated by Operating System

~~~xml
<activation>
    <os>
        <family>Windows</family>
    </os>
</activation>
~~~

Windows machines activate this profile, while Linux systems usually do not. OS conditions can make sense when builds need platform-specific native tools, but **they must never silently produce different application contents under the same GAV**. OS name/version/architecture reported by the JVM can vary across machines or runners; `mvn -version` is the basic check.

### 3.5. Profiles Auto-Activated by File Presence or Absence

~~~xml
<activation>
    <file>
        <exists>local-build.flag</exists>
    </file>
</activation>
~~~

If one developer has `local-build.flag` in the workspace and another does not, profiles activate differently without anyone typing `-P`. An untracked file missing from `.gitignore` or generated by an IDE on developer machines is a very hard-to-spot source of **non-reproducible builds**.

Never use workspace file existence conditions to alter release artifact configuration unless that file is defined and controlled within the same build source. If a file is strictly for local development convenience, restrict the profile's effects to tasks that do not touch release artifacts.

### 3.6. activeByDefault and Profiles in settings.xml

~~~xml
<activation>
    <activeByDefault>true</activeByDefault>
</activation>
~~~

When a POM profile uses `activeByDefault`, it activates automatically if no other profile **in the same POM** is activated by applicable mechanisms; enabling another profile can cause this default profile to turn off automatically. Thus "default" **does not mean "always on"**, especially once `-Pci` is added in CI.

Outside the POM, `~/.m2/settings.xml` can contain:

~~~xml
<activeProfiles>
    <activeProfile>developer-repos</activeProfile>
</activeProfiles>
~~~

This is a **snippet inside `<settings>`**, not a complete settings file; the profile ID must have a valid corresponding definition. A profile from settings can supply different properties or repositories on each machine. Never inspect only `pom.xml` in Git and assume everyone is running with identical settings.

### 3.7. Parent–Child Boundaries in Multi-Module Builds

Maven **does not inherit full profile definitions from parent to child** like ordinary POM configuration blocks; profiles are evaluated in the model builder, and then **the effects of active profiles** can be inherited. Two profiles with the same ID in two different POMs do not automatically share an activation context. When a reactor produces different modules across machines, inspect the effective POM of the **specific module** along with actually applied settings/parent configurations.

## 4. Why Do Profiles Cause "Same Version, Different Contents"?

Maven identifies a primary artifact by coordinates such as:

~~~text
vn.example:profile-variant-demo:jar:1.0.0
~~~

The GAV (groupId, artifactId, version) does not embed profile names or environment property lists. If two builds share the same GAV while profiles alter any of the following, the artifacts can diverge:

- **Resource filtering**: `application.properties`, banners, manifests, or JSON files have placeholders replaced by profile properties.
- **Dependencies**: a profile adds/changes dependency versions, scopes, or repository resolution, altering the classpath and build outputs.
- **Plugin configuration**: alters compiler args, Java release, code generation, shading, minification, resource excludes, or manifests.
- **Generated data**: current timestamps, usernames, absolute paths, unpinned Git branches, untracked config files, or environment variables.
- **Platform differences**: JDK/compiler, encodings, line endings, locale, timezone, file ordering, or plugin packaging behavior.

Some changes only affect tests/reports; others change **the actual contents of the JAR**. Never assume from an active profile alone whether files differ: **verify the actual artifact**.

To demonstrate the root cause deterministically, the next section builds a JAR containing a property-filtered resource. When the profile activates, the resource file reliably carries a different value, and the program reading from the JAR prints a different output.

## 5. Hands-On Project Intentionally Producing Different Artifacts

### 5.1. Directory Structure

Create the project `profile-variant-demo`:

~~~text
profile-variant-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/vn/example/profiles/Edition.java
    │   └── resources/edition.properties
    └── test/
        └── java/vn/example/profiles/EditionTest.java
~~~

The project uses Maven 3.9.x, JDK 17, Resources Plugin 3.3.1, Compiler Plugin 3.14.1, Surefire Plugin 3.5.4, JAR Plugin 3.4.2, and JUnit Jupiter 5.11.4. On the first run, Maven may need to download dependencies/plugins from repositories. All commands below run from the directory containing `pom.xml`.

### 5.2. Complete POM: `profile-variant-demo/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>profile-variant-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
        <app.mode>standard</app.mode>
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
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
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
            <id>machine-workstation</id>
            <activation>
                <property>
                    <name>env.BUILD_FLAVOR</name>
                    <value>workstation</value>
                </property>
            </activation>
            <properties>
                <app.mode>workstation</app.mode>
            </properties>
        </profile>
    </profiles>
</project>
~~~

Exact explanation of the factors causing divergence:

- `app.mode=standard` in the main POM is the baseline value.
- When environment variable `BUILD_FLAVOR` equals `workstation`, profile `machine-workstation` turns on and effective `app.mode` becomes `workstation`.
- `resources` enables filtering for `src/main/resources`. Placeholder `@app.mode@` in the properties file is substituted with the effective property value.
- `project.build.outputTimestamp` attempts to stabilize **archive entry timestamps**; it does **not** prevent a profile from changing a file's contents. This is deliberately included to demonstrate: even with a fixed timestamp, different JARs can still be produced.
- Plugin/dependency versions are explicitly pinned so differences observed in the lesson are not caused by drifting plugin versions.

**Warning:** This POM is an *anti-pattern* example meant to be recognized and fixed, not a release configuration to copy as-is.

### 5.3. Resource Filtered at Build Time

File `src/main/resources/edition.properties`:

~~~properties
mode=@app.mode@
~~~

The Maven Resources Plugin substitutes `@app.mode@` when resource filtering is enabled. In a normal build, `target/classes/edition.properties` is expected to contain:

~~~properties
mode=standard
~~~

In a build with the workstation profile active, it becomes:

~~~properties
mode=workstation
~~~

**The source file** `src/main/resources/edition.properties` still holds `@app.mode@`. Substitution happens in the build output file. Because the JAR Plugin packages contents from `target/classes`, the filtered value goes **into the JAR**.

Enable filtering selectively only on appropriate text resources; never filter binary files indiscriminately. The illustrative values here contain only ASCII to avoid encoding quirks with Java's `Properties.load(InputStream)`.

### 5.4. Java Code Reading the Resource from the Classpath

File `src/main/java/vn/example/profiles/Edition.java`:

~~~java
package vn.example.profiles;

import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;
import java.util.Properties;

public final class Edition {
    private Edition() {
    }

    public static String mode() {
        Properties props = new Properties();
        try (InputStream input = Edition.class.getClassLoader()
                .getResourceAsStream("edition.properties")) {
            if (input == null) {
                throw new IllegalStateException("Missing edition.properties");
            }
            props.load(input);
        } catch (IOException cause) {
            throw new IllegalStateException("Cannot load edition.properties", cause);
        }
        return Objects.requireNonNull(props.getProperty("mode"),
                "Missing mode property");
    }

    public static void main(String[] args) {
        System.out.println("artifact-mode=" + mode());
    }
}
~~~

`Edition.mode()` reads the resource **packaged inside the classpath/JAR**. The program does not read the `BUILD_FLAVOR` environment variable directly. Therefore, if build time baked `workstation` into the resource, unsetting the environment variable **after building** will not turn that JAR back into `standard`.

### 5.5. Unit Test Passing in Both Modes

File `src/test/java/vn/example/profiles/EditionTest.java`:

~~~java
package vn.example.profiles;

import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.Set;
import org.junit.jupiter.api.Test;

class EditionTest {
    @Test
    void hasSupportedMode() {
        assertTrue(Set.of("standard", "workstation")
                .contains(Edition.mode()));
    }
}
~~~

This test verifies that the resource loaded and its value is one of two expected modes; it **does not guarantee the two artifacts are identical**. That is a key lesson: **BUILD SUCCESS + passing tests** does not equal **reproducible artifacts**.

You will use checksums and content inspection separately to verify reproducibility.

## 6. Experiment A: Building on a Machine Without the Workstation Profile

From the project directory, check first:

~~~bash
java -version
mvn -version
~~~

Make sure Maven is running on JDK 17+ matching the compiler config.

### 6.1. On Linux/macOS Using Bash

~~~bash
unset BUILD_FLAVOR
mvn help:active-profiles
mvn clean package
java -cp target/profile-variant-demo-1.0.0.jar vn.example.profiles.Edition
sha256sum target/profile-variant-demo-1.0.0.jar
~~~

The line printed by the **Java program** is:

~~~text
artifact-mode=standard
~~~

The SHA-256 line contains a 64-character hex string and the filename. **Do not invent a fake sample checksum**: the real value depends on the exact bytes of the JAR built on your machine.

### 6.2. On Windows PowerShell

~~~powershell
Remove-Item Env:BUILD_FLAVOR -ErrorAction SilentlyContinue
mvn help:active-profiles
mvn clean package
java -cp target\profile-variant-demo-1.0.0.jar vn.example.profiles.Edition
Get-FileHash -Algorithm SHA256 target\profile-variant-demo-1.0.0.jar
~~~

PowerShell returns `Hash` in hex. Record this hash as **H1** along with active profiles, JDK/Maven versions, and the source commit.

During this build, `resources:resources` copied and substituted the placeholder with `mode=standard`, the Compiler Plugin compiled classes, Surefire ran tests, and the JAR Plugin packaged that resource. The JAR carries coordinates:

~~~text
vn.example:profile-variant-demo:jar:1.0.0
~~~

## 7. Experiment B: Same Source Code, One Different Environment Variable

Do not edit `pom.xml`, do not bump `version`, and do not commit any new files. Change only the environment variable in the terminal.

### 7.1. Linux/macOS

~~~bash
export BUILD_FLAVOR=workstation
mvn help:active-profiles
mvn clean package
java -cp target/profile-variant-demo-1.0.0.jar vn.example.profiles.Edition
sha256sum target/profile-variant-demo-1.0.0.jar
unset BUILD_FLAVOR
~~~

### 7.2. Windows PowerShell

~~~powershell
$env:BUILD_FLAVOR = 'workstation'
mvn help:active-profiles
mvn clean package
java -cp target\profile-variant-demo-1.0.0.jar vn.example.profiles.Edition
Get-FileHash -Algorithm SHA256 target\profile-variant-demo-1.0.0.jar
Remove-Item Env:BUILD_FLAVOR
~~~

This time `help:active-profiles` should show `machine-workstation` activated, assuming no other config overrides behavior. Java program stdout:

~~~text
artifact-mode=workstation
~~~

Call the new checksum **H2**. For the sample project and successful builds:

- **H1 differs from H2**, because at least the `edition.properties` entry inside the JAR has different content.
- Both runs can report `BUILD SUCCESS` and pass `hasSupportedMode`.
- Both artifacts have the exact same filename `profile-variant-demo-1.0.0.jar` and identical `groupId/artifactId/version`.
- A fixed `project.build.outputTimestamp` only stabilizes archive timestamps; it **cannot make `mode=standard` and `mode=workstation` identical**.

This observation proves the design flaw: **a single release source can produce two different contents without any variant identifier in Maven coordinates**. When uploading to a repository whose policy forbids overwriting releases, you may also hit repository errors; never overwrite a release artifact to "update" a machine-specific variant.

### 7.3. How to Keep Both JARs for Comparison?

Each `mvn clean package` deletes `target` and creates a new JAR. To compare **both files side by side**, copy the H1 and H2 JARs to an experiment directory **outside `target`** after each build, using distinct names like `profile-variant-demo-standard.jar` and `profile-variant-demo-workstation.jar`. That is only for preserving samples to inspect; **manually renaming a file does not create a Maven classifier or new artifact coordinates**.

You can then run `jar tf` to inspect entries:

~~~bash
jar tf target/profile-variant-demo-1.0.0.jar
~~~

Look for `edition.properties` and `vn/example/profiles/Edition.class`. `jar tf` only **lists entry names**, so by itself it cannot prove `mode` differs. To verify contents, run `Edition.main` as above, inspect the `edition.properties` entry with a suitable JAR tool, or extract each sample into a separate folder to diff the text.

### 7.4. Restoring After the Experiment

Unset `BUILD_FLAVOR` in the current terminal and run:

~~~bash
mvn clean package
java -cp target/profile-variant-demo-1.0.0.jar vn.example.profiles.Edition
~~~

Output returns to `artifact-mode=standard`. However, if `BUILD_FLAVOR` is set **again** by an IDE, shell profile, or CI job in another terminal, it will reactivate the profile. That is why "temporarily unsetting the variable and rebuilding" is not a permanent fix.

## 8. Tracing: Inspecting Active Profiles and Effective POM

When two machines build differently, do not immediately wipe caches or guess edits to `pom.xml`. Compare **effective configuration** and **outputs**.

### 8.1. Checking Which Profiles Are Actually Enabled

~~~bash
mvn help:active-profiles
~~~

This goal reports which profiles are active in the command's project context. In multi-module projects, check the relevant module; profiles from parent, child, and settings can affect projects differently.

You can target a specific module in a reactor:

~~~bash
mvn -pl :app help:active-profiles
~~~

The command above **is only an example for a reactor project that actually has an `app` module**; the `profile-variant-demo` project in this lesson has a single module and cannot use the `:app` selector.

### 8.2. Checking the Final Property and Configuration Source

~~~bash
mvn help:evaluate -Dexpression=app.mode -q -DforceStdout
mvn help:effective-pom
mvn help:effective-pom -Dverbose
~~~

In the sample project, `help:evaluate` must output `standard` or `workstation` depending on the environment. `effective-pom` reveals profile effects, plugins, properties, and final dependencies. `-Dverbose` on the Help Plugin typically adds details about where configurations were declared.

**Limitation to remember:** the effective POM represents the Maven model, not the entire environment state or every byte in the JAR. It does not automatically capture all external files read outside the POM, JDK vendor, DNS mirrors, environment variables, or outputs of data-generating plugins.

### 8.3. Checking Settings and Maven/JDK Selection

~~~bash
mvn --version
mvn help:effective-settings
~~~

`settings.xml` can activate profiles or supply repositories, mirrors, and properties. In enterprise projects, global settings and user settings on two machines can differ even when `pom.xml` is identical.

**Be careful when sharing:** effective settings, effective POMs, and debug logs can expose internal repository hostnames, paths, or sensitive properties. The Help Plugin masks passwords in effective settings by default, yet you should still review content before attaching it to public tickets. Never enable password-display mode.

### 8.4. Reading the Right Outputs to Compare

| Evidence | Question Answered | Does It Prove Byte-Identical Artifacts? |
| --- | --- | --- |
| `git rev-parse HEAD` | Are both machines on the same commit? | Not yet |
| `mvn --version` | Which Maven/JDK runtime is used? | Not yet |
| `help:active-profiles` | Which profiles are active in the current project? | Not yet |
| `help:effective-pom` | What is the final project build config? | Not yet |
| `help:effective-settings` | Which user settings/repositories/profiles are effective? | Not yet |
| Contents of `target/classes/edition.properties` | What did resource filtering produce? | Proves only one JAR input |
| `jar tf` | Which entries are inside the JAR? | Not yet; identical entry names can still have different bytes |
| **SHA-256 of the JAR** | Do the bytes of the JAR files match? | Yes, with negligible collision risk; still verify trusted provenance |

If hashes differ, inspect the **archive structure and contents**, rather than comparing filenames or `BUILD SUCCESS` lines. If hashes match, you have strong evidence about the contents of **that file**, though it does not mean the entire deployment (secrets, runtime config, data, services) behaves identically.

## 9. Preferred Fix: Remove Machine Activation from Release Artifacts

In the example POM, we currently have:

~~~xml
<profiles>
    <profile>
        <id>machine-workstation</id>
        <activation>
            <property>
                <name>env.BUILD_FLAVOR</name>
                <value>workstation</value>
            </property>
        </activation>
        <properties>
            <app.mode>workstation</app.mode>
        </properties>
    </profile>
</profiles>
~~~

To eliminate the source of divergence, **delete the entire `machine-workstation` profile** from the release POM if the application does not truly require multiple binary variants. Keep the baseline `<app.mode>standard</app.mode>` property only if it represents **fixed artifact metadata**, not deployment environment.

After this change, two machines with or without `BUILD_FLAVOR=workstation` will no longer filter different editions due to that profile. You must still check other profile sources, plugins, JDKs, settings, and external inputs before concluding the build is fully reproducible.

**Do not use `-P=-machine-workstation` as a permanent fix** if the risky profile remains in the POM and some build system might forget the flag. Maven supports `-P=-machine-workstation` deactivation, which is helpful during investigation or temporary enforcement, but the durable fix is removing unwanted activation paths from the build model itself.

### 9.1. If a Profile Is Truly Needed, Activate Explicitly and Record It

Some profiles represent intentional build choices, such as a static analysis suite, documentation generation, or a product variant with distinct functionality. In such cases, prefer:

- Profiles with descriptive names defined in Git that **do not auto-enable merely from hostname, username, or local environment variables**.
- A **standardized build command** in CI, such as `mvn -B -ntp -Pci clean verify` if the POM genuinely defines a `ci` profile.
- A build record capturing commit, Maven/JDK versions, active profiles, plugin/dependency locks or versions, SHA-256, and artifact origin.
- If a profile changes artifact bytes, publish under **distinct variant coordinates/identity** (e.g., distinct artifactId/version or a classifier configured via plugin and artifact repository policy) instead of publishing two different contents under the same GAV.

Even **explicitly** activated profiles can produce different artifacts; explicitness aids governance and traceability, but does not by itself create reproducibility.

## 10. Separating Runtime Configuration from the Build Artifact

The standard way to deploy **the exact same JAR** across dev, staging, and production is having the application read configuration **at startup** rather than having Maven embed environment names into the JAR.

In the sample project, after **removing the machine-activated profile** as in Section 9, you can add a standalone Java 17 class reading a Java system property at runtime.

New file `src/main/java/vn/example/profiles/RuntimeMode.java`:

~~~java
package vn.example.profiles;

public final class RuntimeMode {
    private RuntimeMode() {
    }

    public static void main(String[] args) {
        String mode = System.getProperty("app.mode", "standard");
        System.out.println("runtime-mode=" + mode);
    }
}
~~~

This class **does not depend** on `edition.properties`. After adding it and building **once**:

~~~bash
mvn clean package
java -cp target/profile-variant-demo-1.0.0.jar vn.example.profiles.RuntimeMode
java -Dapp.mode=staging -cp target/profile-variant-demo-1.0.0.jar vn.example.profiles.RuntimeMode
java -Dapp.mode=production -cp target/profile-variant-demo-1.0.0.jar vn.example.profiles.RuntimeMode
~~~

Stdout of **the three Java invocations**, in order:

~~~text
runtime-mode=standard
runtime-mode=staging
runtime-mode=production
~~~

Between these three runs **there is no Maven build command**, so the exact JAR file on disk remains untouched. Computing the SHA-256 before and after all three runs will yield the identical JAR hash. The `staging` and `production` values affect only the running Java process. In real products, configuration can come from environment variables, external config files, command-line arguments, or secret managers depending on the framework, paired with schema validation, value checks, and secret protection.

Switching to `RuntimeMode` is only an **illustrative solution**. If a real application needs many endpoints/credentials, design a dedicated configuration layer and avoid putting sensitive info into Maven resource filtering or release manifests.

## 11. Reproducible Builds: Profiles Are Only One Factor

Even once profiles are stable, artifacts can still differ due to plugins, timestamps, JDKs, OSes, or other inputs. According to Maven's guide on reproducible builds, identical **sources, environment, and build instructions** are needed to produce byte-for-byte identical outputs.

### 11.1. Stabilizing Versions and Inputs

| Input | Measure |
| --- | --- |
| Maven | Pin version via Maven Wrapper and verify `./mvnw --version` |
| JDK | Specify supported JDK in CI, check `mvn --version`, and optionally use toolchains/enforcer |
| Compiler release | Use `maven.compiler.release` or `<release>17</release>` and a compatible plugin |
| Plugin versions | Pin relevant plugins in POM or `pluginManagement` |
| Dependency versions | Avoid version ranges/SNAPSHOTs for reproducible releases; govern dependencies by policy |
| OS/locale/encoding | Use standardized runners/images, UTF-8, and avoid platform-dependent inputs |
| Resource filtering | Never embed username, HOME, hostname, current time, or uncontrolled environment variables |
| ZIP entry timestamps | Use `project.build.outputTimestamp` with plugins supporting reproducible archives |
| Build invocation | Standardize permitted phases, profile lists, `-D` flags, and settings |
| Artifact output | Store checksums, coordinates, commit, and provenance in the artifact/CI system |

The sample POM includes:

~~~xml
<project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
~~~

This property is supported by the JAR Plugin to assign stable timestamps to archive entries. However, **it does not normalize resource contents filtered by a profile**, nor does it fix non-deterministically ordered JSON files or bytecode differences across JDKs. Therefore, claiming "`outputTimestamp` is enabled so it is definitely reproducible" is **false**.

The timestamp value should be selected/managed consistently by the release process; never update it unconditionally with `new Date()` on every build. If a release system derives timestamps from the Git commit, ensure all environments use the same commit's timestamp.

### 11.2. Do Not Confuse Build Reproducibility with Runtime Reproducibility

**Reproducible artifact**: given identical specified build inputs, producing byte-for-byte identical artifact files.

**Identical runtime behavior**: an application running across environments with the same inputs/configs/services yields equivalent results. These two concepts are related but **not synonymous**. Using the exact same JAR pointed at a different database yields different results, which is not evidence of a non-reproducible JAR build.

The typical goal is: **same binary, different external runtime configuration**, with transparent artifact identity.

## 12. Establishing a CI Pipeline That Does Not Release the Wrong Variant

A reliable pipeline should follow this sequence:

1. Check out a specific commit with a chosen runner/JDK/Maven Wrapper.
2. Verify the build command and **effective profile list**.
3. Run build + tests with managed plugin/dependency versions.
4. Store the artifact in a repository under versioning/immutability policies, alongside **checksums and provenance metadata**.
5. Deploy that exact stored artifact to staging and then production; **never rebuild** the same GAV on each target host.

Example simple commands on a Linux runner, assuming the project has added the Maven Wrapper and **the POM no longer contains the diverging `machine-workstation` profile**:

~~~bash
java -version
./mvnw --version
./mvnw -B -ntp help:active-profiles
./mvnw -B -ntp clean verify
sha256sum target/profile-variant-demo-1.0.0.jar
~~~

`./mvnw` works **only if the project actually includes Maven Wrapper scripts**. The sample project in Section 5 has not created `mvnw`; if no Wrapper is present, use `mvn` from the standardized environment instead.

If an organization still requires an explicit build profile, CI can pass `-Pci` and verify that target exists. Store "active profiles + checksum + commit + tool versions" as build metadata. **Do not store secrets** from the environment in build metadata, nor publish raw effective settings or debug logs publicly.

### 12.1. Two-Build Verification

On the same commit and identical arguments, run one build and save the JAR; then run a second build in **another clean workspace/runner** and compare checksums. Comparing across two separate environments is far more valuable than two consecutive builds on the same machine, because issues tied to HOME, untracked files, or caches often stay hidden locally.

Maven also documents the `maven-artifact-plugin` with goal `artifact:compare` to compare builds; you must configure the tool properly and understand the reference artifact source. If hashes differ, compare JAR entries, manifests, resources, and class bytecode to trace back to the plugin generating that content; tools like diffoscope can help where supported.

**Never delete the entire `~/.m2/repository` to "make a clean build"**. `mvn clean` cleans project outputs, while dependency caches should be managed under CI policy. A cache change exposing floating dependency/plugin versions is also a signal to fix the source configuration.

## 13. Multi-Module and Parent POM Scenarios

A reactor project:

~~~text
shop/
├── pom.xml            # aggregator and parent
├── core/pom.xml
├── api/pom.xml
└── app/pom.xml
~~~

Suppose the parent has a profile activated by `env.BUILD_FLAVOR`. When a parent profile is activated, its **configuration effects** can be inherited by children via inheritance. However, the parent's profile definition **is not inherited as a monolithic profile**. Child modules may define their own profiles, receive different settings, or override properties.

Consequence: `core` and `api` might package identically on two machines, while `app` produces different resources/filtering or plugin outputs. Checking only `core`'s JAR checksum and declaring the entire reactor reproducible is an under-evidenced conclusion.

In a real reactor with those modules, from the root you can run:

~~~bash
mvn -pl :app -am help:active-profiles
mvn -pl :app help:effective-pom
mvn -pl :app -am clean verify
~~~

Then record the checksum and GAV for **every released artifact**, not just `app`. `-am` selects required upstream modules, and does **not** alter how profiles activate or record environment state. Check active profiles in each specific project as needed.

## 14. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Verify/Fix |
| --- | --- | --- |
| Two machines with same commit/GAV have different SHA-256 | Profiles, resources, JDK, plugins, timestamps, untracked files | Compare active profiles, effective POM, outputTimestamp, JAR entries, build metadata |
| Laptop builds `workstation` while CI builds `standard` | `env.BUILD_FLAVOR` exists only on the laptop | Inspect env vars, profile activation, and filtered resources |
| Opening in an IDE produces a different artifact than terminal | IDE sets custom JDK, JVM options, env, or Maven settings | Compare Maven/JDK runtimes, active profiles, and command line |
| `local-build.flag` exists on Machine A but not B | Profile has `<activation><file><exists>...` | Trace untracked files; remove sensitive activation from release builds |
| JDK 17 and JDK 21 yield different artifacts | `<jdk>` profile or different compiler/runtime/plugin | Standardize JDK; check `mvn --version` and toolchains |
| `activeByDefault` vanishes when `-Pci` is added | Another profile in the same POM was activated | Inspect actual active profiles; avoid relying on implicit defaults |
| User settings on Machine A change behavior | `settings.xml` activates a profile or supplies different properties | Check effective settings/active profiles without exposing secrets |
| Tests all pass yet JARs differ | Tests do not check reproducibility | Check checksums and JAR contents; separate the two test goals |
| Only ZIP timestamps differ | Plugin lacks reproducible archive support or timestamp not fixed | Check `project.build.outputTimestamp` and plugin version |
| Same JAR file behaves differently in dev/prod | Runtime config, env, data, or external services differ | Separate runtime differences from build artifact differences |
| A repo allows overwriting a GAV | Artifact repository policy is too permissive | Enforce immutable releases, distinct version/variant identity, and provenance |
| `jar tf` looks identical yet hashes differ | Entry names match while bytes/timestamps/metadata differ | Compare entry contents, manifests, timestamps, classes/resources |
| `mvn help:active-profiles` fails because plugin download fails | Repository/proxy cannot resolve Help Plugin | Check Maven settings/network; do not conclude no profiles exist |
| `-Pci` reports profile was not activated | Profile ID does not exist/is unavailable | Check profiles in POM/settings and Maven version |
| Build depends on an untracked `.env` file | Build plugin reads the file directly, or profile activates by file | Separate runtime config or manage inputs explicitly and safely |

Diagnose across three sources: **effective config**, **plugin execution logs**, and **output bytes**. No single command replaces all three layers of verification.

## 15. Safe Profile Design Rules for Release Artifacts

For a service releasing the same artifact across multiple environments, apply these principles:

- **Never use profiles based on `os`, `jdk`, `file`, `env`, or user settings to silently change code/config baked into release JARs.** Environmental conditions can fit specialized technical checks, provided they are transparently managed.
- Keep dependency and plugin versions in reviewable POM/parent files; avoid dynamic versions or machine-dependent artifact sources.
- Never use profiles to inject **secrets** into artifacts; use a secret manager or runtime configuration.
- If genuinely different product variants exist, define explicit build profiles, separate pipelines, and distinguishable **artifact coordinates/classifiers/versions**.
- Never use `activeByDefault` in a way that lets another profile unexpectedly disable mandatory configuration. Mandatory defaults belong in the main POM section with controlled overrides.
- Verify the hash of stored artifacts and never rebuild during deployment; attach commit and build metadata for traceability.
- Use tests to verify logic **and** independent checks for reproducibility; `BUILD SUCCESS` is not proof of equal hashes.

### Anti-Patterns and Preferred Alternatives

| Anti-Pattern | Consequence | Preferred Alternative |
| --- | --- | --- |
| `dev` profile auto-enables on Windows and embeds `server.url=dev` into JAR | Same version contains different URLs | External runtime config outside the JAR |
| `prod` profile enables only when CI sets `env.CI` | Builds on other machines yield different binaries | CI builds one identified artifact and deploys that artifact |
| Profile depends on `~/.myteam` file | Cannot be reproduced on a clean runner | Remove the condition or manage inputs inside source/build spec |
| Profile adds unpinned dependency versions | Transitive dependencies drift by day/machine | Pair version management with artifact policy |
| Using `-Pci` and `-Pdeveloper` to create two JARs under the same GAV | Hard to determine which artifact is canonical | Distinct variant identity or release only one JAR |
| Writing current wall-clock time into manifest timestamps | Every build has different bytes | Reproducible timestamp + supporting plugins |
| Checking only filenames/versions | Hides byte-level differences | SHA-256, provenance, and archive comparisons |

## 16. Hands-On Exercises and Completion Criteria

**Exercise A — Environment-variable activation.** Using `profile-variant-demo`, run twice from a clean state: without `BUILD_FLAVOR` and with `BUILD_FLAVOR=workstation`. Record active profiles, `Edition.main` stdout, and SHA-256. Explain why the same GAV produced two files with different contents.

**Exercise B — Proving `outputTimestamp` is not enough.** Keep `project.build.outputTimestamp` fixed in the POM. Re-run both modes and confirm the embedded resource values differ. Distinguish a stable timestamp from stable artifact contents.

**Exercise C — Comparing profile activations.** Build a two-machine comparison table: JDK 17/21, Windows/Linux, `local-build.flag` present/absent, user settings profile on/off. For each condition, predict which profiles activate in the corresponding XML examples. Verify with `help:active-profiles` where a matching environment is available.

**Exercise D — Fixing the root cause.** Remove the `machine-workstation` profile from the POM and rebuild in two terminals with different environment variables. Confirm both run `Edition.main` in `standard` mode. Check hashes while noting other sources of non-reproducibility may still exist.

**Exercise E — One JAR, multiple runtime modes.** Add `RuntimeMode.java`, build once, and run Java three times with and without `-Dapp.mode`. Confirm stdout changes while the JAR's SHA-256 stays unchanged because no rebuild happened.

**Exercise F — Release rules.** Draft a CI checklist covering commit SHA, Maven/JDK versions, active profiles, POM/plugin/dependency versions, JAR SHA-256, and immutable artifact repository location. Explain why deploying via **promotion** is safer than recompiling on production.

**Exercise G — Simulated incident investigation.** A team reports "same commit, same `mvn package`, yet CI produces different contents than a laptop". Outline the inspection order covering: profile activation, effective POM/settings, JDK environment, resource filtering, ZIP entries, plugin versions, and external inputs. Propose the **minimal, evidence-based change** rather than deleting all profiles.

### Self-Assessment

You have completed this lesson when you can clearly answer:

1. Which profiles are active and **why** did they activate on this machine?
2. Does that configuration change the **build output** or only runtime execution?
3. Can identical source/GAV with different SHA-256 hashes be treated as the same release artifact? **No, those are two different byte streams**.
4. Which change prevents local environment variables from dictating JAR contents?
5. How do you promote a single binary across multiple environments while varying URLs/runtime configs?
6. What minimum metadata lets you trace back the exact file that was released?

The most important lesson is: **profiles are part of the build inputs. If those inputs depend on the machine without being declared and recorded, filenames and versions are not enough to trace the product.** Favor stable builds, intentional profile governance, runtime configuration separated from binaries, and checksums paired with provenance for verification.

## 17. Official Maven Documentation

- [Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html): profile types, activation by JDK/OS/property/file, `activeByDefault`, `-P`, profile inheritance, and warnings about build differences.
- [Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html): building reproducible artifacts, timestamps, diff checks, and limitations of local-only testing.
- [Maven POM Reference](https://maven.apache.org/pom.html): properties, build/resources, profiles, and model mechanics.
- [Maven Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html): how `@...@` is substituted with properties during filtering.
- [Maven JAR Plugin — jar goal](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html): `outputTimestamp` parameter and packaging input sources.
- [Maven Help Plugin](https://maven.apache.org/plugins/maven-help-plugin/): goals `active-profiles`, `effective-pom`, and `evaluate` for traceability.
