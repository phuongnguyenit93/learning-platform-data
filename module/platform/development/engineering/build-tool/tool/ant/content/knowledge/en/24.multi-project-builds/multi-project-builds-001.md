# Decomposing a System into a Root Project and Subprojects

When a Java system has many components, a single `build.xml` can become hard to read and hard to modify. Steps for compiling shared libraries, building services, packaging applications, and running tests may have different dependencies, output directories, and lifecycles. Apache Ant allows you to split a system into multiple independent build projects, where each subproject has its own `build.xml`, and the root project orchestrates the execution order.

In this organization, the root project typically acts as an aggregator: it invokes the subprojects in the required order and provides high-level targets such as `build`, `test`, `package`, or `clean`. Each subproject is responsible for building a specific module or component. This decomposition limits the scope of changes, allows individual modules to run separately, and clarifies dependency relationships between parts of the system.

## 1. Root Project and Subprojects in Ant

Ant does not have a special project type called “root project” or “subproject”. Every build file is an Ant project declared with a `<project>` element. The concepts of a root project and subprojects are a way of structuring build architecture:

- **Root/aggregator project** contains the workspace-level build file, knows the list of modules, and orchestrates steps across the entire system.
- **Child project/module** has its own build file and manages the sources, dependencies, tasks, and outputs of that specific module.
- **Inter-module dependency relationships** describe which module requires artifacts produced by another module.
- **Build orchestration** ensures that modules are invoked in an order matching the dependency graph.

Example of a three-module system:

```text
workspace/
├── build.xml                    # Root project: orchestrates the entire system
├── build-common.properties      # Shared configuration
├── build-common.xml             # Shared targets (if needed)
├── modules/
│   ├── core/
│   │   ├── build.xml             # core subproject
│   │   └── src/main/java/
│   ├── service/
│   │   ├── build.xml             # service subproject
│   │   └── src/main/java/
│   └── cli/
│       ├── build.xml             # cli subproject
│       └── src/main/java/
└── test-data/
```

In this example, `service` uses `core`, and `cli` uses `service`. The root project is responsible for invoking `core` before `service`, and only then `cli`.

A subproject can be invoked directly from its own directory:

```bash
cd modules/core
ant jar
```

Or invoked through the root project:

```bash
cd workspace
ant build
```

Both ways of invoking use the module's same build file. This allows developers to work on a module individually, while CI can run the entire system through the root build.

## 2. Defining Module Boundaries

Before creating multiple `build.xml` files, identify components with relatively independent responsibilities and lifecycles. A module should have a clear purpose, for example:

| Module | Responsibility | Example output artifact |
|---|---|---|
| `core` | Data types, business logic, and shared APIs | `core.jar` |
| `service` | Application services, integrating with core | `service.jar` |
| `cli` | Command-line interface and entry point class | `cli.jar` |
| `web` | Web application and web resources | WAR or deployment directory |
| `integration-tests` | Multi-module integration tests | Test reports, not necessarily a release JAR |

Do not split a module merely because a directory has many files. A good boundary usually has one or more of the following characteristics:

- Has a distinct business or technical responsibility.
- Can be compiled, tested, or packaged independently.
- Has well-defined input dependencies and output artifacts.
- Can be reused by multiple other modules.
- Has an independent lifecycle or release conditions.

If two groups of sources are always compiled, tested, and released together without independent APIs or artifacts, splitting them into two subprojects may increase configuration overhead without delivering corresponding benefits.

### 2.1. Distinguishing Modules from Targets

A target is a unit of work inside an Ant project, whereas a module is a part of the system with its own build project. A module usually has multiple targets such as `clean`, `compile`, `test`, and `jar`.

| Component | Scope | Example |
|---|---|---|
| Target | One build project | `modules/core/build.xml` has target `compile` |
| Module/subproject | One part of the system with its own build file and output | `core`, `service`, `cli` |
| Root project | A build project that orchestrates multiple modules | `workspace/build.xml` |
| Artifact | Output produced by a module that other modules can consume | `core.jar` |

Ant does not automatically turn target `compile` in `core` into a dependency of target `compile` in `service`. The root project must invoke child builds in order, or the child build must have an explicit mechanism to fetch dependency artifacts.

## 3. Designing the Directory Structure

An easy-to-manage structure places each module under its own directory with `build.xml` at the module root:

```text
workspace/
├── build.xml
├── build-common.properties
├── modules/
│   ├── core/
│   │   ├── build.xml
│   │   ├── src/main/java/
│   │   ├── src/test/java/
│   │   └── build/                 # Dedicated output for core
│   ├── service/
│   │   ├── build.xml
│   │   ├── src/main/java/
│   │   ├── src/test/java/
│   │   └── build/                 # Dedicated output for service
│   └── cli/
│       ├── build.xml
│       ├── src/main/java/
│       └── build/                 # Dedicated output for cli
└── dist/                          # Aggregated artifacts if needed
```

Each module has its own `build/` directory so that one module's `clean` target does not accidentally delete another module's output. The root project can have its own `dist/` directory to collect the final artifacts.

### 3.1. Keeping Module Outputs Independent

In the `core` build file:

```xml
<project name="core" default="jar" basedir=".">
    <property name="build.dir" location="${basedir}/build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>

    <target name="clean">
        <delete dir="${build.dir}" quiet="true"/>
    </target>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>
</project>
```

Because `${basedir}` is the module's directory when that build file runs, output paths are confined within `modules/core/build`. When running `clean` on `core`, Ant does not delete `modules/service/build` or `modules/cli/build`.

Avoid having every module write to the same workspace-level `build/classes` directory. That approach easily causes class name collisions, artifact overwrites, and cleaning one module to affect others.

### 3.2. Using `${basedir}` for Module Paths

`${basedir}` is the root directory of the current Ant project. When a child build is invoked with `dir` set to the module directory, `${basedir}` in the child points to that module.

Declare internal paths relative to `${basedir}`:

```xml
<property name="src.main" location="${basedir}/src/main/java"/>
<property name="src.test" location="${basedir}/src/test/java"/>
<property name="build.dir" location="${basedir}/build"/>
```

Do not assume `${basedir}` is always the workspace directory. When running a target directly inside the module, Ant uses the module's basedir; when running through `<ant>` or `<subant>`, the child project's basedir depends on the invoked directory or build file.

## 4. Creating an Independent Build File for Each Module

A module should expose a stable target interface for users and the root project to invoke. Common names include:

| Target | Purpose |
|---|---|
| `clean` | Delete outputs produced by the module itself |
| `prepare` | Create directories and prepare inputs |
| `compile` | Compile main sources |
| `test-compile` | Compile test sources |
| `test` | Run the module's tests |
| `jar` or `package` | Create the module's artifact |
| `all` | Orchestrate required steps within the module's scope |

Not every module is required to have all of these targets. For example, a resource-only module may not need `compile`; an integration test module may only have `test`.

Minimal build file example for the `core` module:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="core" default="jar" basedir=".">

    <property name="src.main" location="${basedir}/src/main/java"/>
    <property name="build.dir" location="${basedir}/build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>

    <target name="clean" description="Remove core build output">
        <delete dir="${build.dir}" quiet="true"/>
    </target>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="${src.main}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8"/>
    </target>

    <target name="jar" depends="compile">
        <jar destfile="${dist.dir}/core.jar"
             basedir="${classes.dir}"/>
    </target>

</project>
```

The `core` module can be built independently:

```bash
ant -f modules/core/build.xml jar
```

This command invokes the `core` build file from the workspace. Ant uses the directory containing the build file as the default basedir unless configured otherwise; to avoid ambiguity when calling from scripts, you can change into the module directory and run `ant jar`.

## 5. Invoking a Subproject with the `<ant>` Task

The `<ant>` task runs another Ant build from the current target. It is suitable when the root project needs to invoke a specific module, pass certain properties, and control execution order.

Common syntax:

```xml
<ant antfile="build.xml"
     dir="modules/core"
     target="jar"
     inheritAll="false"/>
```

Main attributes:

| Attribute | Meaning |
|---|---|
| `antfile` | Build file of the subproject; typically `build.xml` |
| `dir` | Working directory/basedir for the child build |
| `target` | Target to run in the child build |
| `inheritAll` | Controls inheritance of regular properties from the parent project; defaults to `true` |
| `inheritRefs` | Controls inheritance of references; defaults to `false` |
| `failonerror` | Determines whether the parent build fails when the child build errors; should be kept `true` for release pipelines |

Example target in the root build:

```xml
<project name="workspace" default="build" basedir=".">
    <property name="modules.dir" location="${basedir}/modules"/>

    <target name="build-core">
        <ant antfile="build.xml"
             dir="${modules.dir}/core"
             target="jar"
             inheritAll="false"
             failonerror="true"/>
    </target>
</project>
```

When running `ant build-core`, the root project invokes the `jar` target in the `core` module's build file. The `dir` attribute gives the child build the proper module basedir, so paths like `${basedir}/src` and `${basedir}/build` in the child resolve relative to the `core` directory.

### 5.1. Passing Properties Explicitly

If the child needs a value from the root, pass properties using nested `<property>`:

```xml
<target name="build-core">
    <ant antfile="build.xml"
         dir="${modules.dir}/core"
         target="jar"
         inheritAll="false">
        <property name="release.version" value="${release.version}"/>
        <property name="build.profile" value="${build.profile}"/>
    </ant>
</target>
```

In this example, the root passes only the two properties the module needs. Explicit passing makes the contract between the two builds easy to understand and reduces coupling to the parent project's entire configuration.

If the child can run independently, it should also define appropriate default values or clearly report required properties that must be passed. Do not let a child succeed only when the root happens to pass an undocumented property.

### 5.2. Understanding `inheritAll` and `inheritRefs`

`inheritAll="true"` is the default for the `<ant>` task: regular properties of the parent project are passed to the child project. `inheritAll="false"` restricts inheritance of regular properties; user properties have separate inheritance rules. This is useful when you want the child build to be independent and receive only explicitly specified values.

References such as Ant `Path`, `FileSet`, or datatypes declared with `id` are not the same as properties. Passing references is controlled separately by `inheritRefs`. By default, references are not inherited. In a multi-module architecture, it is usually better to let each child build the paths it needs from its own artifacts and dependencies rather than relying on internal root references.

Do not set `inheritAll="false"` and still expect all root properties to be available in the child. Pass the required properties explicitly or have the child load shared configuration from a properties file.

## 6. Invoking Multiple Subprojects with the `<subant>` Task

When you need to run the same target across multiple modules, the `<subant>` task is better suited than writing many identical `<ant>` tasks. `subant` iterates over a build path of directories or build files and invokes the specified target for each subproject.

Example running the `clean` target for every module that has a `build.xml` directly under `modules/`:

```xml
<target name="clean-modules">
    <subant target="clean"
            failonerror="true"
            inheritAll="false">
        <fileset dir="${modules.dir}">
            <include name="*/build.xml"/>
        </fileset>
    </subant>
</target>
```

With the directory structure:

```text
modules/
├── core/build.xml
├── service/build.xml
└── cli/build.xml
```

`subant` invokes the `clean` target of all three build files. Each child performs its own output cleanup.

### 6.1. Selecting a Specific List of Modules

You do not have to invoke all subdirectories. You can list the exact build files:

```xml
<subant target="test" failonerror="true">
    <filelist dir="${basedir}"
              files="modules/core/build.xml,modules/service/build.xml"/>
</subant>
```

`files` in `filelist` specifies the list of build files to run. This is useful when only a subset of modules has a `test` target or when you want to limit the scope in a specific target.

### 6.2. Using `buildpath` or `buildpathref`

You can declare a build path using a nested path:

```xml
<path id="module.buildpath">
    <pathelement location="${modules.dir}/core"/>
    <pathelement location="${modules.dir}/service"/>
    <pathelement location="${modules.dir}/cli"/>
</path>

<target name="clean-modules">
    <subant target="clean"
            buildpathref="module.buildpath"
            failonerror="true"/>
</target>
```

When build path elements are directories, `subant` looks for a build file by the default name `build.xml`, unless configured otherwise. When using build files with different names, specify the file list or the appropriate `antfile` attribute.

### 6.3. When to Use `<subant>`?

`<subant>` is well suited for targets that can run uniformly across multiple modules, such as `clean`, `test`, or `package` when all modules share the same target convention.

Do not use a single `subant target="build"` to build all modules if some modules depend on artifacts from others and ordering is not guaranteed. In that case, the root should orchestrate in phases or invoke each child according to dependency order.

## 7. Modeling Dependencies Between Subprojects

Suppose the system has the following relationships:

```text
core  →  service  →  cli
```

`service` requires the JAR from `core`; `cli` requires the JAR from `service`. Ant does not automatically analyze this relationship across multiple build files. The root project needs to express the order:

```xml
<target name="build-core">
    <ant antfile="build.xml" dir="${modules.dir}/core"
         target="jar" inheritAll="false"/>
</target>

<target name="build-service" depends="build-core">
    <ant antfile="build.xml" dir="${modules.dir}/service"
         target="jar" inheritAll="false"/>
</target>

<target name="build-cli" depends="build-service">
    <ant antfile="build.xml" dir="${modules.dir}/cli"
         target="jar" inheritAll="false"/>
</target>

<target name="build" depends="build-cli"/>
```

When running `ant build`, the root finishes `core` first, followed by `service`, and finally `cli`. Dependencies between root targets express the ordering among child builds.

### 7.1. Child Consuming Artifacts from Another Module

The `service` module needs to know where the JAR produced by `core` is located. You can compute the workspace path from the module's location:

```xml
<project name="service" default="jar" basedir=".">
    <property name="workspace.dir" location="${basedir}/../.."/>
    <property name="core.jar"
              location="${workspace.dir}/modules/core/build/dist/core.jar"/>
    <property name="build.dir" location="${basedir}/build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>

    <path id="compile.classpath">
        <pathelement location="${core.jar}"/>
    </path>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${basedir}/src/main/java"
               destdir="${classes.dir}"
               includeantruntime="false">
            <classpath refid="compile.classpath"/>
        </javac>
    </target>
</project>
```

The example assumes `service` resides in `workspace/modules/service`, so `${basedir}/../..` points to the workspace. The root's `build-service` target must run after `build-core` so the JAR exists before `service` compiles.

In large modules, establish a stable artifact convention such as `build/dist/<module>.jar`, or collect artifacts into a shared workspace directory. Do not let modules depend on internal temporary directories such as `build/tmp` of another module.

### 7.2. Checking Dependency Artifacts Before Use

If a module can be run standalone, check that the dependency artifact exists and display a helpful message:

```xml
<target name="check-core-artifact">
    <available file="${core.jar}" type="file"
               property="core.jar.exists"/>
    <fail unless="core.jar.exists"
          message="core.jar is missing. Build the core module before service."/>
</target>

<target name="compile" depends="check-core-artifact">
    <!-- javac uses compile.classpath -->
</target>
```

This check helps the runner understand why the module cannot compile standalone. For root builds, dependency ordering must ensure the artifact is built beforehand; for direct module builds, documentation should instruct running dependent modules first or fetching artifacts from a repository.

## 8. Sharing Configuration Between Root and Child

Modules often need the same Java version, encoding, distribution directory, or artifact naming convention. Configuration can be shared in two main ways: passing properties from the root or having each child load a shared configuration file.

### 8.1. Using a Shared Properties File

The `build-common.properties` file at the workspace level:

```properties
java.source=17
java.target=17
build.encoding=UTF-8
release.version=2.4.0
```

In the build file of `core` or `service`:

```xml
<property name="workspace.dir" location="${basedir}/../.."/>
<property file="${workspace.dir}/build-common.properties"/>
```

Each module loads the same configuration file itself, so it can still run independently even when the root invokes the child with `inheritAll="false"`.

Then use the properties in tasks:

```xml
<javac srcdir="${basedir}/src/main/java"
       destdir="${basedir}/build/classes"
       source="${java.source}"
       target="${java.target}"
       encoding="${build.encoding}"
       includeantruntime="false"/>
```

### 8.2. Passing Properties from Root

If the root manages a value used only for the current build run, it can pass it via nested `<property>` of `<ant>` or `<subant>`. For example:

```xml
<target name="build-core">
    <ant antfile="build.xml"
         dir="${modules.dir}/core"
         target="jar"
         inheritAll="false">
        <property name="release.version" value="${release.version}"/>
    </ant>
</target>
```

This passing approach fits build numbers, profiles, or release versions supplied by CI. If a property is long-lived shared configuration across all modules, a shared properties file can be easier to manage.

### 8.3. Using `<import>` to Share Targets

If multiple build files need to share certain targets or macros, put them in a shared XML file and import it into the child projects:

```xml
<property name="workspace.dir" location="${basedir}/../.."/>
<import file="${workspace.dir}/build-common.xml"/>
```

`<import>` brings targets and definitions from the imported file into the current Ant project itself. It does not launch an independent subproject like `<ant>` or `<subant>`. Therefore:

- Use `import` to reuse targets, macrodefs, or configuration within the same project.
- Use `<ant>` to explicitly invoke another build file.
- Use `<subant>` to invoke the same target across a group of build files.

Do not put the entire logic of every module into one common file and import it everywhere. The shared file should contain truly common conventions; module-specific logic should remain in that module's build file.

## 9. Orchestrating System-Wide Targets

The root project typically provides high-level targets such as `clean`, `build`, `test`, `package`, and `release`. These targets invoke modules or module groups in order.

Example root build file:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="workspace" default="build" basedir=".">

    <property name="modules.dir" location="${basedir}/modules"/>
    <property name="dist.dir" location="${basedir}/dist"/>
    <property name="release.version" value="2.4.0"/>

    <target name="clean">
        <subant target="clean" failonerror="true" inheritAll="false">
            <fileset dir="${modules.dir}">
                <include name="*/build.xml"/>
            </fileset>
        </subant>
        <delete dir="${dist.dir}" quiet="true"/>
    </target>

    <target name="build-core">
        <ant antfile="build.xml" dir="${modules.dir}/core"
             target="jar" inheritAll="false" failonerror="true"/>
    </target>

    <target name="build-service" depends="build-core">
        <ant antfile="build.xml" dir="${modules.dir}/service"
             target="jar" inheritAll="false" failonerror="true">
            <property name="release.version" value="${release.version}"/>
        </ant>
    </target>

    <target name="build-cli" depends="build-service">
        <ant antfile="build.xml" dir="${modules.dir}/cli"
             target="jar" inheritAll="false" failonerror="true"/>
    </target>

    <target name="build" depends="build-cli"/>

    <target name="test-all" depends="build">
        <subant target="test" failonerror="true" inheritAll="false">
            <fileset dir="${modules.dir}">
                <include name="*/build.xml"/>
            </fileset>
        </subant>
    </target>

</project>
```

This is an illustrative example. If a module does not have a `test` target, do not include that build file in `test-all`'s fileset; select the list of modules with tests or standardize a `test` target for all modules.

### 9.1. Building All Independent Modules

If modules do not depend on each other's artifacts, you can use `subant` to invoke the same target across all build files:

```xml
<target name="compile-independent-modules">
    <subant target="compile" failonerror="true">
        <fileset dir="${modules.dir}">
            <include name="*/build.xml"/>
        </fileset>
    </subant>
</target>
```

This is a concise approach for independent modules or modules that only use external libraries. If internal dependencies exist, divide them into ordered phases or use separate root targets per group.

### 9.2. Do Not Let Dependency Order Depend on Directory Traversal Order

The order of files found by a fileset should not be used as a mechanism to model dependencies. If `service` requires `core`, explicitly declare target `build-service` depending on `build-core` at the root. Do not rely on the directory `core` appearing alphabetically before `service`.

When adding a new module, update the dependency graph and orchestration targets accordingly. If two modules are independent, they can be placed in the same phase; if one module consumes another's artifact, there must be an explicit order.

## 10. Target Conventions Across Modules

The root project is easier to orchestrate when modules have a consistent target contract. For example:

| Convention | Meaning across every module |
|---|---|
| `clean` | Delete outputs created by the module |
| `compile` | Compile main sources |
| `test` | Run the module's tests |
| `jar` | Create a JAR if the module is a library or JAR application |
| `package` | Create the module's distributable artifact |

Do not force a module where packaging makes no sense to create an empty JAR just to follow convention. You can provide a `package` target suited to the actual artifact type, or limit the fileset at the root to modules that have that target.

### 10.1. Default Target of a Child

Each child project should set a sensible default target:

```xml
<project name="core" default="jar" basedir=".">
```

When a user enters the module and runs `ant` without a target, Ant executes `jar`. However, the root should invoke targets explicitly using `<ant>`'s `target` attribute to avoid relying on the child's default target.

### 10.2. Orchestration Targets in a Child

A child can have an `all` or `build` target to orchestrate steps within the module's scope:

```xml
<target name="build" depends="test,jar"/>
```

Use this relationship only if `test` genuinely needs to finish before creating the artifact. If test and package processes need to be controlled separately at the root, let the root invoke the respective targets.

## 11. Managing Dependencies Between Modules and Repositories

Within a workspace, a consuming module can reference an artifact produced by another module using a stable relative path. For large systems or multiple repositories, artifacts can be published to a Maven/Ivy repository and resolved by coordinates and version.

| How dependency is provided | Suitable when | Notes |
|---|---|---|
| Path to JAR in workspace | Modules are built in the same checkout | Root must ensure the producer module is built first |
| Shared artifact directory | Multiple modules need collected outputs | Requires clear naming and cleanup conventions |
| Ivy/Maven repository | Modules can be built and released independently | Requires managing versions, resolvers, and dependency metadata |
| Externally downloaded JAR | Dependency is outside the workspace | Pin version and checksum per project policy |

Do not let the `service` module read source code directly inside `core/src/main/java`. Consume APIs through artifacts or a defined module mechanism. This preserves boundaries and allows `core` to change internally without coupling other modules to its source structure.

## 12. Handling Errors and Status in Multi-Project Builds

When a child build fails, the root usually needs to stop immediately to avoid continuing to package a partially built system. Keep `failonerror="true"` for required steps:

```xml
<ant antfile="build.xml"
     dir="${modules.dir}/core"
     target="jar"
     failonerror="true"/>
```

Similarly with `<subant>`, set `failonerror="true"` when one module failure should fail the entire target. If you want to collect results from multiple modules even when one fails, design an explicit error-reporting and aggregation mechanism rather than silently ignoring failures.

### 12.1. Distinguishing Module Errors from Orchestration Errors

When a root build fails, identify which child build file was running and which target failed. You can place `<echo>` before each invocation or use separate log outputs for each module if archiving is needed.

Example:

```xml
<target name="build-service" depends="build-core">
    <echo message="Building module: service"/>
    <ant antfile="build.xml"
         dir="${modules.dir}/service"
         target="jar"
         failonerror="true"/>
</target>
```

When logs contain the module name and target, pinpointing the failure scope is faster. Do not print only a generic message like `Build failed` without indicating which module was invoked.

### 12.2. Do Not Share an Output Directory Across Multiple Modules

If all children write to the same directory, one module's error can be masked by another module's artifacts. Place outputs under each child's `${basedir}/build`, or create separate module-named subdirectories in a shared output area.

The root `clean` target can invoke `clean` for each module using `subant`, then delete the root's own aggregation directory. Each module only deletes the area it owns.

## 13. Standalone Execution and Root Execution

A well-designed module should support both ways of running:

**Running directly in the module:**

```bash
cd modules/core
ant clean jar
```

**Running from the workspace:**

```bash
ant -f build.xml build-core
```

When running standalone, the child needs to know how to obtain shared configuration and its dependencies. If a module depends on `core`'s artifact, the runner must build `core` first or configure the module to fetch the artifact from a repository.

When running from the root, the root is responsible for orchestrating internal dependencies. Do not make a child runnable only under some special root state without clear error messages.

### 13.1. Inspecting a Module's Targets

Enter the module directory and run:

```bash
ant -p
```

The command lists targets that have descriptions. You can use `ant -diagnostics` to inspect Ant environment details when a module depends on external tools or configurations.

At the workspace level, inspect the orchestration targets:

```bash
ant -p
```

Users should see high-level operations such as `build`, `test-all`, `clean`, or `release` without having to remember every internal target name of each module.

## 14. Complete Example with Three Subprojects

Suppose the system has three modules following the dependency chain:

```text
core → service → cli
```

### 14.1. Build File for `core`

`modules/core/build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="core" default="jar" basedir=".">
    <property name="build.dir" location="${basedir}/build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>

    <target name="clean">
        <delete dir="${build.dir}" quiet="true"/>
    </target>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${basedir}/src/main/java"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8"/>
    </target>

    <target name="jar" depends="compile">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/core.jar"
             basedir="${classes.dir}"/>
    </target>
</project>
```

### 14.2. Build File for `service`

`modules/service/build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="service" default="jar" basedir=".">
    <property name="workspace.dir" location="${basedir}/../.."/>
    <property name="core.jar"
              location="${workspace.dir}/modules/core/build/dist/core.jar"/>
    <property name="build.dir" location="${basedir}/build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>

    <path id="compile.classpath">
        <pathelement location="${core.jar}"/>
    </path>

    <target name="clean">
        <delete dir="${build.dir}" quiet="true"/>
    </target>

    <target name="check-core">
        <available file="${core.jar}" type="file"
                   property="core.jar.exists"/>
        <fail unless="core.jar.exists"
              message="Build core before compiling service."/>
    </target>

    <target name="compile" depends="check-core">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${basedir}/src/main/java"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="compile.classpath"/>
        </javac>
    </target>

    <target name="jar" depends="compile">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/service.jar"
             basedir="${classes.dir}"/>
    </target>
</project>
```

### 14.3. Build File for `cli`

`modules/cli/build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="cli" default="jar" basedir=".">
    <property name="workspace.dir" location="${basedir}/../.."/>
    <property name="service.jar"
              location="${workspace.dir}/modules/service/build/dist/service.jar"/>
    <property name="build.dir" location="${basedir}/build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>

    <path id="compile.classpath">
        <pathelement location="${service.jar}"/>
    </path>

    <target name="clean">
        <delete dir="${build.dir}" quiet="true"/>
    </target>

    <target name="check-service">
        <available file="${service.jar}" type="file"
                   property="service.jar.exists"/>
        <fail unless="service.jar.exists"
              message="Build service before compiling cli."/>
    </target>

    <target name="compile" depends="check-service">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${basedir}/src/main/java"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="compile.classpath"/>
        </javac>
    </target>

    <target name="jar" depends="compile">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/cli.jar"
             basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class" value="com.example.cli.Main"/>
            </manifest>
        </jar>
    </target>
</project>
```

The `cli` example only illustrates compile classpath and creating an executable JAR. If the application needs `core.jar` directly at runtime, add it to the runtime distribution or manifest `Class-Path` according to the actual release structure.

### 14.4. Orchestrating Root Build File

`workspace/build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="workspace" default="build" basedir=".">
    <property name="modules.dir" location="${basedir}/modules"/>
    <property name="dist.dir" location="${basedir}/dist"/>

    <target name="clean">
        <subant target="clean" failonerror="true" inheritAll="false">
            <fileset dir="${modules.dir}">
                <include name="*/build.xml"/>
            </fileset>
        </subant>
        <delete dir="${dist.dir}" quiet="true"/>
    </target>

    <target name="build-core">
        <echo message="Building module core"/>
        <ant antfile="build.xml" dir="${modules.dir}/core"
             target="jar" inheritAll="false" failonerror="true"/>
    </target>

    <target name="build-service" depends="build-core">
        <echo message="Building module service"/>
        <ant antfile="build.xml" dir="${modules.dir}/service"
             target="jar" inheritAll="false" failonerror="true"/>
    </target>

    <target name="build-cli" depends="build-service">
        <echo message="Building module cli"/>
        <ant antfile="build.xml" dir="${modules.dir}/cli"
             target="jar" inheritAll="false" failonerror="true"/>
    </target>

    <target name="build" depends="build-cli"/>

    <target name="test-all" depends="build">
        <subant target="test" failonerror="true" inheritAll="false">
            <filelist dir="${modules.dir}"
                      files="core/build.xml,service/build.xml,cli/build.xml"/>
        </subant>
    </target>

</project>
```

The root invokes each module in dependency order. `build-service` depends on `build-core`; `build-cli` depends on `build-service`. The `clean` target can use `subant` because the clean operations of modules are independent with respect to output directories. The `test-all` target is only valid if all three children provide a `test` target; if a module has no tests, exclude it from the list or provide an appropriate test target.

Run the full build from the workspace:

```bash
ant build
```

Run a single module separately:

```bash
ant -f modules/core/build.xml jar
```

Or run clean across the whole system:

```bash
ant clean
```

## 15. Organizational Options and Trade-Offs

| Organization style | Advantages | Things to manage |
|---|---|---|
| One large `build.xml` | Simple to start, few orchestration mechanisms | Easily bloats; targets and properties can become tightly coupled across parts |
| Root + child build files | Each module has its own build and output, can run standalone | Must define target contracts and inter-module dependencies |
| Root + `<subant>` for all modules | Concise for calling the same target across many build files | Does not automatically model complex dependency orders |
| Root + `<ant>` per module | Precise control over targets, ordering, and passed properties | Root has more orchestration targets |
| Child uses artifact repository | Modules can build independently and version dependencies | Requires managing publishing, resolving, repositories, and versions |
| Using `<import>` for shared config | Reuse targets/macros without creating a new build process | Definitions enter the same project; must avoid target/property name collisions |

There is no single structure that fits every system. For small workspaces, the root can invoke each child directly with `<ant>`. For many modules sharing the same targets, `<subant>` reduces repetition. For systems needing independent module releases, artifact repositories and explicit versions may fit better than referencing local build paths.

## 16. Common Pitfalls When Decomposing Multiple Projects

| Symptom | Common cause | Resolution |
|---|---|---|
| Child cannot find sources or outputs | Using relative paths based on the calling directory rather than the child's basedir | Use `${basedir}` and pass the correct `dir` in `<ant>` |
| Child does not receive root properties | `inheritAll="false"` is set without passing needed properties | Pass nested `<property>` or have the child load a shared properties file |
| Reference such as Path is missing in child | `inheritRefs` does not inherit references by default | Declare a separate path in the child or pass the reference intentionally |
| Dependent module builds too late | Relying on alphabetical/fileset order instead of a dependency graph | Create root targets with `depends` matching module order |
| `subant` reports target not found | One child does not provide the invoked target | Standardize the target contract or restrict fileset/filelist |
| Cleaning one module removes another module's output | Modules share an output directory | Place separate outputs under each child's `${basedir}/build` |
| Module runs through root but fails standalone | Child depends on properties or artifacts only present in root state | Provide clear defaults/configuration and check dependencies before compiling |
| Build continues despite child failure | `failonerror="false"` configured or errors ignored | Use `failonerror="true"` for required steps |
| Root build produces stale artifact | Dependency target not called or child output not updated | Check child targets, dependency ordering, and artifact paths |
| Common file causes target collisions | Importing multiple definitions with the same name or putting module logic into common | Limit shared files to truly common conventions and use namespaced target names when needed |
| Tests run on module without a test target | `subant` scans all build files but targets are inconsistent | Use a specific list of test modules or standardize the `test` target |

## 17. Design Principles for Multi-Project Builds

- Each child owns its own sources, targets, and outputs.
- The root orchestrates modules and should not contain internal compilation details for every module.
- Use consistent target names so the root can invoke children easily.
- Express inter-module dependencies through root targets or explicit artifact dependencies.
- Do not rely on directory traversal order to determine build order.
- Use `${basedir}` for internal paths of each project.
- Pass only the properties and references that the child genuinely needs.
- Keep children able to run independently when that is a goal of the module.
- Isolate output directories so clean and build do not interfere with each other.
- Use `failonerror="true"` for mandatory steps in a release pipeline.
- Use `<subant>` only for groups of build files that share common targets and can execute that way.
- Use `<import>` to share targets within the same project; do not confuse it with invoking a child build.
- Manage artifact dependencies via stable paths or versioned repositories.

## 18. System Decomposition Checklist

- [ ] Modules identified by responsibility and boundaries that can be built/tested separately.
- [ ] Root build file has high-level targets to orchestrate the entire system.
- [ ] Each child has its own `build.xml` and an appropriate target contract.
- [ ] Each child uses `${basedir}` for its source, build, and dist directories.
- [ ] Module outputs do not overwrite one another.
- [ ] Inter-module dependencies are explicitly described via artifacts and build order.
- [ ] Root invokes modules according to the dependency graph, not fileset order.
- [ ] Chosen `<ant>` for specific invocations or `<subant>` for suitable module groups.
- [ ] Decided how properties and references are passed.
- [ ] Shared configuration is shared via properties or controlled target imports.
- [ ] Child can run standalone or clearly reports dependencies that need preparation.
- [ ] Child failures propagate to the root for mandatory steps.
- [ ] `clean` targets delete only outputs owned by the respective module.
- [ ] Root targets such as `build`, `test-all`, and `clean` are verified from the workspace.

Decomposing a system into a root project and subprojects makes an Ant build reflect the actual structure of the software. The root project manages the overall workflow, while each child project retains ownership over its module's sources, dependencies, and artifacts. When module boundaries are clear, target contracts are consistent, and dependencies are orchestrated in proper order, the system can grow with new modules without turning a single `build.xml` into a single point of coupling for the entire project.
