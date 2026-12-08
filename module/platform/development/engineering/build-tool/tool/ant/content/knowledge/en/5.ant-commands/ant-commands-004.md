# Passing properties with -D and -propertyfile

## 1. Properties in Apache Ant

Ant uses properties to pass configuration values into a build. A property is a name-and-value pair, for example:

```text
build.profile=development
app.version=1.4.0
output.dir=build/development
```

Inside a build file, values are referenced using the `${name}` syntax:

```xml
<project name="sample" default="show-config">
    <property name="build.profile" value="development"/>
    <property name="output.dir" location="build/${build.profile}"/>

    <target name="show-config">
        <echo message="Profile: ${build.profile}"/>
        <echo message="Output: ${output.dir}"/>
    </target>
</project>
```

When running `ant show-config`, Ant substitutes property expressions with their corresponding values. Properties are commonly used to configure output directories, versions, artifact names, flags enabling/disabling a build step, tool paths, or environment information.

Ant properties are string values. A task may interpret that string as a number, boolean, or path in its own way, but the property system itself is not a strongly typed data system.

Ant has two important characteristics to understand before passing properties from the command line:

- Regular properties are immutable: once a name has been assigned a value, a subsequent regular assignment with the same name will not change that value.
- Properties passed from the command line via Ant options are user properties. They take precedence over default values declared in the build file using the `<property>` task.

Two commonly used options for passing configuration into a build run are `-Dname=value` and `-propertyfile filename`.

## 2. Passing a single property with -D

Ant's `-D` option takes the form:

```text
-Dproperty=value
```

Example:

```bash
ant -Dbuild.profile=ci -Dapp.version=1.4.0 package
```

In this command:

- `build.profile` has the value `ci`.
- `app.version` has the value `1.4.0`.
- `package` is the target requested to run.

The build file can use those values directly:

```xml
<project name="sample" default="package">
    <property name="build.profile" value="development"/>
    <property name="app.version" value="0.0.0-local"/>

    <target name="show-config">
        <echo message="Profile: ${build.profile}"/>
        <echo message="Version: ${app.version}"/>
    </target>

    <target name="package" depends="show-config">
        <echo message="Packaging ${app.version} for ${build.profile}"/>
    </target>
</project>
```

If you run:

```bash
ant -Dbuild.profile=ci -Dapp.version=1.4.0 package
```

then the default values in the two `<property>` tasks cannot override the values passed from the command line. Ant uses `ci` and `1.4.0` throughout that run.

### When should you use -D?

`-D` is suitable when you need to pass a few values that vary per run:

- Selecting a profile such as `local`, `ci`, or `release`.
- Setting a release version.
- Enabling/disabling an optional step.
- Overriding an output directory or tool path.
- Passing a parameter from a CI script into the build.

Example changing only the profile:

```bash
ant -Dbuild.profile=staging package
```

Example enabling an optional step:

```bash
ant -Dtests.enabled=true verify
```

The build file can use this property to determine configuration. If conditional branching is needed, combine it with Ant's conditional tasks rather than writing multiple external shell commands.

## 3. Passing multiple properties with -propertyfile

When there are many configuration settings, writing individual `-D` arguments on the command line becomes long and hard to manage. The `-propertyfile` option lets you load multiple properties from a file in Java Properties format:

```text
ant -propertyfile config/ci.properties package
```

For example, create the file `config/ci.properties`:

```properties
# Configuration for CI
build.profile=ci
app.version=1.4.0
tests.enabled=true
output.dir=build/ci
```

Then run:

```bash
ant -propertyfile config/ci.properties package
```

The names in the file become project properties and can be referenced as `${build.profile}`, `${app.version}`, `${tests.enabled}`, and `${output.dir}` in the build file.

A property file can contain:

- One `key=value` pair per line.
- Comment lines starting with `#` or `!`.
- Whitespace around the separator.
- Values containing spaces.
- Line continuations following Java Properties syntax when a line ends with a backslash.

Example:

```properties
# Application metadata
app.name=Order Service
app.description=Build for integration testing
build.profile=integration
```

You do not need to wrap values in quotes like in YAML or shell. If you write `app.name="Order Service"`, the quotes can become part of the property value.

### Organizing files by environment

You can maintain one file per environment:

```text
config/
├── local.properties
├── ci.properties
└── release.properties
```

Run the build with the corresponding file:

```bash
ant -propertyfile config/local.properties package
ant -propertyfile config/ci.properties package
ant -propertyfile config/release.properties package
```

This keeps per-environment configuration in clearly named files. The relative path to the property file should be resolved from the working directory where Ant is invoked; if a script may be run from different directories, standardize the working directory or pass an absolute path to avoid loading the wrong file.

## 4. Combining -D and -propertyfile

Both options can be used in the same run:

```bash
ant -propertyfile config/ci.properties -Dbuild.profile=release package
```

Ant's precedence rules for this case are:

1. A property passed directly via `-Dname=value` takes higher precedence than a property with the same name in a file loaded with `-propertyfile`.
2. Properties loaded from the command line or a property file take higher precedence than default values set by the build file using the `<property>` task.
3. For regular properties inside the build file, the first valid definition keeps the value; a subsequent `<property>` task does not overwrite an existing value.

Example `config/ci.properties`:

```properties
build.profile=ci
app.version=1.4.0
output.dir=build/ci
```

Build file:

```xml
<project name="sample" default="show-config">
    <property name="build.profile" value="development"/>
    <property name="app.version" value="0.0.0-local"/>
    <property name="output.dir" location="build/${build.profile}"/>

    <target name="show-config">
        <echo message="Profile: ${build.profile}"/>
        <echo message="Version: ${app.version}"/>
        <echo message="Output: ${output.dir}"/>
    </target>
</project>
```

Running with the property file:

```bash
ant -propertyfile config/ci.properties show-config
```

The resulting configuration has these values:

| Property | Value |
|---|---|
| `build.profile` | `ci` |
| `app.version` | `1.4.0` |
| `output.dir` | `build/ci` |

The `<property>` tasks in the build file do not replace values already loaded from the file. For `output.dir`, the value `build/ci` in the property file is also kept instead of the default value derived from `build.profile`.

If you run:

```bash
ant -propertyfile config/ci.properties -Dbuild.profile=release show-config
```

then `build.profile` has the value `release`, while `app.version` remains `1.4.0`. `output.dir` remains `build/ci` because that property was already loaded from the file; Ant does not automatically recompute an existing property just because another input property changed.

This last point is crucial: Ant properties are not dynamically re-evaluated expressions. If you want a path derived from the profile, let the configuration file declare only the profile and let the build file construct the default path; or supply the full target path in the property file or via `-D`.

## 5. Distinguishing Ant's -D from the JVM's -D

The same `-Dname=value` notation can appear in two different places, but the recipients are not the same.

| Passing method | Example | Direct recipient |
|---|---|---|
| Ant command-line option | `ant -Denv=ci package` | Ant user property |
| JVM option via ANT_OPTS | `ANT_OPTS="-Denv=ci" ant package` | Java system property of the JVM running Ant |

When using `ant -Denv=ci`, Ant receives the property directly from the command line. This is the explicit way to provide configuration for the build.

When using `-Denv=ci` in `ANT_OPTS`, the launcher passes that argument into the JVM startup command. The JVM creates a system property, and Ant typically exposes system properties in the project's property set. This approach is appropriate when the goal is to configure the JVM or a Java library inside the Ant process.

For passing properties to the build, prefer the Ant command-line option `-Dname=value` or `-propertyfile`. For heap, garbage collector, or JVM startup options, use the `ANT_OPTS` variable.

## 6. Passing values with spaces or special characters

The shell parses the command line before Ant receives the arguments. If a value contains spaces, enclose the entire argument as a single token using quotes appropriate for your shell.

Linux or macOS:

```bash
ant '-Dapp.name=Order Management Service' package
```

Windows PowerShell:

```powershell
ant '-Dapp.name=Order Management Service' package
```

Windows Command Prompt:

```bat
ant "-Dapp.name=Order Management Service" package
```

Do not put spaces around the equals sign. If the value contains special characters such as `$`, `&`, or quotes, escaping depends on the shell in use. Check how the shell passes arguments before looking for bugs in the build file.

In a property file, values with spaces can be written directly:

```properties
app.name=Order Management Service
```

The Java Properties format has its own escaping rules for backslashes, separators, and special characters. If you need to store non-ASCII characters, pay attention to the encoding used when loading the property file; traditional Java Properties loading may require Unicode escapes. Keep configuration files under a consistent encoding convention to avoid corrupted diacritics or non-ASCII characters.

## 7. Using properties in a build file

After receiving properties, the build file can use them in task attributes, paths, or conditions.

Example:

```xml
<project name="sample" default="package">
    <property name="build.profile" value="local"/>
    <property name="output.dir" location="build/${build.profile}"/>

    <target name="prepare">
        <mkdir dir="${output.dir}"/>
        <echo message="Preparing ${build.profile} build"/>
    </target>

    <target name="package" depends="prepare">
        <jar destfile="${output.dir}/sample.jar"
             basedir="build/classes"/>
    </target>
</project>
```

You can pass different profiles without modifying the build file:

```bash
ant -Dbuild.profile=ci package
ant -Dbuild.profile=release package
```

In this example, `output.dir` is constructed from the profile if not previously defined. If a property file already supplied `output.dir`, that value is preserved. This lets the build file supply defaults while allowing the build runner to pass specific values.

If a property is required, do not silently fall back to a fake default value. You can validate the value before running main targets and fail with a clear error message when configuration is missing. For example:

```xml
<target name="check-config">
    <fail unless="release.version"
          message="Missing required property: release.version"/>
</target>
```

Then set the validation target as a dependency of the release target:

```xml
<target name="release" depends="check-config">
    <echo message="Releasing version ${release.version}"/>
</target>
```

The required value can be provided via `-Drelease.version=...` or in a property file loaded when invoking Ant.

## 8. Common errors

### Property in the build file does not change despite passing -D

Check that the property name matches exactly, that it is written in the form `-Dname=value`, and that the argument appears before target names. Property names are matched as exact character strings; `build.profile` and `build_profile` are two different names.

If the property is passed properly as an Ant option, the command-line value takes precedence over the default declared with `<property>`.

### Properties in a file are not loaded

Check the file path, current working directory, and read permissions. Make sure you used `-propertyfile` rather than passing the file path as a target argument. Try an absolute path to distinguish a path error from a content error.

### Values with spaces get split into multiple arguments

Enclose the entire `-Dname=value` argument in quotes appropriate for the shell. In a property file, write the value on one line according to Java Properties format and omit surrounding quotes unless you want the quotes to become part of the value.

### Derived properties do not update automatically

Ant properties are not recomputed when an input property changes. If `output.dir` has already been set, changing `build.profile` afterward does not change `output.dir`. Design dependent properties in a logical order or pass the final value directly.

### Non-ASCII text appears with corrupted characters

Check the file encoding and how Ant/JDK reads the property file. With traditional Java Properties format using byte streams, characters outside ISO-8859-1 must be represented using Unicode escapes. If the build supports explicit encoding configuration for loading files, declare it explicitly and use the same convention when creating the file.

## 9. Principles for organizing configuration

- Use `-D` for a few values that need to change per run.
- Use `-propertyfile` when you have a group of settings to store, review, and reuse.
- Let the build file declare defaults with `<property>`, while the runtime environment supplies overrides.
- Pass only the properties actually needed; avoid having multiple configuration sources set the same name without clear precedence rules.
- Name properties consistently with scoped prefixes such as `build.`, `app.`, or `release.`.
- Never store passwords, tokens, or private keys in property files committed to the repository or pass them directly on the command line. Command lines can appear in logs and process listings; use your CI or runtime environment's secret mechanism instead.
- Keep release configurations traceable: record the profile name and version used to produce the artifact.

`-D` and `-propertyfile` allow the same build file to run with multiple configuration sets without editing the build code for each run. `-D` is convenient for individual overrides; `-propertyfile` fits configuration sets that can be saved and reused. Understanding precedence rules and property immutability helps prevent cases where a loaded value does not change as expected.
