# Property Interpolation and Effective Model Formation in Maven

When running `mvn package`, Maven does not treat `pom.xml` as a standalone XML snippet. It **builds an effective project model** from the selected POM, parent POM, default values, activated profiles, and related configurations. During that process, expressions such as `${project.version}` or `${java.release}` can be **interpolated** into concrete values.

For example, a POM has:

```xml
<properties>
    <java.release>17</java.release>
</properties>
<build>
    <finalName>${project.artifactId}-${project.version}</finalName>
</build>
```

If the project has `artifactId=hello-model` and `version=1.0.0`, the final name computed by Maven is `hello-model-1.0.0`. If the JAR packaging plugin uses the default name and is not overridden by other configuration, the artifact will usually reside at `target/hello-model-1.0.0.jar`.

The key point is that **property interpolation is only one part** of forming the effective model. Maven must also locate the parent POM, apply inheritance, choose profiles, handle dependency/plugin management, and validate the model. Therefore, two people with the same POM who choose different profiles, JDKs, or command-line arguments can end up with different build configurations.

This lesson focuses on Maven 3.x and practical work with `pom.xml`, `${...}`, `<properties>`, parent POMs, profiles, the *effective POM*, along with tools to verify the values Maven actually uses. Some differences across Maven versions are noted where relevant.

## 1. Distinguishing the Source POM from the Effective Model

The **source POM (raw/source POM)** is the content you maintain in `pom.xml`. It can be very concise and contain many property references:

```xml
<groupId>com.example</groupId>
<artifactId>hello-model</artifactId>
<version>1.0.0</version>
<name>${project.artifactId} example</name>
```

The snippet above illustrates only part of a POM; a full POM requires `<project>` and `<modelVersion>`.

The **Effective POM** is a view of the project model after Maven has combined all configurations applicable to a specific run. This model may include:

- Project coordinates taken from the POM itself or inherited from the parent.
- Values from the **Super POM**, such as many default repository settings and build directories.
- Parts of the parent POM and the effects of active profiles.
- Properties or expressions replaced with determinable values.
- Dependency management, plugin management, and defaults/settings merged according to Maven rules.

For example, even if you never write `<build><directory>target</directory></build>`, Maven still normally uses the `target` directory. That directory name comes from convention and the default model, not a hidden line in your source POM.

| Concept | Contents | Purpose |
| --- | --- | --- |
| `pom.xml` | XML managed by the project, may contain `${...}` | Source of project configuration, usually committed to Git. |
| Parent POM | POM declared in `<parent>` | Provides coordinates and inherited configuration. |
| Super POM | Default POM supplied by Maven | Supplies baseline configuration when not explicitly declared. |
| Profile | Configurations selected by command/environment | Tailors the model for a build session. |
| Interpolation | Replacing `${...}` references with known values | Completes fields that support expressions. |
| Effective POM | Project model after assembly | Used to diagnose how Maven actually interprets the POM. |
| Plugin execution | Running goals/phases based on the model and plugin parameters | Performs compile, test, package, deploy, etc. |

Maven does not simply concatenate all POMs and perform raw string substitution. It processes elements according to **model semantics**: there are inherited fields, overridden fields, key-merged lists, and dedicated validation steps.

## 2. Stages of Maven Model Formation

Conceptually, the Maven Model Builder processes a project along the following flow. This is a **learning diagram**; the detailed implementation has multiple steps, internal ordering, and two-phase processing depending on the Maven version.

```text
            Project's pom.xml
                    |
                    v
      Read, validate XML structure
                    |
                    v
       Determine active profiles
       and inject their effects
        into the model accordingly
                    |
                    v
      Resolve parent POM, continuing
          to default sources
                    |
                    v
       Assemble model according to
     inheritance / normalization rules
                    |
                    v
       Interpolate ${...} values
         from available sources
                    |
                    v
     Finalize plugin management,
    dependency management, and needed
          effective configurations
                    |
                    v
             Effective Model
                    |
                    v
       Plan lifecycle, execute
           plugin goals
```

Read the diagram with these points in mind:

1. **Read the POM and validate structure.** Maven checks coordinates, XML structure, and valid model elements. A POM without a valid `modelVersion` or with malformed XML can be rejected before any plugin runs.
2. **Activate profiles.** Maven evaluates profiles selected with `-P` and profiles auto-activated by conditions such as JDK, OS, system/user properties, or files. Profile evaluation occurs early, **before full POM interpolation finishes**.
3. **Resolve parent.** If a child POM has `<parent>`, Maven must locate the matching parent POM (via relative path or repository), and then process the parent chain per applicable rules.
4. **Assemble inheritance.** Eligible properties and configuration sections from the parent are merged into the child; child values can override inherited values.
5. **Interpolation.** `${...}` expressions in supported positions are evaluated from the assembled model and other property sources.
6. **Finalize effective model.** Maven additionally processes dependency management, plugin management, path info, and model validation; afterward, the lifecycle/plugins use the appropriate configurations to perform work.

The *Maven Model Builder* documentation describes model construction in multiple phases, including profile activation/injection, parent resolution, inheritance assembly, interpolation, dependency/plugin management, and effective model validation. **Do not treat the diagram above as a guarantee that every expression in every plugin is replaced exactly once at a single point in time.** Some parameters are evaluated later when configuring a plugin goal.

An important consequence: simply editing one property in a POM does not guarantee every other stage can read that value. In particular, **profile activation conditions cannot arbitrarily use every POM property like normal model interpolation**.

## 3. `${...}` Syntax and Common Property Groups

Maven uses `${property.name}` syntax to reference values. The property inside the braces can come from different sources.

| Category | Examples | Source/Meaning |
| --- | --- | --- |
| Project model | `${project.groupId}`, `${project.artifactId}`, `${project.version}` | Project coordinates and fields after the model is processed. |
| Project build | `${project.build.directory}`, `${project.build.finalName}` | Output directory and artifact name defined by the build model. |
| POM properties | `${java.release}`, `${demo.flavor}` | Keys in `<properties>` in the POM or applicable profile. |
| CLI user properties | `-Ddemo.flavor=ci` | Values passed by the caller via the command line. |
| Java system properties | `${user.home}`, `${java.version}` | Values available in the JVM running Maven. |
| Environment variables | `${env.JAVA_HOME}`, `${env.CI}` | Environment variables set before Maven starts. |
| Maven-related | `${maven.home}`, `${maven.version}` | Information about the running Maven installation. |
| Settings-related | `${settings.localRepository}` | Settings info in supported contexts; may be evaluated later. |
| Project base directory | `${project.basedir}` | Directory containing the `pom.xml` currently being processed. |

In the example:

```xml
<properties>
    <java.release>17</java.release>
    <demo.flavor>local</demo.flavor>
</properties>
<build>
    <finalName>${project.artifactId}-${project.version}-${demo.flavor}</finalName>
</build>
```

If `project.artifactId=hello-model`, `project.version=1.0.0`, and `demo.flavor=local`, the expected `finalName` is `hello-model-1.0.0-local`.

**Distinguish an expression's name from the value it references:**

- `${project.version}` is a field of the project model; you do not need to create `<properties><project.version>…</project.version></properties>` to use it.
- `${demo.flavor}` is a custom key; normally it must be defined in `<properties>` or passed from another source.
- `${env.JAVA_HOME}` reads an environment value; it is **not** `${project.basedir}` or the Maven Home path.
- `${project.build.directory}` normally points to the project's `target` directory unless altered by build configuration.

Do not arbitrarily name custom properties starting with `project.`; such names easily cause confusion with Maven-provided fields. Use clear namespaces like `demo.flavor`, `quality.level`, or `myteam.docs.url`.

## 4. Interpolation Is Not Blind Text Replacement

Consider a child POM declaring:

```xml
<name>${project.artifactId} (${demo.flavor})</name>
```

Maven must have the project's `artifactId` and a source for `demo.flavor`. When interpolation succeeds, `name` becomes the display name, e.g., `hello-model (local)`.

However, there are limitations:

- **Not every field in a POM allows the same expressions.** Parts Maven needs to resolve the model itself, such as parent coordinates, are more strictly constrained than descriptive values or plugin configurations.
- **Not every reference is resolved immediately inside Model Builder.** Some expressions involving settings or plugin parameters may be evaluated at a later stage.
- **There is no guarantee an undefined property becomes an empty string.** The expression may remain intact, produce a warning, or cause an error when used.
- **Values can depend on the environment.** The same POM with different `-D`, profiles, JDK, or environment can yield different results.
- **Inherited values can be overridden.** If a parent declares a property and the child redeclares the same key, the child model may use its own value.

Therefore, **inspect the effective model and actual values** before claiming a filename, URL, version, or plugin configuration has been interpolated as expected.

## 5. Hands-On Example: Parent, Child, Properties, and Profile

This section creates a small Maven project using Java 17. The parent declares shared values; the child has its own `artifactId` and a profile changing the `demo.flavor` property. The goal is to observe inheritance and interpolation using real Maven commands.

### 5.1. Directory Structure

```text
model-parent/
├── pom.xml
└── hello-model/
    ├── pom.xml
    └── src/
        └── main/
            └── java/
                └── com/example/model/
                    └── App.java
```

The parent POM is at `model-parent/pom.xml`; the child POM is at `model-parent/hello-model/pom.xml`. Each POM has its own `project.basedir`. To create this structure, you can use an IDE or commands:

Linux/macOS:

```bash
mkdir -p model-parent/hello-model/src/main/java/com/example/model
cd model-parent
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force model-parent/hello-model/src/main/java/com/example/model
Set-Location model-parent
```

### 5.2. Complete Parent POM

File `model-parent/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.model</groupId>
    <artifactId>model-parent</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>hello-model</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <demo.flavor>local</demo.flavor>
    </properties>

    <build>
        <finalName>${project.artifactId}-${project.version}-${demo.flavor}</finalName>
        <pluginManagement>
            <plugins>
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
        </pluginManagement>
    </build>
</project>
```

Explanation:

- The parent's `groupId` and `version` can be inherited by the child.
- `packaging=pom` fits a parent/aggregator.
- `<modules>` puts `hello-model` in the reactor when running Maven from the parent directory; **aggregation** differs from **inheritance**.
- `demo.flavor` is a custom property with default value `local`.
- `maven.compiler.release=17` is a property supported by the Maven Compiler Plugin to generate Java 17-compatible bytecode.
- `<finalName>` combines three interpolated values. When computed for the child, `project.artifactId` and `project.version` are resolved against the **child model being built**.
- `pluginManagement` manages plugin versions so plugins used in the lifecycle receive the defined configuration. It does not mean executing every plugin simply because it is listed there.

### 5.3. Complete Child POM

File `model-parent/hello-model/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.model</groupId>
        <artifactId>model-parent</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>hello-model</artifactId>
    <name>${project.artifactId} (${demo.flavor})</name>
    <description>Ví dụ về mô hình Maven và nội suy thuộc tính.</description>

    <profiles>
        <profile>
            <id>ci</id>
            <properties>
                <demo.flavor>ci</demo.flavor>
            </properties>
        </profile>
    </profiles>
</project>
```

The child POM **does not declare `groupId` and `version` at the `project` level**: it inherits both values from the parent. Conversely, it must have its own `artifactId=hello-model`. The `<parent>` block holds the **parent's** coordinates so Maven locates the right model.

The `ci` profile simply sets a new property when activated. When the profile is not enabled, the child inherits `demo.flavor=local` from the parent. When run with `-Pci`, the effective `demo.flavor` value in the child becomes `ci`.

### 5.4. Runnable Java Class

File `model-parent/hello-model/src/main/java/com/example/model/App.java`:

```java
package com.example.model;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Hello from Maven model");
    }
}
```

This Java class is standalone and needs no dependencies outside the JDK. The source directory matches the `com.example.model` package.

### 5.5. Build with Default Configuration

Inside the `model-parent` directory:

```bash
mvn -version
mvn clean package
java -cp hello-model/target/classes com.example.model.App
```

If the machine has compatible Maven/JDK and the plugins can be resolved, Maven builds the parent and child; the Java program prints **exactly one stdout line**:

```text
Hello from Maven model
```

Do not assume a fixed full Maven log because it depends on versions, plugins, and environment. In the example, when no profile is active and no override value is passed, the expected child values are:

```text
project.groupId    = com.example.model
project.artifactId = hello-model
project.version    = 1.0.0-SNAPSHOT
demo.flavor        = local
project.name       = hello-model (local)
build.finalName    = hello-model-1.0.0-SNAPSHOT-local
```

With the Maven JAR Plugin and this configuration, the JAR artifact is normally named `hello-model-1.0.0-SNAPSHOT-local.jar` in `hello-model/target`. Plain JARs do not automatically have `Main-Class` in their manifest; the example runs with the `target/classes` classpath so it does not depend on manifest configuration.

## 6. Verifying Interpolation Results with Maven Help Plugin

### 6.1. Evaluating Individual Properties

From `model-parent`, use `-f` to point directly at the child POM. The following commands read the **effective values of the child**:

```bash
mvn -f hello-model/pom.xml help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn -f hello-model/pom.xml help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn -f hello-model/pom.xml help:evaluate -Dexpression=project.version -q -DforceStdout
mvn -f hello-model/pom.xml help:evaluate -Dexpression=project.name -q -DforceStdout
mvn -f hello-model/pom.xml help:evaluate -Dexpression=project.build.finalName -q -DforceStdout
```

With the example POM in section 5, the **expected results of the five separate commands**, in order, are:

```text
com.example.model
hello-model
1.0.0-SNAPSHOT
hello-model (local)
hello-model-1.0.0-SNAPSHOT-local
```

These lines are a combined table for illustration, **not the combined stdout of a single Maven run**. `help:evaluate` is provided by the Maven Help Plugin; the plugin may need to download from a repository on the first run. `-q -DforceStdout` usually prints the value in quiet log mode.

To inspect a custom property:

```bash
mvn -f hello-model/pom.xml help:evaluate -Dexpression=demo.flavor -q -DforceStdout
```

The expected value is `local`. If the value differs, check active profiles and any `-D` flags the command actually received.

### 6.2. Enabling a Profile to See the Model Change

```bash
mvn -f hello-model/pom.xml -Pci help:evaluate -Dexpression=project.build.finalName -q -DforceStdout
```

Expected result:

```text
hello-model-1.0.0-SNAPSHOT-ci
```

When running the build from the parent, the child's `ci` profile activates within the child's scope:

```bash
mvn -Pci clean package
```

The child artifact will then typically carry the `-ci` suffix. Do not confuse `-Pci` (selecting a profile) with `-Dci=...` (setting a user property named `ci`).

### 6.3. Overriding a Property from the Command Line

The caller can pass a user property via `-D`:

```bash
mvn -f hello-model/pom.xml -Ddemo.flavor=staging help:evaluate -Dexpression=project.build.finalName -q -DforceStdout
```

Expected result:

```text
hello-model-1.0.0-SNAPSHOT-staging
```

In this common case, `-Ddemo.flavor=staging` supplies a user property with higher precedence than the corresponding POM property for interpolation. However, **do not deduce a single absolute precedence order identical for every kind of field**; parent resolution, profile activation, model interpolation, and plugin parameter evaluation are distinct steps.

If you run the same check with both `-Pci` and `-Ddemo.flavor=staging`, inspect which source Maven applies in the actual context. To avoid confusion while learning, test one change at a time, then use `help:evaluate` to confirm the combined result.

### 6.4. Viewing the Full Effective POM

```bash
mvn -f hello-model/pom.xml help:effective-pom
```

Or save to a file to search with an editor:

```bash
mvn -f hello-model/pom.xml help:effective-pom -Doutput=effective-pom.xml
```

The output file is a **model inspection view**, not a source POM to commit in place of `hello-model/pom.xml`. If you add `-Pci` or change `-D`, pass the same arguments when generating the effective POM so you can compare accurately.

When diagnosing, you usually only need to compare relevant sections:

- `groupId`, `artifactId`, `version` of the child after inheritance.
- `<properties>`, especially properties used by plugins.
- `<build><finalName>` and effective plugin configurations.
- `<dependencies>`, `<dependencyManagement>` when questioning dependency versions.
- `<profiles>` / `help:active-profiles` when environmental conditions may differ.

**Limitation:** the effective POM does not guarantee that every placeholder in every plugin's configuration has already been evaluated to its final runtime value. Some expressions are resolved later when plugins are configured/executed, and undefined values may remain untouched. Also verify goal behavior and actual build output.

## 7. Inheritance and Interpolation: Why Order Matters

A useful Maven capability is that **a parent can use a property that a child overrides** in fields interpolated after inheritance.

For example, the parent POM contains:

```xml
<properties>
    <demo.flavor>local</demo.flavor>
</properties>
<build>
    <finalName>${project.artifactId}-${demo.flavor}</finalName>
</build>
```

The child POM can declare:

```xml
<properties>
    <demo.flavor>custom</demo.flavor>
</properties>
```

In the child model, the child's own property value is applied, so `finalName` can become `hello-model-custom`. This mechanism differs from taking a pre-interpolated string from the parent model and using it verbatim across all modules.

However, **not every concept is inherited**:

- The child's `artifactId` must be declared separately; it is not derived from the parent's `artifactId`.
- The child's `packaging` defaults to its own project default (typically `jar`) if omitted; the parent normally uses `pom`.
- `<modules>` in an aggregator lists the modules belonging to the reactor, **not a dependency list or inheritance coordinates**.
- Profiles declared in a parent **are not inherited as a profile set for the child to re-activate independently**. Maven evaluates profiles in the POM declaring them and then inherits the **effects of active profiles** in supported configuration sections.

For example, if a parent has a profile that sets `demo.flavor=release` and that profile is active, its effects can influence the child model according to inheritance rules. However, a profile with the same `id` in the child is not automatically activated simply because a profile with that `id` in the parent is active.

When debugging, ask **which model the expression is evaluated for** (parent or child) and **at which level the value was overridden**. The same property name can have different values across two modules due to inheritance, profiles, and user properties.

## 8. Profile Activation Happens Before Full Interpolation

Profiles can be activated with `-P` or automatically by conditions such as JDK, OS, properties, and files. Example of a profile auto-activated by a user property:

```xml
<profiles>
    <profile>
        <id>quality</id>
        <activation>
            <property>
                <name>runQuality</name>
                <value>true</value>
            </property>
        </activation>
        <properties>
            <demo.qualityLevel>strict</demo.qualityLevel>
        </properties>
    </profile>
</profiles>
```

This XML snippet is placed inside `<project>`. When the command passes:

```bash
mvn -DrunQuality=true validate
```

the `quality` profile can be activated and inject `demo.qualityLevel=strict` into the active model. The `runQuality` key in the condition is evaluated from sources eligible for **activation**. Do not assume a property declared only inside the same POM's `<properties>` can be used like a user/system property to trigger profile activation at this point.

For file-based conditions:

```xml
<activation>
    <file>
        <exists>${project.basedir}/local.flag</exists>
    </file>
</activation>
```

This is a **cautionary example**, because file condition evaluation occurs before full model interpolation: Maven 3 supports a limited set of variables such as `${basedir}`, system/user properties, and certain suitable environment expressions; **do not rely on `${project.basedir}` or arbitrary POM properties inside `<activation><file>` as you would in normal build-field interpolation**. Use a simple relative path or syntax confirmed by your Maven version's documentation.

A safer, clearer example for a project:

```xml
<activation>
    <file>
        <exists>local.flag</exists>
    </file>
</activation>
```

When Maven evaluates activation, file existence must be considered relative to the base directory and the corresponding version's rules; do not assume it checks a file in another working directory just because the terminal is there.

**Core takeaway:** profile activation and model interpolation are **two separate mechanisms with different timing**. If you want to enable a profile reliably for a command, use `-Pprofile-id`; if you want automatic environment-based activation, only use variables supported in activation conditions by the Maven version you are running.

## 9. Property Precedence Order: Understand by Context

A common question: "If the same key `demo.flavor` appears in parent, child, profile, and `-D`, which value does Maven pick?"

For ordinary properties interpolated into the POM, you can remember these practical rules:

1. **The child can override values inherited from the parent** in `<properties>` by declaring the same key.
2. **An active profile** can inject properties into the model and override values where it applies, following profile merge rules.
3. **A user property from `-Dkey=value`** generally takes precedence when interpolating the corresponding key; verify with `help:evaluate` because expressions are resolved in multiple contexts.
4. **System properties/environment** are available sources, but variable names and reference syntax have their own rules; do not treat `env.MY_VAR` and `MY_VAR` as the same key.
5. **Model fields like `project.version`** are values belonging to the project model. Do not use an arbitrary same-named property to "override" project coordinates at every stage.

For example, suppose the parent has:

```xml
<properties>
    <demo.flavor>local</demo.flavor>
</properties>
```

and the child has:

```xml
<properties>
    <demo.flavor>team</demo.flavor>
</properties>
```

With no other profile/`-D` involved, the child model normally uses `team`; the parent model still uses the parent's own configuration. If the command uses `-Ddemo.flavor=staging`, interpolation in the child can use `staging`.

**Do not formulate a rule of "one single precedence order everywhere"** because Maven also involves:
- parent/child merge ordering;
- profile activation before model interpolation;
- expression interpolation when configuring plugin goals;
- `dependencyManagement` and `pluginManagement`;
- user settings, system properties, and environment sources;
- constraints on coordinate fields that must be known early.

When conflicts arise, run with the exact same POM/CLI/profiles as the real build and verify using `help:evaluate`, `help:active-profiles`, and `help:effective-pom`.

## 10. POM Interpolation Is Not Resource Filtering

A common misconception is: "I declared `<properties>` in the POM, so Maven will automatically replace every `${...}` in every file of the project."

**Incorrect.** Interpolation in the Maven model processes **POM configuration and supported expressions**. The contents of `.java`, `.properties`, `.xml`, or README source files **are not automatically substituted** simply because a property exists in the POM.

For example, given `src/main/resources/app.properties`:

```properties
app.name=${project.artifactId}
app.flavor=${demo.flavor}
```

If resource filtering is not enabled, the strings `${project.artifactId}` and `${demo.flavor}` may be copied verbatim into the output. To substitute values while processing resources, configure the Maven Resources Plugin appropriately, for example in the POM:

```xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>true</filtering>
        </resource>
    </resources>
</build>
```

This is a configuration snippet inside `<project>`, not a complete POM. When filtering is enabled, the plugin can replace supported tokens in resources. Be cautious with binary files, escape characters, sensitive data, and token format differences.

Likewise, **Maven does not interpolate Java source code**. For instance, in Java:

```java
System.out.println("${demo.flavor}");
```

when compiled as normal Java text, prints the literal string `${demo.flavor}`. If the application needs build-time or runtime values, pass them through an appropriate mechanism such as resource filtering, generated sources, system properties, or application configuration. That is a different processing layer from model interpolation.

## 11. Why Is the Effective POM Not the "Whole Truth" of a Build?

The Maven Help Plugin lets you view most of the final model, but a real build invocation also involves:

- **Lifecycle bindings:** `packaging` determines which plugin goals are bound by default to which phases. Those defaults do not necessarily correspond to lines explicitly written in the source POM.
- **Plugin parameter evaluation:** plugin parameters can read property values, goal defaults, and execution context when the plugin is invoked.
- **Dependency resolution:** the effective POM describes dependencies, but actually finding artifacts depends on repositories, mirrors, local cache, and networking.
- **Toolchain/JDK:** the same compiler release configuration with a different JDK running Maven or a different selected toolchain can cause the build to fail.
- **Resources outside the model:** environment variables, secrets, files on disk, or external services can affect plugins.
- **Environment-based profiles:** profiles activated by JDK, OS, or files can make the effective model differ between CI and a personal machine.

Therefore, getting `BUILD SUCCESS` does not replace verifying test results and artifacts; similarly, seeing a clean value in the effective POM does not prove the plugin executed properly across all environments.

**Effective settings** also differ from **effective POM**:

- `mvn help:effective-settings` displays the assembled settings (mirrors, proxies, servers, `localRepository`, certain settings profiles).
- `mvn help:effective-pom` displays the project model formed from the POM and related sources.

If you run into dependency download errors through a mirror, checking settings is essential; if you suspect properties, plugin config, or parent inheritance, the effective POM is more helpful. Many incidents require checking both.

## 12. Diagnosing When Properties Are Not Interpolated as Expected

### Scenario A: Still Seeing Literal `${demo.flavor}`

Possible causes include the property not being defined in the context where it is used, a misspelled key name, or placing the expression in a field that does not support interpolation as expected.

How to check:

```bash
mvn -f hello-model/pom.xml help:evaluate -Dexpression=demo.flavor -q -DforceStdout
mvn -f hello-model/pom.xml help:effective-pom
```

Verify that the property exists, whether profiles are active, and whether the child POM overrides it. Do not rush to sprinkle `${demo.flavor}` across every file or replace strings manually.

### Scenario B: Values Differ Between Personal Machine and CI

Check the actual command in each environment: `-P`, `-D`, JDK, OS, `env.*` variables, settings, and profile-activating files. Run:

```bash
mvn -version
mvn -f hello-model/pom.xml help:active-profiles
mvn -f hello-model/pom.xml help:effective-pom
```

If needed, add `-Pci` or the same `-D` flags to reproduce. Do not modify the POM just because an environment intentionally selected a different profile.

### Scenario C: Parent Property Has No Effect in Child

Check:

- Does the child POM have `<parent>` with exact coordinates?
- Does `<relativePath>` point to the right parent version?
- Does the child declare the same property key itself?
- Do active profiles in parent/child override it?
- Did you use `-f` pointing to the **child POM** when viewing the effective POM?

Seeing the same `artifactId` in logs does not guarantee you are looking at the right module; cross-check `project.basedir` and `project.artifactId`.

### Scenario D: Profile Does Not Activate from a POM Property

A profile with `<activation><property>` where the property is declared only in `<properties>` of the same POM may not activate as you predict. This is a **profile activation timing** issue. Try activating explicitly with `-Pprofile-id` or using a supported user/system property.

### Scenario E: File in `resources` Still Contains `${...}`

Check the Resources Plugin configuration and `filtering`. Successful interpolation in `pom.xml` does not mean a file in `src/main/resources` was filtered. Inspect the actual file in `target/classes` to confirm.

### Scenario F: Dependency or Plugin Uses a Different Version Than Expected

Check `dependencyManagement`, `pluginManagement`, parent POM, imported BOMs, and profiles. Some dependency/plugin-related values are merged by dedicated rules rather than simply taking a same-named property in the source POM.

You can run:

```bash
mvn -f hello-model/pom.xml help:effective-pom
mvn -f hello-model/pom.xml dependency:tree
```

The `dependency:tree` goal requires the Maven Dependency Plugin; it helps inspect the actual dependency graph within the plugin's scope. Do not infer the dependency tree solely from `<dependencyManagement>`, as entries there do not create dependencies on their own.

### Scenario G: Maven Warns About Version Expressions

The `groupId`/`artifactId`/`version` coordinate fields are used to identify POMs and resolve parents/dependencies. You cannot arbitrarily put any `${some.property}` expression in `<parent><version>` and expect Maven to treat it like `<name>`. For CI-friendly versioning models, Maven supports special forms such as `${revision}`, `${sha1}`, `${changelist}` subject to version conditions and appropriate workflows.

If you need to change a parent or module version, use a Maven-supported mechanism, update the necessary references, and verify with the effective POM. Do not use arbitrary properties to avoid keeping parent coordinates consistent.

## 13. Principles for Readable and Reproducible POMs

1. **Place shared properties in the parent when truly shared.** E.g., Java release, encoding, and team-standardized plugin versions.
2. **Keep coordinates explicit.** The parent must have resolvable identifiers; the child has its own `artifactId` and intentional inheritance.
3. **Name properties clearly after their purpose.** E.g., `maven.compiler.release`, `demo.flavor`; avoid colliding arbitrarily with model namespaces.
4. **Prefer a single configuration source per decision.** Do not scatter identical values across parent, child, profiles, and command line unless needed.
5. **Limit profiles to genuine variants.** Do not use profiles to mask dependency errors or make builds rely on undocumented machine state.
6. **Keep secrets out of the POM.** Repository credentials belong in user/CI settings or a secret manager; avoid putting tokens into publishable POMs.
7. **Pin critical plugins.** When build reproducibility matters, manage plugin versions and matching JDK/toolchains.
8. **Use the effective POM as model evidence, not a substitute for tests.** Run real goals and inspect artifacts/test output.
9. **Verify with the same arguments as CI.** `-f`, `-P`, `-D`, and JDK can alter results.
10. **Keep changes at the right level.** Edit shared properties in the parent; edit module-specific settings in the child; use `-D` for single-run overrides when appropriate.

## 14. Self-Check Exercises

**Question 1.** The parent defines `demo.flavor=local`, and the child has a `ci` profile setting `demo.flavor=ci`. With no profile enabled and no `-D`, what is `${demo.flavor}` in the child usually?

**Answer:** `local`, inherited from the parent.

**Question 2.** With the same project, if you run `mvn -Pci clean package`, what suffix is `project.build.finalName` expected to have?

**Answer:** `-ci`, because the active profile changes the `demo.flavor` property used in `finalName`.

**Question 3.** If the parent declares `<finalName>${project.artifactId}-${project.version}</finalName>` and the child has its own `artifactId`, whose `artifactId` is used for the child?

**Answer:** The **child's** `artifactId`; Maven processes inherited configuration within the child model before performing the corresponding interpolation.

**Question 4.** `${project.version}` appears in the POM. Is this a custom property that needs to be declared in `<properties>`?

**Answer:** No. It references the `version` field in the active Maven model.

**Question 5.** Why might a profile activated by a property declared in the same POM fail to turn on?

**Answer:** Profile activation happens early, before full POM interpolation, and only uses sources/expressions allowed for activation. Use `-P` or an eligible user/system property to activate.

**Question 6.** A file `src/main/resources/app.properties` still contains the literal string `${project.artifactId}` even though the effective POM shows the right `artifactId`. Is that a model interpolation bug?

**Answer:** Not necessarily. Resource filtering is a separate mechanism; you must enable and configure the Resources Plugin if you want placeholders replaced in resources.

**Question 7.** You run `mvn help:effective-pom` at the root directory but want to inspect properties specific to a child module. What should you do?

**Answer:** Target the child POM explicitly, e.g., `mvn -f hello-model/pom.xml help:effective-pom`, with the same profile/`-D` flags used when building.

**Question 8.** The effective POM shows a dependency version, yet CI fails to download that dependency. Why is the model output not enough?

**Answer:** Because dependency resolution also depends on repositories, mirrors, caches, credentials, and network connectivity. Check `help:effective-settings`, resolution logs, and environment configuration.

**Question 9.** A child POM has the same property key in both the parent and the child. Which value is typically used during interpolation in the child model?

**Answer:** The child's value can override the parent's inherited value; profiles and `-D` may have further effects. Verify with `help:evaluate` rather than guessing.

## Official References

- [Apache Maven – Maven Model Builder](https://maven.apache.org/ref/3.9.11/maven-model-builder/): describes Model Builder phases, profiles, inheritance, interpolation, and effective model in Maven 3.9.
- [Apache Maven – Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): POM examples, inheritance, project interpolation, and POM variables.
- [Apache Maven – POM Reference](https://maven.apache.org/pom.html): model structure and `properties`, `build`, `parent`, `profiles` elements.
- [Apache Maven – Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html): profile types, activation methods, inheritance effects, and condition limits.
- [Apache Maven Help Plugin – effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): how to view the effective POM model.
- [Apache Maven Help Plugin – evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html): how to evaluate a specific expression.
- [Apache Maven Help Plugin – active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html): identifying active profiles.
- [Apache Maven Resources Plugin – Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html): handling placeholders in resource files, distinct from POM model interpolation.
- [Apache Maven – CI Friendly Versions](https://maven.apache.org/maven-ci-friendly.html): constraints and syntax for `revision`, `sha1`, `changelist` versions.
