# Introducing Apache Ivy as a Dependency Management Extension for Ant

When a Java project begins using external libraries, manually downloading each JAR and copying it into a `lib` directory quickly becomes hard to manage. You have to remember each library's version, hunt down its transitive dependencies, update classpaths, and ensure every developer machine has the same set of files.

**Apache Ivy** is a dependency management tool that integrates directly with Apache Ant. Ivy reads a project's dependency descriptor, locates and downloads required modules from repositories, resolves transitive dependencies, caches artifacts, and supplies them to Ant build tasks.

Ivy adds library management capabilities to Ant. Ant still orchestrates steps such as compiling, testing, packaging, and running the application; Ivy handles identifying, resolving, and fetching the dependencies those steps need.

After this lesson, you will be able to:

- Explain Ivy's role in an Ant project.
- Declare dependencies using an `ivy.xml` file.
- Configure repositories using `ivysettings.xml`.
- Integrate Ivy tasks into `build.xml`.
- Distinguish between `resolve`, `retrieve`, and `cachepath`.
- Pass dependencies onto the classpath of the `<javac>` task.
- Understand transitive dependencies, library versions, and caching.
- Recognize common errors when Ivy cannot locate dependencies.

## 1. Why Does Ant Need a Dependency Management Tool?

Ant is a build automation tool. Ant has tasks to compile Java, copy resources, create JARs, run programs, and perform many other jobs. However, Ant does not provide a complete dependency management model like a dedicated dependency manager.

Suppose an application uses the `commons-lang3` library. If managed manually, you need to:

1. Find the right library version.
2. Download the JAR file from a trusted source.
3. Copy the JAR into the project's `lib` directory.
4. Add the JAR to compile and runtime classpaths.
5. Update the JAR file when upgrading versions.
6. Find and add other libraries required by that library.

When there are many libraries, this workflow creates several issues:

- Different team members may end up using different JAR versions.
- JAR files may be copied incompletely or placed in the wrong location.
- Transitive dependencies are not managed centrally.
- The buildfile accumulates many manual paths and becomes hard to update.
- Recreating the build environment on a new machine takes time.

Ivy addresses dependency management by describing libraries in terms of modules and versions, then automatically locating the needed artifacts from repositories.

## 2. What Is Apache Ivy?

Apache Ivy is a dependency manager designed to work seamlessly with Apache Ant. Ivy uses metadata to describe a module, its configurations, and its dependencies. From this metadata, Ivy can resolve the dependency tree and provide artifacts to the build.

Key capabilities include:

- **Resolve:** find direct and transitive dependencies, determine appropriate versions, and download required metadata.
- **Retrieve:** copy resolved artifacts from the cache into a project directory according to a path pattern.
- **Cache:** store downloaded metadata and artifacts so they can be reused across subsequent builds.
- **Repository resolution:** locate modules across one or more configured repositories.
- **Dependency report:** generate reports to inspect the dependency tree and resolution outcomes.
- **Publish:** publish a module and its metadata to a repository when project workflows share internal libraries.

Ivy does not replace Ant. The two tools complement each other:

```text
build.xml
   |
   +-- Ant orchestrates targets
   |      |
   |      +-- resolve dependencies with Ivy
   |      +-- compile with javac
   |      +-- run tests
   |      +-- package JAR
   |
   +-- ivy.xml describes module dependencies
   |
   +-- ivysettings.xml describes repositories and how to find modules
```

In a small project, you can keep using Ant to compile and package as before, adding Ivy only for fetching libraries.

## 3. Core Concepts of Ivy

### 3.1. Module

In Ivy, a software unit can be described as a module. A module has identifying information, typically including:

- `organisation`: the organization or group owning the module.
- `module`: the module name.
- `revision`: the module version.

For example, a dependency can be identified by the tuple:

```text
organisation: org.apache.commons
module:       commons-lang3
revision:     3.14.0
```

These values allow Ivy to pinpoint the exact library to look up in repositories.

### 3.2. Artifact

An artifact is an actual file provided by a module, usually a JAR, ZIP, or another distribution file. Metadata tells Ivy which artifacts belong to a module and where to fetch them.

Example:

```text
commons-lang3-3.14.0.jar
```

Module and artifact are related but not synonymous. A module is the described and managed unit; an artifact is the file the build downloads and uses.

### 3.3. Direct and Transitive Dependencies

A direct dependency is a library declared as used by the project itself. A transitive dependency is a library required by another dependency.

Example:

```text
Application
   |
   +-- Library A
          |
          +-- Library B
          |
          +-- Library C
```

The application only declares Library A, yet in order to use A, Ivy may need to fetch B and C as well. Resolution traverses transitive dependencies according to module metadata and configurations.

This is a major advantage of a dependency manager: the project does not have to manually list every JAR deep inside the dependency tree.

### 3.4. Repository

A repository is a store of module metadata and artifacts. A repository can be a public registry, an internal organizational repository, or a local storage location on disk.

Ivy works with various resolver types to locate modules in repositories. Resolver configuration determines where to look, search order, and how to map module names into paths or URLs.

## 4. Installing Ivy and Integrating with Ant

For Ant to recognize Ivy tasks such as `ivy:resolve`, `ivy:retrieve`, and `ivy:cachepath`, the Ivy JAR must be on the classpath used by Ant.

A common installation procedure:

1. Download an Apache Ivy distribution compatible with your project environment.
2. Extract the `ivy-<version>.jar` file from the distribution.
3. Place the JAR in Ant's `lib` directory (typically `${ANT_HOME}/lib`) or configure the classpath so Ant loads that JAR.
4. Open a new terminal if environment variables were changed.
5. Verify Ant and the JDK are properly configured.

Check the Ant version:

```bash
ant -version
```

You can also check the JDK:

```bash
java -version
javac -version
```

Once Ivy is on Ant's classpath, declare the Antlib namespace in `build.xml`:

```xml
<project name="hello-ant" default="resolve"
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <target name="resolve">
        <ivy:resolve />
    </target>
</project>
```

The `ivy` namespace allows invoking Ivy tasks with the syntax `ivy:<task-name>`. If Ant reports that the task or namespace cannot be found, verify that the Ivy JAR is loaded by Ant, that the Ivy version is compatible with Ant/JDK, and that the namespace is declared accurately.

## 5. Declaring Dependencies in `ivy.xml`

The `ivy.xml` file is the project's module descriptor. It describes the current module, its configurations, and the dependencies it requires.

Minimal example:

```xml
<ivy-module version="2.0">
    <info organisation="com.example"
          module="hello-ant" />

    <dependencies>
        <dependency org="org.apache.commons"
                    name="commons-lang3"
                    rev="3.14.0" />
    </dependencies>
</ivy-module>
```

In this example:

- `<ivy-module>` is the root element of the Ivy descriptor.
- `<info>` describes the project's own module.
- `organisation` identifies the organization owning the module.
- `module` is the module name.
- `<dependencies>` contains direct dependencies.
- `<dependency>` specifies the organization, module name, and required revision.

The `commons-lang3` dependency has its revision set to `3.14.0`. During resolution, Ivy locates the matching module in configured repositories and handles any dependencies declared by that module.

### 5.1. Location of `ivy.xml`

By simple convention, place `ivy.xml` at the project root alongside `build.xml`:

```text
hello-ant/
├── build.xml
├── ivy.xml
├── ivysettings.xml
├── src/
└── build/
```

The `ivy:resolve` task searches for the descriptor by Ivy convention by default, though specifying `file="ivy.xml"` explicitly is good practice in examples and projects needing clarity:

```xml
<ivy:resolve file="ivy.xml" />
```

### 5.2. Declaring Multiple Dependencies

A project can declare multiple modules:

```xml
<ivy-module version="2.0">
    <info organisation="com.example"
          module="hello-ant" />

    <dependencies>
        <dependency org="org.apache.commons"
                    name="commons-lang3"
                    rev="3.14.0" />
        <dependency org="com.google.guava"
                    name="guava"
                    rev="33.0.0-jre" />
    </dependencies>
</ivy-module>
```

Each dependency has its own identifier. Ivy resolves both modules and their transitive dependencies according to metadata.

### 5.3. Revisions and Version Selection

The `rev` attribute specifies the required revision. Example:

```xml
<dependency org="org.apache.commons"
            name="commons-lang3"
            rev="3.14.0" />
```

For projects needing stable builds, choose a specific tested revision. Dynamic revisions like `latest.integration` or version ranges can cause resolution results to change depending on time or repository state.

If using dynamic revisions, understand that two builds at different times may pick up different versions if a matching newer release appears in the repository. When build reproducibility is needed, pin versions and manage dependency changes deliberately.

## 6. Configurations in Ivy

A configuration describes a group of dependencies serving a particular purpose in a module. A Java project typically needs different libraries for compiling, running the application, and testing.

Example declaration:

```xml
<ivy-module version="2.0">
    <info organisation="com.example"
          module="hello-ant" />

    <configurations>
        <conf name="compile" description="Dependencies needed to compile" />
        <conf name="runtime" extends="compile"
              description="Dependencies needed at runtime" />
        <conf name="test" extends="runtime"
              description="Dependencies needed for tests" />
    </configurations>

    <dependencies>
        <dependency org="org.apache.commons"
                    name="commons-lang3"
                    rev="3.14.0"
                    conf="compile->default" />
    </dependencies>
</ivy-module>
```

Where:

- `compile` is the configuration for dependencies required at compile time.
- `runtime` extends `compile` and can also include dependencies needed only when running.
- `test` extends `runtime` and can add dependencies used for testing.
- `conf` on a dependency maps the current module's configuration to the depended-on module's configuration.

In this example, `compile->default` means the dependency is included in the project's `compile` configuration using the `default` configuration of the referenced module. Actual mapping configurations must match the module metadata in the repository.

### 6.1. Why Separate Compile, Runtime, and Test?

Not every library is required at every stage. For example:

| Configuration | Purpose | Example |
|---|---|---|
| `compile` | Provides classes and types required for compilation. | Utility libraries imported by source code. |
| `runtime` | Provides classes required when running the application. | Drivers or libraries loaded at runtime. |
| `test` | Provides libraries for test code. | Test frameworks and test helper libraries. |

Separating configurations ensures each step's classpath contains only the dependencies it needs. This clarifies the application's true dependencies and reduces the risk of relying on a development-only library that is missing at runtime.

## 7. Configuring Repositories in `ivysettings.xml`

Ivy needs to know where to find modules and artifacts. The `ivysettings.xml` file defines resolvers and the default resolver.

Example using a Maven 2–compatible repository:

```xml
<ivysettings>
    <settings defaultResolver="central" />

    <resolvers>
        <ibiblio name="central" m2compatible="true" />
    </resolvers>
</ivysettings>
```

Where:

- `<settings>` selects the default resolver named `central`.
- `<resolvers>` holds the list of resolvers.
- `<ibiblio>` declares a Maven-style repository resolver.
- `m2compatible="true"` enables Maven 2–compatible path mapping.

When Ivy runs, this resolver is used to look up modules in the configured repository. For enterprise projects, you may need to configure an internal repository instead of or alongside public repositories.

### 7.1. URL-Based Internal Repository

A URL resolver can define patterns for metadata and artifact locations. Conceptual example:

```xml
<ivysettings>
    <settings defaultResolver="company" />

    <resolvers>
        <url name="company">
            <ivy pattern="https://repo.example.com/ivy/[organisation]/[module]/[revision]/ivy.xml" />
            <artifact pattern="https://repo.example.com/artifacts/[organisation]/[module]/[revision]/[artifact]-[revision].[ext]" />
        </url>
    </resolvers>
</ivysettings>
```

The patterns illustrate how organization, module, revision, and artifact name map into paths. Actual URL patterns must match how the internal repository stores metadata and files.

### 7.2. Combining Multiple Resolvers

A chain resolver can try multiple repositories in sequence:

```xml
<ivysettings>
    <settings defaultResolver="main-chain" />

    <resolvers>
        <chain name="main-chain">
            <ibiblio name="central" m2compatible="true" />
            <url name="company">
                <ivy pattern="https://repo.example.com/ivy/[organisation]/[module]/[revision]/ivy.xml" />
                <artifact pattern="https://repo.example.com/artifacts/[organisation]/[module]/[revision]/[artifact]-[revision].[ext]" />
            </url>
        </chain>
    </resolvers>
</ivysettings>
```

In this configuration, Ivy tries resolvers in the order listed inside the chain. Order repositories according to organizational policy, especially if internal libraries share identifiers with modules in a public repository.

### 7.3. Never Put Credentials in Public Buildfiles

Internal repositories may require accounts or tokens. Do not write passwords directly into `build.xml`, `ivy.xml`, or publicly committed files. Use secure build-environment mechanisms, protected configuration files, or secret stores provided by your CI system.

## 8. Integrating Ivy Tasks into `build.xml`

Once Ant loads Ivy and the descriptor/settings files are ready, you can invoke Ivy tasks inside targets.

Example:

```xml
<project name="hello-ant" default="compile"
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <property name="src.dir" location="src" />
    <property name="build.dir" location="build" />
    <property name="classes.dir" location="${build.dir}/classes" />

    <target name="resolve-dependencies">
        <ivy:settings file="ivysettings.xml" />
        <ivy:resolve file="ivy.xml" />
    </target>

    <target name="compile" depends="resolve-dependencies">
        <mkdir dir="${classes.dir}" />
        <ivy:cachepath pathid="compile.classpath" conf="compile" />

        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="compile.classpath" />
        </javac>
    </target>
</project>
```

Execution flow:

1. The `resolve-dependencies` target loads repository configuration from `ivysettings.xml`.
2. `ivy:resolve` reads `ivy.xml` and resolves dependencies.
3. The `compile` target runs only after resolution finishes.
4. `ivy:cachepath` creates an Ant path named `compile.classpath` from resolved artifacts for the `compile` configuration.
5. The `javac` task references that path to locate library classes during compilation.

`pathid` is the identifier of the path in Ant; `refid` on `<classpath>` points to that path. Ivy does not replace `javac`: Ivy supplies the classpath, while `javac` performs compilation.

## 9. Distinguishing `resolve`, `retrieve`, and `cachepath`

These three tasks frequently appear together, yet they serve different purposes.

### 9.1. `ivy:resolve`

`resolve` reads the descriptor, locates direct and transitive dependencies, selects appropriate revisions, fetches required metadata, and stores resolution results in Ivy's cache.

```xml
<ivy:settings file="ivysettings.xml" />
<ivy:resolve file="ivy.xml" />
```

Resolving does not mean every JAR has been copied into the project's `lib` directory. Resolution results and artifacts are managed inside Ivy's cache.

### 9.2. `ivy:retrieve`

`retrieve` copies resolved artifacts from the cache into a project directory according to a `pattern`:

```xml
<target name="retrieve-dependencies" depends="resolve-dependencies">
    <ivy:retrieve pattern="lib/[artifact]-[revision].[ext]"
                  conf="compile" />
</target>
```

For example, an artifact might be placed at:

```text
lib/
└── commons-lang3-3.14.0.jar
```

`pattern` uses tokens such as `[artifact]`, `[revision]`, and `[ext]` to construct destination paths. You can add `[organisation]`, `[module]`, or `[conf]` to avoid filename collisions across multiple modules or configurations.

More detailed pattern example:

```xml
<ivy:retrieve pattern="lib/[organisation]/[module]/[revision]/[artifact].[ext]" />
```

Retrieve is useful when the project or external tools need JARs physically present in a project directory. However, it copies files from the cache into the retrieve directory; if you only need a classpath for Ant tasks, this step may be unnecessary.

### 9.3. `ivy:cachepath`

`cachepath` creates an Ant path referencing artifacts directly inside the cache:

```xml
<ivy:cachepath pathid="compile.classpath" conf="compile" />
```

Then use the path in a task:

```xml
<javac srcdir="src" destdir="build/classes">
    <classpath refid="compile.classpath" />
</javac>
```

Cachepath is convenient when Ant tasks need a classpath and you do not want to copy dependencies into the project's `lib` directory.

### 9.4. Comparison Table

| Task | Purpose | Primary Output |
|---|---|---|
| `ivy:resolve` | Resolve dependency tree and determine artifacts/revisions. | Resolution results and data in Ivy cache. |
| `ivy:retrieve` | Copy resolved artifacts into a project directory. | JARs or artifacts in the retrieve directory. |
| `ivy:cachepath` | Create an Ant path referencing artifacts in the cache. | A path attachable to a task's classpath. |

You do not have to run both retrieve and cachepath. Choose based on how the project needs to supply dependencies to downstream tasks.

## 10. Using Dependencies When Running the Application

The compile classpath and runtime classpath can differ. If the application needs a library at runtime, that dependency must be included on the runtime classpath or packaged according to an appropriate distribution strategy.

Example creating a runtime path:

```xml
<target name="run" depends="resolve-dependencies">
    <ivy:cachepath pathid="runtime.classpath" conf="runtime" />

    <java classname="com.example.Main" fork="true">
        <classpath>
            <pathelement location="${classes.dir}" />
            <path refid="runtime.classpath" />
        </classpath>
    </java>
</target>
```

Here:

- `runtime.classpath` holds dependencies belonging to the `runtime` configuration.
- `classes.dir` holds compiled application classes.
- The `<java>` task launches `com.example.Main` with both application classes and runtime libraries on the classpath.

If a dependency is only placed on `javac`'s classpath and missing at runtime, the program may compile successfully yet fail at runtime with missing-class or missing-method errors.

## 11. Transitive Dependencies and Version Conflicts

When a module depends on another module, the referenced module may declare additional dependencies. Ivy continues resolving those modules to build the dependency tree.

Example:

```text
hello-ant
   |
   +-- library-a 1.0
          |
          +-- common-utils 2.0

   +-- library-b 2.0
          |
          +-- common-utils 3.0
```

Two branches request two different revisions of `common-utils`. This is a version conflict. Ivy has conflict managers and conflict resolution rules to determine which revision to use according to configuration.

When encountering conflicts, do not see a successful resolve and assume everything is fine. Inspect the dependency report to see which revision was selected and check whether that library is compatible with the dependent modules.

### 11.1. Viewing the Dependency Report

Ivy provides a task to generate a dependency report:

```xml
<target name="dependency-report" depends="resolve-dependencies">
    <ivy:report todir="build/ivy-report" />
</target>
```

The report lets you inspect which modules were resolved, transitive dependencies, and involved revisions. When a project has many libraries, the report is a valuable tool for investigating why a JAR appears or why a particular revision was chosen.

### 11.2. Pinning Versions and Controlling Changes

For reproducible builds, you should:

- Declare specific revisions for important dependencies.
- Review the report when upgrading or adding dependencies.
- Test the application after changing revisions.
- Avoid dynamic revisions in release builds unless resolution results are controlled.
- Keep resolver settings consistent between developer machines and CI.

Ivy manages the resolution process; version selection quality and compatibility still need to be validated by the project.

## 12. Ivy's Cache

Ivy stores metadata and downloaded artifacts in a cache. When a dependency is already cached and satisfies resolution policy, Ivy can reuse the data instead of re-downloading from the repository.

Benefits:

- Reduces build times when dependencies have not changed.
- Reduces network bandwidth usage.
- Supports builds under unstable network conditions if required artifacts are already cached.

The cache usually resides in the user's home directory or a configured location. You can find the cache path in logs or Ivy configuration. Do not assume the cache resides inside the project directory.

### 12.1. Cache Is Not a Project Output Directory

Distinguish three locations:

| Location | Role |
|---|---|
| Repository | Authoritative source hosting modules and artifacts. |
| Ivy cache | Metadata and artifacts fetched and managed by Ivy. |
| Retrieve directory | Artifacts copied into the project directory according to a pattern. |

If using `cachepath`, the classpath references artifacts in the cache. If using `retrieve`, JARs are copied into the project directory. Deleting the retrieve directory does not necessarily clear the Ivy cache; deleting the cache may cause the next resolve to re-download artifacts.

### 12.2. When Should the Cache Be Refreshed?

If a repository has updated metadata or a dependency uses a dynamic revision, Ivy has mechanisms to check and refresh the cache. Refreshing too often can slow down builds and increase load on repositories.

When suspecting the cache no longer reflects the repository, check resolve logs, cache policies, and resolver configuration. Only clear the cache when you have confirmed it is the root cause or when an intentional refresh is required; do not clear the cache as a default step on every build.

## 13. Publishing Modules with Ivy

Beyond fetching dependencies, Ivy can publish a project's module to a repository. This workflow typically involves:

1. Preparing the artifact to release, such as a JAR.
2. Preparing an Ivy descriptor describing the module and its dependencies.
3. Configuring a resolver with write permissions to the target repository.
4. Calling the `ivy:publish` task with an appropriate revision and resolver.

Illustrative task structure example:

```xml
<target name="publish-module" depends="jar">
    <ivy:publish resolver="company-release"
                 pubrevision="1.0.0"
                 status="release">
        <artifacts pattern="${dist.dir}/[artifact].[ext]" />
    </ivy:publish>
</target>
```

This is an illustrative skeleton; the `company-release` resolver must be declared in `ivysettings.xml`, the artifact pattern must match actual files, and the descriptor must have appropriate metadata. Publishing writes to a shared repository, so restrict it to controlled release pipelines.

## 14. Complete Ant Project Example Using Ivy

A sample project has the following structure:

```text
hello-ant/
├── build.xml
├── ivy.xml
├── ivysettings.xml
└── src/
    └── com/
        └── example/
            └── Main.java
```

### 14.1. `ivy.xml` File

```xml
<ivy-module version="2.0">
    <info organisation="com.example"
          module="hello-ant" />

    <configurations>
        <conf name="compile" description="Compile dependencies" />
        <conf name="runtime" extends="compile"
              description="Runtime dependencies" />
    </configurations>

    <dependencies>
        <dependency org="org.apache.commons"
                    name="commons-lang3"
                    rev="3.14.0"
                    conf="compile->default" />
    </dependencies>
</ivy-module>
```

### 14.2. `ivysettings.xml` File

```xml
<ivysettings>
    <settings defaultResolver="central" />
    <resolvers>
        <ibiblio name="central" m2compatible="true" />
    </resolvers>
</ivysettings>
```

### 14.3. `build.xml` File

```xml
<project name="hello-ant" default="jar"
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <property name="src.dir" location="src" />
    <property name="build.dir" location="build" />
    <property name="classes.dir" location="${build.dir}/classes" />
    <property name="dist.dir" location="${build.dir}/dist" />

    <target name="resolve-dependencies">
        <ivy:settings file="ivysettings.xml" />
        <ivy:resolve file="ivy.xml" />
    </target>

    <target name="init">
        <mkdir dir="${classes.dir}" />
        <mkdir dir="${dist.dir}" />
    </target>

    <target name="compile" depends="resolve-dependencies,init">
        <ivy:cachepath pathid="compile.classpath" conf="compile" />

        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath refid="compile.classpath" />
        </javac>
    </target>

    <target name="jar" depends="compile">
        <jar destfile="${dist.dir}/hello-ant.jar"
             basedir="${classes.dir}" />
    </target>

    <target name="report" depends="resolve-dependencies">
        <ivy:report todir="${build.dir}/ivy-report" />
    </target>

    <target name="clean">
        <delete dir="${build.dir}" />
    </target>
</project>
```

### 14.4. `Main.java` Source Code

```java
package com.example;

import org.apache.commons.lang3.StringUtils;

public class Main {
    public static void main(String[] args) {
        String message = "  Hello from Ant and Ivy  ";
        System.out.println(StringUtils.trim(message));
    }
}
```

The source code uses `StringUtils` from Commons Lang. Ivy resolves the dependency and builds the classpath; Ant passes that classpath to `javac`.

### 14.5. Running the Build

Check tools:

```bash
ant -version
java -version
javac -version
```

Compile and package:

```bash
ant jar
```

Generate dependency report:

```bash
ant report
```

Fetching JARs into a project directory instead of using only cachepath can be done with a separate target:

```xml
<target name="retrieve-dependencies" depends="resolve-dependencies">
    <ivy:retrieve pattern="lib/[artifact]-[revision].[ext]"
                  conf="compile" />
</target>
```

After retrieving, you can create an Ant path from the JARs in `lib` if another build step or tool needs to read that directory directly.

## 15. Common Errors When Using Ivy

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Ant reports task `ivy:resolve` not found | Ivy JAR is not on Ant's classpath or namespace is misdeclared. | Place Ivy JAR in Ant lib/classpath and check `xmlns:ivy`. |
| Module or revision not found | Wrong `organisation`, `module`, `rev`, or repository lacks that module. | Verify dependency coordinates and repository metadata. |
| Repository unreachable | Network outage, proxy, DNS, TLS certificate, or permissions issue. | Check connectivity and network settings of the Ant runtime environment. |
| Resolve succeeds yet `javac` cannot find classes | Classpath not attached to `javac` task or wrong configuration selected. | Create `ivy:cachepath` with the right configuration and reference via `refid`. |
| Build succeeds yet application fails at runtime | Runtime dependency missing from runtime classpath. | Resolve `runtime` configuration and add path to `<java>` task or packaging step. |
| Missing transitive dependency | Module metadata lacks info or dependency was excluded/misconfigured. | Check Ivy report and inspect the relevant module's descriptor. |
| Resolved version is unexpected | Multiple revisions present or conflict manager/mapping rules applied. | Check report, pin revisions, and review resolve configuration. |
| Libraries re-downloaded continuously | Cache not persisted, cleared, or metadata change check policy too aggressive. | Check cache location and Ivy cache policies. |
| Retrieve does not create JARs at expected location | Retrieve pattern or configuration mismatch. | Check `pattern`, `conf`, and resolution output. |
| Build differs between developer machine and CI | Different resolvers, cache, settings, or dynamic revisions. | Use consistent settings, pinned revisions, and consistent repositories. |

### 15.1. Reading Logs to Find the Cause

When resolution fails, look in the logs for:

- Which module and revision Ivy is looking up.
- Which resolvers were tried and their corresponding URLs/paths.
- Whether the error is repository access failure or missing metadata/artifact.
- Which dependency requested a conflicting revision.

Do not rush to edit classpaths if the failure occurred during the resolve step. Conversely, if resolution succeeded and the compiler reports missing packages, check the generated path and the configuration used by `javac`.

## 16. When Should You Use Ivy?

Ivy is suitable when a project already uses Ant and needs systematic library management without manually handling each JAR. Ivy is especially useful when:

- The project has many direct and transitive dependencies.
- Libraries need to be fetched from public or internal repositories.
- Compile, runtime, and test dependencies need to be separated.
- Multiple developer machines or CI runners need the exact same dependency set.
- You want dependency reports and control over the resolution process.
- You want to publish internal modules to a shared repository.

For a project with only one or two stable JARs, manual management may still suffice. As dependencies grow, Ivy reduces manual downloading, storing, updating, and classpath wiring.

Ivy is built to integrate with Ant. If a new project is choosing a build system from scratch, also consider the team's needs and other modern build tools. The goal of this lesson is to understand how Ivy adds dependency management to an existing Ant workflow.

## 17. Hands-On Exercise

Create a project:

```text
ivy-lab/
├── build.xml
├── ivy.xml
├── ivysettings.xml
└── src/
    └── com/
        └── example/
            └── Main.java
```

Perform the following steps:

1. Install Ivy and ensure Ant can load the Ivy JAR.
2. Create `ivy.xml` with module `com.example:ivy-lab`.
3. Declare a dependency with a specific revision.
4. Create `ivysettings.xml` with an appropriate resolver.
5. Create a `resolve-dependencies` target to invoke `ivy:settings` and `ivy:resolve`.
6. Create an `ivy:cachepath` for the `compile` configuration.
7. Attach that path to the classpath of the `javac` task.
8. Create a `jar` target to package compiled classes.
9. Create a `report` target to generate a dependency report.
10. Add a `retrieve-dependencies` target and observe JARs copied into the `lib` directory.

After running successfully, try changing the dependency revision, re-resolving, and observing how the report changes. Next, try separating `runtime` and `test` configurations so each target receives only the dependencies it needs.

### Self-Check Questions

1. What capabilities does Apache Ivy add to Apache Ant?
2. How does `ivy.xml` differ from `ivysettings.xml`?
3. What information typically forms a module identifier?
4. What is a transitive dependency?
5. Does `ivy:resolve` automatically copy all JARs into the project's `lib` directory?
6. What is the difference between `ivy:retrieve` and `ivy:cachepath`?
7. Why must the path created by Ivy be attached to `javac`'s classpath?
8. How do `compile`, `runtime`, and `test` configurations help?
9. Why is a specific revision usually preferable to a dynamic revision for release builds?
10. When resolution succeeds yet the program is missing classes at runtime, which configuration should be checked?

### Suggested Answers

- Ivy manages dependencies, resolves modules and transitive dependencies, fetches artifacts from repositories, and supplies classpaths to Ant.
- `ivy.xml` describes the module and its dependencies; `ivysettings.xml` configures resolvers, repositories, and module lookup policies.
- `organisation`, `module`, and `revision`.
- A dependency required by another dependency.
- No. Resolve generates resolution results and manages artifacts in the cache; retrieve copies artifacts into a project directory.
- Retrieve creates copies of artifacts according to a pattern; cachepath builds an Ant path referencing artifacts directly in the cache.
- Because `javac` needs to know the locations of JARs containing classes imported by source code.
- They separate libraries needed for compilation, running the application, and testing.
- Specific revisions ensure builds receive the exact same version, making them reproducible and testable.
- Check the `runtime` classpath and how the task running the application receives its dependencies.

## Conclusion

Apache Ivy adds dependency management to Apache Ant. A project declares its module and dependencies in `ivy.xml`, configures where to find libraries in `ivysettings.xml`, and invokes Ivy tasks from `build.xml`. `resolve` resolves dependencies, `retrieve` copies artifacts into a project directory, and `cachepath` creates an Ant path referencing artifacts in the cache. By combining appropriate configurations with `javac` and runtime classpaths, Ivy helps build workflows manage libraries more consistently, reproducibly, and maintainably.