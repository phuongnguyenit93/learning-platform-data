# Super POM and the Sources of Default Values in Maven

## 1. Objectives

When starting a Maven project, you can create a `pom.xml` with just a few lines and still see Maven recognize `src/main/java`, create `target/`, look up dependencies on Maven Central, compile, and package a JAR. These behaviors **do not mean all configuration lives inside the `pom.xml` file you currently have open**. Maven builds an effective project model from multiple configuration layers and default mechanisms.

After this lesson, you will be able to:

- Explain what the **Super POM** is and how it relates to a project POM and a parent POM.
- Identify key defaults: the `central` repository, source/output directories, resources, and report output locations.
- **Distinguish the sources of defaults**: the Super POM, Maven model, parent POM, profiles, packaging/lifecycle bindings, plugins, `settings.xml`, and command-line invocations.
- Use `mvn help:effective-pom`, `help:effective-settings`, and Maven logs to find the final value instead of guessing.
- Practice with Java 17 starting from a minimal POM and then adding deliberate build configuration.

**Scope:** primarily illustrates Maven 3.x and the familiar POM 4.0.0 model. Exact details of the Super POM, default plugin versions, and resolution mechanisms may vary across Maven versions; when analyzing a real project, you must observe **the exact Maven version currently running**.

## 2. What Is the Super POM?

The **Super POM** is the base POM provided by Maven. In Maven 3, every project POM inherits values from the Super POM through the model-building mechanism, even when the project's `pom.xml` **does not declare `<parent>`**. You do not need to—and should not—add a `<parent>` tag pointing to the Super POM.

You can visualize the relationship as follows:

~~~text
Super POM (provided by Maven)
         │
         ▼
Company/framework Parent POM (if declared by the project)
         │
         ▼
Current pom.xml
         │
         ├── active profiles / interpolated values
         ▼
Effective POM: the merged POM model used for the build
         │
         ├── packaging + lifecycle bindings
         ├── plugin goals and plugin parameters
         └── settings / repositories / execution environment
                    ↓
              Actual build behavior
~~~

The diagram is a **mental model**, not a linear precedence algorithm for every field. `settings.xml`, for example, is not a parent POM merged verbatim into the POM; it affects aspects such as mirrors, proxies, servers, and configuration profiles. Similarly, the goals triggered by a packaging type are not simply an XML block copied from the Super POM.

For a POM with a user-declared parent, the inheritance chain typically runs from the Super POM through the parent(s) down to the current POM. Fields that can be inherited or merged include `properties`, `dependencies`, `dependencyManagement`, `build`, plugin configuration, and `repositories`. Rules for merging lists, plugins, and special properties are more complex than a simple "child always overrides parent" rule.

**Do not confuse:**

- `<modelVersion>4.0.0</modelVersion>` is the **POM model** version, not Maven CLI 4.0.
- The "Super POM of Maven 3.x" is not a parent artifact that you add to `<dependencies>`.
- The Super POM is different from a "Spring Boot/company parent POM" and different from the POM of a multi-module project.

## 3. Values Commonly Provided by the Super POM

The Maven 3.x Super POM contains common foundational settings. The table below describes **typical values in Maven 3**, without guaranteeing that every Maven version has identical XML.

| Group | Common Value | Meaning |
| --- | --- | --- |
| `repositories` | Repository named `central`, URL `https://repo.maven.apache.org/maven2` | Default source for downloading dependencies. |
| `pluginRepositories` | Plugin repository named `central` | Default source for downloading Maven plugins. |
| `build.directory` | `${project.basedir}/target` | Build output directory. |
| `build.outputDirectory` | `${project.build.directory}/classes` | Location for compiled Java classes and main resources. |
| `build.testOutputDirectory` | `${project.build.directory}/test-classes` | Location for test classes/resources. |
| `build.sourceDirectory` | `${project.basedir}/src/main/java` | Main Java sources. |
| `build.testSourceDirectory` | `${project.basedir}/src/test/java` | Test Java sources. |
| `build.resources` | `${project.basedir}/src/main/resources` | Application resources. |
| `build.testResources` | `${project.basedir}/src/test/resources` | Test resources. |
| `build.finalName` | `${project.artifactId}-${project.version}` | Base name of the build artifact. |
| `reporting.outputDirectory` | `${project.build.directory}/site` | Output directory for site/reports. |

For example, with coordinates:

~~~xml
<groupId>org.example.learning</groupId>
<artifactId>super-pom-demo</artifactId>
<version>1.0-SNAPSHOT</version>
~~~

combined with the default build configuration, you will typically see:

~~~text
super-pom-demo/
├── pom.xml
├── src/main/java/...
├── src/main/resources/...
└── target/
    ├── classes/
    ├── test-classes/
    └── super-pom-demo-1.0-SNAPSHOT.jar
~~~

The `target/` tree above is **only an illustration after the corresponding build steps have run**. The Super POM does not create these files or directories simply upon opening the POM. Plugins in the relevant phases perform compilation, resource copying, and packaging.

### What Does the `central` Repository Mean?

The Maven 3 Super POM declares the default repository for downloading dependencies and plugins. That is why a POM with only GAV coordinates can still use public plugins or dependencies once Maven resolves them.

However:

- `central` is not `~/.m2/repository`. `central` is a **remote repository**; `~/.m2/repository` is the **local repository/cache** according to Maven's configuration.
- `settings.xml` may contain `<mirrors>` that redirect requests to an organization's proxy repository, even though the effective POM still shows `central`.
- Snapshots may be disabled in the default Central configuration; to use snapshots, you must have an appropriate repository and an enabled policy.
- `<repositories>` serves **dependencies**, whereas `<pluginRepositories>` serves **plugins**. The repository for uploading project artifacts belongs to a different distribution configuration, not automatic uploads to Central.

Do not infer the actual URL Maven just connected to solely from `repositories` in the effective POM; inspect the effective `settings.xml` and the artifact resolution logs.

### What *Can* Differ Across Maven Versions

Maven Core versions may adjust the Super POM, including certain `pluginManagement` entries, historical release profiles, or default properties. For instance, Maven 3 versions may manage some plugin versions in the Super POM; **you should not hard-memorize plugin versions in a foundational lesson**. Use `mvn --version` and the documentation for the Maven version in use for reference.

Some values that look like "Maven defaults" are actually supplied by the **model builder, lifecycle mapping, or plugins**, not necessarily as XML appearing in the Super POM. That is the key point of the next section.

## 4. Sources of Default Values: Do Not Attribute Everything to the Super POM

To find the exact cause of a behavior, identify which layer it belongs to.

| Source | Example | How to Identify |
| --- | --- | --- |
| **Super POM** | Default `repositories`/`pluginRepositories`, build directories, resources | Inspect the corresponding Super POM and `help:effective-pom`. |
| **Maven Model / POM descriptor** | Default `packaging` is `jar` if undeclared | Check the POM reference and the value of `project.packaging`. |
| **User-declared Parent POM** | `maven.compiler.release`, `pluginManagement`, dependency versions | Inspect `<parent>`, the parent POM, and the effective POM. |
| **Current POM** | `<build><directory>build-output</directory>` | Look up direct declarations in `pom.xml`. |
| **Active Profiles** | Environment-specific properties, repositories, or plugins | Check `help:active-profiles` and the effective POM for the exact command run. |
| **Packaging/lifecycle bindings** | `jar:jar` bound to the `package` phase for `jar` packaging | Check packaging, lifecycle binding docs, and plugin execution logs. |
| **Plugin descriptor / plugin configuration** | Encoding, timeout, includes, compiler plugin parameters | Check docs/`help:describe` for the exact goal and plugin version. |
| **`settings.xml`** | Mirrors, proxies, repository credentials, external profiles | Check `help:effective-settings`; handle secrets carefully. |
| **Command line and environment** | `-D...`, `-P...`, `-s ...`, `JAVA_HOME`, `mvnw` | Record the invocation, active profiles, Maven version, and Java version. |

### 4.1. `packaging=jar` Is Not Proof of a Super POM Tag

In Maven POM 4.0.0, if `<packaging>` is omitted, the default value is **`jar`**. This is defined by the Maven model. There is no need to hunt for a `<packaging>jar</packaging>` line inside the Super POM.

Similarly, several plugin default parameters are not necessarily stored in the Super POM. For example, `maven-compiler-plugin` has `release`/`source`/`target` settings and a specific plugin version; if a project does not pin the plugin version and Java target, **do not assume the compiler will target Java 17** just because you are running Maven with JDK 17.

### 4.2. Packaging Determines Which Goals Are Bound to Phases

For a project with `<packaging>jar</packaging>`, default bindings typically include:

| Default Lifecycle Phase | Typical Goal |
| --- | --- |
| `process-resources` | `maven-resources-plugin:resources` |
| `compile` | `maven-compiler-plugin:compile` |
| `process-test-resources` | `maven-resources-plugin:testResources` |
| `test-compile` | `maven-compiler-plugin:testCompile` |
| `test` | `maven-surefire-plugin:test` |
| `package` | `maven-jar-plugin:jar` |

These bindings belong to the **packaging type/lifecycle mapping**, rather than being inferred solely from `<build><plugins>` in the POM. A `war` project has a different packaging goal; a `pom` project does not automatically produce an application JAR. Additional configured plugins can alter the set of goals executed.

**Phases and goals are two different concepts:** `mvn package` walks through the preceding phases in the default lifecycle, whereas `mvn jar:jar` invokes the packaging goal directly and does not guarantee that earlier compilation steps have run.

### 4.3. A Parent POM Is Not the Same as the Super POM

A project may add:

~~~xml
<parent>
    <groupId>org.example.learning</groupId>
    <artifactId>learning-parent</artifactId>
    <version>1.0</version>
</parent>
~~~

This is a **project-chosen parent POM**. Maven must resolve this parent artifact from a relative path or repository according to the appropriate rules. It can declare `properties`, `dependencyManagement`, and `pluginManagement` that the child POM inherits.

The Super POM, by contrast, is provided **implicitly** by Maven and does not need to be resolved via the coordinates above. The two mechanisms are related within the inheritance tree, but they are not identical. Not every project has a user-declared parent; **every Maven 3 project still relies on the Super POM**.

## 5. Practice A — Minimal POM to Observe Inherited Values

Create a `super-pom-demo` directory with only a single `pom.xml` file:

~~~text
super-pom-demo/
└── pom.xml
~~~

Contents of the minimal `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.learning</groupId>
    <artifactId>super-pom-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
</project>
~~~

This is a valid POM for **inspecting the model**. It contains no Java classes, so it is not used to demonstrate an executable program; furthermore, because **no Java compiler configuration is specified**, you should not treat `mvn package` on this minimal POM as a guarantee of building Java 17 code.

Check the Maven/JDK currently in use in the terminal:

~~~bash
mvn --version
java -version
javac -version
~~~

Run inside the directory containing `pom.xml`:

~~~bash
mvn validate
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

`validate` checks basic project model validity; `help:effective-pom` writes the effective POM model to `effective-pom.xml`. This file is instructed to be created in the **current directory** thanks to `-Doutput=effective-pom.xml`; there is no need to assume that `target/` already exists.

Open the generated file and locate the following sections:

~~~text
<packaging>jar</packaging>
<repositories>
<pluginRepositories>
<build>
<directory>...
<outputDirectory>...
<sourceDirectory>...
<testSourceDirectory>...
<resources>
<testResources>
<reporting>
~~~

The displayed tags/paths may have **been interpolated into absolute paths** and will not look like the `${project.basedir}` variable syntax shown in Super POM documentation. Do not infer that a difference in displayed string means a difference in physical location.

Questions to answer after inspecting it:

1. Why does `packaging` have the value `jar` even though the source POM does not declare this tag?
2. Why do `build.directory` and `sourceDirectory` appear?
3. Where does Maven get the `central` URL?
4. Does the POM have a parent you declared? If not, why does the effective POM still contain so many fields?

**Do not edit `effective-pom.xml` to change project configuration.** It is a model output report that will be regenerated; the proper place to edit is the appropriate POM, parent, profile, or settings file.

## 6. Tracing Sources with the Verbose Effective POM

The Maven Help Plugin supports printing comments about the source location of elements:

~~~bash
mvn help:effective-pom -Dverbose=true -Doutput=effective-pom-verbose.xml
~~~

In the generated file, the plugin can insert XML comments describing the **origin of declaration** for each element (the current POM, parent, or model source) depending on the plugin version's capabilities. This is especially useful when a value such as `<directory>` or a plugin version was defined in a parent that the reader cannot immediately see.

For more reproducible results in CI, you can **pin the chosen Maven Help Plugin version** rather than relying on `help` prefix resolution. Example using the full coordinates:

~~~bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom-verbose.xml
~~~

Plugin version `3.5.2` is used as a concrete version example; downloading the plugin may require network access if it is not yet cached. When inspecting a project using an older Maven 3 release, verify a compatible Help Plugin version.

**Limitation:** Not every build behavior appears as a field with a source-identifying comment. Packaging lifecycle bindings, plugin parameters, user properties, and effects from Maven settings may need to be investigated through other channels. `help:effective-pom` is the **effective configuration model**, not a transcript of all Maven runtime activity.

## 7. Practice B — From Defaults to Explicit Java 17 Configuration

Now add a runnable Java class and compiler configuration to the same project. Directory tree:

~~~text
super-pom-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── learning/
                        └── App.java
~~~

**Replace the entire minimal `pom.xml` from step A** with the complete version:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.learning</groupId>
    <artifactId>super-pom-demo</artifactId>
    <version>1.0-SNAPSHOT</version>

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
        </plugins>
    </build>
</project>
~~~

**Why does this POM still omit source directories, `jar`, repositories, and all other plugins?** Defaults that remain appropriate continue to be handled by Maven through the Super POM, model, and bindings. The user only declares **what needs to be pinned**: release 17, UTF-8, and the compiler plugin version.

Create `src/main/java/org/example/learning/App.java`:

~~~java
package org.example.learning;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Super POM demo: " + (2 + 4));
    }
}
~~~

This is a standalone Java 17 program. The file name, package, and class name all match. Run:

~~~bash
mvn clean package
java -cp target/super-pom-demo-1.0-SNAPSHOT.jar org.example.learning.App
~~~

**Exact stdout of the second Java command:**

~~~text
Super POM demo: 6
~~~

The Maven command usually prints `BUILD SUCCESS` when the build succeeds; detailed logs may vary by plugin and environment. The JAR at `target/super-pom-demo-1.0-SNAPSHOT.jar` is the result of the default `packaging=jar` and `finalName`, while the bytecode contents are generated by the compiler goal running via lifecycle binding.

Do not use `java -jar` with this example: the POM has not configured a `Main-Class` attribute in the JAR manifest. `java -cp ... org.example.learning.App` is the appropriate way to run it.

If you want to compare the Java compiler directly with the JDK, you can try compiling manually in the project directory (without Maven):

~~~bash
javac --release 17 -d manual-classes src/main/java/org/example/learning/App.java
java -cp manual-classes org.example.learning.App
~~~

The stdout of the Java command is still:

~~~text
Super POM demo: 6
~~~

The `javac` command is a **manual compilation method** and does not prove that Maven passed the exact same arguments; to see how Maven actually invokes the compiler plugin, inspect the POM, the plugin version, and the `mvn -X compile` log. The `manual-classes` directory is not Maven's default `target/classes`.

## 8. Practice C — Deliberately Overriding a Default

Suppose you want Maven output inside `build-output` instead of `target`. In `pom.xml` from step B, **replace the old `<build>` section** with:

~~~xml
<build>
    <directory>build-output</directory>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
        </plugin>
    </plugins>
</build>
~~~

This is a **replacement XML snippet for the `<build>` tag**, not a standalone POM XML. Do not create two project-level `<build>` tags.

Then run:

~~~bash
mvn clean package
mvn help:evaluate -Dexpression=project.build.directory -q -DforceStdout
~~~

The value of `project.build.directory` will point to `build-output` in the project directory (possibly displayed as an absolute path). Other outputs, when still using `${project.build.directory}`, also change accordingly, for example:

~~~text
build-output/
├── classes/org/example/learning/App.class
└── super-pom-demo-1.0-SNAPSHOT.jar
~~~

The tree above remains a simplified illustration. Run the application from the **new** path:

~~~bash
java -cp build-output/super-pom-demo-1.0-SNAPSHOT.jar org.example.learning.App
~~~

**Stdout:**

~~~text
Super POM demo: 6
~~~

The old `target` from the previous step may still remain on disk because you changed `build.directory`. `mvn clean` under the new configuration cleans the **currently configured** output directory; it is not responsible for automatically scanning and deleting every historical build directory. If you need to remove the old `target`, verify that it only contains project outputs before removing it manually; do not delete blindly.

From this experiment, distinguish: the Super POM sets defaults, whereas the current POM can change them; values depending on `project.build.directory` follow the effective configuration.

## 9. Parent POM and Configuration Order: An Easily Verifiable Example

In real projects, a parent POM typically manages shared plugin versions and Java properties. Example **parent file** at `parent-demo/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.learning</groupId>
    <artifactId>learning-parent</artifactId>
    <version>1.0</version>
    <packaging>pom</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

**Child file** at `parent-demo/child/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.example.learning</groupId>
        <artifactId>learning-parent</artifactId>
        <version>1.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>child</artifactId>
    <packaging>jar</packaging>
</project>
~~~

The parent must have `packaging=pom`. The child does not declare its own `groupId`, `version`, or compiler properties, yet it can **inherit** them from the parent. Because the child uses `jar` packaging, the compiler goal is invoked by lifecycle binding, and the compiler plugin version can be picked up from the `pluginManagement` inherited from the parent. `pluginManagement` **manages configuration/versions**; it does not automatically cause every plugin in the list to run without a corresponding binding or usage declaration.

From `parent-demo/child`, try:

~~~bash
mvn help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn help:evaluate -Dexpression=project.version -q -DforceStdout
mvn help:evaluate -Dexpression=maven.compiler.release -q -DforceStdout
mvn help:effective-pom -Dverbose=true -Doutput=child-effective-pom.xml
~~~

The expected results for the three main values are, respectively:

~~~text
org.example.learning
1.0
17
~~~

These are **three values from three separate invocations**, not combined stdout from a single command. Each line may contain different log output if the environment or plugin does not use quiet mode as in the example.

If you add to the child POM:

~~~xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
~~~

then the Java release property declared by the child typically replaces the parent's `17` in the effective model, **but building requires a JDK that supports release 21**. This is only an **illustrative XML snippet** added at the child's `project` level; do not apply that change in the Java 17 example if your local JDK does not support it.

For a real project, components such as dependency management, plugin executions, resources, and certain XML structures are **merged** by key or specific rules rather than simply "overwriting the whole tag." When surprised, use the `effective-pom` of the specific module to inspect.

## 10. How Do Profiles, Properties, and the Command Line Affect Behavior?

The effective POM depends on the **Maven execution context**, not just file contents. Example of a profile in `pom.xml`:

~~~xml
<profiles>
    <profile>
        <id>ci</id>
        <properties>
            <build.label>ci-run</build.label>
        </properties>
    </profile>
</profiles>
~~~

This is a configuration snippet placed directly inside `<project>`, separate from `<build>`. When activated:

~~~bash
mvn -Pci help:evaluate -Dexpression=build.label -q -DforceStdout
~~~

The `build.label` value provided by the `ci` profile is:

~~~text
ci-run
~~~

If the profile is not activated and no other source declares that property, the value is undefined in the model. Saying "by default the project always has `build.label`" is incorrect.

### Property Interpolation

Maven supports several expression namespaces, such as:

- `${project.version}`: retrieves the version of the project model.
- `${project.basedir}`: the root directory path of the project.
- `${env.JAVA_HOME}`: value of the environment variable when accessed via the `env` prefix.
- `${java.home}`: Java system property of the JVM running Maven.
- `${my.property}`: property declared in `<properties>`/profiles or supplied via an appropriate mechanism.

Do not confuse a **property name** with a **model field**. For instance, `-Dproject.build.directory=xyz` is not a generally guaranteed way to override every `<build><directory>` field; Maven processes expressions, user properties, and plugin configurations according to their respective mechanisms. To change the build directory cleanly, configure `<build><directory>...</directory>` or a custom property that is properly referenced.

The flag `-Dkey=value` can supply a user property; `-Pprofile-id` activates a profile; `-s path/to/settings.xml` selects a user settings file instead of the default; Maven Wrapper `./mvnw` may select a different Maven version than the global `mvn` command. The **actual command invoked** is part of explaining the source of defaults.

### `settings.xml` Is Not a Parent POM

Two common settings locations are:

~~~text
<MAVEN_HOME>/conf/settings.xml
~/.m2/settings.xml
~~~

Depending on the installation, operating system, and how Maven is invoked, the actual paths may differ; these are the two typical locations for *global settings* and *user settings*. Settings can provide:

- `mirrors`, such as an internal proxy repository instead of connecting directly to Central.
- `proxies` for network connections.
- `servers` containing authentication credentials for repositories.
- `profiles`/`activeProfiles` with environment-specific properties and repositories.
- `localRepository` if not using the default cache location.

Use:

~~~bash
mvn help:effective-settings
mvn help:active-profiles
~~~

**Security warning:** `settings.xml` or the output of `effective-settings` may involve environment details and credentials; depending on the plugin/version, some values may be masked, but you should not assume all secrets are always handled safely. Do not upload files, debug logs, or outputs containing tokens/passwords to public places. Share only what has been reviewed and redacted of sensitive information.

## 11. When the Effective POM and Actual Behavior Differ

Suppose you run:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

and see `https://repo.maven.apache.org/maven2` under `repositories`. Yet the Maven log reports downloading dependencies from an internal mirror. There is no contradiction: **the POM model contains the logical repository**, while mirrors are applied at the repository resolution layer from settings.

Similarly, you might see compiler plugin configuration in `effective-pom.xml`, yet running `mvn package` fails with:

~~~text
release version 17 not supported
~~~

This error usually relates to the **executing JDK/compiler** not supporting `--release 17` or a compiler/toolchain configuration differing from expectations, rather than the Super POM "turning Java into version 17." Compare `mvn --version`, `javac -version`, the effective POM, and toolchains if configured.

Or `mvn package` produces a JAR even though the POM has no `maven-jar-plugin` in `<build><plugins>` due to **packaging bindings**. Conversely, declaring `pluginManagement` does not guarantee a goal will run unless there is a binding or an activated execution.

A systematic way to analyze:

~~~text
Unexpected value or behavior
        ↓
Read the current POM, <parent>, and profiles
        ↓
Inspect effective POM + verbose origins
        ↓
Inspect packaging and the goals actually executed in the logs
        ↓
Check effective settings, mirrors, Java/Maven versions
        ↓
Identify the right layer to fix, then re-run to verify
~~~

Do not immediately edit `~/.m2/repository` or delete the cache when you see an unfamiliar plugin version. First determine the source of resolution and that plugin version.

## 12. Essential Diagnostic Commands

| Command | Question Answered | Notes |
| --- | --- | --- |
| `mvn --version` | Which Maven and JVM are running the command? | Especially important with Maven Wrapper/IDE/CI. |
| `mvn help:effective-pom` | What does the merged POM model look like right now? | Inheritance, active profiles, and interpolation. |
| `mvn help:effective-pom -Dverbose=true` | Where do these declarations originate? | Origin comments depend on plugin version; does not replace logs. |
| `mvn help:evaluate -Dexpression=project.packaging -q -DforceStdout` | What is the effective packaging? | For a POM without declared packaging, typically yields `jar`. |
| `mvn help:evaluate -Dexpression=project.build.directory -q -DforceStdout` | What is the resolved output directory? | Typically `target` or an overridden path. |
| `mvn help:active-profiles` | Which profiles are active? | Profiles are a common cause of environment differences. |
| `mvn help:effective-settings` | How does Maven compute settings? | Do not share publicly before checking for sensitive data. |
| `mvn -X package` | Which goals does Maven execute and in what environment? | Verbose log; inspect errors and avoid exposing system info. |
| `mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Ddetail` | Which goals/parameters does the plugin provide? | May require Help Plugin or target plugin to be cached. |

If a `help` command fails offline, it may be because the Maven Help Plugin is not cached, proxy/mirror configuration is missing, or the repository is unreachable. This is not evidence that the project does not inherit the Super POM.

## 13. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Understanding / Verification |
| --- | --- | --- |
| "There is no `<parent>`, so the Super POM is not used." | Maven 3 incorporates the Super POM into the model implicitly. | Inspect the effective POM on a minimal project. |
| "Every default comes from the Super POM." | The model builder, packaging lifecycle, and plugins also have their own defaults. | Categorize the source before drawing conclusions. |
| "`modelVersion=4.0.0` means I am running Maven 4." | That is the POM XML model version. | Use `mvn --version`. |
| "A POM without `<packaging>` doesn't tell Maven what to build." | The model default is `jar`. | Run `help:evaluate` for `project.packaging`. |
| "Seeing `central` in the effective POM means Maven must connect directly to Central." | Mirrors/proxies in settings can redirect the actual endpoint. | Compare effective settings and resolution logs. |
| "`pluginManagement` makes all plugins run." | It manages configuration/versions; an appropriate binding or invocation is needed. | Check packaging, executions, and logs. |
| "Using JDK 17 means the compiler always builds Java 17 bytecode by default." | The Java target is determined by the compiler plugin/configuration/toolchain. | Declare `maven.compiler.release=17` and a compatible plugin. |
| "`mvn clean` deletes all files generated by every old configuration." | Clean applies to the current output directory and plugin config. | Verify the effective path before deleting files. |
| "Having `src/main/resources` always copies resources into every artifact." | The resources plugin/phase and packaging determine the artifact contents. | Check `target/classes` and JAR contents. |
| "Editing `effective-pom.xml` changes the build." | It is only an output for viewing the model. | Edit the proper POM/parent/profile/settings. |
| "The POM in the IDE matches the terminal, so results must be identical." | IDE, CLI, or CI may use different JDK/Maven/settings/profiles. | Record the exact environment and invocation. |
| "The same project must have the same plugin versions on every machine." | Super POM, Maven Core, parent, profiles, and version resolution may differ. | Pin critical plugin versions and check effective POM/logs. |

## 14. Self-Check Practice Exercises

Follow in order; no repositories outside the demo project are needed:

1. Create the minimal `super-pom-demo` POM in section 5; run `mvn validate` and `mvn help:effective-pom`. Record `packaging`, `repositories`, `build.directory`, and `sourceDirectory`.
2. Enable `-Dverbose=true` when running the Help Plugin; compare the values declared in the source POM file against those inherited from the model/inheritance.
3. Replace the POM as in section 7, create `App.java`, and run `mvn clean package` followed by `java -cp ... org.example.learning.App`. Verify the exact string `Super POM demo: 6`.
4. Change `build.directory` to `build-output`, run the build, and check the new JAR in the new directory. Explain why files in the old `target` do not necessarily disappear automatically.
5. Use `help:evaluate` to inspect `project.packaging` and `project.build.directory`. Name one value coming from model defaults and one value coming from a POM override.
6. Read the parent/child example in section 9 and explain why `maven.compiler.release` is inherited even though the child POM does not declare it directly.
7. If your environment uses a mirror, inspect the difference between the repository in the effective POM and the actual address in the logs (do not publish sensitive settings contents).
8. Answer: why should Java 17 be pinned intentionally? Why can `mvn package` produce a JAR without writing `jar:jar` in the POM? And why can the Super POM not replace information from `settings.xml`?

### Key Takeaways

**The Super POM provides baseline configuration** so many Maven projects can start with a very short POM. However, "Maven defaults" are the result of **multiple layers with distinct roles**: the POM model, inheritance chain, profiles, plugin/lifecycle bindings, settings, command invocation, and environment.

When behavior is unexpected, follow the principle: **find the effective value → identify its source → cross-check executed goals and environment → fix the right configuration layer**. `mvn help:effective-pom` is a central starting tool, not the sole answer for every discrepancy.

## Official Documentation

- Apache Maven — Introduction to the POM: https://maven.apache.org/guides/introduction/introduction-to-the-pom.html
- Apache Maven — POM Reference (Super POM, inheritance, packaging): https://maven.apache.org/pom.html
- Maven Help Plugin — `help:effective-pom`: https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html
- Maven Help Plugin — Usage: https://maven.apache.org/plugins/maven-help-plugin/usage.html
