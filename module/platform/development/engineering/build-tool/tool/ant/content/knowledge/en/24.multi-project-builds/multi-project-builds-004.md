# Orchestrating Multiple Subprojects with `subant`

When a Java system is split into multiple subprojects, each project usually has its own `build.xml`. For example, an application might consist of the `core`, `service`, `web`, and `cli` modules. Each module can be compiled or packaged independently, yet the team still needs a way to invoke build steps across the entire system.

Apache Ant provides the `<subant>` task to orchestrate multiple child build files. Instead of writing a separate `<ant>` task for each module, a top-level build file can define a set of subprojects and instruct Ant to run the same target on each project in that set.

`subant` is especially useful when subprojects follow a shared convention, such as all having `clean`, `compile`, `test`, and `package` targets. The root build file can invoke those targets across many modules with a concise configuration.

After this lesson, you can:

- Distinguish `<subant>` from `<ant>` and `<antcall>`.
- Select subprojects using `buildpath`, `fileset`, or `dirset`.
- Invoke a target on each child build file.
- Use `genericantfile` when projects share a build file name other than `build.xml`.
- Pass properties and references from a parent build to child builds.
- Control `inheritall`, `inheritrefs`, and `failonerror`.
- Organize build order across modules with dependency relationships.
- Build a root build file to orchestrate clean, compile, test, and package across multiple projects.

## 1. Why Orchestrate Multiple Subprojects?

A small project may only have a single build file:

```text
hello-app/
├── build.xml
└── src/
```

As the application grows, the team may split the source code into multiple independent modules:

```text
platform/
├── build.xml                 # orchestrating build file
└── modules/
    ├── core/
    │   └── build.xml
    ├── service/
    │   └── build.xml
    ├── web/
    │   └── build.xml
    └── cli/
        └── build.xml
```

Each module can manage its own source code, dependencies, output directories, and targets. For example:

- `core` contains data models and foundational logic.
- `service` uses `core` to provide business operations.
- `web` uses `service` to provide an HTTP interface.
- `cli` uses `core` or `service` to provide a command-line interface.

Without an orchestration task, the root build file must invoke each child build file manually. As the number of modules increases, the list of invocations becomes long and hard to maintain.

`subant` allows declaring the set of subprojects once and executing a target on each project:

```xml
<subant target="compile">
    <fileset dir="modules">
        <include name="*/build.xml" />
    </fileset>
</subant>
```

Ant finds the build files matching the pattern and invokes the `compile` target in each of those build files.

## 2. What Is `subant`?

`<subant>` is a core task of Apache Ant used to run a target across a set of child build projects. This task is designed for systems with multiple build files and can iterate over projects defined by a build path.

Conceptually, `subant` performs the following steps:

1. Reads the declared set of paths or child build files.
2. Determines the build file for each subproject.
3. Initializes a child Ant project for each build file.
4. Passes properties/references according to the inheritance configuration.
5. Invokes the specified target in each child project.
6. Handles errors according to the `failonerror` attribute.

Example:

```xml
<target name="compile-all">
    <subant target="compile">
        <fileset dir="modules">
            <include name="*/build.xml" />
        </fileset>
    </subant>
</target>
```

If the `modules` directory has four build files corresponding to `core`, `service`, `web`, and `cli`, Ant will invoke the `compile` target in each selected child project.

`subant` does not automatically understand module structure or analyze dependencies between modules. It orchestrates build files according to the provided set of paths and order. Determining which module must be built first still needs to be designed in the root build file.

## 3. Distinguishing `subant`, `ant`, and `antcall`

The three tasks have different purposes:

| Task | Scope | How it is used |
|---|---|---|
| `<antcall>` | Invoke another target within the same build project. | Switch to another target in the current build file. |
| `<ant>` | Invoke a specific child build file/project. | Run a target of a single child project. |
| `<subant>` | Invoke a target across multiple child build projects. | Iterate over a build path and run the same target in each project. |

### 3.1. `antcall`: Invoking a Target in the Same Project

```xml
<target name="prepare">
    <echo message="Preparing current project" />
</target>

<target name="package">
    <antcall target="prepare" />
    <echo message="Packaging current project" />
</target>
```

`antcall` creates another target execution within the same build project. It does not look for build files in subdirectories.

### 3.2. `ant`: Invoking a Specific Child Project

```xml
<target name="compile-core">
    <ant antfile="modules/core/build.xml" target="compile" />
</target>
```

The `ant` task is appropriate when the root build file needs to invoke a specific child project or pass dedicated configuration for one invocation.

### 3.3. `subant`: Invoking Multiple Child Projects

```xml
<target name="compile-modules">
    <subant target="compile">
        <fileset dir="modules">
            <include name="*/build.xml" />
        </fileset>
    </subant>
</target>
```

The `subant` task fits when multiple child projects follow the same target convention. It helps avoid repeating many similar `<ant>` tasks.

## 4. Selecting Subprojects with `buildpath`

`buildpath` specifies the directories or build files that `subant` will process. It can be declared using an attribute, a reference, or nested elements.

### 4.1. Using `fileset` to Select Build Files

This is the common approach when each module has a file named `build.xml`:

```xml
<subant target="compile">
    <fileset dir="modules">
        <include name="*/build.xml" />
    </fileset>
</subant>
```

`fileset` selects `build.xml` files located directly inside immediate subdirectories of `modules`.

For example, with the structure:

```text
modules/
├── core/build.xml
├── service/build.xml
├── web/build.xml
└── cli/build.xml
```

the pattern `*/build.xml` selects all four build files.

If you only want to orchestrate a subset of modules, you can list specific patterns:

```xml
<subant target="test">
    <fileset dir="modules">
        <include name="core/build.xml" />
        <include name="service/build.xml" />
    </fileset>
</subant>
```

Or exclude a module from the selected set:

```xml
<subant target="package">
    <fileset dir="modules">
        <include name="*/build.xml" />
        <exclude name="experimental/build.xml" />
    </fileset>
</subant>
```

Patterns are evaluated relative to the FileSet's `dir` directory. If the module structure has multiple levels, adjust the `include` pattern accordingly, such as `**/build.xml`.

### 4.2. Using `dirset` to Select Project Directories

If all child projects have a build file with the default name `build.xml`, you can select the directories using `dirset`:

```xml
<subant target="compile">
    <dirset dir="modules">
        <include name="core" />
        <include name="service" />
        <include name="web" />
    </dirset>
</subant>
```

Each selected directory is treated as a subproject. Ant looks for the build file by the name specified in `genericantfile`, which defaults to `build.xml`.

`dirset` is suited when you want to describe a set of module directories. `fileset` is suited when you want to select each build file directly, especially when build files have different names or sit at non-uniform locations.

### 4.3. Using Nested `buildpath`

You can explicitly declare each location using path elements:

```xml
<subant target="clean">
    <buildpath>
        <pathelement location="modules/core" />
        <pathelement location="modules/service" />
        <pathelement location="modules/web" />
    </buildpath>
</subant>
```

Each path element here is a directory containing a child build file. Explicit declaration is useful when there is a fixed set of modules and order must be controlled.

### 4.4. Using `buildpathref`

If multiple targets share the same set of modules, you can declare a path once with `id` and reference it:

```xml
<path id="all.modules">
    <pathelement location="modules/core" />
    <pathelement location="modules/service" />
    <pathelement location="modules/web" />
</path>

<target name="clean-all">
    <subant target="clean" buildpathref="all.modules" />
</target>

<target name="compile-all">
    <subant target="compile" buildpathref="all.modules" />
</target>
```

`buildpathref` points to a previously declared path. This keeps the set of subprojects consistent across targets and avoids duplicating the directory list.

## 5. `genericantfile` and Subproject Build File Names

By default, when the build path contains directories, `subant` looks for a build file named `build.xml` in each directory. If modules share a different name, it can be specified with `genericantfile`.

For example, each module has a file `module-build.xml`:

```text
modules/
├── core/module-build.xml
├── service/module-build.xml
└── web/module-build.xml
```

Root build file:

```xml
<subant target="compile" genericantfile="module-build.xml">
    <dirset dir="modules">
        <include name="core" />
        <include name="service" />
        <include name="web" />
    </dirset>
</subant>
```

`genericantfile` is the shared build file name relative to each subproject directory. If each module has its own build file selected directly by a FileSet, you can let `subant` process the selected build file paths.

Distinguish:

- **Build path consists of directories:** Ant needs a build file name to look up inside each directory; defaults to `build.xml`, changeable via `genericantfile`.
- **Build path consists of build files:** A FileSet can directly select each file to run.

Do not specify a `genericantfile` that does not match the directory layout. If Ant cannot find the file, check the build path and file name before investigating targets inside.

## 6. Invoking Targets in Child Projects

The `target` attribute specifies the target to be invoked in each child project:

```xml
<subant target="test" failonerror="true">
    <fileset dir="modules">
        <include name="*/build.xml" />
    </fileset>
</subant>
```

Each child build file needs a matching target or an appropriate default target if you omit `target`. For a multi-module build convention, standardize basic targets such as:

```text
clean
init
compile
test
package
```

Example child build file:

```xml
<project name="core" default="package" basedir=".">
    <property name="src.dir" location="src/main/java" />
    <property name="build.dir" location="build" />
    <property name="classes.dir" location="${build.dir}/classes" />

    <target name="clean">
        <delete dir="${build.dir}" />
    </target>

    <target name="init">
        <mkdir dir="${classes.dir}" />
    </target>

    <target name="compile" depends="init">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false" />
    </target>

    <target name="package" depends="compile">
        <jar destfile="${build.dir}/core.jar"
             basedir="${classes.dir}" />
    </target>
</project>
```

The root build file can invoke the `package` target across all modules:

```xml
<target name="package-all">
    <subant target="package">
        <fileset dir="modules">
            <include name="*/build.xml" />
        </fileset>
    </subant>
</target>
```

Each child project handles internal dependencies in its own build file. `subant` is only responsible for invoking the selected target across projects in the set.

## 7. Passing Properties from Parent Build to Child Builds

The root build file often holds shared values such as release version, Java level, build environment, or output directory. `subant` can pass properties down to child projects.

Example root build file:

```xml
<project name="platform-build" default="compile-all">
    <property name="release.version" value="1.0.0" />
    <property name="java.release" value="17" />

    <target name="compile-all">
        <subant target="compile">
            <property name="release.version" value="${release.version}" />
            <property name="java.release" value="${java.release}" />
            <fileset dir="modules">
                <include name="*/build.xml" />
            </fileset>
        </subant>
    </target>
</project>
```

In the child project, the passed properties can be used:

```xml
<project name="core" default="compile">
    <property name="release.version" value="dev" />
    <property name="java.release" value="17" />

    <target name="compile">
        <echo message="Building ${ant.project.name} version ${release.version}" />
        <javac srcdir="src/main/java"
               destdir="build/classes"
               release="${java.release}"
               includeantruntime="false" />
    </target>
</project>
```

Properties passed into the child project already exist before default declarations with the same name in the child project are processed. Because regular Ant properties are immutable, the value passed from the parent is retained.

### 7.1. Passing Properties via Command Line

You can pass a value to the parent build:

```bash
ant -Drelease.version=2.3.0 -Djava.release=17 compile-all
```

The parent build passes those values down to child builds using nested `<property>`. This is useful when CI needs to ensure all modules use the same version and Java level.

### 7.2. `inheritall`

The `inheritall` attribute controls passing properties from the parent project to the child project.

```xml
<subant target="compile" inheritall="true">
    <fileset dir="modules">
        <include name="*/build.xml" />
    </fileset>
</subant>
```

`inheritall` defaults to `true`. When enabled, properties of the parent project are passed to the child project. When set to `false`, inheritance of regular properties is restricted; user properties passed from the command line still follow their own inheritance rules. If a child project needs specific values, they can be passed explicitly using nested `<property>`.

Example actively restricting properties:

```xml
<subant target="compile" inheritall="false">
    <property name="release.version" value="${release.version}" />
    <property name="java.release" value="${java.release}" />
    <fileset dir="modules">
        <include name="*/build.xml" />
    </fileset>
</subant>
```

When using `inheritall="false"`, the child build file receives explicitly passed properties and user properties according to Ant rules. This reduces implicit dependency on the entire parent build configuration.

### 7.3. Properties Redeclared in Child Projects

Ant properties cannot be overridden once set. Therefore, if the parent build passes `release.version=2.3.0`, a default declaration `release.version=dev` in the child project does not replace that value.

This is a useful way for a child project to have default values when run standalone while receiving shared values when built from the parent project.

## 8. Passing References and `inheritrefs`

Besides properties, Ant has references such as `path`, `fileset`, `mapper`, or datatypes with an `id`. Passing references from the parent project to child projects can be controlled using `inheritrefs`.

By default, `inheritrefs` is `false`. If you want child projects to receive references from the parent project, enable it:

```xml
<path id="shared.tools.classpath">
    <pathelement location="tools/shared.jar" />
</path>

<subant target="compile" inheritrefs="true">
    <fileset dir="modules">
        <include name="*/build.xml" />
    </fileset>
</subant>
```

In the child project, the reference can be used by ID if it was passed and the datatype can be shared/copied by Ant's reference mechanism:

```xml
<target name="compile">
    <javac srcdir="src/main/java" destdir="build/classes">
        <classpath refid="shared.tools.classpath" />
    </javac>
</target>
```

Do not enable `inheritrefs` mechanically. References may carry state or contain paths dependent on the parent project's directory. When a child project shares an ID with its own reference, collisions or confusing results can occur.

For classpath configuration, it is usually easier to maintain if each child project constructs its own references from its own libraries and directories. Pass references only when a resource is truly shared and its paths make sense for all child projects.

## 9. Controlling Errors with `failonerror`

`failonerror` determines what happens when a child build fails.

By default, `failonerror="true"`. If a child project cannot run the target or the target returns an error, the `subant` task reports an error and the parent build fails.

```xml
<subant target="test" failonerror="true">
    <fileset dir="modules">
        <include name="*/build.xml" />
    </fileset>
</subant>
```

This is usually the right choice for integration builds: if a required module fails to compile or fails tests, the entire build must be marked as failed.

You can set `failonerror="false"` so the entire process does not stop when one child project errors:

```xml
<subant target="test" failonerror="false">
    <fileset dir="modules">
        <include name="*/build.xml" />
    </fileset>
</subant>
```

This mode can be useful when you want to continue running other modules to gather more results. However, there must be a clear way to aggregate and surface failures; otherwise, the parent build may finish without users noticing that a module failed.

For release builds, it is normally best to keep `failonerror="true"` so you do not produce an aggregated artifact from an incomplete set of modules.

## 10. Base Directory of Child Projects

Each build file can have a `basedir` attribute on its `<project>` element. When invoked from `subant`, the child project's base directory affects how relative paths are resolved inside that build file.

Example:

```xml
<project name="core" default="compile" basedir=".">
    <property name="src.dir" location="src/main/java" />
    <property name="build.dir" location="build" />
</project>
```

By default, `subant` uses the directory containing the child build file as the base for that project. The `useNativeBasedir="true"` attribute allows using the `basedir` declared in the child build file itself:

```xml
<subant target="compile" useNativeBasedir="true">
    <fileset dir="modules">
        <include name="*/build.xml" />
    </fileset>
</subant>
```

This attribute is useful when a child build file sits in one directory but intentionally uses a different base directory. Without that need, keeping the default resolution helps each module operate relatively independently of where it is invoked from.

When paths in a child project are wrong only when run from the parent build, check `basedir`, the actual location of the build file, and `useNativeBasedir`.

## 11. Execution Order of Child Projects

`subant` processes entries in the build path in the order provided. It does not automatically analyze module dependency relationships to sort by a dependency graph.

Suppose:

```text
web --> service --> core
```

If `service`'s `compile` target needs the JAR produced by `core`, then `core` must be processed before `service`. Similarly, `web` needs `service` first.

You can declare the build path order explicitly:

```xml
<subant target="package">
    <buildpath>
        <pathelement location="modules/core" />
        <pathelement location="modules/service" />
        <pathelement location="modules/web" />
    </buildpath>
</subant>
```

Do not rely on arbitrary file traversal order or the order returned by the filesystem. If order matters, declare the path explicitly.

### 11.1. Dependencies Between Modules Should Be Expressed Explicitly

There are two common ways to organize this:

1. The parent build invokes groups of modules in dependency order.
2. Each module resolves dependency artifacts itself from a repository or from a stable output location.

Example of invoking sequentially by group:

```xml
<target name="package-core">
    <subant target="package">
        <dirset dir="modules">
            <include name="core" />
        </dirset>
    </subant>
</target>

<target name="package-services" depends="package-core">
    <subant target="package">
        <dirset dir="modules">
            <include name="service" />
        </dirset>
    </subant>
</target>

<target name="package-web" depends="package-services">
    <subant target="package">
        <dirset dir="modules">
            <include name="web" />
        </dirset>
    </subant>
</target>
```

For large systems, manage module dependencies with a clear convention or an appropriate build/dependency management tool. `subant` is a target orchestrator, not a replacement for a dependency manager.

### 11.2. Avoiding Dependency Cycles

If `core` requires `service` while `service` also requires `core`, the dependency structure has a cycle. Changing `subant` ordering will not solve this architectural issue.

Identify foundational modules and dependent modules in a unidirectional manner. When a cycle is detected, consider extracting an interface or shared module so modules do not directly depend on each other.

## 12. Orchestrating Common Targets

The root build file typically provides aggregate targets such as `clean-all`, `compile-all`, `test-all`, and `package-all`.

Example:

```xml
<project name="platform" default="compile-all" basedir=".">
    <property name="modules.dir" location="modules" />

    <target name="clean-all">
        <subant target="clean" failonerror="true">
            <fileset dir="${modules.dir}">
                <include name="*/build.xml" />
            </fileset>
        </subant>
    </target>

    <target name="compile-all">
        <subant target="compile" failonerror="true">
            <fileset dir="${modules.dir}">
                <include name="*/build.xml" />
            </fileset>
        </subant>
    </target>

    <target name="test-all">
        <subant target="test" failonerror="true">
            <fileset dir="${modules.dir}">
                <include name="*/build.xml" />
            </fileset>
        </subant>
    </target>

    <target name="package-all">
        <subant target="package" failonerror="true">
            <fileset dir="${modules.dir}">
                <include name="*/build.xml" />
            </fileset>
        </subant>
    </target>
</project>
```

In this example, all selected modules must provide the corresponding targets. If a module lacks a `test` target, invoking `test-all` may fail. Different FileSets can be used to select the group of modules appropriate for each operation.

## 13. Combining `subant` with `buildpathref`

To avoid repeating FileSets across multiple targets, you can declare one reference containing the list of subprojects:

```xml
<path id="module.buildpath">
    <pathelement location="modules/core" />
    <pathelement location="modules/service" />
    <pathelement location="modules/web" />
</path>

<target name="clean-all">
    <subant target="clean" buildpathref="module.buildpath" />
</target>

<target name="compile-all">
    <subant target="compile" buildpathref="module.buildpath" />
</target>

<target name="test-all">
    <subant target="test" buildpathref="module.buildpath" />
</target>
```

The path is defined once, and targets reuse it via `buildpathref`. The order of `pathelement` entries also determines module invocation order, so order can be controlled by arranging the elements.

If you need to select modules dynamically by pattern, FileSet or DirSet is usually more flexible than a statically listed path.

## 14. Using `genericantfile` with Modules Sharing a Common Structure

Some repositories organize child build files under names like `ant/build.xml` or `module-build.xml`. If modules follow the same convention, `genericantfile` helps invoke them without listing each file individually.

Example:

```text
modules/
├── core/
│   └── ant/module-build.xml
├── service/
│   └── ant/module-build.xml
└── web/
    └── ant/module-build.xml
```

When the build path points to module directories, you can use:

```xml
<subant target="compile" genericantfile="ant/module-build.xml">
    <dirset dir="modules">
        <include name="core" />
        <include name="service" />
        <include name="web" />
    </dirset>
</subant>
```

`genericantfile` is resolved relative to each subproject directory. This works well when the module structure is uniform.

If child build files have different names or locations, use a FileSet to select the build files directly instead of forcing them into a generic path.

## 15. Orchestrating Multi-Project Builds by Target Convention

For `subant` to be effective, child build files should have a consistent target interface. For example:

| Standard target | Child project responsibility |
|---|---|
| `clean` | Delete regenerable outputs owned by the module. |
| `init` | Create output directories and prepare local configuration. |
| `compile` | Compile module source code. |
| `test` | Run module tests. |
| `package` | Create JAR/WAR or module artifact. |
| `javadoc` | Generate API documentation if the module has a public API. |

The root build file does not need to know the details of each `javac` or `jar` command inside a module. It only needs to know the standard targets the module provides.

This is a form of contract between parent and child builds. When a module does not follow the contract, decide explicitly: exclude that module from the target group, add a compatible target, or split orchestration groups.

## 16. Complete Example: Building Multiple Modules in Order

Suppose the system has three modules:

```text
multi-project/
├── build.xml
└── modules/
    ├── core/
    │   ├── build.xml
    │   └── src/main/java/
    ├── service/
    │   ├── build.xml
    │   └── src/main/java/
    └── web/
        ├── build.xml
        └── src/main/java/
```

Dependency relationship:

```text
core
  |
  v
service
  |
  v
web
```

Root build file:

```xml
<project name="multi-project" default="package-all" basedir=".">
    <property name="modules.dir" location="modules" />
    <property name="release.version" value="1.0.0" />
    <property name="java.release" value="17" />

    <target name="clean-all">
        <subant target="clean" failonerror="true">
            <buildpath>
                <pathelement location="${modules.dir}/core" />
                <pathelement location="${modules.dir}/service" />
                <pathelement location="${modules.dir}/web" />
            </buildpath>
        </subant>
    </target>

    <target name="compile-core">
        <subant target="compile" genericantfile="build.xml"
                failonerror="true">
            <buildpath>
                <pathelement location="${modules.dir}/core" />
            </buildpath>
            <property name="release.version" value="${release.version}" />
            <property name="java.release" value="${java.release}" />
        </subant>
    </target>

    <target name="compile-service" depends="compile-core">
        <subant target="compile" genericantfile="build.xml"
                failonerror="true">
            <buildpath>
                <pathelement location="${modules.dir}/service" />
            </buildpath>
            <property name="release.version" value="${release.version}" />
            <property name="java.release" value="${java.release}" />
        </subant>
    </target>

    <target name="compile-web" depends="compile-service">
        <subant target="compile" genericantfile="build.xml"
                failonerror="true">
            <buildpath>
                <pathelement location="${modules.dir}/web" />
            </buildpath>
            <property name="release.version" value="${release.version}" />
            <property name="java.release" value="${java.release}" />
        </subant>
    </target>

    <target name="package-all" depends="compile-web">
        <subant target="package" genericantfile="build.xml"
                failonerror="true">
            <buildpath>
                <pathelement location="${modules.dir}/core" />
                <pathelement location="${modules.dir}/service" />
                <pathelement location="${modules.dir}/web" />
            </buildpath>
            <property name="release.version" value="${release.version}" />
        </subant>
    </target>
</project>
```

In this example, the parent build splits compilation into three targets to express dependency relationships. `compile-core` runs before `compile-service`, then `compile-web`. After all modules are compiled, `package-all` invokes the `package` target on each module.

If a child build file uses `basedir="."` and sits in the module directory, relative paths like `src/main/java` resolve from the module directory. If the child build file sits elsewhere or uses its own `basedir`, consider `useNativeBasedir`.

The example assumes the `service` and `web` build files have an appropriate way to obtain artifacts of their dependent modules. In a real system, inter-module dependencies may be resolved via a local repository, Ivy, a shared output path, or a build mechanism chosen by the team. `subant` only ensures targets are invoked in the order described by the parent build.

## 17. Common Errors When Using `subant`

| Symptom | Possible cause | Resolution |
|---|---|---|
| Ant cannot find child build file | `buildpath`, `fileset`, or `genericantfile` does not match directory layout. | Check actual paths and build file names. |
| Target does not exist in a module | Child build files do not follow the same target convention. | Standardize targets or split modules into separate orchestration groups. |
| Child project does not receive desired property | `inheritall` is disabled or property is not passed explicitly. | Check `inheritall` and add nested `<property>`. |
| Reference missing in child project | `inheritrefs` defaults to false. | Enable `inheritrefs` intentionally or create local references in the child project. |
| Relative paths are wrong | Child project's `basedir` differs from expectations. | Check build file location and `useNativeBasedir`. |
| One module failure stops the whole build | `failonerror` defaults to true. | Keep default if module is required; use false only when an explicit error-aggregation workflow exists. |
| Dependent module not yet built | Build path order does not reflect dependencies. | Declare explicit order or split targets by dependency graph. |
| Build results vary across machines | Relying on directory traversal order, environment properties, or absolute paths. | Declare build path and properties explicitly, standardize environment. |
| Module unexpectedly built repeatedly | Same module invoked via multiple targets or multiple `subant` calls. | Review target dependencies and each step's build path set. |
| Child module cannot find another module's JAR | `subant` does not manage artifact dependencies itself. | Configure classpath or a dependency manager such as Ivy. |

## 18. When to Use `subant` and When to Use Other Tasks

`subant` fits when multiple build projects have a similar structure and need to run the same target across that set of projects.

| Situation | Approach to consider |
|---|---|
| Invoke a target in the same build file | `<antcall>` or `depends` dependencies between targets. |
| Invoke a specific child build file | `<ant>`. |
| Invoke the same target across many build files | `<subant>`. |
| Manage library dependencies between modules | Ivy or an appropriate dependency manager. |
| Orchestrate a complex module graph with many relationships | Design root targets following the dependency graph, or consider a build system with dedicated multi-project support. |

Do not use `subant` just to replace a `depends` target within the same project. It creates separate child projects and introduces separate property/reference passing, basedir, and execution result rules.

## 19. Hands-On Exercise

Create the following structure:

```text
subant-lab/
├── build.xml
└── modules/
    ├── core/
    │   └── build.xml
    ├── service/
    │   └── build.xml
    └── web/
        └── build.xml
```

In each child project, declare `clean`, `compile`, and `package` targets. Each module can use its own `build` directory.

Write the root build file to:

1. Declare properties `modules.dir`, `release.version`, and `java.release`.
2. Create a `clean-all` target using `subant` to invoke `clean` across all three modules.
3. Create a `compile-all` target invoking `compile` on the modules in the order `core`, `service`, `web`.
4. Pass `release.version` and `java.release` down to child projects.
5. Try `inheritall="false"` and pass only the required properties.
6. Create a `package-all` target invoking `package` on each module.
7. Try using `buildpathref` to reuse the module list.
8. Try using `fileset` to select build files and `dirset` to select project directories.
9. Temporarily rename one build file to observe the build-file lookup error.
10. Create a child target that intentionally fails to compare `failonerror="true"` and `false`.

Example orchestration target:

```xml
<path id="module.buildpath">
    <pathelement location="modules/core" />
    <pathelement location="modules/service" />
    <pathelement location="modules/web" />
</path>

<target name="compile-all">
    <subant target="compile"
            buildpathref="module.buildpath"
            failonerror="true"
            inheritall="false">
        <property name="release.version" value="${release.version}" />
        <property name="java.release" value="${java.release}" />
    </subant>
</target>
```

Run:

```bash
ant clean-all
ant -Drelease.version=2.0.0 -Djava.release=17 compile-all
ant -Drelease.version=2.0.0 package-all
```

Observe the log to determine the order in which child projects are invoked. Then reverse the path order and compare the results. If a module depends on another module's artifact, ensure the required artifact has already been built or retrieved from a dependency repository before compiling the dependent module.

### Self-Check Questions

1. What problem does `<subant>` solve in a system with multiple build files?
2. What is the difference between `<ant>` and `<subant>`?
3. When should you use `fileset`, and when should you use `dirset`?
4. What is `genericantfile` used for?
5. What benefit does `buildpathref` provide?
6. Does `inheritall` default to `true` or `false`?
7. Does `inheritrefs` default to `true` or `false`?
8. What risk can `failonerror="false"` introduce to an aggregated build?
9. Does `subant` automatically sort modules by dependencies?
10. How does `useNativeBasedir` affect how the base directory is determined?

### Suggested Answers

- `subant` invokes the same target across a set of child build projects defined by a build path.
- `ant` invokes one child project; `subant` iterates over multiple child projects.
- `fileset` selects build files directly; `dirset` selects module directories containing a build file with the default name or `genericantfile`.
- `genericantfile` specifies a shared build file name inside subproject directories.
- `buildpathref` allows multiple targets to reuse a single declared path.
- `inheritall` defaults to `true`.
- `inheritrefs` defaults to `false`.
- The parent build may continue despite a module failing, making the aggregated result incomplete if errors are not explicitly collected.
- No. `subant` follows build path order; the parent build must specify the required order.
- When `useNativeBasedir` is enabled, Ant uses the `basedir` declared in the child build file instead of defaulting to the directory containing the build file.

## Conclusion

`<subant>` is Ant's core task for orchestrating the same target across multiple child build projects. Use `fileset` when selecting build files, `dirset` or `buildpath` when selecting project directories, `genericantfile` when modules share a build file name, and `buildpathref` when reusing module lists. The `inheritall`, `inheritrefs`, `failonerror`, and `useNativeBasedir` attributes determine how child projects receive configuration, handle failures, and resolve paths. Declare module order according to dependencies explicitly, because `subant` orchestrates invocations but does not infer a dependency graph among child projects.
