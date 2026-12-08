# Managing Build Order and Dependent Artifacts Across Projects in Apache Ant

When a Java system is divided into multiple projects or modules, each project usually has its own buildfile and produces an intermediate artifact such as a JAR, WAR, shared library, or resource directory. A downstream project can compile or package properly only when the artifacts it depends on have already been built and can be located at an agreed path.

Apache Ant allows organizing a multi-project workflow by orchestrating child builds. The root buildfile determines module ordering, invokes each module's buildfile, passes required configuration, and assembles artifacts into the final deliverable. Two common mechanisms are the `ant` task to invoke a specific buildfile and the `subant` task to invoke the same target across multiple buildfiles.

A key point to grasp is that dependencies between targets in a buildfile and dependencies between projects are two different scopes. The `depends` attribute only describes target ordering within the same Ant project. To invoke targets belonging to another buildfile, use an orchestration mechanism such as `ant` or `subant`, then express module order in the root buildfile.

## 1. Model of a System Composed of Multiple Projects

Suppose the Inventory application is divided into three modules:

- common: provides shared classes and utilities.
- service: uses common to handle business logic.
- web: uses service and common to provide a UI or API.

The directory structure might look like:

~~~text
inventory-suite/
├── build.xml
├── build/
│   └── artifacts/
├── dist/
└── modules/
    ├── common/
    │   ├── build.xml
    │   └── src/main/java/
    ├── service/
    │   ├── build.xml
    │   └── src/main/java/
    └── web/
        ├── build.xml
        └── src/main/java/
~~~

Each module is responsible for building its own artifact. The root buildfile orchestrates the order:

~~~text
common.jar
    |
    v
service.jar
    |
    v
web.jar
    |
    v
inventory-suite distribution
~~~

The `common` module does not depend on the other two modules, so it can build first. The `service` module needs `common.jar` to compile. The `web` module needs both `common.jar` and `service.jar`. The final distribution package is created only after all required artifacts are ready.

This organization forms a directed dependency graph. One module is a prerequisite of another when its artifact is consumed by the downstream module.

## 2. Distinguishing Same-Project depends from Inter-Project Dependencies

In a buildfile, a target's `depends` attribute declares other targets in the same project that must run first:

~~~xml
<target name="compile" depends="prepare">
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false" />
</target>
~~~

This relationship does not automatically invoke another module's buildfile. For example, if `service` needs `common.jar` produced by `modules/common/build.xml`, declaring:

~~~xml
<target name="compile-service" depends="build-common" />
~~~

only makes sense if a `build-common` target is defined in the same orchestrating buildfile. Ant does not automatically recognize target names or module names inside another buildfile.

The root buildfile can create intermediate targets to invoke child builds:

~~~xml
<target name="build-common">
    <ant antfile="build.xml"
         dir="modules/common"
         target="jar" />
</target>

<target name="build-service" depends="build-common">
    <ant antfile="build.xml"
         dir="modules/service"
         target="jar" />
</target>
~~~

Here, `depends` connects orchestration targets in the root buildfile. The `ant` task inside each target invokes the module's own buildfile.

To summarize:

- `depends` controls target ordering within one Ant project.
- `ant` invokes another buildfile as a child build.
- `subant` invokes the same target or build configuration across multiple buildfiles.
- Artifacts such as JARs are the physical products consumed as inputs by downstream modules.

Do not confuse inter-module relationships with `depends` relationships inside a single buildfile. Explicitly specify both the child-build invocation order and the artifact paths required by consuming modules.

## 3. Invoking Another Buildfile with the ant Task

The `ant` task executes another buildfile in a child Ant project. Important attributes:

| Attribute | Role |
|---|---|
| antfile | Buildfile to run; defaults to build.xml |
| dir | Directory used as basedir for the child project |
| target | Target to invoke in the child buildfile |
| inheritAll | Whether to pass regular properties from the parent project |
| inheritRefs | Whether to inherit references of the parent project |
| output | File receiving the child build's output |
| outputproperty | Property receiving the child build's output |
| useNativeBasedir | Controls using the original basedir declared in the child buildfile instead of the directory passed via dir |

Example invoking the `jar` target in the `common` module:

~~~xml
<target name="build-common">
    <ant antfile="build.xml"
         dir="modules/common"
         target="jar"
         inheritAll="false" />
</target>
~~~

The `ant` task invokes `build.xml` in `modules/common` and requests the `jar` target. Child builds run synchronously: the `ant` task completes only after the child build finishes. Therefore, subsequent targets in the parent buildfile can rely on the child build having finished.

If `target` is omitted, Ant uses the default target declared in the child project. For multi-module builds, specify the target explicitly so readers know which artifact the parent buildfile is asking the module to produce.

### 3.1. Invoking Multiple Targets in a Child Build

Multiple targets of a child build can be invoked using nested `target` elements:

~~~xml
<ant antfile="build.xml"
     dir="modules/common"
     inheritAll="false">
    <target name="clean" />
    <target name="jar" />
</ant>
~~~

Requested targets execute along with their dependencies. If `jar` already depends on `compile`, Ant processes prerequisites according to the graph in the `common` project.

In a standard workflow, the `jar` target should declare its necessary internal dependencies itself. The parent buildfile only needs to invoke the module's public target rather than repeating `prepare`, `compile`, and `package` steps externally.

### 3.2. Handling basedir

The `dir` attribute determines the child build's working directory. This matters because relative paths in the child buildfile are resolved against the child project's `basedir`.

For example, in `modules/service/build.xml`:

~~~xml
<property name="src.dir" location="src/main/java" />
<property name="classes.dir" location="build/classes" />
~~~

These two paths are resolved from `modules/service` when the buildfile is invoked with `dir="modules/service"`.

If `dir` is omitted, the `ant` task uses the parent project's `basedir` as the base directory for the child build. When modules have separate directory trees, set `dir` explicitly so source, output, and dependency paths are predictable.

## 4. Passing Properties from the Root Buildfile to Modules

Each module typically needs to receive certain shared settings:

- Release version.
- Artifact staging directory.
- Build profile or environment.
- JAR paths of dependency modules.
- Compiler flags or encoding.

These properties can be passed via nested `property` elements of the `ant` task:

~~~xml
<property name="app.version" value="1.4.0" />
<property name="artifact.dir" location="build/artifacts" />

<target name="build-common">
    <ant antfile="build.xml"
         dir="modules/common"
         target="jar"
         inheritAll="false">
        <property name="app.version" value="${app.version}" />
        <property name="artifact.dir" value="${artifact.dir}" />
    </ant>
</target>
~~~

The child build receives the two explicitly passed values. Inside the child buildfile, defaults can be declared:

~~~xml
<property name="app.version" value="0.0.0-dev" />
<property name="artifact.dir" location="dist" />
~~~

Properties passed into the child build are already set before default values in the child buildfile are processed. Because regular Ant properties are immutable, subsequent default declarations do not replace the received values.

### 4.1. Understanding inheritAll

By default, the `ant` task inherits properties from the parent project. When `inheritAll="true"`, the parent's properties are carried over to the child build. This is convenient for small builds, but can accidentally pass unrelated settings, making the module depend on the root buildfile's environment.

When `inheritAll="false"` is set, the child build receives only explicitly passed properties such as user properties or nested properties. This is usually a better practice for modules with a clear build interface: the module receives only the values the parent buildfile deliberately supplies.

Example:

~~~xml
<ant antfile="build.xml"
     dir="modules/service"
     target="jar"
     inheritAll="false">
    <property name="app.version" value="${app.version}" />
    <property name="artifact.dir" value="${artifact.dir}" />
    <property name="common.jar" value="${common.jar}" />
</ant>
~~~

This ensures `service` receives the exact version, artifact directory, and dependency it needs without depending on all internal properties of the parent project.

### 4.2. Avoiding Property Name Collisions

If the parent project and child project use the same property name for different meanings, property inheritance can produce confusing behavior. Use prefixed names or clear conventions, for example:

- suite.version: shared version of the entire product.
- suite.artifact.dir: location storing shared artifacts.
- service.common.jar: path to `service`'s `common` dependency.
- web.service.jar: path to `web`'s `service` dependency.

Ant properties are immutable after their first assignment. Thus, a property passed from the parent can render a default value in the child build ineffective. Decide which properties are input configuration and which are module-specific defaults.

## 5. Passing Dependent Artifacts Between Modules

Build ordering is only useful when the consuming module knows the exact artifact location. An output contract must be agreed upon between the producing module and the consuming module.

Example naming convention:

~~~text
build/artifacts/
├── common-1.4.0.jar
├── service-1.4.0.jar
└── web-1.4.0.jar
~~~

The `common` module creates `common-1.4.0.jar`. The `service` module takes that path as its compile classpath. The `web` module takes both `common-1.4.0.jar` and `service-1.4.0.jar`.

In the root buildfile, define the paths:

~~~xml
<property name="suite.version" value="1.4.0" />
<property name="suite.artifact.dir" location="build/artifacts" />

<property name="common.jar"
          location="${suite.artifact.dir}/common-${suite.version}.jar" />
<property name="service.jar"
          location="${suite.artifact.dir}/service-${suite.version}.jar" />
<property name="web.jar"
          location="${suite.artifact.dir}/web-${suite.version}.jar" />
~~~

After `common` is built, the `common.jar` path is passed to `service`. After `service` is built, `service.jar` is passed to `web`.

Do not let downstream modules guess artifact locations by concatenating inconsistent relative paths. Pick an output and filename convention, then use properties to pass full paths.

### 5.1. Using an Artifact as Classpath

The `service` buildfile can accept `common.jar` and pass it to `javac`:

~~~xml
<property name="common.jar" location="../common/dist/common.jar" />

<target name="compile">
    <mkdir dir="build/classes" />

    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"
           encoding="UTF-8">
        <classpath>
            <pathelement location="${common.jar}" />
        </classpath>
    </javac>
</target>
~~~

When the parent buildfile passes the `common.jar` property, the default value in `service` does not replace it. When running `service` standalone, the module can still use the default path if the `common` artifact exists at that location.

This approach allows modules to be built standalone in a development environment while still being orchestrated by the aggregate buildfile.

### 5.2. Checking Artifacts Before Use

If a dependency module failed to produce the expected file, `javac` may report classpath or missing-type errors. You can check the artifact before invoking the child build:

~~~xml
<target name="check-common">
    <available file="${common.jar}"
               type="file"
               property="common.jar.available" />
    <fail unless="common.jar.available"
          message="Required common artifact is missing: ${common.jar}" />
</target>
~~~

In a standard workflow, the `service` target depends on `build-common`, so the file must have been created beforehand. Explicit checks remain useful when artifacts might be deleted, misnamed, or supplied from an external source.

Do not check existence alone if you need to guarantee the artifact is the right version. For stricter requirements, store checksums, version metadata, or verify manifest contents before use.

## 6. Creating the Build Graph in the Root Buildfile

The root buildfile is the right place to describe module order. Example:

~~~xml
<project name="inventory-suite"
         default="release"
         basedir=".">

    <property name="suite.version" value="1.4.0" />
    <property name="suite.artifact.dir" location="build/artifacts" />

    <property name="common.jar"
              location="${suite.artifact.dir}/common-${suite.version}.jar" />
    <property name="service.jar"
              location="${suite.artifact.dir}/service-${suite.version}.jar" />

    <target name="prepare">
        <mkdir dir="${suite.artifact.dir}" />
    </target>

    <target name="build-common" depends="prepare">
        <ant antfile="build.xml"
             dir="modules/common"
             target="jar"
             inheritAll="false">
            <property name="app.version" value="${suite.version}" />
            <property name="artifact.dir" value="${suite.artifact.dir}" />
        </ant>
    </target>

    <target name="build-service" depends="build-common">
        <ant antfile="build.xml"
             dir="modules/service"
             target="jar"
             inheritAll="false">
            <property name="app.version" value="${suite.version}" />
            <property name="artifact.dir" value="${suite.artifact.dir}" />
            <property name="common.jar" value="${common.jar}" />
        </ant>
    </target>

    <target name="build-web" depends="build-service">
        <ant antfile="build.xml"
             dir="modules/web"
             target="jar"
             inheritAll="false">
            <property name="app.version" value="${suite.version}" />
            <property name="artifact.dir" value="${suite.artifact.dir}" />
            <property name="common.jar" value="${common.jar}" />
            <property name="service.jar" value="${service.jar}" />
        </ant>
    </target>

    <target name="release" depends="build-web">
        <zip destfile="dist/inventory-suite-${suite.version}.zip">
            <fileset dir="${suite.artifact.dir}">
                <include name="*.jar" />
            </fileset>
        </zip>
    </target>
</project>
~~~

The root buildfile clearly expresses the order:

1. `prepare` creates the artifact directory.
2. `build-common` invokes the `common` buildfile and produces `common.jar`.
3. `build-service` runs only after `build-common` and receives the `common.jar` path.
4. `build-web` runs only after `build-service` and receives both `common.jar` and `service.jar`.
5. `release` builds the distribution package after all modules have completed.

The `ant` task is synchronous, so once `build-common` completes, Ant moves on to `build-service`. `depends` relationships in the root buildfile make this order explicit and observable in logs.

In module buildfiles, the `jar` target should depend on `compile` or the corresponding preparation target itself. That way, each module retains responsibility for its internal workflow.

## 7. Example Buildfile of a JAR-Producing Module

The `modules/common/build.xml` buildfile can be straightforward:

~~~xml
<project name="common" default="jar" basedir=".">
    <property name="app.version" value="dev" />
    <property name="artifact.dir" location="dist" />
    <property name="src.dir" location="src/main/java" />
    <property name="classes.dir" location="build/classes" />

    <target name="clean">
        <delete dir="build" />
    </target>

    <target name="compile">
        <mkdir dir="${classes.dir}" />
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8" />
    </target>

    <target name="jar" depends="compile">
        <mkdir dir="${artifact.dir}" />
        <jar destfile="${artifact.dir}/common-${app.version}.jar"
             basedir="${classes.dir}" />
    </target>
</project>
~~~

When invoked standalone from `modules/common`:

~~~bash
ant jar
~~~

The module uses default values `app.version=dev` and `artifact.dir=dist`.

When invoked from the root buildfile, nested properties `app.version` and `artifact.dir` are passed in, so the module builds the JAR with the proper version and into the shared artifact directory.

This is a simple contract: the child build receives input properties and produces an artifact with a defined name. The parent buildfile does not need to know how many source files the module compiles or how many internal targets it has.

## 8. Example Buildfile of a JAR-Consuming Module

The `service` module needs `common.jar`:

~~~xml
<project name="service" default="jar" basedir=".">
    <property name="app.version" value="dev" />
    <property name="artifact.dir" location="dist" />
    <property name="common.jar" location="../common/dist/common-dev.jar" />
    <property name="src.dir" location="src/main/java" />
    <property name="classes.dir" location="build/classes" />

    <target name="clean">
        <delete dir="build" />
    </target>

    <target name="compile">
        <mkdir dir="${classes.dir}" />

        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath>
                <pathelement location="${common.jar}" />
            </classpath>
        </javac>
    </target>

    <target name="jar" depends="compile">
        <mkdir dir="${artifact.dir}" />
        <jar destfile="${artifact.dir}/service-${app.version}.jar"
             basedir="${classes.dir}" />
    </target>
</project>
~~~

The `service` module does not build `common` inside its own buildfile. It consumes the supplied `common.jar`. The root buildfile is responsible for ensuring `common` is built first and passing the right path.

Separating responsibilities like this prevents modules from calling each other in hard-to-follow directions. The root buildfile orchestrates; module buildfiles perform internal work and publish artifacts.

## 9. Invoking the Same Target Across Multiple Projects with subant

When multiple independent modules share the same target, such as `clean` or `test`, you can use the `subant` task to invoke that target across multiple buildfiles.

Example running the `test` target in every module having `build.xml` directly under the `modules` directory:

~~~xml
<target name="test-all">
    <subant target="test"
            inheritAll="false"
            failonerror="true">
        <fileset dir="modules">
            <include name="*/build.xml" />
        </fileset>
    </subant>
</target>
~~~

The `subant` task finds buildfiles matching the FileSet and invokes the `test` target in each build. This reduces repeating an `ant` task for every module.

`subant` can be used for common operations such as:

- `clean` across multiple modules.
- `test` across independent modules.
- Validating buildfiles or checking documentation.
- Running a standardized target across a selected set of projects.

### 9.1. Do Not Use FileSet Scan Order as a Dependency Graph

When a module depends on another module's artifact, do not rely on the order in which FileSet finds files to guarantee a correct build. File traversal order may not reflect business dependencies and can vary by environment or directory layout.

For modules with producer-consumer relationships, declare explicit orchestration targets using `depends` and invoke `ant` in the proper order. Use `subant` for independent modules or operations sharing the same target without strict ordering requirements.

If you want to orchestrate a list of buildfiles in a deterministic order, create an explicit list or intermediate targets rather than using a broad wildcard and hoping the scan matches dependency order.

### 9.2. Configuring subant's buildpath

Subant supports specifying buildfiles via `buildpath` and resource collections such as `FileSet` or `FileList`. For a fixed module list, `FileList` can make each buildfile explicit:

~~~xml
<subant target="clean"
        inheritAll="false"
        failonerror="true">
    <filelist dir="."
              files="modules/common/build.xml,modules/service/build.xml,modules/web/build.xml" />
</subant>
~~~

`FileList` explicitly enumerates the buildfiles to run. Still, for inter-module dependencies, separate orchestration targets remain preferable to express prerequisites and pass required artifact paths.

## 10. Distinguishing ant, subant, and antcall

These three tasks serve different purposes:

| Task | Scope | Suitable use case |
|---|---|---|
| ant | Invoke a specific child buildfile/project | Invoke the `jar` target of module `common` or `service` |
| subant | Invoke buildfiles across a set of projects | Run `clean`/`test` across multiple modules |
| antcall | Invoke another target within the current buildfile | Reuse a target within the same project |

Example of `antcall`:

~~~xml
<target name="prepare-release">
    <antcall target="compile" />
    <antcall target="test" />
</target>
~~~

`antcall` is not a mechanism to invoke another module's buildfile. If you need to run a target in `modules/common/build.xml`, use `ant` or `subant`.

Do not overuse `antcall` to create complex dependency graphs within the same project. The `depends` attribute is usually clearer whenever one target always needs another target to run first.

## 11. Passing References and Classpaths Across Builds

The `ant` task has an `inheritRefs` attribute to inherit references from the parent project. By default `inheritRefs` is `false`. It can be enabled when you genuinely need to reuse references, but understand the risks:

- References may hold objects tied to the parent project.
- Not all datatypes or references can be used safely in a child project.
- Duplicate reference names can cause collisions.
- A Path containing relative paths may resolve differently when the child's `basedir` changes.

Usually, passing properties containing explicit artifact paths is easier to control than passing an entire classpath reference.

For example, instead of trying to inherit a `compile.classpath` reference from the parent, pass dependencies as properties:

~~~xml
<ant antfile="build.xml"
     dir="modules/service"
     target="jar"
     inheritAll="false"
     inheritRefs="false">
    <property name="common.jar" value="${common.jar}" />
</ant>
~~~

The child build constructs its own classpath using `Path` based on the `common.jar` property. This keeps the module independent of the parent project's internal objects.

If a reference is genuinely needed, the `ant` task can use nested `reference` to map a `refid` from the parent project to a name in the child project. Use this only when the reference is designed to be shared and its paths are valid in both projects. For multi-module builds, artifact path properties usually provide a more stable and readable interface.

## 12. Handling Failures When Building Dependent Modules

A failing child build should normally halt the root buildfile. If `common` fails to create its JAR, `service` should not continue compiling against a stale or missing artifact.

With the `ant` task, errors from the child build propagate to the parent build and fail the calling target. With `subant`, the `failonerror` attribute defaults to `true`; when a child build errors, the task reports an error and the parent build fails.

Example:

~~~xml
<target name="build-service" depends="build-common">
    <ant antfile="build.xml"
         dir="modules/service"
         target="jar"
         inheritAll="false">
        <property name="common.jar" value="${common.jar}" />
    </ant>
</target>
~~~

Do not configure error suppression just to keep the pipeline moving if downstream modules need the newly built artifact. If you want to run log collection or cleanup steps after a module fails, design dedicated error-handling targets and record status explicitly.

### 12.1. Checking Output Artifacts After Building

You can verify the generated file:

~~~xml
<target name="build-common" depends="prepare">
    <ant antfile="build.xml"
         dir="modules/common"
         target="jar"
         inheritAll="false">
        <property name="app.version" value="${suite.version}" />
        <property name="artifact.dir" value="${suite.artifact.dir}" />
    </ant>

    <available file="${common.jar}"
               type="file"
               property="common.jar.created" />
    <fail unless="common.jar.created"
          message="Common module did not create the expected JAR." />
</target>
~~~

This check catches cases where a child build finishes without the expected artifact in the right location or with a mismatched filename. If an artifact could remain from a previous build, clean or isolate old outputs beforehand to avoid mistaking a stale file for a fresh build result.

## 13. Building and Cleaning in the Proper Order

Build order usually proceeds from foundational modules to consuming modules:

~~~text
common -> service -> web -> distribution
~~~

Clean order is often reversed when cleanup operations still rely on artifacts used by other modules. For example, if `web` or `service` needs the `common` artifact to complete a cleanup step, clean consumers first and producers afterward.

However, if `clean` only deletes each module's own build directory and does not read dependent artifacts, modules can be cleaned in any order. Determine the actual side effects of the `clean` target instead of assuming reverse order is always mandatory.

A `clean-all` target can invoke each buildfile:

~~~xml
<target name="clean-all">
    <ant antfile="build.xml" dir="modules/web" target="clean" />
    <ant antfile="build.xml" dir="modules/service" target="clean" />
    <ant antfile="build.xml" dir="modules/common" target="clean" />
    <delete dir="build/artifacts" />
    <delete dir="dist" />
</target>
~~~

This target cleans modules in consumer-first, producer-last order, then deletes the aggregated artifact and distribution directories.

## 14. Organizing Dependent Artifacts at Compile Time and Runtime

A module may need dependencies at two stages:

- Compile-time: the compiler needs the types referenced in source code.
- Runtime: the JVM needs the classes and resources to execute the application.

For example, `service` compiles with `common.jar`. When `web` runs, it may need both `service.jar` and `common.jar`. Merely adding dependencies to `javac`'s classpath does not automatically include them in the distribution package.

A runtime distribution can be organized as:

~~~text
inventory-suite/
├── bin/
│   └── run.sh
├── lib/
│   ├── common-1.4.0.jar
│   ├── service-1.4.0.jar
│   └── web-1.4.0.jar
└── conf/
    └── application.properties
~~~

The root buildfile can copy artifacts into `lib` and create a ZIP:

~~~xml
<target name="distribution" depends="build-web">
    <mkdir dir="dist/inventory-suite/lib" />

    <copy todir="dist/inventory-suite/lib">
        <fileset dir="${suite.artifact.dir}">
            <include name="common-${suite.version}.jar" />
            <include name="service-${suite.version}.jar" />
            <include name="web-${suite.version}.jar" />
        </fileset>
    </copy>

    <copy todir="dist/inventory-suite/conf">
        <fileset dir="config">
            <include name="*.properties" />
        </fileset>
    </copy>

    <zip destfile="dist/inventory-suite-${suite.version}.zip"
         basedir="dist/inventory-suite" />
</target>
~~~

Add an appropriate launch script or manifest `Class-Path` so the application runs with the JARs in `lib`. Do not assume that packing multiple JARs into a ZIP automatically makes the JVM discover them; the startup script must supply the classpath or use an appropriate dependency-loading mechanism.

## 15. Keeping Dependency Versions Consistent

A common bug in multi-module builds is that `common.jar` and `service.jar` are built from incompatible versions. For example, `web` is built against `service` 1.4.0 yet packages `common` 1.3.0.

Use a shared version property in the root buildfile and pass it to every module:

~~~xml
<property name="suite.version" value="1.4.0" />
~~~

Artifact filenames can include the same version:

~~~text
common-1.4.0.jar
service-1.4.0.jar
web-1.4.0.jar
~~~

If modules have independent version lifecycles, explicitly state compatible dependency versions instead of forcing every module to share the same version number. You can pass `common.version` and `service.version` separately when needed.

Do not use unversioned artifact filenames if a repository directory may hold outputs from multiple builds. Versioned names help detect mismatches and support storing multiple releases.

## 16. Standalone Builds and Aggregate Builds

A well-structured module should support both usage modes:

1. Standalone build inside the module directory with default values or installed dependencies.
2. Build from the root buildfile with explicitly passed properties and orchestrated module ordering.

For example, `service` can default `common.jar` to a relative workspace path so developers can run it standalone. Meanwhile, the root buildfile passes the centralized artifact path in `build/artifacts`.

This keeps modules easy to develop without making the aggregate build depend on personal machine setup.

Some guidelines:

- Public module targets should have stable names such as `compile`, `test`, `jar`, `clean`.
- The `jar` target should depend on `compile`.
- Module buildfiles should provide defaults for properties needed when running standalone.
- The root buildfile should pass properties explicitly and set `inheritAll=false` when restricting configuration.
- Output artifacts must have consistent names and locations.
- Consuming modules should verify input dependencies when possible.

## 17. When to Use subant vs. ant

Choose `ant` when:

- Invoking a specific module.
- Passing dedicated artifact paths for that module.
- Expressing explicit dependencies between producer and consumer.
- Selecting different targets for different modules.

Choose `subant` when:

- Multiple modules share the same build structure.
- Running the same target across multiple buildfiles.
- Modules are independent or order is not critical.
- The set of buildfiles can be selected via `FileSet`, `FileList`, or `buildpath`.

If one module depends on another, the clearest approach is usually explicit orchestration targets with the `ant` task. Do not use wildcard-scanning `subant` as a dependency scheduler because it does not analyze which artifacts must be produced first.

## 18. Common Errors

### 18.1. Thinking depends Can Invoke a Target in Another Buildfile

`depends` only references targets within the same project. Use `ant` or `subant` to invoke child buildfiles, then use `depends` to order orchestration targets in the root buildfile.

### 18.2. Downstream Module Runs Before Artifact Is Created

Check whether the orchestration target declares `depends` properly. The `ant` task runs synchronously, but if the parent target does not declare the prerequisite relationship, Ant does not automatically know the required module order.

### 18.3. Wrong basedir Causes Dependency Paths Not to Be Found

When invoking a child build, check `dir` and how relative paths are resolved. Use `location` properties or pass full paths to reduce dependence on the invocation directory.

### 18.4. Module Default Property Overrides Desired Configuration

Ant properties are immutable. If the parent build passes a property into the child, a default value declared later in the child does not replace it. Check property names and use `inheritAll` appropriately.

### 18.5. Inheriting Too Many Properties

The default `inheritAll=true` can pass unnecessary internal configuration to child builds. Use `inheritAll=false` and pass the properties a module needs via nested `property`.

### 18.6. Unsafely Inheriting Classpath References

References may contain objects or paths tied to the parent project. The default `inheritRefs=false` is safer; prefer passing artifact paths and letting modules construct their own `Path`.

### 18.7. Using Wildcard subant for Dependent Modules

The set of discovered buildfiles is not a dependency graph. Create orchestration targets and invoke modules in explicit order.

### 18.8. Stale Artifacts Mask New Build Failures

If an old JAR file remains, a consuming module may accidentally use it even if the producer failed to create a new artifact. Clean outputs or verify timestamps/checksums/versions before use.

### 18.9. Compile Has Dependencies but Runtime Lacks Them

Compile classpath and runtime classpath are separate configurations. Include all required JARs in the distribution package and startup script.

### 18.10. Ignoring Child Build Failures

If the `common` build fails, do not continue building `service` against stale artifacts. Maintain fail-fast behavior or collect failures in a controlled way before deciding on subsequent steps.

## 19. Best Practices

- **Use the root buildfile as the orchestrator.** Let each module manage its own internal compile, test, and package steps.
- **Model producer-consumer relationships.** A module producing a JAR must run before any module consuming that JAR.
- **Use `depends` for orchestration targets.** `depends` does not invoke other projects, but connects orchestration steps in the root buildfile.
- **Use `ant` for modules with specific dependencies.** Pass targets and artifact paths explicitly.
- **Use `subant` for uniform operations across independent modules.** Do not rely on wildcard scan order for dependency scheduling.
- **Set `basedir` explicitly.** Each child build should run in its corresponding module directory.
- **Restrict property inheritance.** Use `inheritAll=false` and pass only properties the module genuinely needs.
- **Limit reference inheritance.** Pass artifact paths rather than parent project classpath objects whenever possible.
- **Establish stable artifact conventions.** Use names with module and version, stored in a shared directory or agreed repository.
- **Verify producer outputs.** Confirm files exist and match the expected version before compiling consumers.
- **Keep compile-time and runtime dependencies complete.** A module that runs after packaging must receive all required JARs.
- **Stop when prerequisites fail.** Avoid continuing builds with stale or missing artifacts.
- **Preserve standalone build capability.** Each module should have sensible defaults and public targets.
- **Clean stale outputs intentionally.** Prevent old artifacts from being mistaken for results of the current build.

## 20. Conclusion

Managing multiple projects in Apache Ant requires two layers of orchestration: each buildfile manages its internal target order with `depends`, while the root buildfile invokes child builds with `ant` or `subant` and defines ordering between modules. When a consuming module needs another module's artifact, the root buildfile must ensure the producer finishes first, pass artifact paths, and keep versions consistent.

The `ant` task is suited for invoking a specific module and passing dedicated properties. The `subant` task is suited when running the same target across many buildfiles, especially for independent modules. Using `inheritAll=false` and explicit configuration passing reduces implicit coupling; using stable artifact paths avoids sharing internal objects of the parent project. With a clear build graph, modules can be developed independently, aggregate builds remain easy to follow, and distribution packages are reproducible.

## References

- [Apache Ant Ant Task](https://ant.apache.org/manual/Tasks/ant.html)
- [Apache Ant SubAnt Task](https://ant.apache.org/manual/Tasks/subant.html)
- [Apache Ant Targets and Dependencies](https://ant.apache.org/manual/targets.html)
- [Apache Ant Property Task](https://ant.apache.org/manual/Tasks/property.html)
- [Apache Ant Path-like Structures](https://ant.apache.org/manual/using.html#path)
