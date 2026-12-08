# Avoiding Redundant Calls, Dependency Cycles, and Shared Output Directories

## Objectives

An Ant project can consist of many targets and multiple child buildfiles. A compile target may be reused by test and packaging targets; a UI module may depend on a core module; multiple modules may read third-party libraries. If relationships between steps are not clearly organized, builds easily repeat the same work multiple times, create dependency cycles, or overwrite files belonging to other modules.

These three issues are often related but have different causes:

- **Redundant calls** occur when the same step executes multiple times within a single build or across multiple build invocations.
- **Dependency cycles** occur when a target or module depends back on itself through a chain of relationships.
- **Shared output directories** occur when multiple modules write class files, reports, generated files, or artifacts into the same location.

For a stable build, model ordering with explicit dependencies, split projects along sensible boundaries, and assign a dedicated output directory to each module. Truly shared items such as read-only input libraries or immutable configuration can be shared; files produced by each module need a clear owner.

## 1. Understanding Ant's Target Graph

### 1.1. Targets and `depends` Relationships

A target can declare targets that must run beforehand using the `depends` attribute:

~~~xml
<target name="init">
    <mkdir dir="build"/>
</target>

<target name="compile" depends="init">
    <javac srcdir="src"
           destdir="build/classes"
           includeantruntime="false"/>
</target>

<target name="test" depends="compile">
    <!-- Run tests after compiling -->
</target>

<target name="package" depends="compile">
    <!-- Package after compiling -->
</target>
~~~

When running target `test`, Ant executes `init` before `compile`, then `test`. When running `package`, Ant also requires `init` and `compile` before `package`.

This relationship can be visualized as a directed graph:

~~~text
init
  |
compile
 /     \
test   package
~~~

Edges represent dependency relationships: a downstream target requires upstream targets to finish before starting.

### 1.2. In What Order Does Ant Execute Dependencies?

Ant traverses `depends` relationships in the order declared in the list and executes depended-on targets before the requested target. Do not rely on target placement order in `build.xml` to infer execution order.

Example:

~~~xml
<target name="verify" depends="compile,test,package"/>
~~~

The list above describes the dependency order of `verify`. If `test` also depends on `compile`, Ant recognizes that `compile` has already executed in the same project invocation and does not run that target a second time.

This allows building composite targets without manually invoking individual targets via `antcall`.

### 1.3. A Target Runs Once Per Project Invocation

Within a single Ant project execution, a target executes at most once through normal dependency resolution, even when multiple branches in the graph depend on that target.

Example:

~~~xml
<target name="compile-main">
    <echo message="Compile main sources"/>
</target>

<target name="test" depends="compile-main">
    <echo message="Run tests"/>
</target>

<target name="package" depends="compile-main">
    <echo message="Create archive"/>
</target>

<target name="verify" depends="test,package">
    <echo message="Verification completed"/>
</target>
~~~

When running:

~~~text
ant verify
~~~

`compile-main` runs only once. Afterward, Ant sequentially processes the `test` and `package` branches and then runs `verify`.

This is why relationships between steps should be expressed with `depends` rather than manually invoking an existing target from multiple places.

## 2. Avoiding Redundant Calls with `depends`

### 2.1. Do Not Use `antcall` to Replace Normal Dependencies

The `antcall` task invokes another target in the same buildfile, but the called target runs in a new project context. Therefore, `antcall` can cause work that already ran in the parent project to execute again in the child context.

Example to avoid:

~~~xml
<target name="compile">
    <javac srcdir="src"
           destdir="build/classes"
           includeantruntime="false"/>
</target>

<target name="test">
    <antcall target="compile"/>
    <echo message="Run tests"/>
</target>

<target name="package">
    <antcall target="compile"/>
    <echo message="Create archive"/>
</target>
~~~

If the build needs to run `test` and then `package`, the `antcall` invocations may recompile the same sources. Besides the time cost, this makes execution flow harder to trace.

Instead, declare:

~~~xml
<target name="compile">
    <javac srcdir="src"
           destdir="build/classes"
           includeantruntime="false"/>
</target>

<target name="test" depends="compile">
    <echo message="Run tests"/>
</target>

<target name="package" depends="compile">
    <echo message="Create archive"/>
</target>

<target name="verify" depends="test,package"/>
~~~

Ant constructs the order automatically and avoids re-executing `compile` within the same project invocation.

### 2.2. When Is `antcall` Useful?

`antcall` is not always wrong. It can be useful when you need to re-run a target in its own project context with a different set of parameters.

For example, a target uses an environment property to perform a parameterized step:

~~~xml
<target name="publish-one">
    <echo message="Publishing to environment: ${release.environment}"/>
</target>

<target name="publish-staging">
    <antcall target="publish-one">
        <param name="release.environment" value="staging"/>
    </antcall>
</target>
~~~

However, if you need to run the same sequence of tasks for multiple modules or parameter sets, `macrodef` is usually more suitable. If you need to invoke a child buildfile, use `ant` or `subant`.

`antcall` creates a new project context, so properties, references, and dependencies must be understood in the scope of that invocation. Do not use `antcall` merely as an alternative syntax for `depends`.

### 2.3. Reusing Task Sequences with `macrodef`

`macrodef` defines a parameterized group of tasks. When invoking a macro, Ant executes that sequence of tasks in the current project without re-invoking a target in a new project context.

~~~xml
<macrodef name="compile-module">
    <attribute name="source"/>
    <attribute name="output"/>

    <sequential>
        <mkdir dir="@{output}"/>
        <javac srcdir="@{source}"
               destdir="@{output}"
               includeantruntime="false"/>
    </sequential>
</macrodef>

<target name="compile-modules">
    <compile-module source="modules/core/src"
                    output="build/modules/core/classes"/>
    <compile-module source="modules/reporting/src"
                    output="build/modules/reporting/classes"/>
</target>
~~~

A macro can accept different attributes per invocation. In the example, two modules share compilation logic yet write to two separate directories.

`macrodef` fits when:

- Multiple modules repeat the same task structure.
- Differences between invocations are solely input values.
- You want to keep steps within the same project context.
- An independent child buildfile is not needed.

If modules have complex dependencies, separate targets per module still express ordering more clearly.

## 3. Avoiding Dependency Cycles Between Targets

### 3.1. Direct Dependency Cycles

Invalid example:

~~~xml
<target name="compile" depends="test"/>
<target name="test" depends="compile"/>
~~~

`compile` requires `test` to run first, while `test` requires `compile` to run first. There is no valid starting order.

Ant detects dependency cycles while constructing the target order and reports a circular dependency error. The build cannot proceed with this graph.

### 3.2. Indirect Dependency Cycles

A cycle can be longer than two targets:

~~~xml
<target name="prepare" depends="generate"/>
<target name="generate" depends="compile"/>
<target name="compile" depends="prepare"/>
~~~

The relationship is:

~~~text
prepare -> generate -> compile -> prepare
~~~

Even though no target directly depends on itself, the chain eventually loops back to the starting point. This is still a dependency cycle.

When encountering a circular dependency error, trace the entire `depends` chain to find the edge creating the cycle. Do not fix only the last target mentioned in the message; adjust the dependency model.

### 3.3. Splitting Shared Steps to Break Cycles

Suppose `compile` needs generated sources, while `generate` needs a compiled tool class. If both belong inside `compile` and `generate`, they can create a cycle.

Split the tool step into a separate target:

~~~xml
<target name="compile-generator">
    <javac srcdir="tools/generator"
           destdir="build/generator-classes"
           includeantruntime="false"/>
</target>

<target name="generate" depends="compile-generator">
    <java classname="com.example.Generator"
          fork="true"
          failonerror="true">
        <classpath>
            <pathelement location="build/generator-classes"/>
        </classpath>
    </java>
</target>

<target name="compile-app" depends="generate">
    <javac srcdir="src"
           destdir="build/classes"
           includeantruntime="false"/>
</target>
~~~

New flow:

~~~text
compile-generator
       |
    generate
       |
  compile-app
~~~

This split makes it clear that the generator is a build tool, whereas the application is the product built after the generation step.

### 3.4. Do Not Create Runtime Cycles with `antcall`

`depends` cycles are detected by Ant before execution. However, a target calling itself via `antcall` creates a runtime control loop:

~~~xml
<target name="publish">
    <antcall target="publish"/>
</target>
~~~

Each recursive call creates another target execution in a new project context. It can continue recursing until hitting an error or exhausting resources.

Do not use `antcall` for looping. For a finite list of values, use `macrodef` or tasks supporting resource collections. For multiple child buildfiles, use `subant` or `ant` with an explicitly defined module list.

## 4. Modeling Dependencies Across Multiple Modules

### 4.1. Representing Real Dependencies

Suppose an application has three modules:

- `core` contains shared models and logic.
- `service` depends on `core`.
- `web` depends on `service` and `core`.

Module graph:

~~~text
core
  |
service
  |
web
~~~

If `web` also directly references `core`, dependencies can be illustrated as:

~~~text
core -----> service -----> web
  ______________________/
~~~

The build must compile `core` before `service`, and compile `service` before `web`. Do not let each buildfile guess ordering by scanning module directories.

### 4.2. Declaring Order in the Orchestrating Project

The root buildfile can orchestrate each module using the `ant` task:

~~~xml
<project name="application" default="compile-all" basedir=".">
    <property name="root.dir" location="."/>

    <target name="compile-core">
        <ant dir="modules/core"
             antfile="build.xml"
             target="compile"
             inheritall="false"/>
    </target>

    <target name="compile-service" depends="compile-core">
        <ant dir="modules/service"
             antfile="build.xml"
             target="compile"
             inheritall="false">
            <property name="core.classes"
                      value="${root.dir}/modules/core/build/classes"/>
        </ant>
    </target>

    <target name="compile-web" depends="compile-service">
        <ant dir="modules/web"
             antfile="build.xml"
             target="compile"
             inheritall="false">
            <property name="core.classes"
                      value="${root.dir}/modules/core/build/classes"/>
            <property name="service.classes"
                      value="${root.dir}/modules/service/build/classes"/>
        </ant>
    </target>

    <target name="compile-all" depends="compile-web"/>
</project>
~~~

Targets in the root project describe the dependency order. Each `ant` task runs the module's buildfile in a separate project context.

Here, `compile-service` depends on `compile-core`; `compile-web` depends on `compile-service`. When running `compile-all`, Ant executes modules in that exact sequence.

### 4.3. Buildfile of a Child Module

Example buildfile for the `service` module:

~~~xml
<project name="service" default="compile" basedir=".">
    <property name="classes.dir" location="build/classes"/>
    <property name="core.classes" value=""/>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>

        <javac srcdir="src"
               destdir="${classes.dir}"
               includeantruntime="false">
            <classpath>
                <pathelement location="${core.classes}"/>
            </classpath>
        </javac>
    </target>
</project>
~~~

The `core.classes` property is passed by the root project via nested `property` elements in the `ant` task. The child buildfile does not need to know where `core` resides in the repository; it only needs to receive the dependency path.

If a module does not have that dependency, there is no need to declare the corresponding property or classpath.

### 4.4. Using `subant` for Multiple Buildfiles of the Same Kind

When you need to run the same target across multiple independent child projects, the `subant` task can iterate over a `buildpath`:

~~~xml
<target name="compile-independent-modules">
    <subant target="compile"
            failonerror="true"
            inheritall="false">
        <buildpath>
            <fileset dir="modules">
                <include name="commons/build.xml"/>
                <include name="reporting/build.xml"/>
                <include name="notifications/build.xml"/>
            </fileset>
        </buildpath>

        <property name="release.version" value="${release.version}"/>
    </subant>
</target>
~~~

`subant` invokes the `compile` target in each buildfile found via `buildpath`. This example is suitable only when the listed modules can compile independently or their dependencies are already ready.

If module B requires output from module A, do not rely on file ordering in a fileset to express the dependency. Create separate orchestration targets and declare `depends` explicitly.

### 4.5. Choosing `ant` or `subant`?

| Need | Suitable approach |
|---|---|
| Invoke a specific child buildfile | `ant` |
| Invoke the same target across a set of buildfiles | `subant` |
| Express ordering between targets in the same project | `depends` |
| Reuse a parameterized task sequence | `macrodef` |
| Invoke another target in the same buildfile with its own context | `antcall`, when genuinely needed |
| Share common build configuration across files in the same project | `import` or `include`, depending on structure |

## 5. Controlling Properties and References Across Projects

### 5.1. Properties Do Not Flow Back from Child Project to Parent Project

The `ant` and `subant` tasks create a project context for the child buildfile. Properties created in the child project do not automatically become properties of the parent project.

For example, if the child buildfile creates:

~~~xml
<property name="compiled.module.path"
          location="build/classes"/>
~~~

The root project cannot implicitly read `compiled.module.path` after the child build finishes.

If information must be passed from child back to parent, use an artifact or metadata file written to an agreed location, then let the parent read it back with an appropriate task. Do not design orchestration flows assuming child properties return to the parent.

### 5.2. Controlling `inheritAll`

The `ant` and `subant` tasks have an `inheritAll` attribute to control passing properties from parent project to child project. The default for the `ant` task is `true`.

If left at the default, parent properties can affect default values defined by the child buildfile. This can cause bugs when multiple modules use property names such as `build.dir`, `classes.dir`, or `output.dir`.

Example risk:

~~~xml
<property name="build.dir" location="build"/>

<target name="compile-core">
    <ant dir="modules/core" target="compile"/>
</target>

<target name="compile-web">
    <ant dir="modules/web" target="compile"/>
</target>
~~~

If the parent's `build.dir` is passed to children, both modules may receive the same output path instead of each module using its own build directory relative to its `basedir`.

Implicit inheritance can be reduced using:

~~~xml
<ant dir="modules/core"
     target="compile"
     inheritall="false"/>
~~~

When setting `inheritAll=false`, explicitly pass the properties the child actually needs:

~~~xml
<ant dir="modules/web"
     target="compile"
     inheritall="false">
    <property name="release.version" value="${release.version}"/>
    <property name="core.classes"
              value="${root.dir}/modules/core/build/classes"/>
</ant>
~~~

Properties supplied on the command line and explicitly passed properties should be considered under Ant's inheritance rules. Do not rely on the child receiving all properties if the buildfile deliberately disables `inheritAll`.

### 5.3. Ant Properties Are Immutable

Ant properties are set only once. Once a property has a value, a later declaration with the same name does not overwrite the old value.

This can cause confusion if the same project tries to set different `build.dir` values per module:

~~~xml
<property name="build.dir" value="build/core"/>
<property name="build.dir" value="build/web"/>
~~~

The second line does not change the value already set by the first line. Regular properties cannot be used like loop variables to repeatedly change the output directory.

Solutions:

- Use distinct property names per module, such as `core.build.dir` and `web.build.dir`.
- Use `macrodef` with attributes for repeated steps.
- Use child buildfiles with their own `basedir` and local properties.
- Run modules in separate project contexts via `ant` or `subant`.

### 5.4. References Are Not Properties

`Path`, `FileSet`, and certain Ant objects can be registered as references by ID. Reference inheritance across projects is controlled separately from properties.

The `ant` and `subant` tasks have an `inheritRefs` attribute; by default they do not automatically inherit all parent references. When sharing a classpath or resource collection is needed, you can re-declare it in the child or pass the reference via mechanisms supported by Ant.

With multiple modules, declaring `Path` inside each child buildfile is usually easier to understand than sharing a project-wide reference. It lets each module explicitly describe its own actual dependencies.

## 6. Isolating Output Directories Safely

### 6.1. Why Should `build/classes` Not Be Shared?

Suppose two modules both write to:

~~~text
build/classes/
~~~

The `core` module produces `com/example/Config.class`, and the `web` module also has a class at the same path. If both write to one directory, classes can be overwritten or mixed together. Afterward, the classpath no longer clearly reflects which class belongs to which module.

Other outputs can also collide:

- Test reports with identical filenames.
- Auto-generated files with the same names.
- Resource files copied with the same relative paths.
- JAR outputs sharing a filename.
- Stamp files or incremental caches altered by another module.

Each module should own a dedicated build directory.

### 6.2. Per-Module Output Conventions

Example layout:

~~~text
project/
├── build.xml
├── modules/
│   ├── core/
│   │   ├── build.xml
│   │   └── build/
│   │       ├── classes/
│   │       ├── test-classes/
│   │       ├── reports/
│   │       └── generated/
│   ├── service/
│   │   ├── build.xml
│   │   └── build/
│   │       ├── classes/
│   │       ├── test-classes/
│   │       ├── reports/
│   │       └── generated/
│   └── web/
│       ├── build.xml
│       └── build/
│           ├── classes/
│           ├── test-classes/
│           ├── reports/
│           └── generated/
└── dist/
~~~

Modules can all use the relative name `build/classes` because each child project has a different `basedir`. The actual physical paths remain separate.

### 6.3. Defining Outputs Relative to the Module's `basedir`

In each module's buildfile:

~~~xml
<project name="core" default="compile" basedir=".">
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="test.classes.dir" location="${build.dir}/test-classes"/>
    <property name="reports.dir" location="${build.dir}/reports"/>
    <property name="generated.dir" location="${build.dir}/generated"/>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${test.classes.dir}"/>
        <mkdir dir="${reports.dir}"/>
        <mkdir dir="${generated.dir}"/>
    </target>
</project>
~~~

When Ant runs this buildfile with `basedir` set to `modules/core`, outputs are created inside `modules/core/build`. The `service` buildfile has the same structure, yet its outputs reside in `modules/service/build`.

There is no need to use different property names in each module if each module runs in its own project context and does not receive a shared `build.dir` property from the parent.

### 6.4. Separating Compile, Test, and Report Outputs

A module should separate at least:

| Directory | Contents |
|---|---|
| `build/classes` | Compiled production classes |
| `build/test-classes` | Compiled test classes |
| `build/generated` | Generated source code or resources |
| `build/reports` | Test reports, coverage reports, or structured logs |
| `build/tmp` | Intermediate files |
| `dist` | Distribution-ready artifacts, if the module owns its own release |

Separating directories makes cleaning, incremental builds, and artifact inspection more accurate.

### 6.5. Shared Directories Should Only Contain Inputs or Aggregated Results

Certain data can be shared safely:

- Read-only third-party libraries.
- Shared configuration files not modified during the build.
- Scripts or templates used for code generation.
- Completed output artifacts read by other modules.

If outputs need to be aggregated, let each module write into its own directory and then copy or assemble the results into the aggregate directory:

~~~xml
<target name="assemble-distribution" depends="compile-core,compile-service,compile-web">
    <mkdir dir="dist/lib"/>

    <copy file="modules/core/build/core.jar" todir="dist/lib"/>
    <copy file="modules/service/build/service.jar" todir="dist/lib"/>
    <copy file="modules/web/build/web.jar" todir="dist/lib"/>
</target>
~~~

The `dist` directory is the output of the aggregation target. Modules should not simultaneously write directly into `dist` if they can produce colliding filenames or run in parallel.

## 7. Cleaning and Managing Stale Outputs

### 7.1. Clean Only Deletes Outputs Owned by the Module

Inside each module:

~~~xml
<target name="clean">
    <delete dir="${build.dir}"/>
</target>
~~~

The `clean` target only deletes the build directory of the current module. Do not let a child module's `clean` delete a repository-wide shared build directory if other modules also store outputs there.

The root project can orchestrate cleaning:

~~~xml
<target name="clean-core">
    <ant dir="modules/core" target="clean" inheritall="false"/>
</target>

<target name="clean-service" depends="clean-core">
    <ant dir="modules/service" target="clean" inheritall="false"/>
</target>

<target name="clean-web" depends="clean-service">
    <ant dir="modules/web" target="clean" inheritall="false"/>
</target>

<target name="clean-all" depends="clean-web">
    <delete dir="dist"/>
</target>
~~~

Here, each module deletes its own output; the root project deletes the aggregated distribution directory after modules have cleaned.

If modules do not depend on each other, `clean` targets can be organized more simply. Do not run `clean` concurrently with `compile` or `test` on the same directory.

### 7.2. Do Not Let Stale Outputs Mask Dependency Errors

If a build only copies new files without removing old classes, the output directory may still contain classes no longer in source. A subsequent run might compile successfully because old classes still exist, even though current dependencies or sources are no longer valid.

With a clean output layout, `clean` can remove a module's own outputs before rebuilding. For incremental builds, ensure tasks properly handle deleted or renamed files.

Do not use a long-lived shared `classes` directory for multiple modules and rely on manual cleaning to fix collisions.

### 7.3. Avoiding Cleaning the Wrong Directory

Output paths should be normalized and controlled. Avoid having `build.dir` point to the repository root or a directory containing sources.

Safer example:

~~~xml
<property name="build.dir" location="build"/>
<target name="clean">
    <delete dir="${build.dir}"/>
</target>
~~~

Do not set `build.dir` to `"."` or a parent directory containing sources, because `delete` can erase data outside the module's output scope.

## 8. Parallel Builds and Output Contention

Some workflows can run independent modules in parallel to shorten build time. However, do this only when dependencies and outputs are isolated.

Before enabling parallel execution, confirm:

- Modules do not need each other's outputs in the same phase.
- Each module has separate `classes`, `reports`, `generated`, and `tmp` directories.
- No two tasks write the same artifact or manifest file.
- No `clean` target runs concurrently with `compile`.
- Shared caches or directories have proper synchronization.
- Tasks do not mutate a shared input resource.

If two modules both write to `build/classes`, sequential execution can already cause bugs; parallel execution makes issues harder to reproduce.

With `subant`, you can enable the `parallel` attribute in cases where buildfiles are independent. Do not enable it just to make builds faster. Design dependencies and output directories first, and only then consider parallelism.

Example organizing `subant` for independent modules:

~~~xml
<subant target="compile"
        parallel="true"
        failonerror="true"
        inheritall="false">
    <buildpath>
        <fileset dir="modules">
            <include name="commons/build.xml"/>
            <include name="reporting/build.xml"/>
            <include name="notifications/build.xml"/>
        </fileset>
    </buildpath>
</subant>
~~~

This example is safe only if modules do not need each other's outputs and each module manages its own output separately. If `reporting` depends on `commons`, compile `commons` first via a separate target before running the remaining part in parallel.

## 9. Organizing a Complete Multi-Module Build

The following example shows a root project orchestrating three modules with sequential dependencies while each module keeps its own outputs.

### 9.1. Directory Layout

~~~text
project/
├── build.xml
├── modules/
│   ├── core/
│   │   ├── build.xml
│   │   └── src/
│   ├── service/
│   │   ├── build.xml
│   │   └── src/
│   └── web/
│       ├── build.xml
│       └── src/
└── dist/
~~~

### 9.2. Buildfile of the `core` Module

~~~xml
<project name="core" default="compile" basedir=".">
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="src"
               destdir="${classes.dir}"
               includeantruntime="false"/>
        <jar destfile="${build.dir}/core.jar"
             basedir="${classes.dir}"/>
    </target>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>
</project>
~~~

### 9.3. Buildfile of the `service` Module

~~~xml
<project name="service" default="compile" basedir=".">
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="core.classes" value=""/>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="src"
               destdir="${classes.dir}"
               includeantruntime="false">
            <classpath>
                <pathelement location="${core.classes}"/>
            </classpath>
        </javac>
        <jar destfile="${build.dir}/service.jar"
             basedir="${classes.dir}"/>
    </target>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>
</project>
~~~

### 9.4. Buildfile of the `web` Module

~~~xml
<project name="web" default="compile" basedir=".">
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="core.classes" value=""/>
    <property name="service.classes" value=""/>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="src"
               destdir="${classes.dir}"
               includeantruntime="false">
            <classpath>
                <pathelement location="${core.classes}"/>
                <pathelement location="${service.classes}"/>
            </classpath>
        </javac>
        <jar destfile="${build.dir}/web.jar"
             basedir="${classes.dir}"/>
    </target>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>
</project>
~~~

### 9.5. Orchestrating Buildfile in the Root Directory

~~~xml
<project name="multi-module" default="package" basedir=".">
    <property name="root.dir" location="."/>

    <target name="compile-core">
        <ant dir="modules/core"
             antfile="build.xml"
             target="compile"
             inheritall="false"/>
    </target>

    <target name="compile-service" depends="compile-core">
        <ant dir="modules/service"
             antfile="build.xml"
             target="compile"
             inheritall="false">
            <property name="core.classes"
                      value="${root.dir}/modules/core/build/classes"/>
        </ant>
    </target>

    <target name="compile-web" depends="compile-service">
        <ant dir="modules/web"
             antfile="build.xml"
             target="compile"
             inheritall="false">
            <property name="core.classes"
                      value="${root.dir}/modules/core/build/classes"/>
            <property name="service.classes"
                      value="${root.dir}/modules/service/build/classes"/>
        </ant>
    </target>

    <target name="package" depends="compile-web">
        <mkdir dir="dist"/>
        <copy file="modules/core/build/core.jar" todir="dist"/>
        <copy file="modules/service/build/service.jar" todir="dist"/>
        <copy file="modules/web/build/web.jar" todir="dist"/>
    </target>

    <target name="clean-core">
        <ant dir="modules/core" target="clean" inheritall="false"/>
    </target>

    <target name="clean-service" depends="clean-core">
        <ant dir="modules/service" target="clean" inheritall="false"/>
    </target>

    <target name="clean-web" depends="clean-service">
        <ant dir="modules/web" target="clean" inheritall="false"/>
    </target>

    <target name="clean" depends="clean-web">
        <delete dir="dist"/>
    </target>
</project>
~~~

Run:

~~~text
ant package
~~~

The root project orchestrates `compile-core`, `compile-service`, and `compile-web` according to `depends` relationships. Each child project has its own `basedir`, so the `build.dir` property points to that module's build directory. Final JARs are copied into `dist` after all modules have compiled.

The example uses the dependency module's `classes` directory as the classpath. If a module needs to use a JAR artifact instead of raw class files, pass the corresponding JAR path and ensure `compile` runs after that artifact is produced.

## 10. How to Choose Orchestration Tools

| Situation | Recommended approach | Reason |
|---|---|---|
| Target needs another target to run first | `depends` | Ant manages ordering and avoids re-invoking within the same project |
| Multiple branches need `compile` | All `depends` on `compile` | `compile` executes once per project invocation |
| Same task sequence repeated with multiple paths | `macrodef` | Parameterizes logic without creating a new project context |
| Invoke a child buildfile once | `ant` | Each module has its own project and `basedir` |
| Invoke same target across a set of buildfiles | `subant` | Iterates over a declared `buildpath` |
| Re-run a target with a different property context | `antcall`, intentionally | Creates a dedicated target execution; watch out for repeated dependencies |
| Modules depend on each other | Orchestration targets with `depends` | Module order is expressed explicitly |
| Multiple modules produce outputs | Separate outputs per `basedir`/module | Prevents overwriting classes, reports, and artifacts |

## 11. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| `compile` runs multiple times | Using `antcall` in multiple targets to invoke `compile` | Put `compile` into a shared `depends` |
| Target invoked recursively | `antcall` calls back to current target or target chain forms a cycle | Remove the call cycle; use `depends` or `macrodef` |
| Ant reports circular dependency | `depends` graph has a direct or indirect cycle | Redraw relationships and split shared targets |
| Modules run in wrong order | Relying on directory scan order or XML target placement | Declare explicit dependencies in the root project |
| Module uses wrong `build.dir` | Parent passes property with the same name down to child | Use `inheritAll=false` and pass only needed properties |
| Child does not receive required property | `inheritAll` disabled but forgot to pass property | Add nested `property` in `ant`/`subant` |
| Parent cannot read property created by child | Confusing property scope between two projects | Write metadata/artifacts to files and read them back |
| Path or reference missing in child | References are not inherited | Declare `Path` in child or pass reference intentionally |
| Class files overwritten | Multiple modules share `destdir` | Isolate `classes.dir` per module |
| Test reports collide | Multiple modules write the same report name to one directory | Use separate `reports` dirs or module-prefixed report names |
| Clean deletes another module's output | `clean` shares `build.dir` | Each module cleans only the directory it owns |
| Parallel build intermittently succeeds/fails | Two tasks write same file or depend on incomplete output | Isolate outputs and declare dependencies before enabling `parallel` |
| Build succeeds yet uses stale classes | Output retains files from previous builds | Clean own outputs or manage incremental builds properly |

## 12. Best Practices

- Model targets and modules as a directed acyclic dependency graph.
- Use `depends` to express order within the same project.
- Do not invoke a compile target multiple times via `antcall` if normal dependencies suffice.
- Use `macrodef` to reuse parameterized task sequences.
- Use `ant` when invoking a single child buildfile and `subant` when iterating across many buildfiles.
- Do not rely on directory scan order to express inter-module dependencies.
- Set `inheritAll=false` when avoiding parent properties accidentally overwriting child local configuration.
- Explicitly pass properties that the child module genuinely needs.
- Remember that Ant properties are immutable and child properties do not automatically return to the parent.
- Each module owns separate `classes`, `test-classes`, `generated`, `reports`, and `tmp` directories.
- Share only read-only inputs or libraries; do not let multiple modules write to the same output.
- Create aggregate directories such as `dist` in the root project after modules complete.
- Clean only the directory owned by the module.
- Run in parallel only when modules are independent and outputs cannot collide.
- Use artifact names containing module and version to avoid overwrites during aggregation.

## 13. Self-Reviewing Multi-Project Build Architecture

Before putting a multi-module build into CI, ask yourself:

1. Which target is the entry point and which target is the final step?
2. Do `depends` relationships form an acyclic graph?
3. Is any target re-invoked via `antcall` when `depends` could be used?
4. Can any `antcall` chain loop back to the starting target?
5. In what order do modules depend on each other?
6. Does the root project express module dependencies via dedicated targets?
7. Can independent modules be grouped using `subant`?
8. Are properties that need to be passed to children declared explicitly?
9. Does `inheritAll` cause the parent's `build.dir` or `output.dir` property to override the child's?
10. Is a child expecting properties or references to return automatically to the parent?
11. Does each module have dedicated output directories for classes, tests, reports, and generated files?
12. Does the `clean` target delete only outputs owned by that module?
13. Does any parallel task write to the same directory or file?
14. Does the aggregate directory receive artifacts only after modules finish?
15. Can the build run from a clean workspace without relying on stale outputs?

Using `depends` for in-project relationships, `ant` or `subant` for boundaries between buildfiles, and separate output directories per module makes multi-project builds easier to understand. Proper scoping also helps detect dependency cycles early, avoid redundant work, and prevent modules from overwriting one another's results.

## References

- [Apache Ant — Targets and depends](https://ant.apache.org/manual/targets.html)
- [Apache Ant — Ant Task](https://ant.apache.org/manual/Tasks/ant.html)
- [Apache Ant — Subant Task](https://ant.apache.org/manual/Tasks/subant.html)
- [Apache Ant — AntCall Task](https://ant.apache.org/manual/Tasks/antcall.html)
- [Apache Ant — MacroDef Task](https://ant.apache.org/manual/Tasks/macrodef.html)
- [Apache Ant — Property Task](https://ant.apache.org/manual/Tasks/property.html)
