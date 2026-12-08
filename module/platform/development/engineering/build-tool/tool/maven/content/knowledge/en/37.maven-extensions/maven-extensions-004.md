# Accessing `MavenProject`, `MavenSession`, and the Project Model When Extending Maven

## 1. Lesson Objectives

When writing a custom Maven plugin, you often need to know **which project is being built**, what version is actually effective after inheriting from a parent POM, where the build directory is, which modules are in the reactor, what `-D` properties the user passed, and which dependencies Maven has resolved.

Maven 3 provides two key context objects:

- **`org.apache.maven.project.MavenProject`**: represents a project/module whose model Maven has built. It holds GAV, packaging, `basedir`, build settings, dependency declarations, properties, source roots, and artifact state.
- **`org.apache.maven.execution.MavenSession`**: represents a single Maven execution. It holds the list of selected reactor projects, Maven execution goals, user properties, offline mode, settings, and shared context for the invocation.

Alongside them, **`org.apache.maven.model.Model`** is the POM structure. Never confuse a `Model` with resolved dependency artifacts or the entire `MavenSession`.

After this lesson, you will be able to:

1. Write a **Mojo** into which Maven injects `MavenProject` and `MavenSession`.
2. Read project GAV, packaging, `basedir`, `build.directory`, properties, and dependencies.
3. Distinguish **original POM**, **effective model**, **resolved artifacts**, and **reactor selection**.
4. Use `session.getProjects()`, `session.getTopLevelProject()`, `session.getUserProperties()`, `session.getGoals()`, and `session.isOffline()` properly.
5. Declare `@Mojo(requiresDependencyResolution = ResolutionScope.RUNTIME)` when resolved dependencies are genuinely needed.
6. Build a Maven 3 plugin running on **Java 17**, install it into the local Maven repository, and invoke its goals from a Java 17 consumer project with JUnit 5.
7. Understand `aggregator=true`, per-module execution, `-N`, `-pl`, `-am`, and parallel thread safety.
8. Avoid unintended mutations to `MavenProject`/Session, logging secrets, or confusing Maven Core APIs with application dependencies.

**Compatibility scope:** examples pin **Maven 3.9.9**, Java 17, and Maven Plugin Tools **3.15.2** for reproducibility. This is not a claim of latest versions. Maven 4 has different APIs/plugin behavior: consult its migration guide when migrating.

## 2. Why Not Parse `pom.xml` Yourself When Writing a Plugin?

A child POM might declare:

```xml
<parent>
    <groupId>dev.learning</groupId>
    <artifactId>build-parent</artifactId>
    <version>1.0.0</version>
</parent>
<artifactId>service</artifactId>
```

The child does not necessarily declare its own project-level `groupId` or `version`. If you use a simple XML parser that only reads local `<groupId>`/`<version>`, the plugin may report missing data even though Maven inherited both values from the parent.

The right way inside a Mojo:

```java
String gav = project.getGroupId() + ":"
        + project.getArtifactId() + ":"
        + project.getVersion();
```

Getters on `MavenProject` reflect the project after Maven's model builder has processed inheritance, interpolation, and profile activation as appropriate. You do not need to reimplement the Maven Model Builder.

**However:** having the project model built does not mean all JAR dependencies have been downloaded or placed on the resolved classpath.

## 3. Context Diagram of a Maven Plugin

```text
Maven CLI: mvn -B -ntp verify -Dinspector.tag=classroom
                         |
                         v
                    MavenSession
          (one invocation; request, reactor, props)
                         |
         +---------------+---------------+
         |                               |
         v                               v
    MavenProject A                 MavenProject B
      (module A)                     (module B)
         |                               |
         v                               v
       Model                           Model
   (effective POM)                 (effective POM)
         |
         v
  Plugin goal / Mojo
         |
         v
  Resolved artifacts
  (only when requested)
```

- `MavenSession` is not another POM; it is the context of the invocation.
- `MavenProject` is not the entire workspace; it is the project currently processed by the Mojo.
- `Model` is declarative data about dependencies/plugins/properties; it does not contain all downloaded artifact objects.
- In a multi-module reactor, a goal may run once per project while the session list holds the selected modules.

## 4. Java APIs to Know

```java
import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.Parameter;
import org.apache.maven.project.MavenProject;
import org.apache.maven.execution.MavenSession;
import org.apache.maven.model.Model;
```

This is an imports snippet, not a runnable class. A Maven plugin project typically declares:

- `maven-plugin-api` for `AbstractMojo`, `MojoExecutionException`.
- `maven-core` for `MavenProject`, `MavenSession`.
- `maven-model` for `Model`.
- `maven-artifact` for `Artifact` when reading resolved dependencies.
- `maven-plugin-annotations` for `@Mojo`, `@Parameter`, `ResolutionScope`.
- `maven-plugin-plugin` to generate the plugin descriptor inside the JAR.

Maven runtime APIs in a plugin project usually use **`provided` scope**, because the Maven runtime supplies those classes. Do not arbitrarily bundle another Maven Core inside a plugin JAR.

## 5. What Does `MavenProject` Provide?

Key `MavenProject` APIs:

| API | Purpose |
| --- | --- |
| `getGroupId()`, `getArtifactId()`, `getVersion()` | Current effective GAV |
| `getPackaging()`, `getName()` | Packaging/name |
| `getFile()`, `getBasedir()` | POM file/basedir when present |
| `getBuild()` | Build config such as directory, `finalName` |
| `getProperties()` | Project model properties |
| `getModel()` | Model attached to `MavenProject` |
| `getOriginalModel()` | Original model if available |
| `getDependencies()` | Model dependency declarations |
| `getDependencyManagement()` | Managed versions/dependencies |
| `getArtifacts()` | Resolved project artifacts, may be lazy/scope-dependent |
| `getArtifact()` | Artifact representing the project itself |
| `getModules()` | Module names declared in the model |
| `getParent()` | `MavenProject` of the declared parent if present |
| `getCompileSourceRoots()` | Current main source roots |
| `getTestCompileSourceRoots()` | Current test source roots |

**Do not treat** `MavenProject` as a global singleton. It is tied to the module/execution context. An aggregator root project and a child project are two distinct `MavenProject` instances, even when invoked by a single CLI command.

## 6. What Does `MavenSession` Provide?

`MavenSession` is the context of a single Maven execution:

| API | Practical Meaning |
| --- | --- |
| `getProjects()` | Selected reactor `MavenProject`s for the invocation |
| `getTopLevelProject()` | Top-level project of the session |
| `getCurrentProject()` | Current project per session execution context |
| `getGoals()` | Goals/phases in the execution request |
| `getUserProperties()` | User properties like `-Dinspector.tag=classroom` |
| `getSystemProperties()` | Execution system properties |
| `isOffline()` | Whether Maven is running offline |
| `getExecutionRootDirectory()` | Root directory of the execution request |
| `getSettings()` | Active Maven settings |
| `getRepositorySession()` | Maven Resolver context (advanced) |
| `getRequest()` | `MavenExecutionRequest` |

**Security:** never dump all of `getSettings()`, `getUserProperties()`, `getSystemProperties()`, or `getRequest()` in CI logs. They can carry tokens, usernames, internal repository URLs, and sensitive data.

## 7. Injecting `MavenProject` with `@Parameter`

Documented approach by Maven Plugin Tools for Maven 3:

```java
@Parameter(defaultValue = "${project}", readonly = true, required = true)
private MavenProject project;
```

- `defaultValue="${project}"` uses the Maven Plugin Parameter Expression Evaluator to inject the active `MavenProject` object.
- `readonly=true` indicates the parameter should not be arbitrarily configured by users in the POM.
- `required=true` fails configuration if the required context is absent.
- Declare `@Mojo(requiresProject = true)` for goals that need to read the project model.

**Mistake:** instantiating `new MavenProject()` inside `execute()` thinking it represents the project being built. A manually constructed object lacks the model/session context prepared by Maven.

## 8. Injecting `MavenSession`

Similarly:

```java
@Parameter(defaultValue = "${session}", readonly = true, required = true)
private MavenSession session;
```

This retrieves the session context **supplied by the Maven runtime**, rather than creating one manually.

Across Plugin Tools versions, `@Component` was previously used for session/project-scoped objects in Maven 3.2.5+, and newer docs also mention JSR-330 or `@Parameter` depending on the API. Choose the mechanism supported by your Maven + Plugin Tools version; do not place competing annotations on the same field.

This lab uses explicit **`@Parameter(defaultValue=...)`** with the Maven 3.9.9 baseline.

## 9. Project Parameter vs. Ordinary Configuration Parameter

```java
@Parameter(defaultValue = "${project}", readonly = true)
private MavenProject project;

@Parameter(property = "inspector.tag", defaultValue = "none")
private String tag;
```

- Field `project` receives Maven context.
- Field `tag` receives user-supplied configuration, e.g., `-Dinspector.tag=classroom`.
- `${project.version}` is an expression returning a version `String`; `${project}` injects the object itself.
- `property` is for a specific plugin option; it does not mean CLI `-D` automatically alters fields on `MavenProject`.
- `readonly=true` is configuration metadata, not a security sandbox.

Do not instruct users to pass `-Dproject=...` to "swap `MavenProject`" or override readonly context.

## 10. Effective Model vs. Original Model

Three distinct ways to read:

```java
Model effective = project.getModel();
Model original = project.getOriginalModel();
String version = project.getVersion();
```

- `getModel()` returns the model attached to `MavenProject` as built by Maven.
- `getOriginalModel()` gives the original POM model if available. In some contexts the original model **is absent**; check for `null`.
- `getVersion()` returns the effective version of `MavenProject`.
- Both models hold POM structure; **neither** automatically contains all resolved transitive dependency files.

For example, an original child POM may have only `artifactId` and `parent`. The effective version may be inherited from the parent, while `getOriginalModel()` still reflects the original declaration.

Do not treat `getModel()` as raw XML text. If you want a human-readable report of the effective POM, use the Maven Help Plugin `effective-pom` or explicitly serialize the `Model`.

## 11. Original Dependencies vs. Effective Model Dependencies

```java
Model original = project.getOriginalModel();
Model effective = project.getModel();

if (original != null) {
    getLog().info("Original deps: " + original.getDependencies().size());
}
getLog().info("Model deps: " + effective.getDependencies().size());
```

**How to interpret:**

- `original.getDependencies()` reflects dependency declarations of the original model.
- `effective.getDependencies()` reflects dependencies of the effective project model (which may have received inherited ones).
- The two counts need not match.
- If a project uses a BOM/`dependencyManagement`, managed versions may change without increasing the count of dependency declarations.
- Neither count includes the full transitive graph.

**Do not mutate** `project.getModel().getDependencies()` as a way to "adjust dependency resolution" inside an inspection Mojo. Maven builds the graph at appropriate stages; arbitrary mutation can leave state inconsistent.

## 12. Project Dependency vs. Resolved Artifact

Maven Model has `org.apache.maven.model.Dependency`, i.e., a **dependency declaration** with `groupId`/`artifactId`/`version`/`scope`/exclusions.

Maven's artifact API has `org.apache.maven.artifact.Artifact`, representing artifact coordinates and, once resolved, possibly pointing to the associated file/data.

Difference:

```java
int declared = project.getModel().getDependencies().size();

for (Artifact artifact : project.getArtifacts()) {
    getLog().info(artifact.getGroupId() + ":" + artifact.getArtifactId());
}
```

This snippet is **conceptual**, without surrounding imports/class. `getArtifacts()` can depend on when the goal runs, required scopes, and whether Maven has resolved dependencies yet.

If a Mojo **needs** resolved files, declare `requiresDependencyResolution` in `@Mojo`, rather than calling `getArtifacts()` and hoping everything was downloaded.

## 13. Choosing the Right `ResolutionScope`

Per Maven Plugin Tools:

| Scope Annotation | What Maven Prepares |
| --- | --- |
| `ResolutionScope.NONE` | No dependency graph required |
| `ResolutionScope.COMPILE` | Compile + provided/system per semantics |
| `ResolutionScope.RUNTIME` | Compile + runtime dependencies |
| `ResolutionScope.TEST` | Compile + provided/system + runtime + test |
| `ResolutionScope.COMPILE_PLUS_RUNTIME` | Extended scope for Maven 3 |
| `ResolutionScope.RUNTIME_PLUS_SYSTEM` | Extended scope for Maven 3 |

For a goal that only prints GAV/packaging, `requiresDependencyResolution` **is not needed**. For a goal printing resolved runtime dependencies, use `ResolutionScope.RUNTIME`. If you want to inspect the JUnit test classpath, use `ResolutionScope.TEST`, but only when truly needed.

A broader scope can cause Maven to download more artifacts and trigger unnecessary offline/mirror failures.

## 14. What Attributes Does `@Mojo` Have?

```java
@Mojo(
    name = "inspect",
    defaultPhase = LifecyclePhase.VALIDATE,
    requiresProject = true,
    threadSafe = true
)
```

- `name`: goal name.
- `defaultPhase`: default phase recorded in the descriptor.
- `requiresProject`: requires project context.
- `threadSafe`: declares the plugin implementation safe for parallel reactor execution.
- `requiresDependencyResolution`: if Maven must resolve artifacts before the goal.
- `aggregator`: relates to reactor-aggregating goals, though it does not guarantee every invocation runs once across every module on disk.

**Important:** `defaultPhase=VALIDATE` does not make the goal automatically run with every `mvn validate`. You must **bind an execution** to the lifecycle or invoke the goal directly.

## 15. Lab Architecture: Plugin + Consumer

Create two independent Maven projects:

```text
maven-model-lab/
├── plugin/
│   ├── pom.xml
│   └── src/main/java/dev/learning/maven/inspect/
│       ├── InspectMojo.java
│       └── InspectDependenciesMojo.java
└── consumer/
    ├── pom.xml
    └── src/
        ├── main/java/dev/learning/example/DemoApp.java
        └── test/java/dev/learning/example/DemoAppTest.java
```

- `plugin`: `maven-plugin` packaging, providing goals `inspect` and `inspect-deps`.
- `consumer`: Java 17 JAR project with a Commons Lang compile dependency and a JUnit test dependency.
- Build/install the plugin first into the local Maven repository.
- Switch to consumer and invoke the plugin using **fully-qualified goals** to avoid prefix ambiguity.

The lab separates the projects to avoid a cycle where the consumer needs a plugin being compiled inside the same reactor.

## 16. Complete Plugin POM (Java 17)

File `plugin/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning.maven</groupId>
    <artifactId>project-inspector-maven-plugin</artifactId>
    <version>1.0.0</version>
    <packaging>maven-plugin</packaging>
    <name>Project Inspector Maven Plugin</name>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.api.version>3.9.9</maven.api.version>
        <plugin.tools.version>3.15.2</plugin.tools.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.maven</groupId>
            <artifactId>maven-plugin-api</artifactId>
            <version>${maven.api.version}</version>
            <scope>provided</scope>
        </dependency>
        <dependency>
            <groupId>org.apache.maven</groupId>
            <artifactId>maven-core</artifactId>
            <version>${maven.api.version}</version>
            <scope>provided</scope>
        </dependency>
        <dependency>
            <groupId>org.apache.maven</groupId>
            <artifactId>maven-model</artifactId>
            <version>${maven.api.version}</version>
            <scope>provided</scope>
        </dependency>
        <dependency>
            <groupId>org.apache.maven</groupId>
            <artifactId>maven-artifact</artifactId>
            <version>${maven.api.version}</version>
            <scope>provided</scope>
        </dependency>
        <dependency>
            <groupId>org.apache.maven.plugin-tools</groupId>
            <artifactId>maven-plugin-annotations</artifactId>
            <version>${plugin.tools.version}</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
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
                <artifactId>maven-plugin-plugin</artifactId>
                <version>${plugin.tools.version}</version>
                <configuration>
                    <goalPrefix>project-inspector</goalPrefix>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

### Plugin POM Explanation

1. `<packaging>maven-plugin</packaging>` lets Maven apply the appropriate lifecycle to generate the plugin descriptor.
2. `maven-plugin-plugin` 3.15.2 scans `@Mojo` annotations and generates `META-INF/maven/plugin.xml`.
3. Plugin Tools annotations are declared as `provided`; Maven Plugin Plugin reads metadata during the build.
4. Maven Plugin API/Core/Model/Artifact versions match Maven 3.9.9 with `provided` scope.
5. Compiler Plugin pins Java target 17. The plugin JAR will require a Maven JVM runtime running JDK 17+.
6. Configuring `goalPrefix` documents the prefix; the lab still invokes via full coordinates.
7. Do not manually add a duplicate `descriptor` execution when `maven-plugin` packaging already binds that goal.
8. Maven APIs are **build-runtime APIs**, not runtime dependencies of the consumer Java application.

**Compatibility note:** compiling against Maven Core 3.9.9 does not automatically force users to run exactly Maven 3.9.9. If the plugin uses an API absent from an older Maven runtime, `NoSuchMethodError` can occur; test and constrain the supported Maven versions.

## 17. Complete `InspectMojo.java`

File `plugin/src/main/java/dev/learning/maven/inspect/InspectMojo.java`:

```java
package dev.learning.maven.inspect;

import java.util.List;

import org.apache.maven.execution.MavenSession;
import org.apache.maven.model.Model;
import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugins.annotations.LifecyclePhase;
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.Parameter;
import org.apache.maven.project.MavenProject;

@Mojo(
    name = "inspect",
    defaultPhase = LifecyclePhase.VALIDATE,
    requiresProject = true,
    threadSafe = true
)
public final class InspectMojo extends AbstractMojo {

    @Parameter(defaultValue = "${project}", readonly = true, required = true)
    private MavenProject project;

    @Parameter(defaultValue = "${session}", readonly = true, required = true)
    private MavenSession session;

    @Parameter(property = "inspector.showReactor", defaultValue = "true")
    private boolean showReactor;

    @Override
    public void execute() throws MojoExecutionException {
        if (project == null || session == null) {
            throw new MojoExecutionException(
                    "Maven project/session context is unavailable");
        }

        Model effective = project.getModel();
        Model original = project.getOriginalModel();

        getLog().info("project.gav=" + project.getGroupId()
                + ":" + project.getArtifactId()
                + ":" + project.getVersion());

        getLog().info("project.packaging=" + project.getPackaging());
        getLog().info("project.basedir=" + project.getBasedir());
        getLog().info("project.build.directory="
                + project.getBuild().getDirectory());

        getLog().info("model.version=" + effective.getModelVersion());
        getLog().info("model.effective.dependencies="
                + effective.getDependencies().size());

        if (original != null) {
            getLog().info("model.original.dependencies="
                    + original.getDependencies().size());
        } else {
            getLog().info("model.original=unavailable");
        }

        getLog().info("session.offline=" + session.isOffline());
        getLog().info("session.user.inspector.tag="
                + session.getUserProperties()
                         .getProperty("inspector.tag", "unset"));

        List<MavenProject> projects = session.getProjects();
        int size = projects == null ? 0 : projects.size();
        getLog().info("session.selected.projects=" + size);

        if (showReactor && projects != null) {
            for (MavenProject item : projects) {
                getLog().info("reactor.project="
                        + item.getGroupId() + ":"
                        + item.getArtifactId() + ":"
                        + item.getVersion());
            }
        }
    }
}
```

### Reading the Code Accurately

- `project` and `session` are injected by Maven **before `execute()`**.
- `project.getGroupId`/`getArtifactId`/`getVersion` return the effective GAV.
- `project.getBuild().getDirectory()` reads the configured build directory instead of hardcoding `target`.
- `effective.getDependencies().size()` counts effective model dependencies, not transitive JARs.
- `original` is null-checked because you should not assume every synthetic/project model has an original POM.
- `session.getUserProperties()` reads only the `inspector.tag` key, avoiding logging credentials.
- `session.getProjects()` holds the selected reactor projects.
- `showReactor` is a user-configurable option, passable via `-Dinspector.showReactor=false`.
- Does not mutate `MavenProject`/Session, giving the lab logic a read-only design.

## 18. Complete `InspectDependenciesMojo.java`

File `plugin/src/main/java/dev/learning/maven/inspect/InspectDependenciesMojo.java`:

```java
package dev.learning.maven.inspect;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Set;

import org.apache.maven.artifact.Artifact;
import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.Parameter;
import org.apache.maven.plugins.annotations.ResolutionScope;
import org.apache.maven.project.MavenProject;

@Mojo(
    name = "inspect-deps",
    requiresProject = true,
    requiresDependencyResolution = ResolutionScope.RUNTIME,
    threadSafe = true
)
public final class InspectDependenciesMojo extends AbstractMojo {

    @Parameter(defaultValue = "${project}", readonly = true, required = true)
    private MavenProject project;

    @Override
    public void execute() throws MojoExecutionException {
        if (project == null) {
            throw new MojoExecutionException("No Maven project injected");
        }

        Set<Artifact> artifacts = project.getArtifacts();
        List<String> lines = new ArrayList<>();

        for (Artifact artifact : artifacts) {
            lines.add(artifact.getGroupId() + ":"
                    + artifact.getArtifactId() + ":"
                    + artifact.getVersion() + ":"
                    + artifact.getScope());
        }

        Collections.sort(lines);
        getLog().info("runtime.resolved.count=" + lines.size());

        for (String line : lines) {
            getLog().info("runtime.artifact=" + line);
        }
    }
}
```

### Why `requiresDependencyResolution = RUNTIME`?

The first goal `inspect` reads project metadata and **does not need to download project runtime JARs**. The `inspect-deps` goal needs resolved artifacts, so Maven prepares the runtime classpath per the annotation before execution.

In the lab's consumer, the Commons Lang compile dependency typically appears in the runtime artifact set; the JUnit Jupiter test dependency is not in runtime scope. Other projects may have many transitive runtime JARs.

Do not assume `getArtifacts()` is always populated before `compile` or `test`: its content can be lazy and depends on resolution scope/phase. Annotation requirements make that explicit.

## 19. Comparing the Two Mojos

| Aspect | `inspect` | `inspect-deps` |
| --- | --- | --- |
| Injects `MavenProject` | Yes | Yes |
| Injects `MavenSession` | Yes | Not needed |
| Reads `getModel()` | Yes | Not needed |
| Reads `getOriginalModel()` | Yes | Not needed |
| Views selected reactor list | Yes | Not needed |
| Requires project runtime artifacts | No | Yes |
| May need to download Commons Lang before execute | Not necessarily | Yes when uncached |
| Counts JUnit test dependency as runtime artifact | Does not | No |
| Mutates project/session model | No | No |

**Do not configure `ResolutionScope.TEST` on every goal**: doing so can increase network/CPU load and cause failures in offline environments even when a goal only needs to read the version.

## 20. Independent Consumer `pom.xml`

File `consumer/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning.example</groupId>
    <artifactId>demo-consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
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
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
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
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The consumer POM **does not declare the custom plugin**; we invoke the goal directly via full coordinates to verify injection. Having the plugin in the local Maven repository **does not mean** the plugin automatically runs during `mvn verify`.

## 21. Consumer Main Java

File `consumer/src/main/java/dev/learning/example/DemoApp.java`:

```java
package dev.learning.example;

import org.apache.commons.lang3.StringUtils;

public final class DemoApp {
    private DemoApp() {
    }

    public static String message() {
        return "Hello " + StringUtils.capitalize("maven") + " model";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

**Exact stdout of the application**:

```text
Hello Maven model
```

This is runnable Java 17 if the Commons Lang JAR is on the runtime classpath. The POM creates a plain JAR without a `Main-Class`, so **do not suggest** running `java -jar target/demo-consumer-1.0.0.jar` as an executable JAR.

## 22. Consumer JUnit Test

File `consumer/src/test/java/dev/learning/example/DemoAppTest.java`:

```java
package dev.learning.example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class DemoAppTest {
    @Test
    void messageIsStable() {
        assertEquals("Hello Maven model", DemoApp.message());
    }
}
```

The unit test uses JUnit Jupiter 5.11.4 in `test` scope and Surefire 3.2.5. This test verifies Java main behavior, **not** replacing plugin descriptor/injection integration tests.

## 23. Building and Installing the Plugin

From `maven-model-lab/`:

**Linux/macOS:**

```bash
cd plugin
mvn -B -ntp clean install
jar tf target/project-inspector-maven-plugin-1.0.0.jar
```

**Windows PowerShell:**

```powershell
Set-Location plugin
mvn -B -ntp clean install
jar tf "target\project-inspector-maven-plugin-1.0.0.jar"
```

When successful, Maven Plugin Plugin creates `META-INF/maven/plugin.xml` inside the plugin JAR. In the listing, look for:

```text
META-INF/maven/plugin.xml
dev/learning/maven/inspect/InspectMojo.class
dev/learning/maven/inspect/InspectDependenciesMojo.class
```

These are **entries that must appear**, not the entire output. Maven Plugin Tools also records goal descriptors for `inspect` and `inspect-deps`.

`mvn install` writes the plugin artifact to the **local Maven repository**; it does not publish to Maven Central. The consumer must use the same Maven repository or a repository that actually hosts the appropriate plugin artifact.

## 24. Running the Plugin from the Consumer

From `plugin`, switch to `consumer` and build:

**Linux/macOS:**

```bash
cd ../consumer
mvn -B -ntp clean verify
mvn -B -ntp dev.learning.maven:project-inspector-maven-plugin:1.0.0:inspect -Dinspector.tag=classroom
```

**Windows PowerShell:**

```powershell
Set-Location ..\consumer
mvn -B -ntp clean verify
mvn -B -ntp dev.learning.maven:project-inspector-maven-plugin:1.0.0:inspect "-Dinspector.tag=classroom"
```

Expected **core log lines**, omitting Maven banners and machine-specific paths:

```text
[INFO] project.gav=dev.learning.example:demo-consumer:1.0.0
[INFO] project.packaging=jar
[INFO] model.version=4.0.0
[INFO] model.effective.dependencies=2
[INFO] model.original.dependencies=2
[INFO] session.offline=false
[INFO] session.user.inspector.tag=classroom
[INFO] session.selected.projects=1
[INFO] reactor.project=dev.learning.example:demo-consumer:1.0.0
```

**Lines for `basedir`/`build.directory` vary by machine and are omitted from the example.** `session.offline=false` assumes you did not pass `-o`. The selected projects count of 1 applies to a standalone consumer, not a guarantee for a multi-module project.

If the Maven runtime/Plugin Tools differs from the baseline, log text may vary; what to verify are the project/session values.

## 25. Running `inspect-deps` and Comparing Scopes

In `consumer`:

```bash
mvn -B -ntp dev.learning.maven:project-inspector-maven-plugin:1.0.0:inspect-deps
```

With the baseline consumer's runtime dependency graph, the expected key line is:

```text
[INFO] runtime.artifact=org.apache.commons:commons-lang3:3.14.0:compile
```

- Commons Lang is a compile dependency yet is used at runtime, so it appears in the runtime resolution scope.
- JUnit Jupiter is a test-only dependency, so it normally does not appear in a goal requesting runtime scope.
- `model.effective.dependencies=2` in the earlier goal **does not contradict** a smaller runtime resolved artifact set.
- Plugin API/Core dependencies in the plugin project **do not turn into project dependencies of the consumer**.

Do not hardcode `runtime.resolved.count=1` in automated tests across arbitrary invocations: if a project has additional transitive deps, profiles, or prior goals, the data can change.

## 26. Running Java Main with the Right Classpath

Conveniently using Maven Exec Plugin with full coordinates:

```bash
mvn -B -ntp org.codehaus.mojo:exec-maven-plugin:3.5.0:java -Dexec.mainClass=dev.learning.example.DemoApp
```

Program stdout:

```text
Hello Maven model
```

Exec Plugin may need to be downloaded on first run; it is a separate plugin, not a goal of the inspector plugin.

**Linux/macOS** with the default local Maven repo:

```bash
java -cp "target/classes:$HOME/.m2/repository/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar" dev.learning.example.DemoApp
```

**Windows PowerShell** with the default local repo:

```powershell
java -cp "target\classes;$HOME\.m2\repository\org\apache\commons\commons-lang3\3.14.0\commons-lang3-3.14.0.jar" dev.learning.example.DemoApp
```

If using `-Dmaven.repo.local` or custom Maven settings, adjust the path in `-cp`. Both direct `java` commands require `target/classes` to have been built first.

## 27. Direct Goal vs. Lifecycle Phase

A `@Mojo(defaultPhase=VALIDATE)` **does not mean** it automatically runs in every:

```bash
mvn validate
```

A full-coordinate command:

```bash
mvn dev.learning.maven:project-inspector-maven-plugin:1.0.0:inspect
```

executes the specific goal **without forcing Maven to run the entire compile/test lifecycle**.

To run `inspect` automatically with `mvn validate`, declare an execution in **`consumer/pom.xml`**:

```xml
<plugin>
    <groupId>dev.learning.maven</groupId>
    <artifactId>project-inspector-maven-plugin</artifactId>
    <version>1.0.0</version>
    <executions>
        <execution>
            <id>inspect-on-validate</id>
            <phase>validate</phase>
            <goals>
                <goal>inspect</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This fragment must sit under `<build><plugins>...</plugins></build>`. It is an **optional addition**, absent from the baseline consumer POM.

After binding:

```bash
mvn -B -ntp validate -Dinspector.tag=lifecycle
```

`inspect` is invoked by the lifecycle. If you run `mvn validate plugin:inspect` while `inspect` is already bound to `validate`, the goal may run **twice**.

`pluginManagement` manages versions/config but **does not automatically activate** custom goal executions.

## 28. Reactor Projects vs. Modules Declared in the POM

Example:

```text
reactor/
├── pom.xml             packaging pom
├── api/pom.xml
└── service/pom.xml
```

Root POM declares:

```xml
<modules>
    <module>api</module>
    <module>service</module>
</modules>
```

Distinguish:

- `rootProject.getModules()` returns the list of module names declared in the root model, such as `api`, `service`.
- `session.getProjects()` returns the `MavenProject` objects **selected by Maven in the invocation**.
- `session.getTopLevelProject()` returns the top-level project of the session.
- `session.getExecutionRootDirectory()` returns the execution root directory.
- `project.getBasedir()` returns the directory of the **module currently being processed**.
- `project.getParent()` refers to the declared parent POM, not necessarily the aggregator root.

Do not equate **aggregation** (`<modules>`) with **inheritance** (`<parent>`). An aggregator POM may not be the parent of every module and vice versa.

## 29. How `-N`, `-pl`, and `-am` Affect `session.getProjects`

From the reactor root:

```bash
mvn -B -ntp validate
mvn -B -ntp -N validate
mvn -B -ntp -pl :service validate
mvn -B -ntp -pl :service -am validate
```

- Commands without selectors normally select reactor projects via normal traversal.
- `-N` is non-recursive, not processing child modules as a full reactor.
- `-pl :service` selects the `service` module.
- `-am` also selects upstream reactor dependencies needed to build that module.

Therefore, **do not assert** that `session.getProjects().size()` equals the number of child directories on disk. It represents the selected Maven projects for the request.

A per-module plugin may execute multiple times with **different injected `project` instances**, while `session.getProjects()` still describes the selected reactor for the invocation.

## 30. Aggregator Mojo vs. Per-Project Mojo

A goal used to aggregate across the entire reactor may declare:

```java
@Mojo(
    name = "aggregate-report",
    aggregator = true,
    requiresProject = true
)
```

This is only an annotation fragment, not a complete program.

Aggregator behavior depends on how the goal is invoked, the lifecycle, and reactor selection. **Do not treat** `aggregator=true` as a guarantee to "scan every module on the filesystem" when the user passes `-pl`, `-N`, or invokes from a submodule.

When designing an aggregator:

1. Specify whether it must run from the root or only over the selected reactor.
2. Iterate `session.getProjects()` according to context.
3. Avoid writing to the same output file from concurrent per-module goals.
4. If running in parallel, explicitly define thread safety.
5. Aggregate only data from modules actually selected by Maven.
6. Do not mutate module object state if the goal only produces a report.

## 31. Does `getCurrentProject` Replace the Injected `project`?

`MavenSession` has the API:

```java
MavenProject current = session.getCurrentProject();
```

However, if the Mojo already injects:

```java
@Parameter(defaultValue = "${project}", readonly = true)
private MavenProject project;
```

**prefer the injected `project`** for current-module processing. `session.getCurrentProject()` depends on execution context, not an arbitrary module selector. In a parallel reactor, do not rely on a session-global mutable current-project field as thread-safe.

Do not call `session.setCurrentProject(...)` in a plugin just to force a child module's context.

## 32. User Properties vs. Project Properties

In the POM:

```xml
<properties>
    <application.language>vi</application.language>
</properties>
```

In the Mojo:

```java
String language = project.getProperties()
        .getProperty("application.language", "unset");

String tag = session.getUserProperties()
        .getProperty("inspector.tag", "unset");
```

- `project.getProperties()` belongs to the `MavenProject` model and may include inherited/effective values.
- `session.getUserProperties()` holds user overrides like `-Dinspector.tag=classroom`.
- `session.getSystemProperties()` contains system properties used for model building/profile activation.
- `@Parameter(property = "inspector.tag")` is the proper way to declare a configurable **plugin option**.
- Do not assume every CLI `-D` value is written into `project.getProperties()` verbatim like in a raw POM.

**Security note:** project, user, and system properties can contain tokens or internal paths; only log explicitly permitted keys.

## 33. The Project Build Directory Should Come from the Model

A project may override:

```xml
<build>
    <directory>build-output</directory>
</build>
```

Do not hardcode:

```java
File dir = new File(project.getBasedir(), "target");
```

Instead use:

```java
String configuredDirectory = project.getBuild().getDirectory();
File dir = new File(configuredDirectory);
```

This is a code fragment requiring `import java.io.File`. It reflects the configured build directory in the effective Maven model. For a submodule, `basedir` differs from the execution root, so do not join paths from the session root assuming a single module.

## 34. Source Roots and Generated Sources

`MavenProject` provides:

```java
List<String> mainRoots = project.getCompileSourceRoots();
List<String> testRoots = project.getTestCompileSourceRoots();
```

This fragment requires `import java.util.List`.

If a Mojo runs at `validate`, generated source roots added by a code generator bound to `generate-sources` **may not have been added yet**. The information depends on the lifecycle phase and prior plugin executions.

When writing an actual code-generator goal, you may use:

```java
project.addCompileSourceRoot(generatedDirectory.getAbsolutePath());
```

or for tests:

```java
project.addTestCompileSourceRoot(generatedTestDir.getAbsolutePath());
```

These lines are **conditional fragments**: directories must be valid `java.io.File` instances, the code generator must actually create source files, and the goal should run before `compile`/`testCompile` in `generate-sources`/`generate-test-sources`.

**Do not add source roots in a goal that only reads metadata**: that is a mutation altering build state unnecessarily and can affect downstream goals.

## 35. Project Artifact vs. Resolved Dependency Artifacts

Two easily confused APIs:

```java
Artifact currentProjectArtifact = project.getArtifact();
Set<Artifact> dependencies = project.getArtifacts();
```

- `getArtifact()` is the artifact representing **the project itself** (its packaged coordinates).
- `getArtifacts()` returns resolved project dependencies, possibly including transitive artifacts, filtered by scope/phase.
- `getDependencies()` returns declarations, not the resolved file set.
- `getDependencyManagement()` holds managed version/scope rules and does not automatically add dependencies to the project.

If a plugin needs JAR file bytes, verify the resolved artifact state and valid `artifact.getFile()`. Do not assume a `Model` `Dependency` has a JAR `File`, as it is just a POM declaration.

## 36. Why Should You Not Mutate `Model` Inside `inspect`?

`project.getModel()` gives you a `Model` object, but changing a field on it does not make Maven **re-run the entire Model Builder/Resolver**.

Example:

```java
project.getModel().setVersion("2.0.0");
```

This is a **do-not-do example**, not part of the runnable lab. It can make `MavenProject`'s effective GAV, artifact, reactor dependency graph, and other state inconsistent.

If you need to produce new metadata:

- Prefer plugin configuration `@Parameter`s.
- If generated source roots are needed, mutate via the dedicated API in the right phase.
- If attached artifacts are needed, use Maven Project Helper APIs and understand the lifecycle.
- If changing versions/dependencies, update the POM before Maven builds the model rather than mutating arbitrarily inside an inspection Mojo.

Plugins should treat the project model as **read-only by default**.

## 37. Maven API Version and Compatibility

The lab pins Maven API 3.9.9 and Java release 17 to keep verification simple, but:

- Java 17 plugin bytecode requires the Maven JVM to run JDK 17+, even if the consumer's compile target differs.
- Maven 3.8.x may lack Maven Core APIs used by a plugin compiled against 3.9.9.
- Maven 4 has different APIs/models/migration paths; do not assume binary compatibility.
- Improperly bundling a `maven-core` JAR on the plugin runtime classpath can cause classloading clashes.
- The Maven Plugin Tools version must be compatible with the chosen minimum Maven runtime.
- Testing Harness/Invoker across multiple Maven versions is the sound way to publish a real supported range.

Do not claim "supports all Maven 3" when you have only built and tested on Maven 3.9.9.

## 38. Where Is the Maven Plugin Descriptor Generated?

A Maven plugin JAR contains:

```text
META-INF/maven/plugin.xml
```

The descriptor records:

- Goal names `inspect`, `inspect-deps`.
- Java implementation classes.
- Default lifecycle phase if any.
- Project/aggregator/thread-safety requirements.
- Dependency resolution requirements.
- Parameters and default values.

After `mvn clean install` on the plugin project, use `jar tf` to check that the descriptor is inside the plugin JAR. If absent, inspect packaging, `maven-plugin-plugin` version, annotation scanning, and goal execution at `process-classes`.

Do not manually edit `plugin.xml` inside the JAR. Update Java annotations/POM, rebuild, and re-verify.

## 39. Help Plugin `describe` to Verify Goal Metadata

After installing the plugin, in `consumer`:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.1:describe -Dplugin=dev.learning.maven:project-inspector-maven-plugin -Ddetail
```

This command may need to download the Maven Help Plugin if the cache is empty. It displays the plugin's goals and parameters.

If the goal does not appear:

- Check the plugin JAR descriptor.
- Check whether the plugin's and consumer's local Maven repository paths match.
- Check the GAV/version being resolved to avoid picking up another cached plugin version.
- Check whether `@Mojo` was extracted by Plugin Tools.
- Check prefix vs. full-coordinate differences.

Do not wipe all of `~/.m2/repository` as a first step.

## 40. Plugin Prefix Is Not Full-Coordinate Invocation

Full goal:

```bash
mvn dev.learning.maven:project-inspector-maven-plugin:1.0.0:inspect
```

Short goal by naming convention may use prefix `project-inspector`:

```bash
mvn project-inspector:inspect
```

However, short prefixes may require proper `pluginGroups`/metadata/plugin registration. **Prefer full-coordinate goals** in the lab to avoid confusing prefix lookup failures with Mojo injection bugs.

If the full goal runs but the short goal fails, check plugin prefix mapping. If neither fetches the artifact, check plugin repositories, local cache, and credentials.

## 41. Testing a Plugin: Not Just `new Mojo().execute()`

A unit test like:

```java
InspectMojo mojo = new InspectMojo();
mojo.execute();
```

does not represent a Maven invocation because `MavenProject`/`MavenSession` fields have not been injected by the Maven runtime.

To test properly:

1. Unit test domain logic separated from the Maven context.
2. Test the plugin artifact's descriptor.
3. Use Maven Plugin Testing Harness for injection/project fixtures.
4. Use Maven Invoker Plugin to run consumer fixtures in a real Maven process.
5. Run reactor tests with parent/child, `-N`, `-pl`, `-am`.
6. Test with `ResolutionScope.RUNTIME`/`TEST`, offline mode, and a custom local repo.
7. Test against Java/Maven versions in the supported range.
8. Verify no secrets are logged and project state is not mutated.

A direct CLI run on a consumer as in the lab is a **useful end-to-end smoke test**, though it does not replace a test matrix for a production plugin.

## 42. Thread Safety and Parallel Reactor

`@Mojo(threadSafe=true)` is a declaration by the plugin author, not an automatic lock.

If a plugin only reads fields from `MavenProject` and `MavenSession` and logs them, a simple implementation can fit parallel builds. However, when adding logic:

- Do not store the current `MavenProject` in a static mutable field.
- Do not write to the same output file from every module simultaneously.
- Do not mutate `session.getProjects()` or `MavenSession` request state.
- Do not modify shared `MavenProject` properties without understanding lifecycle ordering.
- Do not assume `mvn -T 1C` logs follow module order.
- Use per-module output paths if not generating an aggregator report.
- Write integration tests for parallel builds and interacting plugins.

Do not declare `threadSafe=true` if the goal writes/mutates shared state without being engineered safely.

## 43. Multi-Module Scenario: A Goal Can Run Multiple Times

If a plugin execution is inherited from a parent into modules, Maven may execute `inspect` on multiple projects:

```text
root (packaging pom)
api  (packaging jar)
service (packaging jar)
```

The log may contain three `project.gav` lines, each corresponding to **one injected `MavenProject`**.

On the other hand, `session.selected.projects` may have the same value across those executions because it represents the selected reactor set.

**Do not assume the Mojo execution count equals the number of projects in the session without checking execution bindings and `aggregator` flags**. A goal may be skipped by profiles, module selection, or plugin configuration.

## 44. Debugging Injection When `project` Is Null

Common causes:

| Situation | Diagnosis |
| --- | --- |
| Calling `new InspectMojo()` directly | No Maven injection |
| Field missing `@Parameter` | Descriptor lacks injection expression |
| `@Mojo(requiresProject=false)` yet goal reads project | Project context not guaranteed |
| Goal invoked outside a project folder | Maven may have no POM/project |
| Plugin descriptor out of sync with new class | Old plugin artifact built/installed |
| Different Maven/Plugin Tools version | Check descriptor and compatibility |
| Tester instantiates Mojo outside harness | Requires Maven process or harness |

If a goal has `requiresProject=true`, running outside a Maven project will not provide the expected context; Maven may fail before `execute()`.

Do not patch over it by creating a dummy `new MavenProject()` and printing fake data.

## 45. Debugging When `getArtifacts` Is Empty

If an inspect goal is invoked at `validate` without declaring dependency resolution, Maven may not have resolved artifacts yet.

Steps:

1. Check the goal's purpose: does it need model declarations or resolved files?
2. If it only needs declarations, read `project.getDependencies()` or `getModel()`.
3. If it needs the resolved runtime graph, declare `requiresDependencyResolution = ResolutionScope.RUNTIME`.
4. If it needs test scope, choose `ResolutionScope.TEST`.
5. Rebuild the plugin and verify the descriptor reflects the new requirement.
6. Invoke the goal directly on a consumer that has actual dependencies.
7. If Maven fails to download JARs, check repository/network instead of treating an empty graph as an API bug.

**Do not force every goal to resolve `TEST` scope** to "fix" the graph, as that adds unnecessary overhead.

## 46. Diagnosing Build Directory and Reactor Paths

If the plugin logs:

```text
project.basedir=/workspace/reactor/service
project.build.directory=/workspace/reactor/service/build-output
session.executionRoot=/workspace/reactor
```

These are **illustrative paths**, not the expected output of the single-module lab. Each field means:

- Project `basedir` belongs to the module.
- Build directory comes from the module's effective build config.
- Execution root belongs to the Maven invocation.

A plugin writing a shared report at the root should not assume `project.getBasedir()` is the root. If a root-based report is needed, define requirements clearly and obtain the directory from the appropriate session context.

## 47. Errors Caused by Maven Runtime Classpath vs. Java Application Classpath

The `project-inspector-maven-plugin` plugin runs inside the **Maven plugin realm** and uses Maven Core/Plugin API classes supplied by Maven.

The consumer Java application uses Commons Lang/JUnit per the project dependency graph. The two classpaths are separate:

| Classpath | Contains |
| --- | --- |
| Maven JVM/Plugin realm | Maven Core, plugin JAR, plugin dependencies |
| Project compile/runtime | Commons Lang and source output |
| Project test | JUnit Jupiter and test output |
| Resolved artifact set of `inspect-deps` | Project artifacts per `RUNTIME` scope |

A `ClassNotFoundException` inside the plugin may stem from the plugin realm; a `NoClassDefFoundError` when running `DemoApp` may stem from Commons Lang missing from the application classpath.

**Do not edit consumer `dependencyManagement` to fix a Maven plugin API mismatch** if the error lies in the plugin realm.

## 48. Anti-Patterns to Avoid

- Parsing POM XML manually and ignoring parent/BOM/profiles.
- `new MavenProject()` or `new MavenSession()` instead of injection.
- Trying to inject `session` via a user-configurable `String` parameter.
- Printing all of `Settings`/`UserProperties` to CI logs.
- Reading `getArtifacts()` in a goal without requesting resolution and claiming the graph is "empty."
- Calling `project.getModel().setVersion()` arbitrarily during the lifecycle.
- Hardcoding `target/` and working directory root.
- Assuming `session.getProjects()` contains every directory/module on disk.
- Assuming `@Mojo(defaultPhase=...)` auto-binds to all projects.
- Using short prefixes when debugging plugin artifact versions.
- Bundling Maven Core into a plugin JAR and causing runtime API conflicts.
- Declaring `threadSafe` while writing to a shared file without synchronization.
- Assuming the plugin-building machine's Maven/JDK version matches the consumer's.
- Disabling tests or short-circuiting the lifecycle just to get a `"BUILD SUCCESS"` log.
- Skipping plugin descriptor QA before publishing a plugin.

## 49. Checklist When Writing a Plugin Reading Project/Session

- [ ] Maven/Java baseline is clearly defined (e.g., Maven 3.9.9, Java 17).
- [ ] Plugin project uses `maven-plugin` packaging.
- [ ] Maven Plugin Plugin version and annotations are pinned.
- [ ] Maven API/Core/Model dependencies are declared `provided`.
- [ ] Has `@Mojo(name=...)` and a valid goal descriptor.
- [ ] Uses `@Parameter(defaultValue="${project}", readonly=true)`.
- [ ] Uses `@Parameter(defaultValue="${session}", readonly=true)`.
- [ ] Goal requiring a project sets `requiresProject=true`.
- [ ] Reads effective GAV via `MavenProject` getters.
- [ ] `getOriginalModel()` is null-checked.
- [ ] Does not confuse model declarations with resolved artifacts.
- [ ] Goals needing artifact files declare `requiresDependencyResolution` with the right scope.
- [ ] Does not use `TEST` scope if only `runtime` is needed.
- [ ] Uses `getBuild().getDirectory()` instead of hardcoded `target`.
- [ ] Distinguishes `getModules()` and `session.getProjects()`.
- [ ] Handles `-N`, `-pl`, `-am` in tests if writing an aggregator.
- [ ] Does not rely on `getCurrentProject()` as a global selector.
- [ ] Does not mutate the model inside an inspect goal.
- [ ] If registering generated source roots, runs in the right phase and has tests.
- [ ] Does not print secrets from settings/user/system properties.
- [ ] Thread-safe declaration reflects the real implementation.
- [ ] Builds/installs the plugin before running the consumer's full-coordinate goal.
- [ ] `plugin.xml` is present in the artifact.
- [ ] Has an integration smoke test on a consumer.
- [ ] Tests child/parent inheritance and build-directory overrides.
- [ ] Tests Maven runtime compatibility.
- [ ] Does not confuse the plugin realm with the project dependency classpath.
- [ ] Provides clear error messages when Maven context is absent.
- [ ] Consults official Javadocs when upgrading Maven versions.
- [ ] Does not invoke the goal directly and bind it to the lifecycle at the same time unless double execution is intended.

## 50. Exercises with Answers

1. **What does `MavenProject` represent?**  
   A project/module whose model has been built by Maven.

2. **What does `MavenSession` represent?**  
   A Maven execution context and selected reactor.

3. **How do you inject `MavenProject` in the lab?**  
   `@Parameter(defaultValue = "${project}", readonly = true)`.

4. **How do you inject `MavenSession`?**  
   `@Parameter(defaultValue = "${session}", readonly = true)`.

5. **Is `new MavenProject()` equivalent to the injected project?**  
   No.

6. **API to read the project `groupId`?**  
   `project.getGroupId()`.

7. **API to read the effective version?**  
   `project.getVersion()`.

8. **API to read the current model?**  
   `project.getModel()`.

9. **API to read the original POM model?**  
   `project.getOriginalModel()` with a null check.

10. **Does `getModel().getDependencies()` include transitive artifacts?**  
    No, it holds model dependency declarations.

11. **API for resolved project artifacts?**  
    `project.getArtifacts()` after appropriate resolution.

12. **Which annotation is used to request runtime dependencies?**  
    `requiresDependencyResolution = ResolutionScope.RUNTIME`.

13. **Does `RUNTIME` scope include JUnit test-only dependencies?**  
    Not in normal runtime resolution.

14. **Which scope should be chosen for test artifacts?**  
    `ResolutionScope.TEST`.

15. **What is the lab's plugin packaging?**  
    `maven-plugin`.

16. **What scope do plugin Maven Core dependencies use?**  
    `provided`.

17. **What does the `inspect` goal read?**  
    `MavenProject` model and `MavenSession` context.

18. **What does the `inspect-deps` goal do?**  
    Requests runtime resolution and reads `getArtifacts()`.

19. **Which descriptor file is critical?**  
    `META-INF/maven/plugin.xml`.

20. **Command to install the plugin locally?**  
    `mvn -B -ntp clean install` in the plugin project.

21. **Full-coordinate `inspect` goal?**  
    `mvn dev.learning.maven:project-inspector-maven-plugin:1.0.0:inspect`.

22. **Must the consumer declare the plugin in its POM to invoke a full goal?**  
    Not necessarily, if the artifact can be resolved.

23. **Does `defaultPhase` `VALIDATE` automatically make the goal run on `mvn validate`?**  
    No, a lifecycle execution must be bound.

24. **Where is a goal bound in a POM?**  
    `build/plugins` with `executions/execution/phase/goals`.

25. **Does `pluginManagement` automatically run `inspect`?**  
    No.

26. **Does `session.getProjects()` always equal the number of folders in the reactor?**  
    No, it depends on the selected projects.

27. **What does `project.getModules()` return?**  
    Module names declared in the current project's model.

28. **What does `-N` affect?**  
    Does not recurse into child modules.

29. **What does `-pl` affect?**  
    Selects a subset of reactor projects.

30. **What does `-am` affect?**  
    Adds upstream reactor dependencies needed to build the selected modules.

31. **Is the top-level project always equal to the injected project?**  
    No.

32. **In a per-module Mojo, which object should you rely on?**  
    The injected `MavenProject`.

33. **What can `session.getUserProperties()` read?**  
    User properties such as CLI `-Dinspector.tag=classroom`.

34. **Should you log the entirety of `Settings`?**  
    No, it could leak credentials.

35. **Where should the build directory be obtained from?**  
    `project.getBuild().getDirectory()`.

36. **Main source roots API?**  
    `project.getCompileSourceRoots()`.

37. **When is `addCompileSourceRoot` appropriate?**  
    A source-generating goal that actually creates files before compilation.

38. **Should you modify the project `Model` version inside `inspect`?**  
    No, it causes state inconsistency.

39. **Does `threadSafe=true` create thread safety on its own?**  
    No; the implementation itself must actually be safe.

40. **What does Java main `DemoApp` print?**  
    `Hello Maven model`.

41. **Direct compile dependency of the consumer?**  
    Commons Lang 3.14.0.

42. **Test dependency of the consumer?**  
    JUnit Jupiter 5.11.4.

43. **Why is the model count 2 while the runtime graph has fewer?**  
    JUnit is in `test` scope and excluded from the runtime graph.

44. **Can Maven 3 API plugins be used unmodified on Maven 4?**  
    No, check compatibility/migration.

45. **Plugin prefix fails while full goal succeeds: what to check?**  
    Prefix mapping/`pluginGroups`/repository metadata.

46. **How do you test injection end-to-end?**  
    Maven Invoker/Plugin Testing Harness or a real Maven process.

47. **Which `MavenSession` method checks offline mode?**  
    `session.isOffline()`.

48. **Which `MavenSession` method retrieves goals?**  
    `session.getGoals()`.

49. **Should a plugin store the current `MavenProject` in a static field?**  
    No, wrong context/races in a parallel reactor.

50. **Core principle?**  
    Distinguish project model, Maven session/reactor, and resolved artifacts; inject proper context, and read or mutate intentionally according to the lifecycle.

## 51. Official References

- [Apache Maven — Guide to Developing Java Plugins](https://maven.apache.org/guides/plugin/guide-java-plugin-development.html): Mojo, plugin packaging, annotations, and execution.
- [Maven Plugin Tools — Annotations](https://maven.apache.org/plugin-tools/maven-plugin-tools-annotations/): `@Mojo`, `@Parameter`, context injection.
- [Maven Plugin Tools — @Parameter API](https://maven.apache.org/plugin-tools/apidocs/org/apache/maven/plugins/annotations/Parameter.html): `defaultValue`, `readonly`, `required`, `property`.
- [Maven Plugin Tools — @Mojo API](https://maven.apache.org/plugin-tools/apidocs/org/apache/maven/plugins/annotations/Mojo.html): `goal`, `phase`, `threadSafe`, `aggregator`.
- [Maven Plugin Tools — ResolutionScope](https://maven.apache.org/plugin-tools/maven-plugin-annotations/apidocs/org/apache/maven/plugins/annotations/ResolutionScope.html): `COMPILE`, `RUNTIME`, `TEST`.
- [Maven Core 3.9.9 — MavenProject API](https://maven.apache.org/ref/3.9.9/maven-core/apidocs/org/apache/maven/project/MavenProject.html): `Model`, GAV, build, roots, artifacts.
- [Maven Core 3.9.9 — MavenSession API](https://maven.apache.org/ref/3.9.9/maven-core/apidocs/org/apache/maven/execution/MavenSession.html): session goals, projects, user properties, offline.
- [Maven Core 3.9.9 — MavenProject source](https://maven.apache.org/ref/3.9.9/maven-core/xref/org/apache/maven/project/MavenProject.html): `getModel`/`getArtifacts` implementation.
- [Maven POM Reference](https://maven.apache.org/pom.html): parent, modules, properties, dependency management.
- [Maven Guide to Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor sorting/selection.
- [Maven Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scopes/transitive/mediation.
- [Maven Help Plugin — describe](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html): inspecting goals and parameters.
- [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): inspecting effective model.
- [Maven Plugin Plugin — descriptor](https://maven.apache.org/plugin-tools/maven-plugin-plugin/descriptor-mojo.html): generating descriptor from Mojo annotations.
- [Maven Plugin Testing Harness](https://maven.apache.org/plugin-testing/): testing Mojos in a Maven context.
- [Maven Invoker Plugin](https://maven.apache.org/plugins/maven-invoker-plugin/): consumer integration tests.
- [Oracle JDK 17 Documentation](https://docs.oracle.com/en/java/javase/17/): Java compiler/runtime.

**Conclusion:** When extending Maven, `MavenProject` describes the **current project/model**, `MavenSession` describes a **Maven invocation/reactor**, and `project.getArtifacts()` represents **resolved dependencies by scope/phase**. Inject context properly, use `Model` getters instead of raw XML parsing, request resolution only when needed, and verify the plugin descriptor/compatibility before adopting in CI. That is the foundation for writing Mojos that work reliably across both single-module and multi-module builds.