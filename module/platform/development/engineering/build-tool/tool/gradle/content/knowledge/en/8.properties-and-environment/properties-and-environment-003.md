# Precedence Order and Handling Same-Named Properties in Gradle

A Gradle project may declare the same name `buildMode` in a `gradle.properties` file, an environment variable on the host machine, a `-P` flag, a `-D` system property, and even `ext` in `build.gradle`. When build results differ between a personal machine and CI, the question to answer is: **which value is Gradle actually reading, where does it come from, and why?**

The tricky part is that Gradle has **several distinct families of properties**, each with its own lookup mechanism and precedence order. There is no single table saying "`-P` always beats everything, then `-D`, then environment" that applies to every object.

This lesson helps you:

1. Distinguish **project properties**, **Gradle properties**, **JVM system properties**, **environment variables**, **Project/task/extension** properties, and local variables in Groovy/Kotlin DSL.
2. Remember the exact source order of `providers.gradleProperty("key")` and the precedence among `gradle.properties` files.
3. Explain why `project.findProperty("key")` can differ from `providers.gradleProperty("key")` even for the same name.
4. Investigate and resolve overridden or colliding values without changing team-wide configuration just to fix one machine.
5. Practice with Gradle Wrapper examples in Groovy DSL with concrete outputs.

The syntax below uses `build.gradle` (Groovy DSL). In Kotlin DSL `build.gradle.kts`, the source rules correspond directly, though the API call syntax differs. Version names and policies are stated per current Gradle documentation; when maintaining a real project, always check the version via `./gradlew --version` and consult documentation matching that Gradle Wrapper.

## 1. Separate the Property Families Before Asking "Who Wins?"

| Type / Object | Example Source | Appropriate API to Read | Purpose |
| --- | --- | --- | --- |
| **Build-environment project property** | `-PbuildMode=release`, `ORG_GRADLE_PROJECT_buildMode`, `buildMode=dev` in `gradle.properties` | `providers.gradleProperty('buildMode')` | Parameterizing the build, configuring plugins/tasks. |
| **Gradle property** | `org.gradle.caching=true`, `org.gradle.parallel=true` | Applied automatically by Gradle; usually set in `gradle.properties` or `-Dorg.gradle.*` | Controlling Gradle's own mechanisms. |
| **JVM system property** | `-Dapp.region=local`, `systemProp.app.region=local` | `providers.systemProperty('app.region')`; sometimes `System.getProperty` | Property of the JVM running Gradle. |
| **Environment variable** | `JAVA_HOME`, `BUILD_MODE`, `ORG_GRADLE_PROJECT_buildMode` | `providers.environmentVariable('BUILD_MODE')` for raw var; `providers.gradleProperty('buildMode')` for specially prefixed var | Information supplied by the OS/CI. |
| **Built-in Project property** | `project.version`, `project.group`, `project.name` | `project.version`, `project.property('version')` | State of the Project model in Gradle. |
| **Project extra property** | `project.ext.set('buildMode', 'preview')` | `project.extensions.extraProperties.get('buildMode')` or dynamic lookup | Value dynamically added to the Project object. |
| **Local script variable** | `def buildMode = 'local'` | Local variable name `buildMode` in lexical scope | Internal Groovy script computation; does not automatically become a Project property. |

You must identify the **reading API** before determining the value. For example, `providers.environmentVariable('buildMode')` reads an environment variable literally named `buildMode`; it does not look up `-PbuildMode`. Conversely, `providers.gradleProperty('buildMode')` searches the **project property** sources defined by Gradle; it does not read arbitrary environment variables.

One name can appear at multiple layers **without direct conflict** if each layer is a different namespace. For instance, `-Dcolor=blue` creates system property `color`; `-Pcolor=red` creates project property `color`. `providers.systemProperty('color')` and `providers.gradleProperty('color')` can return **two different values** in the same build run.

## 2. Project Property Sources: How `providers.gradleProperty()` Prioritizes

For an ordinary name like `buildMode`, when read via **`providers.gradleProperty('buildMode')`**, the order from **highest to lowest** according to the current Gradle Provider API is:

| Precedence | Source | Example with Key `buildMode` |
| --- | --- | --- |
| **1** | CLI project property flag: `-P` or `--project-prop` | `./gradlew showMode -PbuildMode=cli` |
| **2** | JVM system property with special prefix `org.gradle.project.` | `-Dorg.gradle.project.buildMode=system` |
| **3** | Environment variable with prefix `ORG_GRADLE_PROJECT_` | `ORG_GRADLE_PROJECT_buildMode=env` |
| **4** | `gradle.properties` in **Gradle User Home** (`GRADLE_USER_HOME`) | `buildMode=user-home` |
| **5** | `gradle.properties` in the **build root directory** | `buildMode=root-file` |
| **6** | `gradle.properties` in the **Gradle installation directory** (`GRADLE_HOME`, if present) | `buildMode=installation` |

This table is for **build project properties read through the Provider API**. `providers.gradleProperty()` **does not** search subproject-specific `gradle.properties`, `ext`, or dynamically added `Project` properties. Do not apply this table mechanically to `project.findProperty()`, `System.getProperty()`, or a Gradle property like `org.gradle.caching`.

For example, if you have:

```properties
# gradle.properties at build root
buildMode=root-file
```

And you run:

```bash
./gradlew showMode -PbuildMode=cli
```

then `providers.gradleProperty('buildMode')` reads **`cli`**. When `-P` is omitted, the result can return to `root-file` **if there is no** higher-precedence source such as `-Dorg.gradle.project.buildMode`, `ORG_GRADLE_PROJECT_buildMode`, or the User Home file.

### 2.1. Why Not Every `-D` Is a Project Property

Compare:

```bash
./gradlew showMode -DbuildMode=system
./gradlew showMode -Dorg.gradle.project.buildMode=system
```

- `-DbuildMode=system`: sets a **JVM system property** named `buildMode`; read via `providers.systemProperty('buildMode')`.
- `-Dorg.gradle.project.buildMode=system`: sets a system property whose name follows Gradle's convention to **feed a value into the `buildMode` project property source**; read via `providers.gradleProperty('buildMode')`.

Therefore, saying "`-D` is stronger than `-P`" is wrong in this context: when both sources provide **project property `buildMode`**, `-PbuildMode` has higher precedence than `-Dorg.gradle.project.buildMode`.

### 2.2. Prefixed Environment Variables Differ from Ordinary Environment Variables

```bash
export BUILD_MODE=development
export ORG_GRADLE_PROJECT_buildMode=ci
./gradlew showMode
```

- `providers.environmentVariable('BUILD_MODE')` returns `development` from the raw variable.
- `providers.gradleProperty('buildMode')` can retrieve `ci`, following the `ORG_GRADLE_PROJECT_` rule.
- `providers.environmentVariable('ORG_GRADLE_PROJECT_buildMode')` returns `ci` if you explicitly read that exact name; however, reading a project property should use `providers.gradleProperty`.

Environment variable names can be case-sensitive on certain operating systems; keep the exact casing of the name after `ORG_GRADLE_PROJECT_`. `ORG_GRADLE_PROJECT_buildMode` and `ORG_GRADLE_PROJECT_BUILDMODE` should not be assumed to be the same key across all environments.

Note: using `export` applies to Unix shells. In PowerShell, you can set a session variable with `$env:ORG_GRADLE_PROJECT_buildMode = 'ci'`. Do not put variables containing real sensitive values into logged examples or command history.

## 3. Precedence Among Multiple `gradle.properties` Files

Gradle can read `gradle.properties` files from multiple locations. For **Gradle configuration properties** like `org.gradle.parallel`, among these standard files Gradle prioritizes:

```text
GRADLE_USER_HOME/gradle.properties
             ↓ higher priority than
<build-root>/gradle.properties
             ↓ higher priority than
<GRADLE_HOME>/gradle.properties   (if using a standalone Gradle installation)
```

In other words, **User Home beats build root, and build root beats installation** when the same Gradle property key has different values across those files (excluding higher-precedence CLI sources).

Example:

```properties
# <build-root>/gradle.properties
org.gradle.parallel=false
```

```properties
# <GRADLE_USER_HOME>/gradle.properties
org.gradle.parallel=true
```

In this setup, the value **`true` from Gradle User Home** is prioritized by Gradle. If a colleague has `true` in User Home and you do not, the same repository may build with different levels of parallelism.

**Do not confuse `GRADLE_USER_HOME` with `GRADLE_HOME`:**

- `GRADLE_USER_HOME` defaults to the `.gradle` directory in the user's home, containing personal configuration, caches, logs, and wrapper downloads; it can be changed via an environment variable or `-g`.
- `GRADLE_HOME` is the installation directory of a standalone Gradle distribution, if present. When using the Wrapper, many projects do not need to manually manage `GRADLE_HOME`.

### 3.1. Project Properties in a Subproject's File

In a multi-project build, `app/gradle.properties` may exist alongside root `gradle.properties`. You should not assume every API scans all subproject files.

- `providers.gradleProperty('buildMode')`: reads **build-level sources** as shown in Section 2's table; it **does not read** from a `gradle.properties` file located inside subproject `app/`.
- `project.findProperty('buildMode')`: queries the **dynamic Project model**, and in supported Gradle versions may pick up values attached to the current project; current documentation clearly distinguishes `gradle.properties` in the current project directory from build-level sources. Confirm your Gradle version and call site.

So data is accessed consistently across multiple subprojects, prefer placing shared project properties at the **build root** or passing them explicitly via convention/plugin APIs. If a module needs its own configuration, design the source and reading API specifically for that module's scope instead of relying on luck from implicit lookup order.

### 3.2. `systemProp.*` Properties in Multi-Project Builds

When declaring a JVM system property via `gradle.properties`, use the **`systemProp.`** prefix:

```properties
# gradle.properties at build root
systemProp.lesson.region=from-file
```

Gradle uses this value to set the `lesson.region` system property for the Gradle process. In a multi-project build, Gradle **only considers `systemProp` declarations in the root project**, ignoring `systemProp` declarations in subproject `gradle.properties` files. This is a common mistake when moving a module from a single-project to a multi-project build.

## 4. `org.gradle.*` Gradle Properties: Separate Order, Separate Purpose

Keys such as:

```properties
org.gradle.caching=true
org.gradle.parallel=false
org.gradle.jvmargs=-Xmx2g
org.gradle.warning.mode=all
```

are recognized by Gradle as **build tool configuration**. Normally you place them in root `gradle.properties` for team sharing, or in User Home for personal choices. Corresponding CLI options can be used, such as `--build-cache` / `--no-build-cache` for the build cache, or `-D` for Gradle property keys such as:

```bash
./gradlew build -Dorg.gradle.caching=false
```

For Gradle properties supported through this mechanism, `-Dorg.gradle.caching=false` takes precedence over `gradle.properties` files. For a CLI option with a direct flag, that flag controls behavior according to Gradle's CLI rules.

**`-Porg.gradle.caching=false` is not an equivalent way** to toggle the build cache. `-P` declares a **project property** named `org.gradle.caching`; it is not interpreted as setting the Gradle property via the same mechanism as `-Dorg.gradle.caching=false`.

Do not confuse `org.gradle.jvmargs` (configuring the JVM/daemon running Gradle) with `java.toolchain.languageVersion` (the JDK used by Java tasks) or `JAVA_HOME` (the JDK path provided by the environment). They all relate to Java environments, yet do not form a simple "same key, who wins" competition.

**Practical suggestion:** put shared, stable build configuration in version-controlled root `gradle.properties`. Use CLI flags for short-term testing; avoid relying on flags that teammates or CI easily forget. When results differ across machines, check `GRADLE_USER_HOME/gradle.properties` before changing shared configuration.

## 5. System Properties: `-D` and `systemProp.*` Differ from Project Properties

A JVM system property lives in the namespace of the JVM running Gradle, such as `service.region`:

```properties
# root gradle.properties
systemProp.service.region=local
```

It can be overridden for a single Gradle run:

```bash
./gradlew showSystem -Dservice.region=temporary
```

Under Gradle's system property mechanism, the CLI `-Dservice.region` value takes precedence over the corresponding `systemProp.service.region` declaration in the file. Read it properly using:

```groovy
def region = providers.systemProperty('service.region')
```

For an OS environment variable:

```groovy
def regionFromEnv = providers.environmentVariable('SERVICE_REGION')
```

The two Providers can return different values: `SERVICE_REGION` **does not automatically override** the JVM system property `service.region`. If you want logic like "CLI or system property first, then environment variable", you must **design an explicit fallback policy**:

```groovy
def effectiveRegion = providers.systemProperty('service.region')
    .orElse(providers.environmentVariable('SERVICE_REGION'))
    .orElse('local')
```

This is a **rule you wrote** in the build script, not a default precedence Gradle automatically applies between `service.region` and `SERVICE_REGION`.

### 5.1. The JVM Running Gradle and the JVM Running a Java App Are Different

Suppose you have a Java 17 class:

```java
// src/main/java/demo/ShowRegion.java
package demo;

public final class ShowRegion {
    public static void main(String[] args) {
        System.out.println(System.getProperty("service.region", "missing"));
    }
}
```

Compile and run directly with JDK 17+:

```bash
mkdir -p out
javac -d out src/main/java/demo/ShowRegion.java
java -cp out -Dservice.region=from-app demo.ShowRegion
```

Exact output:

```text
from-app
```

`-Dservice.region=from-app` in the **`java` command** is a system property of the application JVM. Meanwhile, `./gradlew -Dservice.region=from-gradle ...` sets the property on **the Gradle process**; child JVMs of `JavaExec`, `Test`, or forked applications **do not automatically inherit all `-D` properties from Gradle**. To pass a value to an app/test, configure `systemProperty` on the corresponding task, or forward it explicitly through whatever configuration mechanism the app reads.

Example illustrating this configuration snippet in a Groovy build that already applies the `application` plugin and sets `mainClass`:

```groovy
def regionValue = providers.systemProperty('service.region').orElse('local')

tasks.named('run', JavaExec) {
    systemProperty 'service.region', regionValue.get()
}
```

The snippet above is **only a configuration fragment** for the existing `run` task; it is not a standalone `build.gradle` file. The contract with the application remains the `service.region` system property passed to the JVM running `ShowRegion`. Without declaring how to forward it, relying on Gradle's `-D` to configure the application can lead to unexpected results.

## 6. Lab 1: Observing Which Value Wins in a Project

Create a dedicated directory:

```text
priority-lab/
├── settings.gradle
├── build.gradle
├── gradle.properties
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
```

The example assumes a Gradle Wrapper generated with an appropriate Gradle version and an available `java`/JDK to run Gradle. If you do not yet have a Wrapper, on a machine with a compatible Gradle installed, run `gradle wrapper --gradle-version 8.5` at the root and keep all four generated Wrapper files. The goal here is observing project properties, so no Java source code is needed yet.

**`settings.gradle`:**

```groovy
rootProject.name = 'priority-lab'
```

**`gradle.properties`:**

```properties
buildMode=from-root-file
systemProp.lesson.region=from-root-systemprop
```

**`build.gradle`:**

```groovy
def projectMode = providers.gradleProperty('buildMode').orElse('not-set')
def jvmRegion = providers.systemProperty('lesson.region').orElse('not-set')

tasks.register('showValues') {
    group = 'learning'
    description = 'Show project and JVM system properties'

    doLast {
        println 'projectMode=' + projectMode.get()
        println 'jvmRegion=' + jvmRegion.get()
    }
}
```

When run from the root on Linux/macOS:

```bash
./gradlew -q showValues
```

If there are **no** higher-precedence `buildMode`/`lesson.region` sources in the environment or User Home, the exact result is:

```text
projectMode=from-root-file
jvmRegion=from-root-systemprop
```

On Windows you can run `gradlew.bat -q showValues`. `-q` only reduces Gradle logging; it does not change precedence order.

### 6.1. Overriding a Project Property with `-P`

```bash
./gradlew -q showValues -PbuildMode=from-cli
```

Keeping the root file unchanged and with no other conflicting sources for the tested key, the output is:

```text
projectMode=from-cli
jvmRegion=from-root-systemprop
```

You see `-P` changes **projectMode**; `jvmRegion` is independent because it is a differently named system property.

### 6.2. Using the System Property Prefix for Project Properties

```bash
./gradlew -q showValues -Dorg.gradle.project.buildMode=from-system
```

With the same baseline environment conditions, the result is:

```text
projectMode=from-system
jvmRegion=from-root-systemprop
```

If **both** are passed:

```bash
./gradlew -q showValues -PbuildMode=from-cli -Dorg.gradle.project.buildMode=from-system
```

the `projectMode` output line is:

```text
projectMode=from-cli
```

Reason: `-PbuildMode` ranks ahead of `-Dorg.gradle.project.buildMode` in the **project property** precedence table.

### 6.3. Overriding an Independent System Property

```bash
./gradlew -q showValues -Dlesson.region=from-cli-system
```

If the project property still comes from the root file, the output is:

```text
projectMode=from-root-file
jvmRegion=from-cli-system
```

Note that `-Dlesson.region` here **does not have** the `org.gradle.project.` prefix, so it **does not override** `buildMode`.

### 6.4. Testing a Project Property Environment Variable

On Linux/macOS, set the variable for a single invocation only:

```bash
ORG_GRADLE_PROJECT_buildMode=from-env ./gradlew -q showValues
```

According to current Gradle's `providers.gradleProperty` lookup order, if there is no `-P`, no `-Dorg.gradle.project.buildMode`, and no higher-precedence colliding source, you will see:

```text
projectMode=from-env
jvmRegion=from-root-systemprop
```

In PowerShell, you can set it for the terminal session and then delete it after testing:

```powershell
$env:ORG_GRADLE_PROJECT_buildMode = 'from-env'
.\gradlew.bat -q showValues
Remove-Item Env:ORG_GRADLE_PROJECT_buildMode
```

**Do not leave test variables active across later runs** and then conclude root `gradle.properties` "doesn't work". When names collide, the special environment variable may be the dominating source. To repeat the experiment cleanly, clear sources outside the scope being tested or use a dedicated Gradle User Home for the lab; do not carelessly delete real user configuration.

## 7. Lab 2: Two `gradle.properties` Files with the Same Key

In the lab above, root has:

```properties
buildMode=from-root-file
```

You can create an **isolated Gradle User Home for testing** in the same directory, e.g., `lab-user-home/gradle.properties`:

```properties
buildMode=from-user-home
```

On Linux/macOS, invoke:

```bash
./gradlew -g ./lab-user-home -q showValues
```

In an environment without `-P`, `-Dorg.gradle.project.buildMode`, or `ORG_GRADLE_PROJECT_buildMode`, the User Home file's project property source beats the root file; the corresponding line is expected to be:

```text
projectMode=from-user-home
```

There may be additional logs or Gradle distribution downloads depending on the Wrapper and the new Gradle User Home; the example specifies only **the line printed by the task**.

Adding `-PbuildMode=from-cli` to the same command changes the value to `from-cli`, showing that CLI project properties outrank the User Home file. Thanks to `-g`, you can verify the rule without modifying your real `~/.gradle/gradle.properties`.

For a Gradle property key like `org.gradle.parallel`, you can test the same User Home > root rule. To properly **observe** the effect of `org.gradle.parallel`, you need a multi-project build with suitable tasks; do not rely solely on log line counts from a tiny single run to conclude parallelism actually improved performance.

## 8. Why Can `project.findProperty()` Differ from `providers.gradleProperty()`?

This is a **Project-model-level** name collision, distinct from two files declaring the same property.

`providers.gradleProperty('key')` is an API that reads **build-level property sources**, returning a `Provider<String>` and supporting lazy configuration. It does not search extra properties and extensions added to `Project`.

Meanwhile, `project.findProperty('key')`, `project.property('key')`, and `project.hasProperty('key')` search the **dynamic Project model**. According to current Gradle documentation, within the current `Project` scope, the lookup order can include:

1. **Built-in/directly configured properties on `Project`**, such as `version`, `group`, `description`.
2. **Extra properties** of the `Project` itself.
3. **An extension** with the requested name.
4. **A task** with the requested name.
5. In versions that still support it, extra properties/extensions of **parent Projects**, from nearest ancestor to root.

In Gradle 9.6, implicit lookup up to parent Projects is deprecated, and documentation targets removal in Gradle 10. This is why cross-project access should use explicit APIs like `rootProject.ext.foo` or a dedicated convention design; for projects on Gradle 8.x, consult version policies when upgrading.

In addition to model object ordering, **project properties from Gradle sources** are also populated into extra properties or matching Project properties. An explicit `ext.set('key', value)` **assignment** can shadow a `-P` value when read via dynamic lookup. Therefore you must never claim `-P` is always the final value of `findProperty` if the build script overwrote it on `Project` using another API.

### 8.1. Example with Two Different Results Where Both Are Correct

Suppose root `gradle.properties` has:

```properties
buildMode=from-file
```

And the following snippet is in `build.gradle` (to observe during configuration):

```groovy
def inputMode = providers.gradleProperty('buildMode')

// Explicitly write an extra property with the same name onto Project.
project.extensions.extraProperties.set('buildMode', 'from-extra')

println 'provider=' + inputMode.getOrElse('missing')
println 'dynamic=' + project.findProperty('buildMode')
```

Run `./gradlew help -q`; with no higher-precedence source for `buildMode`:

```text
provider=from-file
dynamic=from-extra
```

Explanation:

- **`provider`** still reads from the build-level project property declared in the file.
- **`dynamic`** sees the extra property explicitly assigned on `Project`.

Even with `-PbuildMode=from-cli`, the Provider can read `from-cli` while `findProperty` still sees `from-extra` after the script sets `ext`. This is not a Gradle bug "forgetting `-P` precedence"; you are using **two APIs with different lookup scopes**.

Using `println` at the top level is only for illustration in this lab: it runs during the **configuration phase**, even for the `help` task. In real builds, avoid printing sensitive configuration and avoid top-level side effects.

### 8.2. Local Variables Can Shadow Other Names in DSL Code

```groovy
def buildMode = 'local-value'
```

This is a **local variable** in the Groovy script; it does not automatically add `buildMode` to `Project` or `providers.gradleProperty`. Wherever lexical scope sees this local variable, writing `buildMode` can return `local-value` even if a Gradle project property with the same name has value `from-file`.

A clear way to compare them is:

```groovy
def buildMode = 'local-value'
def externalMode = providers.gradleProperty('buildMode').getOrElse('missing')

println 'local=' + buildMode
println 'external=' + externalMode
```

In a lab with `buildMode=from-file` and no other overrides:

```text
local=local-value
external=from-file
```

To avoid confusion, give local variables descriptive names like `effectiveMode`, `configuredMode`, or `modeProvider`; when checking a specific source, always call the source-explicit API instead of an unqualified name.

## 9. Read Methods, Fallbacks, and Errors When a Key Is Missing

| API | Lookup Source | When Key Is Absent | When to Use |
| --- | --- | --- | --- |
| `providers.gradleProperty('key')` | **Build-level** project property from `-P`, `-Dorg.gradle.project.*`, special env, and standard files | Provider **has no value**; `.get()` throws when called | Build input configuration, laziness, task input wiring. |
| `providers.systemProperty('key')` | JVM system property | Provider has no value | Gradle JVM configuration that needs to be read. |
| `providers.environmentVariable('KEY')` | OS environment variable by exact name | Provider has no value | External/CI config; do not assume mapping to project property. |
| `project.findProperty('key')` | Dynamic Project lookup, including ext/extension/task/ancestor depending on version | Returns `null` | When dynamic Project model lookup is required. |
| `project.property('key')` | Same dynamic lookup scope | Throws an error if property is missing | Required property by contract. |
| `project.hasProperty('key')` | Same dynamic lookup scope | Returns `false` | Existence check; does not resolve collisions itself. |
| `project.extensions.extraProperties.has('key')` | Extra properties **of the specified Project** | Returns `false` | Checking the exact scope of `ext`. |

You can use an **explicit** fallback:

```groovy
def mode = providers.gradleProperty('buildMode').orElse('development')
```

`orElse('development')` uses the fallback **only when the Provider has no value**; it **does not write back** to any file and does not make `buildMode` appear in other lookup APIs. If the supplied property is an empty string, you must define your own policy on whether to accept or reject empty strings; do not assume the Provider treats it as "absent".

For required settings, you can intentionally demand the value with `.get()` at the appropriate time, or configure an explicit validation task. However, do not call `.get()` at the top level too early when the value may be configured later or when you want to keep configuration lazy.

### 9.1. Distinguishing Fallback from Default Precedence

Example:

```groovy
def apiBaseUrl = providers.gradleProperty('apiBaseUrl')
    .orElse(providers.environmentVariable('API_BASE_URL'))
    .orElse('http://localhost:8080')
```

This is a custom policy that **you** designed: use the Gradle project property if present, otherwise the raw `API_BASE_URL` environment variable, and finally the default URL. It **does not prove** that `API_BASE_URL` has a built-in position in `providers.gradleProperty('apiBaseUrl')`'s precedence order.

This approach is better than scattering `System.getenv()` or `findProperty()` calls across multiple tasks with inconsistent orderings.

## 10. Name Collisions with Built-in Properties, Tasks, and Extensions

Names such as `name`, `version`, `group`, and `description` already have meaning in the `Project` model. Plugins may also add extensions like `java` or `application`, or tasks named `test`, `build`, or `jar`.

Consider the differences among:

```groovy
project.version
providers.gradleProperty('version')
project.findProperty('version')
```

`project.version` is the Project's property. `providers.gradleProperty('version')` looks up the **build-level project property source** named `version`; the two APIs can observe values applied along different paths. `project.findProperty('version')` prioritizes the Project's own property under dynamic lookup. If you need a custom variable for your release process, choose a clear name like `releaseVersion` instead of accidentally shadowing `version` or adding a `version` extension.

Similarly, the `test` task and a `test` project property are two different entities; do not reuse the same name just to save keystrokes. To reference a task, call `tasks.named('test')` rather than inferring values from `project.findProperty('test')`.

A helpful rule in multi-project builds:

```groovy
// Explicit name and owner of the property:
rootProject.extensions.extraProperties.get('releaseChannel')
project.extensions.extraProperties.get('moduleChannel')
```

Both reads are valid only when the key is actually declared on the corresponding object. They are **not** a mechanism for synchronizing properties between the root and all subprojects; you need an appropriate configuration/sharing design for that.

## 11. Handling Duplicate Keys Within the Same File

If a `gradle.properties` file contains two lines:

```properties
buildMode=dev
buildMode=release
```

then the file itself is ambiguous to maintainers. The `.properties` parser will retain one value for the duplicate key according to its parsing rules, yet **never use key repetition as a precedence design mechanism**. Keep each key occurring **once** in a file, and use `-P`, environment variables, or clearly designed configuration variants when overrides are needed.

Likewise, avoid passing the same CLI option twice hoping to rely on "last value wins". Documentation rules and command parser behavior can change more easily than a single unambiguous setting. When overriding a single run, pass one clear override.

For files generated by automated tools/scripts, consider checking for duplicate keys before writing; a simple habit is reviewing `gradle.properties` in code review or using an appropriate linter. Key names with dots, hyphens, casing differences, or escape sequences may be interpreted according to Java `.properties` rules; do not guess key equivalence by eye alone.

## 12. Diagnosing "My Machine Produces a Different Value from CI"

A real-world scenario: the repository has:

```properties
# Committed root gradle.properties
buildMode=development
```

Your machine runs `./gradlew showMode` and gets `development`; CI runs the same command and gets `release`. Before editing the root file, investigate in this direction:

1. **Which API read the value?** `providers.gradleProperty`, `project.findProperty`, `providers.systemProperty`, or `System.getenv`? You cannot trace the source without knowing the API.
2. **Did CI pass `-PbuildMode=release`?** Check the actual command in the workflow/job template.
3. **Is `-Dorg.gradle.project.buildMode=release` set?** Do not confuse it with `-DbuildMode`.
4. **Is `ORG_GRADLE_PROJECT_buildMode` set?** Check pipeline, runner, or secret injection environment configuration.
5. **Where does `GRADLE_USER_HOME` point?** A runner may use a different User Home than your personal machine; a `gradle.properties` file there can override the root file.
6. **Does any script/plugin set `ext.buildMode`?** If code reads via `findProperty`, an extra property can shadow the project property source.
7. **Is the subproject context different?** In multi-project builds, where dynamic lookup is called and parent/child properties can change the resolved value.
8. **Have you compared the Gradle Wrapper and daemon/JVM?** Run `./gradlew --version` and use the Wrapper both locally and in CI to keep configuration handling consistent.

To investigate safely, print the **source name** and "present/absent" status first. Print values only when certain they contain no secrets. For sensitive properties, you can log `present=true` and a generic environment label without writing tokens/passwords directly.

### 12.1. A Helper Task to Check Presence

In a Groovy DSL project you can create:

```groovy
def propertyInput = providers.gradleProperty('buildMode')
def environmentInput = providers.environmentVariable('ORG_GRADLE_PROJECT_buildMode')

tasks.register('diagnoseMode') {
    doLast {
        println 'buildMode.present=' + propertyInput.present
        println 'envOverride.present=' + environmentInput.present
    }
}
```

These log lines tell you whether a source is set, though `envOverride.present=true` **does not prove** it is the final winning source if a higher-precedence `-P` or `-Dorg.gradle.project.*` is present. Likewise, `buildMode.present=true` only tells you the Provider has a value; it **does not trace back** to the exact winning source.

To distinguish deeply, inspect the sources supplied on the CLI, in CI management settings, and in accessible configuration files. You should not "debug by printing all of `System.getenv()` / `System.getProperties()`" because that can leak sensitive data into logs.

## 13. Collision Scenarios and Outcomes to Remember

| Scenario | Correct Value / Handling |
| --- | --- |
| `-PbuildMode=cli` and root file `buildMode=file` | `providers.gradleProperty('buildMode')` selects `cli`. |
| `-PbuildMode=cli` and `-Dorg.gradle.project.buildMode=sys` | The project property Provider selects `cli`. |
| `-DbuildMode=sys` and root file `buildMode=file` | `providers.systemProperty('buildMode')` sees `sys`; `providers.gradleProperty('buildMode')` can still see `file`. |
| Raw var `BUILD_MODE=env` and root file `buildMode=file` | Not automatically the same key; use `providers.environmentVariable('BUILD_MODE')` if you want the raw var. |
| `ORG_GRADLE_PROJECT_buildMode=env` and root file `buildMode=file` | Under current Provider order, `env` takes precedence over the root file if no `-P`/`-Dorg.gradle.project.*` precedes it. |
| User Home `buildMode=user` and root `buildMode=file` | Among standard files, User Home takes precedence over root. |
| Root `org.gradle.parallel=false`, User Home `org.gradle.parallel=true` | Gradle property from User Home takes precedence, unless a higher CLI override is given. |
| Root `systemProp.service.region=local`, CLI `-Dservice.region=ci` | System property read by `providers.systemProperty('service.region')` gets the CLI value. |
| `ext.set('buildMode','extra')` and root `buildMode=file` | Dynamic lookup `findProperty('buildMode')` can see `extra`; the build-level Provider still reads the file source. |
| `def buildMode='local'` and `-PbuildMode=ci` | The local variable `buildMode` in its scope remains `local`; the build-level Provider sees `ci`. |
| `-Porg.gradle.caching=false` | A project property with a special-looking name; do not use it in place of `-Dorg.gradle.caching=false` to configure the build cache. |
| `project.version` and `providers.gradleProperty('version')` | Check the API and assignment timing; do not assume they are always equal. |

These outcomes carry the condition "assuming no higher-precedence source" so a User Home file or runner setting does not alter expectations. **Right scope and right API** matter more than memorizing a single universal precedence chart.

## 14. Design Rules to Prevent Name Collisions

**Name by purpose.** Prefer `releaseChannel`, `dependencyMirrorUrl`, `runIntegrationTests` over generic names like `name`, `version`, `test` that easily collide with Project/task/extension members. When you need the Project's `version`, access `project.version` explicitly.

**Choose one default source for the team.** Place non-sensitive, shared values in root `gradle.properties` or a convention plugin. Minimize undocumented configuration differences across machines.

**Choose one documented override path.** For a parameter that changes per job, `-P` or a specially prefixed env var are clear mechanisms. If using env vars in CI, document the exact `ORG_GRADLE_PROJECT_...` name in deployment guides and manage secrets with the CI platform's security features.

**Use the Provider API for build environment inputs.** `providers.gradleProperty`, `providers.environmentVariable`, and `providers.systemProperty` support lazy reading and integrate with Gradle's configuration tracking. Use `findProperty` only when you genuinely need the dynamic Project model.

**Declare fallbacks in one place.** A single `Provider` with an explicit `orElse` is far better than duplicated `System.getenv() ?: project.findProperty()` snippets with varying orders. Avoid accidentally maintaining two "sources of truth" for one decision.

**Do not overwrite inputs with `ext` arbitrarily.** If `-PbuildMode` is declared as a build input, adding `project.ext.buildMode = ...` and then calling `findProperty` can produce surprising results. If you need a post-processed value, give it a different name such as `effectiveBuildMode`.

**Never commit secrets to root `gradle.properties`.** User Home files are also plaintext and need file permission protection. In CI, use a secret store and proper injection; never log credentials directly. "Having the right precedence order" does not mean "safe to print passwords to the console".

**Remember the difference between the Gradle JVM and the app JVM.** A `-D` on `gradlew` does not guarantee every `JavaExec`/`Test` sees it. If the app/test needs a property, explicitly forward it from a Provider to the right task.

**Verify versions when upgrading Gradle.** Provider API sources are relatively stable, whereas dynamic lookup, parent project lookup, and convenience APIs have deprecation timelines. Use the Wrapper and check the [version-matched build environment documentation](https://docs.gradle.org/current/userguide/build_environment.html) to avoid confusing newer guidance with older Gradle behavior.

## 15. Self-Check Exercises

**1.** Root `gradle.properties` has `buildMode=dev`; you run `./gradlew help -PbuildMode=release`. What does `providers.gradleProperty('buildMode')` yield?

**Answer:** `release`, because the `-P` source precedes the file.

**2.** Both `-DbuildMode=one` and `-PbuildMode=two` are passed. Even with the same name, must `providers.systemProperty('buildMode')` and `providers.gradleProperty('buildMode')` return the same value?

**Answer:** No. One API returns `one` from the JVM system property; the other returns `two` from the Gradle project property.

**3.** Why is `-Dorg.gradle.project.buildMode=system` different from `-DbuildMode=system`?

**Answer:** The `org.gradle.project.` prefix is Gradle's convention to map a system property to a **project property**; ordinary `-DbuildMode` is only a JVM system property.

**4.** User Home has `org.gradle.parallel=true`, root has `org.gradle.parallel=false`. With no CLI override, which does Gradle use?

**Answer:** `true` from User Home, because the User Home file takes precedence over root for Gradle properties.

**5.** The root file has `buildMode=file`, while the script calls `ext.set('buildMode', 'extra')`. Can one API read `file` and another read `extra`?

**Answer:** Yes. `providers.gradleProperty('buildMode')` only inspects build project property sources; `project.findProperty('buildMode')` searches the dynamic Project model where `ext` was explicitly set.

**6.** Are `ORG_GRADLE_PROJECT_buildMode=ci` and `BUILD_MODE=local` two ways of writing the same environment variable name?

**Answer:** No. The specially prefixed variable supplies project property `buildMode`; raw `BUILD_MODE` is used only if code explicitly reads it.

**7.** Will adding `systemProp.service.region=ci` to `app/gradle.properties` in a multi-project build definitely be applied by Gradle?

**Answer:** No. For the `systemProp` mechanism in `gradle.properties`, only the root project is evaluated by Gradle in a multi-project build.

**8.** Why is `System.getProperty('buildMode')` not a good choice for reading a value passed with `-PbuildMode=release`?

**Answer:** `-P` supplies a Gradle project property; system properties are a different namespace. Use `providers.gradleProperty('buildMode')`.

**9.** Why does `BUILD SUCCESSFUL` in logs not prove configuration values matched CI?

**Answer:** A build can succeed with different values. You must compare commands, env vars, User Home, project sources, lookup APIs, and dynamic overrides.

**10.** A task needs default `development` while allowing `-PbuildMode=release`. What is the clean way to read it?

**Answer:** `providers.gradleProperty('buildMode').orElse('development')`, then wire the result into the appropriate configuration/task.

## 16. References

- [Gradle User Manual — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): sources and precedence order, Gradle User Home, `-P`, `-D`, `systemProp.*`, Project API, and environment variables.
- [Gradle ProviderFactory API — `gradleProperty`](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/ProviderFactory.html): source order specific to `ProviderFactory.gradleProperty` and the limitation of not searching extra/subproject dynamic properties.
- [Gradle Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): syntax for `-P`, `-D`, `-g`, and related Gradle options.
- [Gradle — Best Practices](https://docs.gradle.org/current/userguide/best_practices_general.html): using `gradle.properties` to share stable build configuration.

**Key takeaway:** To resolve name collisions in Gradle, always ask **"what kind of property is it and which API is reading it?"** first. `providers.gradleProperty` applies build-level project property precedence; `org.gradle.*` has its own order; ordinary `-D` is a JVM system property; `project.findProperty` also inspects Project properties/extra/extensions/tasks. Once you identify the namespace and source, you can fix collisions without creating hard-to-control overrides.
