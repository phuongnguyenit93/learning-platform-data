# What Is a Profile and When Are Build Configuration Variants Needed in Maven?

## 1. Concept of a Profile and Its Purpose

A **Maven Build Profile** is a named set of configurations activated by Maven on demand or based on conditions. When a profile is activated, its configurations are merged into the **effective POM**, thereby affecting how Maven resolves dependencies, executes plugins, processes resources, compiles, tests, or packages.

A POM can contain multiple profiles such as **dev**, **prod**, **integration-tests**, or **quality**. They are not separate projects: it is still the same Maven project, but **with build configuration variants**.

Three concepts need to be separated:

- **Lifecycle/phase**: Maven's order of work, such as validate, compile, test, package, verify.
- **Plugin goal**: the actual action, for example compiler:compile or resources:resources.
- **Profile**: the selection of configuration that takes effect when running those lifecycles/goals.

For example, a **prod** profile might set a property for the Maven Resources Plugin; if no plugin or resource uses that property, selecting this profile does not automatically change the output. A profile **does not automatically mean deploying to production**. Deployment is a separate task with its own pipeline, permissions, and deployment targets.

**When is a profile needed?** When the same base source/POM must produce reasonably distinct and controlled build outputs: enabling a check plugin only in a specific job, generating a different set of resources, choosing an appropriate generator, adding integration checks, or handling significant JDK/OS differences.

**When is it not needed?** If an application only needs a different database URL, token, log level, or worker count at *runtime*, it is usually better to manage runtime configuration. Building an immutable artifact once and deploying it to multiple places is generally easier to control than producing different JARs just to change an endpoint.

## 2. How Is a Profile Declared?

In **pom.xml**, profiles reside inside the **<profiles>** element. Each **<profile>** has an **<id>** as its identifier, and may contain **<activation>** and allowed configuration sections.

Example (a POM fragment, which must be placed inside **<project>**):

~~~xml
<profiles>
    <profile>
        <id>dev</id>
        <properties>
            <build.mode>development</build.mode>
        </properties>
    </profile>
    <profile>
        <id>prod</id>
        <properties>
            <build.mode>production</build.mode>
        </properties>
    </profile>
</profiles>
~~~

Select a profile using the Maven **-P** option:

~~~bash
mvn -Pdev clean package
mvn -Pprod clean package
~~~

When **dev** is active, the **build.mode** property is provided with the value **development**. When **prod** is active, the value is **production**. The configuration is actually used by plugins during the build process; a Java program cannot automatically read a Maven property value just because the POM declares it.

Elements commonly declared in a POM profile:

| Element | Meaning when profile is active |
| --- | --- |
| **id** | Profile name for selection/observation |
| **activation** | Condition for automatic activation |
| **properties** | Add or override project properties |
| **dependencies** | Add dependencies when needed |
| **dependencyManagement** | Manage version/scope/exclusions for dependencies |
| **build** | Adjust resources, plugins, executions, and supporting build sections |
| **repositories** | Add artifact resolution sources |
| **pluginRepositories** | Add Maven plugin download sources |
| **reporting** | Modify reporting configuration within the supported model scope |

**Do not arbitrarily place the entire project structure inside a profile.** Profiles support a subset of the POM; for example, module aggregation structure and artifact coordinates should not be treated as fields to be changed directly inside a profile arbitrarily.

## 3. Three Places to Define Profiles

### 3.1. Project POM: pom.xml

Profiles declared directly in **pom.xml** are stored with the source code in version control. This is the right place for **build-meaningful** differences that both teammates and CI need to see.

Examples:
- Choosing resource filtering behavior for a specific build environment.
- Enabling tests/plugin checks that are unnecessary in the local feedback loop.
- Adding a goal to generate code when the corresponding generator/tool is available.

### 3.2. User settings: ~/.m2/settings.xml

User profiles in **settings.xml** have a different scope and capability than POM profiles. They are best suited for machine/user-dependent information, such as **repository**, **pluginRepository**, and **properties** as permitted by Maven settings.

**Settings profiles do not support arbitrary build/plugins or dependencies like POM profiles.** Sections such as servers, mirrors, proxies, and credentials also have their own settings structure; do not turn them into child elements of a POM profile.

### 3.3. Maven installation settings

Global Maven settings are typically located in the **conf/settings.xml** directory of the Maven distribution. Profiles there may apply according to system/CI policy. They can cause builds to differ between a personal machine and a runner even if the Git POM is identical.

| Declaration location | Advantages | Risks |
| --- | --- | --- |
| **pom.xml** | Easy to share, version-controlled, easy to review | Can make the POM complex |
| **~/.m2/settings.xml** | Suitable for developer/CI-specific configuration | Builds differ across machines if unmanaged |
| **Global settings** | Machine/Maven installation-level configuration | Prone to implicit state, hard to reproduce if undocumented |

**Do not store secrets in pom.xml or filtered resources.** Repository credentials should be managed via settings.xml or a CI secret manager, with appropriate access controls and redaction mechanisms.

## 4. Ways to Activate a Profile

### 4.1. Explicit activation using Maven -P

~~~bash
mvn -Pdev test
mvn -Pprod clean package
mvn -Pprod,quality verify
~~~

**-P** takes profile IDs; multiple profiles can be selected using a comma-separated list. If multiple active profiles write to the same property, Maven follows merge rules; do not assume that placing a profile last in the **-P** list automatically gives it higher precedence.

For CI, using **-P** is usually easier to audit than implicit machine conditions. Use **help:active-profiles** to verify which profiles are actually selected; different Maven versions may handle nonexistent profile IDs differently.

### 4.2. activeByDefault

~~~xml
<profile>
    <id>dev</id>
    <activation>
        <activeByDefault>true</activeByDefault>
    </activation>
    <properties>
        <build.mode>development</build.mode>
    </properties>
</profile>
~~~

**activeByDefault** means the profile can be active when no other profile is activated in the **same POM** through the applicable mechanisms. When another profile in that POM is activated, the activeByDefault profile in that POM is **deactivated**. This is an easy point to overlook when adding a new profile such as **quality** later.

Do not use activeByDefault as the sole safeguard for production releases: as configurations across multiple profiles in the same POM grow complex, the default can easily lose effect.

### 4.3. Property-based activation

~~~xml
<profile>
    <id>quality</id>
    <activation>
        <property>
            <name>runQuality</name>
            <value>true</value>
        </property>
    </activation>
    <properties>
        <quality.level>strict</quality.level>
    </properties>
</profile>
~~~

The command:

~~~bash
mvn -DrunQuality=true verify
~~~

matches the activation condition. However, **quality.level=strict** is only a property; to actually run quality checks, a plugin goal must read the property or an execution must be activated by the profile.

### 4.4. JDK-based activation

~~~xml
<activation>
    <jdk>[17,)</jdk>
</activation>
~~~

This condition is based on the JDK used **to run Maven**, not necessarily the target bytecode. Set **maven.compiler.release** or configure the Compiler Plugin/Toolchains appropriately if artifacts must be compiled for a fixed Java version.

### 4.5. OS-based activation

~~~xml
<activation>
    <os>
        <family>windows</family>
    </os>
</activation>
~~~

Use this only when a tool genuinely needs OS-specific paths/tools. Otherwise, differing outputs between a Windows laptop and Linux CI undermine reproducibility.

### 4.6. File-presence activation

~~~xml
<activation>
    <file>
        <exists>local-build-marker.txt</exists>
    </file>
</activation>
~~~

This can be used to select local tooling, but if an untracked file happens to exist on one machine, a developer may get a different build from CI without realizing it.

### 4.7. Activation via settings.xml

Profiles in settings can be listed under **activeProfiles**:

~~~xml
<activeProfiles>
    <activeProfile>corporate-repo</activeProfile>
</activeProfiles>
~~~

This is a **settings.xml fragment**, not an element of pom.xml. When using this mechanism, verify that the profile is defined in the right place and that the settings file is actually being used by Maven.

## 5. Practical Cases Where Build Variants Add Value

| Scenario | What can a profile do? | Boundary |
| --- | --- | --- |
| Demo and release need different metadata/resources | Set a property to filter a text resource | Artifacts differ, so variants must be distinguished |
| CI requires additional static checks | Activate a check plugin execution | If checks are mandatory, ensure CI cannot skip them |
| Running integration tests requires extra services/containers | Enable plugin configuration for the verify phase | Do not use profiles to replace unit tests |
| OS requires specific tools | Adjust OS-appropriate plugins/tools | Avoid machine dependencies just to make the build work |
| Need to generate Java from a schema for one packaging type | Enable generator and register source root | Generated sources must be ready before compile |
| Only corporate network has a private repository | Enable profile in settings | Do not store tokens/passwords in Git |
| Optional documentation/site build | Add report plugin or specialized execution | Not a reason to duplicate the entire POM |
| A runtime parameter differs per server | Usually **no** Maven profile needed | Prefer environment/runtime config |

Each profile should have a **specific purpose** and **verifiable differences**. If a project has ten profiles and nobody knows which ones CI uses, that design is harder to maintain than a POM with a clear common baseline and a few focused profiles.

## 6. Standalone Java 17 Example: Building dev and prod from the Same Source Code

This example demonstrates a profile **changing the packaged data** via the Maven Resources Plugin. Java code reads the filtered resource from the JAR. With a real setup, it can run on Maven 3.9+ and JDK 17+ once plugins/dependencies can be downloaded from a repository.

### 6.1. Project Structure

~~~text
profile-build-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/com/example/profile/App.java
    │   └── resources/build-info.properties
    └── test/
        └── java/com/example/profile/AppTest.java
~~~

### 6.2. pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>profile-build-demo</artifactId>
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
                <includes>
                    <include>build-info.properties</include>
                </includes>
                <filtering>true</filtering>
            </resource>
        </resources>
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
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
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
            <id>dev</id>
            <activation>
                <activeByDefault>true</activeByDefault>
            </activation>
            <properties>
                <build.mode>development</build.mode>
            </properties>
        </profile>
        <profile>
            <id>prod</id>
            <properties>
                <build.mode>production</build.mode>
            </properties>
        </profile>
    </profiles>
</project>
~~~

**Reading the POM:**

1. The **groupId:artifactId:version** of both builds remains **com.example:profile-build-demo:1.0.0**.
2. **maven.compiler.release=17** keeps compilation targeting Java 17 regardless of whether dev or prod is selected.
3. **junit-jupiter** is in test scope and does not become a runtime dependency of the regular JAR.
4. **build/resources** filters the text file **build-info.properties** rather than arbitrarily filtering binary files.
5. **dev** has activeByDefault, so when no other profile from the same POM is selected in the example, the property is **build.mode=development**.
6. **prod** is activated with -Pprod and provides **build.mode=production**, while deactivating dev's activeByDefault.
7. Core build plugins have pinned versions so the example is more stable; the final JAR does not automatically include a Main-Class manifest entry.

### 6.3. Filtered Resource

Create **src/main/resources/build-info.properties** with the **exact content**:

~~~properties
mode=${build.mode}
~~~

In the Maven Resources Plugin, **filtering=true** replaces placeholders of the form **${...}** (Maven syntax with a dollar sign before curly braces) with the corresponding property. In the actual file just shown, the placeholder is **${build.mode}** and is replaced by the profile during the build.

After the dev build, the output resource under **target/classes/build-info.properties** is:

~~~properties
mode=development
~~~

After the prod build:

~~~properties
mode=production
~~~

**Only the source file keeps the placeholder; the file in target/classes/JAR contains the filtered value.** If filtering is not enabled, the placeholder remains untouched. For images or binary files, filtering should not be enabled as it can corrupt their contents.

### 6.4. Java 17 Reading the Value from the Classpath

Create **src/main/java/com/example/profile/App.java**:

~~~java
package com.example.profile;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static String mode() {
        try (InputStream input =
                App.class.getResourceAsStream("/build-info.properties")) {
            if (input == null) {
                throw new IllegalStateException("Missing /build-info.properties");
            }

            Properties properties = new Properties();
            properties.load(input);
            return properties.getProperty("mode", "missing");
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }

    public static void main(String[] args) {
        System.out.println("Mode: " + mode());
    }
}
~~~

**Class.getResourceAsStream("/build-info.properties")** loads data from the classpath root. The code uses standard Java and requires no external libraries at runtime. Properties.load(InputStream) uses Java Properties encoding rules, though the example only contains ASCII so no character encoding issues arise.

### 6.5. JUnit Test for Both Variants

Create **src/test/java/com/example/profile/AppTest.java**:

~~~java
package com.example.profile;

import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class AppTest {

    @Test
    void supportedBuildMode() {
        assertTrue(
                Set.of("development", "production").contains(App.mode()),
                "Unrecognized mode in packaged resource"
        );
    }
}
~~~

The test accepts both valid values so it can be shared between dev and prod. It does not guarantee that a release job actually selected prod; verifying the exact variant requires additional CI assertions/gates, or inspecting the effective POM and artifact.

### 6.6. Dev Build: Without Specifying -P

From the **profile-build-demo** directory:

~~~bash
mvn -version
mvn clean package
java -cp target/profile-build-demo-1.0.0.jar com.example.profile.App
~~~

When dev is activeByDefault as in the example POM and there are no conflicting activations, the test passes and the program prints to stdout:

~~~text
Mode: development
~~~

Run Maven in the directory containing pom.xml; if plugins/dependencies are not yet cached, an accessible repository is required.

### 6.7. Prod Build: Selecting -Pprod

~~~bash
mvn -Pprod clean package
java -cp target/profile-build-demo-1.0.0.jar com.example.profile.App
~~~

Stdout:

~~~text
Mode: production
~~~

**-Pprod** selects the Maven profile; it does not automatically deploy the JAR. **clean** removes old dev data from target before creating the new artifact. The new build may use the **same JAR filename** while containing **different resources**, so variant/metadata must be managed if published to an artifact repository.

The command **java -cp ... com.example.profile.App** works because the JAR contains the App class and the resource. The example does not add Main-Class to the manifest, so **java -jar** is not used by default.

### 6.8. Inspecting the Artifact Instead of Guessing

~~~bash
jar tf target/profile-build-demo-1.0.0.jar
~~~

The listing must include:

~~~text
build-info.properties
com/example/profile/App.class
~~~

The **jar tf** output also includes META-INF entries and directories; those two lines simply illustrate the items that must be present. To confirm the specific value, run App as above or inspect the resource file inside the archive using an appropriate ZIP/JAR tool.

**Example takeaway:** a profile actually changes data inside the artifact via resource filtering. This is great for illustrating the mechanism, though it is not always the optimal way to switch runtime environments.

## 7. Observing Which Profiles Are Active

The Maven Help Plugin provides the following commands:

~~~bash
mvn help:active-profiles
mvn -Pprod help:active-profiles
~~~

With the example POM and no other interfering profiles:

- The first command is expected to show profile **dev** (source: pom).
- The second command is expected to show profile **prod** (source: pom).

Actual output may include extra information from settings or other modules; do not hardcode log output as an assertion.

Inspect a property value:

~~~bash
mvn help:evaluate -Dexpression=build.mode -q -DforceStdout
mvn -Pprod help:evaluate -Dexpression=build.mode -q -DforceStdout
~~~

Expected values **for each command**:

~~~text
development
production
~~~

Generate the effective POM to inspect the final configuration:

~~~bash
mvn help:effective-pom -Doutput=effective-dev.xml
mvn -Pprod help:effective-pom -Doutput=effective-prod.xml
~~~

These are **generated diagnostic files**, not primary sources to edit. Look for **build.mode**, resource filtering, and plugin configuration; then verify the actual output in **target/classes** or the JAR.

In a multi-module Maven project, be sure which project/module the command is inspecting, as each module has its own POM and profile container.

## 8. Profiles and Precedence When Multiple Profiles Are Active

Active profiles modify the effective POM via merging/overriding. For **multiple active profiles declared in the same POM**, a profile declared **later** can take precedence when writing to the same single-valued field; lists or plugin configurations may merge according to their respective rules.

Illustrative example:

~~~xml
<profiles>
    <profile>
        <id>first</id>
        <properties>
            <feature.level>basic</feature.level>
        </properties>
    </profile>
    <profile>
        <id>second</id>
        <properties>
            <feature.level>strict</feature.level>
        </properties>
    </profile>
</profiles>
~~~

If both first and second are active in the same POM, **feature.level=strict** is the value from the profile declared later in the example. **Do not infer priority solely from the order of IDs passed to -P.**

If dev and prod are **mutually exclusive variants**, design CI commands to select only one. Other independent profiles like quality or docs should avoid accidentally overriding environment-specific properties.

Maven user properties from **-Dkey=value**, settings profiles, and other effective values can also affect the outcome. When conflicts occur, cross-check **help:active-profiles**, **help:effective-pom**, actual build results, and the exact Maven version.

## 9. Inheritance and Multi-Module Notes

**Parent POMs** and **profiles** are two different mechanisms:

- A child POM specifies its parent using **<parent>** to inherit inheritable configuration sections.
- An aggregator lists **<modules>** to group projects in the reactor.
- A profile selects a configuration variant when constructing the project model.

**Profile definitions are not automatically inherited** into child POMs as a list of profiles. Maven processes profiles early; **only the effects of profiles already active in the parent** can enter child configurations through standard inheritance.

Do not conclude that because a parent has a profile named **integration**, every child has its own integration profile that implicitly activates under identical conditions. Activation by JDK, property, OS, or file belongs to the respective profile container; inspect active profiles and the effective POM of the **exact module**.

If multiple modules need the same Java release, compiler version, or dependency version, **mandatory default values** should generally be placed in the parent POM / pluginManagement / dependencyManagement rather than creating profiles per module without a real variant.

## 10. Configuring Repositories Using a Settings Profile

For corporate environments requiring an internal repository, settings.xml can be configured as follows (illustrative template, not a live repository):

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <profiles>
        <profile>
            <id>corporate-repo</id>
            <repositories>
                <repository>
                    <id>internal-releases</id>
                    <url>https://repository.example.invalid/maven/releases</url>
                </repository>
            </repositories>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>corporate-repo</activeProfile>
    </activeProfiles>
</settings>
~~~

**example.invalid** is a placeholder domain and cannot be used as an actual repository. Replace the endpoint with the address provided by your organization and configure credentials in settings/secret manager according to policy. This example only illustrates the mechanism and does not guarantee all repository/mirror policies are satisfied.

**Settings profiles support a restricted subset.** Do not put a Java compiler plugin execution inside a settings profile expecting it to run. Build/plugin configurations must be declared in the POM or an appropriately supported Maven mechanism.

## 11. The activeByDefault Trap in Multi-Profile POMs

When there are initially only dev and prod, dev as activeByDefault seems simple. Later, adding **quality** and running:

~~~bash
mvn -Pquality package
~~~

If quality belongs to the **same POM** as dev, dev's activeByDefault profile is disabled. The **build.mode** property may no longer be supplied unless another default source exists. Resource files using **${build.mode}** may fail to filter as expected.

A good solution is to place a **fallback property outside profiles**:

~~~xml
<properties>
    <build.mode>development</build.mode>
</properties>
<profiles>
    <profile>
        <id>prod</id>
        <properties>
            <build.mode>production</build.mode>
        </properties>
    </profile>
</profiles>
~~~

With this approach, development is the baseline value; **-Pprod** overrides it. Another approach is to require pipelines to **always** select an explicit environment profile and check for missing properties using an appropriate plugin/rule.

Design a **complete set of profiles** rather than disjointed pieces. An independent quality profile should not accidentally disable required environment configurations.

## 12. Distinguishing Build-Time Config from Runtime Config

In this lesson, **build.mode** is filtered into the JAR. Consequently, dev and prod produce **different artifact contents** despite having identical Java code and Maven coordinates. This is an important distinction to note.

Many modern systems aim for **build once, deploy many**:

- Maven produces a tested artifact with checksums and release metadata.
- The pipeline deploys the same artifact to staging/production.
- The application reads service URLs/credentials, runtime toggles, or log configurations from the environment, a secrets/config server, or a deployment descriptor.
- There is no need to rebuild the JAR just to change a database URL or token.

Profiles remain useful for **genuinely needed build variants**, such as enabling a generator for an artifact subtype or running specialized checks. However, profiles should not be misused to embed sensitive data or replace runtime configuration management.

**Do not put real passwords/tokens/secrets into POM profiles, resource filtering, or CI command lines**; they can end up stored in Git, JARs, logs, artifact registries, and build caches.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Running **-Pprod** still writes dev in resources | Profile not active, property overridden, stale output | help:active-profiles, help:evaluate, clean package |
| Plugin does not run even though seen in profile | Profile not active or goal/execution unbound | Effective POM and plugin logs |
| Maven has profile on machine A but not B | Profile is in local settings or different parent | Check settings, parent, active profiles |
| Resource still contains placeholder | Filtering not enabled, missing property, or file outside resource root | build/resources, target/classes |
| Binary resource corrupted | Filtering applied to binary files | Filter text resources separately; do not filter images/JARs |
| Quality profile disables dev | dev activeByDefault deactivated by another profile in same POM | Use fallback property or explicit environment profile |
| Dev and prod artifacts have mixed contents | Switched -P without clean, cached files | mvn clean package per variant |
| Tests skipped unintentionally | Profile overrides plugin/test configuration | Check Surefire/Failsafe reports and effective POM |
| CI build differs from laptop | Different JDK/OS activation, settings, env properties | Pin tool versions and log active profiles |
| Profile named prod does not deploy | -P only changes the build model | Run separate deploy pipeline/goal with proper permissions |
| Parent has profile but child lacks the same definition | Profile definitions are not inherited like plain XML | Inspect active parent effects and effective child model |
| Secret stored inside JAR | Filtering from a property holding credentials | Use runtime secrets; do not package secrets |
| Both dev and prod enabled simultaneously | Competing variants | Select mutually exclusive profiles; check merge order |
| Profile in settings declares plugin but it does not apply | settings profiles do not allow arbitrary build/plugins | Move plugin config into the POM |

Apache Maven recommends paying attention to **clean** when switching between profile variants because the resources plugin and copy tasks may rely on file modification timestamp logic; avoid letting outputs from a previous environment leak into a new artifact.

## 14. Process for Introducing Profiles into a Real Project

1. Identify **what genuinely differs at build time**, without confusing it with runtime values.
2. Put shared configuration in the base POM or parent; keep only differences inside profiles.
3. Place profiles in the right location: POM for build behavior, settings for repository/machine-specific settings.
4. Name profiles clearly to describe their meaning, not tied to specific team members.
5. Choose transparent activation: **-P** in CI/releases, implicit JDK/OS/file activation only when truly needed.
6. Avoid multiple profiles competing on the same key; do not let quality accidentally turn off a variant's default.
7. Put version constraints, compiler release, and shared plugin versions in deterministic configuration.
8. Use **help:active-profiles** and **help:effective-pom** to inspect the resolved model.
9. Run **mvn clean verify** or the appropriate phase for each variant and inspect test counts.
10. Verify output files in **target/classes** and the actual archive, rather than trusting the profile name alone.
11. Record artifact variants/checksums when JAR contents depend on profiles.
12. Avoid secrets and uncontrolled side effects.
13. Document standard commands for developers/CI so builds remain reproducible.
14. When a single shared artifact must be deployed across multiple environments, prefer runtime configuration over build profiles.

## 15. Reinforcement Exercises

**Question 1.** A POM has dev with activeByDefault and prod declared separately. When running **mvn -Pprod package**, are both active together?

**Answer:** No, under normal default behavior in the same POM: dev's activeByDefault profile is disabled when prod is activated.

**Question 2.** Does running **mvn -Pprod package** automatically deploy the application to the production server?

**Answer:** No. -P selects a build variant; deployment is a separate task.

**Question 3.** A POM only sets the **build.mode** property in a profile; Java code does not read the property and Maven does not filter any file. Will the program's output automatically change?

**Answer:** No. The property must be consumed by an appropriate plugin or resource consumer.

**Question 4.** An application uses one JAR, but the database URL differs between test and prod. Is it mandatory to build two JARs via Maven profiles?

**Answer:** No. Usually you should pass the URL via runtime configuration and use the same tested artifact.

**Question 5.** A profile is declared in the parent; does the child automatically inherit that profile definition?

**Answer:** No. Maven does not inherit profile definitions like normal POM elements; only the effects of an active profile in the parent can enter the child model.

**Question 6.** Why can building dev and then running prod without clean produce wrong results?

**Answer:** Leftover outputs/resources or copy/filter timestamp logic may not reprocess as expected. Run a clean build and inspect the artifact.

**Question 7.** Which commands should be used to verify when selecting a profile?

**Answer:** **mvn help:active-profiles** confirms active profiles, **mvn help:effective-pom** checks the model, **mvn help:evaluate -Dexpression=...** inspects properties, and actual outputs confirm behavior.

## References

- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Apache Maven — Building For Different Environments](https://maven.apache.org/guides/mini/guide-building-for-different-environments.html)
- [Apache Maven — Guide to Filtering Resources](https://maven.apache.org/guides/mini/guide-filtering-resources.html)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven Help Plugin — active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html)
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
