# Running a Class with `main` Using the `java` Task

After compiling Java source code, a project needs a step to launch the application. Apache Ant provides the `<java>` task to invoke the `main` method of a Java class, pass arguments, configure the classpath, and set up the runtime environment. As a result, running the application can be described directly in `build.xml` and become part of the build process.

The `<java>` task can run the class inside the JVM executing Ant or launch a separate JVM. This choice affects how the application receives the classpath, JVM arguments, working directory, and how Ant handles the program's exit code.

## 1. Basic Structure of the `<java>` Task

Suppose the project has the following class:

```java
package com.example;

public class Main {
    public static void main(String[] args) {
        System.out.println("Hello from Ant");
    }
}
```

After compiling the class into `build/classes`, it can be run with Ant:

```xml
<java classname="com.example.Main" fork="true"/>
```

The `classname` attribute accepts the fully qualified class name, including the package. Do not append the `.java` or `.class` extension to this value.

A minimal target can be written as follows:

```xml
<project name="java-run-demo" default="run" basedir=".">

    <property name="classes.dir" location="build/classes"/>

    <target name="run">
        <java classname="com.example.Main" fork="true">
            <classpath>
                <pathelement location="${classes.dir}"/>
            </classpath>
        </java>
    </target>

</project>
```

The `<classpath>` element tells the JVM where to find compiled classes. Without an appropriate classpath, Ant may fail to find `com.example.Main` or the libraries that the class uses.

## 2. Combining Compilation and Application Execution

Typically, the application run target depends on the compile target to ensure bytecode exists before launching.

```xml
<project name="inventory-app" default="run" basedir=".">

    <property name="src.dir" location="src/main/java"/>
    <property name="classes.dir" location="build/classes"/>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8"/>
    </target>

    <target name="run" depends="compile">
        <java classname="com.example.Main"
              fork="true"
              failonerror="true">
            <classpath>
                <pathelement location="${classes.dir}"/>
            </classpath>
        </java>
    </target>

</project>
```

When running:

```sh
ant run
```

Ant executes the `compile` target first, then invokes the `com.example.Main` class. If compilation fails, the `run` target is not executed because its prerequisite has not completed.

## 3. Choosing Between Ant's JVM and a Separate JVM

The `fork` attribute determines how the task launches the program:

| Configuration | Behavior |
|---|---|
| `fork="false"` (default) | Runs the class inside the JVM executing Ant via Ant's class loader mechanism |
| `fork="true"` | Launches a separate JVM process for the application |

### Running Without Forking

```xml
<java classname="com.example.Main" fork="false">
    <classpath>
        <pathelement location="build/classes"/>
    </classpath>
</java>
```

Non-forked mode can be convenient for short, simple Java tasks that do not require JVM customization. Because the program runs in the same JVM as Ant, it shares the process and part of the runtime environment with the build tool. Options intended only for a child JVM process—such as JVM startup flags, memory limits, or a separate working directory—do not take effect in the same way as in forked mode.

### Running Forked

```xml
<java classname="com.example.Main"
      fork="true"
      failonerror="true">
    <classpath>
        <pathelement location="build/classes"/>
    </classpath>
</java>
```

Forked mode is suitable when the application needs its own JVM, requires passing JVM options, needs process lifecycle isolation, or requires control over the working directory and input/output. It also prevents the application's runtime state from directly affecting the JVM running Ant.

## 4. Configuring the Classpath

Applications often depend on multiple JARs in addition to the project's own classes. You can declare the classpath directly inside the task:

```xml
<java classname="com.example.Main" fork="true">
    <classpath>
        <pathelement location="build/classes"/>
        <fileset dir="lib" includes="*.jar"/>
    </classpath>
</java>
```

If multiple targets share the same classpath, you should declare a `Path` with an `id` and reference it:

```xml
<path id="application.classpath">
    <pathelement location="build/classes"/>
    <fileset dir="lib" includes="**/*.jar"/>
</path>

<target name="run">
    <java classname="com.example.Main" fork="true">
        <classpath refid="application.classpath"/>
    </java>
</target>
```

`id` names the path; `refid` instructs the task to reuse the declared list of locations. This approach reduces configuration duplication and helps manage compile/runtime classpaths centrally.

Distinguish between the compile classpath and the runtime classpath. A library may be needed in both phases, while some dependencies are only needed at runtime or only by the compiler. The `<java>` task must receive all application classes and the dependencies actually required when the program runs.

## 5. Passing Arguments to `main(String[] args)`

Command-line arguments are passed using nested `<arg>` elements. Each `<arg value="..."/>` element creates a separate argument in the `args` array of the `main` method.

```xml
<java classname="com.example.Main" fork="true">
    <classpath>
        <pathelement location="build/classes"/>
    </classpath>
    <arg value="--profile"/>
    <arg value="test"/>
    <arg value="--port"/>
    <arg value="8080"/>
</java>
```

The application receives the equivalent argument array:

```java
args[0] = "--profile";
args[1] = "test";
args[2] = "--port";
args[3] = "8080";
```

If an argument contains spaces, still place the entire value in the same `<arg>` element:

```xml
<arg value="Inventory Service"/>
```

Then `args` receives a single element `Inventory Service`, rather than two separate arguments. This avoids quoting and string-splitting issues when Ant invokes the process.

You can use `line` to provide a space-separated string of arguments using command-line syntax:

```xml
<arg line="--profile test --port 8080"/>
```

For buildfiles that need to handle values with spaces or special characters, separate `<arg value="..."/>` elements are generally clearer and less error-prone.

## 6. Setting System Properties for the Application

If the application reads configuration via `System.getProperty`, you can pass system properties using the `<sysproperty>` element:

```xml
<java classname="com.example.Main" fork="true">
    <classpath>
        <pathelement location="build/classes"/>
    </classpath>
    <sysproperty key="app.profile" value="test"/>
    <sysproperty key="app.config" value="config/test.properties"/>
</java>
```

In Java code:

```java
String profile = System.getProperty("app.profile");
String config = System.getProperty("app.config");
System.out.println("Profile: " + profile);
System.out.println("Config: " + config);
```

`<sysproperty>` sets a system property for the launched Java process. It differs from `<arg>`: arguments appear in `String[] args`, whereas system properties are read via `System.getProperty`.

If a value is declared as an Ant property, it can be referenced with `${...}`:

```xml
<property name="run.profile" value="test"/>

<java classname="com.example.Main" fork="true">
    <classpath refid="application.classpath"/>
    <sysproperty key="app.profile" value="${run.profile}"/>
</java>
```

Do not place secrets such as production passwords directly in `build.xml` or on the command line if they could be stored in a repository or logs. Use a secret management mechanism appropriate for the deployment environment.

## 7. Passing Parameters to the JVM Itself with `<jvmarg>`

Application arguments and JVM arguments serve different purposes. Use `<arg>` to pass data to `main`; use `<jvmarg>` to pass options at JVM startup.

Example:

```xml
<java classname="com.example.Main" fork="true">
    <classpath refid="application.classpath"/>
    <jvmarg value="-Xms128m"/>
    <jvmarg value="-Xmx512m"/>
    <jvmarg value="-Dfile.encoding=UTF-8"/>
    <arg value="--profile"/>
    <arg value="test"/>
</java>
```

Here:

- `-Xms128m` sets the initial heap size.
- `-Xmx512m` sets the maximum heap limit.
- `-Dfile.encoding=UTF-8` sets a system property for the JVM.
- `--profile` and `test` are application arguments.

`<jvmarg>` elements are meaningful when `fork="true"`, because Ant needs to pass them to the child JVM process. When not forked, there is no new JVM to receive those startup options.

In addition to `<jvmarg>`, the task has a `maxmemory` attribute to configure the memory limit for the forked JVM:

```xml
<java classname="com.example.Main" fork="true" maxmemory="512m">
    <classpath refid="application.classpath"/>
</java>
```

If `maxmemory` is already used, avoid declaring a conflicting heap limit via `jvmarg -Xmx...`. Choose one clear configuration method so readers know the actual limit.

## 8. Selecting the Executing JVM

When running forked, Ant normally uses the Java executable of the environment running Ant. You can specify a different executable using the `jvm` attribute:

```xml
<java classname="com.example.Main"
      fork="true"
      jvm="C:/Java/jdk-21/bin/java.exe">
    <classpath refid="application.classpath"/>
</java>
```

The example path must be replaced with the actual Java location. If you want builds to be portable across machines, manage the JDK path via a property or environment configuration rather than hardcoding personal paths in the buildfile.

You can determine which Java the current environment uses with the commands:

```sh
java -version
where java
```

On Linux/macOS, use `command -v java` to see the executable found via `PATH`. If Ant is launched with a different JDK than the JVM required by the `<java>` task, explicitly configure the executable and verify version compatibility.

## 9. Working Directory and Environment Variables

When an application reads files using relative paths, the working directory affects where files are located. With a forked JVM, you can set the working directory using the `dir` attribute:

```xml
<java classname="com.example.Main"
      fork="true"
      dir="${basedir}"
      failonerror="true">
    <classpath refid="application.classpath"/>
    <arg value="config/test.properties"/>
</java>
```

In this example, the application receives the relative path `config/test.properties`; the process is launched with the project's base directory as its working directory. If `dir` is not set, the process typically inherits Ant's current working directory.

The task also supports passing environment variables via nested `<env>` when running forked:

```xml
<java classname="com.example.Main" fork="true">
    <classpath refid="application.classpath"/>
    <env key="APP_PROFILE" value="test"/>
</java>
```

The application can read this variable via `System.getenv("APP_PROFILE")`. Environment variables and system properties are two different mechanisms: environment variables come from the operating system process, whereas system properties are set within the JVM.

## 10. Error Handling and Exit Codes

When an application runs in a separate JVM, the process may terminate with a non-zero exit code to signal an error. The `<java>` task provides the `failonerror` and `resultproperty` attributes to control how Ant reacts.

```xml
<java classname="com.example.Main"
      fork="true"
      failonerror="true">
    <classpath refid="application.classpath"/>
</java>
```

With `failonerror="true"`, Ant marks the task as failed if the process returns a non-zero exit code. This is usually the right choice when the application run target is a mandatory build step.

If you want to capture the exit code and let subsequent steps decide what to do, you can use `resultproperty` together with `failonerror="false"`:

```xml
<java classname="com.example.Main"
      fork="true"
      failonerror="false"
      resultproperty="application.exit.code">
    <classpath refid="application.classpath"/>
</java>

<echo message="Application exit code: ${application.exit.code}"/>
```

`resultproperty` receives the exit code of the forked process. Ant properties are immutable: if a property with the same name was set earlier, a subsequent run cannot overwrite the existing value. Therefore, choose an appropriate property name or design targets so they do not rely on updating the same property across multiple runs within the same build.

`failonerror="false"` does not turn an application error into a business success; it only prevents the task from stopping the build immediately due to a non-zero exit code. The buildfile must inspect the result and handle the next steps intentionally.

## 11. Timeouts and Output Redirection

For a forked process, you can set a timeout so Ant does not wait for the application indefinitely:

```xml
<java classname="com.example.BatchJob"
      fork="true"
      timeout="60000"
      failonerror="true">
    <classpath refid="application.classpath"/>
</java>
```

`timeout` is measured in milliseconds; for example, `60000` is 60 seconds. If the program runs longer than the limit, Ant terminates the process according to its timeout mechanism and marks the execution as failed.

You can redirect the process's stdout and stderr to files:

```xml
<java classname="com.example.Main"
      fork="true"
      output="build/logs/application.out"
      error="build/logs/application.err"
      append="false">
    <classpath refid="application.classpath"/>
</java>
```

Before running, create the log directory:

```xml
<mkdir dir="build/logs"/>
```

`output` specifies the file receiving standard output; `error` specifies the file receiving standard error. `append` controls whether to append to an existing file or overwrite it according to the task configuration. Saving logs helps analyze errors after the target finishes.

The task also supports `input` or `inputstring` to supply standard input data to the program when needed. For example:

```xml
<java classname="com.example.ConfirmJob" fork="true">
    <classpath refid="application.classpath"/>
    <inputstring>yes</inputstring>
</java>
```

Only use this form of input when the program actually reads stdin. A program waiting for complex interaction may be better suited to a separate execution workflow or another orchestration tool.

## 12. Running a JAR with a `Main-Class` Manifest

If the application is packaged as an executable JAR and the manifest declares `Main-Class`, the `<java>` task can run the JAR using the `jar` attribute:

```xml
<java jar="dist/inventory-app.jar" fork="true" failonerror="true">
    <arg value="--profile"/>
    <arg value="test"/>
</java>
```

Conceptually, this is equivalent to running `java -jar`. In JAR execution mode, the JVM uses the classpath configuration according to executable JAR and manifest rules; do not assume a nested classpath behaves the same as when invoking `classname` directly. If the JAR requires external libraries, they must be packaged or declared using the appropriate manifest/deployment mechanism.

If the goal is to invoke a specific class on the project's classpath, use `classname`. If the goal is to run a released JAR package, use `jar` when the manifest is properly configured.

## 13. A Complete Example with Parameters and Logs

The following example compiles the application, prepares the log directory, passes arguments and a system property, and then writes stdout/stderr to files:

```xml
<project name="inventory-runner" default="run" basedir=".">

    <property name="src.dir" location="src/main/java"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="lib.dir" location="lib"/>
    <property name="logs.dir" location="build/logs"/>
    <property name="profile" value="test"/>

    <path id="application.classpath">
        <pathelement location="${classes.dir}"/>
        <fileset dir="${lib.dir}" includes="**/*.jar"/>
    </path>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8"/>
    </target>

    <target name="run" depends="compile">
        <mkdir dir="${logs.dir}"/>
        <java classname="com.example.inventory.Main"
              fork="true"
              failonerror="true"
              dir="${basedir}"
              output="${logs.dir}/application.out"
              error="${logs.dir}/application.err"
              timeout="120000">
            <classpath refid="application.classpath"/>
            <sysproperty key="app.profile" value="${profile}"/>
            <jvmarg value="-Xmx512m"/>
            <arg value="--mode"/>
            <arg value="batch"/>
        </java>
    </target>

</project>
```

Run:

```sh
ant run
```

The `run` target starts only after `compile` finishes. The child JVM receives a classpath consisting of the application classes and JARs in `lib`; the application receives the system property `app.profile=test` and two arguments `--mode` and `batch`. stdout and stderr are written to two log files. If the program returns a non-zero exit code or exceeds the timeout, the task fails and the `run` target is marked as failed.

You can override the default profile using a command-line property:

```sh
ant -Dprofile=production run
```

## 14. Common Errors and How to Fix Them

| Symptom | Common Cause | Resolution |
|---|---|---|
| Ant reports main class not found | Incorrect `classname` or classpath missing the directory containing `.class` files | Check the package and class name, and add the correct output directory to the classpath |
| Main class runs but cannot find dependencies | Runtime classpath missing required JARs | Add the JARs to the path of the `<java>` task |
| Application does not receive arguments properly | Improper use of `arg line` or combining multiple values into one arg | Use individual `<arg value="..."/>` elements and inspect the `args` array |
| `System.getProperty` returns `null` | `<sysproperty>` not declared or `<arg>` used by mistake | Use `<sysproperty key="..." value="..."/>` for system properties |
| `-Xmx` option has no effect | Program is running without fork | Set `fork="true"` to pass JVM startup options |
| Build still succeeds even though application returned an error code | `failonerror` is `false` or result property is not handled | Set `failonerror="true"` or explicitly check `resultproperty` |
| Application cannot find relative configuration files | Working directory is not as expected | Set `dir` when forking and use paths relative to that directory |
| Logs do not appear | Log directory not created or wrong redirection attribute | Create the directory beforehand with `<mkdir>` and check `output`/`error` |
| Process runs too long | Application is hung or waiting on I/O | Determine a reasonable execution time and set `timeout` as appropriate |
| Running executable JAR fails due to missing libraries | JAR does not declare runtime dependencies in the manifest or release package | Check the manifest and library packaging; do not assume a nested classpath supplements `java -jar` |

## 15. Checklist When Using the `<java>` Task

- [ ] `classname` is the fully qualified name of a class containing `public static void main(String[] args)`.
- [ ] The run target depends on the compile target when fresh bytecode is needed.
- [ ] The classpath includes the classes directory and required runtime dependencies.
- [ ] `fork` is chosen based on the need for a separate JVM, JVM arguments, and process lifecycle.
- [ ] Application arguments are passed with `<arg>`; system properties with `<sysproperty>`; JVM options with `<jvmarg>`.
- [ ] The working directory is specified if the application reads relative paths.
- [ ] `failonerror` and `resultproperty` are configured according to the build policy.
- [ ] Timeout and log redirection are configured when the application runs long or diagnostic output must be saved.
- [ ] If running a JAR, the manifest has `Main-Class` and runtime dependencies are properly configured.
- [ ] The run command in the Ant target has been verified on the target environment.

The `<java>` task integrates launching Java programs into the buildfile. Using `classname` to run a class with `main`, providing the proper classpath, passing each parameter type via the appropriate element, and clearly deciding how to handle the process make the run target reproducible and easy to diagnose when errors occur.
