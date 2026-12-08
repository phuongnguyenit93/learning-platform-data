# Controlling `CLASSPATH`, `-noclasspath`, and `-nouserlib`

When starting Apache Ant, Ant's class loader can receive libraries from several sources, including the `CLASSPATH` environment variable and the user's personal library directory `~/.ant/lib`. These libraries can provide custom tasks, datatypes, or helper libraries for the build. However, they can also make the build depend on machine-specific configurations and cause hard-to-reproduce errors.

Ant provides two command-line options to control those two sources:

- `-noclasspath`: instructs the Ant launcher to ignore the `CLASSPATH` environment variable when setting up Ant's classpath.
- `-nouserlib`: instructs Ant not to load JARs in the user's personal library directory, typically `${user.home}/.ant/lib`.

These two options are useful when testing builds in a cleaner environment, finding hidden dependencies on a developer machine, or reducing the impact of globally installed libraries. They control the classpath used to launch Ant; they do not delete the environment variable from the operating system, nor do they automatically remove classpaths that the project explicitly declares for the compiler or application.

## 1. Distinguishing classpath sources

A classpath is the list of directories and JAR files Java uses to locate classes and resources. In an Ant project, multiple classpaths exist with different scopes.

| Source | Purpose | Example |
|---|---|---|
| Environment `CLASSPATH` | Provides a classpath via the environment to the launching process | `CLASSPATH=lib/tool.jar;lib/extra.jar` on Windows |
| Ant user library | Provides shared JARs for Ant for a single user | `~/.ant/lib/custom-task.jar` |
| Ant installation library | Contains core libraries and supplementary libraries installed with Ant | `${ANT_HOME}/lib` |
| `-lib` on the command line | Adds an explicit library path for the Ant launcher | `ant -lib lib/ant-tasks.jar ...` |
| Task classpath in the build file | Provides classes to the compiler, application JVM, or custom task as configured on the task | `<javac><classpath>...</classpath></javac>` |

`-noclasspath` and `-nouserlib` only affect the first two sources in the table. They do not mean Ant starts without any libraries at all. Ant still needs its own core libraries and can use paths explicitly configured elsewhere.

### 1.1. Ant launcher classpath

The Ant launcher needs to find Ant classes and tasks or libraries loaded at the Ant level. JARs in the Ant installation library, user library, the `CLASSPATH` variable, and paths added via `-lib` can participate in this process.

If a developer machine has a custom task installed in a shared library directory, the build file might succeed on that machine even if the repository does not declare the task's dependency. A CI machine or a teammate's machine lacking that JAR will report that the task or class was not found.

This is a form of hidden environment dependency. Running Ant with `-noclasspath` and `-nouserlib` helps verify whether the build accidentally relies on these two personal configuration sources.

### 1.2. Compiler and application classpaths

The `<javac>` classpath specifies the libraries the compiler needs to compile source code. The classpath on `<java>` or a forked Java program specifies the classes the application needs at runtime.

Example of a compile classpath declared directly in the build file:

```xml
<path id="compile.classpath">
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
</path>

<target name="compile">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false">
        <classpath refid="compile.classpath"/>
    </javac>
</target>
```

The `compile.classpath` path is a configuration of the compiler task in the build file. Running `ant -noclasspath` does not remove `lib/*.jar` from this path. If the compiler needs libraries in `lib`, the task can still use them when Ant is launched with `-noclasspath`.

Similarly, classpaths declared in `<java>`, `<junit>`, or other tasks have their own scope and are not automatically stripped by these two switches.

## 2. The `CLASSPATH` environment variable

`CLASSPATH` is an environment variable that can hold one or more directories and JARs for Java to locate classes. The Ant launcher may use this variable when initializing Ant's classpath.

For example, an environment variable might contain:

```text
CLASSPATH=lib/custom-ant-task.jar;lib/legacy-helper.jar
```

On Windows, the separator between entries is typically a semicolon (`;`). On Linux and macOS, the separator is typically a colon (`:`):

```bash
CLASSPATH=lib/custom-ant-task.jar:lib/legacy-helper.jar
```

If `CLASSPATH` is set globally, every process launched from that environment may inherit its value. This can cause tools to pick up different library versions or accidentally load a class from a location not managed by the project.

### 2.1. Checking the value of `CLASSPATH`

On Windows PowerShell:

```powershell
$env:CLASSPATH
```

On Windows Command Prompt:

```bat
echo %CLASSPATH%
```

On Linux or macOS:

```bash
printf '%s\n' "$CLASSPATH"
```

If the variable is not set, the output may be empty. That is not necessarily an error: many Ant projects do not need the `CLASSPATH` environment variable because the build file declares the required libraries itself.

### 2.2. Ignoring `CLASSPATH` when launching Ant

Use `-noclasspath` before the target name:

```bash
ant -noclasspath compile
```

The Ant launcher ignores the `CLASSPATH` environment variable when constructing Ant's classpath. This option helps determine whether a custom task or library is being supplied implicitly from the environment variable.

It can be used with a specific build file:

```bash
ant -noclasspath -f build.xml compile
```

This option does not remove `CLASSPATH` from the Ant process's environment and does not prevent child processes launched later from inheriting that environment variable. It only tells the Ant launcher not to use that variable as a source for Ant's classpath.

## 3. Ant user library and `-nouserlib`

Ant has a per-user library directory, defaulting to `.ant/lib` under the user's home directory:

| Operating system | Typical location |
|---|---|
| Windows | `%USERPROFILE%\.ant\lib` |
| Linux | `$HOME/.ant/lib` |
| macOS | `$HOME/.ant/lib` |

JARs placed in this directory can be loaded by Ant to provide custom tasks or libraries shared across multiple projects. Such an installation is convenient for a personal machine, but builds may depend on JARs that other machines do not have.

### 3.1. Ignoring the user library

Use the `-nouserlib` option:

```bash
ant -nouserlib compile
```

Ant does not load JARs in the default user library directory. If the build needs a custom task installed only in this directory, Ant may report that the task or class cannot be found.

This option does not delete or modify JARs in `.ant/lib`. It only changes how Ant starts during the current invocation. Core libraries in `${ANT_HOME}/lib` still belong to the Ant installation and are not excluded by `-nouserlib`.

### 3.2. When should you use the user library?

The `.ant/lib` directory can be suitable for personal development tools or shared tasks in a managed environment. However, for builds that need to run consistently on multiple team members' machines or on CI, dependencies should be explicitly declared and managed within the project or in a standardized build environment configuration.

If a custom task only exists in `.ant/lib`, treat it as a dependency that needs to be documented and supplied reproducibly. Do not require every team member to manually install an unmanaged JAR without recording its version and download source.

## 4. Using both options together

`-noclasspath` and `-nouserlib` address two different classpath sources. You can combine them to test a build without using the environment `CLASSPATH` or user libraries:

```bash
ant -noclasspath -nouserlib clean compile
```

Or specify a build file:

```bash
ant -noclasspath -nouserlib -f build.xml compile
```

This command is useful when checking whether a build depends on personally installed libraries. If the normal command succeeds but the command with both switches fails, look for a custom task or dependency being supplied from `CLASSPATH` or `${user.home}/.ant/lib`.

### 4.1. Behavior table for each option

| Command | Environment `CLASSPATH` | `${user.home}/.ant/lib` | Ant libraries in `${ANT_HOME}/lib` |
|---|---|---|---|
| `ant compile` | May be used by launcher | Loaded by default configuration | Loaded |
| `ant -noclasspath compile` | Ignored by launcher | Still loaded | Loaded |
| `ant -nouserlib compile` | May still be used by launcher | Ignored | Loaded |
| `ant -noclasspath -nouserlib compile` | Ignored by launcher | Ignored | Loaded |

Paths explicitly added via `-lib` and classpaths separately declared in the build file are different mechanisms. Do not interpret these two switches as a mode without any external libraries at all.

## 5. Checking whether a build depends on personal libraries

A practical way to find hidden dependencies is to compare a normal run with a run that ignores both personal sources.

Suppose the normal build succeeds:

```bash
ant clean compile
```

Then run:

```bash
ant -noclasspath -nouserlib clean compile
```

If both commands succeed, the build does not need those two classpath sources for the targets just run. This is a good sign, though it does not prove the build is completely independent of all external configuration: Ant still uses libraries in its installation, `-lib` paths, task-declared classpaths, and tools installed on the machine.

If the second command fails, read the first error and identify what kind of class or task could not be found. For example:

| Error message | Possibility to check |
|---|---|
| Custom task not found | The task may be getting loaded from `CLASSPATH` or `.ant/lib` |
| `ClassNotFoundException` while running a task | The library containing the required class may exist only in an ignored source |
| `NoClassDefFoundError` | A class that a task or custom task depends on is missing from the appropriate classloader |
| Compiler cannot find an application package | Check `<javac>`'s own classpath; do not immediately conclude `-noclasspath` removed it |

To identify the source, run Ant with diagnostic information:

```bash
ant -diagnostics
```

You can also use `-verbose` or `-debug` when you need to observe startup and task loading:

```bash
ant -verbose -noclasspath -nouserlib compile
```

Diagnostic output may contain personal machine paths. Review it before sharing logs publicly.

## 6. Declaring dependencies explicitly for custom tasks

If a build uses a custom Ant task, supply the task's library reproducibly rather than relying solely on `.ant/lib` or each machine's `CLASSPATH` variable.

For example, place the custom task JAR in the project's `lib/ant-tasks` directory:

```text
sample-project/
├── build.xml
├── lib/
│   └── ant-tasks/
│       └── company-ant-tasks.jar
└── src/
```

Declare the path and task definition in the build file:

```xml
<path id="custom.tasks.classpath">
    <fileset dir="lib/ant-tasks">
        <include name="*.jar"/>
    </fileset>
</path>

<taskdef name="companyTask"
         classname="com.example.ant.CompanyTask"
         classpathref="custom.tasks.classpath"/>

<target name="run-company-task">
    <companyTask/>
</target>
```

`taskdef` uses the explicitly declared classpath to load the task implementation class. The class and JAR names in the example are illustrative; replace them with the actual API and libraries of your project.

With this declaration, the custom task dependency is stored alongside the project and can be version-controlled. When running:

```bash
ant -noclasspath -nouserlib run-company-task
```

Ant can still load the task via the classpath declared in the build file, provided the JAR and required dependencies are fully supplied and compatible with the Ant and Java versions in use.

If you choose to provide the library via `-lib`, document the required path and version in the build instructions or CI scripts. Do not leave a build working only because someone manually installed a JAR without anyone knowing.

## 7. Distinguishing from `-lib` and task classpaths

Besides the two switches covered here, Ant also has the `-lib` option to add library paths for the Ant launcher. Example:

```bash
ant -lib lib/ant-tasks run-company-task
```

`-lib` is a way to provide a path explicitly at Ant invocation time. It differs from relying on the `CLASSPATH` environment variable or the `.ant/lib` directory.

| Mechanism | Scope of effect |
|---|---|
| `-noclasspath` | Ignores the `CLASSPATH` variable when the launcher sets up Ant's classpath |
| `-nouserlib` | Ignores JARs in the user library `${user.home}/.ant/lib` |
| `-lib` | Adds library paths for the Ant launcher |
| `<javac><classpath>` | Supplies dependencies to the compiler in a target |
| `<java><classpath>` | Supplies classes to a Java program managed by the task |
| `<taskdef classpathref="...">` | Supplies the implementation class of a custom task |

Do not use `-noclasspath` as a substitute for `<javac><classpath>` configuration, and do not use `-nouserlib` to exclude application libraries. These two options only control library sources when Ant is launched.

## 8. Impact on child processes

`-noclasspath` tells the Ant launcher not to use the `CLASSPATH` variable to build Ant's own classpath. It does not remove the `CLASSPATH` variable from the Ant process's environment.

Consequently, if the build runs an external program with the `<exec>` task, the child process may still inherit the `CLASSPATH` environment variable from Ant, depending on how the task and operating system spawn processes. If you want to control a child process's environment, explicitly configure the `<env>` element of the corresponding task.

Example:

```xml
<target name="run-external-tool">
    <exec executable="my-tool" failonerror="true">
        <env key="CLASSPATH" value="lib/tool-runtime.jar"/>
    </exec>
</target>
```

This configuration sets `CLASSPATH` for the child process invoked by `<exec>`. It does not change the classpath used to load Ant or custom tasks in the current Ant process.

## 9. Practical example: testing a build in a cleaner environment

Suppose a project has the structure:

```text
sample-project/
├── build.xml
├── lib/
│   ├── app-api.jar
│   └── ant-tasks/
│       └── company-ant-tasks.jar
└── src/
    └── main/java/
```

The build file can declare both the application classpath and custom task classpath explicitly:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="classpath-demo" default="compile" basedir=".">

    <path id="compile.classpath">
        <pathelement location="lib/app-api.jar"/>
    </path>

    <path id="custom.tasks.classpath">
        <fileset dir="lib/ant-tasks">
            <include name="*.jar"/>
        </fileset>
    </path>

    <taskdef name="companyTask"
             classname="com.example.ant.CompanyTask"
             classpathref="custom.tasks.classpath"/>

    <target name="compile">
        <mkdir dir="build/classes"/>
        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false">
            <classpath refid="compile.classpath"/>
        </javac>
    </target>

    <target name="run-company-task" depends="compile">
        <companyTask/>
    </target>

</project>
```

Run the normal build:

```bash
ant run-company-task
```

Then try ignoring both personal library sources:

```bash
ant -noclasspath -nouserlib run-company-task
```

If the second command succeeds, Ant still finds the custom task via `custom.tasks.classpath` and the compiler still finds the API via `compile.classpath`. This result shows that neither step depends on the `CLASSPATH` variable or JARs in `.ant/lib`.

The example assumes the custom task JAR contains all dependencies needed by the task, or that those dependencies are declared additionally. The class name `com.example.ant.CompanyTask` must also match the actual class inside the JAR. A real build file must configure all libraries used by both the task and the source code.

## 10. Common errors

| Symptom | Possible cause | How to fix |
|---|---|---|
| Build runs normally but fails with `-noclasspath` | A task or library is being supplied from the `CLASSPATH` variable | Identify the required JAR and declare it explicitly via `taskdef`, a path, or a managed Ant configuration |
| Build fails with `-nouserlib` | A custom task exists only in `${user.home}/.ant/lib` | Bring the dependency into the project or provide it through a managed `-lib` configuration |
| Both switches enabled yet unknown library is still loaded | The library may come from `${ANT_HOME}/lib`, `-lib`, or an explicit classpath in the build | Check remaining loading sources and standardize the Ant installation |
| `<javac>` cannot find a package | The compiler's classpath is missing a library | Declare a nested `<classpath>` or `classpathref` for `<javac>` |
| External process still sees `CLASSPATH` | `-noclasspath` does not delete the variable from the process environment | Control the child environment with `<env>` configuration or appropriate OS settings |
| Works on personal machine, fails on CI | Personal machine has global JARs that CI lacks | Declare dependencies and versions explicitly, and run checks with both switches on CI |
| Unsure where a JAR comes from | Multiple classpath sources are active together | Use `ant -diagnostics`, check launcher configuration, and inspect each library source |

## 11. Recommended classpath control workflow

When you want builds that are reproducible across multiple machines, follow this sequence:

1. Identify custom tasks and libraries Ant needs to read the build file or execute tasks.
2. Identify libraries Java source code needs during compilation and application execution.
3. Put project dependencies in a managed location or declare paths explicitly using paths and task classpaths.
4. Do not rely on global `CLASSPATH` if dependencies can be described right inside the project.
5. Run the build with `-noclasspath -nouserlib` to uncover overlooked personal dependencies.
6. Inspect logs and `ant -diagnostics` if the build fails, then supply the exact missing dependency.
7. Repeat the verification command in a CI environment or clean machine with the same target Ant and JDK versions.

These two switches are diagnostic and control tools for the Ant launcher's classpath sources. They clarify which dependencies come from a personal environment and which are declared by the project. When combined with explicit classpaths for the compiler, application, and custom tasks, the build file becomes easier to share and reproduce.
