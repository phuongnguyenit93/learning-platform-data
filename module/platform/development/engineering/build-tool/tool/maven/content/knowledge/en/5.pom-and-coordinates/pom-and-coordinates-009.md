# Reading a Minimal POM and Identifying Inheritable Parts in Maven

## 1. Reading a POM by Three Questions: Which Project, What It Builds, Where Configuration Comes From

**POM (Project Object Model)** is the **pom.xml** file describing the identity and configuration of a Maven project. Rather than listing shell commands sequentially, the POM declares the project, dependencies, plugins, and conditions for Maven to execute the build lifecycle.

When encountering a POM, identify:

1. **Identity (coordinates)**: the **groupId:artifactId:version** triplet of the project itself, plus **packaging**.
2. **Project configuration**: dependencies, properties, build plugins, and related settings.
3. **Inherited configuration sources**: the Super POM built into Maven, the **parent POM** declared in **<parent>**, and configurations activated only via **profiles**.

Two POMs that look equally short can lead to different builds due to parent, plugin management, Super POM, and active profiles. Thus, **reading pom.xml verbatim** is the first step; to determine the final values Maven actually uses, inspect the **effective POM**.

## 2. A Minimal Valid POM

Standalone **pom.xml** example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.learning</groupId>
    <artifactId>pom-reading-demo</artifactId>
    <version>1.0.0</version>
</project>
~~~

**What does each line mean?**

| Component | Value in Example | Role |
| --- | --- | --- |
| **<project>** | Root XML element | Encloses the entire Maven project model; namespace and schema specify how the POM is represented |
| **<modelVersion>** | **4.0.0** | POM XML model version; **distinct from** application version and installed Maven version |
| **<groupId>** | **com.example.learning** | Group/namespace owning the artifact; usually follows reverse-domain convention |
| **<artifactId>** | **pom-reading-demo** | Specific identity of the component within the group |
| **<version>** | **1.0.0** | Version of this artifact |
| **<packaging>** (undeclared) | Defaults to **jar** | Packaging type and default lifecycle bindings of the project |

The project's Maven coordinates are:

~~~text
com.example.learning:pom-reading-demo:1.0.0
~~~

When using **packaging=jar** with default naming conventions, the output after running the package phase is usually **target/pom-reading-demo-1.0.0.jar**. However, **a minimal valid POM does not prove that any arbitrary Java 17 program will compile successfully**: Maven's default compiler plugin version may be unsuitable if the project does not configure the required Java level. Configure compiler and plugin versions for real needs.

**Do not confuse:**

- **modelVersion=4.0.0**: POM structure version, does not mean Maven **4.0.0** is in use.
- **version=1.0.0**: artifact version, not the JDK or plugin version.
- **artifactId** differs from Java package directory names. A project can use **com.example.learning** as groupId while Java code lives in another package; nevertheless, choosing a consistent convention is recommended.
- **<name>** is an optional display name and does not replace **artifactId** in coordinates.
- Maven uses **groupId, artifactId, version** to identify an artifact; in a POM with a parent, **groupId** and **version** can be inherited and omitted in the child.

## 3. What a Minimal POM Leaves Unwritten Yet Still Takes Effect

Maven has a **Super POM** containing baseline defaults. Maven also applies defaults based on **packaging**, lifecycle, and selected plugin versions. Therefore, a POM that does not list **src/main/java**, **src/test/java**, or the **target** build directory can still use the standard Java project layout.

Common defaults:

- **packaging** defaults to **jar** unless declared otherwise.
- Production source directory: **src/main/java**; tests: **src/test/java**.
- Corresponding resources: **src/main/resources**, **src/test/resources**.
- Build outputs normally live under **target/**.
- Default repositories include Maven Central unless settings/repository policies change.
- The lifecycle for **jar** typically binds the necessary compiler/resource/test/jar plugin goals.

A POM lacking **<build>** does not mean there is no build process. Conversely, a POM having **<build>** does not automatically execute every plugin listed in **<pluginManagement>**.

**Effective POM** is the Maven model computed after merging the current POM, parent, Super POM, default configurations, and the effects of active profiles. This file is usually much longer than the source POM.

## 4. Three Layers to Distinguish: Super POM, Parent POM, Child POM

You can visualize this as:

~~~text
Super POM (Maven's common defaults)
             |
             v
Organization/Project Parent POM (if declared)
             |
             v
Child POM (specific config and overridden values)
             |
             v
Child's Effective POM (result computed by Maven)
~~~

- **Super POM**: applied by Maven to the project model; authors do not need to declare **<parent>** pointing to the Super POM.
- **Parent POM**: a Maven project with **packaging=pom**, declared via the **<parent>** tag in a child POM. It centralizes shared rules/versions and inheritable values.
- **Child POM**: describes a specific artifact; can receive **groupId/version**, properties, and suitable configurations from the parent, then add/override its own parts.
- **Effective POM**: the result Maven uses after processing relevant configuration layers; this is the most important verification tool when asking "what does the child actually receive?".

Do not infer a child merely from a directory sitting beneath a parent. Inheritance is determined by **<parent>** and the parent's coordinates, not simply by filesystem layout.

## 5. What Is Inherited and What Is Not Inherited

POM configuration groups are generally categorized as follows:

| Tag/Config Group | Does Child Inherit? | How to Interpret When Reading |
| --- | --- | --- |
| **groupId** | **Yes**, if child omits it | Child's groupId coordinate can come from the parent |
| **version** | **Yes**, if child omits it | Child's artifact version can equal parent's version |
| **artifactId** | **No** | Child must have its own artifactId; parent's artifactId inside **<parent>** locates the parent |
| **name** | **No** under normal inheritance rules | A separate display name can be declared for the child |
| **packaging** | Does not inherit parent's packaging; child defaults to **jar** if omitted | Parent is usually **pom**, child is usually **jar/war** |
| **properties** | **Yes** | Child can use or override property keys |
| **dependencyManagement** | **Yes** | Child receives version/scope management rules for used dependencies |
| **dependencies** | **Yes**, merged per Maven rules | Direct dependencies in parent can apply to the child |
| **build / plugins / pluginManagement** | **Yes** per merge/inheritance rules of each plugin/execution | Child can receive config/versions; **<inherited>false</inherited>** flag can prevent propagation |
| **repositories / pluginRepositories** | **Yes** | Can affect where Maven resolves artifacts/plugins |
| **reporting** | **Yes** per merge rules | Reporting/site configurations can propagate downward |
| **description, url, licenses, developers, scm...** | Many parts **yes** | Metadata can be inherited and sometimes adjusted for relative URLs |
| **profiles** | **Profile definitions themselves are not inherited**; effects of active parent profiles can apply | Inspect active profiles rather than just looking for the same profile name in the child |
| **modules** | **Does not create inheritance** | A list of project paths included in the reactor build; see aggregation |

The table is a practical guide for reading **Maven 4.0.0 POM models**, not a promise that every child receives every XML node verbatim. For lists, plugin executions, or nested XML configurations, Maven applies merge and override rules; certain plugins/executions can disable inheritance.

**Key point:** the **<parent>** tag determines the inheritance source; the **<modules>** tag aggregates projects for building. They often appear together, yet are two distinct concepts.

## 6. Reading a Working Parent/Child POM Set

The example below uses **Maven 3.9+** and **JDK 17+**. The goal is to lock Java configuration and test/plugin versions in the parent, while the child declares its own artifact and the dependencies it actually uses.

Structure:

~~~text
sample-workspace/
├── pom.xml                         # parent POM and aggregator
└── lesson-core/
    ├── pom.xml                     # child POM
    └── src/
        ├── main/java/com/example/lesson/
        │   └── App.java
        └── test/java/com/example/lesson/
            └── AppTest.java
~~~

### 6.1. Parent POM: sample-workspace/pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.learning</groupId>
    <artifactId>sample-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>lesson-core</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.4</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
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
        </pluginManagement>
    </build>
</project>
~~~

**Reading the parent top to bottom:**

- **com.example.learning:sample-parent:1.0.0** identifies the parent POM artifact. **packaging=pom** means the parent does not package a product JAR like a Java module.
- **<modules><module>lesson-core</module></modules>** allows Maven commands run at the root directory to build **lesson-core** in the reactor. This is **aggregation**.
- **maven.compiler.release=17** and UTF-8 encoding are properties that the child can receive. When the compiler plugin is triggered by the matching lifecycle, it can use **maven.compiler.release**.
- **dependencyManagement** sets the rule for JUnit Jupiter **5.11.4** with **scope=test**. This does not yet add JUnit as a direct dependency to every child.
- **pluginManagement** sets versions for compiler, Surefire, and JAR plugins. Plugins belonging to the **packaging=jar** default lifecycle benefit from the corresponding managed config; other plugins only have their versions managed when properly declared/activated.

The parent has no **<dependencies>**, so the example does not force every child to pull in JUnit. That matters when later modules include some that have no JUnit tests.

### 6.2. Child POM: sample-workspace/lesson-core/pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.learning</groupId>
        <artifactId>sample-parent</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>lesson-core</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

**Explaining each key point:**

1. **<parent>** points to **com.example.learning:sample-parent:1.0.0**. These are the *parent's coordinates*, not the child's coordinates.
2. The child has **<artifactId>lesson-core</artifactId>**. This is the child's **own** artifactId and must not inherit the parent's artifactId.
3. The child does not declare **<groupId>** and **<version>** directly, so it inherits **com.example.learning** and **1.0.0** respectively from the parent.
4. The child does not specify **<packaging>**, so it uses default **jar**; it does not turn into **pom** just because the parent uses pom packaging.
5. The child declares JUnit in **<dependencies>** without version/scope. The **dependencyManagement** entry in the parent supplies **version=5.11.4** and **scope=test**.
6. The compiler, Surefire, and JAR plugins have their versions managed in the parent. The **jar** default lifecycle references those plugins to compile, run tests, and package.
7. The child inherits the **maven.compiler.release=17** property without repeating Java configuration in its own POM.

Therefore, the **final coordinates of the child** are:

~~~text
com.example.learning:lesson-core:1.0.0
~~~

While the **parent coordinates** remain:

~~~text
com.example.learning:sample-parent:1.0.0
~~~

Two distinct artifacts, despite sharing groupId and version.

### 6.3. Java 17 Code and Illustrative Test

Create **lesson-core/src/main/java/com/example/lesson/App.java**:

~~~java
package com.example.lesson;

public final class App {
    private App() {
    }

    public static String message() {
        return "POM inheritance works";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

Create **lesson-core/src/test/java/com/example/lesson/AppTest.java**:

~~~java
package com.example.lesson;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void inheritsTestDependencyConfiguration() {
        assertEquals("POM inheritance works", App.message());
    }
}
~~~

The code above compiles with Java 17 once dependencies/plugins are successfully resolved by Maven. **App.java** does not import JUnit; **AppTest.java** has JUnit thanks to the child's dependency and the parent's management.

From **sample-workspace/**, run:

~~~bash
mvn -version
mvn clean verify
~~~

This command processes **sample-parent** and then **lesson-core** in the reactor. With the files and configuration shown, Surefire runs **1 JUnit test** with **0 failures, 0 errors**; log text can vary by Maven/JDK/platform.

Run the production class from the root directory:

~~~bash
java -cp lesson-core/target/classes com.example.lesson.App
~~~

**Exact stdout:**

~~~text
POM inheritance works
~~~

Inspect the packaged JAR:

~~~bash
jar tf lesson-core/target/lesson-core-1.0.0.jar
~~~

The listing will contain **com/example/lesson/App.class**; the production JAR by default **does not** contain **AppTest.class** or JUnit test libraries. Do not use **java -jar** here because the example has not set **Main-Class** in the manifest. For this example, **java -cp** is the explicitly supported way to run it.

**Takeaway:** the child inherits shareable configuration while keeping its own artifact name, direct dependencies, and source code.

## 7. Key Trap: dependencyManagement Does Not Automatically Add Dependencies

Two XML snippets look similar yet have completely different effects.

**Parent manages versions (does not automatically add the dependency to children):**

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

**Child actively uses the managed dependency:**

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
    </dependency>
</dependencies>
~~~

Only when a child declares the dependency (or encounters it via an applicable dependency path) do the rules in dependencyManagement have an opportunity to take effect. **dependencyManagement** is not equivalent to saying "add JUnit to every child's classpath".

Conversely, if the parent places JUnit directly inside **<dependencies>**, that entry can be inherited as a dependency of the child. This is occasionally desired, though usually unsuitable when different children need distinct library sets.

| Declaration Site | What Does Child Receive? | Consequence |
| --- | --- | --- |
| Parent **dependencies** | Dependency inherited per merge rules | Can appear in child's dependency tree even if child omits it |
| Parent **dependencyManagement** | Rules for version/scope/exclusions, etc. | Child still chooses which dependencies to use |
| Child **dependencies** | Child's direct dependency | Can omit version when properly managed |
| Child **dependencyManagement** | Local rules, can override inherited management | Used when child needs to adjust version policy within its scope |

**Note:** **scope=import** on a **pom**-type dependency inside dependencyManagement imports a set of managed dependencies (BOM); that is *dependency management import*, not inheritance from a second **<parent>**. A child can have only one direct parent POM, whereas it can import multiple BOMs if model/config permits. A BOM import also does not let the child arbitrarily inherit pluginManagement, modules, or properties from the BOM.

## 8. Similar Trap: pluginManagement Does Not Mean Activating a Plugin

Maven distinguishes:

- **<build><plugins>**: list of plugins declared for the build; executions/configurations can be inherited unless inheritance is disabled.
- **<build><pluginManagement>**: place to manage plugin versions/configurations to apply when a plugin actually participates in the build. It does not force arbitrary plugins to run merely by mentioning them in management.

Example where parent only manages the version:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-checkstyle-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

**With only the snippet above, Checkstyle does not automatically run at the verify phase.** To attach that plugin to a lifecycle phase, the child must declare the plugin and its execution:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-checkstyle-plugin</artifactId>
            <executions>
                <execution>
                    <id>check-style</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>check</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

These two XML snippets illustrate **additional configuration** for the parent and child respectively, not a Java program. The plugin may be downloaded when the goal runs, and the **check** goal may require valid Checkstyle rules/configuration in a real project.

Specifically, plugins like compiler, Surefire, and JAR in the **lesson-core** example are bound by **the default lifecycle of packaging=jar**, so management in the parent affects those lifecycle-bound plugins even if the child does not manually list each one. This is why you must distinguish **default binding** from **activating an arbitrary plugin**.

If a parent plugin should not propagate down to children, set **<inherited>false</inherited>** on the appropriate plugin or execution. Nested plugin configurations follow their own merge/override rules; do not assume all XML lists simply concatenate.

## 9. Inheritance Differs from Aggregation: <parent> and <modules>

Suppose the root POM contains:

~~~xml
<packaging>pom</packaging>
<modules>
    <module>lesson-core</module>
    <module>lesson-api</module>
</modules>
~~~

This is **aggregation**: the Maven reactor builds the specified modules in one build session and can order them by dependency relationships. It **does not automatically create inheritance** for each module.

Distinction:

| Relationship Type | Where Declared? | Purpose |
| --- | --- | --- |
| **Inheritance** | Child has **<parent>...</parent>** | Child receives inheritable configurations from the parent |
| **Aggregation** | Aggregator has **<modules><module>...</module></modules>** | Groups projects into the same Maven reactor build |
| **Dependency** | Project has **<dependencies>** | One artifact needs another's API or runtime artifact |

These three relationships are semantically independent. In practice, a root POM can act as both parent and aggregator as in the example; however:

- A project listed in **<modules>** does not necessarily inherit from the root POM.
- A project declaring **<parent>** can reside in another repository and need not appear in the parent's **<modules>**.
- **<modules>** also does not mean subprojects depend on each other at runtime. Each module must still declare dependencies if it needs another artifact.
- **packaging=pom** is usually used for parent/aggregator, whereas Java modules can use **jar**, **war**, or an appropriate packaging.

A common mistake is seeing **<module>lesson-core</module>** and concluding the child already receives groupId/version/plugin configuration. Open **lesson-core/pom.xml** and check for **<parent>** before concluding.

## 10. How Maven Locates Parent POMs and relativePath Errors

A child references its parent by coordinates inside **<parent>**. Maven must resolve a valid parent POM; Maven 3 normally checks the relative path **../pom.xml** by default, then local/remote repositories through the appropriate resolution mechanism if no matching parent is found locally.

With the example layout:

~~~text
sample-workspace/pom.xml
sample-workspace/lesson-core/pom.xml
~~~

The child can omit **<relativePath>** because **../pom.xml** points directly to the parent and the coordinates match.

If the parent resides in a different directory, you can declare an explicit path:

~~~xml
<parent>
    <groupId>com.example.learning</groupId>
    <artifactId>sample-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../build-parent/pom.xml</relativePath>
</parent>
~~~

This illustrates an **alternative directory structure**, not an edit for the **sample-workspace** example above.

To force parent resolution strictly via repositories instead of Maven 3's default filesystem path, declare an empty **<relativePath/>** tag, then ensure the parent POM has been installed/deployed where Maven can reach it.

When encountering **Non-resolvable parent POM**, check in order:

1. Do **parent.groupId / parent.artifactId / parent.version** coordinates in the child match the real parent?
2. If the parent is nearby: does **relativePath** point to the right **pom.xml**?
3. If the parent is published: does it exist in an accessible repository, and are settings/credentials correct?
4. Is there a parent version mismatch, snapshot/release mismatch, offline mode, or mirror issue?
5. Does the parent POM have **packaging=pom** and valid structure?

Do not apply a "quick fix" by copying all properties/plugins from parent into child before diagnosing where parent resolution failed. Copying creates two configuration sources that are hard to maintain.

## 11. Effective POM: How to Verify Actual Inherited Values

Reading individual XML files only shows declared sources. To see how Maven actually merges them, use **Maven Help Plugin**.

From the child POM directory:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml -Dverbose
~~~

Or from the example root directory:

~~~bash
mvn -f lesson-core/pom.xml help:effective-pom -Doutput=effective-pom.xml -Dverbose
~~~

The **-Doutput** parameter saves the effective POM to a file for searching; depending on working directory and how Maven/the plugin resolves paths, check where the file is reported as created. **-Dverbose** adds origin comments for elements when supported by the Maven Help Plugin version.

When reading **lesson-core**'s effective POM, look for:

- **groupId=com.example.learning**, **artifactId=lesson-core**, **version=1.0.0**.
- **packaging=jar**.
- **maven.compiler.release=17** and **project.build.sourceEncoding=UTF-8**.
- **junit-jupiter** appearing in the child's **dependencies** with version/scope resolved by management.
- **maven-compiler-plugin**, **maven-surefire-plugin**, **maven-jar-plugin** having managed versions; they appear in appropriate places in the effective/lifecycle model.
- Additional configurations from Super POM or active profiles.

To query a specific value (without viewing the entire XML):

~~~bash
mvn -f lesson-core/pom.xml help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn -f lesson-core/pom.xml help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn -f lesson-core/pom.xml help:evaluate -Dexpression=project.version -q -DforceStdout
mvn -f lesson-core/pom.xml help:evaluate -Dexpression=project.packaging -q -DforceStdout
~~~

Expected values per command:

~~~text
com.example.learning
lesson-core
1.0.0
jar
~~~

The block above shows **four expected values in order**, not the stdout of a single command. Maven Help Plugin may need to download on first run; Maven logs and output formatting vary by configuration.

**Do not keep effective-pom.xml as the primary file to edit**: it is diagnostic output. The project's declarative sources remain the active POMs, settings, and profiles. If generated inside the project directory, delete the diagnostic file after inspection per your team's Git rules.

## 12. Profiles and Override Precedence to Watch Out For

A parent can declare **<profiles>** to apply build conditions by JDK, OS, or property. However, **profile definitions are not inherited like regular POM elements**; model changes produced by an active parent profile can enter the child's effective configuration.

Illustrative profile example:

~~~xml
<profiles>
    <profile>
        <id>strict-checks</id>
        <activation>
            <property>
                <name>strictChecks</name>
            </property>
        </activation>
        <properties>
            <some.validation.mode>strict</some.validation.mode>
        </properties>
    </profile>
</profiles>
~~~

When **strictChecks** is activated under appropriate configuration, the property's effect can appear in the effective POM. If inactive, do not assume that property exists merely because you saw the profile in the parent.

Check active profiles:

~~~bash
mvn -f lesson-core/pom.xml help:active-profiles
~~~

This command is a diagnostic tool; the main **sample-workspace** example above defines no profiles. Therefore, no custom **strict-checks** profile appears automatically unless the reader adds the illustrative XML snippet.

When a child overrides an inherited property, the effective value usually follows the child. For complex dependency management and plugin configurations, inspect the final POM instead of assuming a single universal rule for every XML node.

## 13. Procedure for Reading a Minimal POM in an Unfamiliar Repository

Follow this sequence to be both fast and accurate:

1. **Identify the POM being read.** Note the **pom.xml** location, Maven/JDK versions used by the project, and profile states.
2. **Find <modelVersion>**. For Maven 3 projects using POM 4.0.0, this value is **4.0.0**, not the Maven version.
3. **Find <groupId>, <artifactId>, <version>, <packaging>**. If groupId/version is missing in the child, immediately check **<parent>**; if packaging is missing, think default **jar** rather than assuming parent's packaging.
4. **If <parent> is present**, read full coordinates and **relativePath**, and confirm the parent POM resolves.
5. **Locate common inheritable fields**: properties, dependencyManagement, dependencies, pluginManagement, plugins, repositories, reporting.
6. **Distinguish management from actual usage**: is a managed dependency declared in dependencies; is a version-managed plugin triggered by the lifecycle or a plugin execution?
7. **Check <modules>**, if present: this is an aggregation list, not enough to conclude a parent relationship.
8. **Generate the effective POM for the child itself** and read final values; use **help:evaluate** if you only need coordinates.
9. **Execute an appropriate build**, such as **mvn clean verify**, to verify model, plugins, and dependencies work together; XML-valid POMs alone do not prove Java sources or tests are correct.
10. **If behavior mismatches**, check active profiles, different parent versions, BOM imports, property overrides, and CLI/settings environment.

An example requiring focused identification:

~~~xml
<parent>
    <groupId>com.example.learning</groupId>
    <artifactId>sample-parent</artifactId>
    <version>1.0.0</version>
</parent>
<artifactId>lesson-core</artifactId>
~~~

Inferring the child's **groupId/version** from the parent is valid when the parent resolves properly; the child's **artifactId** is **lesson-core** because it is explicitly written. Do not misread it as **sample-parent** just because that artifactId appears first in XML.

## 14. Common POM Reading and Organization Mistakes

**Mistake: thinking version in <parent> is always the only version the child can have.** Parent version is the coordinate used to find the parent; the child can declare its own **<version>**, or omit it to inherit parent.version. Read the effective POM to know the child's real version.

**Mistake: thinking <modules> makes children inherit automatically.** Aggregator determines which projects join the reactor; inheritance only occurs when a child declares a valid **<parent>**.

**Mistake: copying the same plugin version into every POM.** Easily causes modules to drift onto different plugin versions unintentionally. Put shared versions in the parent's **pluginManagement**, then determine which plugins are used by lifecycle/executions.

**Mistake: putting dependencies needed by only one child into parent <dependencies>.** Can drag dependencies into children that do not need them. Use **dependencyManagement** to manage versions and let each child declare direct dependencies.

**Mistake: thinking pluginManagement activates every plugin.** Managing configuration does not create an execution. There must be a lifecycle binding or explicit plugin/execution declaration.

**Mistake: thinking a child omitting packaging gets packaging=pom like the parent.** A child's default is **jar**; if a child itself should be a parent/aggregator, explicitly declare **<packaging>pom</packaging>**.

**Mistake: build fails because parent cannot be found.** Check coordinates/relativePath/repositories rather than guessing application code dependency errors.

**Mistake: reading source POMs while ignoring Super POM/profiles.** That can miss default plugins/repositories or environment-activated values. Use **help:effective-pom -Dverbose** and **help:active-profiles**.

**Mistake: packaging output from a minimal POM and assuming Maven guarantees the right Java version.** Compatible compiler release/JDK and plugin versions must be configured; a valid POM alone is insufficient to guarantee build success.

**Mistake: editing effective-pom.xml directly.** This file is generated for diagnostics. Edit the source inside the proper parent/child POM per your team's configuration ownership.

## 15. Self-Check Exercise

Read the following child POM, assuming parent **com.example:base-parent:2.4.0** exists, declares **groupId=com.example**, **version=2.4.0**, **packaging=pom**, property **java.level=17**, and has only **dependencyManagement** managing JUnit Jupiter **5.11.4**:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example</groupId>
        <artifactId>base-parent</artifactId>
        <version>2.4.0</version>
    </parent>
    <artifactId>order-api</artifactId>
    <properties>
        <java.level>21</java.level>
    </properties>
</project>
~~~

**Answers:**

- Child coordinates: **com.example:order-api:2.4.0**. Artifact name **order-api** belongs to the child; **base-parent** is the parent artifact name.
- Child packaging: **jar** by default, not **pom**.
- Property **java.level** in the child is **21**, because the child overrides property **17** from the parent. This is merely a user-defined key: **java.level=21** does not automatically change compiler release unless the build references this key.
- JUnit Jupiter **has not automatically become a direct dependency** of the child just because the parent has dependencyManagement.
- If the parent has **<modules>order-api</modules>**, that is aggregation, and does not change any of the inheritance conclusions above.
- To confirm the actual Maven environment, use **help:effective-pom** and the corresponding **help:evaluate** commands.

Reading a POM accurately means separating **values declared in the currently open file**, **values inheritable from parent/Super POM**, and **final values in the effective POM**. Once you master these three layers, you can determine exact artifact coordinates, avoid duplicate configuration, and explain why Maven builds each module the way it does.

## References

- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
