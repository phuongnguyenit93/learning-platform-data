# Declaring Properties and Referencing Them with `${...}`

In a `build.xml` file, multiple targets and tasks often share values such as the source directory, compiled classes directory, JAR file name, application version, or classpath. Writing each value directly everywhere makes the configuration hard to read and prone to inconsistency when the project changes. Apache Ant provides **properties** to name these values and reference them using the `${...}` syntax.

Properties are a foundational concept in Ant. Understanding how to declare, expand, and process properties helps you structure a buildfile clearly, pass configuration from the command line, load settings from separate files, and avoid bugs caused by declaration order or property immutability.

## 1. What is a property?

A property is a **name** and **value** pair that Ant stores in the project during a build. Tasks and targets can use that name to retrieve the value.

Example:

```xml
<property name="app.name" value="hello-ant"/>
<property name="build.dir" value="build"/>
```

The two lines above declare:

| Property name | Value |
|---|---|
| `app.name` | `hello-ant` |
| `build.dir` | `build` |

Once declared, the value can be used in multiple places in the buildfile. Instead of repeating the string `build`, we reference the `build.dir` property.

Properties are commonly used to store:

- Application name, module name, or release version.
- Source, resource, build, and distribution directory paths.
- Output JAR or WAR file names.
- Environment configurations such as `dev`, `test`, `staging`, or `production`.
- Values that toggle a behavior on or off, such as `skip.tests` or `debug.enabled`.
- Classpaths, tool names, or parameters used across multiple targets.

Ant properties have string values. A value that looks like a number, path, or Boolean is still stored as text; the task receiving the value interprets it according to its own requirements.

## 2. Declaring properties with `name` and `value`

The most basic way to declare a property is using the `property` task with the `name` and `value` attributes:

```xml
<property name="app.name" value="hello-ant"/>
<property name="app.version" value="1.0.0"/>
<property name="environment" value="development"/>
```

- `name` is the name used to reference the property.
- `value` is the string value assigned to that name.

Property names are usually named using a dot-separated convention to represent configuration groups, such as `app.name`, `src.dir`, or `build.classes.dir`. Dots only make names easier to organize and read; they do not create a separate object structure or namespace in Ant.

Property names are case-sensitive. For example, `app.name` and `APP.NAME` are two different names. Therefore, choose a consistent naming style and use the exact same spelling at both declaration and reference sites.

### 2.1. Declaring properties in a project

The `property` task is usually placed at the project level, outside targets, so that the values are available to all targets in the buildfile:

```xml
<project name="hello-ant" default="compile" basedir=".">

    <property name="app.name" value="hello-ant"/>
    <property name="src.dir" value="src/main/java"/>
    <property name="build.dir" value="build"/>

    <target name="compile">
        <echo message="Building ${app.name}"/>
    </target>

</project>
```

When Ant loads the buildfile, project-level configuration tasks are processed before running targets. Therefore, the `compile` target can reference `${app.name}`.

Properties can also be declared inside a target. In that case, the `property` task is only executed when the target runs. However, because Ant properties are immutable, placing a property inside a target does not turn it into a local variable that can change each time the target runs. When organizing shared configuration, placing properties at the top of the project generally makes the order and scope of usage easier to understand.

## 3. Referencing properties with `${...}`

After declaring a property named `build.dir`, you reference its value using the syntax:

```text
${build.dir}
```

The part between `${` and `}` is the property name. Ant replaces this expression with the current value of the property when processing buildfile content that supports property expansion.

Example:

```xml
<project name="hello-ant" default="prepare">
    <property name="app.name" value="hello-ant"/>
    <property name="build.dir" value="build"/>

    <target name="prepare">
        <mkdir dir="${build.dir}"/>
        <echo message="Preparing ${app.name} in ${build.dir}"/>
    </target>
</project>
```

When running the `prepare` target, Ant resolves the references and performs the operations corresponding to the declared values. With the configuration above, the `build` directory is created and the message displays content corresponding to the application name and build directory.

### 3.1. Referencing in XML attributes

Property expansion is commonly used in task attribute values:

```xml
<property name="src.dir" value="src/main/java"/>
<property name="classes.dir" value="build/classes"/>

<target name="compile">
    <javac srcdir="${src.dir}" destdir="${classes.dir}"/>
</target>
```

`javac` receives values from the properties to know the source directory and output directory. When paths need to change, you edit the property declaration or pass values externally instead of modifying each task.

### 3.2. Referencing in task content

Properties can also appear in the content of certain tasks, such as `echo`:

```xml
<property name="release.version" value="2.4.0"/>

<target name="show-version">
    <echo message="Release version: ${release.version}"/>
</target>
```

When the target runs, Ant prints the value of the property. This is a simple way to inspect configuration during a build.

### 3.3. Combining multiple properties

A property can reference other properties:

```xml
<property name="build.dir" value="build"/>
<property name="classes.dir" value="${build.dir}/classes"/>
<property name="reports.dir" value="${build.dir}/reports"/>
<property name="jar.file" value="${build.dir}/dist/hello-ant.jar"/>
```

The subsequent values are built from `build.dir`. If `build.dir` already has the value `build`, then `classes.dir` receives `build/classes`, `reports.dir` receives `build/reports`, and `jar.file` receives `build/dist/hello-ant.jar`.

This is a way to create configuration with clear relationships: changing the root directory can change many dependent paths.

## 4. Declaring path properties with `location`

When a property represents a file or directory path, Ant provides the `location` attribute:

```xml
<property name="src.dir" location="src/main/java"/>
<property name="build.dir" location="build"/>
<property name="classes.dir" location="${build.dir}/classes"/>
```

`location` represents a file or directory location. Relative paths are resolved against the project's `basedir`, and the value is normalized into an absolute path. This is useful when a task requires an explicit file location.

Example:

```xml
<project name="hello-ant" basedir=".">
    <property name="src.dir" location="src/main/java"/>
    <property name="build.dir" location="build"/>

    <target name="show-paths">
        <echo message="Source: ${src.dir}"/>
        <echo message="Build: ${build.dir}"/>
    </target>
</project>
```

If the project is located at `/workspace/hello-ant`, properties declared with `location` will represent the corresponding locations under that project directory. On Windows, Ant returns paths in the format appropriate for the operating system.

### 4.1. Distinguishing `value` and `location`

Both attributes can be used to declare properties, but their meanings differ:

| Declaration | Interpretation |
|---|---|
| `<property name="build.dir" value="build"/>` | The string value is `build` |
| `<property name="build.dir" location="build"/>` | The location of directory `build`, resolved to an absolute path relative to `basedir` |

If a task takes a path, `location` usually expresses the intent more clearly. If a property is an environment name, artifact name, or another text value, use `value`.

Do not declare both `value` and `location` for the same property expecting the two values to be combined. A property is set only once; the first successful declaration determines the value.

## 5. Declaration order and property expansion

Ant processes properties in order. When a property is assigned a value, property references inside that value are expanded based on the properties that already exist at the time of assignment.

Correct example:

```xml
<property name="build.dir" value="build"/>
<property name="classes.dir" value="${build.dir}/classes"/>
```

`build.dir` is declared first, so when Ant sets `classes.dir`, the `${build.dir}` expression can already be replaced with `build`.

If the order is reversed:

```xml
<property name="classes.dir" value="${build.dir}/classes"/>
<property name="build.dir" value="build"/>
```

then at the time `classes.dir` is set, `build.dir` does not yet have a value. Ant does not automatically recalculate previously set properties when another property appears later. Unresolved references may remain literally as `${build.dir}` and lead to unintended paths or parameters.

Therefore, declare properties in order from base values to derived values:

```xml
<property name="project.name" value="hello-ant"/>
<property name="build.dir" location="build"/>
<property name="classes.dir" location="${build.dir}/classes"/>
<property name="jar.file" location="${build.dir}/dist/${project.name}.jar"/>
```

In this example, the base values are set first, and then used to construct the specific paths.

## 6. Property immutability: the first value set is retained

A very important rule in Ant is that **properties are immutable**: once a property has been set, subsequent declarations with the same name will not overwrite that value.

Example:

```xml
<property name="environment" value="development"/>
<property name="environment" value="production"/>

<echo message="Environment: ${environment}"/>
```

In this case, `environment` retains the value `development`, because that was the first value set. The second declaration does not replace it with `production`.

Immutability ensures the build has a stable configuration throughout a run. One target cannot accidentally alter a shared property and cause subsequent targets to receive a different configuration.

### 6.1. Passing values from the command line with `-D`

You can pass properties when invoking Ant:

```bash
ant -Denvironment=production jar
```

In the buildfile:

```xml
<property name="environment" value="development"/>

<target name="show-env">
    <echo message="Environment: ${environment}"/>
</target>
```

Values passed via `-D` are set before the buildfile processes normal property tasks. Therefore, the default declaration in the file cannot overwrite the `production` value from the command line.

This is a common pattern for setting default values while still allowing the person running the build to choose the configuration:

```xml
<property name="environment" value="development"/>
<property name="build.dir" value="build/${environment}"/>
```

Run:

```bash
ant show-env
ant -Denvironment=staging show-env
ant -Denvironment=production show-env
```

The first invocation uses the default `development`. The next two commands use the values passed by the caller. In this example, the `environment` property is decided before the dependent properties are set.

### 6.2. Why default declarations should be placed after overridable configurations

Because a property is set only once, the configuration loading order affects the ability to provide defaults.

For example, a `build.properties` file:

```properties
environment=staging
build.dir=out
```

Buildfile:

```xml
<project name="hello-ant" default="show-config">
    <property file="build.properties"/>

    <!-- Only set defaults if the file has not provided values yet. -->
    <property name="environment" value="development"/>
    <property name="build.dir" value="build"/>

    <target name="show-config">
        <echo message="Environment: ${environment}"/>
        <echo message="Build directory: ${build.dir}"/>
    </target>
</project>
```

Because `build.properties` is read first, `environment` receives `staging` and `build.dir` receives `out`. The default declarations below do not overwrite those values. If the file does not provide a property, the corresponding default line sets it.

## 7. Reading properties from a configuration file

When many values need to vary by machine or environment, you can separate them from `build.xml` and place them in a `.properties` file.

Example structure:

```text
hello-ant/
├── build.xml
├── build.properties
└── src/
```

Contents of `build.properties`:

```properties
app.name=hello-ant
app.version=1.2.0
environment=development
build.dir=build
```

Load the file using the `property` task:

```xml
<property file="build.properties"/>
```

Then you can reference them:

```xml
<echo message="${app.name} version ${app.version}"/>
<mkdir dir="${build.dir}"/>
```

A relative file path in the `file` attribute is resolved against the project's `basedir`. If the file is located elsewhere, specify the appropriate path.

### 7.1. Using a configuration file with default values

A common organization pattern is:

1. Load the properties file that may contain team or environment configuration.
2. Set default properties using the `property` task afterward.
3. Use the available properties to declare derived paths and configure tasks.

Example:

```xml
<property file="build.properties"/>

<property name="environment" value="development"/>
<property name="build.dir" value="build"/>
<property name="classes.dir" location="${build.dir}/classes"/>
```

This order leverages the first-wins behavior: the file can provide values, while the buildfile supplies defaults for any values not provided.

## 8. Retrieving values from environment variables

Ant can read operating system environment variables using the `environment` attribute:

```xml
<property environment="env"/>
```

With the `env` prefix, environment variables are imported into Ant properties in the form `env.VARIABLE_NAME`. Example:

```xml
<echo message="Java home: ${env.JAVA_HOME}"/>
<echo message="User profile: ${env.USERPROFILE}"/>
```

Actual variable names depend on the operating system. Windows typically has variables like `JAVA_HOME` and `USERPROFILE`; Linux and macOS typically have `JAVA_HOME`, `HOME`, and `USER`. Use the exact variable names that exist in the running environment.

Commands to check environment variables in the shell:

```powershell
# PowerShell
$env:JAVA_HOME
$env:USERPROFILE
```

```bat
:: Command Prompt
echo %JAVA_HOME%
echo %USERPROFILE%
```

```bash
# Linux/macOS
printf '%s\n' "$JAVA_HOME"
printf '%s\n' "$HOME"
```

Reading environment variables does not mean Ant modifies operating system variables. The `<property environment="env"/>` task only brings existing environment values into the project's property system.

## 9. Built-in Ant and Java properties

Ant and the JVM provide several useful system properties that the build author does not need to declare manually.

| Property | Information |
|---|---|
| `basedir` | Root directory of the Ant project |
| `ant.file` | Path to the buildfile currently being used by Ant |
| `ant.project.name` | Project name declared in the buildfile |
| `ant.version` | Ant version |
| `ant.home` | Ant installation directory when determined |
| `ant.java.version` | Java version as detected by Ant |
| `java.version` | Java runtime version |
| `java.home` | Java home directory of the JVM |
| `os.name` | Operating system name |
| `os.arch` | Operating system architecture |
| `user.name` | Username of the process |
| `user.home` | User's home directory |
| `user.dir` | Current working directory of the JVM |
| `file.separator` | Operating system directory separator character |
| `path.separator` | Path element separator character |

Example:

```xml
<target name="show-runtime">
    <echo message="Ant: ${ant.version}"/>
    <echo message="Project: ${ant.project.name}"/>
    <echo message="Java: ${java.version}"/>
    <echo message="OS: ${os.name} (${os.arch})"/>
    <echo message="Basedir: ${basedir}"/>
</target>
```

These properties help the buildfile adjust behavior or log environment details. You should not redeclare them just to change their values; some properties are preset by Ant or the JVM, and Ant properties follow the first-wins rule.

## 10. Properties in a complete buildfile example

The following example combines properties from a file, default properties, `location` paths, command-line properties, and `${...}` references:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="hello-ant" default="jar" basedir=".">

    <!-- Load configuration if the file exists. -->
    <property file="build.properties"/>

    <!-- Default values: only take effect if not already set. -->
    <property name="app.name" value="hello-ant"/>
    <property name="app.version" value="1.0.0"/>
    <property name="build.dir" value="build"/>

    <!-- Derived values declared after base values. -->
    <property name="src.dir" location="src/main/java"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>
    <property name="jar.file" location="${dist.dir}/${app.name}-${app.version}.jar"/>

    <target name="show-config">
        <echo message="Application: ${app.name}"/>
        <echo message="Version: ${app.version}"/>
        <echo message="Source: ${src.dir}"/>
        <echo message="Classes: ${classes.dir}"/>
        <echo message="JAR: ${jar.file}"/>
    </target>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="jar" depends="compile">
        <jar destfile="${jar.file}" basedir="${classes.dir}"/>
    </target>

</project>
```

Suppose `build.properties` has the following content:

```properties
app.version=2.3.0
build.dir=out
```

When running:

```bash
ant show-config
```

Ant loads values from the file, fills in defaults for properties not yet set, and prints the configuration. When running:

```bash
ant -Dapp.version=3.0.0 -Dbuild.dir=release jar
```

The user properties from the command line already exist before the buildfile is processed, so they are retained instead of the same-named values in the properties file. Derived properties set afterward will use these resolved values.

The example above illustrates how to organize configuration. To build successfully, the project must have valid Java sources; if external dependencies are required, the classpath of the `javac` task must also be configured.

## 11. Common errors when using properties

| Symptom | Possible cause | Resolution |
|---|---|---|
| Log still prints `${app.name}` | Property is undeclared, misspelled, or placed after the reference point | Check spelling and declaration order |
| Declared a new value, but the property does not change | Property was already set earlier | Find where it was first set, check `-D` and file loading order |
| Path is duplicated or points to the wrong directory | Used `value` as a path string or miscalculated `basedir` | Check `location`, `basedir`, and how paths are joined |
| Properties file is not loaded | Relative `file` path is not resolved from the expected directory, or file does not exist | Check `basedir` and the file path |
| Environment variable has no value | Missing `environment` prefix declaration or wrong variable name | Use `<property environment="env"/>` and check OS variable names |
| `-D` property does not take effect as expected | Property was already derived before parameters were applied in another invocation mechanism, or a wrapper script did not forward arguments to Ant | Check the actual Ant command and setup order |
| Two similar names yield different results | Properties are case-sensitive | Standardize property names and references |

### 11.1. Undefined reference

Example:

```xml
<property name="classes.dir" value="${build.dir}/classes"/>
<property name="build.dir" value="build"/>
```

`build.dir` does not yet have a value when Ant processes the first declaration. The derived result is therefore not as intended. Reverse the order:

```xml
<property name="build.dir" value="build"/>
<property name="classes.dir" value="${build.dir}/classes"/>
```

### 11.2. Attempting to overwrite an already-set property

Example:

```xml
<property name="environment" value="development"/>
<property name="environment" value="production"/>
```

The first value is still retained. If you need to choose the environment per run, keep the default property in the buildfile and pass the value with `-D`:

```bash
ant -Denvironment=production jar
```

This is a clear way to configure builds that is easy to document in scripts and CI.

### 11.3. Confusing Ant properties with environment variables

The declaration:

```xml
<property name="JAVA_HOME" value="C:/tools/jdk"/>
```

only creates a property named `JAVA_HOME` inside the Ant project. It does not change the operating system's `JAVA_HOME` environment variable, nor does it update `PATH` for the terminal. If you need to read environment variables, use `environment`; if you need to configure the Java launcher, set the external environment appropriately for your operating system.

## 12. Principles for organizing maintainable properties

- Place configuration properties at the top of the buildfile, before the targets that use them.
- Use meaningful and consistent names, such as `src.dir`, `build.dir`, `dist.dir`, and `app.version`.
- Declare base values first, and derived values afterward.
- Use `location` for file/directory paths and `value` for text values.
- Separate configuration that varies by environment into `.properties` files when appropriate.
- Place default values after loading overridable configurations.
- Use `-Dname=value` to pass per-invocation configuration to Ant.
- Remember that properties are immutable; do not design targets assuming a later declaration will replace an earlier value.
- Avoid putting passwords, tokens, or secrets into buildfiles or committed properties files. If secrets are needed, use your CI runtime's secret mechanism and restrict printing values to logs.

## 13. Conclusion

The `property` task lets you name configuration values in Ant. The `${property.name}` syntax references those values in task attributes or content that support property expansion. For paths, `location` resolves locations against the project's `basedir`; for text values, `value` is the direct choice. Properties can also be loaded from files, read from environment variables, or passed via the command line with `-D`.

The most important rule to remember is that Ant properties are immutable: the first value set is retained. Therefore, organize declarations from base values to derived values, load configurations before setting defaults, and pass command-line arguments when switching environments. This structure makes buildfiles easier to read, easier to reuse, and less prone to configuration errors.
