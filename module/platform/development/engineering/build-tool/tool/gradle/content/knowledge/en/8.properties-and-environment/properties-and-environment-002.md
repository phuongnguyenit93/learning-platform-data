# Setting Properties at Project, User, and Command-Line Scopes

**Topic:** Build Tool Gradle  
**Knowledge Group:** Properties and Environment

## Learning Objectives

After this lesson, you can:

1. Explain the three common Gradle configuration scopes: **project-level**, **user-level**, and **per-command-line invocation**.
2. Distinguish **Gradle properties** (configuring Gradle itself), **project properties** (values for build logic), **Java system properties**, and **environment variables**.
3. Place project properties in `root/gradle.properties`, `GRADLE_USER_HOME/gradle.properties`, or pass them via `-P`, `-Dorg.gradle.project.*`, and `ORG_GRADLE_PROJECT_*`.
4. State the exact precedence order when multiple sources set **the same project property**; recognize why individual team members' configurations can override committed configuration.
5. Access values using the Provider API in Groovy DSL, define default values, and explicitly pass values from Gradle to a Java 17 application JVM.
6. Troubleshoot common scenarios: configuration working in CI but failing locally, missing properties, misconfigured JDKs, variable name collisions, and secret exposure risks.

This lesson is scoped to **Gradle build properties and configuration scopes**. A property read in a build script does not automatically become configuration for every packaged or deployed application process.

## 1. Why Separate Property Scopes?

Suppose a team is developing a Java application together:

- Every member needs the same build cache settings and sensible project defaults.
- Each person may use a different JDK path, proxy, or Gradle memory configuration.
- The CI system must pass an environment name or build identifier for **a specific run**, without modifying files in Git.
- Sometimes a developer wants to temporarily override a value to test a case.

If you put all configuration in a single file and always edit it directly, machine-specific changes can accidentally end up in commits; CI lacks inputs; or one person's command gets overridden by another person's personal settings. Gradle allows multiple **configuration sources** to separate those needs.

Key questions to ask before writing:

> Is this property meant to configure **Gradle**, **a project/plugin**, **the JVM running Gradle**, or **the Java application at runtime**? Should it be shared across the team, tied to a user/machine, or exist only for a single run?

## 2. Three Scopes You Will Use Frequently

### 2.1. Project Scope: root/gradle.properties

Place the `gradle.properties` file at the **root directory of the build**, alongside `settings.gradle` and `build.gradle`. This is the ideal place for default values **safe to share** across team members.

Example:

~~~text
sample-app/
├── settings.gradle
├── build.gradle
├── gradle.properties
├── gradlew
├── gradlew.bat
└── src/main/java/demo/Main.java
~~~

Contents of `root/gradle.properties`:

~~~properties
# Gradle settings: take effect as defined by Gradle
org.gradle.caching=true

# Project properties: carry business meaning only if scripts/plugins read them
appMode=development
appLabel=Hello Project
~~~

- `org.gradle.caching=true` is a **Gradle property**; Gradle understands it to enable the build cache when eligible.
- `appMode=development` and `appLabel=Hello Project` are **project properties**; they become data for build scripts or plugins to consume.
- Without logic using `appMode`, adding `appMode=development` does not automatically alter the Java program or create a new task.

**When should you commit this file?** When settings are non-sensitive and should apply consistently across the team. Do not commit tokens, passwords, or personal machine paths. When the file is a shared source of settings, version control ensures a code commit carries the same default build configuration.

### 2.2. User Scope: GRADLE_USER_HOME/gradle.properties

Gradle User Home holds caches, init scripts, logs, and per-user configuration. Its default location is usually **~/.gradle** on Linux/macOS or the **.gradle** folder under the user profile on Windows. The `GRADLE_USER_HOME` environment variable or corresponding configuration mechanism can change this location.

Example file:

~~~text
~/.gradle/gradle.properties
~~~

Illustrative contents:

~~~properties
# Specific to the user running Gradle
org.gradle.jvmargs=-Xmx3g -Dfile.encoding=UTF-8

# Project property value specific to this machine
appMode=local-user
~~~

- `org.gradle.jvmargs` tunes the JVM executing Gradle/daemon according to Gradle's mechanism; it does **not** automatically increase the heap of a Java application launched by the `run` task or of all test workers.
- `appMode=local-user` affects builds that read the `appMode` project property through standard configuration sources, unless a higher-precedence source is present.
- The file in user home is not part of the repository. Therefore it can cause "works differently on my machine than my teammate's" if two machines have different values.

**Scope warning:** User-level `gradle.properties` can affect **multiple Gradle projects** for the same user. Only place customizations here that truly need broad application; avoid adding generic keys like `version`, `name`, `status`, or hard-to-trace keys. Putting project-specific config in user home can cause unexpected overrides in other projects.

### 2.3. Command Line: A Single Gradle Run

The **-P** option sets a project property for the current invocation:

~~~bash
./gradlew showConfig -PappMode=staging
~~~

On PowerShell:

~~~powershell
.\gradlew.bat showConfig -PappMode=staging
~~~

This is the natural way to temporarily try a value. Subsequent runs without `-P` revert to values from the remaining sources.

Another variant uses a **Java system property with a special prefix**:

~~~bash
./gradlew showConfig -Dorg.gradle.project.appMode=staging
~~~

When Gradle sees a system property name starting with `org.gradle.project.`, it exposes the remainder of the name as a project property: in the example above, `appMode`.

An **environment variable** can also create a project property if its name follows the convention:

~~~bash
export ORG_GRADLE_PROJECT_appMode=staging
./gradlew showConfig
~~~

PowerShell equivalent:

~~~powershell
$env:ORG_GRADLE_PROJECT_appMode = 'staging'
.\gradlew.bat showConfig
Remove-Item Env:ORG_GRADLE_PROJECT_appMode
~~~

This configures the **process environment** and child processes inheriting that variable, which differs from editing a file. In an open terminal, the value typically persists until you unset it, open a new terminal, or the system changes the environment. Thus "per single run" applies most cleanly to **CLI `-P`/`-D`**, whereas an environment variable lives for the scope of the environment where you set it.

## 3. Four Property Types You Must Distinguish

Each mechanism may include the word "property", yet they are not consumed in the same place:

| Type | Example Way to Set | Typical Usage | Automatically Enters App JVM? |
|---|---|---|---|
| **Gradle property** | `org.gradle.caching=true` in `gradle.properties` | Controls Gradle behavior | No |
| **Project property** | `appMode=dev` in `gradle.properties` or `-PappMode=dev` | Build scripts/plugins use `providers.gradleProperty('appMode')` | No |
| **Gradle JVM system property** | `-Ddemo.trace=true` or `systemProp.demo.trace=true` | Build process uses `providers.systemProperty('demo.trace')` | Not automatically |
| **Environment variable** | `ORG_GRADLE_PROJECT_appMode=dev` | Converted by Gradle into a project property by prefix; other env vars can be read by build logic | Not automatically |

**Remember two important prefixes:**

- **org.gradle.project.KEY** on a Java system property converts to **project property KEY**. For example, `-Dorg.gradle.project.appMode=production`.
- **systemProp.KEY** in `gradle.properties` creates **Java system property KEY for the JVM running Gradle**, for example `systemProp.http.proxyHost=proxy.example.org`. In a multi-project build, only root `gradle.properties` is evaluated for `systemProp.*` under Gradle's documented rules; do not scatter the same key across subprojects expecting automatic merging.

For example, the following commands are **not equivalent**:

~~~bash
./gradlew showConfig -PappMode=cli
./gradlew showConfig -DappMode=cli
./gradlew showConfig -Dorg.gradle.project.appMode=cli
~~~

- Command 1 creates project property `appMode`.
- Command 2 creates JVM system property `appMode`; `providers.gradleProperty('appMode')` does not automatically receive that value.
- Command 3 creates a prefixed system property that Gradle interprets as project property `appMode`.

**Another note:** `JAVA_HOME` specifies an initial JDK for the Gradle launcher/daemon depending on environment conditions; `org.gradle.java.home` or daemon JVM criteria can determine the JVM running the build; Java toolchain specifies the JDK for corresponding compile/test/run tasks. These are separate mechanisms—do not treat `appMode`, `org.gradle.java.home`, `JAVA_HOME`, and `java.toolchain` as the same thing.

## 4. Precedence Order When Multiple Sources Set the Same Project Property

This is the most important part of the lesson. With the **Provider API `providers.gradleProperty('appMode')`**, sources are evaluated in precedence order from **highest to lowest**:

| Precedence | Source | Example |
|---|---|---|
| 1 — Highest | CLI project property `-P` | `-PappMode=cli` |
| 2 | JVM system property prefixed with `org.gradle.project.` | `-Dorg.gradle.project.appMode=system` |
| 3 | Environment variable `ORG_GRADLE_PROJECT_` | `ORG_GRADLE_PROJECT_appMode=environment` |
| 4 | `GRADLE_USER_HOME/gradle.properties` | `appMode=user` |
| 5 | Build `root/gradle.properties` | `appMode=project` |
| 6 — Lowest | Gradle `installation/gradle.properties` (if present) | `appMode=installation` |

**Example:** A build has `root/gradle.properties` containing `appMode=project`, user home contains `appMode=user`, the environment has `ORG_GRADLE_PROJECT_appMode=environment`, and the command passes `-PappMode=cli`. By this order, the Provider returns **cli**. If `-P` is omitted, **environment** remains, provided no higher-precedence system property source is present.

This is the **precedence order of project properties** via standard Gradle sources; do not apply it mechanically to every kind of property. Gradle settings such as `org.gradle.caching` can have dedicated CLI flags/settings; Java system properties have their own order. Also do not use this table to predict the outcome of a custom file if a build script manually reads that file and reassigns values.

### 4.1. Project Root and Subproject Directories Do Not Necessarily Follow the Same Rules

In a multi-project build:

~~~text
multi-build/
├── settings.gradle
├── gradle.properties                 # standard source at build root
├── build.gradle
└── service/
    ├── build.gradle
    └── gradle.properties             # not a build-level source for Provider API
~~~

`providers.gradleProperty(...)` **does not automatically load** `gradle.properties` in the `service` directory as a build-level source. Conversely, some dynamic property lookup APIs on `Project` such as `findProperty`/`property` may inspect project-specific properties/extra properties with different order and scope.

For configuration **shared across the whole build** and to avoid confusion, place project properties at the **build root** or in standard user/CLI sources, then read them with `providers.gradleProperty` in the module that needs them. If you want data specific to `service`, design an explicit mechanism such as an extension in `:service` or a dedicated input file with a clear loader.

### 4.2. Which API Should You Use to Access Properties?

Options in Groovy DSL:

~~~groovy
// Provider: lazy, supports fallback
def modeProvider = providers.gradleProperty('appMode')
    .orElse('development')

// Dynamic lookup on Project: can return null
def possibleMode = findProperty('appMode')

// Requires property to exist; throws if missing
def requiredMode = property('appMode')

// Checks if project object has property via dynamic API
def exists = hasProperty('appMode')
~~~

The snippet above is **illustrative code placed in `build.gradle`**; it is not a standalone Java program. `providers.gradleProperty` fits when wiring values into task inputs and avoiding early reads. Meanwhile, `findProperty`/`property`/`hasProperty` search the dynamic `Project` model: extra properties, extensions, tasks, and per-project configuration can alter results compared to the Provider API, especially in multi-module builds.

**Avoid calling `get()` immediately to concatenate strings into every task** if you can pass a Provider directly via a task's `Property<T>`. In large plugins or custom tasks, Gradle's input/output model should consume providers to improve lazy configuration, incremental builds, and caching.

### 4.3. Verifying Precedence by Example

Suppose the following values coexist:

~~~text
root/gradle.properties:            appMode=project
GRADLE_USER_HOME/gradle.properties: appMode=user
Environment:                      ORG_GRADLE_PROJECT_appMode=environment
Command line:                     -PappMode=cli
~~~

When no higher-precedence system property is present, a command with `-P` reads **cli**. Removing `-P` while keeping the environment variable reads **environment**. Removing `-P`, system property, and environment reads **user**. If the user-level value is also deleted, it reads **project**.

You do not need to delete your entire `~/.gradle` or cache to test precedence order. Simply add/remove a test key intentionally in the appropriate config file; if you modified your personal machine config, remember to restore it after the experiment.

## 5. Full Practice: A Gradle + Java 17 Project

Practice goal: Gradle reads `appMode` and `appLabel` from project/user/CLI scopes, prints the values when running a task, and **explicitly passes** those values to a Java 17 program.

### 5.1. File Structure

~~~text
property-scope-lab/
├── settings.gradle
├── build.gradle
├── gradle.properties
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.properties
│       └── gradle-wrapper.jar
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
~~~

If starting from an empty directory without a Wrapper, you can create `settings.gradle`, `build.gradle`, `gradle.properties`, and `Main.java` first, then run **gradle wrapper** using an installed Gradle version to generate the Wrapper files. Afterward, use the Wrapper committed to version control. You need an appropriate JDK 17 and an environment-compatible Gradle version; if a Java 17 toolchain is not available, Gradle may fail rather than magically supplying a JDK.

**settings.gradle**

~~~groovy
rootProject.name = 'property-scope-lab'
~~~

**gradle.properties at root**

~~~properties
org.gradle.caching=true
appMode=from-project
appLabel=Hello Project
~~~

**build.gradle — Groovy DSL**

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
    mainClass = 'demo.Main'
}

// Build-level project properties: sources follow Gradle's precedence order.
def modeProvider = providers.gradleProperty('appMode')
    .orElse('default-mode')
def labelProvider = providers.gradleProperty('appLabel')
    .orElse('Hello Default')

// This task lets us see the exact values Gradle resolved.
// inputs.property makes clear which values affect the task.
tasks.register('showConfig') {
    inputs.property('appMode', modeProvider)
    inputs.property('appLabel', labelProvider)

    doLast {
        println 'appMode=' + modeProvider.get()
        println 'appLabel=' + labelProvider.get()
    }
}

// The application plugin creates the run task.
// This step bridges Gradle configuration to the JVM running Java main.
tasks.named('run', JavaExec) {
    systemProperty 'demo.mode', modeProvider.get()
    systemProperty 'demo.label', labelProvider.get()
}
~~~

**src/main/java/demo/Main.java**

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String mode = System.getProperty("demo.mode", "unset");
        String label = System.getProperty("demo.label", "unset");
        System.out.println("mode=" + mode);
        System.out.println("label=" + label);
    }
}
~~~

Java `main` uses `System.getProperty(...)` because in `build.gradle` you actively configured **systemProperty on the `run` task**. `appMode` and `appLabel` start out as project properties in the build; only when forwarded to `demo.mode` and `demo.label` does the application JVM receive the two values.

**Conditions for comparing stdout:** The example outputs below assume there are no colliding `appMode`/`appLabel` entries in Gradle User Home, environment variables, or override flags, unless explicitly specified in the example.

### 5.2. Running with Defaults

Linux/macOS:

~~~bash
./gradlew -q showConfig
./gradlew -q run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q showConfig
.\gradlew.bat -q run
~~~

Lines printed by the `showConfig` task:

~~~text
appMode=from-project
appLabel=Hello Project
~~~

Lines printed by the Java program on `run`:

~~~text
mode=from-project
label=Hello Project
~~~

Gradle may print additional logs depending on its version and log level; the two stdout blocks above represent only the lines from the task action and Java `main`. The Java 17 program needs no external libraries, using only `java.lang.System`.

### 5.3. Trying Command-Line Overrides

Run:

~~~bash
./gradlew -q showConfig -PappMode=from-cli
./gradlew -q run -PappMode=from-cli
~~~

`showConfig` prints:

~~~text
appMode=from-cli
appLabel=Hello Project
~~~

Java `main` prints:

~~~text
mode=from-cli
label=Hello Project
~~~

If using `-D` with the special prefix, the corresponding result is:

~~~bash
./gradlew -q showConfig -Dorg.gradle.project.appMode=from-system
~~~

~~~text
appMode=from-system
appLabel=Hello Project
~~~

If both `-PappMode=from-cli` and `-Dorg.gradle.project.appMode=from-system` are present, **from-cli** wins. The reason is **project property** precedence, not that `-D` failed to work.

### 5.4. Trying User-Level Overrides

In the test environment's `GRADLE_USER_HOME/gradle.properties`, add:

~~~properties
appMode=from-user
~~~

Then rerun without `-P`, `-Dorg.gradle.project.appMode`, or `ORG_GRADLE_PROJECT_appMode`:

~~~bash
./gradlew -q showConfig
~~~

Result:

~~~text
appMode=from-user
appLabel=Hello Project
~~~

**Explanation:** `appMode` from user home beats `root/gradle.properties`; `appLabel` remains the project value because no source overrides it. Before concluding Gradle has a bug, verify the exact **GRADLE_USER_HOME in use**, as it may differ from the default `~/.gradle`.

**Cleaning up the experiment:** Remove only the `appMode=from-user` line you just added to the test user-home file; do not delete the entire file or the user's real configuration. Do not commit user-home changes to the repository.

### 5.5. Trying Environment Variables

On Linux/macOS, in a shell with no higher-precedence source:

~~~bash
ORG_GRADLE_PROJECT_appMode=from-environment ./gradlew -q showConfig
~~~

Output:

~~~text
appMode=from-environment
appLabel=Hello Project
~~~

On Windows PowerShell you can do the same using the current session's environment variable:

~~~powershell
$env:ORG_GRADLE_PROJECT_appMode = 'from-environment'
.\gradlew.bat -q showConfig
Remove-Item Env:ORG_GRADLE_PROJECT_appMode
~~~

In practice, environment variables are useful when CI supplies values without modifying files; however, avoid names that are awkward across operating systems, such as keys containing dots in environment variable names. If you plan to use `ORG_GRADLE_PROJECT_`, choose clean keys like `appMode` instead of `app.mode`.

### 5.6. Explicitly Passing Values to the Application JVM

In `build.gradle`, the block:

~~~groovy
tasks.named('run', JavaExec) {
    systemProperty 'demo.mode', modeProvider.get()
    systemProperty 'demo.label', labelProvider.get()
}
~~~

means the **run task** launches the application JVM with those two Java system properties. If you remove this block, `Main.java` still compiles but prints:

~~~text
mode=unset
label=unset
~~~

This matches the Java code because `System.getProperty(key, defaultValue)` returns the default when the key is not provided. Putting `appMode` in `gradle.properties` does not alter class file contents or guarantee that running `java -cp ...` directly receives the property.

If a deployed application needs configuration, use appropriate runtime mechanisms (environment variables, `-D` for the app JVM, arguments, or framework config); document the data flow instead of assuming build properties automatically travel inside the JAR.

### 5.7. Another Command: Running the Java App Directly

After running the `classes` task:

~~~bash
./gradlew classes
java -cp build/classes/java/main demo.Main
~~~

Without adding Java system properties to the standalone `java` command, stdout is:

~~~text
mode=unset
label=unset
~~~

To provide values when running Java directly:

~~~bash
java -Ddemo.mode=production -Ddemo.label=HelloCLI -cp build/classes/java/main demo.Main
~~~

Result:

~~~text
mode=production
label=HelloCLI
~~~

**Crucial distinction:** `-Ddemo.mode=...` before the class name is a **Java system property of the directly invoked Java process**. Meanwhile, `-Dorg.gradle.project.appMode=...` on `./gradlew` is Gradle's mechanism for mapping a system property to a project property during the build.

## 6. Gradle Properties: Configuring Gradle Itself

Certain keys prefixed with `org.gradle.` are predefined by Gradle:

~~~properties
# root/gradle.properties
org.gradle.caching=true
org.gradle.parallel=true
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8
~~~

- `org.gradle.caching` configures build cache usage when tasks are eligible.
- `org.gradle.parallel` allows Gradle to consider running work in parallel according to Gradle's rules; it does not guarantee every task runs in parallel.
- `org.gradle.jvmargs` configures JVM options for the daemon running Gradle. It is not the default JVM arguments for applications forked by `JavaExec`.

When a **Gradle property** is set in multiple `gradle.properties` files, Gradle prioritizes the file in `GRADLE_USER_HOME`, then the build root, then the Gradle installation. Some settings have dedicated command-line options; for instance, you can use `-Dorg.gradle.caching=true/false` to test a specific property according to Gradle's supported rules.

**Do not assume** `-Porg.gradle.caching=true` is the standard way to change a Gradle setting. `-P` sets a project property; mechanisms for directly controlling Gradle properties and Gradle flag names should be checked in their own documentation. Similarly, a setting named `org.gradle.jvmargs` should not be read via `providers.gradleProperty` to write application business logic: Gradle itself is responsible for consuming that setting.

### 6.1. The JDK Running Gradle and Java Toolchains

Four commonly confused mechanisms:

| Mechanism | Scope | Example |
|---|---|---|
| `JAVA_HOME` | Environment determining the initial Java launcher when using Gradle Wrapper | Path to JDK installed on machine |
| `org.gradle.java.home` | Instructs Gradle on the Java home for the daemon/build JVM per Gradle rules | Local path value |
| Daemon JVM criteria | Criteria for selecting the daemon JVM when the project defines matching configuration | Specifies JDK/version for the daemon |
| `java.toolchain.languageVersion` | Selects the toolchain for compile/test and plugin-supported tasks | `JavaLanguageVersion.of(17)` |

Because JDK paths vary across operating systems, **avoid committing an absolute `org.gradle.java.home` pointing to an individual's machine** in shared project files. Instead, manage JDKs through installers, toolchains, and CI. When a build uses the wrong JDK, inspect `./gradlew --version`, `JAVA_HOME`, daemon settings, and toolchains; do not just change `-PappMode`.

## 7. How CLI Configuration Differs from Editing Files

| Goal | Where to Place | Reason |
|---|---|---|
| Default values shared by all team members | Root `gradle.properties` | Version-controlled, consistent on checkout |
| Individual/machine-specific settings | `GRADLE_USER_HOME/gradle.properties` or managed local source | Keeps personal machine settings out of Git |
| Temporary test value | `-Pkey=value` | Applies only to current invocation, easy to verify |
| Data supplied by CI at runtime | `ORG_GRADLE_PROJECT_key` or corresponding CI mechanism | Avoids editing build files/committing |
| Gradle's Java system property | `-Dkey=value` or `systemProp.key=value` per Gradle rules | Affects the JVM running Gradle, not automatically other JVMs |
| JVM configuration when running the app | `JavaExec.systemProperty`, `applicationDefaultJvmArgs`, or `java -D` command | Targets the consuming JVM directly |
| Multi-environment runtime app config | Application/framework runtime config | Independent of the build that produced the JAR |

Do not move every setting to `-P` just to get "highest precedence": when a shared value must be passed manually on every command, teammates easily forget or CI runs inconsistently. Use root `gradle.properties` for sensible defaults, allowing CLI overrides **when clearly needed**.

## 8. Storing Secrets and Configuring CI Safely

Some projects need tokens to fetch artifacts from private repositories or sign releases. Secrets can be provided from Gradle user home or CI environment variables, but **the filename `gradle.properties` itself does not encrypt or secure values**.

Practical rules:

1. **Never commit real secrets**, whether in root `gradle.properties`, `local.properties`, or custom files.
2. **Prefer your CI's secret manager** to inject values at runtime; avoid printing properties to logs, task reports, or build scans.
3. **Avoid passing secrets via `-P` on the command line**, because shell history, process lists, and CI logs may record the full command. When appropriate, use `ORG_GRADLE_PROJECT_*` from the process environment without writing values into committed scripts.
4. **Limit scope:** If only one task/plugin needs a secret, do not include it in log strings or unconditionally embed it into artifact names.
5. **Check environment variable names** and precedence rules. If both `ORG_GRADLE_PROJECT_token` from CI and `-Ptoken=...` exist, `-P` wins under the project property model, potentially selecting a different token than intended.
6. **Do not turn every secret into a project property** if a plugin already provides a suitable dedicated credential Provider mechanism. Use the plugin's safe APIs to avoid accidentally leaking values.

Example code accessing a Provider **without printing the value**:

~~~groovy
def repositoryToken = providers.gradleProperty('repoToken')

// Only pass the Provider into supported configuration/plugins;
// avoid println repositoryToken.get() when the token may be a secret.
~~~

This is a partial illustrative snippet, **not a standalone build script**. If the build genuinely requires a token, logic must handle missing values and configure authentication/credentials properly according to the repository/plugin used.

## 9. Common Pitfalls and How to Diagnose Them

### 9.1. "I edited root gradle.properties, but the value is still from my machine"

**Cause:** `GRADLE_USER_HOME/gradle.properties` contains the same key and has higher precedence than the root file, or an environment variable/CLI flag is overriding it.

**How to check:** Search for the exact key in these sources in order: `-P`, `-Dorg.gradle.project.*`, `ORG_GRADLE_PROJECT_*`, user home, root, installation. For non-sensitive keys, use a small task to print the value for comparison. Do not hastily delete all of `~/.gradle`.

### 9.2. "Machine A reads the property, Machine B reports it missing"

**Cause:** The value exists only in Machine A's user home or a local shell; root has no default.

**How to fix:** If it is a shared setting, add a non-sensitive default in root `gradle.properties` or use `orElse` on the Provider. If it is a required value that varies by machine/CI, document how to supply it and fail clearly when missing.

### 9.3. "`-DappMode=staging` does not change `providers.gradleProperty('appMode')`"

**Cause:** `-DappMode` is a Java system property, not an automatically mapped project property.

**How to fix:** Use `-PappMode=staging`, or `-Dorg.gradle.project.appMode=staging`, or read it with `providers.systemProperty('appMode')` if you genuinely intend a JVM system property.

### 9.4. "Added `appMode` to `gradle.properties`, but Java main still prints `unset`"

**Cause:** A project property in Gradle and a Java system property in the application are two different scopes.

**How to fix:** Configure the `run`/`test` task to pass `systemProperty` to the JVM, or have the application read runtime config when it executes. Use the exact example in Section 5 to observe the difference.

### 9.5. "Property in `service/gradle.properties` is not read by the Provider API"

**Cause:** `providers.gradleProperty` reads **build-level** sources, excluding `gradle.properties` in subproject directories. Some dynamic `Project` APIs have different scopes, so results may differ.

**How to fix:** Place the property at the root or a standard build-level source, or design a dedicated extension/file for the subproject and specify the API used.

### 9.6. "Running `-Pfoo` still yields a different value elsewhere"

**Cause:** Other code reads from `findProperty`, extra properties, `systemProperty`, or a plugin-loaded file. An explicitly set extra property can take precedence in `Project` dynamic lookup even while `providers.gradleProperty` still reads the build-level property.

**How to fix:** Identify **which API read the value** and which sources it supports. Avoid reusing the same key name across independent mechanisms; use the Provider API consistently when dealing with standard project properties.

### 9.7. "CI build runs out of memory even though `org.gradle.jvmargs` is set in the project"

**Possible causes:** User-level value or CLI overrode it; the error occurred in another JVM (test worker, `JavaExec`, Kotlin daemon); or worker count/JVM memory needs separate management.

**How to fix:** Identify the exact process reporting the error and configure that process. `org.gradle.jvmargs` does not guarantee memory for all child JVMs; inspect the actual environment's Gradle/JDK properties rather than raising every heap arbitrarily.

### 9.8. "Application behaves differently in production after building with `-PappMode=production`"

**Cause:** Build-time values do not automatically become runtime configuration of the packaged application. If the build script only passed the property to the `run` task, running Java from the JAR in another environment will not automatically have the value.

**How to fix:** Determine whether the value needs to be embedded at build time or supplied at runtime. For secrets, hostnames, database credentials, and production environments, usually supply them via runtime config/secret managers rather than baking them into artifacts.

### 9.9. "Unsure where `GRADLE_USER_HOME` actually points"

**Cause:** Operating systems, IDEs, terminals, or CI configure Gradle User Home differently; some processes run under different accounts.

**How to fix:** Check the actual Gradle environment and User Home configuration parameters of the running process. On personal machines it usually starts at `~/.gradle`; in CI there is often a dedicated cache path. Do not guess user home from the repository name.

## 10. Scenario Practice and Choosing the Right Source

### Scenario A: The entire team enables the build cache

**Use:** root `gradle.properties` containing `org.gradle.caching=true` committed to Git. Individual machines can still override intentionally via Gradle's precedence mechanism; if the build cache causes issues, diagnose task inputs/outputs first.

### Scenario B: One developer needs more memory for the Gradle daemon

**Use:** `GRADLE_USER_HOME/gradle.properties` containing `org.gradle.jvmargs` suited to that machine. Do not commit machine-specific paths or heap sizes into shared project files unless agreed upon by the team.

### Scenario C: CI needs to build for staging then production

**Use:** A project property like `appMode` with default `development` at root, while CI passes `-PappMode=staging` or `ORG_GRADLE_PROJECT_appMode=production`. Verify where the build script/plugin **actually uses** that property.

### Scenario D: Gradle build reads artifacts from a private repository

**Use:** CI secret manager or user-specific source wired into credentials via a Provider-aware API. Do not commit tokens and do not print them to the console while debugging.

### Scenario E: Want all compile tasks to use Java 17

**Use:** Java toolchain in `java { toolchain { ... } }` in the appropriate project/plugin. The Java version for compilation should not be represented solely by `-PappMode`. Distinguish the JDK running Gradle, the toolchain for compile/test, and the JVM running the application.

### Scenario F: A subproject has its own parameter

**Use:** A clearly named build root property like `servicePort` or a configuration extension in project `:service`. Only use `service/gradle.properties` if you intentionally choose an API aware of that source; do not expect the Provider API to scan every subproject automatically.

## 11. Decision Summary and Self-Check Exercises

| Question | Short Answer |
|---|---|
| Where do shared defaults go? | Root `gradle.properties`, committed if non-sensitive |
| Where do user/machine-specific settings go? | `GRADLE_USER_HOME/gradle.properties` or managed local source |
| How to temporarily change a project property? | `-Pkey=value` |
| How to turn a system property into a project property? | `-Dorg.gradle.project.key=value` |
| How to set a project property from a CI environment? | `ORG_GRADLE_PROJECT_key=value` |
| Which API reads a standard project property? | `providers.gradleProperty('key')` |
| Which source wins: `-P` or user-level file? | `-P` |
| Which source wins: `ORG_GRADLE_PROJECT_` env or user-level file? | Environment |
| Does a project property automatically enter Java `main`? | No, explicit wiring or runtime config is required |
| Is `service/gradle.properties` automatically a build-level Provider API source? | No |
| Where do you set Gradle daemon heap? | `org.gradle.jvmargs` via Gradle's configuration mechanism |
| How do you change the Java compilation JDK? | Java toolchain |

**Exercise 1.** `root/gradle.properties` contains `appMode=root`, user home contains `appMode=user`. You run `./gradlew showConfig` with no CLI/env/system overrides. What does `providers.gradleProperty('appMode')` return?

**Exercise 2.** Keeping the two files from Exercise 1, add `ORG_GRADLE_PROJECT_appMode=env` and `-PappMode=cli`. Which value wins? Without `-P`, what remains?

**Exercise 3.** You run `./gradlew showConfig -DappMode=system`. The build script only reads `providers.gradleProperty('appMode')`. Is it guaranteed to read `system`? How should you change either the invocation or the lookup?

**Exercise 4.** `root/gradle.properties` has `appMode=production`. You run `java -cp build/classes/java/main demo.Main` without passing `-Ddemo.mode`. What will `Main` see and why?

**Exercise 5.** A developer sets `org.gradle.jvmargs=-Xmx5g` in user home, yet a server running tests in a separate JVM still runs out of heap. Why is increasing Gradle's heap not necessarily enough?

**Exercise 6.** Why should you not commit a token into root `gradle.properties`, and what is a better way to supply tokens in CI?

**Suggested answers:**

1. `user`, because user home has higher precedence than the build root.
2. `cli` beats everything; without `-P`, `env` wins (assuming no higher-precedence system property).
3. No. Use `-PappMode=system` or `-Dorg.gradle.project.appMode=system`; if you want to read `-DappMode`, use `providers.systemProperty('appMode')`.
4. `mode=unset` if there is no runtime JVM property `demo.mode`; a project property exists only in build logic unless explicitly forwarded.
5. Because `org.gradle.jvmargs` configures the Gradle daemon, whereas `Test` or `JavaExec` tasks can use separate JVMs with different memory settings.
6. Tokens in repositories/history/logs are easily exposed. CI should use a secret manager and inject them into the process via plugin-supported mechanisms, avoiding printing values.

## Official Documentation

- [Gradle User Manual — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): `gradle.properties`, precedence order, Gradle/project/system properties, and environment variables.
- [Gradle API — ProviderFactory.gradleProperty](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/ProviderFactory.html): order of build-level sources and limitations regarding subproject `gradle.properties`.
- [Gradle User Manual — Gradle Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html): using `Provider`/`Property` for lazy access and wiring task inputs.
- [Gradle User Manual — Best Practices](https://docs.gradle.org/current/userguide/best_practices_general.html): placing shared Gradle flags in root `gradle.properties`.
- [Gradle User Manual — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `-P`, `-D` syntax, and task execution options.
- [Gradle User Manual — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): distinguishing the compile/test JDK from the JVM running Gradle.

**Key takeaway:** Use **root/gradle.properties** for shared defaults; **GRADLE_USER_HOME/gradle.properties** for user-specific settings; **-P** for a single run, along with **-Dorg.gradle.project.*** and **ORG_GRADLE_PROJECT_*** when supplying project properties via those channels. Read values using the right API, understand precedence, and actively wire them to consuming tasks/JVMs.
