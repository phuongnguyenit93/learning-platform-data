# Parent POM and What Child Projects Can Inherit in Maven

## 1. What Is a Parent POM and What Problem Does It Solve?

In Maven, `pom.xml` describes a project: artifact coordinates, dependencies, plugins, properties, repositories, and build steps. When multiple child projects share conventions, copying the same configuration into each `pom.xml` increases the risk of version drift and makes upgrades hard. **POM inheritance** allows a child project to declare `<parent>` and receive inheritable Maven configuration from a parent POM.

A parent POM typically has `<packaging>pom</packaging>`. It is a POM artifact with its own coordinates (groupId, artifactId, version); it can be published to a repository for other projects to inherit. A parent POM may live directly in the current repository or be an organization-wide shared parent.

A common relationship tree:

~~~text
Maven Super POM (defaults provided by Maven)
          |
          v
org.example:company-parent:1.0.0  (packaging=pom)
          |
          +-- org.example:service-core:1.0.0 (packaging=jar)
          |
          +-- org.example:service-api:1.0.0  (packaging=jar)
~~~

Child projects can share plugin versions, compiler rules, character encoding, repositories, and organization metadata, while each project still keeps its own `artifactId`, source code, dependencies, and packaging goal.

**Do not equate a parent POM with a module containing Java classes.** A parent manages the **build configuration model**; allowing Java source code in one child project to use classes from another project still requires expressing an appropriate dependency.

## 2. How a Child Project Specifies a Parent POM

Given a parent `org.example:company-parent:1.0.0` at `../pom.xml`, a child project has the minimal configuration:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example</groupId>
        <artifactId>company-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>service-core</artifactId>
</project>
~~~

This snippet is a valid child POM provided the parent has matching coordinates and can be located by Maven. Explanation:

- `<parent>` contains the **coordinates of the parent POM**; it is not just a directory name.
- `<artifactId>service-core</artifactId>` is the child's **own** artifactId, which must be declared for the child project.
- The child may **omit `groupId` and `version`**, because they are inherited from the parent unless overridden by the child; the child's effective coordinates are `org.example:service-core:1.0.0`.
- `<relativePath>../pom.xml</relativePath>` is the path to the parent POM relative to the directory containing the child project's `pom.xml`. Maven checks the POM coordinates at this location before falling back to the corresponding repository lookup mechanism.
- Omitting `<packaging>` in the child means the child uses the **default value `jar`**, rather than inheriting `pom` from the parent.

In a standard directory layout where the parent sits directly above, `<relativePath>` defaults to `../pom.xml` and can be omitted. If the parent resides at `../build-parent/pom.xml`, specify that exact path. For a parent resolved solely from a repository, an empty `<relativePath/>` tells Maven 3 to skip checking the filesystem path; Maven 4 adds the ability to locate parents among projects in the build. Do not tweak `relativePath` merely to mask mismatched `groupId/artifactId/version` coordinates.

Inheritance can span multiple levels: a child POM inherits from a parent; the parent inherits from a grandparent or another parent; finally, POMs use defaults from Maven's **Super POM**. This is not Java class inheritance.

## 3. Elements That Are Typically Inherited

Under Maven POM inheritance, a child receives most configuration elements from its parent and can then supplement or override them according to per-field rules.

| Group in Parent POM | What Does the Child Project Receive? | Things to Remember |
| --- | --- | --- |
| `groupId`, `version` | Default coordinates if not declared separately by the child. | The child still has its own `artifactId`. |
| `description`, `url`, `inceptionYear` | Descriptive project metadata according to inheritance rules. | URLs may be adjusted by Maven on inheritance; inspect the effective POM. |
| `organization`, `licenses`, `developers`, `contributors`, `mailingLists` | Organization/contributor metadata. | The child can append or replace entries according to merge rules. |
| `scm`, `issueManagement`, `ciManagement` | Repository, issue tracker, and CI metadata. | Module SCM/website URLs may need separate verification. |
| `properties` | Shared values such as `maven.compiler.release`, `project.build.sourceEncoding`. | The child can redefine properties with the same name. |
| `dependencyManagement` | Managed rules for dependency versions, scopes, and attributes. | **Does not automatically add dependencies** to the classpath. |
| `dependencies` | Dependencies actually declared on the parent, merged into the child's dependency list. | Use cautiously to avoid forcing unnecessary dependencies onto every child. |
| `repositories` and `pluginRepositories` | Configuration for dependency/plugin download sources. | Access credentials must be configured outside the POM, e.g., in `settings.xml`. |
| `build` | Many build settings, plugins, pluginManagement, resources, configurations, and executions. | Subject to merge rules; plugins/executions can set `<inherited>false</inherited>`. |
| `reporting` | Reports and report plugin configurations applied to the child. | Appropriate goals/lifecycles must run to produce reports. |
| Certain distribution and site settings | For example, `distributionManagement` per model rules. | Verify effective URLs/repositories/site paths before deploying. |

Maven configuration is also affected by `settings.xml`, activated profiles, the Super POM, and command-line values. Therefore, this table describes **inheritance capability**, not a guarantee that two projects always have identical effective POMs.

In particular, inherited `developers` or `scm` metadata is **configuration data**; it does not guarantee those details remain accurate for every child project after moving repositories or splitting projects.

## 4. Elements That Are Not Inherited Verbatim

Some sections must typically be defined per module or belong to the reactor/aggregation layer:

| Element | Inherited from Parent in the Usual Way? | Explanation |
| --- | --- | --- |
| `artifactId` | **No**. | Each project must have its own artifactId. |
| `name` | **No**. | The child project's display name is declared by the child or left to default. |
| `prerequisites` | **No**. | Do not treat placing this configuration in the parent as an equivalent constraint on children. |
| `profiles` | **Profile blocks are not inherited wholesale**. | **Effects of active profiles on the parent** can enter the child's model. |
| `packaging` | **The parent's packaging is not used as the child's default**. | Parent is `pom`; a child omitting packaging is normally `jar`. |
| `modules` | Not a module list automatically generated in the child. | `modules` describes aggregation/reactor on the declaring POM, not dependencies or class inheritance. |
| Java sources, resources, and files generated under `target/` | **No**. | Maven inherits the **build model**, not source code or artifacts of the parent. |
| Credentials in `settings.xml` | Not an inherited POM configuration entry. | Each machine/CI provides credentials via appropriate security mechanisms. |

**Common pitfall:** Just because a parent has `<packaging>pom</packaging>`, a child project **is not forced to be a POM-only project**. It can still package a JAR or WAR according to its own configuration.

**Profile nuance:** A child POM does not receive a copy of the parent's `<profiles>` block to activate on its own as child profiles. Maven evaluates profiles in the parent model; if a profile on the parent is activated, **its effects** (such as properties, dependencies, and plugins) can be inherited. Always inspect the effective POM under the exact environment/activation rather than just reading profile names.

## 5. How Does `dependencyManagement` Differ from `dependencies`?

This is the most important distinction in projects using a parent.

**`<dependencyManagement>` manages parameters when a dependency is requested; `<dependencies>` actually brings the dependency into the project's model.**

The parent declares versions centrally:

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

This is a **configuration snippet inside the parent's `<project>`**, not a standalone POM. The child project only selects the dependencies it wants to use:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
    </dependency>
</dependencies>
~~~

Maven uses the management rule to determine version `5.11.4` and scope `test`. If the child **never declares** the JUnit dependency, having an entry in the parent's `dependencyManagement` alone will **not** cause JUnit to appear on the test classpath.

Conversely, if the parent places JUnit directly inside `<dependencies>`, children inherit that actual dependency even without declaring it themselves. This can be intentional for shared dependencies, but it can also burden every module with redundant libraries.

Parent example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.16</version>
    </dependency>
</dependencies>
~~~

When inherited, the child will have `slf4j-api` in its effective model. If you only want to standardize versions while letting each child opt in, use `dependencyManagement` instead of putting everything into `dependencies`.

**Advanced notes:**

- When a child declares its own version/scope, the child's specific values can override the corresponding management rules. Check the effective POM and dependency tree to see the actual version.
- `dependencyManagement` can also affect version selection of **transitive dependencies** in a dependency graph; an outdated version in the parent can cause library incompatibilities.
- **BOM import** is a mechanism distinct from parent inheritance: a dependency with `type=pom`, `scope=import` inside `dependencyManagement` imports the BOM's dependency management entries. It **does not** pull in the BOM's `build/plugins`, `properties`, or metadata like a parent POM does.
- Maven projects can use both a parent and a BOM: the parent defines plugin/build policies, while the BOM defines the dependency version table.

When investigating version mismatches, run:

~~~bash
mvn -pl :service-core dependency:tree
mvn -pl :service-core help:effective-pom
~~~

These commands require the project and the corresponding plugins; Maven may download plugins/dependencies if they are not cached yet.

## 6. How Does `pluginManagement` Differ from `build/plugins`?

Maven plugins handle compile, test, package, report, and more. **Plugin configuration** also has two levels:

1. `<build><pluginManagement><plugins>...`: supplies **default versions/configuration** for plugins when used in child projects, or when the default lifecycle binds the corresponding goals. It **does not automatically run any plugin** merely because the plugin is listed in `pluginManagement`.
2. `<build><plugins>...`: declares plugins that participate in the build configuration. Parent plugins and executions are normally inherited unless inheritance-blocking configuration is used. Whether a goal actually runs depends on lifecycle bindings, `<executions>`, or direct plugin goal invocation.

Example of a parent managing the compiler and Surefire plugins:

~~~xml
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
        </plugins>
    </pluginManagement>
</build>
~~~

When a child uses `jar` packaging, the default lifecycle invokes compiler and Surefire at the appropriate phases, so the managed versions take effect. If the parent only manages a plugin that **is not in the default lifecycle and is not declared/invoked elsewhere**, Maven will not execute that plugin automatically.

Configuring a plugin directly in the parent's `build/plugins`:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <configuration>
                <systemPropertyVariables>
                    <demo.mode>parent</demo.mode>
                </systemPropertyVariables>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

The child project inherits the plugin configuration (and can override it). Because this configuration is placed in the parent, **multiple child projects will receive it**, though only when they actually run the corresponding goal.

**Avoid inadvertently placing plugins with side effects in the parent's `build/plugins`**. If a goal publishes, generates, or modifies files, the inherited execution may run in every module. Use `pluginManagement` to manage it and only enable the plugin in modules that genuinely need it, or set `<inherited>false</inherited>` where appropriate.

## 7. How Maven Merges Parent and Child Configuration

Maven typically builds the **effective model** from the parent, Super POM, activated profiles, and child POM declarations. How merging behaves depends on the element type:

- Properties with the same name: child-specific configuration can override the inherited parent value.
- Lists of dependencies/plugins: Maven merges by matching identifiers; corresponding declarations can be combined rather than naively duplicated.
- Plugin executions with matching `id` across parent and child are merged according to model rules; check which goals/configurations actually remain in the end.
- For plugin `<configuration>`, the child usually overrides matching keys, though nested child elements, attributes, and XML lists follow specific merge rules.
- Maven documentation supports markers such as `combine.self="override"` and `combine.children="append"` to adjust how **parts of plugin configuration** are merged. They are not a general override mechanism for arbitrary XML in a POM.

Example where the child wants to replace the entire inherited `configuration` for a specific plugin:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration combine.self="override">
        <failIfNoTests>true</failIfNoTests>
    </configuration>
</plugin>
~~~

This is an XML snippet placed inside `<build><plugins>` of the child POM, not a complete POM. `combine.self="override"` makes this configuration replace the parent's corresponding configuration; this can **drop other options** such as `systemPropertyVariables` configured in the parent. Use it only when you truly want to replace the entire element.

If you do **not** want a parent plugin to propagate down to children, you can set:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <inherited>false</inherited>
    <executions>
        <execution>
            <id>parent-only-action</id>
            <phase>validate</phase>
            <goals><goal>run</goal></goals>
            <configuration>
                <target><echo message="Only in parent"/></target>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is a **plugin snippet** in the parent illustrating the `inherited=false` element; do not add it to a project just to test if it introduces unwanted behavior in the `validate` phase. A plugin executing in the parent with inheritance disabled simply means children do not receive this declaration from the parent; a child can still declare and run that plugin on its own.

At the `<execution>` level, you can also specify `<inherited>false</inherited>` to block only one specific execution. This is useful when a parent wants to share certain executions while keeping another task exclusive to the parent.

## 8. Complete Example: Parent POM + Inheriting Java 17 Project

This example can be created locally and run with JDK 17+, a compatible Maven 3.9.x, and repository access when plugins/dependencies need to be downloaded.

Goal: the parent manages **groupId/version**, Java release, JUnit version, and plugin versions; the child selects the JUnit dependency, defines its own artifactId, **overrides a property**, and inherits the Surefire configuration.

Structure:

~~~text
inheritance-demo/
├── pom.xml                           # Parent and also aggregator
└── service-core/
    ├── pom.xml                       # Child
    └── src/
        ├── main/java/org/example/Greeting.java
        └── test/java/org/example/GreetingTest.java
~~~

### 8.1. Parent: `inheritance-demo/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>company-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <name>Company Parent</name>

    <modules>
        <module>service-core</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <demo.mode>parent</demo.mode>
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
            </plugins>
        </pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <configuration>
                    <systemPropertyVariables>
                        <demo.mode>${demo.mode}</demo.mode>
                    </systemPropertyVariables>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Note: `<modules>` causes the root POM to **aggregate** the `service-core` module when running the reactor at the root. Meanwhile, the child POM in section 8.2 has `<parent>` for **inheritance**. These two relationships are conceptually independent but are used together in this example.

### 8.2. Child: `service-core/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example</groupId>
        <artifactId>company-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>service-core</artifactId>
    <name>Service Core</name>

    <properties>
        <demo.mode>service</demo.mode>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

Reading both POMs together:

- The child has `artifactId=service-core` and `name=Service Core` declared on its own.
- The child **has no `groupId`/`version`**, yet receives `org.example` and `1.0.0` from the parent.
- The child **does not declare `packaging`**, so it uses the default `jar`, not the parent's `pom`.
- The child declares JUnit with only groupId/artifactId; version `5.11.4` and scope `test` come from the parent's `dependencyManagement`.
- Property `demo.mode=service` **overrides** the inherited `demo.mode=parent`.
- The child's build receives the Surefire configuration from the parent's `build/plugins`; `<demo.mode>${demo.mode}</demo.mode>` is evaluated using the child's effective property, so the test JVM receives `demo.mode=service`.
- The Compiler Plugin and Surefire Plugin receive their managed versions from the parent's `pluginManagement`; the default lifecycle goals for `jar` packaging will use them.

### 8.3. Java Source: `service-core/src/main/java/org/example/Greeting.java`

~~~java
package org.example;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "Hello from child";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

This is a standalone Java program using no external libraries, valid for Java 17.

### 8.4. Unit Test: `service-core/src/test/java/org/example/GreetingTest.java`

~~~java
package org.example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void verifiesInheritedBuildConfiguration() {
        assertEquals("Hello from child", Greeting.message());
        assertEquals("service", System.getProperty("demo.mode"));
    }
}
~~~

The test verifies two things: the main code works, and the inherited Maven Surefire configuration passed the **child's** `demo.mode` property into the test JVM. `junit-jupiter` comes from the dependency in the child with version/scope managed in the parent.

### 8.5. Build, Run, and Inspect Outputs

From the root directory `inheritance-demo/`:

~~~bash
mvn -B -ntp clean verify
java -cp service-core/target/classes org.example.Greeting
~~~

If the build and tests complete successfully, the **exact stdout of the `java` command alone** is:

~~~text
Hello from child
~~~

The Maven command produces its own logs; there is no need to match every log line. Key output files:

~~~text
service-core/target/
├── classes/org/example/Greeting.class
├── test-classes/org/example/GreetingTest.class
├── surefire-reports/
│   ├── TEST-org.example.GreetingTest.xml
│   └── org.example.GreetingTest.txt
└── service-core-1.0.0.jar
~~~

The `target/` directory may contain additional metadata from the compiler, resources, and plugins. The parent with `packaging=pom` does not produce a main JAR like the child does.

How to inspect the effective model:

~~~bash
mvn -pl :service-core help:effective-pom
mvn -pl :service-core dependency:tree
mvn -pl :service-core help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn -pl :service-core help:evaluate -Dexpression=project.version -q -DforceStdout
~~~

In the last two `help:evaluate` commands, the expected values are `org.example` and `1.0.0` respectively (the Help Plugin may print additional warnings in some environments). In the effective POM, look for `maven.compiler.release=17`, `demo.mode=service`, the Surefire configuration, the JUnit dependency, and plugin versions. `dependency:tree` shows the child's actual dependencies, not just those listed in `dependencyManagement`.

If you use the Maven Wrapper, replace `mvn` with `./mvnw` on Unix/macOS, or `.\mvnw.cmd` on Windows. The example does not generate a Wrapper automatically.

## 9. Parent POM and Aggregator POM: Two Distinct Relationships

Multi-module projects often have a parent that both contains `<modules>` and serves as the `<parent>` for those modules. However, distinguish:

**Inheritance** is declared in the **child**:

~~~xml
<parent>
    <groupId>org.example</groupId>
    <artifactId>company-parent</artifactId>
    <version>1.0.0</version>
</parent>
~~~

**Aggregation** is declared in the **aggregator**:

~~~xml
<modules>
    <module>service-core</module>
    <module>service-api</module>
</modules>
~~~

These snippets are **POM fragments**, not complete XML projects. These relationships can exist independently:

- A project can inherit a parent **published elsewhere** without being listed in that parent's modules list.
- An aggregator can gather a project that **does not declare the aggregator as its parent**.
- Parent and aggregator can be the same POM if the team intentionally designs it that way.
- `<modules>` is used by the Maven **reactor** to discover and order projects during a multi-module build; it does not automatically add a module to another module's dependency classpath.
- If `service-api` needs classes from `service-core`, it must declare a dependency on `org.example:service-core` with the appropriate version; sharing a parent/aggregator is not enough.

When running from the root:

~~~bash
mvn clean verify
mvn -pl :service-core test
mvn -pl :service-api -am verify
~~~

The last command only applies if you have created `service-api` and added it to the reactor; it illustrates `-pl` for selecting a module and `-am` for building required module dependencies as well. In the **sample project in section 8, which only has `service-core`**, use the first two commands. Do not copy commands for modules that do not exist yet.

## 10. Parent Profiles and What Gets Inherited

A common misconception is: "If the parent has profile id `ci`, the child definitely has that same profile." **Structurally wrong:** profile definitions are not copied verbatim into the child's `<profiles>`. Maven evaluates profiles in the corresponding model context; **the effects of an active profile** on the parent can be inherited.

For example, the parent has:

~~~xml
<profiles>
    <profile>
        <id>ci</id>
        <activation>
            <property>
                <name>env.CI</name>
            </property>
        </activation>
        <properties>
            <demo.mode>ci</demo.mode>
        </properties>
    </profile>
</profiles>
~~~

This is an addition inside the parent's `<project>`. When the environment variable `CI` is visible to Maven as property `env.CI` and the profile is activated, the parent model can receive the profile's configuration effects. The child continues to apply its own override rules, so in the section 8 example, if the child pins `<demo.mode>service</demo.mode>`, inspect the effective POM to see the final value after Maven merges them.

Do not rely on matching profile IDs between two POMs as if it were the same inherited profile. To inspect actual state:

~~~bash
mvn -pl :service-core help:active-profiles
mvn -pl :service-core help:effective-pom
~~~

Note: a profile defined in `settings.xml` and a profile in a POM have different configuration source rules. When applying profiles across multiple modules, test on the exact CI runner and Maven version used by the project.

## 11. Super POM and Configuration Resolution Order

Maven includes the **Super POM**, which supplies defaults such as repositories and certain build/lifecycle configurations. When a child inherits a parent, Maven constructs the final model from multiple layers:

~~~text
Super POM + Maven defaults
             |
             v
Organization Parent POM
             |
             v
Child POM (own declarations and overrides)
             |
             v
Activated profiles + environment settings
             |
             v
Effective model used to execute plugins/lifecycle
~~~

This is a **conceptual diagram**, not an exact representation of every step order in Maven Model Builder; profiles can be activated and applied to the model early before inheritance merging.

Do not assume every value follows a simple "child always wins" rule: plugin configurations, dependency management, profiles, repositories, and URL metadata have their own merge rules. To resolve real discrepancies, use the **effective POM** combined with plugin documentation and build logs.

**Example:** A child defining `<maven.compiler.release>21</maven.compiler.release>` can replace the parent's `17`, but the JDK running Maven must still support Java release 21; overriding a property does not install a JDK.

## 12. Common Errors When Configuring POM Inheritance

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `Non-resolvable parent POM` | Parent is missing from repository, wrong path, unreachable repo, or wrong version. | Compare `groupId/artifactId/version` and `relativePath`; check repository connectivity. |
| Parent has `<packaging>pom</packaging>`, child produces no JAR | Child lacks a proper lifecycle, missing sources, failed build, or wrong packaging type. | Check child effective POM and `mvn -pl :child package`. |
| Child does not use dependency version from parent | Parent placed it in the wrong section, child specifies a different version, or another BOM/management applies. | Compare `dependencyManagement` vs `dependencies` and run `dependency:tree`. |
| Plugin placed in `pluginManagement` does not run its goal | Only version/config is managed; plugin is not declared or bound to an execution. | Check `build/plugins`, lifecycle bindings, and effective POM. |
| Plugin suddenly runs in every child | Parent placed an execution in `build/plugins` and allows inheritance. | Look up execution, `inherited`, and phase in effective POM. |
| Child uses an unexpected property value | Property overridden in child, active profile, CLI `-D`, or settings. | Run `help:effective-pom`/`help:evaluate` with the exact profiles. |
| Child does not pick up parent profile by name | Profile definitions are not inherited. | Check active profile effects and the effective model. |
| Modules share a parent but cannot reference each other's classes | POM inheritance does not create Java dependencies. | Add inter-module dependencies and check the reactor. |
| Build from root succeeds, building child standalone fails | Parent/sibling artifacts have not been resolved from filesystem/repository. | Check `relativePath`, local repo, module dependencies, and reactor setup. |
| Duplicate plugin or execution reported | Parent and child plugin/configurations declared or merged improperly. | Check execution `id`s; declare a plugin only once in the same build list. |

In multi-module projects, do not randomly tweak parent paths to work around errors. A parent resolved by Maven must have **coordinates matching** the child's `<parent>`; `relativePath` only assists Maven in locating the right POM artifact.

## 13. Best Practices for Designing Parent POMs

1. **Place truly shared settings in the parent.** Properties like Java release/encoding, core plugin versions, repositories, and organization metadata are good candidates.
2. **Use `dependencyManagement` to manage versions**, letting each child declare the dependencies it needs. Only put dependencies into the parent's `dependencies` when you genuinely want every child to receive them.
3. **Use `pluginManagement` for versions/defaults**, and `build/plugins` for plugins that children need activated or whose executions they should inherit. Consider `<inherited>false</inherited>` for steps that should only run at the parent.
4. **Keep child-specific `artifactId`, `name`, and packaging in the child.** A parent has `packaging=pom` but does not force artifact types onto children.
5. **Separate parent and aggregator roles.** If you want to build together in a reactor, add `<modules>` to the aggregator; if you want to share configuration, add `<parent>` to each child.
6. **Version the parent clearly and plan upgrades.** Children should point to a specific released parent version or the right parent source in the repository; changing the parent can alter the entire effective model.
7. **Do not store credentials in a parent POM.** Use `settings.xml`/a secret manager for repository access details.
8. **Inspect the effective POM of a representative child** before rolling out changes across the whole project. Run tests and verify the impact of plugins/executions on modules with different packaging types.

When reviewing a pull request that modifies a parent, focus on changes that can affect multiple modules: managed dependency versions, inherited plugin executions, Java release, profiles, and repositories. A single line changed in a parent can make every child build differently than before.

## 14. Self-Check Questions

1. **Does a child need to redeclare `groupId` and `version`?** No, if it wants to inherit the parent's two values; however, the child still needs its own `artifactId`.
2. **If a parent uses `pom` packaging, does the child default to `pom`?** No. The child's default packaging is normally `jar` unless declared otherwise.
3. **The parent puts JUnit in `dependencyManagement` and the child has no `dependencies`: does JUnit automatically go onto the classpath?** No. The parent only manages coordinates/versions; the child must opt into the dependency.
4. **If the parent puts a plugin in `pluginManagement`, does Maven automatically run that plugin?** Not for any arbitrary plugin. It is used when the plugin is declared/invoked or appears in an appropriate lifecycle binding.
5. **If a child needs classes from a sibling, is sharing the same parent enough?** No. A dependency between the two Maven artifacts is required, not a parent relationship.
6. **Does a `ci` profile defined in the parent appear verbatim in the child's profiles list?** No. Only the effects of an activated profile in the parent can enter the child's effective model.
7. **How do you find out which plugin and dependency versions a child actually inherits?** Inspect `help:effective-pom`, `dependency:tree`, and plugin logs under the exact build/profile.
8. **Why should direct plugin executions in a parent be restricted?** Because they can be inherited and executed across many children, causing unintended effects if `inherited`/phases are not controlled.

## 15. Official References

- [Apache Maven — Introduction to the POM: Project Inheritance, Aggregation, and Super POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html).
- [Apache Maven — POM Reference: Inheritance, Dependency Management, Plugins](https://maven.apache.org/pom.html).
- [Apache Maven — Introduction to Build Profiles: Profile Inheritance](https://maven.apache.org/guides/introduction/introduction-to-profiles.html).
- [Apache Maven — Guide to Working with Multiple Modules (Maven 3)](https://maven.apache.org/guides/mini/guide-multiple-modules.html).
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html).
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html).

**Remember:** A parent POM lets children share **Maven configuration**: default coordinates, properties, dependency management, shared dependencies, plugins/build/reporting, and metadata. Children retain their own `artifactId`, name, packaging, and source code. To see what is actually inherited, read the **effective POM** of that specific child; to build multiple modules together, use **reactor/aggregation**; and to use classes from another module, declare a **dependency**.
