# Diagnosing Failures Caused by Settings, Profiles, JDK, or Repository Metadata

> **Comprehensive Practice — Build Tool Maven.** A Java project may succeed on machine A while failing on CI even though source code is unchanged. Four commonly confused root-cause groups are **`settings.xml`/mirrors and repository access**, **different active profiles**, **mismatched JDK running Maven vs. compiling**, and **repository metadata/cache causing Maven to resolve a different artifact or fail to find it**. This lesson teaches how to isolate the four groups with evidence, reproduce them in a sandbox, fix the right configuration layer, and verify with a complete Java 17 build.

## 1. Diagnostic Flowchart: Which Layer to Check First?

~~~text
Maven build FAIL / local PASS - CI FAIL
                    |
                    v
  Record commit, cwd, Maven command, exit code
                    |
                    v
  mvn -version / JAVA_HOME / Java runtime?
                    |
         +----------+-------------+
         |                        |
         v                        v
    Unsuitable                Right JDK
    Java/toolchain                |
                                  v
                  Which settings is Maven using?
                  effective-settings, -s, mirrors
                                  |
                  +---------------+--------------+
                  |                              |
                  v                              v
            401/403/timeout               Settings look clean
            mirror/ACL/network                   |
                                                 v
                          Active profiles and effective POM?
                                                 |
                                  +--------------+-------------+
                                  |                            |
                                  v                            v
                            Wrong profile                Right profile
                            properties/plugin                  |
                                                               v
                                       Artifact/plugin resolution error?
                                                               |
                                                +-------------+-----------+
                                                |                         |
                                                v                         v
                                      Repository/cache/             Compiler/test/
                                      metadata/policy               application code
                                                |
                                                v
                                       Fix the root cause,
                                       targeted verify then full verify
~~~

This is a **suggested investigation order**, not an absolute rule. For example, an unsuitable JDK can trigger a JDK-activated profile; settings can pick a mirror lacking snapshot metadata. A failure can involve **multiple combined layers**, so always capture the exact command and active configuration.

### Reading Symptoms to Head in the Right Direction

| Symptom in log | First suspect | Evidence to gather |
| --- | --- | --- |
| `401 Unauthorized`, `403 Forbidden` | Settings server ID, credentials, repo permissions | Effective settings, repository/mirror ID, HTTP status |
| `Could not transfer artifact ...`, TLS/timeout | Mirror/proxy/network | Mirror URL, redacted `-X`, CI network |
| `No plugin found for prefix` | Plugin group metadata/`pluginGroups` | Fully-qualified plugin GAV and effective settings |
| Property changed, different test/resource | POM/settings profiles or `-D` override | `help:active-profiles`, `help:evaluate` |
| `invalid target release: 17` | Maven is running on a JDK not supporting Java 17 | `mvn -version`, `JAVA_HOME` |
| `UnsupportedClassVersionError` | Runtime JVM too old for classfile | Java classfile version, `java -version` |
| Enforcer `RequireJavaVersion` fails | JDK running Maven violates policy | Enforcer execution, Maven JDK |
| `Could not find artifact ...-SNAPSHOT` | GAV, snapshot policy, local cache/metadata, mirror | `maven-metadata.xml`, repo URL, and effective POM |
| `Failure to find ... was cached` | Resolver cached a prior not-found failure | `*.lastUpdated` in local repo and update policy |
| `Non-resolvable parent POM` | Parent GAV, `relativePath`, repositories/settings | Parent coordinates, mirror, cache |
| Local PASSES yet CI FAILS | Different source/mvn args/JDK/settings/profile/cache | Compare snapshots of both environments |
| `BUILD SUCCESS` yet wrong environment tested | Profile inactive or tests skipped | Active profiles, Surefire reports, effective POM |

**One log line is not enough:** "Could not resolve dependencies" does not distinguish a wrong version, wrong remote repository, broken proxy, undeployed snapshot, or stale metadata.

## 2. Four Configuration Layers Not to Conflate

| Layer | Where declared | Scope of impact | Command to diagnose |
| --- | --- | --- | --- |
| `settings.xml` | `~/.m2/settings.xml`, Maven global settings, or `-s` | Mirrors, servers, proxies, repositories in settings profiles, local repo | `help:effective-settings` |
| Maven profile | `pom.xml` or `settings.xml` | Properties, repositories, plugins/build logic (depending on profile source) | `help:active-profiles`, `help:effective-pom` |
| JDK | `JAVA_HOME`, PATH, Maven process, toolchains | Maven/plugin runtime, compiler, tests, bytecode | `mvn -version`, toolchains config |
| Repository metadata | Remote Maven repo and local resolver cache | Versions/snapshots, plugin prefix mapping, negative resolution cache | `maven-metadata.xml`, `-U`, repository URL/log |

**Note:** `settings.xml` must not hold project business code or build plugin executions. Profiles in `settings.xml` primarily declare properties, repositories, and pluginRepositories; a **POM profile** can configure full build/plugins. Do not expect both profile types to support identical XML elements.

## 3. Evidence Checklist Before Changing Anything

On the failing environment, record:

~~~bash
pwd
mvn -version
java -version
javac -version
mvn -B -ntp -e clean verify
~~~

If inside a Git checkout:

~~~bash
git rev-parse HEAD
git status --porcelain
~~~

On Windows PowerShell:

~~~powershell
Get-Location
mvn -version
java -version
javac -version
$env:JAVA_HOME
Get-Command java
Get-Command javac
~~~

**Do not rush to edit the POM.** If machine A runs Maven on JDK 17 while CI uses JDK 11, a compile target 17 failure is not a dependency bug. If CI passes `-Pci` while local runs `dev`, the two builds are not equivalent.

### Minimal Diagnostic Record

~~~text
Source SHA/tag: ...
Working directory: ...
Exact mvn command: ...
Maven version / Java runtime: ...
User and global settings paths: ...
Local repository path: ...
Active Maven profiles: ...
Effective property/repository: ...
Plugin:version:goal (execution) @ project: ...
First meaningful error / Caused by: ...
Remote repository or mirror ID: ...
Artifact coordinate: groupId:artifactId:version:type
Files/reports inspected: ...
Hypothesis / experiment / outcome: ...
Validation after fix: ...
~~~

Never paste user passwords/tokens, proxy secrets, unauthorized internal endpoints, or unredacted full debug logs into public tickets.

## 4. Java 17 Practice Project with `dev`/`ci` Profiles

We use a standalone project `triage-app` with two profiles: **`dev`** (`activeByDefault`) and **`ci`** (enabled via `-Pci`). The POM filters a `lab.properties` resource to `DEV` or `CI`. Java main reads the resource and prints the mode. A JUnit test checks that the resource matches the value Maven passes into Surefire. The `ci` profile also activates an Enforcer rule requiring **the JDK running Maven** to be major version 17.

### Structure

~~~text
maven-triage-lab/
├── triage-app/
│   ├── pom.xml
│   └── src/
│       ├── main/
│       │   ├── java/dev/lesson/triage/DiagnosticApp.java
│       │   └── resources/lab.properties
│       └── test/java/dev/lesson/triage/DiagnosticAppTest.java
├── catalog-lib/             # added in the SNAPSHOT metadata section
│   ├── pom.xml
│   └── src/main/java/dev/lesson/catalog/CatalogValue.java
├── remote-repo/             # created using Maven file:// demo
├── .m2-producer/            # scratch local Maven cache
├── .m2-snapshot-consumer/   # second scratch local Maven cache
└── settings-bad.xml         # optional file created to test mirror error
~~~

These local Maven caches and repository folders are created during practice; do not commit them to Git or modify machine-wide `~/.m2`.

### 4.1. File `triage-app/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>triage-app</artifactId>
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
                <configuration>
                    <encoding>${project.build.sourceEncoding}</encoding>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <lab.expectedMode>${lab.mode}</lab.expectedMode>
                    </systemPropertyVariables>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>dev.lesson.triage.DiagnosticApp</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>dev</id>
            <activation>
                <activeByDefault>true</activeByDefault>
            </activation>
            <properties>
                <lab.mode>DEV</lab.mode>
            </properties>
        </profile>

        <profile>
            <id>ci</id>
            <properties>
                <lab.mode>CI</lab.mode>
            </properties>
            <build>
                <plugins>
                    <plugin>
                        <groupId>org.apache.maven.plugins</groupId>
                        <artifactId>maven-enforcer-plugin</artifactId>
                        <version>3.5.0</version>
                        <executions>
                            <execution>
                                <id>require-maven-jdk17</id>
                                <phase>validate</phase>
                                <goals>
                                    <goal>enforce</goal>
                                </goals>
                                <configuration>
                                    <rules>
                                        <requireJavaVersion>
                                            <version>[17,18)</version>
                                        </requireJavaVersion>
                                    </rules>
                                </configuration>
                            </execution>
                        </executions>
                    </plugin>
                </plugins>
            </build>
        </profile>
    </profiles>
</project>
~~~

**Intentional POM design:**

- `activeByDefault=true` activates **`dev`** when no other profile in the same POM is active.
- `-Pci` activates **`ci`** and deactivates the `activeByDefault` `dev` profile in the same POM per activation rules.
- `lab.mode` is a Maven property affecting both Maven Resources Plugin filtering and Surefire system properties.
- `generate-resources`/`process-resources` produces `target/classes/lab.properties` with the active profile's value.
- Enforcer execution `require-maven-jdk17` sits inside the **`ci`** profile only and runs at `validate` when CI profile is active.
- Enforcer `requireJavaVersion [17,18)` checks the Java **runtime running Maven**, not just the Java bytecode target.
- Compiler `maven.compiler.release=17` configures the Java language/API target; a newer JDK (e.g., JDK 21) can still compile `--release 17`, so the Enforcer rule is a **separate** policy.
- Surefire `failIfNoTests=true` prevents green builds when Maven discovers zero tests.
- The JAR has `Main-Class`, runnable via `java -jar`.

**Do not use `-DskipTests` while practicing diagnostics**, because skipping tests hides mismatches between resource filtering and environment config.

### 4.2. File `triage-app/src/main/resources/lab.properties`

~~~properties
lab.mode=${lab.mode}
~~~

This is a resource template. With `<filtering>true</filtering>`, Maven writes the final value such as `lab.mode=DEV` or `lab.mode=CI` into `target/classes`. The source file in `src/main/resources` retains the Maven expression.

### 4.3. File `triage-app/src/main/java/dev/lesson/triage/DiagnosticApp.java`

~~~java
package dev.lesson.triage;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.Properties;

public final class DiagnosticApp {

    private DiagnosticApp() {
    }

    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }

    public static String mode() {
        Properties properties = new Properties();

        try (InputStream input =
                DiagnosticApp.class.getResourceAsStream("/lab.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                    "lab.properties missing from runtime classpath");
            }
            properties.load(input);
        } catch (IOException e) {
            throw new UncheckedIOException(
                "Cannot read lab.properties", e);
        }

        String value = properties.getProperty("lab.mode");
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "lab.mode was not populated by Maven resource filtering");
        }
        return value.trim();
    }

    public static void main(String[] args) {
        System.out.println("MODE=" + mode());
        System.out.println("SUM=" + add(2, 3));
    }
}
~~~

`Properties.load(InputStream)` uses Java `.properties` encoding rules; in this example **`DEV`/`CI` are ASCII**, so there is no ambiguity. If resources contain Vietnamese characters, choose an appropriate UTF-8 reader instead of the default `InputStream` overload.

### 4.4. File `triage-app/src/test/java/dev/lesson/triage/DiagnosticAppTest.java`

~~~java
package dev.lesson.triage;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class DiagnosticAppTest {

    @Test
    void sumsCorrectly() {
        assertEquals(5, DiagnosticApp.add(2, 3));
    }

    @Test
    void filteredResourceMatchesMavenProfileProperty() {
        String expected = System.getProperty("lab.expectedMode");
        assertNotNull(expected, "Surefire property missing");
        assertTrue(expected.equals("DEV") || expected.equals("CI"));
        assertEquals(expected, DiagnosticApp.mode());
    }
}
~~~

**Important:** both inputs to the profile test come from the same Maven property, so the test verifies **resource filtering is consistent with Surefire injection**; to prove which profile is actually `dev` or `ci`, you must also inspect **`active-profiles`**, stdout, and effective POM. This is an intentional limitation; do not exaggerate a JUnit test into a full-environment audit.

## 5. Running the Baseline in Sandbox and Recording Results

Bash/Linux/macOS, from inside `maven-triage-lab`:

~~~bash
LAB="$(pwd)"
REPO="$LAB/.m2-producer"

mvn -B -ntp "-Dmaven.repo.local=$REPO" \
  -f triage-app/pom.xml clean verify

java -jar triage-app/target/triage-app-1.0.0.jar
~~~

With a valid JDK 17, working Maven Central/mirror, and no interfering profile, **application stdout** is exact:

~~~text
MODE=DEV
SUM=5
~~~

**Maven output** also includes reports and `BUILD SUCCESS`; the block above shows only Java `main`'s stdout.

Run the `ci` profile:

~~~bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" \
  -f triage-app/pom.xml -Pci clean verify

java -jar triage-app/target/triage-app-1.0.0.jar
~~~

With Maven running on JDK 17, Enforcer passes. Exact stdout:

~~~text
MODE=CI
SUM=5
~~~

Both commands output a JAR at **the same path**, yet the resource is filtered differently by profile so **the JAR contents differ**; do not treat both builds as identical binaries merely because version and name match.

### Baseline on PowerShell

~~~powershell
$lab = (Get-Location).Path
$repo = Join-Path $lab ".m2-producer"
mvn -B -ntp "-Dmaven.repo.local=$repo" -f triage-app/pom.xml clean verify
java -jar triage-app/target/triage-app-1.0.0.jar
mvn -B -ntp "-Dmaven.repo.local=$repo" -f triage-app/pom.xml -Pci clean verify
java -jar triage-app/target/triage-app-1.0.0.jar
~~~

PowerShell keeps commands on single lines to avoid confusing Bash line-continuation characters.

## 6. PROFILE Failure Branch: Same POM, Changed Values

Suppose a personal laptop prints `MODE=DEV` while CI prints `MODE=CI`. That is not necessarily a Java bug; profiles alter **resources inside the JAR**.

### Checking Which Profile Is Active

~~~bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" -f triage-app/pom.xml \
  org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles

mvn -B -ntp "-Dmaven.repo.local=$REPO" -f triage-app/pom.xml \
  -Pci org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
~~~

Expect the first to list `dev` in the project, and the second to list `ci`.

### Checking the Effective Property Value

~~~bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" -f triage-app/pom.xml \
  org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate \
  -Dexpression=lab.mode -q -DforceStdout

mvn -B -ntp "-Dmaven.repo.local=$REPO" -f triage-app/pom.xml -Pci \
  org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate \
  -Dexpression=lab.mode -q -DforceStdout
~~~

Expected values respectively: **DEV** and **CI**. `-q -DforceStdout` prints the value directly; unrelated logs are suppressed.

### Inspecting Effective POM

~~~bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" -f triage-app/pom.xml -Pci \
  org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom \
  -Dverbose
~~~

Check properties, the Enforcer execution, and active profile effects. `-Dverbose` adds source-origin comments in the effective POM showing which parent/profile/POM contributed each setting.

### When the Profile Is Active Yet Output Still Surprises You

~~~bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" -f triage-app/pom.xml \
  -Pci -Dlab.mode=DEV clean verify
~~~

The `ci` profile **remains active** and Enforcer still binds, yet the CLI user property `-Dlab.mode=DEV` overrides the POM property of the same name. The resource ends up **DEV**, not CI. Therefore both **active profiles** and **effective values** must be checked.

### Common Profile Traps

- A POM's `activeByDefault` turns off when another profile in the same POM activates; it does not simply stack with every profile.
- POM profiles and `settings.xml` profiles differ in allowed XML sections.
- Profiles are resolved early; profile definitions themselves are not inherited verbatim, whereas **effects of active profiles** can be inherited.
- JDK, OS, properties, or file existence can auto-activate profiles.
- File differences between CI and local can trigger different file-activated profiles.
- If CI passes `-Pci` while local does not, you have not tested the same build plan.
- If Maven 4 is used instead of Maven 3, handling of non-existent profile IDs is stricter; check version and command.

**PROFILE branch takeaway:** never edit Java before proving **which profile is active, what the final property value is, and which resource/plugin was affected**.

## 7. JDK Failure Branch: Maven Runtime and Compiler Target Are Two Separate Things

When logs show:

~~~text
release version 17 not supported
~~~

or:

~~~text
invalid target release: 17
~~~

ask **which JDK is running Maven**. Check commands:

~~~bash
mvn -version
java -version
javac -version
echo "$JAVA_HOME"
command -v java
command -v javac
~~~

In PowerShell:

~~~powershell
mvn -version
java -version
javac -version
$env:JAVA_HOME
Get-Command java
Get-Command javac
~~~

**`mvn -version` is the critical clue**, because it prints the Java runtime Maven actually launched with. `java -version` and `javac -version` from the shell can point to different installations depending on `JAVA_HOME`/PATH.

### Three Concepts to Distinguish

| Concept | Example | Impact |
| --- | --- | --- |
| Java running Maven | `mvn -version` → Java 11/17/21 | Plugin runtime, Enforcer `RequireJavaVersion` |
| Java compiler/toolchain | JDK chosen by Maven Compiler Plugin | `javac` version and compilation capability |
| Java release target | `maven.compiler.release=17` | Java 17 language/API/classfiles |

JDK 21 can compile with `--release 17`, yet in our **`-Pci`** demo Enforcer requires Maven runtime Java 17, so CI **fails** at `validate` on JDK 21. That is the example's policy, not that Java 21 cannot compile Java 17.

With JDK 11, Compiler Plugin cannot use that compiler to target `--release 17` (absent another toolchain), so the build fails before tests.

### Using Enforcer for Clear Diagnostics

In the demo POM, the `ci` profile declares:

~~~xml
<execution>
    <id>require-maven-jdk17</id>
    <phase>validate</phase>
    <goals>
        <goal>enforce</goal>
    </goals>
    <configuration>
        <rules>
            <requireJavaVersion>
                <version>[17,18)</version>
            </requireJavaVersion>
        </rules>
    </configuration>
</execution>
~~~

This is a **fragment from the complete POM**, not a standalone plugin. If Maven's Java runtime is 21, the failure looks like:

~~~text
maven-enforcer-plugin:3.5.0:enforce
(require-maven-jdk17) @ triage-app
RequireJavaVersion failed
~~~

Do not delete the rule to mask the error. Verify the CI runner sets up Java 17 before the Maven step and re-run.

### When the Compiler JDK Differs from the JDK Running Maven

Maven Toolchains lets plugins target a specific JDK for compiling/testing separate from Maven's runtime JDK. Optional **fragment** inside `build/plugins`:

~~~xml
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
~~~

Developer/CI environments need `~/.m2/toolchains.xml` or a file passed via `-t`, e.g., **an example dependent on real host paths**:

~~~xml
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>17</version>
        </provides>
        <configuration>
            <jdkHome>/path/to/installed/jdk-17</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
~~~

**Do not enter a fake path and expect toolchains to work.** Use the real JDK 17 installation path. Toolchains affect only toolchain-aware plugins; if Enforcer still checks `RequireJavaVersion` on **Maven's runtime**, selecting JDK 17 via toolchain will not make Enforcer pass while Maven runs on Java 21.

## 8. SETTINGS Failure Branch: Inspecting the Effective Settings File

Maven settings normally reside at:

- User settings: `~/.m2/settings.xml`.
- Global settings: `MAVEN_HOME/conf/settings.xml` (varies by installation).
- An explicit file passed via `mvn -s path/to/settings.xml`.
- Default local repository: `~/.m2/repository`, unless changed by settings or `-Dmaven.repo.local`.

Settings holds `mirrors`, `servers`, `proxies`, `profiles`, `activeProfiles`, and `pluginGroups`. It is not the place for Java sources, `dependencyManagement`, or project plugin executions.

### Viewing Effective Settings Without Printing Passwords

~~~bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" -f triage-app/pom.xml \
  org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-settings
~~~

This goal merges global/user settings and displays the resulting XML. By default it **masks passwords**. Do not pass `-DshowPasswords=true` just for debugging, and still redact usernames, URLs, and internal server IDs before sharing.

### Mirrors: Only One Mirror Is Chosen

An example settings fragment:

~~~xml
<mirrors>
    <mirror>
        <id>company-mirror</id>
        <url>https://repo.example.invalid/maven-public</url>
        <mirrorOf>central</mirrorOf>
    </mirror>
</mirrors>
~~~

**This is a fictional example address.** It instructs Maven to route requests for repository ID `central` to mirror `company-mirror`. If the URL is wrong or the mirror fails to proxy needed artifacts, the build fails even though POM dependencies are valid.

- `mirrorOf=central` replaces Central.
- `mirrorOf=*` maps all repositories, including internal/file-based ones unless excluded.
- `external:*` selects repositories outside localhost/file repositories.
- `*,!repo-local` excludes a specific repository ID (with no extra whitespace).
- Maven does not merge multiple matching mirrors into a fallback chain; it picks the matching mapping by priority order, exact ID match before wildcard.
- Once a mirror ID is selected, credentials in settings typically need a `server id` matching **the mirror's ID**.

### Servers and Credentials

Illustrative fragment **containing no real tokens**:

~~~xml
<servers>
    <server>
        <id>company-mirror</id>
        <username>provided-by-secure-ci</username>
        <password>PLACEHOLDER_ONLY_NOT_A_SECRET</password>
    </server>
</servers>
~~~

**Never use plaintext placeholders like this in real deployments.** CI should inject credentials via a secret manager and securely generated settings; never commit passwords, tokens, or private keys to Git. When debugging HTTP 401/403, verify **server ID**, auth method, account repository permissions, and repository state; never assume every 403 means a bad password.

In Maven 3.10+ and Maven 4, credential origin-binding also depends on repository/mirror scheme/host/port; review settings documentation when migrating versions. That does not replace proper secret configuration.

### Proxies and Certificates

When a corporate proxy or TLS fails, determine which network Maven runs in, which system trust store/JDK is active, whether a proxy is active in settings, and the exact URL selected by mirrors. Never disable TLS validation or switch to unencrypted HTTP just to pass a build.

## 9. Safe Practice: An Intentionally Broken Mirror Settings File

**Use only in a learning sandbox.** Create a new file `settings-bad.xml` in `maven-triage-lab`:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <mirrors>
        <mirror>
            <id>broken-mirror</id>
            <mirrorOf>*</mirrorOf>
            <url>https://repo.example.invalid/not-a-real-repository</url>
        </mirror>
    </mirrors>
</settings>
~~~

The `example.invalid` domain is not a real Maven repository. To run a **negative test** with a local repo lacking cached plugins, run in a separate test workspace:

~~~bash
LAB="$(pwd)"
mvn -B -ntp -s "$LAB/settings-bad.xml" \
  "-Dmaven.repo.local=$LAB/.m2-broken" \
  -f triage-app/pom.xml clean verify
~~~

**Expectation:** Maven fails when downloading plugins/dependencies through the broken mirror. That is a **settings-caused** failure, not Java code. Do not expect one specific HTTP line since the exact error depends on DNS/network/cache. If Maven already has every artifact inside that specific cache, a command might skip hitting remote; to reproduce cleanly, use a brand-new local repo and controlled network.

**Recovery:** return to valid settings and an authorized local repo. Never delete or edit machine-wide `~/.m2/settings.xml` or corporate mirrors for an exercise.

### Diagnosing from Logs

Look for lines like:

~~~text
Using mirror broken-mirror for central
Could not transfer artifact ... from/to broken-mirror
Unknown host / timeout / handshake / authentication error
~~~

These are **symptom patterns**, not exact output from a real run. Maven `-X` shows which repository/mirror was picked, yet can expose sensitive data. Redact before attaching to a ticket.

**Key takeaway:** when `mirrorOf=*` in settings points to a bad endpoint, changing JUnit or Maven Compiler Plugin versions **will not fix the root cause**.

## 10. Dependency Repositories and Plugin Repositories Are Distinct

Maven resolves at least two artifact categories:

- **Project dependencies**: JAR/POMs in `<dependencies>`.
- **Build plugins**: Maven Compiler, Surefire, custom plugins in `build/plugins`.

POMs/settings can declare **repositories** for dependencies and **pluginRepositories** for plugins. A mirror can redirect either depending on configuration. Thus:

- `Could not resolve plugin org.apache.maven.plugins:maven-compiler-plugin` does not imply the JUnit dependency is wrong.
- `Could not find artifact dev.lesson:triage-catalog:jar:1.0.0-SNAPSHOT` does not imply the plugin repository is broken.
- Plugin prefix lookup (e.g., `mvn demo:goal`) also depends on `pluginGroups` and group-level plugin metadata.

When debugging, log exact **GAV**, repo ID, and HTTP error. Never write merely "Maven repo broken."

### Repository Ordering and Mirrors

Maven aggregates repositories from effective settings, effective POM, and dependency context; active profiles can add repositories. Then Maven applies mirror mapping **before downloading**. Inspect:

~~~bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" -f triage-app/pom.xml \
  org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-settings

mvn -B -ntp "-Dmaven.repo.local=$REPO" -f triage-app/pom.xml \
  org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom \
  -Dverbose
~~~

Do not guess repository order purely from a list in one POM; settings profiles and mirrors can change the final route.

## 11. What Is Repository Metadata and How Does It Differ from Artifact Files?

Maven repositories maintain `maven-metadata.xml` files to discover versions, snapshots, and plugin prefix mappings.

| Metadata level | Logical path | Purpose |
| --- | --- | --- |
| G-level, per `groupId` | `dev/lesson/maven-metadata.xml` | Plugin prefix → plugin `artifactId` |
| A-level, per `groupId/artifactId` | `dev/lesson/triage-catalog/maven-metadata.xml` | Version list, `latest`/`release`/`lastUpdated` |
| V-level, per SNAPSHOT `baseVersion` | `dev/lesson/triage-catalog/1.0.0-SNAPSHOT/maven-metadata.xml` | Maps base SNAPSHOT to timestamped snapshot files |

In a remote Maven snapshot repository, actual files can be named:

~~~text
triage-catalog-1.0.0-20261110.120001-1.jar
triage-catalog-1.0.0-20261110.120001-1.pom
~~~

The timestamp/build number above is **illustrative only**, not output from a real publish. The resolver reads V-level metadata to learn which timestamped version to fetch.

### Metadata vs. POM/JAR

- **JAR** holds compiled bytecode.
- **POM** holds coordinates and dependency model.
- **`maven-metadata.xml`** tells Maven which versions can be chosen or which snapshot file corresponds.
- **`*.lastUpdated`** in the local repo records fetch attempts / negative cache state.
- **`maven-metadata-[repoId].xml`** in the local repo tracks metadata per repository ID.
- **`_remote.repositories`** records artifact provenance in the local resolver, not metadata for users to edit manually to "fix" a GAV.

A properly named POM/JAR **existing on remote** still cannot be resolved if snapshot metadata is missing, repository policy blocks snapshots, or a mirror points elsewhere.

## 12. `file://` Lab: Creating a SNAPSHOT Repository Without a Real Server

To observe V-level metadata firsthand, create a standalone Maven project `catalog-lib` next to `triage-app`.

### 12.1. File `catalog-lib/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>triage-catalog</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

### 12.2. File `catalog-lib/src/main/java/dev/lesson/catalog/CatalogValue.java`

~~~java
package dev.lesson.catalog;

public final class CatalogValue {
    private CatalogValue() {
    }

    public static String label() {
        return "CATALOG_1";
    }

    public static void main(String[] args) {
        System.out.println(label());
    }
}
~~~

Once Java classes are compiled, run:

~~~bash
java -cp catalog-lib/target/classes dev.lesson.catalog.CatalogValue
~~~

Exact stdout:

~~~text
CATALOG_1
~~~

### 12.3. Building in the Sandbox

From `maven-triage-lab` root, Bash:

~~~bash
LAB="$(pwd)"
PRODUCER_CACHE="$LAB/.m2-producer"
REMOTE_REPO="$LAB/remote-repo"
mkdir -p "$REMOTE_REPO"

(
  cd catalog-lib

  mvn -B -ntp "-Dmaven.repo.local=$PRODUCER_CACHE" \
    clean package

  mvn -B -ntp "-Dmaven.repo.local=$PRODUCER_CACHE" \
    org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file \
    "-Dfile=$PWD/target/triage-catalog-1.0.0-SNAPSHOT.jar" \
    "-DpomFile=$PWD/pom.xml" \
    -DrepositoryId=lab-file \
    "-Durl=file://$REMOTE_REPO"
)
~~~

**Meaning:**

- `clean package` creates the snapshot JAR and POM inside the sandbox project.
- **`deploy:deploy-file`** transfers the existing JAR/POM into the Maven repository at the `file://` path, **not the Internet**.
- `repositoryId=lab-file` assigns the target local file repository ID; this demo needs no username/password.
- Maven Deploy Plugin updates the necessary metadata in `remote-repo`. For SNAPSHOTs, notice both the `baseVersion` path and the timestamped files/metadata.
- The target repo lives solely inside `maven-triage-lab/remote-repo` created by the learner. **Never use a real repository URL or a GAV/version used by another team.**

### 12.4. Inspecting Remote Metadata

~~~bash
find remote-repo/dev/lesson/triage-catalog \
  -name "maven-metadata.xml" -print

cat remote-repo/dev/lesson/triage-catalog/1.0.0-SNAPSHOT/maven-metadata.xml
~~~

You will see `snapshot`/`snapshotVersions` entries with a tool-generated timestamp and build number. Do not hardcode a fake timestamp to assert. Verify:

- Real timestamped JAR/POM files exist under `1.0.0-SNAPSHOT`.
- Metadata points to the version with real files.
- Artifact group/artifact/baseVersion match.
- The repository used by the Maven consumer is **this exact file URL**, not another mirror.

If metadata is absent or structured differently, check the deploy log to confirm the plugin ran, which repo was written, and what was packaged on the filesystem.

### 12.5. Resolving the SNAPSHOT from a Different Local Cache

Use a **fresh consumer cache**, not the producer cache that already holds the artifact:

~~~bash
CONSUMER_CACHE="$LAB/.m2-snapshot-consumer"

mvn -B -ntp "-Dmaven.repo.local=$CONSUMER_CACHE" \
  -f triage-app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.9.0:get \
  -Dartifact=dev.lesson:triage-catalog:1.0.0-SNAPSHOT \
  "-DremoteRepositories=lab-file::default::file://$REMOTE_REPO" \
  -Dtransitive=false
~~~

This uses Maven Dependency Plugin's **`get`** goal to resolve **one artifact** from the remote file repo. `-Dtransitive=false` keeps the exercise simple without pulling transitive dependencies. Maven plugins may still download from Central/mirror; `remoteRepositories` adds a lookup repo for the requested artifact without replacing plugin repositories.

**Expectation:** Maven locates the SNAPSHOT in the file repo and saves it into `.m2-snapshot-consumer`. Inspect:

~~~bash
find .m2-snapshot-consumer/dev/lesson/triage-catalog \
  -maxdepth 2 -type f -print
~~~

Local filenames/layout can differ from remote timestamped names depending on the resolver; **do not assume the local JAR necessarily keeps the remote timestamped filename**.

## 13. Testing Metadata/Negative-Cache Errors Without Corrupting Data

### Case 1: Requesting a Non-Existent Version

While the remote file repo only holds `1.0.0-SNAPSHOT`, run:

~~~bash
mvn -B -ntp "-Dmaven.repo.local=$CONSUMER_CACHE" \
  -f triage-app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.9.0:get \
  -Dartifact=dev.lesson:triage-catalog:1.0.1-SNAPSHOT \
  "-DremoteRepositories=lab-file::default::file://$REMOTE_REPO" \
  -Dtransitive=false
~~~

**Expected failure** because `1.0.1-SNAPSHOT` was never published. This is a **version/remote content** error, not a JDK or compiler plugin error.

### Case 2: Maven Reports Cached Failure

Once `get` fails, Maven may record negative-cache markers in the local repo and report something like:

~~~text
Failure to find ... was cached in the local repository,
resolution will not be reattempted until the update interval ...
~~~

The exact message depends on Maven/Resolver version and repository policy. `*.lastUpdated` files indicate failed attempts. Do not assume the cache is corrupt; it may be **accurately recording that the artifact did not exist on the previous attempt**.

### Case 3: Forcing Maven to Re-Check per Update Policy

~~~bash
mvn -B -ntp -U "-Dmaven.repo.local=$CONSUMER_CACHE" \
  -f triage-app/pom.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.9.0:get \
  -Dartifact=dev.lesson:triage-catalog:1.0.1-SNAPSHOT \
  "-DremoteRepositories=lab-file::default::file://$REMOTE_REPO" \
  -Dtransitive=false
~~~

`-U` instructs Maven to re-check missing releases and updated snapshots per CLI behavior; **it cannot conjure up an unpublished artifact**. While the repo lacks `1.0.1-SNAPSHOT`, the command must still fail.

To actually fix this case, publish **`1.0.1-SNAPSHOT`** (after bumping the version in `catalog-lib` POM, building, and publishing the artifact) or request `1.0.0-SNAPSHOT`; never delete metadata to "force" Maven to see a nonexistent version.

### Case 4: `-o` and `-nsu`

| Flag | Meaning | Diagnostic effect |
| --- | --- | --- |
| `-U` | Force re-check of missing releases/updated snapshots | Helpful right after remote artifact/metadata is published/fixed |
| `-nsu` | No snapshot updates per policy | Keeps cached snapshot, avoiding unwanted refresh |
| `-o` | Offline | Uses only artifacts/plugins already in local cache |
| `-Dmaven.repo.local=path` | Select local Maven repository | Isolates environment, avoids picking up stale artifacts |
| `-X` | Maven debug | Shows repo/mirror/cache trace; redact secrets |
| `-s path` | Use different user settings file | Compare settings with/without mirror |
| `-Pci` | Activate `ci` profile | Inspect CI-specific build plan/config |

Running `-o` against an empty local repo causes Maven to fail immediately at **plugin resolution**, before even reaching the SNAPSHOT artifact you wanted to debug. Never diagnose "broken snapshot metadata" from a generic offline failure.

### Case 5: Metadata and Artifact Mismatch

In a real repository, V-level metadata might point to a deleted timestamped JAR, a POM/JAR publish might be out of sync, or a mirror/cache might serve stale data. Steps:

1. Verify the **exact repository URL after mirror mapping**.
2. Read remote `maven-metadata.xml` at the right GAV/baseVersion.
3. Verify the timestamped JAR/POM files actually exist, not just the version listing.
4. Check repository snapshot/release policies and permissions.
5. Check local metadata cache/update interval, then try `-U` once remote is fixed.
6. Test with a fresh local repo to separate **stale cache** from **remote server**.
7. If it still fails, ask the repository maintainer to repair metadata/asset consistency; never hand-edit metadata on a production remote without administrative governance.

### Case 6: Different Repository IDs

Local metadata caches keyed by repository ID can cause the resolver to treat the same artifact differently when you switch mirrors or repository IDs. Do not compare URLs by eye alone; inspect `maven-metadata-[repoId].xml`, `_remote.repositories`, and effective settings to identify which repository supplied the artifact.

## 14. Experiment Sequence to Separate the Four Root Causes

A sequence minimizing false leads:

**A. Reproduce baseline**

~~~bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" \
  -f triage-app/pom.xml clean verify
~~~

Expect JDK 17 and `dev` profile to output `MODE=DEV`. Otherwise inspect settings/JDK first.

**B. Enable CI profile without changing JDK/settings**

~~~bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" \
  -f triage-app/pom.xml -Pci clean verify
~~~

On JDK 17, expect `MODE=CI`. On another JDK, Enforcer policy will block.

**C. Compare settings**

Inspect `effective-settings` with default settings, then pass `-s` with a controlled cache if using a custom file. Never copy secrets into logs.

**D. Compare Maven metadata**

With the private `file://` repo, read remote `maven-metadata.xml`, then run Dependency Plugin `get` with a fresh cache. Try a missing GAV to observe cached not-found; explain why `-U` cannot fix a nonexistent GAV.

**E. Confirm with full build**

After fixing settings/profile/JDK/repository, re-run **the exact intended CI invocation** and inspect Surefire reports; never declare fixed merely because `help:evaluate` prints the expected property.

## 15. Easily Confused Root-Cause Pairs

| Observation | Could be A | Could be B | How to distinguish |
| --- | --- | --- | --- |
| `Could not find artifact` | Wrong GAV | Mirror points to repo lacking artifact | Compare GAV and actual mirror/repo URL |
| `Cannot access central` | Proxy/TLS | Offline mode in settings | Effective settings, network, `-o`/`offline` |
| Java 17 compile fails | Maven runs on JDK 11 | Compiler/toolchain picks another JDK | `mvn -version`, compiler config |
| CI JDK 21 fails, local JDK 17 passes | Enforcer requires 17 | Java API incompatibility | Goal/execution and `Caused by` |
| Different JAR on same commit | `-Pci` filters different resource | Different JDK/plugin/dependency resolution | Effective POM, sha256, JDK |
| New snapshot does not appear | `-nsu`/update policy/cache | Remote metadata unchanged or stale mirror | Local/remote metadata and `-U` |
| Plugin goal not found | Plugin prefix metadata | Missing plugin GAV/version | Fully qualified goal and `help:describe` |
| `401` after mirror change | Mismatched credentials ID | Repo account lost permissions | Effective server/mirror IDs, policy |
| `dev` profile vanishes | Another profile in same POM activated | Settings/CLI property override | `active-profiles`, `help:evaluate` |
| Tests pass yet build fails | Enforcer policy | Artifact resolver fails after test phase | Read exact failing Maven goal/execution |
| Local passes, CI fails | Different CI settings/proxy | Clean CI repository cache | Same settings/JDK with fresh cache |

**Do not guess by intuition:** when the log says "Failed to execute goal," read `plugin:version:goal`, execution ID, project `artifactId`, and the deeper cause.

## 16. Saving Diagnostic Logs Without Losing the Exit Code

Bash:

~~~bash
set -o pipefail
mvn -B -ntp -Pci -e -f triage-app/pom.xml clean verify 2>&1 | tee build.log
~~~

`set -o pipefail` preserves Maven's failing exit code instead of letting `tee`'s status mask it. Then search:

~~~bash
grep -nE 'Failed to execute goal|Caused by:|Reactor Summary|Could not resolve|Could not transfer|RequireJavaVersion|Tests run:' build.log
~~~

**Finding a matching line is not the same as finding the root cause.** Scroll up to check the goal banner, execution ID, module, source line, and redacted repository URL.

When more detail is needed:

~~~bash
mvn -B -ntp -e -f triage-app/pom.xml clean verify
mvn -B -ntp -X -f triage-app/pom.xml clean verify
~~~

`-e` prints error stack traces; `-X` can expose file paths, usernames, internal registry endpoints, system properties, and environment variables. Use it for local debugging and never upload raw `-X` logs straight to tickets.

## 17. Diagnosing on CI: Keeping a Single Source of Truth

A CI job should log at minimum:

- Checked-out source commit/tag.
- Maven Wrapper/Maven version if present and `mvn -version` output.
- JDK configured before Maven; if using Maven toolchains, log compiler/test JDK.
- Exact Maven command, `-P`, `-D`, `-s`, working directory.
- Settings file supplied (pathname and redacted mirror/server IDs only).
- Local Maven cache path and caching strategy.
- Needed effective profiles/properties without dumping passwords.
- Artifact GAVs and repository IDs Maven actually resolved from.
- Surefire/Failsafe reports and build exit code.
- Relevant Maven metadata/HTTP status when SNAPSHOT errors occur.
- Targeted reproduction results and full `clean verify` after the fix.

### Sound CI Workflow

~~~text
checkout
  -> setup exact JDK version
  -> prepare settings via secret manager (no committed credentials)
  -> mvn -version
  -> print active profile names and safe properties
  -> mvn -B -ntp -Pci clean verify
  -> archive test reports, triage logs (redacted)
  -> release artifacts only after quality gates
~~~

If using Maven Toolchains, ensure `toolchains.xml` JDK paths exist on the runner. A valid POM does not install a JDK.

**Cache policy:** SNAPSHOT metadata and local negative-cache records can vary between CI runs; to isolate a root cause, run once with a **dedicated local repository** without wiping teammates' shared/global caches.

## 18. Common Wrong Fixes

| Wrong approach | Why it fails to solve root cause | Right approach |
| --- | --- | --- |
| Delete `~/.m2` whenever Maven fails | Loses info, slows builds, hides cache/policy issues | Use isolated repo, inspect metadata first |
| Pass `-U` for every error | Doesn't create missing artifacts or fix ACL/TLS/JDK | Use only to refresh metadata appropriately |
| Use `-o` to "avoid repo errors" | Missing cache triggers new errors | Fix remote source and prepare offline cache |
| Disable Enforcer rule | Hides JDK policy violation | Use runtime/toolchain matching policy |
| Lower `maven.compiler.release` to 8 | Breaks Java/API contract, hides Java 17 requirement | Set up the designed JDK/target |
| Put passwords in POM | Leaks secrets, wrong config layer | Settings/CI secret injection |
| Disable TLS validation | Increases MITM/supply-chain risk | Fix trust store/proxy/valid certs |
| Switch dependency to "latest" | Unreproducible build, harder to debug | Pin exact GAV and verify repo metadata |
| Add extra repositories to every POM | Can break security/lookup policies | Use repository manager / approved mirrors |
| Enable `-fn` or `skipTests` | Produces fake green CI | Keep quality gates and fix root cause |
| Read only source POM | Misses parent, settings, active profiles | Check effective POM/settings and properties |
| Check `java -version` without `mvn -version` | Maven may use a different JVM | Inspect JVM inside Maven process |
| Use producer local repo to test remote | Artifact already installed locally, skips remote fetch | Use a fresh consumer local cache |
| Hand-edit `maven-metadata.xml` in production | Easily corrupts repo consistency | Follow admin/republish and audit process |

## 19. Self-Verification Exercises

**Exercise 1 — Profile:** run `dev` then `ci`; record `active-profiles`, `lab.mode` from Help Plugin, and `java -jar` stdout. Explain why the same source yields different modes.

**Exercise 2 — Property override:** pass `-Pci` together with `-Dlab.mode=DEV`. Predict the filtered resource and test outcome before running. Explain how the profile stays active while the output mode is overridden.

**Exercise 3 — JDK policy:** in an environment with JDK 21, compare `mvn -version` with `java -version` and run `-Pci`. Identify that the Enforcer goal/execution fails due to runtime version, not JUnit logic.

**Exercise 4 — Settings:** in a sandbox, compare valid settings against `settings-bad.xml`. Record the actual mirror ID and explain why plugins/dependencies fail to download.

**Exercise 5 — Snapshot metadata:** deploy `triage-catalog:1.0.0-SNAPSHOT` to the file repo. Inspect V-level metadata and match the timestamped artifact file to metadata. Try resolving nonexistent `1.0.1-SNAPSHOT`; explain why `-U` cannot fix it.

**Exercise 6 — CI replay:** write a failure ticket capturing commit, JDK, profiles, settings/mirror IDs, GAV, exception, and post-fix results. Include no secrets in the report.

## 20. Review Questions

**Q1:** How does `mvn -version` differ from `java -version`?

**Answer:** `mvn -version` shows the JVM actually running Maven; shell `java -version` can point to a different JDK.

**Q2:** Why can `-Pci` make an `activeByDefault` `dev` profile disappear?

**Answer:** Activating another profile in the same POM disables `activeByDefault` profiles in that POM.

**Q3:** Why is running only `help:active-profiles` insufficient?

**Answer:** CLI `-D` properties or settings properties can override effective values; also check `help:evaluate` or effective POM.

**Q4:** Can Maven settings replace Central with a mirror?

**Answer:** Yes, via `mirrorOf` configuration. The final repository URL must be verified from effective settings and Maven logs.

**Q5:** Which ID must `server id` match once a mirror is selected?

**Answer:** The ID of the repository/mirror actually connected to; typically the mirror ID, not automatically `central`.

**Q6:** Does compiler `release 17` force Maven itself to run on Java 17?

**Answer:** No. Newer JDKs can compile target 17. Enforcer `RequireJavaVersion` is a separate policy on Maven's runtime JVM.

**Q7:** Why does a SNAPSHOT use version-level metadata?

**Answer:** To map `baseVersion` `1.0.0-SNAPSHOT` to the real timestamped snapshot files.

**Q8:** Does `-U` fix a nonexistent GAV version?

**Answer:** No. It makes Maven re-check per update policy, yet an unpublished artifact still cannot resolve.

**Q9:** What is `-o` used for?

**Answer:** Running offline using only artifacts/plugins already in the local cache, downloading nothing uncached.

**Q10:** Why use a separate local repo when testing a `file://` repository?

**Answer:** The producer already has the artifact locally; a fresh consumer cache proves Maven actually resolved from the remote test repo.

**Q11:** Are `maven-metadata.xml` and `*.lastUpdated` the same?

**Answer:** No. Metadata describes versions/snapshots/plugin prefixes; `*.lastUpdated` records fetch attempts or negative cache state in the resolver.

**Q12:** When local passes and CI fails, should you edit the POM first or gather evidence?

**Answer:** Gather exact invocation, JDK, settings, profiles, repo/cache, and error cause first; fix the right layer once backed by evidence.

## 21. Checklist Before Concluding an Issue Is Fixed

- [ ] Verified source SHA, cwd, and command match the CI target.
- [ ] Collected `mvn -version`/`JAVA_HOME` and compiler/toolchain JDK evidence.
- [ ] Identified which user/global settings or `-s` file is active.
- [ ] Identified effective mirrors, server IDs, proxies, and local repo path.
- [ ] Redacted all credentials and sensitive logs.
- [ ] Verified active profiles and effective property values.
- [ ] Distinguished POM profile, settings profile, and default activation.
- [ ] For JDK errors, separated Maven runtime, compiler toolchain, and release target.
- [ ] For repository errors, recorded exact GAV, plugin/dependency, repo ID, and HTTP code.
- [ ] For SNAPSHOTs, checked V-level metadata, timestamped files, and update policy.
- [ ] For cached failures, confirmed remote is fixed before running `-U`.
- [ ] Avoided deleting the global cache or hand-editing remote metadata.
- [ ] Executed targeted reproduction in sandbox and recorded output.
- [ ] Executed full `mvn -B -ntp -Pci clean verify` in the exact CI environment.
- [ ] Verified Surefire reports, exit status, profile mode, and artifact.
- [ ] Recorded root cause, remediation, and regression evidence in the ticket.
- [ ] Did not mask failures with `-fn`, `skipTests`, or dropping policies.

**Conclusion:** When Maven fails, do not assume the cause is a dependency or Java code. Use **`effective-settings`** to inspect mirror/credential routing, **`active-profiles`/`effective-pom`/`evaluate`** to inspect build configuration, **`mvn -version`/toolchains** to inspect the actual JDK, and **remote/local repository metadata** to see which version Maven resolves and from where. Only when all four layers are separated with evidence and **the full build is re-verified** can you reliably conclude the issue is fixed.

## Official Documentation

- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html)
- [Apache Maven — Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html)
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Maven Help Plugin — Plugin Details](https://maven.apache.org/plugins/maven-help-plugin/plugin-info.html)
- [Maven Help Plugin — effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html)
- [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
- [Maven Compiler Plugin — Setting Java Version](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-source-and-target.html)
- [Maven Enforcer Plugin — Require Java Version](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html)
- [Apache Maven — Repository Metadata](https://maven.apache.org/repositories/metadata.html)
- [Maven Dependency Plugin — dependency:get](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html)
- [Maven Deploy Plugin — deploy:deploy-file](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-file-mojo.html)
- [Apache Maven — CLI Options Reference](https://maven.apache.org/ref/3.9.11/maven-embedder/cli.html)

*These examples are designed for Java 17 and Maven 3.9.x; "expected" log snippets are not logs captured from a live run while authoring this lesson. File URLs, repository caches, `settings-bad.xml`, and the applications are all standalone learning environments. All steps in the examples are actions learners run inside a sandbox; no command requires modifying production configuration or artifact repositories.*
