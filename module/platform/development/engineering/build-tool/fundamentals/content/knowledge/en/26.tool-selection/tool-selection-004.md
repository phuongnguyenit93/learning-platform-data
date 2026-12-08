# Ant: Targets and Explicit Build Process Organization

Apache Ant is an XML-based build tool. Developers describe work using **tasks** and organize them into **targets**. Each target represents a step or goal in the workflow, such as creating directories, compiling Java, running tests, packaging a JAR, or building a distribution. Targets can declare dependency relationships using the **depends** attribute, letting Ant know which targets must run before others.

Ant uses an explicit, procedural style: the build file author specifies the exact operations to execute and their ordering relationships. This approach suits teams that need fine-grained control over the build workflow, integration with legacy systems, or maintenance of stable XML build scripts.

To organize builds well, you need to understand the structure of **build.xml**, projects, properties, tasks, targets, the target dependency graph, classpaths, and configuration reuse mechanisms. A clear build file lets readers tell which command runs which steps, why targets execute, and how to extend the workflow without creating hard-to-trace dependency chains.

## 1. Ant organizes builds with project, target, and task

An Ant build file typically follows this structure:

~~~xml
<project name="sample-app" default="build" basedir=".">
    <property name="src.dir" location="src/main/java"/>

    <target name="compile">
        <mkdir dir="build/classes"/>
        <javac srcdir="${src.dir}" destdir="build/classes"/>
    </target>

    <target name="build" depends="compile">
        <jar destfile="build/sample-app.jar" basedir="build/classes"/>
    </target>
</project>
~~~

Three primary concepts:

- **Project** is the root element of the build file. It specifies the name, base directory, and default target.
- **Target** is a named goal that can contain tasks and declare dependencies on other targets.
- **Task** is a concrete operation, such as `mkdir`, `javac`, `copy`, `delete`, `jar`, or `junit`.

When running target `build`, Ant executes target `compile` first because `build` declares `depends="compile"`. Afterward, Ant executes the tasks inside target `build` in the order written in the XML.

This can be visualized as:

~~~text
build
  |
  v
compile
  |
  +--> mkdir
  |
  +--> javac
  |
  v
jar
~~~

The diagram illustrates the relationships in the example. In practice, target `build` depends on `compile` and contains the `jar` task; tasks within a target execute sequentially in declaration order.

## 2. The build.xml build file

The standard default filename is **build.xml**. When running Ant from a directory containing this file, Ant locates and uses it automatically.

Example structure:

~~~text
sample-app/
├── build.xml
├── build.properties
├── lib/
│   ├── runtime/
│   └── test/
├── src/
│   ├── main/
│   │   └── java/
│   └── test/
│       └── java/
└── build/
~~~

Another build file can be specified using the `-f` option:

~~~bash
ant -f build-ci.xml build
~~~

A build file can contain many targets, but targets should be split along clear responsibilities. Avoid putting the entire workflow inside one massive target because it becomes hard to run individual steps, diagnose errors, and reuse logic.

### Project name, basedir, and default

Example:

~~~xml
<project
    name="sample-app"
    default="build"
    basedir=".">
    ...
</project>
~~~

- `name` is the Ant project name, usable in logs and property expressions.
- `default` is the target executed when the user invokes `ant` without specifying a target.
- `basedir` is the root directory for resolving relative paths in the build file.

If `default="build"`, running:

~~~bash
ant
~~~

runs the `build` target in the default build file.

If the default target does not exist or the build file has syntax errors, Ant reports an error before executing build steps.

## 3. Target as the unit of workflow organization

A target has a name and usually represents a meaningful step in the build:

~~~xml
<target name="clean">
    <delete dir="build"/>
</target>

<target name="compile">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java" destdir="build/classes"/>
</target>

<target name="package" depends="compile">
    <jar destfile="build/sample-app.jar" basedir="build/classes"/>
</target>
~~~

A target can:

- Contain one or more tasks.
- Depend on other targets via `depends`.
- Execute conditionally via `if` or `unless`.
- Have a `description` shown in project help.
- Be invoked directly from the command line or by another target.

A target does not necessarily correspond to a single file or class. It represents a logical goal such as `clean`, `compile`, `test`, `package`, or `deploy`.

### Tasks run in declaration order

Inside a target, Ant executes tasks from top to bottom:

~~~xml
<target name="prepare">
    <delete dir="build/tmp"/>
    <mkdir dir="build/tmp"/>
    <copy todir="build/tmp">
        <fileset dir="src/config"/>
    </copy>
</target>
~~~

Here, Ant deletes the temporary directory, recreates it, and then copies the configuration files. Reversing the order would cause `delete` to wipe out the files just copied.

Therefore, task ordering within a target is part of the build logic and must be written deliberately.

## 4. depends and ordering between targets

The `depends` attribute declares which targets must execute before the current target.

Example:

~~~xml
<target name="init">
    <mkdir dir="build/classes"/>
</target>

<target name="compile" depends="init">
    <javac
        srcdir="src/main/java"
        destdir="build/classes"
        includeantruntime="false"/>
</target>

<target name="package" depends="compile">
    <jar
        destfile="build/sample-app.jar"
        basedir="build/classes"/>
</target>
~~~

When running:

~~~bash
ant package
~~~

Ant executes `init`, then `compile`, and finally `package`.

Multiple dependencies can be declared:

~~~xml
<target name="verify" depends="compile,compile-tests,test"/>
~~~

The `depends` list is comma-separated. Ant resolves dependencies before the current target; the declaration order in the list is respected when ordering prerequisites.

### Shared targets run only once per invocation

Suppose:

~~~xml
<target name="init">
    <mkdir dir="build"/>
</target>

<target name="compile" depends="init">
    ...
</target>

<target name="test" depends="init">
    ...
</target>

<target name="build" depends="compile,test">
    ...
</target>
~~~

When running `build`, target `init` is a dependency of both `compile` and `test` but executes only once within the same Ant invocation.

This prevents the target dependency graph from repeatedly executing shared setup targets.

### depends is not a function call

`depends` describes relationships in the target graph. It does not pass per-call arguments to a target and does not create a new project context.

If a target needs multiple configuration variants, use properties, conditional targets, or split build files by responsibility. Avoid nested `antcall` chains just to change a few values.

## 5. Target graph and how Ant executes builds

Targets form a directed graph. The requested target is the entry point; Ant traverses `depends` relationships to find the targets to run.

Example:

~~~text
                 build
                /     \
               v       v
          compile     test
              |         |
              v         v
             init   compile-tests
                         |
                         v
                      compile
~~~

In this example:

- `build` requires `compile` and `test`.
- `compile` requires `init`.
- `test` requires `compile-tests`.
- `compile-tests` requires `compile`.
- `init` is a shared target and runs only once.

Ant must execute prerequisite targets before the target that requires them. A target neither invoked directly nor depended upon by another target will not run automatically.

### Dependency cycles

Target dependencies must form a graph that can be topologically ordered. If A depends on B and B depends on A, Ant cannot determine a valid order.

Invalid example:

~~~xml
<target name="compile" depends="package"/>
<target name="package" depends="compile"/>
~~~

When a cycle exists, Ant reports a circular dependency error or equivalent message. Separate preparation, compilation, and packaging into a one-way flow.

A common structure:

~~~text
init -> compile -> test -> package -> dist
~~~

Arrows indicate prerequisites executed before the target that requires them.

## 6. Default target and invoking targets from the command line

If a build file declares:

~~~xml
<project name="sample-app" default="build">
~~~

then:

~~~bash
ant
~~~

runs target `build`.

You can specify one target:

~~~bash
ant compile
~~~

Or multiple targets:

~~~bash
ant clean build
~~~

When multiple targets are specified on the command line, Ant executes them in the requested order. In the `clean build` example, `clean` runs first, followed by `build` and its dependencies.

Multiple targets can be invoked together:

~~~bash
ant clean test package
~~~

Keep in mind that each requested target still has its own dependencies. A target already executed in the same invocation will not re-execute merely because it appears again via another requested target.

### Viewing available targets

~~~bash
ant -p
~~~

or:

~~~bash
ant -projecthelp
~~~

Targets with appropriate `description` attributes are displayed in project help. Therefore, add descriptions to public targets such as `clean`, `compile`, `test`, `package`, `dist`, and `deploy`.

## 7. Properties: configuring builds with named values

Properties let you define named values and reuse them across the build file.

Example:

~~~xml
<property name="src.dir" location="src/main/java"/>
<property name="build.dir" location="build"/>
<property name="classes.dir" location="${build.dir}/classes"/>
<property name="jar.name" value="sample-app.jar"/>
~~~

Using properties:

~~~xml
<target name="compile">
    <mkdir dir="${classes.dir}"/>
    <javac
        srcdir="${src.dir}"
        destdir="${classes.dir}"
        includeantruntime="false"/>
</target>
~~~

Properties prevent duplicated paths and allow changing settings in one place.

### Properties are generally immutable

In Ant, ordinary properties are set once. Once a property has a value, subsequent `<property>` tasks do not overwrite it.

Example:

~~~xml
<property name="build.mode" value="development"/>
<property name="build.mode" value="production"/>
~~~

The final value remains `development` because the property was already set first.

This is an important characteristic when combining command-line properties, property files, and build scripts.

### Passing properties from the command line

~~~bash
ant -Dbuild.version=2.3.0 package
~~~

In the build file:

~~~xml
<property name="build.version" value="1.0.0"/>

<target name="package">
    <jar destfile="build/sample-app-${build.version}.jar"
         basedir="build/classes"/>
</target>
~~~

Properties passed with `-D` are user properties and take precedence over ordinary properties in the build file. Thus, someone running the build can choose a version without editing the XML.

### Loading property files

~~~xml
<property file="build.properties"/>
~~~

Example `build.properties`:

~~~properties
java.release=17
build.version=1.2.0
app.main.class=com.example.app.Main
~~~

Combining them:

~~~xml
<property file="build.properties"/>
<property name="build.dir" location="build"/>
~~~

Separate environment configuration from target logic if multiple environments require different values.

## 8. Property files and environment-specific configuration

A build can have multiple configuration files:

~~~text
build.properties
config/
├── dev.properties
├── test.properties
└── production.properties
~~~

You can select a file via the command line:

~~~bash
ant -Denv=test -Dconfig.file=config/test.properties build
~~~

In the build file:

~~~xml
<property file="build.properties"/>
<property name="config.file" value="config/dev.properties"/>
<property file="${config.file}"/>
~~~

Because properties in Ant generally cannot be overwritten once set, pay close attention to file load order and command-line properties. `-D` properties supply values before the build file is processed.

The example above is a simple organizational pattern. For configurations containing secrets, never commit passwords or tokens into properties files. Retrieve sensitive values from a secret store or CI environment and avoid printing them to logs.

## 9. Conditional targets: if and unless

Targets can run conditionally based on whether a property exists.

Example:

~~~xml
<target name="publish" depends="package" if="release.enabled">
    <echo message="Publishing release artifact"/>
</target>
~~~

The `publish` target executes its tasks only when the `release.enabled` property has been set.

You can use `unless` to run when a property is not set:

~~~xml
<target name="test" depends="compile-tests" unless="skip.tests">
    <echo message="Running tests"/>
    ...
</target>
~~~

Running with:

~~~bash
ant -Dskip.tests=true build
~~~

skips the tasks inside the `test` target.

### Basic if/unless checks property existence

With basic `if` and `unless` attribute syntax, Ant checks whether the property is set—it does not evaluate strings `"true"` or `"false"` as boolean expressions.

Example:

~~~bash
ant -Dskip.tests=false build
~~~

The `skip.tests` property is still set, so a target with `unless="skip.tests"` is still skipped.

To express complex conditions, use the `<condition>` task to set properties conditionally or use Ant's modern condition syntaxes. Clearly distinguish a property's value from whether the property is set.

### Dependencies still run before the target condition is evaluated

If a target has `depends`, dependency targets run before Ant evaluates the `if`/`unless` condition of the current target.

Example:

~~~xml
<target name="test" depends="compile-tests" unless="skip.tests">
    <junit .../>
</target>
~~~

When `skip.tests` is set, `compile-tests` can still run because it is a dependency of `test`; only the tasks inside `test` are skipped.

If you want to skip test compilation as well, design the dependency graph and conditions on the appropriate targets rather than putting `unless` only on `test`.

## 10. Properties and conditions

The `<condition>` task can set a property when a condition is satisfied.

Example:

~~~xml
<condition property="is.windows">
    <os family="windows"/>
</condition>
~~~

Then:

~~~xml
<target name="windows-setup" if="is.windows">
    <echo message="Configuring Windows build"/>
</target>
~~~

Conditions can also check for files:

~~~xml
<condition property="config.exists">
    <available file="config/app.properties"/>
</condition>
~~~

Common conditions include OS family, file or resource availability, matching property values, and logical combinators like `and`, `or`, and `not`.

The property is set only if the condition holds. Because ordinary properties cannot be overwritten, choose distinct property names for each condition and avoid reusing one property with multiple meanings.

## 11. Path and classpath

Java builds typically need classpaths for the compiler, test runner, and executable program. Ant provides the `path` element to group class or JAR locations.

Example:

~~~xml
<path id="compile.classpath">
    <fileset dir="lib/runtime">
        <include name="*.jar"/>
    </fileset>
</path>
~~~

Using a path in `javac`:

~~~xml
<javac
    srcdir="src/main/java"
    destdir="build/classes"
    includeantruntime="false">
    <classpath refid="compile.classpath"/>
</javac>
~~~

Multiple components can be combined:

~~~xml
<path id="runtime.classpath">
    <pathelement location="build/classes"/>
    <fileset dir="lib/runtime">
        <include name="*.jar"/>
    </fileset>
</path>
~~~

Using a path for the `java` task:

~~~xml
<java classname="com.example.app.Main" fork="true" failonerror="true">
    <classpath refid="runtime.classpath"/>
</java>
~~~

### path vs. fileset

- **`path`** describes an ordered collection of locations used as a classpath or path.
- **`fileset`** selects a set of files by directory and patterns.
- **`pathelement`** adds a single file or directory to a path.
- **`fileset`** can be nested inside a `path` to select JARs by pattern.

Using `path id` lets you declare a classpath once and reference it from multiple targets. This reduces duplication and makes dependencies clearer.

## 12. Organizing targets for a Java build

A Java workflow typically includes these targets:

| Target | Purpose |
|---|---|
| **init** | Create directories and prepare configuration |
| **clean** | Remove generated outputs |
| **compile** | Compile main sources |
| **compile-tests** | Compile test sources |
| **test** | Run tests |
| **jar** | Create JAR |
| **dist** | Create distribution |
| **run** | Run the application |
| **build** | Combine required steps to produce the deliverable |

A common dependency chain:

~~~text
init
 |
 v
compile
 |
 v
compile-tests
 |
 v
test
 |
 v
jar
 |
 v
dist
~~~

Not every project must use this exact chain. For example, `jar` might not need to depend on `test` during fast local iteration; however, a release `build` target should usually include mandatory testing.

## 13. Example build.xml for a Java application

The example below illustrates a build with `init`, `clean`, `compile`, `compile-tests`, `test`, `jar`, `dist`, `run`, and `build` targets. The project assumes JUnit 4 is in `lib/test` and runtime dependencies are in `lib/runtime`.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="sample-app" default="build" basedir=".">

    <property file="build.properties"/>

    <property name="src.main.dir" location="src/main/java"/>
    <property name="src.test.dir" location="src/test/java"/>
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="test.classes.dir" location="${build.dir}/test-classes"/>
    <property name="reports.dir" location="${build.dir}/reports"/>
    <property name="dist.dir" location="${build.dir}/dist"/>

    <property name="java.release" value="17"/>
    <property name="build.version" value="1.0.0"/>
    <property name="main.class" value="com.example.app.Main"/>

    <path id="runtime.dependencies">
        <fileset dir="lib/runtime">
            <include name="*.jar"/>
        </fileset>
    </path>

    <path id="test.dependencies">
        <fileset dir="lib/test">
            <include name="*.jar"/>
        </fileset>
    </path>

    <target name="init" description="Creates build directories">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${test.classes.dir}"/>
        <mkdir dir="${reports.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="clean" description="Removes generated build output">
        <delete dir="${build.dir}"/>
    </target>

    <target name="compile" depends="init"
            description="Compiles application source">
        <javac
            srcdir="${src.main.dir}"
            destdir="${classes.dir}"
            release="${java.release}"
            encoding="UTF-8"
            debug="true"
            includeantruntime="false">
            <classpath refid="runtime.dependencies"/>
        </javac>
    </target>

    <target name="compile-tests" depends="compile"
            description="Compiles test source">
        <javac
            srcdir="${src.test.dir}"
            destdir="${test.classes.dir}"
            release="${java.release}"
            encoding="UTF-8"
            debug="true"
            includeantruntime="false">
            <classpath>
                <pathelement location="${classes.dir}"/>
                <path refid="runtime.dependencies"/>
                <path refid="test.dependencies"/>
            </classpath>
        </javac>
    </target>

    <target name="test" depends="compile-tests"
            description="Runs unit tests">
        <junit printsummary="yes"
               haltonfailure="yes"
               fork="true">
            <classpath>
                <pathelement location="${classes.dir}"/>
                <pathelement location="${test.classes.dir}"/>
                <path refid="runtime.dependencies"/>
                <path refid="test.dependencies"/>
            </classpath>

            <formatter type="plain" usefile="false"/>

            <batchtest todir="${reports.dir}">
                <fileset dir="${test.classes.dir}">
                    <include name="**/*Test.class"/>
                </fileset>
            </batchtest>
        </junit>
    </target>

    <target name="jar" depends="compile"
            description="Packages application JAR">
        <jar destfile="${dist.dir}/${ant.project.name}-${build.version}.jar"
             basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class" value="${main.class}"/>
            </manifest>
        </jar>
    </target>

    <target name="dist" depends="jar"
            description="Creates application distribution">
        <mkdir dir="${dist.dir}/lib"/>
        <copy todir="${dist.dir}/lib">
            <fileset dir="lib/runtime">
                <include name="*.jar"/>
            </fileset>
        </copy>
    </target>

    <target name="run" depends="compile"
            description="Runs application">
        <java classname="${main.class}"
              fork="true"
              failonerror="true">
            <classpath>
                <pathelement location="${classes.dir}"/>
                <path refid="runtime.dependencies"/>
            </classpath>
        </java>
    </target>

    <target name="build" depends="test,dist"
            description="Compiles, tests and packages the application">
        <echo message="Build completed: ${dist.dir}"/>
    </target>

</project>
~~~

### Notes on the example

- The `release` attribute on `javac` requires an Ant and JDK version that support it; the example assumes a modern environment with JDK 17.
- The `junit` task is an optional Ant task and requires JUnit along with the corresponding Ant JUnit support in the Ant installation.
- JUnit 4 is assumed in the example. If using JUnit 5, configure the platform launcher or another compatible test runner.
- The `lib/runtime` and `lib/test` directories must exist if the build is configured to read them; conditions can be added or directories created according to repository layout.
- The `dist` target builds the JAR and copies runtime libraries; the example does not yet generate a launch script.
- Artifacts are placed in `build/dist`. The `clean` target removes the entire `build` directory.

This example shows how steps are organized via targets and dependencies. In real projects, adjust dependencies, test framework, Java version, and distribution layout to match the application.

## 14. The test target and JUnit integration

Ant has the `junit` task for running JUnit-based tests. This task typically needs:

- The JUnit library.
- Ant JUnit integration in the Ant installation.
- A classpath containing production classes, test classes, and test dependencies.
- Rules for discovering test classes.
- Formatters and report output locations.

Example:

~~~xml
<target name="test" depends="compile-tests">
    <junit printsummary="yes" haltonfailure="yes" fork="true">
        <classpath>
            <pathelement location="build/classes"/>
            <pathelement location="build/test-classes"/>
            <fileset dir="lib/test">
                <include name="*.jar"/>
            </fileset>
        </classpath>

        <formatter type="xml"/>
        <batchtest todir="build/reports">
            <fileset dir="build/test-classes">
                <include name="**/*Test.class"/>
            </fileset>
        </batchtest>
    </junit>
</target>
~~~

`haltonfailure="yes"` makes the task fail the build if any test fails. `fork="true"` runs tests in a child JVM, isolating JVM state from the Ant process.

For JUnit 5, choose an appropriate execution method such as the JUnit Platform Console Launcher or a compatible integration. Do not assume the classic `junit` task automatically supports all JUnit 5 features.

## 15. The clean target and clean builds

The `clean` target typically removes outputs generated during the build:

~~~xml
<target name="clean" description="Removes build output">
    <delete dir="build"/>
</target>
~~~

Run:

~~~bash
ant clean
~~~

Build from scratch:

~~~bash
ant clean build
~~~

If `build` depends on `test` and `dist`, Ant runs `clean` first and then builds according to the graph.

Do not store sources or important configuration files inside the `build` directory if `clean` will delete them. The `build` directory should contain only regenerable outputs.

### Cleaning specific output types

For large builds, separate clean targets can be created:

~~~xml
<target name="clean-classes">
    <delete dir="build/classes"/>
</target>

<target name="clean-reports">
    <delete dir="build/reports"/>
</target>

<target name="clean" depends="clean-classes,clean-reports">
    <delete dir="build/dist"/>
</target>
~~~

However, when `clean` is a full reset operation, deleting the entire `build` directory is usually simpler. Only split it when the workflow clearly needs to, such as keeping reports for investigation.

## 16. Macrodef: reusing task sequences

When multiple targets repeat the same sequence of operations, Ant supports `macrodef` to define a macro task.

Example:

~~~xml
<macrodef name="ensure-directory">
    <attribute name="path"/>
    <sequential>
        <mkdir dir="@{path}"/>
    </sequential>
</macrodef>
~~~

Using the macro:

~~~xml
<target name="init">
    <ensure-directory path="${classes.dir}"/>
    <ensure-directory path="${reports.dir}"/>
</target>
~~~

Macros reuse a sequence of tasks without copy/pasting. Macro attributes use `@{name}` syntax, distinct from property expansion syntax in the build file.

Macros can be used for repetitive operations like creating standard directories, copying resources under common rules, building archives with uniform structure, or running a group of check steps.

Avoid overly generic macros that force readers to trace through multiple layers of parameters just to understand behavior.

## 17. Importing and including build files

When a build file grows large, shared targets can be split into separate files.

Example:

~~~text
build.xml
build.properties
ant/
├── java.xml
├── test.xml
└── package.xml
~~~

In `build.xml`:

~~~xml
<project name="sample-app" default="build" basedir=".">
    <import file="ant/java.xml"/>
    <import file="ant/test.xml"/>
    <import file="ant/package.xml"/>
</project>
~~~

Imported files can supply targets, properties, and macros used in the main build. This separates configuration by responsibility.

Ant also provides `include` to pull in other build files. `import` and `include` have different rules for target naming and overriding; consult Ant's documentation when using them and namespace target names clearly to avoid collisions.

Do not split files too granularly if it forces readers to open many files just to understand a simple target. The goal is reducing complexity, not just increasing file count.

## 18. antcall and ant tasks: calling other targets or builds

Ant provides the `antcall` task to invoke a target within the same build file:

~~~xml
<target name="build-release">
    <antcall target="package">
        <param name="release.mode" value="true"/>
    </antcall>
</target>
~~~

`antcall` executes the target in a new project context derived from the current build. It can cause targets and their dependencies to be re-evaluated for that invocation.

Therefore, do not use `antcall` instead of `depends` for normal dependency relationships. If `build-release` simply needs `package` to run first, use:

~~~xml
<target name="build-release" depends="package">
    <echo message="Release package is ready"/>
</target>
~~~

The `ant` task can invoke another build file:

~~~xml
<target name="build-docs">
    <ant antfile="docs/build.xml" target="build"/>
</target>
~~~

This is useful when a project has independent sub-builds. However, pass properties and working directories intentionally to avoid implicit reliance on the parent build's state.

## 19. Filesets, patterns, and resources

`fileset` selects files by directory and patterns.

Example:

~~~xml
<fileset dir="src/main/resources">
    <include name="**/*.properties"/>
    <exclude name="**/local-dev.properties"/>
</fileset>
~~~

Common patterns:

- **`*.java`**: Java files in the root directory being examined.
- **`**/*.java`**: Java files in all subdirectories.
- **`**/*.properties`**: all properties files in the directory tree.
- **`**/*Test.class`**: test classes ending with `Test`.

Using `fileset` in `copy`:

~~~xml
<copy todir="build/classes">
    <fileset dir="src/main/resources">
        <include name="**/*"/>
    </fileset>
</copy>
~~~

Using `fileset` in `jar`:

~~~xml
<jar destfile="build/app.jar">
    <fileset dir="build/classes"/>
</jar>
~~~

Filesets make it explicit in the build file which files enter the output. When packaging, verify includes/excludes to prevent local files, secrets, or unnecessary data from entering the artifact.

## 20. Organizing builds by environment and variant

Ant can use properties or targets to choose build modes:

~~~xml
<target name="build-dev" depends="compile">
    <echo message="Building development variant"/>
</target>

<target name="build-release" depends="compile,test">
    <echo message="Building release variant"/>
</target>
~~~

Invoking directly:

~~~bash
ant build-dev
ant build-release
~~~

Another approach uses properties and conditional targets:

~~~xml
<target name="package" depends="compile" if="release.enabled">
    <jar destfile="build/app-release.jar" basedir="build/classes"/>
</target>
~~~

Running:

~~~bash
ant -Drelease.enabled=true package
~~~

Ant does not have built-in profiles in the same model as Maven. Variants can be modeled using properties, conditional targets, property files, or separate build files.

Keep target names expressive of their goal. For instance, `build-dev` and `build-release` are easier to understand than a single `package` target with nested conditional branches.

## 21. Error handling and exit codes

Tasks can fail when operations fail. Ant typically halts the build on task failure unless configured to continue.

Example `java` task:

~~~xml
<java classname="com.example.app.Main"
      fork="true"
      failonerror="true">
    <classpath refid="runtime.classpath"/>
</java>
~~~

`failonerror="true"` makes Ant mark a failure if the Java program returns a non-zero exit code.

When an Ant build fails, the Ant process returns a non-zero exit code to the shell or CI. CI can therefore rely on the exit code to decide next steps.

Do not configure error suppression or misuse `failonerror` to mask failures. If a step is mandatory for a release, the build must fail when that step does not succeed.

## 22. Logging and diagnosing Ant builds

Ant provides log levels and diagnostic options.

Run with verbose logging:

~~~bash
ant -verbose build
~~~

Run with debug logging:

~~~bash
ant -debug build
~~~

Print Ant environment diagnostics:

~~~bash
ant -diagnostics
~~~

Common options:

| Option | Purpose |
|---|---|
| **`-quiet`** | Reduce output |
| **`-verbose`** | Display more execution details |
| **`-debug`** | Very detailed logging |
| **`-projecthelp`** or **`-p`** | List targets with descriptions |
| **`-diagnostics`** | Print Ant environment and configuration information |
| **`-f file`** | Use the specified build file |
| **`-Dname=value`** | Set a property from the command line |
| **`-keep-going`** | Continue independent targets on failure, within dependency limits |

When investigating errors, start with `-verbose` if standard logs are insufficient. Use `-debug` when deeper inspection is needed, as its output can be very large.

### Ordered troubleshooting steps

1. Identify the last target and task executed.
2. Read the specific error message from that task.
3. Check properties, paths, and classpaths passed in.
4. Check whether prerequisite targets ran beforehand.
5. Verify JDK, Ant, and task library versions.
6. Reproduce with the smallest failing target instead of running the whole build.
7. Rerun with `-verbose` or `-debug` when necessary.

## 23. Incremental behavior of Ant tasks

Ant can skip certain repeated work depending on the task and declared inputs/outputs. For instance, `javac` usually compiles only sources needing updates based on source and corresponding class timestamps.

However, Ant does not have a generalized task graph with input snapshotting and caching like Gradle. Build file authors must understand each task's incremental behavior and avoid assuming every task detects all kinds of changes automatically.

`javac` example:

~~~xml
<javac
    srcdir="src/main/java"
    destdir="build/classes"
    includeantruntime="false"
    debug="true"/>
~~~

The `javac` task can skip classes that do not need recompilation based on source/class checks. But if a dependency JAR changes and the task does not detect the impact, or stale outputs remain, check classpaths, timestamps, and task configuration.

Practices that help reproducibility:

- Explicitly declare source and destination directories.
- Run `clean` when outputs must be built from a clean state.
- Ensure copy/delete tasks handle deleted files properly.
- Do not let multiple targets write to the same output directory under conflicting rules.
- Separate generated sources from hand-written sources.
- Inspect artifacts after packaging.

## 24. Ant and build tool selection

Ant fits certain scenarios:

- Legacy Java projects with stable `build.xml` files.
- Teams needing direct control over task order.
- Build workflows involving extensive file operations or external tools.
- Heavily customized build systems tailored to proprietary workflows.
- Integration with existing scripts and tools.

High-level differences:

| Criterion | Ant | Maven | Gradle |
|---|---|---|---|
| Primary config | XML build file | XML POM | Groovy/Kotlin DSL |
| Organization | Explicit targets and tasks | Lifecycle and plugin conventions | Task graph and plugin model |
| Dependency management | Configurable via paths/tasks; often needs extra setup | Integrated dependency model | Integrated dependency configurations/variants |
| Workflow | Author describes targets and ordering | Standard lifecycle and plugins | Flexible, configurable task graph |
| Reuse | Macros, imports, `taskdef` | Plugins and parent POMs | Plugins, convention plugins, build logic |
| Common fit | Legacy or custom workflows | Convention-driven Maven projects | Modern builds needing customization and optimization |

Ant is not obsolete in every situation. If a system already has a clear, stable build file that meets its needs, continuing with Ant can be sensible. If the project requires rich dependency management, multi-module conventions, and incremental/cache capabilities, evaluate Maven or Gradle based on requirements.

## 25. Best practices for organizing Ant builds

### Name targets by action and goal

Names such as `init`, `clean`, `compile`, `test`, `jar`, and `dist` are clear and conventional. Avoid generic names like `step1` or `taskA`.

### Give each target a clear responsibility

The `compile` target should focus on compilation. `test` focuses on running tests. `dist` assembles the distribution structure. `build` combines the required steps.

### Declare dependencies explicitly

Use `depends` to express required relationships. Do not rely on users happening to invoke targets in the right sequence.

### Add descriptions to public targets

Example:

~~~xml
<target name="test"
        depends="compile-tests"
        description="Runs unit tests">
    ...
</target>
~~~

This makes `ant -p` display helpful guidance.

### Separate properties from logic

Extract directories, versions, and environment settings into properties. Use property files for non-sensitive settings and command-line flags for values that vary per run.

### Use path IDs for shared classpaths

Do not repeat the same JAR lists across targets. Define clear path IDs such as `compile.classpath`, `test.classpath`, and `runtime.classpath`.

### Avoid antcall when depends suffices

`depends` expresses direct dependencies and is easier to read. `antcall` fits certain cases of re-invoking a target with parameters, but it can make builds hard to follow because it creates a new project context.

### Keep outputs inside the build directory

`clean` should be able to wipe the build directory without affecting sources or configuration. Never store important source data there.

### Verify release artifacts

Run tests and inspect manifests, classpaths, resources, and distribution layouts before releasing.

## 26. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Target does not run when calling `ant` | Target is not `default`, not invoked directly, and not in the dependency graph | Check `default` and `depends` |
| Target runs before setup step | Missing `depends` or wrong task ordering inside target | Declare prerequisites explicitly |
| Circular dependency | Targets depend on each other in a cycle | Redesign the graph as a one-way flow |
| Property does not take new value | Property was already set and is immutable | Check file load order and use `-D` to override |
| Conditional `if`/`unless` runs unexpectedly | Attributes check property existence, not `"true"`/`"false"` strings | Set the property only when the condition is actually true |
| Dependency still runs even though target is skipped | Prerequisite targets run before `if`/`unless` is checked | Put conditions on the appropriate prerequisite targets |
| `javac` cannot find classes | Compile classpath missing JARs or output directory | Check `path` and `refid` |
| JAR missing resources | Wrong `fileset` include pattern or resources not copied | Check patterns and resource-preparation target |
| Test task finds no tests | JUnit library, Ant JUnit integration, or class pattern is wrong | Check classpath and test reports |
| `clean` deletes wrong files | Sources or important files placed inside the build directory | Keep only generated outputs in the build directory |
| `antcall` runs targets repeatedly | `antcall` creates a new project context and re-invokes targets | Use `depends` for standard dependencies |
| CI reports success despite app failure | `java` task missing `failonerror` or wrapper script swallows exit code | Enable `failonerror` and preserve exit codes |

## 27. Step-by-step process to design an Ant build from scratch

A build file can be constructed in sequence:

1. Identify source, resource, test, dependency, and output directories.
2. Set project `name`, `basedir`, and `default` target.
3. Declare properties for paths, versions, and Java release.
4. Declare `path` definitions for compile, test, and runtime classpaths.
5. Create `init` to prepare directories.
6. Create `clean` to remove regenerable outputs.
7. Create `compile` depending on `init`.
8. Create `compile-tests` depending on `compile`.
9. Create `test` depending on `compile-tests`.
10. Create `jar` depending on `compile` and packaging manifest/resources.
11. Create `dist` to collect the JAR and runtime dependencies.
12. Create `build` aggregating all mandatory steps.
13. Add `description` attributes to targets invoked directly by users.
14. Run each target individually to verify scope.
15. Run a clean build to verify the entire chain.
16. Run on CI and preserve Ant's exit code so the pipeline reflects outcomes accurately.

Example commands:

~~~bash
# List public targets
ant -p

# Run compilation only
ant compile

# Run tests
ant test

# Create distribution
ant dist

# Clean outputs and rebuild
ant clean build

# Run build with specific version
ant -Dbuild.version=2.0.0 clean build

# Detailed diagnostics
ant -verbose build
~~~

## 28. Principles to remember

- Ant uses XML to describe **projects**, **targets**, and **tasks**.
- `project` is the root element; `target` represents a goal; `task` performs a specific operation.
- Tasks inside a target execute in declaration order.
- `depends` creates prerequisite relationships between targets; shared dependency targets run once per invocation.
- Targets outside the graph do not run automatically.
- Target dependencies must avoid cycles so Ant can determine a valid order.
- `default` specifies which target runs when `ant` is invoked without a target name.
- Properties configure paths and versions; ordinary properties are set once.
- `-Dname=value` passes properties from the command line and takes precedence over properties in the build file.
- Basic `if`/`unless` checks whether a property is set; dependencies run before the target's condition is evaluated.
- `path` and `fileset` organize classpaths, resources, and file collections.
- `macrodef` and `import` help reuse build logic.
- `depends` is preferable to `antcall` for normal dependency relationships.
- `clean` should delete only generated outputs.
- Tasks running external programs need `failonerror` configured appropriately so errors propagate to the build and CI.
- Ant supports some task-level incremental behavior, but lacks Gradle's general task cache model.
- A good build file has clearly scoped targets, explicit dependencies, centralized properties, and easily reproducible outputs.

Ant organizes build workflows using named targets and explicitly declared dependency relationships. When each target performs a small, focused responsibility, `depends` expresses prerequisite ordering, and properties/paths manage configuration, the build file becomes a clear specification of how the project is prepared, compiled, tested, and packaged. This explicit structure helps maintain custom build workflows, especially in existing Java projects that integrate specialized tools and operations.
