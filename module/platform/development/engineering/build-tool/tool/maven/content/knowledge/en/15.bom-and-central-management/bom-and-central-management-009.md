# Limitations of dependencyManagement regarding Maven plugin dependencies

## 1. Scenario: BOM locked the version, yet a plugin still uses another release

Suppose a Maven project imported a BOM or declared `dependencyManagement` to use `org.apache.commons:commons-lang3:3.14.0`. Inspecting `dependency:tree`, you see the application selects version `3.14.0`. Yet when executing a Maven plugin, debug logs show the plugin loading `commons-lang3:3.12.0` on its own classpath.

These two observations **do not contradict each other**. Maven resolves **project dependencies** and **dependencies used to execute plugins** in separate contexts. `<project><dependencyManagement>` and BOM imports **do not automatically apply version policies** to dependencies—including transitive dependencies—of Maven plugins in the same effective POM.

This limitation is explicitly stated by Apache Maven in *Introduction to the Dependency Mechanism*: project dependency management governs project dependencies, **not plugin dependencies**. To configure a dependency used by a plugin, developers must use the mechanism supported by Maven and the plugin, typically `<build><plugins><plugin><dependencies>` or specific plugin configuration; meanwhile, **the plugin's own version** should be managed via `pluginManagement`.

**Central question:** If you put `commons-lang3=3.14.0` in a BOM, will plugins necessarily switch to 3.14.0? **No.** An application and a plugin can depend on the same library coordinates yet select two different versions via two separate resolution paths.

Lesson objectives:

1. Distinguish the project dependency graph, plugin dependency graph, and plugin execution/class realm.
2. Understand accurately which parts of a POM `dependencyManagement`/BOM affect and which parts they **do not affect**.
3. Distinguish `dependencyManagement` from `pluginManagement`; avoid mistaking `pluginManagement` for a BOM covering all plugin dependencies.
4. Know how to declare `<plugin><dependencies>` to intentionally add/change a plugin dependency.
5. Use `dependency:tree`, `dependency:resolve-plugins`, `help:effective-pom`, and Maven `-X` to inspect each layer.
6. Run a Java 17 example having the same `commons-lang3` library at different versions in the application graph and the plugin realm.
7. Assess binary compatibility, security, dependency convergence, and reproducibility risks of plugin overrides.
8. Pick the right fix when a plugin error occurs without pointlessly altering the application classpath.

## 2. Three configuration blocks commonly confused

### 2.1. Project `<dependencies>` and `<dependencyManagement>`

Project dependencies reside under:

~~~xml
<project>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

The snippet above is a **structural illustration**, not a complete POM. If `<version>` is managed in `dependencyManagement`, the project can omit the version on the direct dependency:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Key effects:

- Manages versions/metadata for **project** dependencies when they appear directly or transitively under Maven rules.
- Can change which version a transitive dependency resolves to instead of using only *nearest definition*.
- Centralizes dependency policy in a parent POM or BOM.
- **Does not automatically introduce** new artifacts into the project if no dependency requests them.
- **Is not a global configuration** forcing every plugin to use that same version.

Distinguish "managing" from "using": merely declaring `commons-lang3` in `dependencyManagement` does not put `commons-lang3` on the application classpath.

### 2.2. `<build><plugins>` and `<pluginManagement>`

A Maven plugin is a build tool, such as Maven Compiler Plugin, Surefire Plugin, Maven Antrun Plugin, or Maven JAR Plugin. A plugin itself has an artifact/version and has dependencies to run its goals.

Plugin configuration normally lives under:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.0</version>
        </plugin>
    </plugins>
</build>
~~~

To manage **plugin** versions and configurations across multiple modules, Maven supports `pluginManagement`:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

`pluginManagement` does not automatically run an arbitrary goal. It supplies versions/configurations/executions and also plugin dependency declarations that the corresponding plugin can receive when the plugin **is used** via `<plugins>`, lifecycle bindings, or appropriate Maven contexts. Do not confuse `pluginManagement` with `dependencyManagement`, as the two elements manage **two different sets of configuration**.

### 2.3. `<plugin><dependencies>` — dependencies for plugin execution

Maven provides a dedicated configuration path for a specific plugin:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <version>3.1.0</version>
            <dependencies>
                <dependency>
                    <groupId>org.apache.commons</groupId>
                    <artifactId>commons-lang3</artifactId>
                    <version>3.12.0</version>
                </dependency>
            </dependencies>
        </plugin>
    </plugins>
</build>
~~~

**The difference:** this `<dependencies>` block inside `<plugin>` attaches the artifact to **the plugin's dependency resolution**, not the application source code's dependency list. Version `3.12.0` is declared **explicitly in the plugin dependency**, independent of version `3.14.0` managed for the project.

The same information can be declared inside a `pluginManagement` entry for that plugin, and then used by modules. That is how to **manage a specific plugin's configuration** in a parent, not a way to turn project `dependencyManagement` into a plugin BOM.

## 3. Visualizing the two dependency graphs

~~~text
Maven project: my-app
│
├── Project dependency resolution
│   ├── Project <dependencyManagement> / BOM
│   │   └── commons-lang3 : 3.14.0
│   └── <dependencies>
│       └── commons-lang3 : 3.14.0  → compile/runtime classpath
│
└── Maven build plugins
    └── maven-antrun-plugin : 3.1.0
        ├── <plugin><dependencies>
        │   └── commons-lang3 : 3.12.0
        └── other libraries per plugin POM/resolver
            → plugin class realm when goal runs
~~~

Maven creates a **plugin realm/classloader** to load the plugin's code and its appropriate dependencies. The project compile/runtime classpath is a separate context built from project dependencies. Therefore:

- Project `dependency:tree` can show `commons-lang3:3.14.0`.
- Plugin realm debugging can show `commons-lang3:3.12.0`.
- Two different versions do not necessarily conflict in the same classloader.
- A plugin **reading or processing the project classpath** is a feature of that plugin, not evidence that dependencies used to **run the plugin itself** are chosen from project `dependencyManagement`.

**Avoid making absolute statements that plugins and the project "cannot interact."** Many plugins inspect project artifacts, open application classpaths, run compilers, fork JVMs, or launch tests; they *can use* project dependencies as part of their functionality. What does not apply automatically is **project management governing the plugin's internal dependency graph**.

## 4. BOM import only manages project dependencies

A BOM (*Bill of Materials*) is a POM, usually with `<packaging>pom</packaging>` and a `<dependencyManagement>` list. A project imports a BOM using `type=pom` and `scope=import` **inside `dependencyManagement`**.

Structural example (artifact `com.example:team-bom:1.0.0` is illustrative only; do not assume it exists on Maven Central):

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>team-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

If the BOM manages `org.apache.commons:commons-lang3:3.14.0`, then `commons-lang3` can be selected as 3.14.0 for the project, subject to precedence and other declarations. Yet the BOM **does not automatically place `commons-lang3:3.14.0` into any plugin class realm**.

Points to grasp:

1. `import` scope is for `type=pom` dependencies in **project `dependencyManagement`**; there is no "import scope for plugin dependencies."
2. Entries imported by a BOM become part of the managed project dependencies list.
3. A BOM containing only `dependencyManagement` **is not equivalent to a parent POM** that can provide `pluginManagement`. Maven does not automatically import `<build><pluginManagement>` from a BOM just because you use a BOM import.
4. When an organization wants to manage **both** project dependency policy **and** plugin policy, it typically uses **BOMs for project libraries** and a **parent POM containing `pluginManagement`** (or a separately controlled plugin configuration) for build plugins.
5. A plugin dependency version can share a common property **when declared directly** inside `<plugin><dependencies>`, yet that is **property interpolation**, not automatic application of `dependencyManagement`.

Example of intentionally sharing a property:

~~~xml
<properties>
    <commons.lang3.version>3.14.0</commons.lang3.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>${commons.lang3.version}</version>
        </dependency>
    </dependencies>
</dependencyManagement>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <version>3.1.0</version>
            <dependencies>
                <dependency>
                    <groupId>org.apache.commons</groupId>
                    <artifactId>commons-lang3</artifactId>
                    <version>${commons.lang3.version}</version>
                </dependency>
            </dependencies>
        </plugin>
    </plugins>
</build>
~~~

This is a **configuration snippet of `<project>`**, not a complete POM. Both places share a version because **the author wrote it in both places**, not because Maven automatically linked the two dependency graphs. Furthermore, upgrading a library version for a plugin via a shared property is only safe when the plugin is compatible with that library release.

## 5. Distinction table to pick the right place to edit

| Element | Target | Affects plugin transitive dependencies? | How to verify |
| --- | --- | --- | --- |
| `project/dependencies` | Project dependencies | **Not directly** | `dependency:tree` |
| `project/dependencyManagement` | Manages project dependencies | **Does not** automatically govern plugin transitive graph | `dependency:tree`, `effective-pom` |
| BOM import in `dependencyManagement` | Project managed dependencies list | **No** | Effective POM and project tree |
| `build/plugins/plugin/version` | Plugin version | Selects a plugin release, **which can change the plugin's own dependency graph** | Build log, plugin realm, `help:effective-pom` |
| `build/pluginManagement` | Config/version/executions/dependencies for a plugin when used | Can provide **plugin-specific** dependency declarations | Effective POM, goal log |
| `build/plugins/plugin/dependencies` | Dependencies of **the plugin itself** | **Yes**, within the plugin scope and resolver rules | `-X`, `dependency:resolve-plugins` |
| Plugin-specific config, e.g., annotation processor path | Tool path controlled by the plugin | Depends on plugin semantics, **not identical to default plugin realm** | Plugin documentation and debug logs |

**Rule of thumb:** ask "is this library used by application code, or needed by a plugin to run itself?" before choosing `dependencyManagement` vs `plugin/dependencies`.

## 6. Common mistake: treating dependencyManagement as a global override

Suppose a POM has:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Later, in `mvn -X` logs, an artifact `commons-lang3` with a different version still appears under a plugin's class realm. **Do not conclude Maven ignored the BOM or has a corrupted cache.**

Instead of editing the POM to add yet another version to `dependencyManagement`, determine:

1. Do the logs belong to the **project dependency graph** or a **plugin class realm**?
2. Which specific plugin is it (`groupId`/`artifactId`/`version`/`goal`)?
3. Is the selected version of the plugin managed by parent `pluginManagement`?
4. Does the plugin declare its own `<plugin><dependencies>` or depend on that library transitively?
5. Does the plugin documentation support that library/tool version?
6. If a change is needed, must you change the plugin version, add/update a plugin-specific dependency, or use a supported plugin parameter?

**Indirect impact is not denied:** when project `dependencyManagement` alters the project classpath, a plugin such as Compiler, Surefire, JAR, or Assembly may **process different inputs** because project artifacts changed. Yet that differs from managing the version of a library **loaded inside the plugin realm**.

## 7. Java 17 hands-on: same commons-lang3, two separate versions

This example deliberately places **`commons-lang3:3.14.0` in the project** while placing **`commons-lang3:3.12.0` in a Maven Antrun Plugin dependency**. Learners can prove the project tree is not governed by the plugin dependency, and the plugin realm is configured separately.

Prerequisites:

- JDK 17 or newer.
- Maven 3.9.x or a Maven version compatible with the illustrative plugins; check via `mvn -version`.
- Connection to Maven Central or an organizational repository/mirror on the first artifact/plugin download.
- The learning directory needs no Spring Boot, JUnit, Docker, or database.

Versions used in the lab: Maven Compiler Plugin `3.14.0`, Maven Antrun Plugin `3.1.0`, Maven Help Plugin `3.5.2`, Maven Dependency Plugin `3.11.0`, Exec Maven Plugin `3.5.1`. All are explicitly specified when used. `commons-lang3:3.12.0` and `3.14.0` are both real published artifacts.

Structure:

~~~text
plugin-dependency-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── dev/
                └── example/
                    └── PluginIsolationApp.java
~~~

### 7.1. Complete pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>plugin-dependency-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <commons.project.version>3.14.0</commons.project.version>
    </properties>

    <!-- This version applies to project dependency, NOT automatically to plugins -->
    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>${commons.project.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <!-- Plugin used to demonstrate a separate class realm -->
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>

                <!-- Dependency dedicated to the plugin, explicit version -->
                <dependencies>
                    <dependency>
                        <groupId>org.apache.commons</groupId>
                        <artifactId>commons-lang3</artifactId>
                        <version>3.12.0</version>
                    </dependency>
                </dependencies>

                <executions>
                    <execution>
                        <id>announce-plugin-realm</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <echo message="ANTRUN GOAL EXECUTED"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>

            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Important notes on experiment design:**

- `<dependencyManagement>` sets **project** `commons-lang3` to `3.14.0`.
- Inside `<project><dependencies>`, `commons-lang3` has no version; Maven takes the managed version.
- Maven Antrun Plugin has its **own plugin dependency** `commons-lang3:3.12.0` declared specifically under `<plugin><dependencies>`.
- `antrun:run` is bound to `validate` to ensure the plugin is resolved/executed during every build reaching `validate`.
- Antrun only prints a message and **does not directly call `commons-lang3` APIs**; evidence of the plugin dependency version comes from **plugin realm debugging or the plugin resolution report**, not the echo line.
- Other plugins in the POM do not receive `commons-lang3:3.12.0` from Antrun's block; plugin dependency declarations are **scoped to their respective plugin**.

### 7.2. Runnable Java class

Create `src/main/java/dev/example/PluginIsolationApp.java`:

~~~java
package dev.example;

import org.apache.commons.lang3.StringUtils;

public final class PluginIsolationApp {
    private PluginIsolationApp() {
    }

    public static void main(String[] args) {
        System.out.println(StringUtils.upperCase("project realm ok"));
    }
}
~~~

The application **uses the project classpath** and directly calls `commons-lang3`'s `StringUtils` API. The `upperCase(String)` method exists in both sample versions. Output alone does not indicate version numbers since both versions share that API; which version is used must be confirmed via the dependency tree and plugin debug output.

### 7.3. Building and running the application

In `plugin-dependency-lab`:

~~~bash
java -version
mvn -version
mvn -B -ntp clean package
mvn -B -ntp org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=dev.example.PluginIsolationApp
~~~

`clean package` runs phases sequentially; the Antrun goal at `validate` prints `ANTRUN GOAL EXECUTED`, then Maven compiles the application and packages the JAR. `exec:java` uses the project's appropriate classpath to run the compiled main class.

**Stdout line printed by the Java program:**

~~~text
PROJECT REALM OK
~~~

Note that Maven prints other log lines as well. The Ant message `ANTRUN GOAL EXECUTED` may also appear prefixed with `[echo]`; do not treat those two messages as the entire stdout of the Maven commands.

### 7.4. Viewing the project dependency tree

Run:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dincludes=org.apache.commons:commons-lang3
~~~

In the project's tree, look for the matching node:

~~~text
org.apache.commons:commons-lang3:jar:3.14.0:compile
~~~

This is a **condensed line**; actual logs have the root artifact, `+-` prefixes, and `[INFO]` prefixes that vary. The key outcome is **3.14.0** in the project dependency tree, even though Antrun declared plugin dependency version **3.12.0**.

If you only use `dependency:tree` looking for the plugin's `commons-lang3:3.12.0`, you normally **will not see it**: this goal displays the **project dependency graph**, not every library loaded to run Maven plugins.

### 7.5. Checking dependencies used by the plugin

Run Antrun in Maven debug mode:

~~~bash
mvn -B -ntp -X validate
~~~

Look for debug-level lines such as:

~~~text
Created new class realm plugin>org.apache.maven.plugins:maven-antrun-plugin:3.1.0
Populating class realm plugin>org.apache.maven.plugins:maven-antrun-plugin:3.1.0
Included: org.apache.commons:commons-lang3:jar:3.12.0
~~~

**These are log-content identification patterns, not 100% guaranteed verbatim stdout.** Class realm names, log order, `[DEBUG]` prefixes, and coordinate formatting can vary across Maven core/plugin versions. If an exact line does not appear, search `-X` logs for `maven-antrun-plugin`, `commons-lang3`, and `3.12.0`, and verify they sit inside the **plugin realm** rather than a section describing project dependencies.

Verify both facts:

1. `dependency:tree` shows the app uses `commons-lang3:3.14.0`.
2. The plugin realm of `maven-antrun-plugin` can contain `commons-lang3:3.12.0` because the POM declared a plugin-specific dependency.

Do not diagnose a classloader error just because two versions appear in combined Maven logs. Two versions can belong to two separate classloader scopes.

### 7.6. Using dependency:resolve-plugins to inspect plugin artifacts

Maven Dependency Plugin has the **`dependency:resolve-plugins`** goal for plugins and their dependencies:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:resolve-plugins
~~~

Per official documentation, this goal resolves plugins used by the project and reports their artifacts/dependencies; `excludeTransitive=false` by default. Output depends on the actual plugin list, versions, and resolved artifacts.

**Limitation:** `resolve-plugins` is not a `dependency:tree` with `omitted for conflict` annotations for a specific plugin realm. If you need to verify **the exact libraries loaded when running a goal**, `-X` on that goal and plugin execution logs usually give better context. Do not guess from a download/cache listing alone.

### 7.7. Using effective POM to separate both declarations

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom.xml
~~~

In `effective-pom.xml`, look for:

- `/project/dependencyManagement/dependencies`: `commons-lang3` managed at version 3.14.0.
- `/project/dependencies`: direct dependency of the project.
- `/project/build/plugins/plugin[artifactId='maven-antrun-plugin']/dependencies`: version 3.12.0 dedicated to the plugin.
- `/project/build/plugins/plugin[artifactId='maven-antrun-plugin']/executions`: `antrun:run` goal at phase `validate`.

Paths here are **XML location descriptions**, not complete XPaths to copy into a parser without handling the POM namespace.

`-Dverbose=true` in Help Plugin supports origin comments for elements when supported by the plugin version. The Effective POM displays **model configuration**; it is not enough to prove how every transitive plugin dependency was selected. Cross-check with plugin runtime/debug output.

## 8. Experiments changing one side and predicting outcomes

After running the original lab, perform two **separate** edits (edit POM, re-run, then revert each time).

### 8.1. Changing only the project dependencyManagement version

In `<properties>`:

~~~xml
<commons.project.version>3.13.0</commons.project.version>
~~~

Keep plugin dependency `commons-lang3:3.12.0` **unchanged**. Release `3.13.0` exists on Maven Central.

Prediction:

- Project `dependency:tree` switches to `commons-lang3:3.13.0`.
- The plugin-specific declaration for Antrun stays `commons-lang3:3.12.0` and is processed independently by plugin resolution, unless other factors in the plugin graph affect it.
- The Java application still prints `PROJECT REALM OK` because the demo API did not change.
- Editing `dependencyManagement` does not automatically edit versions inside `<plugin><dependencies>`.

To restore 3.14.0, set the property back to `3.14.0`.

### 8.2. Changing only the plugin dependency

Keep project `dependencyManagement` at `3.14.0`, yet change under `maven-antrun-plugin`:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
~~~

Prediction:

- Project `dependency:tree` still selects version `3.14.0`.
- Antrun plugin is instructed to use `commons-lang3:3.14.0` per the new plugin dependency declaration; debug/plugin resolution should verify the actually loaded version.
- Other plugins do not automatically receive `3.14.0` from this change.

**Conclusion:** the same version appearing in two places represents **two configuration decisions**. Keeping them aligned can be a sensible policy when a plugin needs matching APIs, yet Maven does not synchronize them automatically from project `dependencyManagement`.

### 8.3. Changing only the Maven plugin version

Suppose an organization has a newer plugin release that already updated a transitive dependency to fix a bug. Bumping the `<version>` of **the plugin itself** can solve the issue **without overriding** internal libraries.

Do not perform this change blindly in a lab: read release notes, plugin compatibility with Maven core/JDK, goal behavior, and dependencies brought by the plugin POM. Raising a plugin version can change the plugin graph and build behavior, not just swap one JAR.

## 9. Managing plugins in a parent POM via pluginManagement

In multi-module systems, a parent POM typically manages build plugin versions:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>
                <dependencies>
                    <dependency>
                        <groupId>org.apache.commons</groupId>
                        <artifactId>commons-lang3</artifactId>
                        <version>3.12.0</version>
                    </dependency>
                </dependencies>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

This is a **parent POM fragment**. A module needing to use the plugin declares it under `build/plugins`:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <!-- Add appropriate execution/goal in module or parent -->
        </plugin>
    </plugins>
</build>
~~~

**Division of responsibilities:**

- Parent `dependencyManagement` manages dependencies of project modules.
- Parent `pluginManagement` manages plugin declarations and parameters.
- A plugin entry in `pluginManagement` can supply `<dependencies>` **for that plugin** when used.
- `pluginManagement` **is not an automatic version-management list for every transitive library of every plugin**.
- If a plugin is not invoked via an execution/binding/direct goal, a standalone managed declaration does not guarantee the plugin goal will run.

This keeps build policies consistent across modules without expecting a BOM import to govern plugin class realms.

### 9.1. Do not confuse parent POM with BOM import

A parent POM can contain both `dependencyManagement` and `pluginManagement`. When a module declares `<parent>`, Maven can inherit both per inheritance/merge rules.

Yet when a module only declares a **BOM import** with `type=pom`, `scope=import` in `dependencyManagement`, Maven only imports the BOM's **managed project dependencies** list, **not full build/`pluginManagement` configuration** as with parent inheritance. Therefore, do not describe a BOM as "managing every library, plugin, and compiler for the company" if the BOM contains only dependencies.

## 10. Cases prone to wrong conclusions

### 10.1. Maven Compiler Plugin uses the project classpath

Compiler Plugin loads the plugin's own code and drives the compiler. Meanwhile, the compiler compiling source code uses the project classpath and compiler flags. If project `dependencyManagement` changes the version of an application library, Compiler Plugin may compile against the new library **via the input classpath**, even though dependencies used to **run Compiler Plugin itself** are not managed by the BOM.

Do not make the absolute claim "dependencyManagement has nothing to do with plugins": it **can change the inputs a plugin operates on**, while not automatically managing the plugin realm.

### 10.2. Surefire, Failsafe, and test runtime

Surefire/Failsafe have plugin dependencies, providers, a test classpath, and can fork JVMs to run tests. Versions of JUnit, Mockito, and SLF4J in `<project><dependencies>` or `dependencyManagement` affect the **test classpath**. They **do not automatically upgrade** internal libraries used by Surefire/Failsafe to implement goals.

When a failure occurs in **test code**, inspect the project test graph; when a failure occurs in a **plugin provider/goal/classloader**, inspect the plugin version, plugin realm, and provider/version compatibility. Both kinds of errors can produce similar-looking messages yet require totally different fixes.

### 10.3. Annotation processors have their own configuration path

Compiler Plugin has special parameters for annotation processors, such as `annotationProcessorPaths` in supported plugin versions. This is a **compiler-tool classpath/resolution path** defined by Compiler Plugin, not necessarily ordinary plugin `<dependencies>`.

Some Compiler Plugin versions also have parameters regarding whether to use dependency management for transitive dependencies of processor paths. **Consult the documentation of the exact Compiler Plugin version you use**; do not apply an absolute rule like "BOM controls every annotation processor" or "BOM can never affect any processor."

**General lesson:** identify whether a dependency belongs to the project graph, plugin realm, provider/tool path, or another plugin-configured classpath. Each context has its own resolution rules.

### 10.4. Plugins with shaded/bundled dependencies

A plugin may have *shaded* or embedded a library inside the plugin's own JAR. If so, adding a new version under `<plugin><dependencies>` **may not replace the pre-bundled code**. Upgrading the plugin or obtaining a patched release from the author may be the proper path.

Do not attempt to patch a security vulnerability by adding a different JAR version and claiming all plugin classes were replaced. Verify the exact artifact, bytecode, class loading, and test the real plugin goal.

### 10.5. Plugin transitive dependencies have their own version conflicts

Dependencies used by a plugin can transitively pull in more libraries and hit conflicts within the **plugin graph**. An entry in project `dependencyManagement` does not cause Maven to mediate those conflicts using project policy.

Adding `<plugin><dependencies>` can supplement or request different versions and alter the plugin graph, yet does not guarantee every override is safe. Older plugin libraries may call APIs removed in a newer version, causing `NoSuchMethodError` or `ClassNotFoundException` in the Maven build even when your application still compiles.

### 10.6. Plugin dependencies are not application dependencies

If a plugin is declared to use `commons-lang3`, that **does not automatically add `commons-lang3` to the application's runtime classpath**. For application Java code to import `org.apache.commons.lang3.StringUtils`, declare the corresponding project dependency in `<project><dependencies>`.

Conversely, a library present only in project dependencies does not necessarily appear in a plugin's class realm. Do not treat "Maven downloaded this file" as proof it was selected in the right classloader.

## 11. Workflow for investigating a plugin dependency error

**Step 1 — classify the error.**

- `Cannot resolve plugin` or `PluginResolutionException`: could be missing plugin/artifact, repository, credentials, or plugin dependency.
- `NoClassDefFoundError`, `ClassNotFoundException`, `NoSuchMethodError` while running a plugin goal: could be a mismatch in plugin realm, plugin provider, or runtime path.
- Java compile errors like `package ... does not exist`: usually related to project compile classpath; do not rush to edit plugin dependencies.
- `Tests run: 0` or test runtime failure: check Failsafe/Surefire discovery, provider, test classpath, and plugin configuration.

**Step 2 — capture actual context.**

~~~bash
mvn -version
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom.xml
~~~

Check specifically Maven Wrapper, JDK running Maven, active profiles, parent/`pluginManagement`, and plugin versions. A different plugin version can have a different transitive graph.

**Step 3 — confirm the project graph.**

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

Goal: verify which versions the application uses. **Do not use this result as sufficient proof for the plugin realm.**

**Step 4 — confirm plugin artifacts and dependencies.**

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:resolve-plugins
~~~

This helps identify plugin dependencies. When needing the exact goal's classloader, run **the failing goal itself** with `-X` and examine the plugin realm section. Debug output can be long and expose environment config, repository URLs, or sensitive data; redact before sharing externally.

**Step 5 — inspect plugin POM and compatibility docs.**

Check the selected plugin version, plugin POM artifact, its dependency graph, and release notes. If encountering `NoSuchMethodError` inside a plugin, identify which artifact owns the class/method and which version the plugin realm loaded. **Do not assume the version in the project BOM is what the plugin loaded.**

**Step 6 — choose the lowest-risk fix.**

Consider in priority order:

1. Upgrade **the plugin itself** to a project-supported version containing the fix/compatible dependency.
2. If plugin docs support it, use plugin-specific configuration for tool/provider/processor paths.
3. If necessary and safe, declare a specific dependency under `<plugin><dependencies>` with a tested version.
4. Centralize multi-module setup using parent `pluginManagement`, rather than treating a project BOM as a tool to force plugin libraries.
5. Inspect project dependencies with `dependencyManagement`/BOM **when the error actually lies in the project graph**.

**Step 7 — re-verify.**

Run the relevant plugin goal or lifecycle build and `mvn clean verify` as appropriate. Inspect the plugin realm/debug, project tree, and test runtime. A green `validate` build does not prove the application works if the issue is runtime API compatibility; test along the exact failing path.

## 12. Common mistakes and fixes

| Wrong belief or action | Correct understanding / fix |
| --- | --- |
| "A BOM imported into `dependencyManagement` forces every plugin to use that version." | False; BOM manages project dependencies. Inspect plugin realm, plugin version, and plugin-specific dependencies. |
| "Put the compiler plugin version in `dependencyManagement`." | Compiler Plugin is a **plugin**; pin its version in `build/plugins` or parent `pluginManagement`. |
| "`pluginManagement` automatically runs every declared goal." | No; plugins must be used/bound properly. |
| "Putting `commons-lang3` in plugin dependencies lets `App.java` import `StringUtils`." | False; application code needs a project dependency. |
| "Maven `dependency:tree` lists the entire plugin transitive graph." | False; ordinary tree is for project dependencies. Use `resolve-plugins`/`-X`. |
| "A plugin downloaded JAR 3.12.0 means the app uses 3.12.0." | No; check the project's classpath or appropriate runtime. |
| "Two different versions in logs always mean a conflict." | Not necessarily; they can belong to separate class realms. |
| "Changing project `dependencyManagement` version will fix `NoSuchMethodError` in a plugin." | Unlikely; usually requires fixing the plugin or its version. |
| "Overriding to the latest plugin dependency is always better." | No; the plugin may be incompatible or have shaded older libraries. |
| "Just change the plugin dependency version in the parent BOM import." | BOM import does not carry `pluginManagement`; use a parent POM or separate plugin declaration. |
| "Annotation processor versions are always managed by `dependencyManagement`." | Depends on Compiler Plugin and processor path config; read the exact plugin documentation. |
| "`mvn -X` is always safe to paste into public tickets." | Debug logs can leak environment metadata or secrets; filter/redact sensitive info. |

## 13. Checklist for designing Maven builds with BOMs and plugins

- [ ] Distinguish two questions: version **the application uses** and version **a plugin uses to run its goal**.
- [ ] Import BOMs under `project/dependencyManagement` with `type=pom` and `scope=import`; do not assume it imports plugin policy.
- [ ] Keep `pluginManagement` in the parent when managing plugin versions/configurations across modules.
- [ ] Pin versions of critical Maven plugins.
- [ ] Do not use project `dependencyManagement` expecting to fix plugin transitive dependencies.
- [ ] If adding `plugin/dependencies`, pick compatible versions per plugin documentation.
- [ ] Checked `dependency:tree` for the project graph.
- [ ] Checked `dependency:resolve-plugins` and/or `-X` for plugin artifacts/realms.
- [ ] Used `help:effective-pom` to confirm the placement of `dependencyManagement` and plugin dependencies.
- [ ] When fixing errors, identified whether the classpath belongs to project, plugin, provider, or annotation processor.
- [ ] Do not upgrade a library in a plugin realm to patch a vulnerability when the plugin shaded the vulnerable code.
- [ ] Ran the affected plugin goal and full required build/tests.
- [ ] When versions differ between local and CI, checked Maven core, JDK, parent, `pluginManagement`, and repositories.
- [ ] Never commit debug logs or effective settings containing sensitive information.
- [ ] Documented root cause, before/after versions, fix scope, and test results in the PR.

## 14. Self-check exercises

**Exercise 1 — identifying scope.** Project `<dependencyManagement>` has `commons-lang3:3.14.0`; `maven-antrun-plugin` has dependency `commons-lang3:3.12.0`. Which version should project `dependency:tree` show if the project declares the dependency without a version?

**Answer:** `3.14.0`, because project `dependencyManagement` manages project dependency versions; `3.12.0` in the plugin realm is not added to the project graph.

**Exercise 2 — BOM.** A `team-bom` imported into `dependencyManagement` manages JUnit, SLF4J, and Jackson. Do Maven Surefire Plugin and Maven Compiler Plugin automatically upgrade their internal dependencies according to the BOM?

**Answer:** No. The BOM can govern JUnit/SLF4J/Jackson on the project test/runtime classpath that plugins use as **inputs**; it does not automatically manage internal dependencies used to execute plugin goals.

**Exercise 3 — plugin version.** Should `maven-compiler-plugin:3.14.0` go in `dependencyManagement` or `pluginManagement`?

**Answer:** `pluginManagement` (or module `build/plugins`), because it is a plugin version, not an ordinary project dependency.

**Exercise 4 — parent and BOM.** A project only imports `team-bom` with `scope=import`. Does it automatically inherit `build/pluginManagement` from the BOM's POM?

**Answer:** No. BOM import imports managed project dependencies; parent inheritance `<parent>` is a separate mechanism that can carry `pluginManagement`.

**Exercise 5 — experiment.** Change `commons.project.version` in the lab from `3.14.0` to `3.13.0` while keeping plugin dependency `3.12.0`. Predict `dependency:tree` and plugin `-X`.

**Answer:** project tree picks 3.13.0; plugin declaration still requests 3.12.0, and inspect the plugin realm to verify the actually loaded version.

**Exercise 6 — classloader error.** A plugin throws `NoSuchMethodError` from a library it needs. Is adding a new version in project `dependencyManagement` enough proof that the error is fixed?

**Answer:** Not yet. Determine which classrealm the error belongs to, check the plugin's own version/dependencies, apply a supported fix, and re-run the plugin goal.

**Exercise 7 — does dependencyManagement indirectly affect plugins?**

**Answer:** It can affect **the data a plugin operates on** (such as project/test classpaths), yet does not automatically change versions of libraries loaded by the plugin in its own class realm.

**Exercise 8 — parent POM design tip.** A team wants to manage both application dependency versions and Maven plugin versions. How should it organize them?

**Answer:** project dependency versions in BOM/parent `dependencyManagement`; Maven plugin versions/configuration in parent `pluginManagement`; plugin-specific dependencies declared only on individual plugins when genuinely needed and tested for compatibility.

## 15. Summary

`dependencyManagement` is an essential tool for stabilizing **a project's dependency graph**, including when using BOM imports. Yet it has a **clear boundary**: libraries used to run **Maven plugins** and transitive dependencies of plugins are not automatically managed by project `dependencyManagement`.

Keep in mind:

~~~text
project dependency policy  → dependencyManagement / BOM
plugin version & setup     → pluginManagement / build/plugins
plugin-specific libraries  → plugin/dependencies (or suitable plugin config)
project graph evidence     → dependency:tree
plugin resolution evidence → dependency:resolve-plugins / -X plugin realm
merged model               → help:effective-pom
~~~

When fixing version issues, locate **the right layer** first; do not edit the BOM if the bug actually lies in a plugin realm, and do not override plugin libraries if the issue is the project runtime classpath.

## 16. Official references

1. [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependency management, transitive dependencies, BOM import; explicitly confirms project dependency management does not govern plugin dependencies.
2. [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): plugin configuration, versions, `<dependencies>` under plugin, `pluginManagement`.
3. [Apache Maven — POM Reference](https://maven.apache.org/pom.html): structure of `dependencies`, `dependencyManagement`, `build/plugins`, and `pluginManagement`.
4. [Maven Dependency Plugin — dependency:resolve-plugins](https://maven.apache.org/plugins/maven-dependency-plugin/resolve-plugins-mojo.html): resolving plugins and their dependencies.
5. [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): viewing the resolved **project dependency graph**.
6. [Maven Help Plugin — help:effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): viewing the POM after inheritance/profiles/management.
7. [Maven Help Plugin — help:describe](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html): inspecting plugin parameters/goals when investigating actual behavior.
