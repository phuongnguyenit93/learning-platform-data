# Loading Environment Variables with `property environment`

In Apache Ant, the `<property>` task can read the environment variables of the process running Ant and bring them into the build's property system. This allows `build.xml` to use externally configured information such as `JAVA_HOME`, `APP_HOME`, `CI`, or paths to required tools.

To load environment variables, use the `environment` attribute of the `<property>` task and specify a prefix. For example, `<property environment="env"/>` makes the `JAVA_HOME` environment variable accessible in the buildfile via `${env.JAVA_HOME}`. The prefix distinguishes properties imported from the environment from properties declared by the buildfile itself.

## 1. Environment variables and Ant properties

Environment variables are name-and-value pairs supplied by the operating system to a process when that process is launched. For example, a terminal may provide `JAVA_HOME` so Java tools know the JDK location.

Ant has its own property system for storing values used in a buildfile. A property can be declared with `<property>`, imported from a properties file, passed on the command line, or loaded from the environment.

These two concepts are related, though not identical:

| Concept | Scope | Example |
|---|---|---|
| Environment variable | Passed by the operating system to the process | `JAVA_HOME=C:\Java\jdk-21` |
| Ant property | Value used by Ant when processing the buildfile | `env.JAVA_HOME` |
| Prefix | Prefix Ant prepends to environment variable names when importing | `env` in `env.JAVA_HOME` |

When running Ant from a terminal, the Ant process inherits that terminal's environment. If `JAVA_HOME` is configured in the environment visible to the terminal, Ant can read this value using `property environment`.

## 2. Syntax of `property environment`

Basic syntax:

```xml
<property environment="env"/>
```

`environment` takes a prefix string. Ant imports the environment variables visible to the current process as properties in the form:

```text
<prefix>.<ENVIRONMENT_VARIABLE_NAME>
```

With the `env` prefix, some example references are:

| Environment variable | Ant property |
|---|---|
| `JAVA_HOME` | `${env.JAVA_HOME}` |
| `PATH` | `${env.PATH}` |
| `HOME` | `${env.HOME}` |
| `APP_HOME` | `${env.APP_HOME}` |

The property name is formed by joining the prefix, a dot, and the environment variable name. Make sure to reference the exact variable name provided in your operating system's environment.

### 2.1. Placing the environment-loading task at the project level

Typically, place `<property environment="env"/>` directly inside `<project>` and outside targets:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="environment-demo" default="show-env" basedir=".">

    <property environment="env"/>

    <target name="show-env">
        <echo message="JAVA_HOME = ${env.JAVA_HOME}"/>
        <echo message="APP_HOME = ${env.APP_HOME}"/>
    </target>

</project>
```

Project-level `<property>` tasks are processed when Ant reads the buildfile. Therefore, targets can use the imported properties without reloading them in each target.

If loaded only inside one target, other targets cannot rely on those properties before the environment-loading target executes. Placing the task at the project level usually clarifies configuration intent and lets targets share a single value source.

### 2.2. Choosing a different prefix

The prefix does not have to be `env`. You can choose another name to fit how your buildfile is organized:

```xml
<property environment="system"/>

<target name="show-java-home">
    <echo message="JAVA_HOME = ${system.JAVA_HOME}"/>
</target>
```

In this example, Ant creates the property `system.JAVA_HOME`. If you choose the prefix `machine`, the corresponding property will be `machine.JAVA_HOME`.

Choose a short, recognizable prefix and use it consistently throughout the buildfile. Avoid changing prefixes across multiple targets because readers will find it harder to tell which properties come from the environment.

## 3. Loading and using environment variables in a buildfile

The following example loads the environment and uses `JAVA_HOME` to verify the Java configuration:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="java-environment-check" default="check-java" basedir=".">

    <property environment="env"/>

    <target name="check-java">
        <fail unless="env.JAVA_HOME"
              message="JAVA_HOME is not set in the environment."/>

        <echo message="JAVA_HOME = ${env.JAVA_HOME}"/>
        <echo message="Java environment is available."/>
    </target>

</project>
```

The `<fail>` task halts the build if the `env.JAVA_HOME` property is not set. If the property exists, Ant continues and prints the path. This check surfaces the error message close to where the configuration is used, rather than letting a later task fail with an obscure error.

Run the target:

```bash
ant check-java
```

If `JAVA_HOME` is present in the Ant process's environment, the build proceeds. If not, Ant stops at the `<fail>` task and displays the declared message.

### 3.1. Using variables in paths

Properties imported from the environment can be combined with other strings to construct paths or configure tasks:

```xml
<project name="external-tool-demo" default="show-tool" basedir=".">
    <property environment="env"/>

    <target name="show-tool">
        <fail unless="env.TOOL_HOME"
              message="Please define TOOL_HOME before running this build."/>

        <echo message="External tool directory: ${env.TOOL_HOME}"/>
        <echo message="Configuration file: ${env.TOOL_HOME}/conf/tool.properties"/>
    </target>
</project>
```

If `TOOL_HOME` has the value `/opt/example-tool`, Ant replaces `${env.TOOL_HOME}` with that string in task attributes. If the path contains spaces, keep the value within XML quotes as shown above; do not manually concatenate extra quotes onto the property value unless a specific task requires it.

For actual paths, prefer attributes such as `location` or `file` on the corresponding Ant tasks when supported. Ant can handle paths according to the operating system, though you should not assume every task parses path strings identically.

### 3.2. Using environment variables to select a build mode

An environment variable can be used to detect whether a build is running in CI or on a developer's machine:

```xml
<project name="build-mode-demo" default="show-mode">
    <property environment="env"/>

    <target name="show-mode">
        <echo message="CI environment = ${env.CI}"/>
    </target>
</project>
```

Some CI systems set the `CI` variable to identify automated build processes. However, not every system or personal machine defines this variable. Check the property before using it to control build branches.

Example using Ant conditions to run two targets based on property existence:

```xml
<project name="ci-demo" default="build">
    <property environment="env"/>

    <target name="build" depends="ci-info,local-info"/>

    <target name="ci-info" if="env.CI">
        <echo message="Running in a CI environment"/>
    </target>

    <target name="local-info" unless="env.CI">
        <echo message="Running without the CI environment property"/>
    </target>
</project>
```

In Ant, the `if` and `unless` attributes on a target check whether a property is set. They do not automatically evaluate the property's content as a general boolean expression. This example is suitable when the presence of `env.CI` is the convention used by your CI environment. If you need to check a specific value such as `CI=true`, use an explicit comparison via condition tasks or control structures appropriate for your Ant version.

## 4. Configuring environment variables before running Ant

`property environment` only reads the environment that the Ant process receives at launch. Therefore, if a variable is not set in the terminal, the buildfile cannot deduce the needed value by itself.

### 4.1. Windows PowerShell

Check an existing variable:

```powershell
$env:JAVA_HOME
```

Set a temporary variable for the current PowerShell window:

```powershell
$env:APP_HOME = "C:\tools\sample-app"
ant show-env
```

The `ant` command is run from the same window, so the Ant process receives the `APP_HOME` value. When you close the PowerShell window, a variable set this way is gone in a new session.

### 4.2. Windows Command Prompt

Check a variable:

```bat
echo %JAVA_HOME%
```

Set a variable in the current Command Prompt window and run Ant:

```bat
set APP_HOME=C:\tools\sample-app
ant show-env
```

The `set` command applies to the current window and child processes launched from it. It does not automatically persist configuration in the operating system.

### 4.3. Linux and macOS

Check a variable:

```bash
printenv JAVA_HOME
```

Set a variable and run Ant in the same terminal:

```bash
export APP_HOME="$HOME/tools/sample-app"
ant show-env
```

`export` marks the variable so that child processes, including Ant, receive it. If you only assign a shell variable without exporting it, the launched program may not see the variable.

### 4.4. Making persistent configuration changes

If you want an environment variable to be available in new terminals, configure it in the operating system's Environment Variables settings or in the appropriate shell startup file. After making changes, open a new terminal and verify the value again before running Ant.

On Windows, an already-open process does not automatically pick up environment changes just saved at the user or system level. On Linux/macOS, an already-running terminal also does not automatically reload shell configuration files after you edit them; you need to open a new terminal or source the corresponding configuration file.

## 5. Scope and timing of loading the environment

When Ant starts, the operating system provides an environment snapshot to the Ant process. The `<property environment="env"/>` task reads variables from that environment and places them into build properties.

This has three important consequences:

1. Ant only sees variables that were passed to the Ant process. Variables set in another terminal do not automatically appear.
2. Changing a variable in a terminal after Ant has already started does not update properties already loaded in the running build.
3. Properties imported from the environment follow Ant's property rules: once a property is set, it is not overwritten by a subsequent `<property>` declaration.

If you need to change a value, set the environment before running Ant or pass control values via an appropriate configuration mechanism. Do not expect calling `<property environment="env"/>` multiple times to refresh and overwrite already-set properties.

### 5.1. Ant properties are immutable

Ant properties are immutable under the first-definition-wins rule: once a property has been set, subsequent assignments do not change that value.

Example:

```xml
<project name="property-precedence" default="show">
    <property environment="env"/>

    <property name="app.home" value="${env.APP_HOME}"/>
    <property name="app.home" value="/opt/default-app"/>

    <target name="show">
        <echo message="Application home = ${app.home}"/>
    </target>
</project>
```

If `env.APP_HOME` already exists when Ant loads the environment, the `app.home` property is set from that value. The second declaration does not replace it. If the environment variable does not exist, the reference expression may remain unresolved; do not use the pattern above as an automatic fallback mechanism.

To set a default value that can be replaced from the command line, declare a separate property with the default value:

```xml
<project name="property-override" default="show">
    <property name="app.home" value="build/app"/>

    <target name="show">
        <echo message="Application home = ${app.home}"/>
    </target>
</project>
```

The caller can pass a different value using a user property:

```bash
ant -Dapp.home=/opt/sample-app show
```

Values passed with `-D` are accepted by Ant as user properties and have higher precedence than `<property>` declarations in the buildfile. If you want to use an environment variable as a default while still allowing `-Dapp.home=...` overrides, you can use an explicit check condition or prepare an appropriate intermediate variable; handle the case where the environment variable does not exist before assigning the property.

### 5.2. Declaration order

Place the environment-loading task before configurations that need to use the imported values:

```xml
<project name="order-demo" default="show">
    <property environment="env"/>
    <property name="app.root" value="${env.APP_HOME}"/>

    <target name="show">
        <echo message="${app.root}"/>
    </target>
</project>
```

If another property needs to reference `env.APP_HOME`, ensure that environment properties are loaded before declaring that property. This arrangement helps readers see the data source and avoids depending on a value that has not yet been imported.

## 6. Distinguishing loading environment variables from setting environment variables

`<property environment="env"/>` is an operation that **reads** the environment into Ant. It does not create or modify operating system environment variables.

Example:

```xml
<property environment="env"/>
<echo message="Current PATH = ${env.PATH}"/>
```

The buildfile snippet above only reads and prints the `PATH` received by the Ant process. It cannot add directories to `PATH` on Windows, Linux, or macOS.

If a task needs to pass custom environment variables to a child process, that is a different configuration. For instance, the `<exec>` task can take nested `<env>` elements to configure the environment of the child command:

```xml
<target name="run-tool">
    <exec executable="my-tool" failonerror="true">
        <env key="APP_MODE" value="production"/>
    </exec>
</target>
```

Here `<env>` belongs to the `<exec>` task configuration and supplies a variable to the child process. It is not a way to modify the environment of the current Ant process. The `my-tool` executable must also be resolvable by the operating system or specified with an appropriate path.

## 7. Avoid exposing sensitive information

A process's environment may contain tokens, passwords, access keys, or connection strings provided by CI/CD. The `<property environment="env"/>` task imports environment variables into Ant properties; by itself, this operation does not mean all values will be printed to logs.

Only reference the variables actually needed for the build. Avoid printing all properties or the entire environment with listing commands when logs may be shared, archived long-term, or viewed by unauthorized people. Do not put secret values into source code, committed buildfiles, or error messages.

Example printing a present/configured status instead of printing the token:

```xml
<project name="secret-check" default="check">
    <property environment="env"/>

    <target name="check">
        <fail unless="env.DEPLOY_TOKEN"
              message="DEPLOY_TOKEN must be provided by the environment."/>
        <echo message="Deployment credential is configured."/>
    </target>
</project>
```

The example only checks that the property exists, without putting the token value into output. Access permissions and secret provisioning still need to be managed by the operating system or CI/CD platform.

## 8. Common errors when using `property environment`

| Symptom | Common cause | Resolution |
|---|---|---|
| `${env.JAVA_HOME}` does not have the expected value | `JAVA_HOME` is not set in the environment of the terminal running Ant | Check the variable in the right terminal, set it, then relaunch Ant |
| Property remains the string `${env.APP_HOME}` | Environment variable does not exist or referenced name does not match | Check variable name, prefix, and the environment received by the Ant process; check existence before use |
| Changed the variable, but Ant still uses the old value | Ant is running in a process started before the environment changed, or the property was already set earlier | Open a new Ant process and check property declaration order |
| `${JAVA_HOME}` is not substituted | You imported variables with the `env` prefix, but referenced it without the prefix | Use `${env.JAVA_HOME}` or change the prefix in the environment-loading task consistently |
| Misused `environment` as a target attribute | Placed the task or attribute on the wrong element | Use `<property environment="env"/>` as a property task at the project level or inside an appropriate target |
| Expected Ant to change the machine's `PATH`, with no effect | `property environment` only reads the environment into properties | Configure the environment outside Ant; if only needed for a child process, use the `env` configuration of the corresponding execution task |
| Build log contains sensitive data | Printed all properties or sensitive variable values | Only print needed names or configuration status; do not log tokens and passwords |

When debugging, you can create a target that prints only a few known non-sensitive variables:

```xml
<property environment="env"/>

<target name="show-environment">
    <echo message="JAVA_HOME = ${env.JAVA_HOME}"/>
    <echo message="APP_HOME = ${env.APP_HOME}"/>
</target>
```

Do not use this target to print variables that might contain credentials. If a property is missing, check the corresponding variable in the terminal first before concluding the bug is in Ant.

## 9. Complete example

The following example uses the `APP_HOME` environment variable to locate the application directory and verify its configuration directory before proceeding:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="environment-property-demo" default="inspect-app" basedir=".">

    <!-- Import environment variables with the env prefix. -->
    <property environment="env"/>

    <target name="inspect-app" description="Inspect the configured application home">
        <fail unless="env.APP_HOME"
              message="Please set APP_HOME before running this build."/>

        <available file="${env.APP_HOME}" type="dir"
                   property="app.home.exists"/>
        <fail unless="app.home.exists"
              message="APP_HOME does not point to an existing directory."/>

        <echo message="Application directory is configured."/>
        <echo message="Configuration path: ${env.APP_HOME}/conf"/>
    </target>

</project>
```

Set the variable in the terminal before running:

PowerShell:

```powershell
$env:APP_HOME = "C:\apps\sample"
ant inspect-app
```

Linux or macOS:

```bash
export APP_HOME="$HOME/apps/sample"
ant inspect-app
```

If `APP_HOME` is not set, the first `<fail>` task stops the build. If the variable exists but does not point to an existing directory, the `<available>` task does not set the `app.home.exists` property, and the second `<fail>` task stops the build. When the directory exists, the target prints the message and configuration path.

The `<available>` task in this example checks for the existence of a directory on the machine; it does not check the contents inside the `conf` directory, nor does it verify that the application is completely installed.

## 10. Checklist for using `property environment`

- [ ] Identified the environment variables the build actually needs.
- [ ] Configured the variables in the environment of the terminal or process that will run Ant.
- [ ] Declared `<property environment="env"/>` before referencing the variables.
- [ ] Used the correct prefix, such as `${env.JAVA_HOME}`.
- [ ] Validated that required properties exist before using them.
- [ ] Understood that Ant properties follow the first-definition-wins rule.
- [ ] Opened a new Ant process after changing the external environment.
- [ ] Did not confuse reading the environment with modifying operating system environment variables.
- [ ] Did not print tokens, passwords, or the entire environment into build logs.

`property environment` is a simple bridge between operating system configuration and an Ant buildfile. By loading variables with a clear prefix, validating required values, and understanding Ant's property immutability rule, you can reuse the same buildfile across multiple machines or CI/CD environments without hardcoding machine-specific paths.
