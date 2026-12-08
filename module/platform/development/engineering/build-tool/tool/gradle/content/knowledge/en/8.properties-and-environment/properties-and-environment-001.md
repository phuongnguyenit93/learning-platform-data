# Project Properties, System Properties, and Environment Variables in Gradle

## 1. Why Must We Distinguish These Three Types of Values?

When running Gradle, the same piece of information—such as `profile=staging`, a JDK path, a CI environment name, or JVM settings—can be passed into a build through different mechanisms. If you confuse the mechanisms, Gradle may fail to see the value, read a value from a different precedence source, or fail to forward the value to the application/test process.

| Type | Nature | Example Way to Provide | How to Read in Groovy DSL |
| --- | --- | --- | --- |
| **Project property** | Build-level configuration parameter for the project | `-Pprofile=dev` or `profile=dev` in `gradle.properties` | `providers.gradleProperty('profile')` |
| **JVM system property** | Property of the JVM running Gradle | `-Ddemo.mode=trace` | `providers.systemProperty('demo.mode')` or `System.getProperty('demo.mode')` |
| **Environment variable** | Operating system environment variable for the process running Gradle | Linux: `APP_REGION=vn ./gradlew help`; Windows PowerShell: `$env:APP_REGION='vn'` | `providers.environmentVariable('APP_REGION')` or `System.getenv('APP_REGION')` |
| **Gradle runtime property** | Configuration for the Gradle tool itself, usually prefixed with `org.gradle.` | `org.gradle.caching=true`, `org.gradle.jvmargs=-Xmx2g` in `gradle.properties` | Applied automatically by Gradle; should not be used as an ordinary business flag |

Crucially, **`-Pfoo=x` and `-Dfoo=x` are not synonymous**. An environment variable named `FOO` also does not automatically become a project property `foo`. Only names prefixed according to Gradle's rules (`org.gradle.project.` or `ORG_GRADLE_PROJECT_`) are converted accordingly.

**Goal:** After this lesson, you should be able to identify a value's namespace, its source/precedence when names collide, the appropriate way to read it, when it is read, and which process actually receives it.

Examples use **Gradle Groovy DSL** (`build.gradle`), **Gradle Wrapper**, and Java 17+ where Java code is shown. On Windows PowerShell, replace `./gradlew` with `.\gradlew.bat`.

## 2. Project Properties: Configuring the Build with `-P` and `gradle.properties`

### 2.1. Providing from the Command Line

~~~bash
./gradlew build -Pprofile=staging
./gradlew build -Pprofile=production -PbuildNumber=42
~~~

`-Pprofile=staging` provides a **project property** named `profile`; the initial value is a string. `buildNumber=42` does not automatically become an integer. Passing parameters with `-Pname=value` is suitable for changing build behavior between runs without modifying code.

### 2.2. Providing from Files

**`gradle.properties` at the root:**

~~~properties
profile=development
buildNumber=0
org.gradle.caching=true
~~~

The first two lines are ordinary project properties; the last line is a Gradle runtime property that controls the build cache. This uses **Java properties** syntax, not Groovy: there is no `def`, no curly braces, and no method calls.

You can also have `gradle.properties` in **Gradle User Home** (typically `~/.gradle/gradle.properties`) or the Gradle installation directory. Non-secret shared configuration can live in the committed root file. Personal values and credentials should not be committed.

### 2.3. Reading with the Provider API

~~~groovy
def profile = providers.gradleProperty('profile').orElse('development')

def buildNumber = providers.gradleProperty('buildNumber')
    .map { String value -> Integer.parseInt(value) }
    .orElse(0)
~~~

- `providers.gradleProperty('profile')` creates a `Provider<String>` that reads the build-level project property when needed; it does not return `null` instead of a provider.
- `orElse('development')` supplies a default when the source is absent.
- `map` converts the type lazily; if `buildNumber=abc`, `Integer.parseInt` reports a clear error instead of treating `abc` as a number.
- Wire the Provider directly to a task input or supported extension, avoiding calling `.get()` at configuration time when not yet necessary.

Reading via the `Project` model:

~~~groovy
def value = project.findProperty('profile')   // null if absent
boolean exists = project.hasProperty('profile')
def required = project.property('profile')    // throws an error if absent
~~~

`project.findProperty`, `property`, and `hasProperty` use `Project`'s dynamic lookup mechanism, which can see values such as **extra properties** in addition to build-level sources. They are **not completely equivalent** to `providers.gradleProperty`. For parameters coming from the CLI, root/user-home `gradle.properties`, or prefixed environment variables, the Provider API usually expresses intent more clearly.

### 2.4. Extra Properties Are a Different Concept

~~~groovy
ext {
    documentationLabel = 'Internal example'
}
~~~

`ext.documentationLabel` is an extra property added to `Project` through the build script; it is neither an environment variable nor a JVM system property. Do not use `ext` to hide secrets or implicitly pass data across multiple projects.

## 3. Four Sources for the Same Project Property and Precedence Order

Gradle allows providing the same project property `profile` in the following ways:

| Source | Example | Result |
| --- | --- | --- |
| CLI `-P` | `./gradlew help -Pprofile=release` | Directly provides `profile=release` |
| JVM property with Gradle prefix | `./gradlew help -Dorg.gradle.project.profile=integration` | Gradle converts it into project property `profile=integration` |
| Environment variable with Gradle prefix | `ORG_GRADLE_PROJECT_profile=staging` | Gradle converts it into project property `profile=staging` |
| Properties file | `profile=development` in `gradle.properties` | Provides default value from file |

According to `ProviderFactory.gradleProperty()`, the **highest-to-lowest precedence** order for build-level values is:

1. `-Pprofile=...` on the command line.
2. `-Dorg.gradle.project.profile=...` or an equivalent JVM system property source.
3. Environment variable `ORG_GRADLE_PROJECT_profile=...`.
4. `gradle.properties` in `GRADLE_USER_HOME`.
5. `gradle.properties` at the build root.
6. `gradle.properties` in the Gradle installation directory.

**Scenario:** the root file sets `profile=dev`; the environment sets `ORG_GRADLE_PROJECT_profile=staging`; the command includes both `-Dorg.gradle.project.profile=integration` and `-Pprofile=production`. `providers.gradleProperty('profile').get()` yields **`production`**. If you omit `-P`, you get **`integration`**; if you also omit `-Dorg.gradle.project.profile`, you get **`staging`**.

The rules above describe the sources that **`providers.gradleProperty`** reads. That does not mean every dynamic lookup on `Project` has the same scope: extra properties assigned in code or files in subprojects have separate rules. In particular, **`providers.gradleProperty` does not read `gradle.properties` in a subproject directory** as a build-level source. Prefer placing shared parameters at the root or using an extension explicitly configured per project.

### 3.1. Three Easily Confused `-D` Commands

~~~bash
./gradlew help -Dprofile=dev
./gradlew help -Dorg.gradle.project.profile=dev
./gradlew help -Dorg.gradle.caching=true
~~~

- `-Dprofile=dev` creates a **JVM system property** `profile`; it does not automatically become a project property `profile`.
- `-Dorg.gradle.project.profile=dev` creates a system property with a special prefix, and Gradle recognizes it as the **project property** `profile`.
- `-Dorg.gradle.caching=true` configures a **Gradle property** understood by the tool; it does not create a business parameter `caching`.

In a file, `profile=dev` creates a project property; `systemProp.profile=dev` creates a system property `profile`. These are two different keys, even though the resulting lookup name in both cases can be `profile`.

## 4. JVM System Properties: Is the Gradle JVM the Application JVM?

A Java system property belongs to **a specific JVM process**. In a build script:

~~~groovy
def mode = providers.systemProperty('demo.mode').orElse('normal')

// Read immediately at the moment of invocation:
def now = System.getProperty('demo.mode', 'normal')
~~~

Providing a value:

~~~bash
./gradlew help -Ddemo.mode=trace
~~~

Or set it in **root `gradle.properties`**:

~~~properties
systemProp.demo.mode=trace
~~~

The `systemProp.` prefix in the file tells Gradle to create the JVM system property `demo.mode`. `demo.mode=trace` without the prefix is instead the project property `demo.mode`. In a **multi-project build**, configuring `systemProp.*` in `app/gradle.properties` (a subproject) is **not a valid way to set a system property for the Gradle JVM**; place it at the root or pass it via the CLI using a supported mechanism.

### 4.1. Gradle JVM, Test JVM, and Application JVM Are Different

~~~bash
./gradlew test -Dapp.mode=ci
~~~

The command above configures the JVM running Gradle; it **does not guarantee** that the forked test JVM receives `System.getProperty("app.mode") == "ci"`. Similarly, `./gradlew run -Dapp.mode=ci` does not automatically apply the property to the application launched by the `JavaExec` task.

If the Java plugin is applied, you can explicitly forward it to the JVM running JUnit tests:

~~~groovy
tasks.named('test', Test) {
    systemProperty 'app.mode', providers.systemProperty('app.mode')
        .orElse('test-default')
        .get()
}
~~~

This is an **additional configuration snippet** for a `build.gradle` that already applies the Java plugin, not a standalone build script. `Test.systemProperty` configures a system property in the JVM running the tests. Calling `get()` here retrieves the value during the configuration phase for brevity; in larger builds, check Provider-aware APIs or design typed task inputs to keep configuration lazy and avoid resolving secrets too early.

### 4.2. Gradle's JVM Configuration Is Not a Java Toolchain

~~~properties
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8
org.gradle.parallel=true
~~~

- `org.gradle.jvmargs` configures the JVM running the Gradle daemon (e.g., heap size); it **does not automatically set the heap of the application or all forked test JVMs**.
- `org.gradle.parallel` is a Gradle setting, not a business project property.
- `JAVA_HOME` typically affects the JVM used to launch Gradle; **Java toolchains** can select a different JDK for compiling/running Java tasks.
- `org.gradle.java.home` can configure the JDK location for running Gradle; this still does not replace the project's `java.toolchain` configuration.

When encountering Java version errors, check `./gradlew --version` and the separately configured toolchain, rather than concluding that every JVM must match `JAVA_HOME`.

## 5. Environment Variables: Operating System and CI Inputs

Environment variables are supplied by the shell, operating system, or CI runner to the Gradle process.

**Linux/macOS:**

~~~bash
export APP_REGION=vn
./gradlew help
~~~

**Windows PowerShell:**

~~~powershell
$env:APP_REGION = 'vn'
.\gradlew.bat help
~~~

In Groovy DSL:

~~~groovy
def region = providers.environmentVariable('APP_REGION').orElse('local')
def immediate = System.getenv('APP_REGION')  // null if absent
~~~

The following variables have **different mechanisms**:

| Variable | Mechanism |
| --- | --- |
| `APP_REGION=vn` | Read with `providers.environmentVariable('APP_REGION')`; does not automatically create a project property |
| `ORG_GRADLE_PROJECT_profile=staging` | Gradle converts it into project property `profile`, read via `providers.gradleProperty('profile')` |
| `JAVA_HOME=/path/to/jdk` | Affects JVM selection depending on launcher/configuration; does not automatically become a project property |
| `GRADLE_USER_HOME=/path/to/cache` | Changes Gradle's user home directory; does not automatically create a project property |
| `CI=true` | CI environment variable; affects the build only if a script/plugin actively uses it |

Environment variable names are **case-sensitive on Linux**. If you want to set project property `profile`, use `ORG_GRADLE_PROJECT_profile` exactly; `ORG_GRADLE_PROJECT_PROFILE` cannot be assumed to automatically become `profile`.

A child process spawned by Gradle may inherit the parent process's environment by default, but plugins/tasks can modify it. To avoid guesswork, for important values verify which environment variables the corresponding `JavaExec`, `Test`, or tool task actually receives.

## 6. Lab 1: A Gradle Task Verifying All Three Sources

Create a directory `gradle-property-lab`:

~~~text
gradle-property-lab/
├── settings.gradle
├── gradle.properties
├── build.gradle
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

If you do not have the Wrapper yet, temporarily install Gradle and run `gradle wrapper` once at the root; commit the Wrapper files to VCS. This example requires no external plugins or dependency downloads.

**`settings.gradle`:**

~~~groovy
rootProject.name = 'gradle-property-lab'
~~~

**`gradle.properties`:**

~~~properties
profile=from-file
systemProp.demo.mode=from-file-system
org.gradle.caching=true
~~~

**`build.gradle` (complete):**

~~~groovy
plugins {
    id 'base'
}

def profile = providers.gradleProperty('profile').orElse('local')
def mode = providers.systemProperty('demo.mode').orElse('normal')
def channel = providers.environmentVariable('APP_CHANNEL').orElse('unset')

tasks.register('showInputs') {
    group = 'verification'
    description = 'Print non-sensitive demo values'

    inputs.property('profile', profile)
    inputs.property('mode', mode)
    inputs.property('channel', channel)

    doLast {
        println 'profile=' + profile.get()
        println 'mode=' + mode.get()
        println 'channel=' + channel.get()
    }
}
~~~

Explanation: `providers.gradleProperty`, `providers.systemProperty`, and `providers.environmentVariable` read three independent namespaces. `orElse` returns a default value. `inputs.property` declares task inputs so Gradle knows the task depends on these values. The demo task declares no outputs, so its action typically runs whenever requested; in a real artifact-producing task, you must declare appropriate outputs to enable up-to-date checks.

### 6.1. Reading Defaults

When there are no overrides from the CLI, user home, or environment:

~~~bash
./gradlew showInputs --quiet
~~~

**Task stdout:**

~~~text
profile=from-file
mode=from-file-system
channel=unset
~~~

If the machine already has `ORG_GRADLE_PROJECT_profile`, `APP_CHANNEL`, or settings in Gradle User Home, the output may differ. That is evidence of a higher-precedence source, not the script "running randomly".

### 6.2. Overriding Each Namespace Correctly

**Linux/macOS:**

~~~bash
APP_CHANNEL=beta ./gradlew showInputs -Pprofile=release -Ddemo.mode=trace --quiet
~~~

**Three lines of stdout from the task:**

~~~text
profile=release
mode=trace
channel=beta
~~~

**Windows PowerShell:**

~~~powershell
$env:APP_CHANNEL = 'beta'
.\gradlew.bat showInputs -Pprofile=release -Ddemo.mode=trace --quiet
Remove-Item Env:APP_CHANNEL
~~~

Note that `Remove-Item` deletes the variable from the active PowerShell session; if there was a previous value you need to keep, save it to restore after the lab.

### 6.3. Testing Precedence Order

~~~bash
ORG_GRADLE_PROJECT_profile=env \
  ./gradlew showInputs -Dorg.gradle.project.profile=sys -Pprofile=cli --quiet
~~~

With `APP_CHANNEL` unset, the profile line will be:

~~~text
profile=cli
~~~

Remove `-Pprofile=cli`, and the profile line becomes `profile=sys`. Remove `-Dorg.gradle.project.profile=sys` as well, and it becomes `profile=env`. The root file's `profile=from-file` is selected only when no higher-precedence source is present.

## 7. Lab 2: Java 17 Proving Application System Properties

Create **`EnvironmentApp.java`** (standalone, without Gradle yet):

~~~java
public final class EnvironmentApp {
    private EnvironmentApp() {
    }

    public static void main(String[] args) {
        String mode = System.getProperty("app.mode", "unset");
        String region = System.getenv().getOrDefault("DEMO_REGION", "unset");

        System.out.println("mode=" + mode);
        System.out.println("region=" + region);
    }
}
~~~

Compile and run on Linux/macOS:

~~~bash
javac EnvironmentApp.java
DEMO_REGION=vn java -Dapp.mode=release EnvironmentApp
~~~

**Exact stdout of the Java application:**

~~~text
mode=release
region=vn
~~~

Here `-Dapp.mode=release` is passed directly to the `EnvironmentApp` JVM, while `DEMO_REGION` is an environment variable. There is no Gradle project property because we are not running Gradle.

To run via the **Gradle Application plugin**, place the Java file at `src/main/java/EnvironmentApp.java`, create `settings.gradle` with `rootProject.name = 'java-environment-lab'`, and then create **`build.gradle`**:

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'EnvironmentApp'
}

tasks.named('run', JavaExec) {
    systemProperty 'app.mode', 'from-gradle'
    environment 'DEMO_REGION', 'vn'
}
~~~

Run:

~~~bash
./gradlew run --quiet
~~~

**Application stdout:**

~~~text
mode=from-gradle
region=vn
~~~

The `run` task is configured to **explicitly pass** the property/env to the application JVM. Because the configuration above hardcodes `from-gradle`, running `./gradlew run -Dapp.mode=other` does not automatically make `System.getProperty("app.mode")` inside the app become `other`. Do not confuse the Gradle process with the forked application process.

## 8. Eager Lookup, the Provider API, and Configuration Cache

### 8.1. Reading Immediately at Configuration Time

~~~groovy
def region = System.getenv('APP_REGION') ?: 'local'
~~~

This snippet reads the environment immediately during the configuration phase. Gradle can track environment/JVM sources read under the configuration cache and invalidate the cache when values change. However, if many frequently changing inputs are read this way, the configuration will have to be rebuilt repeatedly.

### 8.2. Wiring a Provider to a Task Input

~~~groovy
def regionProvider = providers.environmentVariable('APP_REGION')
    .orElse('local')

tasks.register('showRegion') {
    inputs.property('region', regionProvider)

    doLast {
        println 'region=' + regionProvider.get()
    }
}
~~~

This snippet can be added to a script that already applies the Base plugin. Using a Provider for a task input makes the data dependency explicit and keeps lookup lazy. Task outputs must be added when a real task produces files/artifacts; without outputs, caching of produced results cannot be expected.

| API | Meaning |
| --- | --- |
| `providers.gradleProperty('key')` | Provider for a build-level project property |
| `providers.systemProperty('key')` | Provider for a JVM system property |
| `providers.environmentVariable('KEY')` | Provider for an OS environment variable |
| `provider.isPresent()` | Checks whether a value exists (may trigger lookup) |
| `provider.get()` | Retrieves the value or fails if absent |
| `provider.orElse('fallback')` | Default when absent, still returning a Provider |
| `provider.map { ... }` | Transforms the value lazily |
| `provider.flatMap { ... }` | Creates a dependent Provider from another Provider |

### 8.3. Booleans: Presence Differs from True/False Value

Do not check `providers.gradleProperty('strict').isPresent()` to infer that strict mode is enabled: a user can pass `-Pstrict=false` and the property is still **present**.

~~~groovy
def strict = providers.gradleProperty('strict')
    .map { String value ->
        if (!value.equalsIgnoreCase('true') &&
            !value.equalsIgnoreCase('false')) {
            throw new GradleException(
                'strict only accepts true or false'
            )
        }
        return Boolean.parseBoolean(value)
    }
    .orElse(false)
~~~

`strict.get()` is a Boolean, defaulting to false when absent, and throwing an error if `-Pstrict=maybe` is passed. This is an illustrative snippet placed in `build.gradle`, whose result can be used to configure a specific task.

### 8.4. Two Notes on the Configuration Cache

- Iterating over **all** of `System.getenv()` or `System.getProperties()` during configuration increases the number of configuration inputs and can cause unnecessary cache misses. If you need a group of prefixed env vars, an API like `providers.environmentVariablesPrefixedBy('JDK_')` (in supported Gradle versions) is cleaner.
- The configuration cache may store task state. If a secret is resolved early and stored in a task field, the sensitive value can end up in cached data. The Provider API only supports safe handling when **wiring and read timing** are done properly; it does not by itself guarantee secrets will not leak into logs or artifacts.

## 9. Multi-Project Builds: Scope and Default Sources

Example structure:

~~~text
company-build/
├── settings.gradle
├── gradle.properties
├── app/build.gradle
└── core/build.gradle
~~~

**`settings.gradle`:**

~~~groovy
rootProject.name = 'company-build'
include 'app', 'core'
~~~

**Root `gradle.properties`:**

~~~properties
appProfile=staging
coreMode=strict
~~~

In `app/build.gradle` you can read `providers.gradleProperty('appProfile')`; in `core/build.gradle` you can read `providers.gradleProperty('coreMode')`. Both come from the build-level source, with each project choosing meaningful property names.

Notes:
- `-PappProfile=production` can override the build-level property from the CLI, even when the task invoked is `:app:build`.
- `providers.gradleProperty` does not automatically search `app/gradle.properties` and `core/gradle.properties` as build-level sources.
- `systemProp.*` in a subproject file is not a Gradle-supported way to configure JVM system properties.
- Do not treat `-P` as a tool for passing system properties to the application JVM, or assume `:app:build` automatically picks up every developer machine env var.
- If each project has complex independent rules, use convention plugin extensions/configurations instead of an ambiguous set of property names.

## 10. Secrets and CI: Separating Supply from Consumption

### 10.1. Reasonable Supply Sources

- Personal machine: use `GRADLE_USER_HOME/gradle.properties` with appropriate filesystem permissions for credentials; **do not commit** it to the repository.
- CI: use a secret store to supply environment variables, such as `ORG_GRADLE_PROJECT_repoToken` (a standard-prefixed project property) or `REPO_TOKEN` (a regular env var).
- For repository credentials, prefer Gradle's `credentials` API for the corresponding repository to avoid assembling and logging values manually.
- Avoid putting secrets directly in `-Ptoken=...` or `-Dtoken=...`, because the command line, shell history, logs, or process arguments can expose them.
- Do not print `project.properties`, all of `System.getenv()`, `System.getProperties()`, or token contents.

Illustrative example that only **checks for the presence** of a secret without revealing its value:

~~~groovy
def token = providers.environmentVariable('REPO_TOKEN')

tasks.register('checkTokenPresence') {
    doLast {
        println(token.isPresent() ? 'REPO_TOKEN present' : 'REPO_TOKEN absent')
    }
}
~~~

This snippet does not perform publishing. In a real task, obtain the secret via a Provider at execution time and use the appropriate API; do not hold resolved secrets in task state at configuration time. When debugging, logging **the key name and present/absent status** is sufficient in most cases.

### 10.2. Separating Gradle Settings from Application Parameters

~~~properties
org.gradle.jvmargs=-Xmx2g
org.gradle.caching=true
~~~

These two lines are Gradle runtime properties. Do not use `org.gradle.*` names for custom application flags. If you need a specific Java version for compilation, configure a toolchain, for example:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

`JAVA_HOME` and a Java toolchain have different responsibilities. A Java 17 toolchain must be available or have an appropriate provisioning mechanism configured; merely having `JAVA_HOME` does not guarantee the right compiler version if the build requests a different toolchain.

## 11. Common Pitfalls

| Error / Symptom | Cause | Fix |
| --- | --- | --- |
| `providers.gradleProperty('profile')` is empty despite `-Dprofile=x` | `-Dprofile` is a system property, not a project property | Use `-Pprofile=x` or `-Dorg.gradle.project.profile=x` |
| `System.getProperty('profile')` is empty despite `-Pprofile=x` | A project property is not automatically a JVM property | Read `providers.gradleProperty('profile')` |
| `providers.environmentVariable('profile')` is empty even though root `gradle.properties` has `profile=x` | Confusing a properties file entry with an OS environment variable | Read with `providers.gradleProperty('profile')` |
| `ORG_GRADLE_PROJECT_PROFILE` does not become `profile` | Case mismatch on Linux | Use `ORG_GRADLE_PROJECT_profile` |
| Root `profile=dev` is replaced by another value | `-P`, `-Dorg.gradle.project.*`, prefixed env, or user-home file has higher precedence | Find and compare supply sources in precedence order |
| `systemProp.demo.mode` in `app/gradle.properties` has no effect | Gradle does not read `systemProp.*` in subprojects like the root | Place it at the root or use `-D` |
| `providers.gradleProperty` does not see `ext.foo` | Provider searches build-level sources; `ext` belongs to the Project model | Use the corresponding model/extension API |
| `-Dapp.mode=ci` is not visible in `JavaExec`/`Test` | The application/test JVM differs from the Gradle JVM | Configure `systemProperty` on the appropriate task |
| `-Pstrict=false` is still treated as true | Checking existence instead of parsing the string | Use `map` to parse/validate boolean |
| Changing env does not update the task | Early read, missing task input, or cache effect | Use Provider + task input; check up-to-date state |
| App heap does not increase despite `org.gradle.jvmargs=-Xmx2g` | Configures the Gradle daemon heap | Configure `Test`/`JavaExec` heap separately |
| Token appears in logs/CI | Dumping all properties/env, printing command line or task logs | Delete logs, revoke/rotate token if leaked, use a secret store |

**How to diagnose:** identify key and namespace → identify supply source (CLI/JVM/env/file) → check precedence if it is a project property → identify which process is reading → check configuration/execution timing and Provider wiring → observe with an example using non-sensitive values. `clean` will not fix choosing the wrong namespace.

## 12. Exercises with Answers

**Exercise 1:** Root sets `profile=dev`, env sets `ORG_GRADLE_PROJECT_profile=staging`, command passes `-Pprofile=production`. What is the result of `providers.gradleProperty('profile')`? **`production`**, because `-P` has the highest precedence among these sources.

**Exercise 2:** `./gradlew help -Dregion=vn`. Does `providers.environmentVariable('region')` automatically receive `vn`? **No**. Use `providers.systemProperty('region')` to read a JVM system property.

**Exercise 3:** The root file has both `systemProp.demo.mode=trace` and `demo.mode=debug`. Without overrides, `providers.systemProperty('demo.mode')` is **`trace`**, while `providers.gradleProperty('demo.mode')` is **`debug`**.

**Exercise 4:** Why does `./gradlew run -Dapp.mode=release` not guarantee the application receives `release`? **The Gradle JVM and the `JavaExec` JVM are different**; you must configure the `run` task to pass the system property to the application's JVM.

**Exercise 5:** Passing `-Pstrict=false` and checking `hasProperty('strict')` to decide whether strict mode is enabled—is that right? **No**; the property is present even when its value is false. You must parse the Boolean.

**Exercise 6:** If `:app` needs a different profile from `:core`, how should you configure it? **Use explicit names** (`appProfile`, `coreMode`) in build-level sources or per-project extensions, rather than relying on subproject files or a generic `profile` name with ambiguous meaning.

**Exercise 7:** Using the files in Section 6, run three times: default; with `-Pprofile=release`; with `-Dorg.gradle.project.profile=system` and `ORG_GRADLE_PROJECT_profile=env`. Observe the output of `showInputs` and explain why the result changes.

**Completion criteria:** You can distinguish `-P`, `-D`, ordinary env vars, prefixed env vars, and `gradle.properties`; write a task using Providers; verify precedence; and understand the boundary between the Gradle JVM and Java application/test JVMs.

## Official Documentation for Reference

- [Gradle: Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html) — property groups, how to provide them, and precedence order.
- [Gradle: ProviderFactory API](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/ProviderFactory.html) — `gradleProperty`, `systemProperty`, and `environmentVariable`.
- [Gradle: Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html) — Provider, Property, `map`, `orElse`, and lazy wiring.
- [Gradle: Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html) — environment/system properties as configuration inputs.
- [Gradle: Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html) — protecting credentials and cached data.
- [Gradle: JavaExec](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.JavaExec.html) and [Gradle: Test](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html) — configuring individual task JVMs/processes.
