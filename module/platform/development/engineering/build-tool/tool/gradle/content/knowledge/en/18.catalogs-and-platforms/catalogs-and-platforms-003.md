# Using Aliases in Dependencies and Plugins With Gradle Version Catalog

## 1. Why Use Aliases?

In Gradle, a Java module can declare dependencies using Maven coordinates and plugins using an ID and version:

~~~groovy
plugins {
    id 'io.github.ben-manes.versions' version '0.65.0'
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    testImplementation 'org.junit.jupiter:junit-jupiter-api:5.11.4'
}
~~~

This works, but if multiple subprojects copy different strings, upgrading versions, auditing dependencies, and keeping consistency become difficult. **Version Catalog** lets you define short names — **aliases** — for libraries, plugins, library groups, and versions, and then use one consistent syntax in **build.gradle** or **build.gradle.kts** files.

For example:

~~~groovy
plugins {
    alias(libs.plugins.versions)
}

dependencies {
    implementation(libs.commons.lang3)
    testImplementation(libs.junit.jupiter.api)
}
~~~

Aliases reduce duplicated strings and provide **type-safe accessors** so the IDE can suggest names. It **does not automatically download a library just because the name appears in the catalog**, does not apply plugins automatically, and **does not strictly enforce the final selected version** when Gradle resolves other version constraints.

This lesson belongs to the **Catalogs and platforms** group and focuses on how to **use aliases in dependencies and plugins**. After studying it, you will be able to:

1. Create **gradle/libs.versions.toml** with the **[versions]**, **[libraries]**, **[bundles]**, and **[plugins]** tables.
2. Use **libs.some.library** and **libs.bundles.some.group** in dependencies across Groovy DSL and Kotlin DSL.
3. Use **alias(libs.plugins.somePlugin)** in the plugins block, including **apply false** in a multi-project build.
4. Distinguish plugin aliases, library aliases, version aliases, and bundle aliases.
5. Understand how **pluginManagement.repositories** differs from **dependencyResolutionManagement.repositories**, and why catalogs do not replace them.
6. Run a multi-module Gradle example featuring **Java 17**, Apache Commons Lang, JUnit Jupiter, and an external plugin defined via an alias.
7. Avoid errors with accessors, duplicate alias names, catalogs missing in buildSrc, missing repositories, unresolved plugins, wrong scopes, or version conflicts.
8. Know how to combine aliases with platforms/BOMs, version constraints, and dependency locking when needed.

## 2. The Four Tables of gradle/libs.versions.toml

Gradle auto-detects the default catalog file at **gradle/libs.versions.toml** at the root of the build and provides the **libs** object to build scripts of projects in that build.

Example:

~~~toml
[versions]
commonsLang3 = "3.17.0"
junit = "5.11.4"
versionsPlugin = "0.65.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang3" }
junit-jupiter-api = { module = "org.junit.jupiter:junit-jupiter-api", version.ref = "junit" }
junit-jupiter-params = { module = "org.junit.jupiter:junit-jupiter-params", version.ref = "junit" }

[bundles]
junit-compile = ["junit-jupiter-api", "junit-jupiter-params"]

[plugins]
versions = { id = "io.github.ben-manes.versions", version.ref = "versionsPlugin" }
~~~

Meaning:

| Table | Definition | Usage in build script |
| --- | --- | --- |
| **[versions]** | Reusable name for a version | **libs.versions.junit** is the version accessor |
| **[libraries]** | Maven module + version or version reference | **libs.commons.lang3**, **libs.junit.jupiter.api** |
| **[bundles]** | Group of multiple library aliases | **libs.bundles.junit.compile** |
| **[plugins]** | Plugin ID and version | **libs.plugins.versions** |

**Not every table is used the same way.** A library alias is typically passed to **implementation**, **api**, **compileOnly**, **testImplementation**, or another dependency configuration. A plugin alias is passed to **alias(...)** in the **plugins** block. A version alias describes a version rather than creating a dependency by itself. A bundle is a set of **library aliases**, not a plugin bundle.

### 2.1. TOML Structure and version.ref

With:

~~~toml
[versions]
junit = "5.11.4"

[libraries]
junit-jupiter-api = { module = "org.junit.jupiter:junit-jupiter-api", version.ref = "junit" }
~~~

**version.ref = "junit"** points to the version declared in **[versions]**. When a group of artifacts shares the same release train, changing one key makes synchronization easier.

A library can also write its coordinates directly:

~~~toml
[libraries]
commons-lang3 = "org.apache.commons:commons-lang3:3.17.0"
~~~

Or separate group and name:

~~~toml
[libraries]
commons-lang3 = { group = "org.apache.commons", name = "commons-lang3", version = "3.17.0" }
~~~

These examples are **alternative definitions**; do not declare the same name **commons-lang3** three times in one TOML file. For multi-module projects, using **module + version.ref** usually makes version sharing easier.

### 2.2. Why Is It Named libs?

**libs** is the name of the default catalog. It is not a variable you must create manually in every **build.gradle**. With the file at the standard path, Gradle automatically imports it and generates accessors such as **libs.commons.lang3**.

If **gradle/libs.versions.toml** already exists, **do not re-register the same catalog** using **versionCatalogs { create('libs') { from(files('gradle/libs.versions.toml')) } }**. Declaring a duplicate catalog can cause errors or confusion. Only configure manual catalog import when genuinely using a custom name or path.

A version catalog is metadata read during configuration; **a library alias is only resolved to an artifact when the corresponding configuration needs to be resolved**.

## 3. Using Library Aliases in Dependencies

### 3.1. Groovy DSL

Instead of:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

write:

~~~groovy
dependencies {
    implementation(libs.commons.lang3)
}
~~~

Groovy DSL also commonly supports the parentheseless form:

~~~groovy
dependencies {
    implementation libs.commons.lang3
}
~~~

Both express the same dependency. Using parentheses consistently makes it easier to compare with Kotlin DSL and nested expressions.

**Do not write**:

~~~groovy
dependencies {
    implementation 'libs.commons.lang3'
}
~~~

Quotes turn the alias into a **literal string**. That is not a Gradle-generated accessor and not a valid Maven coordinate as intended. If you see a dependency notation parse error, check whether you accidentally wrapped **libs...** in quotes.

### 3.2. Kotlin DSL

In **build.gradle.kts**:

~~~kotlin
plugins {
    java
}

dependencies {
    implementation(libs.commons.lang3)
    testImplementation(libs.junit.jupiter.api)
}
~~~

**libs.commons.lang3** is the same accessor as in Groovy, though Kotlin DSL enforces stricter type checking. You do not need to declare a **val libs** variable in the script file.

### 3.3. Choosing the Right Configuration Remains the Module's Responsibility

A library alias does not decide which scope a dependency belongs to:

~~~groovy
dependencies {
    api(libs.public.contract)
    implementation(libs.internal.engine)
    compileOnly(libs.annotations.api)
    annotationProcessor(libs.annotations.compiler)
    testImplementation(libs.junit.jupiter.api)
    testRuntimeOnly(libs.junit.jupiter.engine)
}
~~~

The snippet above **illustrates usage**, assuming the catalog contains the matching aliases. To actually run it, each alias must be declared in TOML.

Semantics are still determined by **api**, **implementation**, **compileOnly**, **annotationProcessor**, **testImplementation**, and other Gradle configurations. A catalog does not automatically fix dependency scopes or apply the plugin providing those configurations.

For example, **implementation(libs.junit.jupiter.api)** does not automatically turn JUnit into a test-only dependency; it places the library on **main implementation**. Use **testImplementation** when it is a testing framework.

### 3.4. Project Dependencies Do Not Require Library Aliases

In a multi-project build:

~~~groovy
dependencies {
    implementation(project(':core'))
    implementation(libs.commons.lang3)
}
~~~

**project(':core')** references an internal subproject **include**d in settings; **libs.commons.lang3** references an external module by Maven coordinate. Version catalogs focus primarily on external coordinates. Do not try to declare a plain project path as a GAV module in **[libraries]** just to use the same syntax.

## 4. Aliases With Bundles and Version References

### 4.1. Bundles Are Used When Multiple Libraries Commonly Go Together

In TOML:

~~~toml
[versions]
junit = "5.11.4"

[libraries]
junit-jupiter-api = { module = "org.junit.jupiter:junit-jupiter-api", version.ref = "junit" }
junit-jupiter-params = { module = "org.junit.jupiter:junit-jupiter-params", version.ref = "junit" }

[bundles]
junit-compile = ["junit-jupiter-api", "junit-jupiter-params"]
~~~

In Groovy DSL:

~~~groovy
dependencies {
    testImplementation(libs.bundles.junit.compile)
}
~~~

In Kotlin DSL:

~~~kotlin
dependencies {
    testImplementation(libs.bundles.junit.compile)
}
~~~

A bundle represents **multiple library dependency declarations**. It does not merge JARs into a “fat JAR”, does not create a platform/BOM, does not guarantee all transitive versions match, and cannot contain plugin aliases.

If you only need JUnit API without parameterized tests, you can declare **testImplementation(libs.junit.jupiter.api)** directly instead of taking the whole bundle. Avoid creating overly large bundles that force unnecessary dependencies onto every module.

### 4.2. A Single Bundle Cannot Assign Multiple Scopes at Once

For example, if a bundle contains both JUnit Jupiter API and JUnit Platform Launcher, and you write:

~~~groovy
testImplementation(libs.bundles.all.testing)
~~~

then **every bundle member** is added to **testImplementation**. Gradle does not infer that one part should go to **testImplementation** and another to **testRuntimeOnly**. That is why the hands-on example below bundles only **junit-jupiter-api** and **junit-jupiter-params**, while keeping **junit-jupiter-engine** and **junit-platform-launcher** separate in **testRuntimeOnly**.

If a library requires multiple scopes or an annotation processor has its own structure, apply aliases directly in each respective configuration.

### 4.3. Version Aliases Do Not Force Resolution Outcomes

The **[versions]** table helps share declared versions. However, **a version catalog only describes requested versions**; it is not a mechanism that forces Gradle to ultimately select that exact version if the dependency graph has other constraints.

For example:

~~~toml
[versions]
commonsLang3 = "3.17.0"
~~~

That does not mean every dependency graph is guaranteed to use commons-lang3 3.17.0. Platforms/BOMs, dependency constraints, rich versions, conflict resolution, and locking can alter or block the result.

When you need to verify the selected version:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency commons-lang3
~~~

Do not treat TOML contents as sole proof of the resolved version.

## 5. Using Plugin Aliases in Plugins

### 5.1. Different From Library Aliases in Syntax and Purpose

In TOML:

~~~toml
[versions]
versionsPlugin = "0.65.0"

[plugins]
versions = { id = "io.github.ben-manes.versions", version.ref = "versionsPlugin" }
~~~

In **build.gradle**:

~~~groovy
plugins {
    alias(libs.plugins.versions)
}
~~~

In **build.gradle.kts**:

~~~kotlin
plugins {
    alias(libs.plugins.versions)
}
~~~

**alias(...)** is the dedicated API of the **plugins block** to convert a plugin dependency from the version catalog into a plugin request. Gradle resolves plugin ID **io.github.ben-manes.versions** at the specified version and applies the plugin to the project containing the plugins block.

The plugin here provides the **dependencyUpdates** task to check for newer dependency versions. **0.65.0** is an example version published on the Gradle Plugin Portal; in real projects, pick a version compatible with your Gradle/JDK and team upgrade policy. Do not blindly upgrade a plugin to the latest version just because an alias exists.

### 5.2. Using apply false in Root

In a multi-project build, an external plugin may only need to be applied to specific modules rather than root:

~~~groovy
// root build.gradle
plugins {
    alias(libs.plugins.versions) apply false
}
~~~

And in **app/build.gradle**:

~~~groovy
plugins {
    id 'application'
    alias(libs.plugins.versions)
}
~~~

**apply false** lets you declare the plugin in root **without applying it to root**; subprojects can still apply the plugin when needed. Root does not automatically gain the **dependencyUpdates** task just because of the **apply false** alias line. That task appears in the project that actually applies the plugin, such as **:app:dependencyUpdates**.

In Kotlin DSL:

~~~kotlin
plugins {
    alias(libs.plugins.versions) apply false
}
~~~

If not every module needs the plugin, avoid applying it everywhere and adding unnecessary configuration time, tasks, and classpath dependencies. Only apply it where needed.

### 5.3. Core Plugins Can Still Be Declared by ID

Built-in Gradle plugins like **java**, **java-library**, **application**, and **base** are normally written directly:

~~~groovy
plugins {
    id 'java-library'
}
~~~

They do not need an external plugin version in the catalog. Avoid inventing an external **version** for a core plugin merely to make all plugins look like aliases. Catalogs are especially valuable for external plugins whose IDs/versions must be managed, such as quality, Kotlin, code generation, or dependency reporting plugins.

### 5.4. Do Not Confuse a Plugin Alias With a Plugin Dependency

A plugin alias:

~~~groovy
plugins {
    alias(libs.plugins.versions)
}
~~~

**is not equivalent to**:

~~~groovy
dependencies {
    implementation(libs.plugins.versions)
}
~~~

The second snippet is not a way to apply a Gradle plugin. **libs.plugins.versions** is a provider of **PluginDependency**, not a Maven library alias used directly for implementation.

Conversely, **alias(libs.commons.lang3)** inside the plugins block is also wrong: **libs.commons.lang3** is a provider of an external module dependency, not a plugin dependency.

## 6. Catalogs and Repositories: Two Separate Configuration Layers

An alias can point to exact coordinates, yet Gradle still cannot download the artifact without the proper repository or credentials.

| Purpose | Configuration Location | Example |
| --- | --- | --- |
| External Java libraries | **dependencyResolutionManagement.repositories** in settings | **mavenCentral()** |
| External Gradle plugins using plugins block | **pluginManagement.repositories** in settings | **gradlePluginPortal()** |
| Reusable coordinates and versions | **gradle/libs.versions.toml** | **[libraries]** and **[plugins]** |
| Destination to publish artifacts | **publishing.repositories** | Maven releases repository |

### 6.1. Proper Settings Configuration

In **settings.gradle**:

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral()
    }
}

rootProject.name = 'catalog-alias-lab'
include ':core', ':app'
~~~

**pluginManagement** is placed before other blocks in settings. It tells Gradle where to find plugins requested by **plugins { ... }**. **dependencyResolutionManagement.repositories** allows Gradle to resolve external project libraries such as Apache Commons Lang and JUnit.

Version catalogs **do not replace** these two repositories blocks. The presence of **libs.commons.lang3** in the catalog does not guarantee Gradle is permitted to access Maven Central. Likewise, a plugin alias does not automatically add the Gradle Plugin Portal.

**RepositoriesMode.FAIL_ON_PROJECT_REPOS** is an intentional choice: if root or a subproject/plugin tries to add a project-level repository, Gradle throws an error. Therefore, the complete example omits **repositories { ... }** in **build.gradle** files. If your organization uses an internal mirror, configure the repository per policy; never bypass proxies/TLS/credentials just to make a demo run.

### 6.2. Aliases in Settings Are Not the Same as Aliases in Project Build Scripts

The default catalog is used in build scripts such as **root/build.gradle**, **app/build.gradle**, and **core/build.gradle**. Do not assume you can call:

~~~groovy
pluginManagement {
    plugins {
        alias(libs.plugins.versions)
    }
}
~~~

**This snippet is intentionally invalid/unsupported in settings.** When settings executes, plugin catalog accessors intended for project scripts are not available in that way. Gradle documentation explicitly states not to use plugin aliases from version catalogs in **settings files or settings plugins**.

If you need to set a plugin version in settings/pluginManagement, use the API and data permitted in that phase, for example:

~~~groovy
pluginManagement {
    plugins {
        id 'io.github.ben-manes.versions' version '0.65.0'
    }
}
~~~

This snippet only illustrates configuring a plugin version in settings; it does not mean the plugin has been applied to a project. Do not combine it arbitrarily with a same-version alias without deciding which version management source is canonical.

## 7. Complete Java 17 Example Using Aliases in Dependencies and Plugins

This lab has **2 subprojects**:

- **:core**: Java library providing a simple greeting.
- **:app**: Java application using **Apache Commons Lang** via a **library alias**, testing with JUnit via a **bundle alias**, and using a **plugin alias** for a version-checking task.

The lab uses **Gradle Groovy DSL**, Java 17, and real artifacts on Maven Central/Gradle Plugin Portal. The first run requires internet access or a properly configured mirror/cache. **This is a complete configuration example**, not a collection of incomplete snippets missing files.

### 7.1. Directory Structure

~~~text
catalog-alias-lab/
├── settings.gradle
├── build.gradle
├── gradle/
│   ├── libs.versions.toml
│   └── wrapper/...
├── gradlew
├── gradlew.bat
├── core/
│   ├── build.gradle
│   └── src/main/java/demo/core/Greeting.java
└── app/
    ├── build.gradle
    ├── src/main/java/demo/app/Main.java
    └── src/test/java/demo/app/MainTest.java
~~~

Wrapper files are generated once using **gradle wrapper** if a suitable Gradle CLI is installed, then committed to the repository. The commands below use **./gradlew** or **.\gradlew.bat**. You need a JDK capable of running the chosen Gradle version and a **Java 17 toolchain** installed or supplied via an appropriate provisioning mechanism.

### 7.2. settings.gradle

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        mavenCentral()
    }
}

rootProject.name = 'catalog-alias-lab'
include ':core', ':app'
~~~

Do not manually add **versionCatalogs** here: Gradle auto-loads **gradle/libs.versions.toml** from the standard path. Only include the repositories required for plugins and external Java dependencies.

### 7.3. gradle/libs.versions.toml

~~~toml
[versions]
commonsLang3 = "3.17.0"
junit = "5.11.4"
junitPlatform = "1.11.4"
versionsPlugin = "0.65.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang3" }

junit-jupiter-api = { module = "org.junit.jupiter:junit-jupiter-api", version.ref = "junit" }
junit-jupiter-params = { module = "org.junit.jupiter:junit-jupiter-params", version.ref = "junit" }
junit-jupiter-engine = { module = "org.junit.jupiter:junit-jupiter-engine", version.ref = "junit" }
junit-platform-launcher = { module = "org.junit.platform:junit-platform-launcher", version.ref = "junitPlatform" }

[bundles]
junit-compile = ["junit-jupiter-api", "junit-jupiter-params"]

[plugins]
versions = { id = "io.github.ben-manes.versions", version.ref = "versionsPlugin" }
~~~

From this TOML, Gradle generates these accessors:

| TOML alias | Accessor in build.gradle |
| --- | --- |
| **commons-lang3** | **libs.commons.lang3** |
| **junit-jupiter-api** | **libs.junit.jupiter.api** |
| **junit-jupiter-params** | **libs.junit.jupiter.params** |
| **junit-jupiter-engine** | **libs.junit.jupiter.engine** |
| **junit-platform-launcher** | **libs.junit.platform.launcher** |
| Bundle **junit-compile** | **libs.bundles.junit.compile** |
| Plugin **versions** | **libs.plugins.versions** |
| Version **junit** | **libs.versions.junit** |

**Note:** the versions in this demo are pinned for reproducibility, not claimed to be the latest at all times. JUnit Jupiter and JUnit Platform do not have to share the same version number when their release trains are designed differently; here the values are compatible for demo purposes.

### 7.4. Root build.gradle

~~~groovy
plugins {
    alias(libs.plugins.versions) apply false
}
~~~

Root **does not apply** the dependency update checker plugin; it only declares it so other projects can use it. We will apply the plugin for real in **:app**, so the **dependencyUpdates** task is created on :app.

### 7.5. core/build.gradle

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

The core module only uses the Java standard library and needs no external dependencies. Therefore, omitting **dependencies { ... }** is completely valid.

### 7.6. core/src/main/java/demo/core/Greeting.java

~~~java
package demo.core;

public final class Greeting {
    private Greeting() {
    }

    public static String welcome(String name) {
        return "Xin chào, " + name + "!";
    }
}
~~~

This Java code builds a greeting from a formatted name. It does not need to know Gradle Version Catalog exists.

### 7.7. app/build.gradle

~~~groovy
plugins {
    id 'application'
    alias(libs.plugins.versions)
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation(project(':core'))
    implementation(libs.commons.lang3)

    testImplementation(libs.bundles.junit.compile)
    testRuntimeOnly(libs.junit.jupiter.engine)
    testRuntimeOnly(libs.junit.platform.launcher)
}

application {
    mainClass = 'demo.app.Main'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

tasks.register('exportRuntimeLibraries', Copy) {
    group = 'help'
    description = 'Sao chép runtime JARs để thử javac/java ngoài Gradle'
    from(configurations.runtimeClasspath)
    into(layout.buildDirectory.dir('manual-libs'))
}
~~~

Explanation in order:

1. **id 'application'** is a core plugin providing **run** and Java tasks.
2. **alias(libs.plugins.versions)** applies the external plugin declared in TOML; thus :app has the **dependencyUpdates** task.
3. **implementation(project(':core'))** requires internal library code.
4. **implementation(libs.commons.lang3)** pulls Apache Commons Lang via the catalog for use in app Java sources.
5. **testImplementation(libs.bundles.junit.compile)** puts the two JUnit API + Params dependencies on test compile/runtime classpaths.
6. **testRuntimeOnly** supplies JUnit Jupiter Engine and JUnit Platform Launcher for test task execution.
7. **useJUnitPlatform()** configures the Gradle Test task to run JUnit 5.
8. **exportRuntimeLibraries** is an auxiliary task solely to show how to supply JARs to manual `javac`/`java` commands; **it is not a requirement of Version Catalog**.

Do not place **repositories** inside app because settings selected the **FAIL_ON_PROJECT_REPOS** policy.

### 7.8. app/src/main/java/demo/app/Main.java

~~~java
package demo.app;

import demo.core.Greeting;
import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static String render(String raw) {
        return Greeting.welcome(StringUtils.capitalize(raw));
    }

    public static void main(String[] args) {
        System.out.println(render("gradle"));
    }
}
~~~

**StringUtils.capitalize("gradle")** returns **"Gradle"**. Then **Greeting.welcome(...)** produces **"Xin chào, Gradle!"**. Class name, package, and source path match exactly.

### 7.9. app/src/test/java/demo/app/MainTest.java

~~~java
package demo.app;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MainTest {
    @Test
    void greetsGradle() {
        assertEquals("Xin chào, Gradle!", Main.render("gradle"));
    }

    @ParameterizedTest
    @ValueSource(strings = {"gradle", "java"})
    void capitalizesName(String input) {
        String expected = "Xin chào, "
                + Character.toUpperCase(input.charAt(0))
                + input.substring(1)
                + "!";
        assertEquals(expected, Main.render(input));
    }
}
~~~

JUnit **@Test** comes from **junit-jupiter-api** and **@ParameterizedTest/@ValueSource** come from **junit-jupiter-params**. Using both confirms bundle **junit-compile** genuinely serves two separate APIs. With two parameterized values, this runs **3 test executions**: 1 regular test method + 2 invocations of the parameterized test when the Gradle test task runs with JUnit Platform.

The test intentionally computes the expected string on its own for simple inputs rather than calling `StringUtils.capitalize` to build expected, avoiding testing the implementation against itself.

### 7.10. Verification Commands on Linux/macOS

~~~bash
./gradlew --version
./gradlew projects
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration testRuntimeClasspath
./gradlew :app:test
./gradlew -q :app:run
./gradlew :app:build
./gradlew :app:tasks --all
~~~

**Exact stdout line printed by Java Main when running :app:run:**

~~~text
Xin chào, Gradle!
~~~

Gradle may print additional task logs or warnings. Do not assume the entire console output consists only of the single line above.

With this setup, **:app:test** should compile and run the checks once dependencies resolve successfully. Task **:app:tasks --all** can be used to verify **dependencyUpdates** provided by the plugin alias.

You can also try:

~~~bash
./gradlew :app:dependencyUpdates
~~~

This is a **dependency update checking command**, which may need to access metadata repositories and generate reports that vary by run time. There is no fixed stdout to match against, and running this command is not required to complete the Java application.

### 7.11. Windows PowerShell

~~~powershell
.\gradlew.bat --version
.\gradlew.bat projects
.\gradlew.bat :app:dependencies --configuration compileClasspath
.\gradlew.bat :app:dependencies --configuration testRuntimeClasspath
.\gradlew.bat :app:test
.\gradlew.bat -q :app:run
.\gradlew.bat :app:build
.\gradlew.bat :app:tasks --all
.\gradlew.bat :app:dependencyUpdates
~~~

On Windows, use **gradlew.bat** instead of the Unix script. If a Java toolchain error occurs, verify JDK 17 is installed, check the Gradle version, and verify environment provisioning configuration; a valid alias does not install a JDK for you.

### 7.12. Compiling and Running Java Standalone With javac/java

Because `Main.java` depends on **Apache Commons Lang** and **:core**, manual **javac** commands need a classpath containing the corresponding JARs. Do not run **javac Main.java** and mistake **package org.apache.commons.lang3 does not exist** for a Version Catalog bug: `javac` outside Gradle has no knowledge of the **libs** object.

We declared the **exportRuntimeLibraries** task to copy external JARs and project JARs from `runtimeClasspath`:

~~~bash
./gradlew :app:exportRuntimeLibraries
mkdir -p out

javac --release 17 -d out \
  core/src/main/java/demo/core/Greeting.java

javac --release 17 \
  -cp "out:app/build/manual-libs/*" \
  -d out app/src/main/java/demo/app/Main.java

java -cp "out:app/build/manual-libs/*" demo.app.Main
~~~

Stdout of the final Java command:

~~~text
Xin chào, Gradle!
~~~

In PowerShell:

~~~powershell
.\gradlew.bat :app:exportRuntimeLibraries
New-Item -ItemType Directory -Force out | Out-Null

javac --release 17 -d out core\src\main\java\demo\core\Greeting.java
javac --release 17 -cp "out;app\build\manual-libs\*" -d out app\src\main\java\demo\app\Main.java
java -cp "out;app\build\manual-libs\*" demo.app.Main
~~~

On Windows, the classpath separator is **;**, whereas on Linux/macOS it is **:**. The Java launcher supports wildcard **\*** in the classpath to pick up JARs in a directory. The **exportRuntimeLibraries** command pulls artifacts from the `runtimeClasspath` configuration; if a dependency lacks a JAR artifact or is altered by another plugin, adjust the classpath export accordingly.

The **javac/java** commands verify the Java sources and prepared JARs; the **Gradle :app:run and :app:test** commands simultaneously verify Version Catalog accessors, repositories, plugin aliases, project dependencies, and task configuration.

## 8. Alias Syntax in Groovy DSL and Kotlin DSL

### 8.1. Quick Equivalence Table

| Intent | Groovy DSL | Kotlin DSL |
| --- | --- | --- |
| Add library alias | **implementation(libs.commons.lang3)** | **implementation(libs.commons.lang3)** |
| Add test library | **testImplementation(libs.junit.jupiter.api)** | **testImplementation(libs.junit.jupiter.api)** |
| Add bundle | **testImplementation(libs.bundles.junit.compile)** | **testImplementation(libs.bundles.junit.compile)** |
| Apply plugin alias | **alias(libs.plugins.versions)** | **alias(libs.plugins.versions)** |
| Declare plugin without applying | **alias(libs.plugins.versions) apply false** | **alias(libs.plugins.versions) apply false** |
| Internal project | **implementation(project(':core'))** | **implementation(project(":core"))** |
| BOM from library alias | **implementation(platform(libs.some.bom))** | **implementation(platform(libs.some.bom))** |

For examples referencing **libs.some.bom**, the catalog must declare that library alias. No magic automatically creates an alias just because the **platform(...)** function is called.

### 8.2. When Using Kotlin DSL for Plugins

~~~kotlin
plugins {
    application
    alias(libs.plugins.versions)
}
~~~

Accessors like **application** for core plugins are Kotlin-specific syntax. In Groovy DSL, using **id 'application'** is clearer. Only mix syntax when you are certain whether you are editing a **.gradle** or **.gradle.kts** file.

### 8.3. Dependency Configurations Are Independent of Aliases

Plugins can create custom configurations, such as **kapt**, **ksp**, **annotationProcessor**, or **integrationTestImplementation**. You can still pass a library alias into a configuration whenever it exists:

~~~groovy
dependencies {
    annotationProcessor(libs.codegen.processor)
}
~~~

This is an **illustrative snippet that cannot run standalone**: it requires alias **codegen-processor**, a plugin providing the Java annotation processor configuration, and a matching artifact. An alias does not automatically make a library a compiler plugin or activate a configuration.

## 9. Alias Naming Rules and Type-Safe Accessors

Gradle normalizes hyphens and underscores into hierarchical accessor segments. With:

~~~toml
[libraries]
commons-lang3 = "org.apache.commons:commons-lang3:3.17.0"
junit-jupiter-api = "org.junit.jupiter:junit-jupiter-api:5.11.4"
junit-jupiter-params = "org.junit.jupiter:junit-jupiter-params:5.11.4"
~~~

You use:

~~~groovy
implementation(libs.commons.lang3)
testImplementation(libs.junit.jupiter.api)
testImplementation(libs.junit.jupiter.params)
~~~

**Do not use** **libs.commons-lang3**: in Groovy, **-** is the subtraction operator and that is not a Gradle-generated accessor. Also do not assume **libs.commons_lang3** is an accessor if the alias is normalized differently.

### 9.1. When You Want a Flat Accessor

TOML can use camelCase:

~~~toml
[libraries]
commonsLang3 = "org.apache.commons:commons-lang3:3.17.0"
~~~

Then the accessor can be:

~~~groovy
implementation(libs.commonsLang3)
~~~

**This is an alternative naming choice**; do not declare both **commons-lang3** and **commonsLang3** in one catalog expecting Gradle to merge them automatically. Pick a team convention before defining hundreds of aliases.

### 9.2. Parent and Child Alias Collisions

Suppose you declare:

~~~toml
[libraries]
junit = "junit:junit:4.13.2"
junit-jupiter-api = "org.junit.jupiter:junit-jupiter-api:5.11.4"
~~~

Gradle may need to generate both parent accessor **libs.junit** and subgroup **libs.junit.jupiter.api**, causing **libs.junit** to stop being a direct library provider in the way you expect. Avoid naming an alias so it is both a leaf and a prefix of multiple other aliases.

Choose readable, non-conflicting names: **junit4** and **junit-jupiter-api**, or **junit4-core** and **junit5-api** depending on convention. If you must use a published catalog with colliding parent/child names, look up the **asProvider()** API for subgroup accessors in the Gradle docs.

### 9.3. Reserved Names

Names like **extensions**, **class**, and **convention** cannot be used as aliases; leading segments of library aliases like **versions**, **bundles**, and **plugins** also have restrictions because Gradle uses them for system namespaces. Avoid overly short, ambiguous names, or names differing only by separators or casing.

When editing aliases, remember **IDE/code completion may update only after re-syncing Gradle**. Errors like **Could not get unknown property 'x'** or missing accessors are usually caused by a mismatched TOML alias, TOML syntax error, or the catalog not being imported in that build scope.

## 10. Providers and When Gradle Resolves Aliases

Version Catalog type-safe accessors return **providers**:

| Accessor | General Data Type |
| --- | --- |
| **libs.commons.lang3** | **Provider<MinimalExternalModuleDependency>** |
| **libs.bundles.junit.compile** | **Provider<ExternalModuleDependencyBundle>** |
| **libs.plugins.versions** | **Provider<PluginDependency>** |
| **libs.versions.junit** | Appropriate version accessor/provider |

This explains why **implementation(libs.commons.lang3)** can pass the provider straight to Gradle instead of extracting a version string and assembling **group:name:version** manually.

In special cases, another API might need the value from the provider via **get()**. However, in normal dependency declarations, **there is no need** to write **implementation(libs.commons.lang3.get())**. Passing the provider keeps Gradle's configuration flow clean and avoids requesting values prematurely.

**Plugin requests** have their own lifecycle: **plugins { alias(...) }** is processed early to apply plugins, unlike dependency configurations which can be resolved when a task needs a classpath. Do not assume all aliases are deferred until the execution phase.

### 10.1. A Catalog Is Not an Automatic Dependency List

Having 100 entries in **[libraries]** does not mean the project uses 100 artifacts. Only entries placed in requested dependency declarations/configurations become project dependencies.

Similarly, having 10 entries in **[plugins]** does not mean Gradle applies all 10 plugins. A plugin is only applied when **plugins { alias(...) }**, **id(...)**, or another valid plugin application mechanism is present.

## 11. Combining Aliases With Platforms/BOMs

Because catalogs sit within the **Catalogs and platforms** topic, remember the distinction: **an alias specifies coordinates**, while **a platform/BOM places constraints to align versions**.

In TOML you can declare a BOM:

~~~toml
[versions]
junit = "5.11.4"

[libraries]
junit-bom = { module = "org.junit:junit-bom", version.ref = "junit" }
junit-jupiter-api = { module = "org.junit.jupiter:junit-jupiter-api" }
~~~

This is **an alternative BOM approach**; do not mechanically paste it into the lab that pins versions directly. In dependencies:

~~~groovy
dependencies {
    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter.api)
}
~~~

**platform(...)** is what passes the platform request into the dependency graph; **libs.junit.bom** is merely an alias for the BOM coordinate. The JUnit Jupiter API library in this TOML example omits its version, so the BOM supplies the constraint selecting the matching version. Removing `platform` without another constraint/version can cause resolution to fail due to a missing required version.

Similarly, **enforcedPlatform(...)** is a stronger mechanism that forces constraints per Gradle rules; do not enable it just to “use a catalog”. In published libraries, imposing enforced versions on consumers requires careful thought.

**A version alias in [versions] is not a BOM.** A BOM can align multiple modules in the dependency graph; a version alias only helps reuse a version declaration inside the catalog.

## 12. Rich Versions, Conflicts, and What Can Still Change

### 12.1. Rich Versions for Libraries

A library version can be declared with constraints:

~~~toml
[libraries]
some-tool = { module = "com.example:tool", version = { strictly = "[1.0,2.0[", prefer = "1.5" } }
~~~

This is **illustrative syntax** with dummy coordinates that should not be executed directly. **strictly** bounds permitted versions, **prefer** expresses a preferred selection, and other properties like **require/reject** follow Gradle `VersionConstraint` semantics.

### 12.2. Plugin Versions Differ From Library Rich Versions

In **[plugins]**, only the **required version** is used to resolve a plugin. Do not use a rich version with **prefer/strictly/reject** for a plugin alias and expect Gradle to apply all the same rules as libraries; doing so for plugins is deprecated in current Gradle documentation.

### 12.3. Release Control

If your organization needs stable dependency outcomes:

- Use **version catalogs** to standardize requested coordinates/versions.
- Use **platforms/BOMs**, constraints, or locking to control the resolved dependency graph.
- Use **dependency verification** to check artifact integrity.
- Use **repository policies/content filters** to control download sources.
- Use the **Gradle Wrapper** to pin the Gradle runtime.
- Review version updates before editing TOML; do not trust every “latest” suggestion to be compatible and safe.

Each mechanism addresses a different layer. A version catalog is **a convention and source of truth for declarations**, not a replacement for all of dependency management.

## 13. buildSrc, Included Builds, and Multiple Catalogs

### 13.1. libs Is Not Automatically Available in Other Builds

A Gradle multi-project build shares the default catalog across projects of **that same build**. However, **buildSrc** and an included build such as **build-logic** have independent settings/build logic. Do not assume the main build's catalog appears everywhere automatically.

If **buildSrc** needs the root catalog, you can import it in **buildSrc/settings.gradle**:

~~~groovy
dependencyResolutionManagement {
    versionCatalogs {
        libs {
            from(files('../gradle/libs.versions.toml'))
        }
    }
}
~~~

This is an **optional snippet** used only when `buildSrc` exists and needs the catalog; it is not part of the demo project in section 7. If **buildSrc** needs plugin aliases, you must still check the plugin classpath and usage mechanisms in build logic; do not assume every precompiled script plugin context accepts **alias(libs.plugins...)** inside its `plugins` block.

For an included build **build-logic**, a similar configuration goes in **build-logic/settings.gradle(.kts)** to import a shared TOML. The relative path must be resolved from the location of the included build's settings.

### 13.2. Precompiled Script Plugins Require Special Attention

A precompiled convention plugin typically applies plugins by ID inside **plugins { ... }**, and the build containing the convention plugin must declare dependencies for any external plugins it uses. Do not copy **alias(libs.plugins.versions)** from a project build script straight into every **precompiled script plugin** without checking Gradle's limitations.

You can use a catalog to obtain **plugin coordinates** when configuring `build-logic` dependencies via the appropriate API; that is a different workflow from applying an alias directly in `app/build.gradle`.

### 13.3. Multiple Catalogs

If you need multiple catalogs to separate ownership, in settings:

~~~groovy
dependencyResolutionManagement {
    versionCatalogs {
        toolsLibs {
            from(files('gradle/tools.versions.toml'))
        }
    }
}
~~~

Build scripts can then use **toolsLibs.some.alias** per the entries in **tools.versions.toml**. Do not mistake **toolsLibs** for a library alias; it is the **name of the entire catalog**.

Gradle allows multiple catalogs, though each creates its own extension/accessors and maintains separate boundaries. **One TOML file cannot reference a version.ref in another catalog file.** Splitting catalogs only helps when there is a real reason, such as independent dependency scopes or an organization-level catalog.

### 13.4. Do Not Merge Multiple TOMLs by Calling from() Repeatedly

Within a single catalog builder, **from()** may only be called once. Attempting to import multiple TOMLs into one catalog via two **from()** calls causes Gradle to report an error. When separating catalogs, create multiple distinct catalogs, or manage version overrides through supported APIs.

## 14. Common Errors When Using Aliases

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| **Could not get unknown property 'libs'** | TOML file misplaced, different build scope, catalog not imported | Check **gradle/libs.versions.toml** and settings of the active build |
| **Unresolved reference: libs** in IDE | Gradle sync hasn't run or different build logic | Reimport Gradle project; check script scope |
| **No such property: commons** | Alias normalization differs from called name | Compare TOML **commons-lang3** with accessor **libs.commons.lang3** |
| **No such property: plugins...** | Plugin alias missing from **[plugins]** or wrong name | Check the `[plugins]` table and generated accessors |
| **Invalid catalog definition** | TOML duplicate key, missing `version.ref`, syntax error | Inspect the TOML file and error location |
| **Alias conflict / accessor cannot be generated** | Colliding parent/child aliases or reserved names | Rename aliases clearly, e.g. `junit4` and `junit-jupiter-api` |
| **Plugin not found** | Wrong plugin ID/version or missing Plugin Portal/repo | Check **pluginManagement.repositories**, plugin portal, and markers |
| **Dependency not found** | Wrong GAV/version, repository, or filter | Check **dependencyResolutionManagement.repositories** and Maven metadata |
| **Alias in settings plugins block fails** | Catalog plugin aliases unsupported in settings plugins | Use appropriate `pluginManagement.plugins` API |
| **implementation 'libs.foo' fails** | Accessor wrapped in quotes | Use **implementation(libs.foo)** |
| **alias(libs.foo) reports wrong type** | Passed a library alias instead of a plugin alias | Switch to **libs.plugins.foo** |
| **implementation(libs.plugins.foo) fails** | Used `PluginDependency` as `ExternalModuleDependency` | Apply plugin with **alias(...)** |
| **Plugin does not create expected task** | Used **apply false** or plugin is on a different project | Check **plugins { ... }** on the exact project and task path |
| **api / implementation does not exist** | Plugin creating that configuration is not applied | Add appropriate **java-library/java/application** |
| **Bundle pulls unwanted libraries** | Overly broad bundle in one scope | Split bundle or use library aliases directly |
| **Selected version differs from TOML** | Conflict/platform/constraints/locking | Run **dependencyInsight** and inspect the graph |
| **buildSrc cannot see libs** | Catalog not auto-imported into buildSrc | Add import in **buildSrc/settings.gradle** |
| **No matching variant** | Incompatible producer attributes/capabilities | Inspect variant resolution; do not blame the alias |
| **Credentials/HTTP 401/403** | Maven/plugin repo requires auth or lacks permission | Configure secure credentials for the proper repository |
| **Offline fails to fetch artifact** | Alias valid but JAR/plugin missing from cache | Use approved network/mirror to download first |

### 14.1. Two-Branch Diagnostic Workflow

~~~text
An alias causes an error?
      |
      v
1. Identify whether alias belongs to [libraries], [bundles], [versions], [plugins]
      |
      +-- Library/bundle/version ---------------------------+
      |                                                      |
      |    Check libs.* accessor and dependency scope        |
      |    Check dependencyResolutionManagement repos        |
      |    Run dependencies / dependencyInsight              |
      |                                                      |
      +-- Plugin --------------------------------------------+
           Check libs.plugins.* in plugins block
           Check apply false / right project
           Check pluginManagement repositories/marker
           Run tasks --all to verify plugin is active
      |
      v
2. Is TOML valid and imported in the right build scope?
      |
      v
3. Does the version, plugin ID, or GAV actually exist?
      |
      v
4. Are there proxy/TLS/credential/network/Gradle compatibility issues?
      |
      v
5. Run the proper task, inspect selected dependencies and output
~~~

Sample commands:

~~~bash
./gradlew --version
./gradlew projects
./gradlew :app:tasks --all
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency commons-lang3
./gradlew :app:build --stacktrace
./gradlew :app:build --warning-mode all
~~~

Do not use **--refresh-dependencies** or delete **~/.gradle** as a first resort when the only problem is a wrong alias in TOML: caching cannot fix a bad accessor name or wrong plugin ID.

## 15. Using Aliases in Multi-Module Projects: Recommended Conventions

A few principles help prevent hard-to-maintain catalogs:

1. **Name aliases by artifact/function**, such as **junit-jupiter-api**, **commons-lang3**. Never use **lib1** or names that vary per module.
2. **Use version.ref** when multiple artifacts must share a version, such as JUnit modules.
3. **Separate plugin aliases** and library aliases into their proper TOML tables; never mix plugin IDs with Maven GAVs.
4. **Only create bundles** for groups of dependencies commonly used together in the **same scope**.
5. **Do not create catch-all test dependency bundles** if modules have varying needs.
6. **Pick one hyphen/camelCase convention**, avoiding parent/child aliases and reserved names.
7. **Place repositories in settings** per policy; do not assume a catalog is a repository.
8. **Pin the Gradle Wrapper** and compatible plugin versions; plugin resolution differs from library resolution.
9. **Evaluate version upgrades via dependencyInsight/tests**, rather than just editing a TOML line and seeing a green build.
10. **Keep buildSrc/convention plugins explicitly independent**, importing catalogs when needed instead of expecting inheritance.
11. **Do not put credentials in TOML**, because a catalog is not a secret store.
12. **Audit test/runtime scopes** of aliases to keep production artifacts lean.

## 16. Practice Exercises

### Exercise 1 — Convert Coordinates to Aliases

Given:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    testImplementation 'org.junit.jupiter:junit-jupiter-api:5.11.4'
}
~~~

Write **gradle/libs.versions.toml** with **[versions]** and **[libraries]**, then update the code to **implementation(libs.commons.lang3)** and **testImplementation(libs.junit.jupiter.api)**. Run **:app:dependencies** to verify.

### Exercise 2 — Using a Plugin Alias

Define plugin **io.github.ben-manes.versions** in **[plugins]**, then apply **alias(libs.plugins.versions)** in **:app**. Compare with using **alias(...) apply false** in root. Which project exposes the **dependencyUpdates** task? Why?

### Exercise 3 — Proper Scope Bundles

Use **junit-jupiter-api** and **junit-jupiter-params** to create **junit-compile**. Add the bundle to **testImplementation**, while keeping JUnit Engine and Platform Launcher in **testRuntimeOnly**. Why is this better than placing everything in a single bundle with the same `testImplementation` scope?

### Exercise 4 — Alias Normalization

Change **commons-lang3** to **commonsLang3** in TOML. Update the build script from **libs.commons.lang3** to **libs.commonsLang3**, run Gradle sync and build. Why does the old reference stop working after renaming?

### Exercise 5 — Mixing Up Plugins and Libraries

Intentionally write **implementation(libs.plugins.versions)** or **alias(libs.commons.lang3)** and observe the type/API error. Revert after confirming that plugin aliases and library aliases are different provider types.

### Exercise 6 — Missing Repository

Keep a valid catalog, but remove **mavenCentral()** from **dependencyResolutionManagement.repositories**. In an environment without cached artifacts, Gradle fails to resolve Commons/JUnit. Why does adding coordinates to TOML not automatically supply a repository?

### Exercise 7 — Version Conflict Resolution

Suppose a transitive dependency requests a different Commons Lang version. Run **dependencyInsight** to confirm the final selected version and explain why **[versions]** is only a starting point and does not enforce the result by itself.

### Exercise 8 — buildSrc

Add a hypothetical **buildSrc** project that needs **libs**. Put the proper catalog import in **buildSrc/settings.gradle**; explain why the main build sees `libs` while `buildSrc` may not.

## 17. Knowledge Check Questions

1. What are the four main tables in a Version Catalog TOML?
2. Where does the name **libs** come from?
3. When do you use **implementation(libs.foo)**, and when do you use **alias(libs.plugins.bar)**?
4. How does **libs.commons.lang3** differ from the string **'libs.commons.lang3'**?
5. Why is **libs.bundles.junit.compile** not a new artifact?
6. How does **version.ref** help when there are multiple JUnit modules?
7. Can a plugin alias be used in **settings.gradle pluginManagement** with the exact same syntax as a project `build.gradle`?
8. What does **apply false** mean? Does it create the plugin's task on root?
9. Does a library alias automatically select **api**, **implementation**, or **testImplementation**?
10. Why can the default catalog exist in the main build yet be missing in `buildSrc`?
11. If Gradle picks a version different from TOML, which command should you run to see the reason?
12. When using **platform(libs.junit.bom)**, which part creates the BOM constraint?
13. Why must **pluginManagement.repositories** and **dependencyResolutionManagement.repositories** be distinguished?
14. Why can the type-safe accessor change from **libs.commons.lang3** to **libs.commonsLang3** when renaming a TOML alias?
15. Should a catalog be used to store Maven repository usernames/passwords?

**Summary Answers:** (1) versions, libraries, bundles, plugins; (2) default catalog from `gradle/libs.versions.toml`; (3) library provider in dependencies, plugin provider in plugins; (4) accessor vs literal string; (5) a bundle is a list of library aliases; (6) shares a version; (7) no; (8) declares without applying in that project; (9) no, the configuration determines scope; (10) different build scope; (11) `dependencyInsight`; (12) the `platform` call combined with BOM metadata; (13) two separate resolution mechanisms; (14) alias normalization into accessors; (15) no.

## 18. Checklist and Official Documentation

Before finalizing a change using Version Catalog:

- [ ] File path is **gradle/libs.versions.toml** of the proper build.
- [ ] TOML has no duplicate keys, missing `version.ref`, or reserved/colliding aliases.
- [ ] Library aliases are referenced with **libs...**, not wrapped in strings.
- [ ] Plugin aliases are invoked with **alias(libs.plugins...)** in a project plugins block.
- [ ] Plugins are applied to the right projects; **apply false** is not mistaken for applied.
- [ ] External plugins have valid IDs/versions and proper plugin repositories.
- [ ] External libraries have valid GAVs/versions and proper library repositories.
- [ ] Each alias is placed in the proper dependency configuration (main/test/runtime/processor).
- [ ] Bundles are used for dependency groups that genuinely share the same scope.
- [ ] When using a platform/BOM, **platform(...)** is called explicitly; catalogs are not treated as platforms.
- [ ] When `buildSrc`/included builds exist, the catalog is imported in those build scopes when needed.
- [ ] Appropriate **projects**, **dependencies**, **dependencyInsight**, and **test/build** runs have been executed.
- [ ] No credentials are left in TOML, and dependency verification/locking has been considered per policy.

### Reference Documentation

- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html)
- [Gradle — Dependencies and Dependency Management Basics](https://docs.gradle.org/current/userguide/dependency_management_basics.html)
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html)
- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies.html)
- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html)
- [Gradle — Platforms and BOMs](https://docs.gradle.org/current/userguide/platforms.html)
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Gradle Plugin Portal — io.github.ben-manes.versions](https://plugins.gradle.org/plugin/io.github.ben-manes.versions)
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html)

**Conclusion:** Version Catalog makes dependency and plugin declarations **concise, centralized, and easy to inspect**. Use **libs.library** and **libs.bundles...** inside **dependencies**, use **alias(libs.plugins...)** inside **plugins**, use **version.ref** for related versions, and keep repositories in their proper scopes. Aliases do not automatically choose dependency scopes, plugin application, final versions, or download sources. Understanding these boundaries helps you use catalogs effectively in multi-module Java 17 builds without accidentally breaking your dependency graph.