# Project, Settings, and Environment (`env`) Properties in Maven

## 1. Goal: Understanding Where Maven Gets Its Values

When reading **pom.xml**, you frequently encounter expressions such as **${project.version}**, **${settings.localRepository}**, or **${env.JAVA_HOME}**. The **${...}** syntax references values in contexts where Maven supports interpolation. They let you reuse data from the project model, Maven configuration, or the running environment without retyping it repeatedly.

The three groups in this lesson come from different sources:

- **project.\***: retrieves values from the **Project Object Model (POM)** constructed by Maven for the module, including default values and values that may be inherited or affected by profiles.
- **settings.\***: retrieves values from the **effective Maven configuration** (settings), such as the local repository or offline status.
- **env.\***: retrieves **environment variables** of the OS process used to launch Maven; these are not custom properties defined in the POM.

There are also unprefixed properties such as **${build.stage}**, Java system properties like **${user.home}**, and **user properties** passed via **-Dkey=value** arguments. Distinguishing these types helps properly resolve "property not found" errors, wrong paths, differences between local and CI, and unintentionally overridden configurations.

**Key point:** not every file containing a **${...}** string is replaced by Maven. **pom.xml**, **settings.xml**, resource files, and Java source code have **different processing mechanisms**. To substitute placeholders in a resource during a build, **resource filtering** must be enabled.

## 2. Overview Table of Property Groups

| Group | Examples | Value Source | Purpose |
| --- | --- | --- | --- |
| **project.\*** | **${project.groupId}**, **${project.version}**, **${project.build.directory}** | Effective POM model of the module being built. | Reference coordinates, artifact name, build paths. |
| **settings.\*** | **${settings.localRepository}**, **${settings.offline}** | Effective Maven settings configuration. | Reference local repository, offline mode, and supported settings fields. |
| **env.\*** | **${env.JAVA_HOME}**, **${env.CI}** | Environment variables of the Maven process. | Use shell, CI info, and configured tool paths. |
| **Java system properties** | **${user.home}**, **${java.home}** | JVM/`System.getProperties()` properties of the Maven process. | User, Java runtime, and OS information. |
| **POM properties** | **${build.stage}**, **${maven.compiler.release}** | **<properties>** block in the effective POM/parent/profile. | Values named and managed by the project. |
| **User properties (-D)** | **-Dbuild.stage=ci** | Maven command-line arguments. | Customize a single build or CI configuration. |

For example, **${project.version}** is the **module's version** in the model, whereas **${java.version}** is not always just a default Java system property; many projects define **java.version** themselves in the POM to configure the compiler. For the Java runtime, **${java.home}** is a built-in system property; for the JVM version, use actual information from **java -version**, **mvn --version**, or the appropriate system expression such as **${java.version}** when inspecting the JVM property, but do not confuse it with a same-named POM key that a project may have defined separately.

## 3. `project.*`: Reading Data from the Project Object Model

Each Maven module has its own effective POM, built from the source POM, parent, Super POM, dependency/plugin management, and activated profiles. An expression of the form **${project.x}** references a matching single-valued field in that model.

Commonly used examples:

| Expression | Typical Meaning |
| --- | --- |
| **${project.groupId}** | The module's groupId; may be inherited from parent. |
| **${project.artifactId}** | The module's artifactId. |
| **${project.version}** | The module's effective version; may be inherited. |
| **${project.name}** | Display name if defined by the POM. |
| **${project.packaging}** | Packaging type, e.g., **jar** or **pom**. |
| **${project.basedir}** | Root directory of the module/POM being evaluated. |
| **${project.build.directory}** | Build output directory; typically the module's **target**. |
| **${project.build.outputDirectory}** | Output containing main classes/resources, typically **target/classes**. |
| **${project.build.finalName}** | Base name of the packaged artifact; by default usually combines artifactId and version. |
| **${project.build.sourceDirectory}** | Main source directory, default **src/main/java**. |

Suppose a POM has:

~~~xml
<groupId>vn.example</groupId>
<artifactId>property-demo</artifactId>
<version>1.0.0</version>
<packaging>jar</packaging>
~~~

then **${project.groupId} = vn.example**, **${project.artifactId} = property-demo**, and **${project.version} = 1.0.0** when the expressions are evaluated in an appropriate context. These XML snippets are **illustrative elements only**, not a complete POM; section 9 has a runnable example.

**The module's directory matters.** In a multi-module build, each child module can have its own artifactId/version or target path. **${project.basedir}** is not automatically the root directory of the entire repository. When running a build from the reactor, do not use an output directory of module A to assume paths for module B.

Maven also typically accepts the legacy alias **${pom.version}**, but you should prefer the **project.\*** form so the source name is clear and consistent.

### Project Fields Are Not Environment Variables

**${project.version}** is retrieved from the Maven model, not from an environment variable named **PROJECT_VERSION**. Creating an environment variable **PROJECT_VERSION** does not automatically change the POM version. If you want CI-friendly versioning or to change the version via a release process, use Maven-supported versioning mechanisms designed explicitly by the project; do not arbitrarily replace coordinate fields with an unguaranteed environment variable.

## 4. `settings.*`: Maven Configuration Outside the Project Source Code

Maven has a **settings.xml** configuration used for the machine/user/build system. With Maven 3.x you typically encounter:

- **Global settings**: **${maven.home}/conf/settings.xml** (the actual Maven installation location may vary).
- **User settings**: **${user.home}/.m2/settings.xml**.
- Alternative files can be selected with **-s** (override user settings) or **-gs** (override global settings).

When both exist, Maven merges the relevant configurations; **user settings generally take precedence** over global settings on conflicting items. Maven 4 adds some project-level settings management capabilities; consult the documentation for the version you are running when adopting new features.

**Minimal, standalone settings.xml example:**

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <localRepository>${user.home}/.m2/repository</localRepository>
    <offline>false</offline>
</settings>
~~~

In this file, **${user.home}** is interpolated from the Java system property. **localRepository** specifies where Maven stores downloaded or locally installed dependencies/plugins/artifacts; **offline** indicates whether Maven runs without accessing remote repositories.

Inside **pom.xml** or a supported plugin expression context, you can reference:

- **${settings.localRepository}**: the effective local repository location;
- **${settings.offline}**: the effective offline status.

**Do not equate settings with custom team-defined properties.** For instance, **${settings.localRepository}** is a field belonging to the settings model, whereas **${my.local.repo}** is a custom property if defined separately. Do not assume you can place any invented XML tag under **<settings>** and access it with **${settings.tag-name}**.

### Where Different Configurations Belong

| Location | Appropriate For |
| --- | --- |
| **pom.xml** | Project coordinates, dependencies, plugins, shareable build values. |
| **~/.m2/settings.xml** | Mirrors, proxies, server credentials, and machine/user info. |
| **CI's settings.xml** | Registry/repository configuration per CI infrastructure, provisioned securely. |
| **Environment variables** | Build process info and environment parameters supplied by OS/CI. |

Do not commit a settings file containing usernames, passwords, access tokens, or sensitive infrastructure details to a public repository. **settings.xml** does not replace the POM; the POM remains the project model that Maven builds.

## 5. `env.*`: Environment Variables of the Maven Process

The **${env.X}** expression reads the value of environment variable **X** as seen by the Maven process at startup. Examples:

- **${env.JAVA_HOME}**: the `JAVA_HOME` variable if set in the environment.
- **${env.PATH}**: the operating system's executable search path.
- **${env.CI}**: the CI variable set automatically by many CI services; **not guaranteed** on every machine.
- **${env.DEMO_STAGE}**: a user-created variable for the example.
- **${env.HOME}**: typically present on Linux/macOS; do not assume it always exists under that exact name on Windows.

**Shell variables and environment variables are not completely identical.** On Linux/macOS, a shell-local variable may **not be passed to child processes** unless exported:

~~~bash
DEMO_STAGE=qa
export DEMO_STAGE
mvn help:evaluate -Dexpression=env.DEMO_STAGE -q -DforceStdout
~~~

Once the variable is exported as above and the Maven Help Plugin supports the specified options, the expression evaluates to **qa**. You can write it concisely:

~~~bash
export DEMO_STAGE=qa
mvn help:evaluate -Dexpression=env.DEMO_STAGE -q -DforceStdout
~~~

In Windows PowerShell:

~~~powershell
$env:DEMO_STAGE = 'qa'
mvn help:evaluate -Dexpression=env.DEMO_STAGE -q -DforceStdout
~~~

In Command Prompt (cmd.exe):

~~~bat
set "DEMO_STAGE=qa"
mvn help:evaluate -Dexpression=env.DEMO_STAGE -q -DforceStdout
~~~

These commands only set the variable for the current shell/process. How to set variables permanently or in a CI pipeline depends on the operating system and CI provider.

**Case sensitivity note:** Maven's property access syntax is case-sensitive. On Windows, even though environment variable names are treated case-insensitively by the shell, Maven normalizes `env` property names to uppercase for consistency. Therefore prefer **${env.PATH}** over **${env.Path}**. On POSIX environments, environment variables are inherently case-sensitive; **DEMO_STAGE** differs from **demo_stage**.

**Not every common variable exists by default.** `JAVA_HOME` might not be set even when **java** runs via `PATH`. If a path is required, check and fail early in the script/CI rather than letting Maven proceed with an unresolved placeholder.

## 6. POM Properties, Java System Properties, and `-D` Arguments

In the POM, a project can declare custom-named values in **<properties>**:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <build.stage>local</build.stage>
</properties>
~~~

You can then use **${build.stage}** in POM/plugin configuration sections that support property interpolation, or in resources with filtering enabled. These properties are **Maven build configuration data**, and do not automatically appear as Java environment variables or Java system properties of the program run after the build.

**Java System Properties** include keys such as:

- **${user.home}**: home directory of the user running Maven's JVM.
- **${java.home}**: Java runtime directory that the JVM is using.
- **${os.name}**: operating system name according to the JVM.

They differ from environment variables: **${user.home}** does not mean every machine has **${env.HOME}**; **${java.home}** is also not always identical to **${env.JAVA_HOME}** because `JAVA_HOME` usually points to the JDK root, while `java.home` is the JVM's runtime location.

A **user property** can be passed to Maven via **-D**:

~~~bash
mvn -Dbuild.stage=ci clean package
~~~

With standard resource filtering, **-Dbuild.stage=ci** takes higher precedence than **<build.stage>local</build.stage>** in the POM for that custom key. This is useful when CI needs to change the stage of a build without editing the POM. **Do not overgeneralize that an arbitrary `-D` will override every project field**: expressions like **project.version** and model fields have their own mechanisms; use Maven-supported techniques when changing project coordinates.

Also distinguish **-D** as a Maven argument from JVM configuration: e.g., **mvn -Dbuild.stage=ci ...** passes a user property to Maven; whereas **java -Dbuild.stage=ci ...** sets a System property on the invoked Java JVM. The two can interact in certain plugins, but **they are not automatically the same thing**.

## 7. Context-Limited Interpolation: POM, Settings, Resources, and Java

Even though they share the **${...}** syntax, Maven does not process them the same way everywhere.

| Where the Expression Is Placed | How Maven Processes It |
| --- | --- |
| **pom.xml** | Maven supports property interpolation in appropriate parts of the model and plugin configuration; **project**, **settings**, **env**, system, and user/POM properties depending on context. |
| **settings.xml** | Interpolates **Java system properties** and **env.\***. **Properties defined in settings profiles are not used to interpolate `settings.xml` itself**. |
| **src/main/resources/...** | Normally copied resources **do not automatically interpolate**. Tokens are replaced only when resource filtering is enabled and processed by the plugin. |
| **Java source (.java)** | The Java compiler **does not replace** the string **${project.version}** just because Maven is running. Requires code generation, controlled filtering, or passing values at runtime by design. |
| **Shell commands** | Shells use their own syntax (**$VAR**, **$env:VAR**, **%VAR%**); **${env.X}** is Maven syntax, not universal shell syntax. |
| **Filenames / logs / plugin parameters** | Only expressions in positions supported by Maven/plugins are resolved; check the actual plugin configuration. |

**Common mistake:** placing **${project.version}** in **src/main/resources/build-info.properties** and running **mvn package**, without enabling filtering in the POM. The file ending up in **target/classes** or the JAR may still contain the literal **${project.version}**; Java can read that string but **does not know how to substitute it for you**.

In **settings.xml**, you also should not write **${project.version}** to construct a repository path: settings are processed at a separate stage, and Maven documentation only guarantees interpolation of **system properties** and **environment variables** there. Likewise, a property provided by a settings profile can be injected into the POM once the profile is active, but cannot be used to self-reference and interpolate other fields within the same settings file.

If a value is missing or unresolved, handling depends on the location and plugin. The literal token might remain, the plugin might reject the configuration, or the build might fail. **Do not rely on unresolved placeholder behavior as a default value.**

## 8. Practice Reading Each Property Group with Maven Help Plugin

The Maven Help Plugin provides the **help:evaluate** goal to evaluate expressions. The examples use the **mvn** command for a machine with Maven installed. If the project has a Maven Wrapper, substitute **./mvnw** on Linux/macOS or **.\mvnw.cmd** in PowerShell.

Run from the directory containing the POM:

~~~bash
mvn help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn help:evaluate -Dexpression=project.version -q -DforceStdout
mvn help:evaluate -Dexpression=project.build.directory -q -DforceStdout
~~~

For the demo in section 9, the first three expressions return **vn.example**, **property-demo**, and **1.0.0** respectively. The build path depends on the actual module and machine, so there is **no fixed stdout** to copy.

Checking the settings model and system properties:

~~~bash
mvn help:evaluate -Dexpression=settings.localRepository -q -DforceStdout
mvn help:evaluate -Dexpression=settings.offline -q -DforceStdout
mvn help:evaluate -Dexpression=user.home -q -DforceStdout
mvn help:evaluate -Dexpression=java.home -q -DforceStdout
~~~

To test `env`, first **set the variable in the same shell**:

~~~bash
export DEMO_STAGE=qa
mvn help:evaluate -Dexpression=env.DEMO_STAGE -q -DforceStdout
~~~

**-Dexpression** only takes the inner part, such as **project.version** — **do not** include the **${...}** delimiters. The **-q -DforceStdout** flags help output a clean value in Maven Help Plugin versions that support them.

To understand parent/profiles, use:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
mvn help:active-profiles
~~~

To see the **effective settings** after merging user/global settings:

~~~bash
mvn help:effective-settings
~~~

**Security warning:** settings and environment may contain internal paths or sensitive information. Do not post full **help:system**, **help:effective-settings**, or CI debug log output to public channels without inspecting and stripping secrets. Some tools have password masking mechanisms, but you should not treat that as a guarantee that other data is safe.

## 9. Runnable Java 17 Sample Project: Project Properties and Resource Filtering

This example clearly demonstrates one value coming from **project.\*** and one value set by the POM or a **-D** argument. Environment variables and settings will be tested additionally with the commands in sections 10 and 11.

Create the structure:

~~~text
property-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── vn/example/props/Main.java
        └── resources/
            └── build-info.properties
~~~

### 9.1. pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>property-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <build.stage>local</build.stage>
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
</project>
~~~

Here **maven-resources-plugin** processes the project's resources, and **filtering=true** enables token replacement in text files. **maven-compiler-plugin** compiles Java targeting release 17. **maven-jar-plugin** packages the JAR. This is a runnable sample project when Maven can download the plugins and the JDK meets the requirements.

### 9.2. src/main/resources/build-info.properties

~~~properties
artifact.id=${project.artifactId}
artifact.version=${project.version}
build.stage=${build.stage}
~~~

Without filtering enabled, the three values after the **=** sign would remain placeholders. With the POM in section 9.1, Maven filters the resource into **target/classes/build-info.properties**, containing:

~~~properties
artifact.id=property-demo
artifact.version=1.0.0
build.stage=local
~~~

### 9.3. src/main/java/vn/example/props/Main.java

~~~java
package vn.example.props;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        Properties properties = new Properties();

        try (InputStream stream =
                 Main.class.getResourceAsStream("/build-info.properties")) {
            if (stream == null) {
                throw new IOException("Missing build-info.properties");
            }
            properties.load(stream);
        }

        System.out.println("artifact.id=" + properties.getProperty("artifact.id"));
        System.out.println("artifact.version=" + properties.getProperty("artifact.version"));
        System.out.println("build.stage=" + properties.getProperty("build.stage"));
    }
}
~~~

The **Main** class does not read **pom.xml** itself. It reads the **resource already filtered by Maven and included in the JAR** from the classpath. Because the sample values only contain ASCII characters, using **Properties.load(InputStream)** for this properties file encounters no character encoding issues; if an actual resource contains Unicode, consider appropriate encoding and reading APIs.

### 9.4. Build and Run

From the **property-demo** root directory:

~~~bash
mvn -B clean package
java -cp target/property-demo-1.0.0.jar vn.example.props.Main
~~~

**Exact stdout of the second Java command alone**:

~~~text
artifact.id=property-demo
artifact.version=1.0.0
build.stage=local
~~~

Now let CI set a different stage value using a **user property**:

~~~bash
mvn -B -Dbuild.stage=ci clean package
java -cp target/property-demo-1.0.0.jar vn.example.props.Main
~~~

**Stdout of the Java command alone after this build**:

~~~text
artifact.id=property-demo
artifact.version=1.0.0
build.stage=ci
~~~

The reason is that resource filtering picks up **build.stage** from **-Dbuild.stage=ci** instead of the POM's default **local**. **project.artifactId** and **project.version** remain unchanged. The POM does not configure **Main-Class** in the manifest, so the example uses **java -cp ... vn.example.props.Main**, not **java -jar**.

## 10. Connecting `env.*` to the Hands-On Example

Suppose the CI system provides the environment variable **DEMO_STAGE=qa**. There are two approaches, and their differences must be clearly understood.

**Approach A — explicitly pass the environment variable into a user property (easy to control):**

Linux/macOS:

~~~bash
export DEMO_STAGE=qa
mvn -B "-Dbuild.stage=$DEMO_STAGE" clean package
java -cp target/property-demo-1.0.0.jar vn.example.props.Main
~~~

Windows PowerShell:

~~~powershell
$env:DEMO_STAGE = 'qa'
mvn "-Dbuild.stage=$env:DEMO_STAGE" -B clean package
java -cp target/property-demo-1.0.0.jar vn.example.props.Main
~~~

Windows Command Prompt:

~~~bat
set "DEMO_STAGE=qa"
mvn -B -Dbuild.stage=%DEMO_STAGE% clean package
java -cp target/property-demo-1.0.0.jar vn.example.props.Main
~~~

In all three examples, if the variable is set as shown and the build succeeds, **the last line of Java stdout is `build.stage=qa`**. The shell expands the variable and passes the **-Dbuild.stage=qa** argument to Maven. **This is an explicit handoff**, not Maven automatically inferring **build.stage** from **DEMO_STAGE**.

**Approach B — directly reference `env` in a Maven configuration:**

~~~xml
<properties>
    <build.stage>${env.DEMO_STAGE}</build.stage>
</properties>
~~~

This is only a **POM snippet replacing the `build.stage` declaration**, not a complete POM. Maven can interpolate the environment variable when processing this property. **Drawback:** if **DEMO_STAGE** does not exist, the value may remain unresolved, resulting in the resource containing a placeholder or a plugin rejecting the value depending on context. Therefore, for builds that must run reliably on every machine, it is usually better for the POM to have a default **local** and for CI to explicitly pass **-Dbuild.stage=...**.

Do not create different POMs for two operating systems just to pick variable names. Standardize on a single canonical name (e.g., **DEMO_STAGE**) and verify both local and CI before building.

## 11. Properties from Profiles in `settings.xml`: Useful but Limited

An **activated profile in settings.xml** can supply custom properties for the POM to use. This is often used for machine/user-specific values, such as a repository branch or locally installed tool path.

Example standalone **custom-settings.xml** content for illustration:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <profiles>
        <profile>
            <id>local-channel</id>
            <properties>
                <release.channel>internal</release.channel>
            </properties>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>local-channel</activeProfile>
    </activeProfiles>
</settings>
~~~

When Maven uses this settings file, the **local-channel** profile is active and the **release.channel** property can be brought into the property space during POM interpolation. A plugin in the POM can reference **${release.channel}** if the design requires it.

Verify without editing the POM:

~~~bash
mvn -s custom-settings.xml help:active-profiles
mvn -s custom-settings.xml help:evaluate -Dexpression=release.channel -q -DforceStdout
~~~

With the profile active as in the example, the **release.channel** expression evaluates to **internal** in an appropriate context.

**An easily overlooked limitation:** even though **release.channel** is provided to the POM, **you cannot use ${release.channel} to interpolate other fields within settings.xml itself**. The Maven Settings Reference states that properties defined in settings profiles are not used to interpolate the settings file. To set a path in `settings.xml` with a placeholder, prefer system properties like **${user.home}** or environment properties like **${env.MAVEN_REPO}** (provided that variable already exists).

**Difference between the two naming styles:**

- **${settings.localRepository}**: reads a field belonging to the settings model.
- **${release.channel}**: reads a custom property injected into the POM by an activated settings profile.
- **${settings.release.channel}**: is **not** automatically a way to read the custom property in the example above.

If a value directly impacts artifact reproducibility or critical application behavior, consider placing the policy in the POM/parent and passing CI values transparently rather than depending entirely on each individual's settings.

## 12. Inheritance, Profiles, and Value Precedence

When a property name is defined in multiple places, you must look at the **context** and **processing step** rather than memorizing a single absolute precedence rule for every expression.

**In standard resource filtering**, a command-line **-D** property takes higher precedence than a same-named POM property. The Maven Resources Plugin can also use system properties and filter files, with specific precedence order per plugin documentation.

**In the POM**: the model after inheritance may receive properties from the parent, and then child/profiles provide the effective value. Maven documentation explains that interpolation happens after inheritance: if the parent references a variable that the child redefines, the child's value may be the one applied in the final model.

**In settings**: global/user settings are merged, with user settings usually taking precedence in conflicting fields, though how individual elements like mirrors, servers, and profiles merge should not be guessed just by looking at two separate files.

**With env.\***: values come from the Maven process's environment, not automatically from a project property of the same name. Using **${env.DEMO_STAGE}** differs from **${DEMO_STAGE}** and differs from **${build.stage}**.

**With project.\***: fields belonging to the Maven model are evaluated via project mechanisms; do not assume **-Dproject.version=...** will validly alter the published artifact version.

To trace the final value, use **help:evaluate**, **help:effective-pom**, **help:effective-settings**, **help:active-profiles**, and read the corresponding Maven logs. In CI, run with the same POM, Maven/JDK, and profiles as the target environment.

## 13. Common Errors and How to Diagnose Them

### 13.1. Placeholder Not Replaced in Resource

**Symptom:** **target/classes/build-info.properties** still reads **${project.version}**.

**Common causes:** resource filtering is not enabled, the file is not inside a resource directory processed by the plugin, wrong token syntax, or property does not exist.

**How to check:** verify **<filtering>true</filtering>** in the resource configuration, run **mvn clean process-resources**, inspect the generated file in **target/classes**. Do not edit files directly inside `target`, as Maven will overwrite them on the next build.

### 13.2. `env` Expression Has No Value on CI or Windows

**Symptom:** **${env.DEMO_STAGE}** is not resolved.

**Check:** whether the variable was exported/declared in the **exact process running Maven**; on Windows, use the uppercase-normalized `env` property name. Verify **${env.DEMO_STAGE}** using the Maven Help Plugin. A variable in terminal A is not automatically present in terminal B, a container, an IDE, or a CI runner.

### 13.3. Confusing `user.home` with `HOME`/`JAVA_HOME`

**Symptom:** local repository or tool path differs from expectations.

**Check:** **${user.home}** and **${java.home}** come from the JVM, versus **${env.HOME}** or **${env.JAVA_HOME}** supplied by the shell. They can differ; do not manually concatenate paths if Maven already provides an appropriate expression.

### 13.4. Using a Property in `settings.xml` That Maven Does Not Understand

**Symptom:** writing **${project.version}** or **${release.channel}** in `settings.xml` and the value is not interpolated.

**Explanation:** `settings.xml` only supports interpolating system properties and environment variables per the Settings Reference documentation. A property defined by a settings profile can be used in the POM after activation, **not** to interpolate settings itself.

### 13.5. Using `-D` Does Not Change the Result as Expected

**Check:** whether the key passed via **-D** matches the exact custom property name in the POM/resource, whether the shell script expands/escapes the argument properly, and whether the plugin consumes that user property. Distinguish **${build.stage}** from **${project.version}** or a custom plugin parameter.

### 13.6. Profile Behaves Differently Between Local and CI

**Check:** **mvn help:active-profiles**, **-P** arguments, profile activation conditions, user/global settings, and settings file passed via **-s**. Compare the effective POM of the two environments **after stripping sensitive data**.

### 13.7. Java Compilation Succeeds but Program Does Not See Property

**Cause:** Maven properties do not automatically turn into Java system properties or environment variables of the program. If runtime reading is needed, actively place configuration into a filtered resource, pass **java -D...**, runtime environment variables, or an application config mechanism. The example in section 9 chooses resource filtering.

### 13.8. Accidentally Filtering Images or Binary Files

**Symptom:** images, archives, or certificates are corrupted after a build.

**Cause:** enabling filtering for all resources, including binary files. The Maven Resources Plugin has binary extension exclusion mechanisms, but broad configurations still easily cause errors. Separate text files needing filtering from binary files; do not put credentials into packaged resources.

### 13.9. Discrepancy Between POM and Actual Value Used

**How to check:** parent, profiles, filter files, **-D**, effective settings, system properties, and `env`. Run **help:evaluate** with the specific expression and compare against the filtered resource result rather than guessing from a single POM snippet.

## 14. Security and Reproducibility

Property expressions aid reuse, but can easily lead to leaks:

- **Do not write secrets into the POM**, resource files packaged into JARs, plugin logs, or **help:system** output.
- **Do not log the entire environment** in CI when tokens/passwords exist. An environment variable does not become safe merely because it is not in a file.
- **Do not treat `settings.xml` as an application config store by default.** Settings fit Maven infrastructure such as mirrors, repository credentials, proxies; business configuration needs an appropriate application mechanism.
- **Do not let the build depend on hard-to-reproduce personal properties** without documentation or validation. There should be safe defaults, explicit CI requirements, or a validation step.
- **Pin Maven/JDK/plugin versions** appropriately when consistency matters. Two machines reading the same POM with different Maven/JDK, profiles, settings, or environment can still yield different build results.
- **Do not use resource filtering indiscriminately** for secret configurations or binary files. Filtered values can end up in **target/** and published artifacts.

You can verify after a build that the JAR file contains the expected **build-info.properties** and **does not contain** credentials, tokens, or CI-only data. If secrets are needed at runtime, use the deployment environment's secret management mechanism instead of baking them into the artifact.

## 15. Checklist When Reading a Maven Expression

When you encounter a **${...}** token, ask yourself:

1. **What is the prefix?** **project**, **settings**, **env**, system property, or custom property?
2. **Where is the expression located?** POM, plugin configuration, `settings.xml`, resource with filtering enabled, or a plain Java string?
3. **Where does the actual value come from?** POM/parent, user settings, shell/CI, JVM, profile, or **-D** argument?
4. **Is the value present in the right environment?** Check module, user, Maven/JDK, active profiles, and exported variables.
5. **Is there an actual interpolation/filtering step?** If not, the placeholder is just plain text.
6. **Is there sensitive data or a difference between local and CI?** Avoid logging/packaging secrets; verify with specific evaluation commands.
7. **If the value is missing, what is the desired behavior?** Set a safe default or explicitly fail the build; do not rely on unreplaced tokens.

**Remember:** **${project.*}** refers to the **Maven project/module**, **${settings.*}** refers to the **effective Maven configuration**, and **${env.*}** refers to the **environment of the process running Maven**. These three sources all serve build configuration but are not interchangeable. When you know the source, context, and interpolation mechanism, debugging a POM becomes verifiable rather than guesswork.

### Official References

- [Apache Maven — Introduction to the POM, Project Interpolation and Variables](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Example: Injecting POM Properties via Settings](https://maven.apache.org/examples/injecting-properties-via-settings.html)
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Apache Maven — Guide to Filtering Resources](https://maven.apache.org/guides/mini/guide-filtering-resources.html)
- [Maven Help Plugin — Usage](https://maven.apache.org/plugins/maven-help-plugin/usage.html)
