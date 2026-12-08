# Distinguishing Ant's JVM and the Application JVM with `fork`

Apache Ant is itself a Java application. When you run `ant build`, Ant itself is operating inside a JVM. In a buildfile, the `<java>` task can invoke the `main()` method of a Java class. The key question is whether that application class runs inside the JVM currently running Ant or is launched in a separate JVM.

The `fork` attribute of the `<java>` task determines this choice. By default, `fork="false"`: Ant executes the Java class in the same JVM process as Ant. When `fork="true"` is set, Ant launches a child Java process with its own JVM for the application. The two modes affect memory, system properties, classpath, JVM options, error isolation, and how the build waits for the program to finish.

## 1. Two JVMs in a Build Process

When Ant runs, a single JVM controls the entire build:

```text
ant build
   |
   v
Ant's JVM
   |
   +-- reads build.xml
   +-- runs targets
   +-- executes javac, copy, jar, ... tasks
   +-- executes java task
```

The `<java>` task has two ways to execute an application class:

**Without forking (`fork="false"`)**: `main()` code is invoked inside the process running Ant. There is no second application JVM.

```text
Ant Process
└── Ant's JVM
    ├── Ant runtime and tasks
    └── application class invoked by the <java> task
```

**With forking (`fork="true"`)**: Ant spawns a child Java process. The child process has its own heap, runtime, and lifecycle.

```text
Ant Process                            Child Java Process
└── Ant's JVM  -- launches --------->  └── Application JVM
    ├── orchestrates build                 └── calls main()
    └── waits for result (default)             └── exits when done
```

In both cases, `<java>` remains a task controlled by Ant. The difference lies in the process boundary and the JVM used to execute the application class.

## 2. Running in Ant's JVM with `fork=false`

When `fork` is not enabled, Ant invokes the application class in the current JVM. This is the default value, though you can write `fork="false"` explicitly to make the intent clear to readers of the buildfile:

```xml
<target name="run-in-process" depends="compile">
    <java classname="com.example.app.Main" fork="false">
        <classpath>
            <pathelement location="build/classes" />
            <fileset dir="lib">
                <include name="*.jar" />
            </fileset>
        </classpath>
        <arg value="--profile" />
        <arg value="development" />
    </java>
</target>
```

The task calls `com.example.app.Main.main()` with two application arguments, `--profile` and `development`. The nested classpath helps Ant locate the main class and the classes needed by the application.

Because it runs in the same process, the application does not have an independent JVM heap. Process-level state such as system properties, default locale, default timezone, threads, shutdown hooks, and certain global settings can affect Ant or subsequent tasks. Class loading may use Ant's own classloader, but a separate classloader does not create a process boundary.

This mode suits small programs, short-lived tasks, and application code designed to run safely inside the build tool's JVM. It also avoids the overhead of starting a new Java process.

### Limitations to Keep in Mind

- You cannot select a different Java executable solely for the application because it uses the JVM that launched Ant.
- You cannot allocate a separate heap for the application using `maxmemory`.
- JVM startup options such as `jvmarg` do not apply the way they do when creating a child JVM.
- Bugs that mutate global process state can affect subsequent tasks.
- An application that runs indefinitely or keeps non-daemon threads alive can prevent the Ant process from exiting as expected.

In particular, avoid writing in-process programs that terminate the entire process, such as calling `System.exit()`, or modify global settings without restoring them. This JVM serves all of Ant, not a private runtime belonging only to the application.

## 3. Running in a Separate JVM with `fork=true`

When `fork="true"` is enabled, Ant launches a new Java process to execute the application class:

```xml
<target name="run-forked" depends="compile">
    <java classname="com.example.app.Main"
          fork="true"
          failonerror="true"
          timeout="60000"
          maxmemory="512m">

        <jvmarg value="-Xms128m" />
        <sysproperty key="app.profile" value="production" />

        <classpath>
            <pathelement location="build/classes" />
            <fileset dir="lib">
                <include name="*.jar" />
            </fileset>
        </classpath>

        <arg value="--port" />
        <arg value="8081" />
    </java>
</target>
```

In this example:

- `fork="true"` instructs Ant to create a separate application JVM.
- `maxmemory="512m"` sets the maximum heap limit for the child JVM.
- `<jvmarg>` passes startup options to the Java executable, here setting the initial heap.
- `<sysproperty>` sets a system property for the application process.
- `<classpath>` supplies compiled classes and required libraries.
- `<arg>` passes arguments to the `main()` method.
- `timeout="60000"` sets a maximum wait time of 60,000 milliseconds for the forked process.
- `failonerror="true"` instructs the build to fail if the program exits with a non-zero code.

Ant normally waits for the child process to finish before continuing the target. After the program completes, Ant can inspect the exit code and decide whether the build continues or fails according to the configuration.

## 4. Distinguishing Application Arguments, JVM Arguments, and System Properties

Within the `<java>` task, nested elements have distinct meanings. Placing a value in the wrong element is a common configuration error.

| Element | Where the Value Goes | Example |
|---|---|---|
| `<arg>` | Arguments of `main(String[] args)` | `--port`, `8081` |
| `<jvmarg>` | Child JVM startup options | `-Xms128m`, `-Xmx512m` |
| `<sysproperty>` | Application system properties | `app.profile=production` |
| `<env>` | Child process environment variables | `APP_REGION=ap-southeast-1` |
| `<classpath>` | Application classes and libraries to load | `build/classes`, `lib/*.jar` |

Example passing all types of values:

```xml
<java classname="com.example.app.Main" fork="true">
    <jvmarg value="-Xmx768m" />
    <sysproperty key="app.mode" value="batch" />
    <env key="APP_REGION" value="ap-southeast-1" />
    <classpath>
        <pathelement location="build/classes" />
        <pathelement location="lib/application-api.jar" />
    </classpath>
    <arg value="--input" />
    <arg file="data/input.csv" />
</java>
```

In the Java class, you can read the data accordingly:

```java
public class Main {
    public static void main(String[] args) {
        String mode = System.getProperty("app.mode");
        String region = System.getenv("APP_REGION");

        System.out.println("Mode: " + mode);
        System.out.println("Region: " + region);
        System.out.println("First argument: " + args[0]);
    }
}
```

`System.getProperty()` reads system properties passed via `<sysproperty>`; `System.getenv()` reads environment variables passed via `<env>`; and `args` receives values from `<arg>`. These values are not interchangeable.

## 5. Classpath in Both Modes

An application needs a classpath to locate its main class and dependencies. The `<java>` task lets you declare the classpath via the `classpath` attribute, `classpathref` attribute, or nested `<classpath>` element.

When `fork="false"`, Ant uses its classloader mechanism in the current process to load the application class and dependent classes. When `fork="true"`, the classpath is passed to the child Java process. In both modes, the classpath must contain the main class and the libraries the program requires.

Example using a reusable Path:

```xml
<path id="application.classpath">
    <pathelement location="build/classes" />
    <fileset dir="lib">
        <include name="*.jar" />
    </fileset>
</path>

<target name="run-in-process">
    <java classname="com.example.app.Main"
          classpathref="application.classpath">
    </java>
</target>

<target name="run-forked">
    <java classname="com.example.app.Main"
          fork="true"
          classpathref="application.classpath"
          failonerror="true" />
</target>
```

Sharing a Path allows both targets to use the same set of libraries while still choosing the JVM boundary as needed. If the application requires dependencies different from Ant or Ant task libraries, declare the application classpath explicitly rather than relying on the build tool's internal classpath.

## 6. Selecting the Executable and Configuring the Child JVM

When forking, you can specify the Java executable using the `jvm` attribute. If omitted, Ant uses the Java executable matching the runtime currently running Ant according to its default mechanism.

```xml
<property environment="env" />

<target name="run-with-selected-jvm">
    <java classname="com.example.app.Main"
          fork="true"
          jvm="${env.JAVA_HOME}/bin/java"
          maxmemory="1g"
          failonerror="true">
        <jvmarg value="-Xms256m" />
        <classpath location="build/classes" />
    </java>
</target>
```

The executable path in the example illustrates a Unix-like environment. On Windows, the Java executable is typically `java.exe` in the `bin` directory; configure the path to match the operating system or use the default when a separate runtime is not needed.

Several attributes and elements are meaningful when creating a new process:

| Configuration | Purpose |
|---|---|
| `jvm` | Selects the Java executable to invoke |
| `maxmemory` | Sets the maximum heap limit |
| `<jvmarg>` | Passes JVM options such as heap, GC, or JVM-style system properties |
| `clonevm` | Instructs the child JVM to inherit appropriate VM settings from Ant's running JVM |
| `timeout` | Limits the wait time for the child process |
| `newenvironment` and `<env>` | Controls environment variables of the child process |

`clonevm` does not mean sharing the same heap or static variables with Ant. It copies certain startup settings to the new JVM; the child process still has independent memory and lifecycle. When explicit control is needed, declare the required `jvmarg`, `sysproperty`, and environment variables directly.

## 7. System Properties and Global State

System properties are key-value pairs in the `System` object, such as `user.timezone`, `file.encoding`, or application-defined properties.

When an application runs in-process, it shares the JVM process with Ant. Changes to the JVM's global state can impact other tasks running afterward. When an application runs forked, the child process's system properties are isolated from the Ant process; changes in the child JVM do not directly modify the parent JVM's `System.getProperties()`.

Example setting dedicated properties for a forked application:

```xml
<java classname="com.example.app.Main" fork="true">
    <sysproperty key="app.config" value="config/production.yml" />
    <sysproperty key="user.timezone" value="UTC" />
    <classpath location="build/classes" />
</java>
```

This allows the application to run with its own timezone configuration without altering the Ant process's default timezone. However, process isolation does not isolate external resources such as files, databases, sockets, or network services; both processes can still access and modify them concurrently.

## 8. Exit Codes, Timeouts, and Process Lifecycle

When forked, the `<java>` task can observe program termination and the child process's exit code. `failonerror="true"` instructs Ant to mark the build as failed if the application returns a non-zero exit code.

```xml
<java classname="com.example.batch.ImportMain"
      fork="true"
      failonerror="true"
      timeout="300000">
    <classpath location="build/classes" />
    <arg value="data/import.csv" />
</java>
```

Here Ant waits up to 300,000 milliseconds (5 minutes). If the program does not finish within that time, the task handles the timeout according to Ant's mechanism and the build cannot treat the run step as a normal success.

If you need to record the exit code for further processing, the task supports the `resultproperty` attribute in appropriate execution modes:

```xml
<target name="run-check">
    <java classname="com.example.batch.CheckMain"
          fork="true"
          failonerror="false"
          resultproperty="check.exit.code">
        <classpath location="build/classes" />
    </java>
</target>

<target name="inspect-result" depends="run-check">
    <echo message="Application exit code: ${check.exit.code}" />
</target>
```

When using `resultproperty`, design targets around the exit code and handle the case where the property is not set. If you want the build to stop immediately when the program returns an error, `failonerror="true"` is usually clearer.

## 9. When to Choose `fork=false` vs `fork=true`?

Choosing the mode depends on the level of independence the program needs relative to Ant.

| Criterion | `fork="false"` | `fork="true"` |
|---|---|---|
| Executing JVM | JVM running Ant | New JVM in a child process |
| Heap | Shares heap with Ant | Separate heap, configurable with `maxmemory` |
| System properties | Same process scope | Isolated to child process |
| JVM executable | Cannot choose separately | Can specify via `jvm` |
| JVM arguments | Does not launch a new JVM | Can pass via `<jvmarg>` |
| Error and runtime state isolation | Lower, can affect Ant | Better at the process level |
| Startup overhead | Lower | Incurs process/JVM creation cost |
| Suitable for | Small, fast tasks safe in the current JVM | Applications needing an independent runtime, memory, or state |

Consider `fork="true"` when:

- The application needs its own heap or dedicated GC options.
- It must run on a different JDK/JRE than Ant's JVM.
- The program modifies system properties, locale, timezone, or global state.
- You want to control the exit code and timeout of an application process.
- The application has a lifecycle or dependencies that easily conflict with Ant's runtime.

`fork="false"` is suitable when the program is a short task, does not mutate global state, and does not require dedicated JVM options. Do not enable forking out of habit if a process boundary is unnecessary, since creating a new JVM has time and resource costs.

## 10. Example Buildfile with Two Execution Modes

A project can define two targets running the same main class in two modes. The first target runs in Ant's JVM; the second runs in a separate process:

```xml
<project name="java-fork-example" default="run-forked">

    <property name="classes.dir" value="build/classes" />

    <path id="app.classpath">
        <pathelement location="${classes.dir}" />
        <fileset dir="lib">
            <include name="*.jar" />
        </fileset>
    </path>

    <target name="compile">
        <mkdir dir="${classes.dir}" />
        <javac srcdir="src"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false" />
    </target>

    <target name="run-in-process" depends="compile">
        <java classname="com.example.app.Main"
              classpathref="app.classpath"
              fork="false">
            <arg value="--mode" />
            <arg value="local" />
        </java>
    </target>

    <target name="run-forked" depends="compile">
        <java classname="com.example.app.Main"
              classpathref="app.classpath"
              fork="true"
              maxmemory="512m"
              timeout="120000"
              failonerror="true">
            <jvmarg value="-Xms128m" />
            <sysproperty key="app.mode" value="isolated" />
            <arg value="--mode" />
            <arg value="batch" />
        </java>
    </target>

</project>
```

Invocation:

```shell
# Run the class inside Ant's JVM
ant run-in-process

# Run the class in a separate JVM
ant run-forked
```

Both targets use the same classpath and main class, but pass different arguments and runtime settings. This is a useful way to compare the application's behavior when running in-process versus running independently.

## 11. Common Errors When Using `fork`

| Symptom | Common Cause | Resolution |
|---|---|---|
| Application does not receive `-Xmx` | Running with `fork="false"`; no new JVM to receive JVM arguments | Enable `fork="true"` and set `maxmemory` or `<jvmarg>` |
| Main class not found in child JVM | Classpath not declared or incorrect path | Check `classpath`, `classpathref`, and class output location |
| Application runs with an unexpected JDK | Ant is using the default executable | Point `jvm` to the desired Java executable when forking |
| System property changes affect subsequent tasks | Application runs in-process inside Ant's JVM | Use fork to isolate system properties or restore state after running |
| Build continues even though application returns an error code | `failonerror` is disabled or exit code handled via `resultproperty` | Enable `failonerror="true"` or inspect the exit code explicitly |
| Task waits indefinitely without finishing | Application does not exit or has threads keeping the process alive | Use `timeout` when forking and inspect the application's thread lifecycle |
| Application needs an environment variable but does not see it | `<env>` not declared or child process configured with a clean environment | Check `newenvironment` and declare the needed variables |
| Used fork expecting file or database isolation | Fork only creates a process/JVM boundary | Manage external resources such as files, ports, databases, and shared data separately |

When debugging, first determine whether the application is running in-process or forked. Then check the executable, classpath, JVM arguments, system properties, environment variables, and exit code. Clearly distinguishing the two JVMs prevents wasting time debugging the classpath when the actual cause is an unapplied JVM option.

## 12. Process for Choosing and Configuring `fork`

When adding a `<java>` task to a buildfile, you can follow this sequence:

1. Determine whether the application needs its own JVM, separate heap, or dedicated JVM options.
2. If not needed, use `fork="false"` or keep the default and ensure the application does not interfere with Ant's global state.
3. If process isolation is needed, set `fork="true"` and choose the executable via `jvm` if the default runtime is unsuitable.
4. Declare the application classpath explicitly, independent of Ant's internal classpath.
5. Set JVM options with `<jvmarg>`, system properties with `<sysproperty>`, environment variables with `<env>`, and `main()` arguments with `<arg>`.
6. For forked processes, set a timeout and exit-code policy matching the build requirements.
7. Test both success and failure cases to confirm Ant handles the application lifecycle as expected.

`fork` determines whether an application shares a JVM with Ant or runs in a separate JVM. When running in-process, the application shares process-level state with the build tool; when forked, the application has its own heap, system properties, and lifecycle. Choosing the right mode helps the build control resources, runtime configuration, and execution errors more clearly.
