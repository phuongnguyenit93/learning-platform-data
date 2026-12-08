# Plugin Dependencies and Class Realms Isolated from the Application in Maven

## 1. Objectives and Foundational Concepts

A Maven project can use both **application Java libraries** (project dependencies) and **Maven plugins** (Compiler, Surefire, Resources, AntRun...) to build, test, and package. Plugins are also Java code, so they can depend on other JARs. However, Maven **does not dump all JARs into one global classpath**.

Key idea to remember:

> **A plugin's dependencies are resolved into the plugin's class realm** (*plugin class realm*) and are not automatically added to the compile/test/runtime classpath of application code. Conversely, dependencies declared for the application do not automatically leak into a plugin realm.

Therefore, the following three questions are completely different:

1. Does `src/main/java` want to use `org.apache.commons.lang3.StringUtils`? → Declare `commons-lang3` in **`<project><dependencies>`** with the appropriate scope.
2. Does a Maven goal need a library for **the plugin itself** to execute its task? → Check whether the plugin already provides that library; when genuinely needed, add it under **`<build><plugins><plugin><dependencies>`**.
3. Do unit tests want to call JUnit? → Declare JUnit in **project dependencies with `test` scope**, not relying on whatever JUnit Maven Surefire Plugin uses internally.

Do not confuse Maven Java plugins with IDE plugins, Java annotation processors, servlet containers, or a "plugin" loaded by an application via SPI. Those mechanisms may involve classloading, yet they are not the same concept.

**Scope of this lesson:** how Maven builds class realms, where plugin dependencies go, their relationship with project classpaths and `pluginManagement`, how to debug conflicts, and a runnable Java 17/Maven example.

## 2. Distinguishing Project Dependencies and Plugin Dependencies

Two XML blocks look similar, yet different placements produce different outcomes.

**Project dependency**, serving the module's own source code or runtime:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.17.0</version>
    </dependency>
</dependencies>
~~~

This snippet must sit directly under `<project>`. With the default `compile` scope, Commons Lang participates in project compile/runtime/test classpaths per Maven rules. Application code can import `StringUtils`.

**Plugin dependency**, adding a library solely for one plugin:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <version>3.2.0</version>
            <dependencies>
                <dependency>
                    <groupId>ant-contrib</groupId>
                    <artifactId>ant-contrib</artifactId>
                    <version>1.0b3</version>
                    <exclusions>
                        <exclusion>
                            <groupId>ant</groupId>
                            <artifactId>ant</artifactId>
                        </exclusion>
                    </exclusions>
                </dependency>
            </dependencies>
        </plugin>
    </plugins>
</build>
~~~

This is an XML snippet that must reside inside a valid POM. Here, Ant-Contrib adds Ant tasks for **Maven AntRun Plugin**. It **does not** become a project dependency merely because the Ant-Contrib JAR can be found in the local Maven repository.

| Aspect | Project `dependencies` | `plugin/dependencies` |
| --- | --- | --- |
| Who needs the JAR | Application source/test/runtime per scope | Code of one Maven plugin |
| Declaration location | `project/dependencies` | `project/build/plugins/plugin/dependencies` |
| Classpath/class realm | Compile, test, and runtime classpaths built by plugins/build tools | Plugin class realm of that plugin |
| Normal `dependency:tree` | Displays the project's graph | **Does not** show the plugin's full internal graph |
| Automatically lets main Java code import library? | Yes, if scope and resolution match | **No** |
| Automatically lets plugin load library? | Not necessarily | Provided in appropriate plugin resolution/realm |
| Transitive resolution | Follows project dependency graph and scopes | Follows graph/resolution applied to the plugin |
| Managed via `project/dependencyManagement` | Yes | **Does not apply to force versions of a plugin's internal libraries** |

**Note:** plugin dependencies should not be treated as something to throw in whenever an error occurs. A plugin already ships with a dependency set published and tested for its version. Arbitrarily overriding internal JAR versions easily breaks compatibility.

## 3. How Does Maven Use Classloaders and "Realms"?

Maven uses **Plexus Classworlds** to build a classloader graph. In this model, a *realm* is a classloading space with specific JARs and import relationships, preventing all components from sharing an uncontrolled flat class pool.

Conceptual diagram:

~~~text
Java runtime (platform classes)
                |
                v
System/bootstrap classloader
                |
                v
Maven Core / Maven API
                |
       +--------+------------------+
       |                           |
       v                           v
Project/build-extension context    Plugin realm: compiler
       |                             - maven-compiler-plugin.jar
       |                             - plugin's own dependencies
       |
       +--------------------------> Plugin realm: antrun
       |                             - maven-antrun-plugin.jar
       |                             - plugin's own Ant dependencies
       |                             - optional ant-contrib plugin dependency
       |
       +--------------------------> Plugin realm: surefire
                                     - maven-surefire-plugin.jar
                                     - plugin's own dependencies

Project compile/test/runtime classpaths:
  are obtained through MavenProject and passed to tools/JVMs;
  they are NOT automatically copied into each plugin realm.
~~~

The diagram simplifies classloader imports and does not show every internal realm of every Maven version. According to the official *Guide to Maven Classloading*:

- Maven Core holds Maven's own libraries.
- The Maven API realm exposes published API packages to plugins, rather than blindly exposing every internal Core implementation detail.
- Maven maintains a project realm and realms for build extensions per the Classworlds model.
- A **normal plugin has its own classloader/plugin realm**, importing from the project realm per Maven's mechanism.
- **A plugin realm does not automatically contain project dependencies or project build outputs.** A plugin can ask `MavenProject` for those classpaths, then explicitly construct a classloader or fork a JVM to perform work.
- When Maven invokes a plugin, the *thread context classloader* can be set to the plugin's classloader while the goal executes.
- Some plugins create a **custom classloader** for the tool they run; that custom loader does not automatically import classes back into the plugin realm.

Subtle point: **"isolated plugin realm" does not mean a security sandbox.** Plugins execute arbitrary code and can access the filesystem, network, and environment variables with the permissions of the Maven process. Classloader isolation separates **visibility and versions** of Java classes, **not** access privileges.

## 4. Why Must Maven Separate Class Realms?

If every plugin and every project shared a single classpath, conflicts would arise easily:

~~~text
Application needs commons-lang3 3.x
Plugin A needs one version of plexus-utils
Plugin B needs a different version of plexus-utils
Maven Core needs its own API/implementation to run
~~~

In a flat classloader, a class with the same *fully qualified class name* can normally only be defined once by that loader. If a component receives the wrong binary version, errors can occur:

~~~text
java.lang.NoSuchMethodError
java.lang.NoClassDefFoundError
java.lang.LinkageError
java.lang.ClassCastException
~~~

**Plugin realms reduce the risk of conflicts** between plugins' internal dependencies. Two plugins can use separate JAR sets without forcing the Java project to share a single version with both.

However, isolation is not absolute: plugins also import from Maven API/project realms, can receive classes from exposed realms, and can create custom classloaders. Some classloading errors depend on **which classes are shared** and which loader defined them. Thus, do not assume every `ClassCastException` means "missing dependency"; inspect the stack trace and actual classloaders.

What Maven **does not** do automatically for you:

- Does not guarantee every plugin version is compatible with the running Maven Core/JDK.
- Does not guarantee overriding a JAR in plugin dependencies is binary-compatible with the plugin.
- Does not create a single shared classpath across all plugins.
- Does not block malicious plugins from acting on the machine.
- Does not bundle plugin libraries into the app's main JAR.

## 5. Who Manages a Plugin's Dependency Graph?

Each Maven plugin is an artifact, usually with `maven-plugin` packaging and **its own published POM**. Maven resolves the plugin artifact along with transitive dependencies from the plugin descriptor/POM and effective configuration. Even when a project **declares no `<plugin><dependencies>`**, the plugin can still require and download its own internal libraries from repositories.

Conceptual flow:

~~~text
pom.xml declares maven-antrun-plugin:3.2.0
                   |
                   v
Maven Plugin Resolution
  - resolve plugin artifact/POM
  - read plugin dependencies, transitive dependencies
  - combine additional dependencies declared in project plugin config
                   |
                   v
Plexus Classworlds creates/reuses relevant plugin realm
                   |
                   v
Maven executes plugin goal (for example antrun:run)
                   |
          +--------+---------+
          |                  |
          v                  v
Plugin's own libraries     Maven APIs/project model
                            (as exposed/imported)
                   |
                   v
Goal may request project compile/test/runtime classpath
or create extra loaders/fork JVM as needed.
~~~

For example, AntRun Plugin officially depends on Ant. If a project adds Ant-Contrib under `<plugin><dependencies>`, Maven's resolver adds Ant-Contrib (and appropriate transitive dependencies) so AntRun can load that library's tasks. **This modifies plugin resolution**, not the project compile classpath.

Conversely, if a project declares Ant-Contrib under `<project><dependencies>`, the project graph can contain Ant-Contrib, yet AntRun **cannot by default see those classes directly inside its own plugin realm**. If a plugin needs custom tasks, follow the mechanism documented by that plugin.

## 6. Goal, Phase, Plugin Declaration, and Class Realm: Not the Same Thing

A plugin dependency is only meaningful when there is a **plugin being resolved/used**. Keep these concepts separate:

| Concept | Example | Role |
| --- | --- | --- |
| Plugin | `org.apache.maven.plugins:maven-antrun-plugin:3.2.0` | Maven artifact containing code to execute goals. |
| Goal | `antrun:run` | Specific task provided by the plugin. |
| Phase | `validate`, `compile`, `test` | Position in the Maven lifecycle. |
| Plugin execution | `<execution><phase>validate</phase><goals><goal>run</goal>...` | Configuration binding a goal to the lifecycle. |
| Plugin dependency | `ant-contrib:ant-contrib:1.0b3` in `plugin/dependencies` | Adds JARs so the plugin can load classes. |
| Plugin class realm | Realm Maven creates to execute the plugin | Plugin's isolated classloading space. |
| Project dependency | JUnit Jupiter `scope=test` | Library in the project's test graph, not the plugin realm. |

**Adding a plugin dependency never makes Maven automatically run extra goals.** A goal needs a lifecycle binding, a plugin execution, or direct invocation. Conversely, a plugin goal can still run with zero project dependencies if it only performs standalone build work.

Run:

~~~bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-antrun-plugin:3.2.0 -Dgoal=run -Ddetail
~~~

to view the goal description and published parameters. This command uses **Maven Help Plugin** to describe AntRun; it does not run `antrun:run` and does not prove Ant-Contrib loaded successfully. To verify execution, run the corresponding goal or binding.

## 7. Complete Java 17 Example: Plugin Uses Ant-Contrib, Application Does Not

The following example uses:

- **A Java 17 application** calling only JDK classes, importing neither Ant nor Ant-Contrib.
- **JUnit Jupiter** as a project test dependency with `scope=test`.
- **Maven AntRun Plugin 3.2.0** running an Ant task during `validate`.
- **Ant-Contrib 1.0b3** as an **AntRun Plugin dependency**, loading the `if` task from `maven.plugin.classpath`.
- **Compiler Plugin and Surefire Plugin** pinned to compile Java 17 and run JUnit.
- Objective: when `mvn clean verify` succeeds, Ant-Contrib works during the build while **never becoming a project compile/runtime dependency**.

The Ant-Contrib example follows the exact `taskdef resource=... classpathref="maven.plugin.classpath"` mechanism in official Maven AntRun Plugin docs. Ant-Contrib is an old library used here to demonstrate classloading; in production, review maintenance/security status and prefer modern tools.

Structure:

~~~text
plugin-realm-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/org/example/realm/App.java
    └── test/
        └── java/org/example/realm/AppTest.java
~~~

### 7.1. Complete `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>plugin-realm-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <!-- Project test classpath only -->
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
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
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.2.0</version>
                <executions>
                    <execution>
                        <id>check-plugin-realm</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <!-- Load Ant-Contrib task definitions using
                                     the plugin's classpath, not app classes. -->
                                <taskdef
                                    resource="net/sf/antcontrib/antcontrib.properties"
                                    classpathref="maven.plugin.classpath"/>
                                <if>
                                    <equals arg1="ready" arg2="ready"/>
                                    <then>
                                        <echo message="plugin-task=OK"/>
                                    </then>
                                </if>
                            </target>
                        </configuration>
                    </execution>
                </executions>

                <dependencies>
                    <!-- Plugin dependency, NOT project dependency -->
                    <dependency>
                        <groupId>ant-contrib</groupId>
                        <artifactId>ant-contrib</artifactId>
                        <version>1.0b3</version>
                        <exclusions>
                            <!-- Ant-Contrib's old Ant dependency should not
                                 replace the Ant used by modern AntRun. -->
                            <exclusion>
                                <groupId>ant</groupId>
                                <artifactId>ant</artifactId>
                            </exclusion>
                        </exclusions>
                    </dependency>
                </dependencies>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**This is a complete standalone POM.** Note the key points:

1. `ant-contrib` resides **inside Maven AntRun Plugin's `<dependencies>`**, not in `project/dependencies`.
2. `<taskdef>` uses `classpathref="maven.plugin.classpath"`, an Ant path reference provided by Maven AntRun Plugin.
3. `<if>` is an Ant-Contrib task; once `taskdef` loads successfully, the task becomes available.
4. `<exclusions>` only excludes the legacy Ant dependency under the Ant-Contrib plugin dependency branch, preventing interference with AntRun's current Ant. It **does not alter the app's JDK**.
5. `<phase>validate</phase>` causes the task to run in the lifecycle, even before compilation. Changing the phase moves when it runs; not needed for this lesson.
6. `junit-jupiter` is a project test dependency for test sources, not a plugin dependency of AntRun.
7. `maven.compiler.release=17` requests compilation targeting Java 17, though it **does not install JDK 17** on the machine.

### 7.2. Main Source `App.java`

Place the file at `src/main/java/org/example/realm/App.java`:

~~~java
package org.example.realm;

public final class App {
    private App() {
    }

    public record Message(String text) {
    }

    public static String message() {
        return new Message("main-only").text();
    }

    public static void main(String[] args) {
        System.out.println("app=" + message());
    }
}
~~~

The code uses `record` supported in Java 17 and only JDK classes. It **does not import Ant-Contrib**. Even though Ant-Contrib is absent from the project compile classpath, `App.java` compiles cleanly.

### 7.3. Unit Test `AppTest.java`

File `src/test/java/org/example/realm/AppTest.java`:

~~~java
package org.example.realm;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void mainMessageWorksWithoutBuildPluginLibraries() {
        assertEquals("main-only", App.message());
    }
}
~~~

The test depends on JUnit in `test` scope. It has no reason to import Ant-Contrib. Surefire runs tests with a test execution classpath containing `target/classes`, `target/test-classes`, and required test dependencies; that does not change the compile classpath of `App.java`.

### 7.4. Build Command and Output

Requirements: JDK 17+, Maven 3.9.x or plugin-compatible version, ability to download dependencies/plugins from trusted repositories.

In `plugin-realm-demo`:

~~~bash
mvn -B -ntp clean verify
~~~

Key sequence: Maven runs the `validate` phase with `antrun:run`, then proceeds through compile, test-compile, test, package, and verify per the `jar` lifecycle. If Ant-Contrib resolves and loads successfully, AntRun logs contain the **message**:

~~~text
plugin-task=OK
~~~

*This is the message content produced by Ant `echo`; full logs may include prefixes like `[echo]`, timestamps, or INFO levels depending on the Maven/Ant logger. Do not treat that line as fixed stdout for the entire `mvn` command.*

After building, run the application:

~~~bash
java -cp target/classes org.example.realm.App
~~~

**Exact stdout of the Java command alone:**

~~~text
app=main-only
~~~

The application needs no Ant-Contrib, AntRun, or JUnit on its runtime classpath because main code uses only the JDK. This is the clearest illustration: **the build uses Ant-Contrib in the plugin realm, while the application runs standalone without the Ant-Contrib JAR**.

After a successful build, typical outputs:

~~~text
target/
├── classes/org/example/realm/App.class
├── classes/org/example/realm/App$Message.class
├── test-classes/org/example/realm/AppTest.class
├── surefire-reports/
│   ├── TEST-org.example.realm.AppTest.xml
│   └── org.example.realm.AppTest.txt
└── plugin-realm-demo-1.0.0.jar
~~~

The tree shows only the key files; plugins may create additional metadata/directories. `App$Message.class` is the nested record class. The main JAR normally contains `App` and the nested record, **without automatically bundling Ant-Contrib or JUnit test JARs**.

### 7.5. Verifying Ant-Contrib Is Not a Project Dependency

Run:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

In the sample POM's project dependency graph, you will see `junit-jupiter` in `test` scope along with its transitive dependencies. **Ant-Contrib is not in `project/dependencies`**, so normally it does not appear as a project dependency in this tree. Yet Maven still must resolve Ant-Contrib for the AntRun goal during `validate`.

Do not conclude from its absence in `dependency:tree` that Ant-Contrib **was never downloaded anywhere**. It is downloaded per the **plugin dependency graph**; the plugin realm and project dependency graph are two distinct sets.

## 8. Controlled Failure Experiments: What Happens When Placed in the Wrong Section?

After successfully running Section 7's example, consider three **hypothetical** changes below. **Do not apply these changes to the sample POM when you want to keep the runnable example working.**

### Case A: Moving Ant-Contrib to Project Dependencies

If you remove Ant-Contrib from `<plugin><dependencies>` and add it directly to `<project><dependencies>`, application code can receive Ant-Contrib classes on the project classpath per scope. However, Maven AntRun Plugin **is not guaranteed to see them** in `maven.plugin.classpath`. The example's `taskdef` can fail because the task library is absent from the plugin classpath as required.

The fix is to **place the dependency back on the right plugin**, rather than adding Ant-Contrib into production dependencies.

### Case B: Keeping the Plugin Dependency While Importing Ant-Contrib in `App.java`

Intentionally broken snippet:

~~~java
import net.sf.antcontrib.logic.IfTask;
~~~

This line **does not belong in the working `App.java` from Section 7**. Main code can fail with `package ... does not exist` because Ant-Contrib exists only in the plugin realm. AntRun successfully using the `if` task says nothing about what classes the Java compiler sees when compiling application sources.

If application code **truly needs an API outside the JDK**, declare an appropriate **project dependency**, evaluating license, version, scope, and runtime. Never use a plugin dependency as a shortcut to supply APIs to source code.

### Case C: Adding a Direct Dependency to the App and Expecting the Plugin to Resolve It

Suppose the project has `org.apache.commons:commons-lang3` in `compile` scope. Maven Compiler Plugin can compile code using `StringUtils`, yet that does not mean Maven AntRun Plugin automatically loads Commons Lang classes inside its own plugin realm. If an Ant task actually needs Commons Lang via the plugin classloader, apply a mechanism supported by AntRun such as `<plugin><dependencies>` or a properly configured task-specific classpath.

**Key point:** Maven plugins are allowed to **create supplementary classloaders** from the project classpath when the goal is designed to do so; that is explicit goal behavior, not Maven Core dumping all project JARs into every plugin realm.

## 9. Observing Plugin Classpaths with Maven AntRun

AntRun provides Maven-related Ant path references:

~~~text
maven.compile.classpath    -> project compile classpath
maven.runtime.classpath    -> project runtime classpath
maven.test.classpath       -> project test classpath
maven.plugin.classpath     -> AntRun's plugin classpath
~~~

These are **references provided by AntRun**, not four Maven Core properties arbitrarily usable in every plugin.

To inspect them, you can **add these lines** inside AntRun's `<target>` in the sample POM:

~~~xml
<property name="project_compile_cp" refid="maven.compile.classpath"/>
<property name="project_test_cp" refid="maven.test.classpath"/>
<property name="antrun_plugin_cp" refid="maven.plugin.classpath"/>
<echo message="compile-cp=${project_compile_cp}"/>
<echo message="test-cp=${project_test_cp}"/>
<echo message="plugin-cp=${antrun_plugin_cp}"/>
~~~

This is an **Ant task XML snippet**, not a standalone POM. Output consists of machine-specific path strings; **there is no fixed stdout** to copy into a report across every OS. In the sample scenario:

- Project compile classpath does not need Ant-Contrib since main Java uses only the JDK.
- Test classpath contains JUnit test dependencies.
- AntRun's plugin classpath contains AntRun/Ant and **Ant-Contrib** declared in `plugin/dependencies`.

Do not print classpath logs in public CI without checking for internal paths, repository URLs, or user-specific directories. Use it for local debugging and remove the logging when no longer needed.

Official AntRun docs explicitly document `maven.plugin.classpath` and project classpath references, so this example has a documented basis rather than guessing classloader layout from arbitrary names.

## 10. Plugin Realm vs. Surefire's Test Execution Classpath

Maven Surefire is a common source of confusion:

~~~text
Maven invokes maven-surefire-plugin
          |
          v
Surefire plugin realm (plugin code and dependencies)
          |
          v
Goal builds test execution classpath
  target/test-classes
  target/classes
  project dependencies in test scopes
  additional configured test entries, if any
          |
          v
JUnit/TestNG provider and test execution
(optionally in a forked JVM)
~~~

JUnit imported by test sources must be in **project test dependencies**, or in a test execution mechanism supported by the plugin. Surefire having internal providers/runners **does not make the JUnit API automatically appear on the test compiler classpath if the project omits it**.

Conversely, if the test JVM throws `ClassNotFoundException`, do not blindly edit the plugin realm: the issue may lie in the test dependency graph, provider selection, fork configuration, Java module path, or Surefire's custom classpath configuration.

Similarly, Maven Compiler Plugin uses the **project compile classpath** to perform compilation. It has its own plugin realm for its own code/plugin dependencies, yet **does not automatically turn the compiler realm into `javac`'s classpath**.

**Note for Java 9+:** Plugins may use the **module path** (JPMS) instead of the classpath for modular sources depending on version/configuration. Having `<dependency>` resolve is not enough to guarantee a named module can read every package; check `module-info.java`, `requires`, and `exports`.

## 11. `pluginManagement`, Inheritance, and Plugin Dependencies

In a parent POM, `pluginManagement` manages versions, configurations, and defaults for plugins that children will use:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.2.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

This is a parent POM configuration snippet. If a child declares AntRun in `build/plugins`, the plugin version can come from parent `pluginManagement`. However, **merely listing AntRun in `pluginManagement` does not cause `antrun:run` to run**. The goal still needs to be invoked or have a matching execution/lifecycle binding.

A plugin in the parent's `build/plugins` can be inherited by children (unless restricted with `<inherited>false</inherited>`) and apply executions across multiple modules. If you add a **plugin dependency** to a plugin in the parent, it can affect the plugin realm across multiple children. Before changing plugin-level libraries in the parent, verify every module that executes that plugin.

**Project `dependencyManagement` is not `pluginManagement`.** Specifically:

- `dependencyManagement` manages project dependencies (and related transitive resolution).
- `pluginManagement` manages Maven plugins and their configurations.
- `plugin/dependencies` adds JARs serving the plugin itself.
- An entry in project `dependencyManagement` **does not automatically override transitive library versions of a Maven plugin**.

For example, declaring `commons-lang3` 3.17.0 in the app's `dependencyManagement` does not automatically alter the Commons Lang version a plugin uses internally. To affect a plugin, inspect the plugin version and plugin dependency mechanism; overriding internal libraries can be unsafe because the plugin expects specific binary APIs.

## 12. Why Can Plugin Dependencies Still Conflict Despite Isolated Realms?

Class realm isolation reduces conflicts **between plugins and the project**, but it does not eliminate conflicts **inside a single plugin realm**. For example:

~~~text
maven-antrun-plugin:3.2.0
    |
    +-- org.apache.ant:ant:1.10.x
    +-- plugin dependency ant-contrib:1.0b3
          |
          +-- transitive dependency ant:ant (old version)
~~~

If Ant-Contrib pulls in a very old Ant artifact, the graph can create version conflicts with the modern Ant used by AntRun. That is precisely why the AntRun documentation example uses:

~~~xml
<exclusions>
    <exclusion>
        <groupId>ant</groupId>
        <artifactId>ant</artifactId>
    </exclusion>
</exclusions>
~~~

This is a **snippet inside the plugin's Ant-Contrib dependency**, not a global exclusion for the whole project. It blocks the legacy `ant:ant` branch so AntRun uses the Ant library compatible with its plugin version.

Even with exclusions, **there is no guarantee every Ant-Contrib task works on every Ant/JDK version**. The learning example uses `if`, whereas production projects must evaluate plugin compatibility, library maintenance, and vulnerability status.

Another typical pitfall is forcing a newer plugin dependency version to silence a scanner warning; the plugin may lack methods provided by the older version, or Maven API/Guice/Plexus ABIs may have changed. **Prefer upgrading to a plugin release** already compatible with the newer library before manually overriding internal dependencies.

## 13. How Maven Core, API, and Build Extensions Realms Differ from Plugin Realms

In Maven 3, several additional layers should be distinguished:

| Realm | Role | Notes |
| --- | --- | --- |
| Maven Core realm | Holds libraries for Maven itself to operate. | Never arbitrarily modify the Maven installation's `lib` directory. |
| Maven API realm | Exposes published APIs to plugins/extensions. | Plugins import APIs from Maven; not every Core internal class is public. |
| Project realm | Classloader context tied to a `MavenProject` and applicable extension classes. | Does not automatically contain all project compile dependencies. |
| Plugin realm | Dedicated to regular plugins, plugin artifacts, and plugin dependencies. | Created/reused by Maven when the plugin runs. |
| Build extension realm | Dedicated to build extensions or plugins with `<extensions>true</extensions>`. | Special mechanism, unlike ordinary plugin execution. |
| Custom loader created by plugin | Built by an individual plugin to run tools, tests, code generators... | May include project classpath, plugin classpath, or both per plugin design. |

Because a plugin realm is not allowed to "see everything" automatically, many plugins use `MavenProject` APIs to obtain scoped classpaths. A Maven Mojo can declare dependency resolution requirements in its descriptor/annotations (for example, a goal requiring `runtime` resolution to know runtime artifacts). **That is a request to resolve the project graph**, not an operation copying all JARs into the plugin realm.

**Build extensions are a notable exception:** `<extensions>true</extensions>` on a plugin or `build/extensions` alters Maven's build architecture and classloading; never enable it casually just to fix a `ClassNotFoundException`. Core extensions via `.mvn/extensions.xml` load even earlier with different scope and impact; they require dedicated trust and compatibility review.

## 14. Annotation Processors and Code Generators: Another Boundary

A common misconception is that **annotation processors** always belong to Maven's plugin realm. In reality, the Java compiler can run annotation processors using a **processor path** or separate dependency mechanism depending on the compiler plugin and JDK.

For example, MapStruct/Lombok or a custom processor:

- The **Annotation API** imported by source code may be a project dependency.
- The **Annotation processor implementation** must be discovered and loaded by the compiler during compilation via `annotationProcessorPaths`, processor dependency types, or corresponding plugin/JDK mechanisms.
- **Maven Compiler Plugin** itself runs inside Maven's plugin realm.
- **`javac`/annotation processor loader** can be a separate classloader/module path created by the compiler, distinct from the plugin realm.

Do not place every annotation processor JAR into `<plugin><dependencies>` of Compiler Plugin expecting it to run automatically. Check your exact Maven Compiler Plugin version, JDK, and annotation processing documentation. Starting in JDK 23, changes to annotation processing defaults make declaring processors explicitly even more important.

Likewise, a codegen plugin can generate sources into `target/generated-sources` or fork a process; however, **generated classes** must still be added properly to project source roots/build outputs. They do not automatically become classes inside the plugin realm just because a plugin generated files.

## 15. How to Inspect Which Plugin Ran and Which Classes It Loaded

### 15.1. Check Effective Plugin Configuration

~~~bash
mvn help:effective-pom
~~~

Locate `<build><plugins>`, `<pluginManagement>`, `<executions>`, and `<plugin><dependencies>` for the plugin in question. Because parents/profiles can add or override plugins, **reading only the current module's `pom.xml` may not be enough**.

In a reactor:

~~~bash
mvn -pl :your-module help:effective-pom
~~~

`your-module` is an example name; replace it with the real module artifactId if running it. Do not run that literal command on the single-module sample project from Section 7.

### 15.2. Use Debug Logs When Needed, While Protecting Data

~~~bash
mvn -X validate
~~~

Maven debug logs typically show details about a plugin's class realm, plugin artifact resolution, and executed goals. Use them to distinguish:

- Failure resolving the plugin artifact/JAR from a repository.
- Failure loading a plugin dependency into the plugin realm.
- Classloading failure inside the test or application JVM/loader.
- Maven Core/API version compatibility errors.

**Never publish raw `-X` logs** when they contain internal repository URLs, secrets in user properties, local user paths, or CI environment details. Share only relevant excerpts after redacting sensitive data.

### 15.3. Use the Project Dependency Tree for Its Intended Purpose

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

This command is useful for the **project dependency graph**, not for listing a plugin realm. To inspect plugin dependencies, read the published plugin POM, plugin config, and Maven debug logs.

### 15.4. Run the Right Goal

~~~bash
mvn -B -ntp validate
mvn -B -ntp clean verify
~~~

In the sample project, AntRun is bound to `validate`, so both commands can execute the Ant-Contrib task. However, `validate` **has not compiled `App.java`**; to produce `target/classes/App.class` and run the app, run up to `compile` or `verify`.

Do not use `help:describe` as proof that a goal ran. It only reads plugin metadata; successful execution must be verified via logs and outputs of the executing command.

## 16. Troubleshooting Table: Which Realm Is Missing the Class?

| Symptom | Realm/area to inspect | Resolution direction |
| --- | --- | --- |
| Compiler reports `package org.apache.commons.lang3 does not exist` in main source. | **Project compile classpath** | Add project dependency with appropriate scope; verify coordinates/version. |
| Test compiler reports missing `org.junit.jupiter.api.Test`. | **Project test compile classpath** | Declare JUnit in project `scope=test`; do not expect Surefire to expose APIs to sources. |
| AntRun reports Ant-Contrib `if` task or `taskdef` resource not found. | **AntRun plugin/task classpath** | Check `plugin/dependencies`, `maven.plugin.classpath`, exclusions, and taskdef path. |
| `mvn dependency:tree` omits Ant-Contrib yet AntRun works. | Not an error | Plugin dependencies belong to a different realm from the project tree. |
| Added Ant-Contrib to project `dependencies` yet AntRun still fails to load task. | **Plugin realm** | Place in plugin dependencies and taskdef classpath properly. |
| Java app fails at runtime with `NoClassDefFoundError` for a library used by main code. | **App runtime classpath** | Include compile/runtime JARs in appropriate launcher/packaging. |
| Surefire reports test `ClassNotFoundException`/provider error. | **Test execution classpath/provider/fork** | Check Surefire logs, test dependencies, plugin version, and JPMS settings. |
| Plugin goal throws `NoSuchMethodError` from Plexus/Ant libraries. | **Plugin realm or Maven API compatibility** | Check plugin version and overridden plugin dependencies. |
| Works on one JDK but fails on another JDK. | **JDK + plugin compatibility** | Compare JDK, Maven, plugin release notes, and bytecode target. |
| Compiler has plugin dependency X yet main source cannot import X. | Two classpaths confused | Move/add dependency to project with right scope if main code actually uses X. |
| `<pluginManagement>` lists plugin yet goal never runs. | Lifecycle/execution | Activate plugin in `build/plugins`, bind goal, or invoke goal directly. |
| Maven reports `PluginResolutionException` before compiling. | Plugin repository/resolution | Check plugin coordinates, `pluginRepositories`, mirrors, policies, and network. |
| Custom task loaded yet runtime cast fails on same-named class from another loader. | Classloader identity | Check which APIs must be shared, custom loaders, and plugin/library versions. |
| Build extension causes Maven API loading error. | **Extension realm / Core API compatibility** | Check extension version, Maven 3/4 support; do not try fixing by adding app libraries. |

### Short Decision Path

~~~text
Error during main compile step?
  -> project dependencies / compile scope.

Error when compiling tests?
  -> test scope, target/classes, test compiler setup.

Error when running unit/integration tests?
  -> test execution classpath, Surefire/Failsafe, fork/module path.

Error when running "java" after Maven build?
  -> application runtime classpath and packaging.

Error in stack trace inside Maven plugin code?
  -> plugin version, plugin realm, plugin dependencies, Maven API.

Error in build extension/core before any plugin goal?
  -> extension/Core realm, Maven version and configuration.
~~~

## 17. Plugin Dependencies, Reproducibility, and Security

Because Maven plugins execute **inside a build environment with high privileges**, selecting plugins and plugin dependencies must be treated as part of the **software supply chain**.

Key recommendations:

1. **Pin plugin versions**, rather than relying on default versions that shift with Maven lifecycles/plugin discovery.
2. **Add `<plugin><dependencies>` only when needed** with documentation/tests verifying it. Adding a dependency to a plugin realm can alter version mediation and plugin behavior.
3. **Prefer modern maintained plugins** over piling on overrides to keep a very old plugin running on a new JDK.
4. **Review transitive dependencies** of plugins when advisories appear, not just the project dependency tree. Plugin graphs need separate inspection via POM/artifacts/appropriate scanning.
5. **Never download plugins from untrusted repositories.** Maven plugins are executable code on the build machine; repository/mirror settings and artifact integrity matter greatly.
6. **Never store credentials in the POM**; use settings/CI secret managers and least-privilege principles.
7. **Pin JDK/Maven** or use Maven Wrapper to reduce differences between local and CI. Maven 4 and Maven 3 have API/build/tooling changes; do not assume an old plugin behaves identically.
8. **Avoid `scope=system`** or hardcoded local JAR paths to patch plugin resolution; builds become non-reproducible across runners.
9. **Document plugin versions and override rationales** in commits/READMEs so future maintainers understand why a dependency sits under a plugin rather than the project.
10. **Test at least one clean build in CI** after changing plugin dependencies, since local caches can hide artifact resolution failures.
11. **Restrict debug logging**: if `-X` is required, strip secrets and internal details before sharing.
12. **Verify actual plugin outputs** instead of assuming a JAR's existence means the goal ran; profiles, phases, and execution conditions can still disable a plugin.

Regarding the Section 7 example, Ant-Contrib `1.0b3` is an old dependency used purely for illustration. In production projects, do not copy an old plugin dependency verbatim without assessing maintenance status and current risks.

## 18. Self-Check Questions and Checklist

### Questions

1. **Why can Java app code not import Ant-Contrib even though Maven AntRun runs the `if` task successfully?**  
   Because Ant-Contrib sits in a **plugin dependency**, loaded for AntRun; the main compile classpath does not receive it automatically.

2. **Does adding Commons Lang to `project/dependencies` automatically add the same JAR to every plugin realm?**  
   No. Plugins have separate classloading and may construct other loaders by design, yet Maven Core does not copy project deps into every plugin realm.

3. **Does `dependency:tree` show the full graph of `maven-antrun-plugin`?**  
   No. It displays the project dependency graph; inspect plugin POMs/config/logs for plugin realms.

4. **Where is JUnit placed when used by test sources?**  
   In `project/dependencies` with `scope=test` as appropriate; do not confuse it with Surefire Plugin's internal libraries.

5. **If a plugin is only declared in `pluginManagement`, does the Ant-Contrib task run automatically?**  
   No. The plugin must actually be used and its goal bound or invoked.

6. **Is a plugin class realm a sandbox preventing a plugin from writing files or accessing the network?**  
   No. It isolates classloading/version visibility, not security privileges.

7. **Why does the AntRun snippet use `classpathref="maven.plugin.classpath"`?**  
   So Ant loads Ant-Contrib task definitions from the **plugin's** classpath instead of the project's compile/test classpath.

8. **If the same class name appears in two realms, are they always the same Java `Class`?**  
   No. Java class identity also depends on the defining classloader; different loaders can produce two `Class` objects that cannot be cast between each other.

9. **Do annotation processors belong to Compiler Plugin's plugin realm by default?**  
   No. Processors have their own processor path/classloader/module path depending on JDK/plugin configuration.

10. **When a plugin throws `NoSuchMethodError`, what should you do first?**  
    Identify the failing code/loader, plugin version, and plugin dependencies, then check Maven API/JDK compatibility instead of randomly altering project dependencies.

### Code Review Checklist

- [ ] Dependencies of **main code** sit in project `dependencies` with appropriate scope.
- [ ] Dependencies for **test code** sit in the project test graph.
- [ ] Dependencies **only for a plugin** sit under that exact plugin without polluting the project classpath.
- [ ] Plugin goals are explicitly bound/invoked; `pluginManagement` is not confused with execution.
- [ ] Plugin/dependency versions are pinned or have a compatibility management strategy.
- [ ] Transitive plugin libraries are not overridden without compatibility testing.
- [ ] Actual outputs/logs were verified, not just dependency trees or effective POMs.
- [ ] If a plugin creates custom classloaders or forks a JVM, its classpath was distinguished from the plugin realm.
- [ ] Extensions/JPMS/annotation processors were considered when classloader behavior looks unusual.
- [ ] Build was tested on CI's JDK/Maven and plugin supply-chain risks were reviewed.

## 19. Official References

- [Apache Maven — Guide to Maven Classloading](https://maven.apache.org/guides/mini/guide-maven-classloading.html): core/API/project/plugin/build-extension realms and plugin dependency mechanics.
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): `build/plugins`, project dependencies, and plugin management.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): structure of `<plugins>`, `<plugin><dependencies>`, inheritance, and dependency management.
- [Maven AntRun Plugin — Using tasks not included in Ant's default jar](https://maven.apache.org/plugins/maven-antrun-plugin/examples/customTasks): Ant-Contrib plugin dependency example, legacy Ant exclusion, and `maven.plugin.classpath`.
- [Maven AntRun Plugin — Using the classpaths](https://maven.apache.org/plugins/maven-antrun-plugin/examples/classpaths.html): compile/runtime/test/plugin path references provided by AntRun.
- [Maven AntRun Plugin — antrun:run](https://maven.apache.org/plugins/maven-antrun-plugin/run-mojo.html): goal executing Ant targets.
- [Maven Surefire Plugin — Configuring the Classpath](https://maven.apache.org/surefire/maven-surefire-plugin/examples/configuring-classpath.html): how the test execution classpath is constructed.
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): project dependency tree and diagnostic limitations.
- [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): viewing plugin configurations merged from parents/profiles.

**Conclusion:** Maven plugins have **their own dependency graphs and plugin class realms**, distinct from the application's compile/test/runtime classpaths. `project/dependencies` serves Java sources and runtime; `plugin/dependencies` serves a specific plugin's code. A plugin may explicitly request project classpaths or construct custom loaders, yet Maven **never merges all class realms into one**. When encountering classloading failures, determine **which goal is running and which loader lacks the class** before altering dependencies or versions.
