# Passing Project Properties with -P and JVM System Properties with -D in Gradle

## 1. Lesson Objectives

When running Gradle from the terminal, you sometimes need to switch build environments, toggle a verification flag, or configure the JVM without editing build.gradle. Two common flags are **-P** and **-D**. They look syntactically similar, yet they **place values into two different configuration spaces**.

After this lesson, you should be able to:

- Pass and read a **Gradle project property** properly using -P.
- Pass and read a **Java system property of the JVM running Gradle** properly using -D.
- Distinguish values visible to the Gradle build script from values inside the JVM running tests or the application.
- Use the Provider API to supply defaults and read configuration in a way compatible with Gradle's configuration model.
- Check precedence order, syntax across Windows/macOS/Linux, and handle common errors.

This lesson belongs to the **Command Line** section under Gradle Build Tool. The focus is on **how arguments are passed and their effects**; no extra plugins beyond Gradle are required to run the main examples.

## 2. Distinguishing -P and -D Before Practicing

| Criterion | -P (project property) | -D (JVM system property) |
| --- | --- | --- |
| Role | Supplies a configuration property for the Gradle project/build | Sets a Java system property for the Gradle process |
| Syntax | -Pname=value | -Dname=value |
| Example | -PappEnv=staging | -Ddemo.trace=true |
| Recommended read API in build.gradle | providers.gradleProperty("appEnv") | providers.systemProperty("demo.trace") |
| Other direct APIs | project.findProperty("appEnv") | System.getProperty("demo.trace") |
| Typical uses | Selecting profiles, build variants, task flags, release versions | Proxy/TLS, options for libraries running in the Gradle JVM, system flags |
| Automatically forwarded to test or app JVMs? | No | Also no |

**Core point:** -P does not set a Java system property of the same name; -D does not automatically create a Gradle project property of the same name. The two flags are not interchangeable.

An intentional exception is **-Dorg.gradle.project.name=value**: Gradle interprets a system property matching this special convention to set the project property **name**. That convention does not alter the meaning of an ordinary -D flag.

Use the project's **Gradle Wrapper** in all examples instead of relying on a globally installed Gradle version.

## 3. Standard Terminal Syntax

### 3.1. macOS or Linux

~~~bash
./gradlew help -PappEnv=staging
./gradlew help -Ddemo.trace=true
./gradlew help -PappEnv=staging -Ddemo.trace=true
~~~

### 3.2. Windows PowerShell

~~~powershell
.\gradlew.bat help -PappEnv=staging
.\gradlew.bat help -Ddemo.trace=true
.\gradlew.bat help -PappEnv=staging -Ddemo.trace=true
~~~

Gradle accepts global options before or after task names. For example, both of the following commands carry the same meaning for the two passed values:

~~~bash
./gradlew -PappEnv=staging -Ddemo.trace=true help
./gradlew help -PappEnv=staging -Ddemo.trace=true
~~~

In these examples, **help** is a built-in Gradle task; it does not print appEnv or demo.trace on its own. To observe the values, you need build logic that reads them or an inspection method shown in the next section.

**Passing values with spaces:** wrap the entire argument in quotes so the shell does not split the value into multiple arguments:

~~~bash
./gradlew help '-PdisplayName=Team Preview' '-Ddemo.label=Quality Check'
~~~

~~~powershell
.\gradlew.bat help '-PdisplayName=Team Preview' '-Ddemo.label=Quality Check'
~~~

The quotes here are for the **shell**, not characters belonging to the received value. Different shells have different escaping rules for special characters; if a value contains spaces, $, &, quotes, or equals signs, verify the quoting rules of the shell you are running. Property names should be descriptive and consistent in casing.

## 4. Runnable Example: Observing Both Property Types

Create a Gradle test directory with two text files:

**settings.gradle**

~~~groovy
rootProject.name = 'property-demo'
~~~

**build.gradle** — using Groovy DSL, compatible with modern Gradle versions:

~~~groovy
tasks.register('showInputs') {
    def appEnvValue = providers.gradleProperty('appEnv').orElse('dev')
    def traceValue = providers.systemProperty('demo.trace').orElse('false')

    inputs.property('appEnv', appEnvValue)
    inputs.property('demo.trace', traceValue)

    doLast {
        println 'appEnv=' + appEnvValue.get()
        println 'demo.trace=' + traceValue.get()
    }
}
~~~

Explanation of each part:

1. **providers.gradleProperty('appEnv')** asks Gradle to provide the project property appEnv lazily.
2. **providers.systemProperty('demo.trace')** retrieves the system property demo.trace from the Gradle build environment.
3. **orElse('dev')** and **orElse('false')** supply default values when the property is absent.
4. **inputs.property(...)** declares the two values as task inputs so Gradle knows which configuration the task depends on.
5. **doLast** executes printing only when the task runs; **get()** resolves the final value from the Provider.

No Java plugin or .java files are needed to run this example task. Assume the test directory already has a valid Gradle Wrapper. If creating a project from scratch without a Wrapper, generate the Wrapper using Gradle's standard procedure before running the commands below.

### 4.1. Passing No Arguments

~~~bash
./gradlew showInputs
~~~

Two lines printed by the task:

~~~text
appEnv=dev
demo.trace=false
~~~

Gradle will also print task headers and build status depending on version/configuration; the block above shows only the **two lines to compare**, not the complete stdout.

### 4.2. Passing Only -P

~~~bash
./gradlew showInputs -PappEnv=staging
~~~

~~~text
appEnv=staging
demo.trace=false
~~~

The project property appEnv receives staging; the system property demo.trace stays at its default.

### 4.3. Passing Only -D

~~~bash
./gradlew showInputs -Ddemo.trace=true
~~~

~~~text
appEnv=dev
demo.trace=true
~~~

### 4.4. Passing Both in the Same Command

~~~bash
./gradlew showInputs -PappEnv=production -Ddemo.trace=true
~~~

~~~text
appEnv=production
demo.trace=true
~~~

**Equivalent command in PowerShell:**

~~~powershell
.\gradlew.bat showInputs -PappEnv=production -Ddemo.trace=true
~~~

Note: values received from key=value arguments are **strings**. The text 'true' is not automatically a Boolean true in build logic, and '42' is not automatically the integer 42. If code needs a Boolean or numeric type, convert explicitly and validate the input.

## 5. How to Read Project Properties (-P) in Gradle

### 5.1. Prefer the Provider API

In build.gradle (Groovy DSL):

~~~groovy
def environment = providers.gradleProperty('appEnv').orElse('dev')
def buildNumber = providers.gradleProperty('buildNumber').orElse('0')

tasks.register('printProjectConfig') {
    doLast {
        println 'Environment: ' + environment.get()
        println 'Build number: ' + buildNumber.get()
    }
}
~~~

Run:

~~~bash
./gradlew printProjectConfig -PappEnv=qa -PbuildNumber=105
~~~

Two lines printed by the task:

~~~text
Environment: qa
Build number: 105
~~~

You can pass multiple -P flags with different names. The Provider API separates **declaring the value source** from when it is actually consumed, fitting Gradle's modern model. In projects using Configuration Cache, prefer the Provider API over reading environment variables arbitrarily or accessing Project from a task action.

### 5.2. Legacy / Dynamic APIs and Their Differences

A build script snippet might still use:

~~~groovy
def valueOrNull = project.findProperty('appEnv')
def isPresent = project.hasProperty('appEnv')
~~~

- **findProperty(name)** returns null when not found.
- **hasProperty(name)** returns true/false.
- **property(name)** throws MissingPropertyException if the property does not exist.

However, **providers.gradleProperty(name)** only reads build-level Gradle project property sources; it does not automatically read dynamically assigned extra properties or properties placed in a subproject's own gradle.properties. By contrast, Project's dynamic APIs can search across several kinds of project model elements (extra properties, extensions, tasks, etc.). Therefore, the two ways of reading can yield different results if names collide or are assigned dynamically.

**Recommendation:** for configuration coming from -P flags, environment variables, or gradle.properties, prefer providers.gradleProperty('name') to express intent clearly.

### 5.3. Handling Boolean Values and Validation

Example of a toggle flag passed via -Pfeature.enabled=true:

~~~groovy
def featureEnabled = providers.gradleProperty('feature.enabled')
    .map { value -> Boolean.parseBoolean(value) }
    .orElse(false)

tasks.register('showFeatureFlag') {
    doLast {
        println 'Feature enabled: ' + featureEnabled.get()
    }
}
~~~

~~~bash
./gradlew showFeatureFlag -Pfeature.enabled=true
~~~

~~~text
Feature enabled: true
~~~

**Do not** use if (project.findProperty('feature.enabled')) to test a Boolean: the string "false" is still a non-empty value and is treated as truthy by Groovy. Boolean.parseBoolean returns true only when the string equals "true" (case-insensitive); other strings return false. When a setting is critical, strictly validate the two allowed values "true"/"false" and fail on invalid input rather than silently treating any typo as false.

## 6. How to Read JVM System Properties (-D)

### 6.1. Inside a Build Script Run by Gradle

~~~groovy
def traceProvider = providers.systemProperty('demo.trace').orElse('false')

tasks.register('showSystemConfig') {
    doLast {
        println 'Trace setting: ' + traceProvider.get()
    }
}
~~~

~~~bash
./gradlew showSystemConfig -Ddemo.trace=true
~~~

~~~text
Trace setting: true
~~~

You can check directly with the standard Java API:

~~~groovy
def directTrace = System.getProperty('demo.trace', 'false')
~~~

For configuration data used in build logic, however, **providers.systemProperty(...)** is usually better because Gradle can track the configuration source and evaluate the value when needed. System.getProperty reads directly from the state of the current JVM; where and when it is called determine the observed value.

### 6.2. Which JVM Does -D Belong To?

In **./gradlew ... -Ddemo.trace=true**, the -D flag is processed by the Gradle CLI to set a system property for the Gradle runtime. That does not mean every Java process Gradle subsequently launches will also have the demo.trace property.

In a typical build, multiple JVM processes may exist:

- The JVM launching the Wrapper / Gradle client.
- The JVM running the Gradle Daemon and executing build logic.
- The JVM running tests for a Test task, separate from the Daemon.
- The JVM running an application via JavaExec, the application plugin, bootRun, or another tool.

When a task **forks a child JVM**, it creates a process boundary: the child JVM **does not automatically inherit all Java system properties from the Gradle Daemon**. Properties needed by the child task must be forwarded explicitly through proper configuration. Hence "I passed -D, why can't my test read it?" is a very common misunderstanding.

### 6.3. Forwarding a Property to the Test JVM

When a project uses the Java plugin and has a test task:

~~~groovy
plugins {
    id 'java'
}

tasks.named('test', Test) {
    systemProperty(
        'demo.trace',
        providers.systemProperty('demo.trace').orElse('false').get()
    )
}
~~~

Run:

~~~bash
./gradlew test -Ddemo.trace=true
~~~

Inside Java test code (for instance, inside a @Test method), the value can be read with:

~~~java
String trace = System.getProperty("demo.trace", "false");
System.out.println(trace);
~~~

The Java snippet above is **only an example inside a test**, not a complete standalone compilable Java program. When the test actually executes and the Test configuration above is active, the variable trace receives the string "true". Whether printed output from a test appears on the Gradle console also depends on test logging settings; do not assume every println inside a test is displayed.

### 6.4. Forwarding a Property to an Application Run via JavaExec

If the project has a JavaExec-type task, such as the application plugin's run task, the configuration can be:

~~~groovy
plugins {
    id 'application'
}

application {
    mainClass = 'example.Main'
}

tasks.named('run', JavaExec) {
    systemProperty(
        'demo.trace',
        providers.systemProperty('demo.trace').orElse('false').get()
    )
}
~~~

This is a **sample build.gradle for a project that already has an example.Main class** on the application source set; the corresponding main class must exist to run. When invoking:

~~~bash
./gradlew run -Ddemo.trace=true
~~~

Only then does the application JVM receive demo.trace per the JavaExec configuration. With Spring Boot, the bootRun task also has mechanisms to configure JVM/system properties, so check the actual task type and plugin configuration instead of assuming -D forwards automatically.

## 7. Other Value Sources Beyond -P and -D

The two CLI flags provide flexible overrides for a single run. Gradle also lets you configure properties from files or environment variables.

### 7.1. Configuration in gradle.properties

Example gradle.properties file at the **build root**:

~~~properties
appEnv=dev
buildNumber=0
systemProp.demo.trace=false
~~~

- **appEnv=dev** and **buildNumber=0** are project properties.
- **systemProp.demo.trace=false** declares the Java system property demo.trace for the Gradle runtime.
- **Without the systemProp. prefix**, an arbitrary key in gradle.properties is treated as a Gradle project property, not automatically as a Java system property.

A CLI command can override these values:

~~~bash
./gradlew showInputs -PappEnv=staging -Ddemo.trace=true
~~~

Now showInputs from Section 4 prints appEnv=staging and demo.trace=true, even though the file defaults to dev/false.

In multi-project builds, **systemProp.** in a subproject's gradle.properties is not applied by Gradle in the same way as at root; place needed systemProp entries in root or user-level configuration per Gradle's rules.

### 7.2. Passing a Project Property via -D with a Special Prefix

Gradle recognizes the convention:

~~~bash
./gradlew showInputs -Dorg.gradle.project.appEnv=qa
~~~

Here the project property appEnv has the value **qa**, even without -P. This is an intentional mechanism supported by Gradle.

Compare three commands:

~~~bash
./gradlew showInputs -DappEnv=qa
./gradlew showInputs -Dorg.gradle.project.appEnv=qa
./gradlew showInputs -PappEnv=qa
~~~

- The first sets **system property appEnv**; the showInputs task does not read this system property, so the task's appEnv still comes from the project property or default.
- The second sets **project property appEnv** via the org.gradle.project. convention.
- The third sets **project property appEnv** directly with -P; this is the clearest form when you simply want to pass a project property.

### 7.3. Passing a Project Property from an Environment Variable

A variable named **ORG_GRADLE_PROJECT_appEnv** is one way to provide the project property appEnv.

macOS/Linux:

~~~bash
ORG_GRADLE_PROJECT_appEnv=staging ./gradlew showInputs
~~~

PowerShell:

~~~powershell
$env:ORG_GRADLE_PROJECT_appEnv = 'staging'
.\gradlew.bat showInputs
~~~

The first PowerShell statement modifies the environment variable in the current terminal session; to clear the test value afterward, you can run Remove-Item Env:ORG_GRADLE_PROJECT_appEnv.

Providing configuration via environment variables is useful in CI because values can be supplied at runtime without modifying files in the repository. Still, you must use CI secret management for sensitive data and avoid printing them into logs.

### 7.4. Precedence Order for Project Properties

For project properties obtained from standard build-environment sources, Gradle's typical precedence is (**highest → lowest**):

1. **-Pname=value** on the CLI.
2. **-Dorg.gradle.project.name=value** on the CLI or matching system property.
3. **ORG_GRADLE_PROJECT_name** in the environment.
4. **gradle.properties** in Gradle User Home, then build root, then Gradle installation (following Gradle's application order).

Example:

~~~properties
# gradle.properties at build root
appEnv=dev
~~~

If you simultaneously set ORG_GRADLE_PROJECT_appEnv=qa and run a command with -PappEnv=staging, the value received by providers.gradleProperty('appEnv') is **staging**. If you omit -P while keeping the environment variable, the result is **qa**.

This is the precedence for **build-environment project property sources**. Extra properties or project model properties assigned directly in code follow their own resolution rules; avoid reusing the same name across different kinds of data.

### 7.5. Precedence Order for JVM System Properties

For a regular Java system property in the Gradle environment, explicitly specifying **-Ddemo.trace=true** takes precedence over **systemProp.demo.trace=false** from gradle.properties. When -D is omitted, the file value can apply.

Do not confuse **-Ddemo.trace=true** with **-Dorg.gradle.jvmargs=...** or **-Dorg.gradle.java.home=...**: org.gradle.* names are Gradle-specific configuration for the build/Daemon process; check the documentation when adjusting JVM flags or JDK paths.

## 8. Real-World Scenario Examples

### 8.1. Selecting a Release Environment with -P

A build script can use the project property appEnv to choose behavior for a release task:

~~~groovy
def appEnv = providers.gradleProperty('appEnv').orElse('dev')

tasks.register('showPublishTarget') {
    doLast {
        def target = appEnv.get()
        if (!(target in ['dev', 'staging', 'production'])) {
            throw new GradleException('Unsupported appEnv: ' + target)
        }
        println 'Target environment: ' + target
    }
}
~~~

~~~bash
./gradlew showPublishTarget -PappEnv=staging
~~~

~~~text
Target environment: staging
~~~

This is only an **illustrative configuration-checking task**; it does not publish artifacts. In a real build, publish/deploy tasks should be designed separately and validate the target environment before performing side effects. Avoid using -D for configuration intended as a project property.

### 8.2. Enabling Diagnostics for Code Running Inside Gradle

A plugin or build script reading the Java system property **demo.trace** can receive a value via:

~~~bash
./gradlew help -Ddemo.trace=true
~~~

The prerequisite is that the diagnostic code actually reads that property name in the **Gradle JVM**. Passing an arbitrary -Ddemo.trace does not automatically make Gradle print extra logs. If you want Gradle's built-in diagnostic logs, the flags **--info**, **--debug**, or **--stacktrace** serve different purposes and have their own behavior:

~~~bash
./gradlew help --info
./gradlew help --stacktrace
~~~

### 8.3. Combining -P and -D in One Build

A pipeline can select a profile and enable diagnostics at the same time:

~~~bash
./gradlew test -PappEnv=ci -Ddemo.trace=true
~~~

- **appEnv=ci** is a project property used in the build.
- **demo.trace=true** is a system property in the Gradle runtime.
- If the test JVM also needs demo.trace, **forwarding configuration on Test is required**, as in Section 6.3; this command alone does not guarantee tests receive the value.

## 9. Common Mistakes and Self-Checks

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Passed -DappEnv=qa yet providers.gradleProperty('appEnv') did not change | -DappEnv is a JVM system property, not a project property | Use -PappEnv=qa or the -Dorg.gradle.project.appEnv=qa convention |
| Passed -Pdemo.trace=true yet System.getProperty('demo.trace') is null | -P creates only a project property | Use -Ddemo.trace=true if build logic expects a Java system property |
| Passed -D to Gradle but tests see null | Tests run in a separate JVM | Configure systemProperty on the Test task |
| Value 'false' was treated as enabled | Code checked non-empty string instead of parsing Boolean | Use Boolean.parseBoolean and validate allowed values |
| Typing -PappEnv=Team Preview split the argument | Value containing spaces was not quoted | Quote the whole argument: '-PappEnv=Team Preview' |
| Build uses a different value from gradle.properties | A higher-precedence source like -P or environment is set | Check sources in precedence order |
| IDE/CI reads differently from terminal | JVM, environment, or Gradle invocation flags differ | Compare invocation command, Gradle Wrapper, environment variables, and IDE/CI config |
| -D flag did not change value in app run via JavaExec | Application JVM is forked separately | Forward into JavaExec or the corresponding task |

### Step-by-Step Diagnostic Checklist

1. Record the **full Gradle Wrapper command** and the shell in use.
2. Check property name spelling and exact casing.
3. Determine whether the code reads a **project property** or a **Java system property**.
4. Run the showInputs task from Section 4 to verify the reading mechanism without modifying application code.
5. Inspect other sources: gradle.properties, ORG_GRADLE_PROJECT_*, and -Dorg.gradle.project.*.
6. If the issue is in tests or the app, check which JVM process actually uses the property and its forwarding configuration.
7. Never place passwords, tokens, access keys, or sensitive data into diagnostic logs or screenshots.

## 10. Notes on Sensitive Data and Build Reproducibility

**Do not pass secrets directly in -P/-D commands** because shell history, process listings, or CI logs can capture command-line arguments. For pipelines, use CI secret stores and pass values via project-approved mechanisms; even when Gradle reads via environment variables like ORG_GRADLE_PROJECT_*, avoid logging the values. Do not assume environment variables are completely risk-free.

Choose clear, purpose-specific property names (appEnv, buildNumber, demo.trace), provide sensible defaults, and validate critical values. For tasks whose output depends on a property, declare the property as a **task input** (as in the showInputs example). Without declaring all inputs, incremental builds / up-to-date checks or caching can wrongly judge whether outputs need recomputation.

When verifying build reproducibility between a developer machine and CI, record the **Gradle Wrapper version**, meaningful -P/-D arguments, required environment variable sources, and Java/Gradle versions; do not record only the task name.

## 11. Summary as a Flag-Selection Rule

- **Need to pass configuration into the build/project?** Use **-Pname=value**, read via **providers.gradleProperty('name')**.
- **Need to set a Java system property for the Gradle runtime?** Use **-Dname=value**, read via **providers.systemProperty('name')**.
- **Want to use -D yet create a project property?** Only when intentionally using **-Dorg.gradle.project.name=value**.
- **Need the property inside the test or app JVM?** Configure **Test/JavaExec/bootRun** to forward it to the target process.

Combined example:

~~~bash
./gradlew showInputs -PappEnv=staging -Ddemo.trace=true
~~~

Two output lines from the demo task:

~~~text
appEnv=staging
demo.trace=true
~~~

## 12. Official Documentation

1. Gradle – Build Environment Configuration (project properties, system properties, precedence): https://docs.gradle.org/current/userguide/build_environment.html
2. Gradle – Command-Line Interface (-P, -D syntax and task execution flags): https://docs.gradle.org/current/userguide/command_line_interface.html
3. Gradle – Testing in Java & JVM Projects (separate JVM for Test task): https://docs.gradle.org/current/userguide/java_testing.html
4. Gradle – Test task API, systemProperty: https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/testing/Test.html
5. Gradle – Build Cache/Task Inputs: https://docs.gradle.org/current/userguide/incremental_build.html

Documentation at the current URL may evolve with the latest Gradle release. When a project uses an older Wrapper, also consult the documentation for that exact version to confirm specific behavior.