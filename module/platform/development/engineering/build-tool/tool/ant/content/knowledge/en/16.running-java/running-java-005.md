# Passing System Properties, Environment Variables, and Working Directory

When Apache Ant runs a Java program, the build file often needs to pass configuration into the JVM, supply environment variables, and select the directory the program treats as its current directory. These three tasks correspond to three distinct mechanisms: Java system properties, operating-system environment variables, and the working directory.

In Ant, the configuration syntax depends on whether you use the `<java>` task to run a Java class or `<exec>` to invoke the `java` command as an external program. Understanding this boundary prevents cases where the build file declares a property but the application cannot read it, or where relative paths point to the wrong location.

## 1. Distinguishing the Three Configuration Types

Before writing the task, determine which type the value you need to pass belongs to:

| Type | Purpose | How the Java Application Reads It |
|---|---|---|
| Ant property | Configuration value used within the build file, e.g., `${app.profile}` | Does not automatically appear in the application; must be forwarded explicitly |
| Java system property | Configuration belonging to the JVM, e.g., `app.profile=development` | `System.getProperty("app.profile")` |
| Environment variable | Configuration belonging to the process environment, e.g., `APP_PROFILE` | `System.getenv("APP_PROFILE")` |
| Working directory | Current directory of the process, used to resolve relative paths | `Path.of(".").toAbsolutePath()` or `user.dir` for inspection |

Ant properties and Java system properties share similar names, but they are not the same data store. For example, declaring:

```xml
<property name="app.profile" value="development"/>
```

only allows Ant to substitute `${app.profile}` inside the build file. The Java application does not automatically see that property. To make it readable via `System.getProperty`, it must be passed to the JVM with `<sysproperty>` or a `-D` argument.

Similarly, environment variables do not automatically become Java system properties. The application must call the `System.getenv` API. Meanwhile, the working directory is an OS-level process state, not a property type that can be substituted arbitrarily.

## 2. Passing Java System Properties with `<sysproperty>`

When using the `<java>` task, the nested `<sysproperty>` element passes a key/value pair to the JVM running the program. `key` is the system property name; `value` is the value substituted by Ant from the build file.

```xml
<project name="run-with-system-properties" default="run">
    <property name="app.profile" value="development"/>
    <property name="app.config" location="${basedir}/config/app.properties"/>

    <target name="run">
        <java classname="com.example.Main"
              fork="true"
              failonerror="true">
            <classpath>
                <pathelement location="${basedir}/build/classes"/>
                <pathelement location="${basedir}/lib/application.jar"/>
            </classpath>

            <sysproperty key="app.profile" value="${app.profile}"/>
            <sysproperty key="app.config" value="${app.config}"/>
        </java>
    </target>
</project>
```

In this example, Ant substitutes `${app.profile}` and `${app.config}` before launching the program. The child JVM receives the two corresponding system properties. The application reads them as follows:

```java
public class Main {
    public static void main(String[] args) {
        String profile = System.getProperty("app.profile");
        String configFile = System.getProperty("app.config");

        System.out.println("Profile: " + profile);
        System.out.println("Config: " + configFile);
    }
}
```

If the property is not passed to the JVM and no default is supplied in the application, `System.getProperty("app.profile")` returns `null`. You can specify a default value when reading:

```java
String profile = System.getProperty("app.profile", "local");
```

`fork="true"` creates a separate JVM to run the program. This is the right choice when you need an isolated execution environment, need to pass environment variables, or need to set a working directory for the Java process. The `<java>` task runs non-forked by default; when not forked, Java code runs in Ant's JVM, so there is no separate child process to isolate configuration.

### Passing Multiple Properties

You can declare multiple `<sysproperty>` elements in the same task. Each element corresponds to one name-value pair:

```xml
<java classname="com.example.Main" fork="true" failonerror="true">
    <sysproperty key="app.profile" value="${app.profile}"/>
    <sysproperty key="app.region" value="ap-southeast-1"/>
    <sysproperty key="app.feature.audit" value="true"/>
</java>
```

These properties are accessed individually via `System.getProperty`. They do not modify the original Ant properties, nor do they automatically write values back from the application to the build file.

## 3. Passing Environment Variables with `<env>`

Environment variables belong to the process environment. Inside a `<java>` task running a forked JVM, use the nested `<env>` element to set variables that the child program will receive.

```xml
<project name="run-with-environment" default="run">
    <property name="app.profile" value="development"/>
    <property name="runtime.home" location="${basedir}/runtime"/>

    <target name="run">
        <java classname="com.example.Main"
              fork="true"
              failonerror="true">
            <classpath>
                <pathelement location="${basedir}/build/classes"/>
            </classpath>

            <env key="APP_PROFILE" value="${app.profile}"/>
            <env key="APP_HOME" value="${runtime.home}"/>
        </java>
    </target>
</project>
```

The Java application reads these variables using `System.getenv`:

```java
String profile = System.getenv("APP_PROFILE");
String appHome = System.getenv("APP_HOME");
```

If the variable does not exist in the process environment, `System.getenv("APP_PROFILE")` returns `null`. Environment variable names are conventionally uppercase with words separated by underscores, though variable naming and case sensitivity depend on the operating system.

### Reading Existing Environment Variables on the Machine Running Ant

If the build file needs to read existing environment variables to construct configuration, you can import them as Ant properties using the `environment` attribute of the `<property>` task:

```xml
<property environment="env"/>

<target name="show-path">
    <echo message="PATH on Ant host: ${env.PATH}"/>
</target>
```

With the `env` prefix, Ant creates properties such as `${env.PATH}` or `${env.HOME}` from the current environment. This import only lets the build file read the values. If you want to forward a value to the child Java process, you still must declare `<env>` inside the task:

```xml
<property environment="env"/>

<java classname="com.example.Main" fork="true">
    <env key="ORIGINAL_PATH" value="${env.PATH}"/>
</java>
```

Do not confuse `<property environment="env"/>` with `<env .../>`: the first reads the Ant process's environment into build properties; the second sets environment variables for the process launched by the task.

## 4. Setting the Working Directory with `dir`

The working directory is the current directory of the process. When an application opens a file using a relative path, that path is resolved relative to the process's working directory, not automatically relative to the location of `build.xml`.

With the `<java>` task, set the `dir` attribute to choose the execution directory for the forked JVM:

```xml
<project name="run-from-runtime-directory" default="run">
    <property name="runtime.dir" location="${basedir}/runtime"/>

    <target name="run">
        <mkdir dir="${runtime.dir}"/>

        <java classname="com.example.Main"
              fork="true"
              failonerror="true"
              dir="${runtime.dir}">
            <classpath>
                <pathelement location="${basedir}/build/classes"/>
            </classpath>
        </java>
    </target>
</project>
```

Suppose the application runs:

```java
Path config = Path.of("config", "app.properties");
System.out.println(config.toAbsolutePath());
```

With the working directory set to `${basedir}/runtime`, the relative path `config/app.properties` is resolved as a file beneath the `runtime` directory. If you want to reference files relative to the project location, pass an absolute path using a property like `${basedir}` or `${app.config}` instead of relying on the current directory.

### `dir` and `${basedir}` Solve Two Different Problems

- `${basedir}` is an Ant property representing the project build's base directory. Use it to construct stable paths to files within the project.
- `dir` on a child-process task sets the working directory of that process. It affects how the child process resolves relative paths.

For example, even if the Java task runs from the `runtime` directory, Ant can still use `${basedir}/config/app.properties` to reference a configuration file at the project root. Setting `dir` does not change the Ant project's `basedir`, nor does it change the current working directory of the Ant process running the build.

`dir` is meaningful when the task runs a forked process. If `<java>` runs non-forked, application code shares Ant's JVM and cannot have a separate working directory set by the task. Use `fork="true"` if the application needs an independent working directory.

## 5. Combining System Properties, Environment Variables, and Working Directory

In practice, an application may use a system property to select a profile, an environment variable to identify a data directory, and the working directory to read relative files. All three can be configured in a single task:

```xml
<project name="configured-java-application" default="run">
    <property name="app.profile" value="development"/>
    <property name="runtime.dir" location="${basedir}/runtime"/>
    <property name="app.config" location="${basedir}/config/app.properties"/>

    <target name="run">
        <mkdir dir="${runtime.dir}"/>

        <java classname="com.example.Main"
              fork="true"
              failonerror="true"
              dir="${runtime.dir}">
            <classpath>
                <pathelement location="${basedir}/build/classes"/>
                <pathelement location="${basedir}/lib/application.jar"/>
            </classpath>

            <!-- JVM configuration. -->
            <sysproperty key="app.profile" value="${app.profile}"/>
            <sysproperty key="app.config" value="${app.config}"/>

            <!-- Process environment configuration. -->
            <env key="APP_PROFILE" value="${app.profile}"/>
            <env key="APP_DATA_DIR" value="${runtime.dir}/data"/>

            <arg value="--check-configuration"/>
        </java>
    </target>
</project>
```

Inside the application:

```java
String profileProperty = System.getProperty("app.profile");
String configProperty = System.getProperty("app.config");

String profileEnvironment = System.getenv("APP_PROFILE");
String dataDirectory = System.getenv("APP_DATA_DIR");

Path relativeLog = Path.of("logs", "application.log");
Path absoluteLog = relativeLog.toAbsolutePath();
```

In this example, `app.profile` and `app.config` are system properties; `APP_PROFILE` and `APP_DATA_DIR` are environment variables; and `relativeLog` is resolved from the working directory `${basedir}/runtime`. Passing the same profile via both a system property and an environment variable is only necessary if the application or libraries use both mechanisms. If the application reads only one type, configure only that type to avoid two sources of truth that can drift apart.

## 6. When Invoking Java via the `<exec>` Task

The `<exec>` task runs an external program. If the executable is `java`, Ant does not treat the command like the `<java>` task. Therefore, system properties must be passed as `-Dkey=value` JVM arguments, environment variables use `<env>`, and the working directory uses the `dir` attribute of `<exec>`.

```xml
<project name="execute-java-command" default="run">
    <property name="runtime.dir" location="${basedir}/runtime"/>
    <property name="app.profile" value="development"/>

    <target name="run">
        <mkdir dir="${runtime.dir}"/>

        <exec executable="java"
              dir="${runtime.dir}"
              failonerror="true">
            <!-- JVM arguments must appear before the class name or -jar. -->
            <arg value="-Dapp.profile=${app.profile}"/>
            <arg value="-Dapp.config=${basedir}/config/app.properties"/>
            <arg value="-cp"/>
            <arg path="${basedir}/build/classes"/>
            <arg value="com.example.Main"/>
            <arg value="--check-configuration"/>

            <env key="APP_PROFILE" value="${app.profile}"/>
        </exec>
    </target>
</project>
```

When running a JAR file, the corresponding command order is `java -Dapp.profile=development -jar application.jar`. `-D` options must precede `-jar` or the main class name; placing them after the class name turns them into application arguments rather than JVM options.

| Requirement | `<java>` Task | `<exec>` Task Invoking `java` |
|---|---|---|
| System property | `<sysproperty key="..." value="..."/>` | `<arg value="-Dkey=value"/>` |
| Environment variable | `<env key="..." value="..."/>` | `<env key="..." value="..."/>` |
| Working directory | `dir="..."` | `dir="..."` |
| Application arguments | `<arg value="..."/>` | `<arg value="..."/>` |
| Fail build when program returns error code | `failonerror="true"` | `failonerror="true"` |

Choose `<java>` when the main purpose is to run a Java class or JAR and you want Ant to provide JVM configuration directly. Use `<exec>` when you need to invoke an external executable in a general way or want to describe the full command line just as run from a terminal.

## 7. Observing Values in the Application and Troubleshooting

When the application reads the wrong configuration, print each source separately to see how far the value was propagated:

```java
System.out.println("app.profile property = "
        + System.getProperty("app.profile"));
System.out.println("APP_PROFILE environment = "
        + System.getenv("APP_PROFILE"));
System.out.println("user.dir = " + System.getProperty("user.dir"));
System.out.println("current path = " + Path.of(".").toAbsolutePath());
```

Common mistakes:

1. **Declaring an Ant property but the application receives `null`.** Ant properties are only used inside the build file. Forward them via `<sysproperty>` or `<env>` depending on which API the application calls.
2. **Using `System.getProperty` to read an environment variable.** Use `System.getenv("NAME")` for environment variables; use `System.getProperty("name")` for Java system properties.
3. **Setting `<env>` without forking the JVM.** Environment variables belong to the process environment. Use `fork="true"` when running with `<java>` and needing to configure the child Java process's environment.
4. **Setting `dir` but paths still do not change.** Check whether the task is running forked, and verify which process is performing the file operation. A child task's `dir` does not change Ant's current directory.
5. **Using relative paths with incorrect assumptions.** Relative paths are resolved against the process's working directory. Use `${basedir}` or a property created with `location` when you need stable paths within the project.
6. **Trying to change the working directory via `-Duser.dir`.** `user.dir` is a system property that typically reflects the working directory when the JVM started; setting this value is not a reliable way to change the OS-level working directory. Use `dir` on the process-launching task.
7. **Placing `-D` in the wrong position when using `<exec>`.** JVM options must appear before the class name or `-jar`. After the class name, they are passed as application arguments.
8. **Working directory does not exist yet.** The `dir` attribute selects the directory for the process; it does not replace creating the directory. Use `<mkdir>` before running if the build needs to create that directory.

## 8. Selection Workflow

When configuring a Java execution, you can follow this sequence:

1. Determine whether the application reads the value using `System.getProperty` or `System.getenv`.
2. Declare the source value in an Ant property if it needs to be reused in the build file.
3. Choose `<java>` or `<exec>` according to how the program is run; pass system properties via `<sysproperty>` or `-D` respectively.
4. Pass environment variables with `<env>` if the application reads from the process environment.
5. Set the working directory with `dir` when the application uses relative paths; use `${basedir}` or `location` for files requiring stable references.
6. Use `fork="true"` with `<java>` when you need a separate JVM process, isolated environment variables, or a separate working directory.
7. Print the observed values from the application during troubleshooting to confirm each mechanism received the right data.

## References

- [Apache Ant Manual — Java Task](https://ant.apache.org/manual/Tasks/java.html): `fork` and `dir` attributes, `sysproperty`, `env`, and `arg` elements, and running Java classes/JARs.
- [Apache Ant Manual — Exec Task](https://ant.apache.org/manual/Tasks/exec.html): invoking external programs, setting the working directory, and environment variables.
- [Apache Ant Manual — Properties](https://ant.apache.org/manual/properties.html): Ant properties and importing environment variables using the `environment` attribute.
- [Java API — System](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html): `getProperty`, `getenv`, and JVM system information.
