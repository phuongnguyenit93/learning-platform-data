# Maven Profile: Activation by JDK, OS, Property, or File

## 1. Problem Statement and Goals

A Java project may be built on a Windows laptop, a Linux CI machine, JDK 17, or JDK 21; each environment may require adding a different build configuration. A **Maven build profile** lets you alter part of the build model based on declared conditions instead of maintaining multiple `pom.xml` files and editing them manually before each run.

Common scenarios:

- When Maven runs on JDK 17 or newer, enable a modern Java configuration.
- When running on Windows, select compatible tool configurations.
- When a user passes `-Ddemo.mode=dev`, enable development settings.
- When a marker file exists (or is missing), enable a corresponding task.
- When JDK, property, and file conditions are all met simultaneously, enable an experimental configuration.

After this lesson, you will know how to write all four `<activation>` types properly, understand when a profile is enabled, verify results with the Maven Help Plugin, handle negation and combined conditions, and avoid unintended build differences across machines.

**Most important takeaway:** profile activation is evaluated by Maven **during model building before running the lifecycle**. It is not an `if` statement re-evaluated after every goal. Enabling a profile also **does not mean** checks have passed or guarantee that the environment satisfies all requirements for a successful build.

## 2. Profile Location and Ways to Activate

A profile placed in `pom.xml` has the form:

~~~xml
<profiles>
    <profile>
        <id>dev-mode</id>
        <activation>
            <property>
                <name>demo.mode</name>
                <value>dev</value>
            </property>
        </activation>
        <properties>
            <example.mode>development</example.mode>
        </properties>
    </profile>
</profiles>
~~~

This is an **XML snippet inside the `<project>` tag**, not a standalone POM. When Maven receives the system/user property `demo.mode=dev`, the `dev-mode` profile activates automatically and the `example.mode` property is merged into the effective POM.

Profiles can be defined in:

| Definition Location | Characteristics | Notes |
| --- | --- | --- |
| Project's `pom.xml` | Contains build logic under version control | Best suited for changes shared across the team |
| `~/.m2/settings.xml` | Per-user configuration | Typically suited for properties and repositories; cannot alter all build plugin sections like a POM profile |
| `$MAVEN_HOME/conf/settings.xml` | Global configuration per Maven installation | May differ between developer machines and CI |

There are two groups of activation methods:

1. **Explicit activation**: specifying `-Pdev-mode` on the CLI or adding `<activeProfile>` in settings.
2. **Implicit activation**: Maven automatically checks `jdk`, `os`, `property`, and `file` conditions inside `<activation>`; additionally, `activeByDefault` follows special rules.

**Profiles are not inherited as monolithic blocks** from a parent POM to children. Maven processes activated profiles in the context of the POM that contains them, and then inherits the **applied effects** according to model rules. Two profiles with the same ID in parent and child do not automatically become the same profile. To debug, target the exact module.

## 3. How Maven Evaluates Activation

~~~text
mvn / ./mvnw
      |
      +--> JDK running Maven (java.version)
      +--> OS seen by the JVM (os.name, os.arch, os.version)
      +--> User/system properties (-D..., env.CI)
      +--> File system (file present/missing)
      +--> POM / parent / settings
      |
      v
Maven builds the project model
      |
      +--> evaluates <profile><activation>...</activation>
      +--> merges active profile effects
      |
      v
Effective POM
      |
      v
Executes lifecycle / plugin goals
~~~

All implicit conditions of **different types** within a single profile are combined using **AND** on modern Maven versions (since Maven 3.2.2). If you include `<jdk>`, `<property>`, and `<file>` together, **all three must be true** for the profile to auto-activate.

Do not place two `<property>` tags or two `<jdk>` tags at the same level inside a single `<activation>` to simulate OR; repeating the same type is not supported as a condition list. If you need "JDK matches **or** file exists", design separate profiles/effects appropriately instead of guessing Maven will use OR.

**There is also no mid-build re-activation:** a file generated during the `generate-sources` phase will not cause `<file><exists>` to be re-evaluated during the running Maven invocation. To activate based on a file, the file must be in the expected state **when Maven initializes the model**.

## 4. JDK-Based Activation: `<jdk>`

### 4.1. Prefix Matching

Example:

~~~xml
<profile>
    <id>jdk17-prefix</id>
    <activation>
        <jdk>17</jdk>
    </activation>
    <properties>
        <example.jdk17>on</example.jdk17>
    </properties>
</profile>
~~~

`<jdk>17</jdk>` matches the **version string prefix of the JDK** running Maven. JDK `17.0.12` matches; JDK `21.0.5` does not match. **It does not mean JDK >=17**.

### 4.2. Version Range

When you want JDK 17 or newer:

~~~xml
<profile>
    <id>jdk17-or-newer</id>
    <activation>
        <jdk>[17,)</jdk>
    </activation>
    <properties>
        <example.jdk>on</example.jdk>
    </properties>
</profile>
~~~

Example table:

| `<jdk>` Value | Interpretation |
| --- | --- |
| `17` | JDK version with prefix `17` |
| `[17,)` | JDK 17 or higher, inclusive of 17 |
| `[17,21)` | JDK from 17 up to before 21 |
| `[21,)` | JDK 21 or higher |
| `!17` | Negation of prefix `17` |

`[17,)` in the table represents a range starting at 17 with no upper bound; in XML, write it **without spaces inside the expression**. `[` or `]` denotes inclusive bounds, while `(` or `)` denotes exclusive bounds. When testing JDKs with complex qualifiers/patches, verify by running Maven on the actual JDK rather than guessing from a short label.

`<jdk>!17</jdk>` **does not mean older than JDK 17**; neither JDK 11 nor JDK 21 starts with `17`.

### 4.3. Which JDK Does Maven Use?

Maven profile activation relies on the **JVM launching Maven**, not the Compiler Plugin's target Java level, and it does not switch to a JDK selected by Maven Toolchains for compilation.

Verify with:

~~~bash
java -version
mvn -version
~~~

Or using the Maven Wrapper:

~~~bash
./mvnw -version
~~~

Windows PowerShell:

~~~powershell
.\mvnw.cmd -version
~~~

`mvn -version` typically displays the Java version and Java home running Maven. `JAVA_HOME` and `PATH` may differ; read the output of the **Maven command**. For instance, a module with `<maven.compiler.release>21</maven.compiler.release>` will not activate a `<jdk>[21,)</jdk>` profile when Maven is running on JDK 17. If the JDK version is a **mandatory** requirement, combine with the Maven Enforcer Plugin or Toolchains instead of merely toggling a profile.

## 5. OS-Based Activation: `<os>`

### 5.1. OS Family

Example enabling on Windows:

~~~xml
<profile>
    <id>windows</id>
    <activation>
        <os>
            <family>windows</family>
        </os>
    </activation>
    <properties>
        <example.os>on</example.os>
    </properties>
</profile>
~~~

UNIX-family example:

~~~xml
<profile>
    <id>unix-family</id>
    <activation>
        <os>
            <family>unix</family>
        </os>
    </activation>
    <properties>
        <example.unix>on</example.unix>
    </properties>
</profile>
~~~

Maven uses the OS values observed by the **JVM running Maven**. A Windows user running Maven **inside WSL, a Linux container, or remote Linux** may not satisfy `family=windows`.

### 5.2. Name, Family, Architecture, and Version

`<os>` has the following elements:

| Tag | Compared Against | Example |
| --- | --- | --- |
| `<name>` | `os.name` | `Windows 10`, `Linux` |
| `<family>` | OS group inferred by Maven | `windows`, `unix` |
| `<arch>` | `os.arch` | `amd64`, `aarch64` |
| `<version>` | `os.version` | `10.0` or OS/JVM value |

Windows/amd64 example:

~~~xml
<activation>
    <os>
        <family>windows</family>
        <arch>amd64</arch>
    </os>
</activation>
~~~

If multiple elements are declared inside `<os>`, **all declared elements must match**. Normal string matching is **case-insensitive**. You can use `!` to negate a value, e.g., `<family>!windows</family>`.

Do not assume `amd64` and `x86_64` are always equivalent: they are strings the JVM may report differently. Do not infer Java's `os.version` from the OS marketing name in a desktop UI.

### 5.3. Regex for OS Version

Starting with **Maven 3.9.7**, `<os><version>` supports a `regex:` prefix to match a Java regex against the lowercased `os.version` string. Illustrative example:

~~~xml
<activation>
    <os>
        <family>windows</family>
        <version>regex:`10[.].*</version>
    </os>
</activation>
~~~

This snippet only matches if the JVM reports a Windows OS with a version string starting with `10.`; **not all newer Windows versions are guaranteed to match**. `regex:` is supported on the **version** field; do not assume it applies to `family`, `arch`, or `name`. Avoid relying on this feature on older Maven versions.

### 5.4. Inspecting Actual OS Values

Run:

~~~bash
mvn -version
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
~~~

If you need to inspect Java's system properties, create `OsProbe.java`:

~~~java
public class OsProbe {
    public static void main(String[] args) {
        System.out.println("name=" + System.getProperty("os.name"));
        System.out.println("arch=" + System.getProperty("os.arch"));
        System.out.println("version=" + System.getProperty("os.version"));
    }
}
~~~

Run on JDK 17+:

~~~bash
javac OsProbe.java
java OsProbe
~~~

There is no fixed stdout for the probe because each machine has a different OS/JVM. Use `help:active-profiles` as proof that the profile is actually active.

## 6. Property-Based Activation: `<property>`

Property activation typically checks a **system property** or **CLI user property** (passed via `-D`), as well as environment variables exposed by Maven as `env.NAME`. Do not assume a property declared inside `<properties>` of the POM currently being built can reliably activate a profile on its own: activation runs very early during model building.

### 6.1. Checking Existence Only

~~~xml
<profile>
    <id>debug-present</id>
    <activation>
        <property>
            <name>debug</name>
        </property>
    </activation>
    <properties>
        <example.debug>on</example.debug>
    </properties>
</profile>
~~~

This profile auto-activates whenever the `debug` property is present, for example:

~~~bash
mvn help:active-profiles -Ddebug
mvn help:active-profiles -Ddebug=true
mvn help:active-profiles -Ddebug=false
~~~

In this **presence-only** example, all three commands define `debug`, even though their logical values differ.

### 6.2. Exact Value Matching

~~~xml
<profile>
    <id>dev-mode</id>
    <activation>
        <property>
            <name>demo.mode</name>
            <value>dev</value>
        </property>
    </activation>
    <properties>
        <example.mode>on</example.mode>
    </properties>
</profile>
~~~

When running `mvn help:active-profiles -Ddemo.mode=dev`, the profile activates automatically. If `-Ddemo.mode=prod` is passed or the property is omitted, the condition is not satisfied. **Value matching is case-sensitive**: `dev` differs from `DEV`.

### 6.3. Negating Name and Negating Value

Maven allows:

~~~xml
<!-- Active when the debug property is completely undefined -->
<activation>
    <property>
        <name>!debug</name>
    </property>
</activation>
~~~

Or:

~~~xml
<!-- Active when debug is absent OR not equal to true -->
<activation>
    <property>
        <name>debug</name>
        <value>!true</value>
    </property>
</activation>
~~~

The two approaches differ: `!debug` checks **the absence of the property name**; `value=!true` checks **not equal to true**, and can also match when the property is absent according to Maven rules. If you only want activation when a user turns on a flag, use `<name>debug</name><value>true</value>`; `-Ddebug` without a value is treated as `true` by Maven in that case.

### 6.4. Using Environment Variables

Maven exposes environment variables under the `env.` property namespace. Example activating only when `CI=true`:

~~~xml
<profile>
    <id>ci-environment</id>
    <activation>
        <property>
            <name>env.CI</name>
            <value>true</value>
        </property>
    </activation>
    <properties>
        <example.ci>on</example.ci>
    </properties>
</profile>
~~~

Linux/macOS:

~~~bash
CI=true mvn help:active-profiles
~~~

Windows PowerShell:

~~~powershell
$env:CI = 'true'
mvn help:active-profiles
~~~

On Windows, environment variable names are normalized to uppercase when read by Maven, so `env.CI` is generally safer than `env.ci`. Not every CI system sets `CI=true` automatically; check your actual environment. **Never expose secret variables** in `effective-pom`, public logs, or READMEs just to prove a profile works.

### 6.5. Special Case: packaging

Starting in Maven **3.9.0**, activation can check the POM's special `packaging` property, for example:

~~~xml
<activation>
    <property>
        <name>packaging</name>
        <value>war</value>
    </property>
</activation>
~~~

This is useful in a parent POM shared across WAR and JAR projects. It is not a mechanism to turn a project's `<packaging>` into WAR via `-Dpackaging=war`; its purpose is to inspect the existing packaging.

## 7. File-Based Activation: `<file>`

`<file>` has two common conditions:

| Configuration | Auto-activates when |
| --- | --- |
| `<exists>path</exists>` | The path exists when Maven evaluates activation |
| `<missing>path</missing>` | The path does not exist when Maven evaluates activation |

### 7.1. When a File Exists

~~~xml
<profile>
    <id>marker-present</id>
    <activation>
        <file>
            <exists>config/enable.marker</exists>
        </file>
    </activation>
    <properties>
        <example.file>on</example.file>
    </properties>
</profile>
~~~

The file `config/enable.marker` must exist **before invoking Maven** for the profile to auto-activate. Relative paths are resolved within the appropriate POM/project context; in multi-module builds, verify the exact module and actual path.

### 7.2. When a File Is Missing

~~~xml
<profile>
    <id>needs-generated-file</id>
    <activation>
        <file>
            <missing>config/generated.flag</missing>
        </file>
    </activation>
    <properties>
        <example.generate>on</example.generate>
    </properties>
</profile>
~~~

If `config/generated.flag` does not exist during model building, the profile can enable a plugin to create the file. **There is no re-evaluation loop** once the plugin finishes creating the file during that build. A subsequent Maven invocation may activate differently from the previous one, causing unstable behavior if it depends on prior outputs.

### 7.3. Variables Allowed in Paths

File activation supports certain variables such as the `user.home` system property, the `env.HOME` environment variable, and `project.basedir` in compatible Maven contexts/versions. Example:

~~~xml
<activation>
    <file>
        <exists>${user.home}/.config/demo/enabled.flag</exists>
    </file>
</activation>
~~~

Do not use `${project.build.directory}` or an arbitrary property declared in the POM's own `<properties>` as if it were guaranteed to be available during file activation. Maven documentation notes that `project.build.directory` **is not interpolated that way**; if inspecting an output directory, you can use a literal `target/...` path, provided you understand the risk of stale results from a previous build.

### 7.4. Why Can `mvn clean verify` Be Misleading?

Maven evaluates profile activation **before** the `clean` phase runs. Therefore, if `target/marker` already exists when the build starts, an `<exists>target/marker</exists>` profile can activate even though `clean` deletes the marker immediately afterward. Conversely, a marker created during `package` will not trigger profile activation mid-run. Do not rely on leftover generated files to decide critical dependencies or versions.

## 8. Complete POM Demonstrating All Four Activation Types

The sample project uses Java 17+ and Maven 3.9.x. Each profile modifies **a separate property** so that multiple simultaneously active profiles do not overwrite one another. Use the Maven Help Plugin to inspect results; no Spring Boot, database, or special plugins are required.

Structure:

~~~text
profile-activation-demo/
├── pom.xml
├── config/
│   └── enable.marker          (created only during testing)
└── src/main/java/dev/example/App.java
~~~

Create the complete `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>profile-activation-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <example.jdk>off</example.jdk>
        <example.os>off</example.os>
        <example.mode>off</example.mode>
        <example.file>off</example.file>
        <example.combined>off</example.combined>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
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
            <id>jdk-17-plus</id>
            <activation><jdk>[17,)</jdk></activation>
            <properties><example.jdk>on</example.jdk></properties>
        </profile>

        <profile>
            <id>windows</id>
            <activation>
                <os><family>windows</family></os>
            </activation>
            <properties><example.os>on</example.os></properties>
        </profile>

        <profile>
            <id>dev-mode</id>
            <activation>
                <property>
                    <name>demo.mode</name>
                    <value>dev</value>
                </property>
            </activation>
            <properties><example.mode>on</example.mode></properties>
        </profile>

        <profile>
            <id>marker-present</id>
            <activation>
                <file><exists>config/enable.marker</exists></file>
            </activation>
            <properties><example.file>on</example.file></properties>
        </profile>

        <profile>
            <id>jdk-dev-with-marker</id>
            <activation>
                <jdk>[17,)</jdk>
                <property>
                    <name>demo.mode</name>
                    <value>dev</value>
                </property>
                <file><exists>config/enable.marker</exists></file>
            </activation>
            <properties><example.combined>on</example.combined></properties>
        </profile>
    </profiles>
</project>
~~~

**Why is this configuration suitable for learning?**

- `jdk-17-plus` checks only the Maven runtime JDK.
- `windows` checks only the OS, so it can be active alongside the JDK profile.
- `dev-mode` is controlled by CLI `-Ddemo.mode=dev`.
- `marker-present` is controlled by an actual file.
- `jdk-dev-with-marker` is **JDK AND property AND file**.
- Each `example.*` property defaults to `off` and switches to `on` only when its corresponding profile is active.
- Maven Compiler and JAR plugins specify explicit versions to minimize differences across environments.

### 8.1. Runnable Java 17 Code

Create `src/main/java/dev/example/App.java`:

~~~java
package dev.example;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Maven profile activation demo");
    }
}
~~~

Run from the project directory:

~~~bash
mvn -B -ntp clean package
java -cp target/classes dev.example.App
~~~

**Exact stdout of the final `java` command:**

~~~text
Maven profile activation demo
~~~

The Java program prints a fixed string; `example.*` are **build-time** POM properties and do not automatically become runtime Java system properties. We will inspect the properties via the Help Plugin in the next section.

## 9. Experiments Testing Each Activation Type

The Maven Help Plugin provides three very useful goals:

- `help:active-profiles`: which profiles **are active**.
- `help:effective-pom`: the POM model after active profiles are merged.
- `help:evaluate`: the value of a property/expression in the build context.

Example invoking the plugin with explicit coordinates/version so it does not depend on how the resolver picks plugin versions:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
~~~

### 9.1. Testing JDK and OS

~~~bash
mvn -version
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn -q org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=example.jdk -DforceStdout
mvn -q org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=example.os -DforceStdout
~~~

If Maven runs on JDK 17+, `example.jdk` is expected to be `on`. On a matching Windows family, `example.os` is expected to be `on`; on Linux it is typically `off`. **There is no single fixed OS result across all machines.**

### 9.2. Testing Property Activation

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles -Ddemo.mode=dev
mvn -q org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Ddemo.mode=dev -Dexpression=example.mode -DforceStdout
~~~

Expected value of `example.mode`:

~~~text
on
~~~

Wait — let's make sure the code fence matches the original VI exactly (`~~~text` / `~~~` on lines 638-640). Let's fix that in our output right here before sending! Wait: I haven't sent the tool call yet, I'm still writing the `Content` string. Let's make sure lines 638-640 use `~~~text` and `~~~`. Good! Let's continue writing `profiles-004.md` cleanly.

Try again with `-Ddemo.mode=prod` or without `-Ddemo.mode`: `example.mode` is `off` unless another configuration overrides it. Compare `dev` with `DEV` to see that property matching is case-sensitive.

### 9.3. Testing File Marker

From the project root. Linux/macOS:

~~~bash
mkdir -p config
touch config/enable.marker
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force .\config | Out-Null
New-Item -ItemType File -Force .\config\enable.marker | Out-Null
~~~

Then:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn -q org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=example.file -DforceStdout
~~~

`example.file` is expected to be `on`. Delete the marker (Linux/macOS `rm -f config/enable.marker`; PowerShell `Remove-Item -LiteralPath .\config\enable.marker -ErrorAction SilentlyContinue`) and invoke Maven again: the property returns to `off`.

### 9.4. Testing the AND Condition

With **JDK 17+** and no marker present, run:

~~~bash
mvn -q org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Ddemo.mode=dev -Dexpression=example.combined -DforceStdout
~~~

The result is `off` because the marker is missing. Recreate the marker and run the same command: the result becomes `on` when all three conditions are met.

| `demo.mode` | Marker exists? | `example.mode` | `example.file` | `example.combined` |
| --- | --- | --- | --- | --- |
| Undeclared | No | `off` | `off` | `off` |
| `dev` | No | `on` | `off` | `off` |
| Undeclared | Yes | `off` | `on` | `off` |
| `dev` | Yes | `on` | `on` | `on` |
| `prod` | Yes | `off` | `on` | `off` |

The table assumes **the JDK condition is true** and no other source overrides the properties. If the runtime JDK is lower than 17, `example.combined` will not auto-activate even if the property and marker match; however, do not use this Java 17 project to demand compiling with a JDK that does not support 17.

### 9.5. Viewing the Effective POM to Confirm Sources

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Ddemo.mode=dev -Dverbose=true -Doutput=effective-profile.xml
~~~

In the output, search for `example.jdk`, `example.os`, `example.mode`, `example.file`, and `example.combined`. `-Dverbose=true` can generate source comments in the XML depending on Help Plugin support. The goal is to **confirm the effective model**, not replace checking whether plugins actually ran.

Compare runs with/without the marker and `-Ddemo.mode=dev`; you can use `help:active-profiles` and `help:evaluate` first because their output is shorter. Do not commit effective POMs or logs containing internal environment details unless truly necessary.

## 10. Explicit Activation and activeByDefault: Two Important Exceptions

### 10.1. `-P` Forces Activation by ID

~~~bash
mvn -Pdev-mode help:active-profiles
mvn -Pdev-mode,marker-present help:active-profiles
~~~

`-Pdev-mode` is an **explicit** request. The profile can activate even when the user **does not** pass `-Ddemo.mode=dev`; thus it is no longer testing implicit activation. When debugging property/file activation, **omit `-P`** to see whether the profile turns on automatically.

Maven 4 has stricter rules for unresolvable profile IDs: where optional IDs are intended, use the `?` prefix per Maven 4 documentation; do not assume `-P` with a wrong ID will always be ignored.

### 10.2. `activeByDefault` Is Not Always Active

~~~xml
<profile>
    <id>local-default</id>
    <activation>
        <activeByDefault>true</activeByDefault>
    </activation>
    <properties>
        <example.default>on</example.default>
    </properties>
</profile>
~~~

Within the **same POM**, an `activeByDefault` profile serves as the default only when no other profile in that POM is activated via an applicable mechanism. If `jdk-17-plus` or `windows` in the same POM is already enabled by the environment, the default profile may be disabled. Therefore, in the JDK 17+ example, adding `activeByDefault` does not guarantee `example.default` will always be `on`.

If a value **always needs to exist**, place it in `<project><properties>` outside profiles; let profiles override it only for special cases.

### 10.3. Deactivating a Profile

To disable a profile that activates automatically by environment, Maven supports negation syntax in the `-P` list; the form that avoids shell issues with `!` is commonly used:

~~~bash
mvn -P=-jdk-17-plus help:active-profiles
~~~

Test the exact syntax with your project's Maven version. Disabling the profile does not change the JDK version; it simply skips applying **that profile's effects**. Do not confuse `-P=-jdk-17-plus` with `<jdk>!17</jdk>` — they are two different mechanisms.

## 11. When Multiple Profiles Are Active Simultaneously

When multiple profiles declare the same property or plugin/dependency configuration, Maven must merge them. According to profile ordering rules, within a single POM, an active profile **defined later** generally takes precedence when modifying the same value, not simply based on the order typed in `-P`.

An example of **ambiguous design to avoid**:

~~~xml
<profile>
    <id>windows</id>
    <activation><os><family>windows</family></os></activation>
    <properties><example.mode>from-windows</example.mode></properties>
</profile>
<profile>
    <id>dev-mode</id>
    <activation>
        <property><name>demo.mode</name><value>dev</value></property>
    </activation>
    <properties><example.mode>from-dev</example.mode></properties>
</profile>
~~~

If both are active, `example.mode` is contested by both, and the result may surprise newcomers. The complete POM in Section 8 **deliberately uses distinct property names per profile** to avoid conflicts. In real projects, document precedence rules clearly, inspect the effective POM across combinations, and avoid letting accidental OS/file states alter critical dependency versions.

Practices to ensure reproducibility:

1. Use the Maven Wrapper to standardize Maven core.
2. Document required JDK/OS/CLI profiles in the README and CI.
3. Declare versions of critical plugins, avoiding default-version drift when stable results are required.
4. Keep shared build logic in controlled POMs/parents instead of only in personal machine settings.
5. Use markers intentionally, avoiding leftover `target/` output files.
6. Do not put passwords, tokens, sensitive configurations, or personal absolute paths in profiles.
7. If a condition is a mandatory rule (such as JDK >=17), **Enforcer** may be more appropriate than activation alone.

## 12. Diagnosing Profiles That Do Not Behave as Expected

| Symptom | Common Cause | How to Check/Fix |
| --- | --- | --- |
| `<jdk>17</jdk>` does not enable on JDK 21 | Prefix is not >= | Use `[17,)` and check `mvn -version` |
| Java release is 21 but `jdk21` is inactive | `release` differs from the JDK running Maven | Read `mvn -version`; check Toolchains if used |
| Windows profile is inactive | Maven runs in WSL/container/Linux or OS attributes differ | `mvn -version`, `OsProbe`, `help:active-profiles` |
| `env.CI` does not match | Wrong name/casing or CI does not set `CI=true` | Check non-sensitive vars and the `value` condition |
| Property name matches but stays off | `-D` has a different value; case-sensitive | Test `help:active-profiles -Ddemo.mode=dev` |
| Combined JDK + file only satisfies one | AND logic | Ensure **all** conditions hold or split profiles |
| Plugin just created the file yet profile stays off | Activation is evaluated before lifecycle | Create marker before Maven invocation or use `-D` |
| `${project.build.directory}` in file activation fails | Interpolation here is restricted | Use an appropriate path or system/request property |
| Default profile turns off automatically | Another profile in the same POM is active | Use `help:active-profiles`; put default values in `<properties>` |
| `-Pdev-mode` activates even without `demo.mode` | `-P` is explicit | Omit `-P` when testing implicit activation |
| Same ID in parent/child gives different results | Profiles are not inherited as monolithic blocks | View the effective POM **of the specific module** |
| CI configuration differs from laptop | Different JDK/OS/settings/CLI/marker | Record commands, environment, active profiles, and effective POM |

Quick investigation workflow:

~~~bash
mvn -version
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-profile.xml
~~~

If the actual build includes `-Ddemo.mode=dev` or `-P...`, you must **add those exact arguments to the diagnostic command**. An effective POM generated without profiles proves nothing for a CI build running a different profile.

## 13. Limitations to Remember

- Activation decides **which configurations enter the model**; it does not install JDKs, create files, switch OSes, or guarantee a plugin ran.
- `<jdk>` checks the JVM running Maven, not Compiler Plugin `release`/Toolchains.
- `<os>` inspects the OS seen by Java; host commands and container commands may yield different results.
- Property activation depends on system/user or Maven-supplied environment properties; it is not an arbitrary expression over all POM variables.
- File activation is sensitive to when the file is read; outputs from a prior build can unexpectedly toggle a profile.
- `activeByDefault` has auto-deactivation rules and does not guarantee a profile stays on.
- `help:effective-pom` shows the model, not all resolver/plugin runtime state.
- Maven 4 has differences in handling profile IDs and new activation capabilities; do not use Maven 4-only features and expect the POM to work on Maven 3.

**When should profiles be used?** Suitable for build configurations with a clear environment-driven variation. **When should they not be used?** When hiding failures of mandatory requirements, when profiles depend on hard-to-reproduce machine state, or when you need to vary business code per run without verifiable controls.

## 14. Exercises and Self-Check Questions

**Exercise 1 — Distinguishing prefix/range.** Does `<jdk>17</jdk>` auto-enable on JDK 21? **No.** What about `<jdk>[17,)</jdk>`? **Yes**, if Maven itself runs on JDK 21.

**Exercise 2 — AND logic.** A profile has `<jdk>[17,)</jdk>`, `<property><name>demo.mode</name><value>dev</value>`, and `<file><exists>config/enable.marker</exists>`. JDK is 21, the file exists, and `demo.mode=prod`. Does it auto-enable? **No**, because the property does not match.

**Exercise 3 — Missing file condition.** A profile uses `<missing>config/generated.flag</missing>`. Run 1: file absent; Run 2: create file; Run 3: delete file. Restarting Maven each time: **active → inactive → active**, assuming no explicit activation.

**Exercise 4 — Property negation.** Distinguish `<name>!debug</name>` from `<name>debug</name><value>!true</value>`. When `debug` is absent, both conditions may be true; when `debug=false`, only the negated value condition matches.

**Exercise 5 — OS.** Create and run `OsProbe.java` to inspect `os.arch`. Write a profile that activates only when `family=windows` and `arch` matches the real string on your machine; verify using the Help Plugin.

**Exercise 6 — Hands-on verification.** With the POM in Section 8, run without the marker, with the marker, and combined with `-Ddemo.mode=dev`. Compare with the table in Section 9.4. If results differ, inspect the JVM/OS/settings/profiles used by your environment.

**Exercise 7 — CI.** A CI system sets `CI=true` automatically while a laptop does not. Write an `env.CI` profile and explain why a build relying solely on `pom.xml` may not fully describe all conditions needed to reproduce the output. Explain how to record **non-sensitive** conditions and use `help:active-profiles` to confirm.

## 15. Checklist Before Applying to a Real Project

- [ ] Profile has a clear ID and purpose, placed in the right file (POM or settings).
- [ ] Aware that `<jdk>` checks the JDK running Maven.
- [ ] Use version ranges when >= is needed instead of mistaking prefix matching.
- [ ] OS conditions are tested on the actual JVM/runner, not guessed from marketing OS names.
- [ ] Property activation distinguishes presence, exact value, negation, and `env.`.
- [ ] File activation clearly defines `exists` vs. `missing`, path, and timing of existence.
- [ ] Do not rely on `project.build.directory` or unsupported POM properties in file activation interpolation.
- [ ] Understand **AND** logic when combining multiple activation types.
- [ ] Do not repeat the same activation type hoping for OR logic.
- [ ] Do not assume `activeByDefault` means always-on.
- [ ] Omit `-P` when testing implicit activation of a profile.
- [ ] Verify with `help:active-profiles`, `help:evaluate`, and effective POM on the target module.
- [ ] Prevent competing profiles from unintentionally overriding critical properties/dependencies.
- [ ] CI and docs explicitly specify required Maven/JDK/OS/profiles/markers.
- [ ] For mandatory conditions, consider Maven Enforcer instead of profile toggling alone.

## 16. Official Documentation

1. [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html): mechanisms for JDK, OS, property, file, negation, multiple conditions, `-P`, and `activeByDefault`.
2. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): profiles and activation in settings.
3. [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): POM, parent, and model.
4. [Maven Help Plugin — active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html): active profiles.
5. [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): POM model after profiles are merged.
6. [Maven Help Plugin — evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html): evaluating properties/expressions.
7. [Maven Enforcer Plugin — Require Java Version](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html): enforcing mandatory Java version checks.
