# Maven packaging: Artifact Types and Default Build Lifecycle

## 1. What Does Packaging in a POM Mean?

In Maven, `pom.xml` is the Project Object Model. Beyond `groupId`, `artifactId`, and `version`, the `<packaging>` element specifies the project's **packaging type**. This value determines two closely related things:

1. **The main artifact expected to be produced** when packaging: such as `.jar`, `.war`, `.ear`, or the POM itself as metadata.
2. **The default set of plugin goals bound to phases of the default lifecycle**: with the same `mvn package` command, a JAR project invokes `jar:jar`, whereas a WAR invokes `war:war`.

For example, the following XML snippet is a section inside `<project>` of a POM:

~~~xml
<groupId>org.example</groupId>
<artifactId>hello</artifactId>
<version>1.0.0</version>
<packaging>jar</packaging>
~~~

With default output configurations, `mvn package` usually produces `target/hello-1.0.0.jar`. **If `<packaging>` is not declared, Maven defaults to `jar`.** Built-in Maven packaging types include `pom`, `jar`, `maven-plugin`, `ejb`, `war`, `ear`, and `rar`; extensions can provide additional types.

Do not confuse two concepts:

- **`<packaging>jar</packaging>`** is a project property; it can be changed to `war` or `pom`.
- **`package`** in `mvn package` is the name of a **phase** in the default lifecycle. The command remains `mvn package` regardless of packaging.

Packaging is not the sole instruction on how to run a program. A library JAR might have no `main()`; a standard WAR requires a servlet container. Additional plugins (Shade, Spring Boot, etc.) can change how an artifact is distributed or executed without altering its base `packaging`.

## 2. Relationship with Coordinates and Filenames

| POM Field | Role | Example |
| --- | --- | --- |
| `groupId` | Group/organization containing the artifact | `org.example` |
| `artifactId` | Artifact identifier name | `hello` |
| `version` | Version | `1.0.0` |
| `packaging` | Main artifact type and lifecycle bindings | `jar` |
| `build.finalName` | Base name of the file created in `target`, customizable | `hello-release` |

In a Maven repository, an artifact is identified by coordinates; `<packaging>` relates to the artifact type but does not replace `groupId`, `artifactId`, `version`. With `packaging=jar`, the default packaged filename is usually `<artifactId>-<version>.jar`. If you add:

~~~xml
<build>
    <finalName>hello-release</finalName>
</build>
~~~

then the file in `target` usually changes to `hello-release.jar`, while `artifactId=hello` and `version=1.0.0` remain unchanged. The snippet above is only a **POM fragment** that must be placed in the proper location inside the project.

Also distinguish `packaging` of the **current project** from `<type>` of a **dependency**. A dependency normally defaults to type `jar`; a BOM imported in `dependencyManagement` normally uses `<type>pom</type>` alongside `<scope>import</scope>`. You do not change the application's packaging just because you use a dependency with a different type.

## 3. Phases and Plugin Goals: How the Lifecycle Works

Maven has **three built-in lifecycles**:

- `default`: handles building, testing, packaging, verifying, installing, and deploying.
- `clean`: cleans output from previous builds, usually `target/`.
- `site`: generates and deploys the project documentation site.

In each lifecycle, a **phase** is an ordered milestone, whereas a **plugin goal** is the actual task invoked by Maven at that milestone. A phase can have 0, 1, or multiple goals bound to it; a phase with no goals can still be passed through without doing significant work.

Common phases in `default` in order:

~~~text
validate
  |
process-resources
  |
compile
  |
process-test-resources
  |
test-compile
  |
test
  |
package
  |
verify
  |
install
  |
deploy
~~~

The diagram abbreviates commonly seen phases. The lifecycle also includes `initialize`, `generate-sources`, `process-classes`, `prepare-package`, `pre-integration-test`, `integration-test`, and `post-integration-test`. Running a later phase executes all preceding phases **within the same lifecycle** up through the specified phase.

| Command | What Maven Executes | Notes |
| --- | --- | --- |
| `mvn validate` | Up to the validate phase of the default lifecycle | Confirms the project model is valid |
| `mvn compile` | Up to compile | Runs resource processing and compiler goals if packaging/config binds them |
| `mvn test` | Up to test | Can compile and run unit tests, without reaching package |
| `mvn package` | Up to package | Specific package goal is determined by packaging |
| `mvn verify` | Up to verify | Includes package and configured additional checks |
| `mvn install` | Up to install | Stores artifact/POM in the local Maven repository |
| `mvn deploy` | Up to deploy | Uploads artifact/POM to remote repository if configured |
| `mvn clean package` | Runs clean lifecycle to clean, then default lifecycle to package | Removes old output before building |

**`mvn package` does not automatically run `clean`**, because that belongs to a different lifecycle. `mvn compiler:compile` invokes a Compiler Plugin goal directly, which is not fully equivalent to `mvn compile`: goals bound to earlier phases (like resource processing) might not run.

Do not assume `mvn package` always creates an archive artifact. With `packaging=pom`, the package phase has no default goal to build a JAR/WAR; Maven can still finish successfully.

## 4. Default Lifecycle Bindings Depend on Packaging

When choosing `packaging=jar`, Maven automatically binds the following common goals to the default lifecycle:

| Phase | Default Plugin Goal for `jar` | Result |
| --- | --- | --- |
| `process-resources` | `resources:resources` | Copies/processes resources into `target/classes` |
| `compile` | `compiler:compile` | Compiles `src/main/java` into bytecode |
| `process-test-resources` | `resources:testResources` | Prepares resources for tests |
| `test-compile` | `compiler:testCompile` | Compiles test classes |
| `test` | `surefire:test` | Runs matching unit tests |
| `package` | `jar:jar` | Packages classes/resources into a JAR |
| `install` | `install:install` | Installs artifact and POM into local repository |
| `deploy` | `deploy:deploy` | Deploys artifact and POM to remote repository |

The goal names above are written in the shorthand `plugin:goal`, without fixing plugin versions. Plugin versions can vary depending on Maven, parent POM, and project configuration.

**When switching from `jar` to `war`**, the process-resources, compile, and test goals in the built-in mapping are nearly identical, but at `package` Maven uses **`war:war`**. When switching to **`pom`**, the default mapping has no compile/test/package goals; `install` and `deploy` still use `install:install` and `deploy:deploy`.

Comparing built-in packaging types:

| Packaging | Main Goal at `package` | Main Artifact | Typical Use |
| --- | --- | --- | --- |
| `jar` | `jar:jar` | `.jar` | Java library/application |
| `war` | `war:war` | `.war` | Web app using a servlet container |
| `pom` | No default package goal | POM metadata | Parent, aggregator, BOM |
| `ear` | `ear:ear` | `.ear` | Java enterprise application |
| `maven-plugin` | `jar:jar` and `plugin:addPluginArtifactMetadata` | Plugin JAR with metadata | Writing a Maven plugin |
| `ejb` | `ejb:ejb` | EJB artifact | Enterprise component |
| `rar` | `rar:rar` | `.rar` | Resource adapter |

Beyond the package phase, `ear` also binds `ear:generate-application-xml` at `generate-resources`; `maven-plugin` also binds `plugin:descriptor` at `generate-resources`. These differences demonstrate that **packaging selects an entire set of lifecycle bindings**, not just the output file extension.

These are the **default bindings**. `build/plugins`, parent POMs, profiles, and extensions can add or adjust goals, so for real projects check both the effective POM and build logs.

## 5. Practice 1 — Default JAR, Runnable Java 17 Example

Create a project with the structure:

~~~text
lifecycle-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── App.java
~~~

Complete **`pom.xml`** content:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example</groupId>
    <artifactId>lifecycle-demo</artifactId>
    <version>1.0.0</version>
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
                <version>3.14.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

You can delete the `<packaging>jar</packaging>` line and Maven will still default to `jar`. `maven.compiler.release=17` requires the JDK running the build to be capable of compiling for Java 17; for example, run Maven with JDK 17+. Pin Maven Compiler Plugin version 3.14.1 for stable `release` support. Because packaging already binds `compiler:compile` to `compile`, you only need to declare the plugin/version, without manually creating an execution for this goal.

Content of **`src/main/java/org/example/App.java`**:

~~~java
package org.example;

public class App {
    public static void main(String[] args) {
        System.out.println("Packaging JAR OK");
    }
}
~~~

Open a terminal in `lifecycle-demo/` and run:

~~~bash
java -version
javac -version
mvn -version
mvn clean package
jar tf target/lifecycle-demo-1.0.0.jar
java -cp target/lifecycle-demo-1.0.0.jar org.example.App
~~~

After a successful build, at minimum you should see `target/classes/org/example/App.class` and `target/lifecycle-demo-1.0.0.jar`. `jar tf` lists entries like `org/example/App.class` and `META-INF/MANIFEST.MF`; order and metadata vary by plugin. **Stdout of the `java -cp ...` line**:

~~~text
Packaging JAR OK
~~~

This example intentionally uses `java -cp ... org.example.App` because **a default JAR does not necessarily contain `Main-Class`** in its manifest. `java -jar` only runs if the manifest contains a valid `Main-Class` (or a launcher provided by a framework). Hence, a successfully built JAR can still fail to launch with `java -jar` without that being a packaging error.

To support `java -jar`, you can add the following fragment inside `<build><plugins>` of the POM above:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <configuration>
        <archive>
            <manifest>
                <mainClass>org.example.App</mainClass>
            </manifest>
        </archive>
    </configuration>
</plugin>
~~~

Rebuild with `mvn clean package`, then run `java -jar target/lifecycle-demo-1.0.0.jar`; with the sample program, stdout remains `Packaging JAR OK`. This is a plugin fragment to merge into a POM, not a standalone XML file.

## 6. Practice 2 — WAR: Changing the Goal at the Package Phase

A web project's POM snippet might contain:

~~~xml
<groupId>org.example</groupId>
<artifactId>web-demo</artifactId>
<version>1.0.0</version>
<packaging>war</packaging>
~~~

The project usually places web pages in `src/main/webapp/` and Java code (Servlets, services) in `src/main/java/`:

~~~text
web-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/
        ├── resources/
        └── webapp/
            └── index.html
~~~

You still use `mvn clean package`, but Maven binds **`war:war`** to the `package` phase, so the main file is `target/web-demo-1.0.0.war` instead of `.jar`. You can inspect it:

~~~bash
mvn clean package
jar tf target/web-demo-1.0.0.war
~~~

The WAR can contain `index.html`, `WEB-INF/classes`, and `WEB-INF/lib` depending on project contents. A normal WAR is **deployed to a compatible servlet container** such as Tomcat, not run by default with `java -jar`. Some framework applications support standalone executable WARs through custom configuration/launchers, but that is an effect of the framework/plugin, not a general rule of `war` packaging.

Some older WAR Plugin versions or legacy application configs require `WEB-INF/web.xml`, whereas modern servlet applications may not need the descriptor; check your project's plugin and Servlet standard. **The POM snippet at the start of this section only illustrates the packaging property**, not a standalone web app template declaring all necessary dependencies.

## 7. Practice 3 — POM and Multi-Module Reactor

`<packaging>pom</packaging>` fits when a project primarily manages metadata: **parent POM**, **aggregator**, **BOM**. With this type, by default the `package` phase does not invoke the compiler/test/JAR creation plugins. That does not mean the project failed when `mvn package` finishes without a `.jar`.

Multi-module project example:

~~~text
shop/
├── pom.xml             # packaging pom
├── service/
│   ├── pom.xml         # packaging jar
│   └── src/main/java/
└── web/
    ├── pom.xml         # packaging war
    └── src/main/webapp/
~~~

Root **`shop/pom.xml`**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example</groupId>
    <artifactId>shop-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <modules>
        <module>service</module>
        <module>web</module>
    </modules>
</project>
~~~

Assuming each child module has a valid POM and required sources/resources, run from the root:

~~~bash
mvn clean package
~~~

Maven creates a **reactor build**: the root POM orchestrates the modules; module `service` can produce a JAR and module `web` can produce a WAR in **their own `target/` directories**. The root `shop-parent` does not thereby generate `shop-parent.jar`.

If you want to run only the root project without descending into child modules:

~~~bash
mvn -N package
~~~

`-N` means *non-recursive*. When the root is purely `pom`, that command creates no JAR. At the `install` phase, Maven can install the POM file itself as a metadata artifact; modules still have their own artifacts.

**Aggregation differs from inheritance:**

- **Aggregation** uses `<modules>` at the root to include subprojects in a reactor build.
- **Inheritance** uses `<parent>` in a child project's POM to inherit properties, dependencyManagement, pluginManagement, and configurations.

A project can be both parent and aggregator simultaneously; however, having `<modules>` does not automatically make child POMs inherit from the root. A BOM can use `pom` packaging without containing any modules.

## 8. How Do Default Packaging and Additional Plugins Coordinate?

`packaging` selects the default goals; you can still declare other plugins in `<build><plugins>` to add goals to phases. `<executions>` configuration can specify exact `<phase>` and `<goals>`.

For example, the following POM fragment binds the Maven Antrun Plugin to the `validate` phase to print an illustrative message:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <executions>
        <execution>
            <id>show-lifecycle-message</id>
            <phase>validate</phase>
            <goals>
                <goal>run</goal>
            </goals>
            <configuration>
                <target>
                    <echo message="Validate phase reached"/>
                </target>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is a **plugin fragment**, which only runs if placed inside `<build><plugins>` of a suitable POM and the plugin can be resolved. It adds a goal to `validate` without changing `packaging=jar` or removing the `jar:jar` goal at `package`. When invoking `mvn package`, phases from the start up to `package` pass through `validate`, so the new execution runs as well.

**`pluginManagement` is not the same as `plugins`.** `pluginManagement` defines versions/configurations to manage how projects use plugins; merely placing a plugin under `pluginManagement` does not enable an execution of it in the current build.

Plugins such as **Maven Shade Plugin** can create a fat/uber JAR containing runtime dependencies, **Maven Source Plugin** can attach a source JAR, and framework plugins can produce an executable JAR. This does not force `<packaging>` to change: for instance, an application keeps `packaging=jar` while the output undergoes additional plugin processing.

If a project uses **custom packaging**, a Maven extension may be needed to register the new lifecycle mapping. An `Unknown packaging: ...` error usually indicates an invalid name or an extension that has not been loaded.

## 9. Inspecting Effective Packaging and Plugin Goals Yourself

In a project with `pom.xml`, run:

~~~bash
mvn -version
mvn help:evaluate -Dexpression=project.packaging -q -DforceStdout
mvn help:effective-pom -Doutput=effective-pom.xml
mvn clean package
~~~

- `help:evaluate` shows `project.packaging` computed by Maven after defaults/inheritance; in a project without a packaging declaration, the normal value is `jar`.
- `help:effective-pom` exports the effective POM to inspect plugins, parent, and configuration. `effective-pom.xml` is the diagnostic command's output in the working directory, not an artifact produced by the package lifecycle.
- The log of `mvn clean package` shows the plugin goals actually invoked; look for `jar:jar`, `war:war`, or the corresponding package goal.

On the first run, the Maven Help Plugin may need to download from a remote repository. In a multi-module project, read logs and outputs **per module**. The effective POM is very useful for inspecting configuration, though it is not always an ordered list of every runtime goal; combine it with build logs. When needed, `mvn -X package` prints detailed debug logs.

On Windows, Maven uses the `mvn` command just like other operating systems. After building, you can use `Get-ChildItem .\target` in PowerShell or `dir target` in cmd; on Linux/macOS, use `ls -la target`. The `jar tf` tool is part of the JDK and can inspect JAR or WAR files on all three operating systems.

## 10. Common Errors and Misconceptions

| Symptom | Explanation | How to Handle |
| --- | --- | --- |
| No packaging declared, yet a JAR is produced | Maven defaults to `jar` | This is the expected behavior |
| `mvn test` produces no artifact | The `test` phase precedes `package` | Run `mvn package` or `mvn verify` |
| `mvn package` does not delete old `target` | `clean` belongs to a different lifecycle | Use `mvn clean package` |
| Parent `packaging=pom` has no JAR | POM only has default install/deploy, no JAR goal at package | Check child modules and each module's `target` |
| Changed packaging to `war` and see no JAR | WAR Plugin builds `.war` per the new mapping | Check `target/*.war` and web app structure |
| `java -jar` reports `no main manifest attribute` | JAR has no `Main-Class` | Configure manifest or use `java -cp ... MainClass` |
| JAR builds but libraries are missing at runtime | Default thin JAR does not bundle all dependencies | Prepare classpath or configure Shade/appropriate packaging plugin |
| `Unknown packaging` | Packaging type is unrecognized or missing an extension | Check packaging name, plugins, and required extensions |
| Added plugin in `pluginManagement` but it does not run | No corresponding plugin/execution is activated | Check `build/plugins` and lifecycle mappings |
| JAR filename differs from artifactId-version | `finalName` or a plugin altered the output name | Check effective POM and package log |
| Ran command at root but JAR is inside a module | Reactor build has multiple POMs and separate targets | Check target inside the right module |
| `mvn compiler:compile` does not process resources as expected | Invoked an individual goal instead of the compile phase | Use `mvn compile` to run goals bound to earlier phases |

## 11. Self-Check Quiz

**Question 1.** A POM only has `groupId`, `artifactId`, and `version`, with no `packaging`. What artifact type does `mvn package` expect?  
**Answer:** JAR, because `jar` is the default. With `artifactId=hello` and `version=1.0.0`, the typical filename is `target/hello-1.0.0.jar`.

**Question 2.** `<packaging>jar</packaging>` is changed to `<packaging>war</packaging>`. Should you run `mvn war` instead of `mvn package`?  
**Answer:** No. You still use the `package` phase; Maven selects the default `war:war` goal based on `war` packaging.

**Question 3.** A root with `packaging=pom` has `<modules>` pointing to two child modules. Should the root produce a JAR?  
**Answer:** No. The root POM is a metadata artifact; child modules with their own packaging can produce JAR/WAR. A reactor build does not turn the root POM into a JAR.

**Question 4.** Can you build a fat JAR in a `packaging=jar` project?  
**Answer:** Yes, using an appropriate packaging plugin such as Maven Shade Plugin. Packaging selects default mappings, while additional plugins can still be configured.

**Question 5.** Are `mvn compiler:compile` and `mvn compile` completely identical?  
**Answer:** No. The first invokes a single goal directly; the second executes the compile phase along with its preceding phases according to the project's lifecycle bindings.

## 12. Checklist When Designing a POM

1. Identify the type of deliverable: a library or Java app is usually `jar`; a web app running in a servlet container is `war`; a parent/aggregator/BOM is `pom`.
2. Declare `groupId`, `artifactId`, `version` coordinates. Declare `packaging` explicitly when needed; understand the `jar` default.
3. Verify the default goal at `package` and additional plugins (entry point, dependency packaging, compiler, framework).
4. Build with `mvn clean package` to clearly observe fresh outputs; run `mvn verify` when extra checks are needed.
5. Locate the artifact in `target` of the correct module; inspect JAR/WAR with `jar tf` and use the appropriate run/deploy method.
6. If results differ from expectations, check `help:evaluate`, effective POM, plugin goals in logs, and reactor modules.

**Official Documentation:**
- [Introduction to the Build Lifecycle — Maven](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Introduction to the POM — Maven](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [POM Reference: Packaging — Maven](https://maven.apache.org/pom.html)
- [Default Lifecycle Bindings — Maven Core](https://maven.apache.org/ref/3-LATEST/maven-core/default-bindings.html)
- [Configuring Plugins — Maven](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
