# Core Plugins, External Plugins, and Custom Plugins

**Topic:** Build Tool Gradle  
**Knowledge Group:** Plugin Usage

## Learning Objectives

After this lesson, you will be able to:

1. Explain that **a plugin is a component that extends the build model**: adding tasks, dependency configurations, DSL extensions, conventions, and other integrations.
2. Distinguish three plugin sources: **core plugins** bundled with the Gradle distribution, **external plugins** from the Gradle Plugin Portal/Maven/Ivy repositories, and **custom plugins** in buildSrc, an included build, or a private repository.
3. Apply plugins properly with **plugins { id ... }**, knowing when **version** is required, when to use **pluginManagement**, and why **repositories { mavenCentral() }** for Java libraries differs from **pluginManagement.repositories** for plugins.
4. Understand the difference between a **script plugin**, a **precompiled script/convention plugin**, and a **binary plugin** implementing the Plugin<Project> interface, as well as Plugin<Settings> and Plugin<Gradle> scopes.
5. Create a working **Java 17 + Gradle Groovy DSL** project: using the core application plugin, the external Spotless plugin, and a custom binary plugin written in Java inside an **included build build-logic**.
6. Create a **configuration extension**, use a **managed Property<String>**, register a task with **tasks.register**, wire values via Provider, and observe predictable stdout when running.
7. Know when to use **buildSrc**, when to use **build-logic**, and when to publish a plugin as a standalone artifact; and how to test, version, and configure plugins in CI.
8. Diagnose common errors such as **Plugin [id: ...] was not found**, missing tasks after applying a plugin, missing version/plugin marker, duplicate plugin IDs, or missing plugin dependencies in convention plugins.

**Key Takeaway:** A plugin is referenced by its **ID**, but its sources vary greatly. Core plugins come with Gradle; external plugins must be **resolved** from valid plugin sources; custom plugins must be **compiled or placed on the plugin classpath** before being applied. A plugin is code that runs during build configuration, so version compatibility and execution permissions must be managed carefully rather than treating it like a Java application JAR.

## 1. What Is a Plugin and How Does It Change a Build?

Gradle keeps most of its project build behavior in reusable plugins. For instance, a very short build.gradle:

~~~groovy
plugins {
    id 'java'
}
~~~

already provides a Java build model with familiar tasks and dependency configurations, instead of having you invoke javac, jar, and write task dependencies manually.

A plugin can:

- **Add tasks:** compileJava, test, jar, run, spotlessCheck, or custom-named internal tasks.
- **Add configurations:** implementation, compileOnly, runtimeOnly, or custom configurations.
- **Add DSL extensions:** java { }, application { }, publishing { }, greeting { }.
- **Set conventions:** default Java toolchain, directory structure, quality checks, or compiler settings.
- **React to other plugins:** for example, a code-checking plugin only registers Java checks when the Java plugin has been applied.
- **Register artifact variants and integrate dependency resolution** when a plugin is designed for that role.

Plugins are normally **applied during the configuration phase**. When applied, they create/configure the build model; task actions actually run in the execution phase. You **should not** run an external tool, download arbitrary data, or read all output files directly inside Plugin.apply if you can register a task and let Gradle run it in the right phase.

### 1.1. Three Plugin Sources

| Criterion | Core Plugin | External Plugin | Custom Plugin |
|---|---|---|---|
| Source | Bundled with Gradle distribution | Gradle Plugin Portal or plugin repository | Team's own code: buildSrc, included build, published JAR |
| Example ID | java, java-library, application, maven-publish | com.diffplug.spotless | edu.example.greeting |
| Must add version in plugins block? | **No** | Usually **yes**, unless version is managed elsewhere | **No** if provided by included build/buildSrc; yes if published and resolved like an external plugin |
| Where does plugin code live? | Inside the running Gradle distribution | JAR and dependencies resolved via plugin repositories | Java/Groovy/Kotlin or script compiled into a plugin |
| Need network on first build run? | Not to download the core plugin itself | Usually yes if not yet cached | Local build needs no external repository for the plugin itself; plugin code may still have external dependencies |
| Who is responsible for upgrades? | Upgrading Gradle Wrapper/distribution | Choosing compatible plugin versions | Team owning the code and release policy |
| Best suited for | Standard Java, application, publishing needs | Formatting, coverage, frameworks, static analysis | Internal standards, domain-specific tasks, reusable build logic |

**External plugins do not automatically mean unsafe plugins**, and custom plugins are not automatically trustworthy. Both are code that can read files, make network calls, or perform actions under the permissions of the Gradle process. You need to verify the source, version, license, maintenance, compatibility, and upgrade process.

## 2. Core Plugins: Built Into the Gradle Distribution

Some commonly used core plugins:

| Plugin ID | Purpose |
|---|---|
| **java** | Compiles Java, runs tests, builds JARs, sets up Java source sets and dependency configurations |
| **java-library** | Extends the Java Plugin for libraries, providing api/implementation separation |
| **application** | Extends the Java model with an application entry point, run task, and distribution |
| **groovy** | Supports Groovy sources, built on top of the Java model |
| **maven-publish** | Defines publications, publishes artifacts and metadata to Maven repositories |
| **signing** | Signs artifacts when publication workflows require it |
| **checkstyle** | Integrates the Checkstyle tool into the Java verification lifecycle |
| **jacoco** | Integrates Java code coverage via JaCoCo |
| **java-gradle-plugin** | Tools for binary Gradle plugin authors: descriptors, validation, TestKit, metadata |
| **groovy-gradle-plugin** | Tools for compiling precompiled Groovy DSL script plugins |

Core plugins are applied by short ID, for example:

~~~groovy
plugins {
    id 'application'
}

application {
    mainClass = 'demo.Main'
}
~~~

**Do not write**:

~~~groovy
// Wrong idea: core plugins are versioned with the Gradle distribution,
// not chosen with an independent version like external plugins.
plugins {
    id 'java' version '17.0'
}
~~~

The number 17 in a Java context is the **Java toolchain/target**, not the Gradle Java Plugin version. Use:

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

Distinguish between:
- **Gradle version:** chosen via the Gradle Wrapper (e.g., Gradle 9.x).
- **Java runtime running Gradle:** the JDK used by the Gradle daemon, which must satisfy the Gradle compatibility matrix.
- **Java toolchain for compile/test:** configured via JavaLanguageVersion.of(17).
- **External plugin version:** the version of the plugin JAR requested via the plugins block.

These four versions **are not the same thing**.

### 2.1. A Core Plugin Can Apply Other Plugins

For example:
- application provides Java and application capabilities.
- java-library adds the Java library model on top of Java.
- java-gradle-plugin helps build plugins and automatically applies the necessary Java models.

You do not need to call id 'java' again just because application already provides the Java model. If a plugin is applied via two paths, Gradle does not create two independent instances of the same ID on the same project; however, overlapping configuration multiple times can still cause confusion.

### 2.2. Core Plugins Do Not Require "org.gradle.*" IDs

Common core plugins use short IDs such as java, application, base, jacoco. Some Gradle plugins have namespaced names, but never use the org.gradle prefix for **custom plugin IDs**: that namespace belongs to Gradle and has reserved rules. Organization plugin IDs should follow reverse-domain style like com.company.java-conventions or edu.example.greeting.

## 3. External Plugins: Published Plugins Requiring Resolution

### 3.1. plugins Block with a Specific Version

A typical external plugin is Spotless for code checking/formatting. Groovy DSL syntax:

~~~groovy
plugins {
    id 'com.diffplug.spotless' version '8.11.0'
}
~~~

Version 8.11.0 is a Spotless release published on the Gradle Plugin Portal in November 2026. You should not write version 'latest' and expect every build to remain reproducible. For real projects, pin a version tested with your team's Gradle Wrapper/JDK.

After the plugin is applied:

~~~groovy
spotless {
    java {
        target 'src/main/java/**/*.java'
        trimTrailingWhitespace()
        endWithNewline()
    }
}
~~~

You can see tasks such as spotlessCheck and spotlessApply. This example only uses two common formatter steps and does not need to download third-party Java formatters. In a real project, Google Java Format/Eclipse/Prettier can be added depending on the plugin version's capabilities and separate formatter tool configuration.

**Unlike an application dependency:** Spotless plugin code is downloaded and executed **inside the Gradle build process**. It does not mean the application runtime has a com.diffplug.spotless library on runtimeClasspath; application dependencies must be declared separately in dependencies { implementation ... } when application code needs them.

### 3.2. Plugin Repositories Differ from Dependency Repositories

Two blocks look similar but do different jobs:

**settings.gradle:**

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}
~~~

Used by Gradle to find **plugin implementations and marker artifacts** when processing plugins { id ... version ... }. The Gradle Plugin Portal is the default source for the plugins DSL if no custom sources are configured; when you define pluginManagement.repositories yourself, explicitly add gradlePluginPortal() if you want to use it.

**build.gradle:**

~~~groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

Used to find **application library modules**. Putting mavenCentral() in project repositories **does not automatically make** an external plugin ID resolve if the required plugin repository/marker is not configured.

If a plugin is published to an internal Maven repository, you can configure:

~~~groovy
// settings.gradle (sample; repository URL must point to an actual host).
pluginManagement {
    repositories {
        maven {
            url = uri('https://repo.example.org/gradle-plugins')
        }
        gradlePluginPortal()
    }
}
~~~

This is an **illustrative sample**; the example.org domain does not represent a real repository hosting plugins. For private repositories, manage credentials/tokens securely; do not commit passwords in scripts.

### 3.3. What Is a Plugin Marker Artifact?

The plugins DSL accepts a **plugin ID + version**, while Maven/Ivy repositories store **module coordinates**. Gradle typically looks for a **plugin marker artifact** linking the ID to the plugin JAR:

~~~text
Plugin request:
  id      = com.diffplug.spotless
  version = 8.11.0

Plugin marker coordinates by convention:
  com.diffplug.spotless:com.diffplug.spotless.gradle.plugin:8.11.0

Marker metadata --> module containing plugin implementation
                --> plugin JAR and its dependencies
~~~

Not every JAR containing a Plugin<Project> automatically has a marker for Gradle to find via the plugins DSL. When you publish a plugin using **java-gradle-plugin + maven-publish**, Gradle can generate plugin descriptors and plugin marker publications. If an organization publishes a JAR manually and forgets the marker, plugins { id ... version ... } may report plugin not found even though the JAR exists in a Maven repository.

**Do not confuse the marker module with an application library:** The plugin marker and implementation reside on the **plugin classpath**; they are not automatically on implementation/runtimeOnly of Java application code.

### 3.4. Managing Versions in Settings

You can set a default plugin version in pluginManagement:

~~~groovy
// settings.gradle
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
    plugins {
        id 'com.diffplug.spotless' version '8.11.0'
    }
}
~~~

Then a project can use:

~~~groovy
// app/build.gradle
plugins {
    id 'com.diffplug.spotless'
}
~~~

The plugin is still resolved from the repository, but the version is managed centrally. Similarly, a version catalog allows using alias(libs.plugins.spotless) when there is a [plugins] entry in libs.versions.toml.

### 3.5. apply false in Multi-Project Builds

If there are multiple subprojects, root build.gradle can declare an external plugin once without **applying it to root**:

~~~groovy
// root build.gradle
plugins {
    id 'com.diffplug.spotless' version '8.11.0' apply false
}
~~~

A subproject can request:

~~~groovy
// app/build.gradle
plugins {
    id 'com.diffplug.spotless'
}
~~~

Meaning:
- **apply false** places the plugin request/version into the appropriate classpath/scope, **without applying the plugin to the root project**.
- Any project that wants to use it must still apply it explicitly.
- Do not assume that because root declared the plugin, every subproject automatically has spotless tasks.
- A core plugin does not need an independent version chosen; do not use apply false on a core plugin just to "reserve" a JAR that is already bundled.

When an organization already uses pluginManagement or convention plugins to manage versions/application, there is no strict need to add apply false at root as well. Choose one consistent strategy.

## 4. What Forms Can Custom Plugins Take?

**"Custom" refers to code ownership**, whereas **"script / precompiled / binary" refers to the deployment form**. Do not treat these two classifications as mutually exclusive groups.

| Form | Where does the code live? | How is it applied? | When to use? |
|---|---|---|---|
| **Script plugin** | A separate .gradle file | apply from: 'gradle/common.gradle' | Very small, short-term scripts or maintaining legacy systems |
| **Precompiled script plugin** | buildSrc/src/main/groovy/*.gradle or included build | plugins { id 'java-conventions' } | Shared conventions with little complex Java/Groovy code |
| **Binary plugin** | Class implementing Plugin<Project> compiled into a JAR | plugins { id 'edu.example.greeting' } | Complex tasks/extensions needing testing and reuse across builds |
| **Published binary plugin** | JAR and marker on Maven/Ivy/Plugin Portal | plugins { id 'com.company.plugin' version 'x.y.z' } | Used internally across many repositories or shared externally |

### 4.1. Traditional Script Plugins

Example of a file:

~~~groovy
// gradle/java-conventions.gradle
apply plugin: 'java'

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

Applied in a project build.gradle:

~~~groovy
apply from: "$rootDir/gradle/java-conventions.gradle"
~~~

This is the **legacy script plugin** mechanism. Pros: easy to write. Cons: hard to test/reuse/control dependencies, little type safety, and can be difficult to optimize configuration.

**Important:** A script applied via apply from is not a regular project build.gradle. You cannot put a plugins { ... } block inside a legacy script plugin and expect the plugins DSL mechanism to work like a main build.gradle file. Use apply plugin: ... inside the script or switch to a precompiled convention plugin.

### 4.2. Precompiled Script Plugins (Convention Plugins)

Gradle can compile a .gradle script into a plugin with its own ID. For example, in buildSrc:

~~~text
buildSrc/
├── build.gradle
└── src/main/groovy/java-conventions.gradle
~~~

**buildSrc/build.gradle:**

~~~groovy
plugins {
    id 'groovy-gradle-plugin'
}
~~~

**buildSrc/src/main/groovy/java-conventions.gradle:**

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

**Subproject's build.gradle:**

~~~groovy
plugins {
    id 'java-conventions'
}
~~~

The **java-conventions** ID comes from the filename java-conventions.gradle. This is an **alternative example** to building a binary plugin in the main lab; do not place both in the same project and guess the apply order.

Advantages:
- Concise for conventions applying other plugins, configuring toolchains, and setting compiler options.
- Build logic can be tested.
- Uses the same plugins { id '...' } syntax familiar to subprojects.
- Explicitly states "this project opts into Java conventions" instead of root silently configuring via subprojects { ... }.

**buildSrc** is compiled by Gradle before the main build and placed on the classpath of project build scripts. It is convenient for small projects, but changing buildSrc can cause many projects to reconfigure. An included build **build-logic** provides cleaner separation and generally scales better in multi-project builds.

### 4.3. Binary Plugins and Plugin<Project>

A Java plugin is typically a class:

~~~java
import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class ExamplePlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        project.getPluginManager().apply("java");
    }
}
~~~

This is an **illustrative class**, not a standalone runnable project. Gradle calls apply(...) when the plugin is applied. Inside it, you can:
- Apply dependent core/community plugins.
- Create extensions and managed configuration properties.
- Register tasks using project.getTasks().register(...).
- Set conventions instead of hardcoding inside task actions.
- Register dependencies, configurations, artifacts, or plugin callbacks.

For plugins targeting **Settings** or the entire Gradle build, the corresponding interfaces are Plugin<Settings> and Plugin<Gradle>. Do not assume every plugin applies to Project; a plugin ID must be applied at the exact scope supported by its implementation.

## 5. Complete Lab: Core + External + Custom Binary Plugin

The lab below uses **Gradle Groovy DSL**, **Java 17**, an **included build build-logic** providing a Java binary plugin, an **application subproject**, and an external **Spotless** plugin.

Three plugin sources actually appear:

- **Core:** id 'application' in app/build.gradle; build-logic also uses core id 'java-gradle-plugin'.
- **External:** id 'com.diffplug.spotless' version '8.11.0', fetched from the Gradle Plugin Portal when not yet cached.
- **Custom:** id 'edu.example.greeting', provided by the Java class GreetingPlugin in **build-logic**.

Custom plugin code **is not a Java application**. It is compiled to run inside the Gradle build process, creating tasks/extensions for the app project. Main.java is a separate application used to verify Java 17.

### 5.1. Environment and Structure

Requirements:
- JDK 17 or newer **to run a compatible Gradle version**; a Java 17 toolchain must be available or provisioned.
- Gradle Wrapper generated with a Gradle version compatible with the chosen external plugin.
- Network/Plugin Portal availability on the first run to resolve **Spotless**.
- Maven Central is not needed for the lab's application sources, because the app code has no external library dependencies.

Structure:

~~~text
plugin-types-lab/
├── settings.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── build-logic/
│   ├── settings.gradle
│   ├── build.gradle
│   └── src/main/java/edu/example/
│       ├── GreetingExtension.java
│       ├── GreetingTask.java
│       └── GreetingPlugin.java
└── app/
    ├── build.gradle
    └── src/main/java/demo/app/Main.java
~~~

Initially, you need to create two settings.gradle files, two build.gradle files, and four Java files. If no Wrapper exists yet, use an installed Gradle to run **gradle wrapper** from root, then commit the generated Wrapper files. Do not manually copy an unknown gradle-wrapper.jar.

### 5.2. Root settings.gradle: Configuring Plugin Resolution

~~~groovy
pluginManagement {
    // Custom plugins are built from this included build.
    includeBuild('build-logic')

    repositories {
        // External plugins like Spotless are resolved here.
        gradlePluginPortal()
    }
}

rootProject.name = 'plugin-types-lab'
include('app')
~~~

**Explanation:**
- pluginManagement is **early** configuration, placed before other sections of settings.gradle.
- includeBuild('build-logic') tells Gradle that an **included plugin build** can provide custom IDs.
- gradlePluginPortal() resolves the external Spotless plugin.
- include('app') registers the application subproject.
- build-logic is **not** a project path :build-logic in the main build; it is a **separate included build**.
- A root build.gradle is not strictly required in this example; root settings.gradle and app/build.gradle are enough to configure the main build.

### 5.3. build-logic/settings.gradle

~~~groovy
rootProject.name = 'build-logic'
~~~

This is the **settings file of the included build**, not the same file as the main build's settings.gradle. An included build has its own classpath/dependency resolution. When a custom plugin needs external libraries, add repositories/dependencies in **build-logic** at the right place, without confusing them with app dependencies.

### 5.4. build-logic/build.gradle: Registering the Plugin ID

~~~groovy
plugins {
    id 'java-gradle-plugin'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

gradlePlugin {
    plugins {
        register('greeting') {
            id = 'edu.example.greeting'
            implementationClass = 'edu.example.GreetingPlugin'
        }
    }
}
~~~

**Mechanism:**
- java-gradle-plugin is a **core plugin** that supports building plugins.
- It provides the Gradle API compile dependency and tasks for generating **plugin descriptors**, validation, and TestKit integration.
- gradlePlugin.plugins.register(...) creates a plugin definition with an **ID** and an **implementation class**.
- Gradle generates metadata in META-INF/gradle-plugins when packaging the plugin.
- With an included build used directly inside the main build, **there is no need to publish the plugin to the Plugin Portal**, and app **does not declare a version** for edu.example.greeting.
- If you switch to publishing the binary plugin as an independent release, you need to add publishing steps and a version (see Section 9).

### 5.5. GreetingExtension.java: Configuration Extension with Managed Property

**build-logic/src/main/java/edu/example/GreetingExtension.java**

~~~java
package edu.example;

import org.gradle.api.provider.Property;

public abstract class GreetingExtension {
    public abstract Property<String> getRecipient();
}
~~~

This is a **managed abstract property**. Gradle provides the implementation for the property, so you do not have to manually instantiate Property<String>. When the plugin creates an extension named greeting, the build script gets the DSL:

~~~groovy
greeting {
    recipient.set('Java 17')
}
~~~

The plugin sets a default recipient via convention; users can override it with set. The extension represents **project-level configuration**, which tasks consume via Property/Provider.

### 5.6. GreetingTask.java: A Task with Inputs Fitting the Gradle Model

**build-logic/src/main/java/edu/example/GreetingTask.java**

~~~java
package edu.example;

import org.gradle.api.DefaultTask;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.TaskAction;

public abstract class GreetingTask extends DefaultTask {
    @Input
    public abstract Property<String> getRecipient();

    @TaskAction
    public void greet() {
        getLogger().quiet(
            "plugin=local; hello=" + getRecipient().get()
        );
    }
}
~~~

Explanation:
- Getter getRecipient() is a managed Property<String>.
- @Input informs Gradle which value the task uses.
- @TaskAction runs **when the task is executed**, not when the plugin is applied.
- getLogger().quiet(...) emits a message visible even with --quiet.
- This task **does not declare an output file**, so it does not demonstrate up-to-date caching. That is intentional: the task only prints a message; if a task later generates files, it must declare @OutputFile/@OutputDirectory appropriately.

### 5.7. GreetingPlugin.java: Applying Core Plugin, Creating Extension, Registering Task

**build-logic/src/main/java/edu/example/GreetingPlugin.java**

~~~java
package edu.example;

import org.gradle.api.Plugin;
import org.gradle.api.Project;
import org.gradle.api.JavaVersion;
import org.gradle.api.plugins.JavaPluginExtension;
import org.gradle.jvm.toolchain.JavaLanguageVersion;

public final class GreetingPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        // Give the project a Java model.
        project.getPluginManager().apply("java");

        // Set Java 17 as a convention; users can override it.
        JavaPluginExtension javaExtension =
                project.getExtensions()
                        .getByType(JavaPluginExtension.class);

        javaExtension.getToolchain().getLanguageVersion()
                .convention(JavaLanguageVersion.of(17));

        // DSL: greeting { recipient.set(...) }
        GreetingExtension greeting =
                project.getExtensions()
                        .create("greeting", GreetingExtension.class);

        greeting.getRecipient().convention("Gradle");

        // Register lazy task; do not invoke task action immediately.
        project.getTasks().register(
                "greetFromPlugin",
                GreetingTask.class,
                task -> {
                    task.setGroup("verification");
                    task.setDescription("Greet using a custom plugin");
                    task.getRecipient()
                            .convention(greeting.getRecipient());
                }
        );
    }
}
~~~

**Important Details:**
- Plugin<Project> represents a plugin applied to a **Project**.
- project.getPluginManager().apply("java") applies the core Java plugin via API, which can combine with the application plugin without requiring users to manage ordering manually.
- JavaPluginExtension provides the Java toolchain convention; do not force the Gradle daemon JDK by calling System.setProperty.
- getExtensions().create(...) creates the greeting extension with a Property defaulting to "Gradle".
- tasks.register(...) registers the task **lazily**, and the task's recipient **takes its convention from the extension's Provider**. If build.gradle sets recipient afterward, the task picks up the proper value when executed.
- Do not call greeting.getRecipient().get() directly inside apply just to compute a String; doing so breaks lazy configuration wiring.
- The import org.gradle.api.JavaVersion above is unused in this example and can be removed to keep imports clean. Real plugin authors should run compileJava and tests to check for unused imports and compatibility.

### 5.8. app/build.gradle: Applying All Three Plugin Types

~~~groovy
plugins {
    // Core plugin from the Gradle distribution.
    id 'application'

    // Custom plugin from the included build in pluginManagement.
    id 'edu.example.greeting'

    // External plugin with ID and version from Gradle Plugin Portal.
    id 'com.diffplug.spotless' version '8.11.0'
}

application {
    mainClass = 'demo.app.Main'
}

greeting {
    recipient.set('Java 17')
}

spotless {
    java {
        target 'src/main/java/**/*.java'
        trimTrailingWhitespace()
        endWithNewline()
    }
}
~~~

**Why isn't id 'java' needed in app?** application already brings the Java model, and our custom plugin also applies "java". Gradle handles applying the same plugin without requiring duplicate declarations for every source.

**Why does the custom plugin have no version?** The edu.example.greeting ID is supplied by **pluginManagement.includeBuild('build-logic')** right inside this build. It is not a module published to the Portal requiring a version.

**Why does the external plugin have a version?** Gradle must know which Spotless version to resolve. You can put the version in pluginManagement or a version catalog instead of repeating it in many build scripts, but **never pin conflicting versions in multiple places**.

### 5.9. Java 17 Application Source

**app/src/main/java/demo/app/Main.java**

~~~java
package demo.app;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("app=Java 17");
    }
}
~~~

This class does not directly import GreetingPlugin or Spotless. A **build plugin** is a tool that configures the build; a **Java app** is the runnable program produced by the build. They have two separate classpaths and two separate lifecycles.

### 5.10. Commands to Run and Expected Stdout

Linux/macOS, from the **plugin-types-lab** root directory:

~~~bash
./gradlew :app:greetFromPlugin --quiet
./gradlew :app:run --quiet
./gradlew :app:spotlessCheck
./gradlew :app:tasks --all
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :app:greetFromPlugin --quiet
.\gradlew.bat :app:run --quiet
.\gradlew.bat :app:spotlessCheck
.\gradlew.bat :app:tasks --all
~~~

**Command 1** runs the **custom plugin's** task. Output emitted by the task action:

~~~text
plugin=local; hello=Java 17
~~~

**Command 2** runs the Java program via the **core application plugin**. Stdout line printed by Main.main:

~~~text
app=Java 17
~~~

**Command 3** uses the **Spotless external plugin**. If Main.java has no trailing whitespace and ends with a newline as configured, the check task should succeed. Gradle logs depend on console flags/version; do not assume a fixed fake stdout block.

**Command 4** lists registered tasks. You can find:
- greetFromPlugin (custom plugin),
- run and Java tasks (core application),
- spotlessCheck / spotlessApply (Spotless plugin).

If the Spotless version is incompatible with your Gradle Wrapper/JVM, the build may fail before reaching task actions; check compatibility/versions against plugin documentation. Version 8.11.0 was chosen for the example, not as a guarantee that all older Gradle installations can run it.

### 5.11. Changing Extension Configuration Without Editing the Plugin

Change in app/build.gradle:

~~~groovy
greeting {
    recipient.set('Nam')
}
~~~

Re-run:

~~~bash
./gradlew :app:greetFromPlugin --quiet
~~~

Output line:

~~~text
plugin=local; hello=Nam
~~~

If you remove the entire greeting block from app/build.gradle, the extension uses convention("Gradle"), so the task prints:

~~~text
plugin=local; hello=Gradle
~~~

This illustrates the value of a custom plugin: it defines **shared behavior**, while each project configures **its own data** through extensions/Providers, without copy/pasting task code.

## 6. Precompiled Convention Plugins in build-logic: A Shorter Option

The Java binary example in Section 5 fits when you need custom task types, extensions, and API logic. If you only want all Java libraries to share toolchain 17, compiler encoding, and test conventions, a **precompiled Groovy DSL script plugin** can be more concise.

This is a **separate alternative**, not a direct file-by-file replacement for the Java binary plugin structure in Section 5. Create a separate included build with:

~~~text
build-logic/
├── settings.gradle
├── build.gradle
└── src/main/groovy/java17-library-conventions.gradle
~~~

**build-logic/settings.gradle:**

~~~groovy
rootProject.name = 'build-logic'
~~~

**build-logic/build.gradle:**

~~~groovy
plugins {
    id 'groovy-gradle-plugin'
}
~~~

**build-logic/src/main/groovy/java17-library-conventions.gradle:**

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

Main settings.gradle still has:

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}
~~~

Consumer subproject:

~~~groovy
plugins {
    id 'java17-library-conventions'
}
~~~

- The .gradle file is compiled into a plugin whose ID is based on the filename: java17-library-conventions.
- This plugin applies core java-library and sets Java 17 conventions.
- You do not have to write a class implementing Plugin<Project> by hand.
- Use this when behavior mainly consists of **applying other plugins and configuring defaults**.
- If a convention plugin wants to apply an **external plugin**, the build-logic project must declare that plugin as a dependency in the **build logic build**, not just rely on the main build's pluginManagement to find it.

### 6.1. Combining an External Plugin Inside a Convention Plugin

For applying Spotless inside a precompiled script plugin:

**build-logic/build.gradle — additional snippet when using groovy-gradle-plugin:**

~~~groovy
repositories {
    gradlePluginPortal()
}

dependencies {
    implementation 'com.diffplug.spotless:com.diffplug.spotless.gradle.plugin:8.11.0'
}
~~~

**java17-library-conventions.gradle — in the precompiled script's plugins block:**

~~~groovy
plugins {
    id 'java-library'
    id 'com.diffplug.spotless'
}
~~~

**Do not add a version directly** to the precompiled script plugin's plugins block here; the plugin implementation is brought onto **build-logic's classpath** via dependency. This is a very common difference compared to the plugins block in a consumer's build.gradle.

When a consumer applies java17-library-conventions, that plugin will apply Spotless with the packaged configuration. As needed, the convention plugin can also add spotless { java { ... } } in the same script.

**Do not mix two different plugin development styles in the same build-logic without clearly organizing sources and plugin dependencies.** Section 5 uses java-gradle-plugin + Java classes; Section 6 illustrates an **alternative** using groovy-gradle-plugin + precompiled Groovy scripts.

## 7. buildSrc vs. Included Build build-logic: Which One to Choose?

### 7.1. How Does buildSrc Work?

When a root build has a valid buildSrc directory, Gradle automatically recognizes and **compiles the build logic** inside it, placing the output on the classpath of project build scripts in that build.

Advantages:
- Easy to start with; no manual includeBuild needed.
- Good for experiments, small projects, or moderate build logic.
- Allows custom classes, tasks, and convention plugins.

Limitations:
- Changing buildSrc can force broad reconfiguration of the main build.
- BuildSrc is placed on the classpath of many projects even when not every project needs that logic.
- Separation of boundaries, caching, and distribution of build logic is less flexible than a structured included build.

### 7.2. Included Build build-logic

An included build has its own **settings.gradle/build.gradle**; main settings.gradle connects it via:

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}
~~~

Advantages:
- Cleanly separates build logic from applications/libraries.
- Can split build logic into multiple modules and publish when needed.
- A change can affect only the projects using the corresponding plugin, rather than every project implicitly seeing every class from buildSrc.
- Fits convention plugins heavily used across multi-project builds.

Disadvantages:
- Requires understanding composite builds, plugin resolution, and separate classpaths.
- If third-party plugins are applied inside build logic, you must manage build-logic's own dependencies.
- Adds a few extra configuration files upfront.

### 7.3. Which One Should You Use?

| Context | Suggested Choice |
|---|---|
| Small, non-reusable script | Direct build script; limit legacy apply from |
| Small project with a few conventions | buildSrc + precompiled script plugin |
| Large multi-project build, many convention plugins | Included build build-logic |
| Complex plugin with custom task types/extensions | Java/Kotlin binary plugin in build-logic or separate project |
| Plugin needed across multiple repositories | Binary plugin published to Maven/Ivy/Plugin Portal |
| Multiple projects sharing Java/toolchain conventions | Convention plugin; avoid root subprojects/allprojects silent cross-configuration |

**Do not make subprojects { apply plugin: ... } your default strategy for sharing build logic.** Convention plugins state intent explicitly in each project, reduce coupling, and are friendlier to isolated projects/configuration cache.

## 8. Scope and Plugin Application Order

### 8.1. Which Project Should a Plugin Be Applied To?

In a multi-project build:

~~~text
root
├── app/
├── core/
└── web/
~~~

If app/build.gradle has:

~~~groovy
plugins {
    id 'application'
}
~~~

only app receives the run task and application DSL. :core does not automatically get run. Applying Spotless in root build.gradle also does not automatically create spotlessCheck in all subprojects.

If a plugin is needed in both core and app, each project must **apply the plugin intentionally** (directly or via a convention plugin). Applying a plugin at root is not equivalent to applying it to the entire project tree.

### 8.2. Plugins Can Apply Other Plugins

In a Java binary plugin:

~~~java
@Override
public void apply(Project project) {
    project.getPluginManager().apply("java");
}
~~~

A custom plugin can establish preconditions by applying the core Java plugin, instead of requiring users to apply it manually in a fragile order.

When a plugin only wants to act **if the Java plugin is present**, use a callback:

~~~java
project.getPluginManager().withPlugin("java", applied -> {
    // Code configuring Java-specific logic.
});
~~~

This is an **illustrative snippet**, not a complete Java class. withPlugin(...) allows registering logic whether the other plugin is already present or applied later, avoiding dependence on the textual order of plugins blocks.

### 8.3. Syntax Constraints of the plugins Block

plugins { ... } uses a constrained DSL so Gradle knows plugin requests early. In build.gradle:

~~~groovy
plugins {
    id 'java'
    id 'com.diffplug.spotless' version '8.11.0'
}
~~~

Do not write:

~~~groovy
// Invalid pattern: the plugins block is not a place to run an arbitrary for loop.
plugins {
    ['java', 'application'].each { pluginId ->
        id pluginId
    }
}
~~~

Use **literal IDs/versions** or standard mechanisms such as pluginManagement or alias(libs.plugins...). Do not dynamically compute plugin IDs from an arbitrary loop inside the plugins block.

In a regular Groovy build script, the plugins block must appear near the top according to Gradle's constraints (after allowed blocks such as pluginManagement in settings or buildscript/plugins where appropriate). Do not place a plugins { ... } block inside a task action or method and expect Gradle to resolve it as a top-level plugin request.

### 8.4. Plugin<Project>, Plugin<Settings>, Plugin<Gradle>

Three API scopes:

| Generic plugin type | Applied to object | Suitable when |
|---|---|---|
| Plugin<Project> | Project, project tasks/extensions/configurations | Java conventions, code quality, packaging |
| Plugin<Settings> | Settings, included builds/projects, plugin/dependency management | Project structure rules or global settings |
| Plugin<Gradle> | Gradle invocation/lifecycle | Init plugins, appropriate build-wide hooks |

The lab implements **Plugin<Project>**. Do not take that class and apply it to Settings expecting getTasks() to work: Settings does not share the project task model.

## 9. Publishing Custom Plugins to a Repository

When a plugin needs to be used across multiple repositories, you do not have to copy the build-logic directory into every codebase. You can publish a **binary plugin artifact**.

**plugin project/build.gradle — snippet:**

~~~groovy
plugins {
    id 'java-gradle-plugin'
    id 'maven-publish'
}

group = 'edu.example'
version = '1.0.0'

gradlePlugin {
    plugins {
        register('greeting') {
            id = 'edu.example.greeting'
            implementationClass = 'edu.example.GreetingPlugin'
        }
    }
}

publishing {
    repositories {
        maven {
            url = uri(layout.buildDirectory.dir('local-plugin-repo'))
        }
    }
}
~~~

This is the publishing model in the **project containing GreetingPlugin.java**; it is not an extra snippet needed for the local included build lab in Section 5.

With java-gradle-plugin and maven-publish, Gradle can generate:
- **Plugin implementation JAR** containing code and descriptors.
- **Plugin marker publication** with coordinates based on the ID so the plugins DSL can find the implementation.
- Maven metadata/POM required by consumers.

When publishing a plugin to the Gradle Plugin Portal, a dedicated process following the Gradle Plugin Publish Plugin documentation, an account, and publishing permissions are required; do not treat maven-publish to a local repo as already being on the Portal.

### 9.1. Consumer Applying a Published Plugin

**Consumer's settings.gradle:**

~~~groovy
pluginManagement {
    repositories {
        maven {
            url = uri('../plugin-repo')
        }
        gradlePluginPortal()
    }
}
~~~

**Consumer's build.gradle:**

~~~groovy
plugins {
    id 'edu.example.greeting' version '1.0.0'
}
~~~

Here the plugin **has become an external published plugin from the consumer's perspective**, even though it was written by your own organization. The "external plugin" classification is based on **how it is consumed/resolved**, while "custom plugin" is based on **who owns the source**; the two views can overlap.

The plugin-repo path sample is illustrative; it must point to where the plugin implementation JAR and marker have actually been published. If the path does not match the repository output, Gradle will not find the plugin.

### 9.2. TestKit and Testing Plugins

With java-gradle-plugin, Gradle TestKit lets you run **functional tests** on a sample build and inspect task output. Testing a plugin is not just unit-testing the Java apply method; you should test:

1. Plugin ID resolves and applies successfully.
2. Tasks/extensions are added correctly.
3. Task input/output annotations are valid.
4. Behavior with default configuration and user overrides.
5. Plugin coordinates properly with core/community plugins.
6. Configuration cache, parallel execution, and supported Gradle/JDK versions.
7. Helpful error messages when configuration is missing.
8. Consumers of published plugins can resolve both the marker and the implementation.

**Do not call task actions directly in a unit test and assume you have verified plugin wiring.** A functional test that creates a temporary build, runs GradleRunner with the relevant tasks, and checks outputs/metadata is much more realistic.

## 10. Organizing Plugin Versions and Reproducibility

### 10.1. The Gradle Wrapper Determines Core Plugin Versions

Core Java/Application Plugin code is tied to the Gradle distribution. When upgrading the Gradle Wrapper, core plugin behavior may change (including deprecation warnings). So just because a plugin is built-in does not mean its API is immutable across all Gradle versions.

### 10.2. External Plugins Need Intentional Versioning

Pin versions in:
- app/build.gradle plugins block,
- settings.gradle pluginManagement.plugins,
- or version catalog in gradle/libs.versions.toml.

Pick **one clear governance mechanism**. For new versions, inspect compatibility matrices, release notes, and breaking changes. An external plugin can change APIs/task names across major version upgrades.

### 10.3. Custom Plugins Need a Release Lifecycle

Custom plugins also need:
- Stable plugin IDs that do not clash with core IDs.
- SemVer or a consistent versioning convention when published.
- Documentation for extensions/tasks.
- Binary compatibility if the plugin's public Gradle API is used by other projects.
- Migration notes when renaming plugin IDs or configuration.
- Functional tests running across supported Gradle/JDK versions.

### 10.4. Plugin Repositories Have Dedicated Security Policies

pluginManagement.repositories and buildscript.repositories can download executable build logic from the Internet. Organizations should govern:
- Repository allowlists and trust boundaries.
- Credentials via secure environment/Gradle properties, never hardcoded.
- Approved plugin IDs/versions.
- Dependency verification and checksum policies where applicable.
- Upgrade and rollback procedures.
- Publisher identity/trustworthiness of community plugins.

**Do not equate app/runtimeClasspath dependency locking with plugin classpath locking.** Plugin resolution has a separate lifecycle and separate repositories. A Java application's gradle.lockfile does not automatically pin the bytecode of every plugin executed by Gradle.

## 11. Common Errors and How to Diagnose Them

### Error 1 — Plugin [id: 'com.example...'] was not found

**Possible causes:** Wrong ID, non-existent version, missing plugin repository, missing plugin marker artifact, plugin missing from offline cache, or wrong private credentials.

**How to fix:**
1. Verify ID/version at a trusted publication source.
2. Check pluginManagement.repositories in settings.gradle.
3. If local plugin, check that includeBuild or buildSrc registers the exact ID.
4. If published to Maven, check both the marker publication and implementation JAR.
5. Read the resolution failure cause; do not add mavenCentral() to dependencies expecting the plugins DSL to fix itself.

### Error 2 — A Core Plugin Was Given a Version

**Cause:** Mistaking the Java language version for the plugin version.

**How to fix:** Core plugins are applied with id 'java' or id 'application' **without a version**; the Java toolchain is set inside java { toolchain { ... } }. The Gradle Wrapper selects the Gradle distribution containing core plugins.

### Error 3 — spotless { } Is Not Recognized

**Cause:** The Spotless plugin was not applied to the project containing the spotless block, plugin resolution failed, or the block was placed at root while Spotless is only applied to a subproject.

**How to fix:** Check plugins { id 'com.diffplug.spotless' ... } in the right project, run :app:tasks --all to check tasks, and verify Gradle/plugin versions and extension DSL.

### Error 4 — greetFromPlugin Is Missing

**Cause:** Custom plugin not applied to :app; ID not registered; included build not included in pluginManagement; different task name in code.

**How to fix:** Check :app:tasks --all, settings.gradle includeBuild('build-logic'), build-logic/build.gradle gradlePlugin ID/class, app/build.gradle plugins block, and compile errors in the Java plugin code.

### Error 5 — Gradle Reports Implementation Class Not Found

**Cause:** Wrong package/class name in implementationClass, Java file placed in wrong package directory, compiled class missing from plugin JAR, or inaccurate descriptor.

**How to fix:** Match implementationClass = 'edu.example.GreetingPlugin' with package edu.example and the proper file path. Use pluginDescriptors/validatePlugins tasks and inspect output JARs when publishing.

### Error 6 — Local Plugin Applied Like a Versioned External Plugin

**Cause:** The build-logic plugin is included, yet the consumer declares id 'edu.example.greeting' version '1.0.0' while no corresponding published marker exists.

**How to fix:** With an included build, consumers normally just use id 'edu.example.greeting' without a version. If you want to publish and resolve by version, complete the marker/artifact publishing workflow first.

### Error 7 — Using repositories { mavenCentral() } Yet Plugin Fails to Resolve

**Cause:** Project dependency repositories are not plugin resolution repositories.

**How to fix:** Configure pluginManagement.repositories in settings.gradle, or buildscript repositories in legacy scenarios; verify the portal/private repo is correct.

### Error 8 — Build Uses External Plugin Without Network Access

**Cause:** Plugin JAR or transitive dependencies are not yet cached; or offline mode is enabled.

**How to fix:** Allow the proper repository/proxy or populate a valid artifact cache, and use a fixed Gradle Wrapper/version. --offline will not conjure a Spotless JAR that was never downloaded. Do not copy unverified plugin JARs into the Gradle cache.

### Error 9 — Confusion Over Why a Plugin Appears Applied Twice

**Cause:** A convention plugin applies Java while the project also explicitly declares Java; multiple build logic pieces configure the same extension/toolchain.

**How to fix:** Review plugin ownership and design a convention plugin with clear responsibilities. Gradle recognizes when a plugin ID is already applied, but **configuration code from different plugins** can still overwrite conventions/set values.

### Error 10 — A Plugin Works at Root Only and Not in Subprojects

**Cause:** The plugin was applied to the root project while the task needs to run in :app.

**How to fix:** Apply the plugin in the appropriate subproject. Root apply false only declares version/classpath, without applying tasks to subprojects. Convention plugins help control which projects receive it.

### Error 11 — plugins Block Contains Dynamic Variables or Loops

**Cause:** The plugins DSL has constrained syntax; IDs/versions in a project's plugins block cannot be computed by arbitrary code.

**How to fix:** Use literals, centralized pluginManagement versions, or version catalog aliases. If dynamic plugin resolution logic is needed, use pluginManagement.resolutionStrategy in settings rather than putting if/for inside the plugins block.

### Error 12 — Precompiled Plugin Cannot Find a Community Plugin

**Cause:** The precompiled script applies a community plugin's ID, yet **build-logic has not declared a dependency on the plugin implementation**.

**How to fix:** Add the gradlePluginPortal repository and implementation 'plugin.id:plugin.id.gradle.plugin:version' dependency in the build logic build per plugin docs; inside the precompiled script's plugins block, use the ID without a version.

### Error 13 — Java Toolchain Error Due to Missing JDK 17

**Cause:** Gradle specifies Java toolchain languageVersion=17, yet the machine lacks a matching JDK and no provisioning mechanism is configured.

**How to fix:** Install JDK 17 or configure a toolchain resolver/provisioning. Do not change the Java plugin version to "get JDK 17"; those are two different things.

### Error 14 — Putting Time-Consuming Code Inside Plugin.apply

**Cause:** The plugin scans files, accesses the network, runs ProcessBuilder, or queries task outputs at configuration time.

**How to fix:** Register tasks lazily, declare inputs/outputs, and move work into @TaskAction, Worker API, or build services where appropriate. This improves configuration cache compatibility and performance.

### Error 15 — Custom Plugin Breaks Gradle API on Version Upgrade

**Cause:** The plugin uses deprecated/removed APIs, internal buildscript APIs, or hits classpath conflicts when the Gradle major version changes.

**How to fix:** Run validatePlugins, run TestKit functional tests across supported Gradle versions, use public Gradle APIs, and read upgrade guides. Do not just bump the plugin version and trust all behavior stays intact.

### Error 16 — Duplicate ID / Invalid Namespace

**Cause:** A custom plugin uses a name colliding with a core plugin or an ID in a reserved namespace like org.gradle.

**How to fix:** Choose a reverse-domain ID owned by your organization, such as edu.example.greeting, and follow plugin ID restrictions and marker publication rules. Do not publish a plugin ID your organization does not own.

## 12. Rules for Choosing the Right Plugin Approach

| Need | Option to Consider |
|---|---|
| Build a Java JAR | Core java or java-library |
| Run a Java application | Core application |
| Publish a Maven library | Core maven-publish |
| Format/check source | External Spotless or organization-standardized tool |
| Shared Java 17 defaults, compiler encoding | Precompiled convention plugin |
| Task producing custom artifacts with inputs/outputs and complex extensions | Custom binary plugin |
| Shared build logic in a large repo | Included build build-logic |
| Plugin used across multiple repositories | Published binary plugin with ID/version/marker |
| Short-lived experiment | Build script task or buildSrc prototype |
| Version policy for external plugins | pluginManagement or version catalog |
| Logic applied only when another plugin is present | pluginManager.withPlugin or plugins.withId |
| Ensure a plugin does not affect the entire build | Apply per subproject; avoid arbitrary cross-project config |

**Pragmatic rule:** Use core plugins when they solve the problem, choose well-maintained external plugins for specialized capabilities, and write custom plugins when you need **standardization or build business logic** with no suitable built-in solution. Avoid reinventing JavaPlugin/Spotless from scratch just because you can implement Plugin<Project>.

## 13. Implementation and Plugin Review Checklist

1. Clearly identify the **plugin ID** and **plugin source**: Gradle core, community repository, buildSrc/included build, or internal published.
2. Is the plugin applied to the right **Project/Settings/Gradle** scope?
3. Is a core plugin mistakenly assigned a version?
4. Does the external plugin have a tested version compatible with the Gradle Wrapper/JDK?
5. Does settings.gradle pluginManagement.repositories allow the plugin to resolve?
6. Is the custom plugin ID registered and mapped to the right implementationClass?
7. If using an included build, is includeBuild('build-logic') added in pluginManagement when needed?
8. If using a precompiled plugin, is the plugin dependency for external IDs present in build-logic?
9. Does the plugin create tasks with tasks.register and manage inputs/outputs via the API?
10. Does the extension use managed Properties with clear convention/set semantics?
11. Are plugin tasks/extensions being inspected **in the right subproject**?
12. Does the plugin code avoid arbitrarily mutating root or out-of-scope subprojects?
13. Are unexpected network/file I/O operations avoided during the configuration phase?
14. Are there functional tests with TestKit or sample builds running on compatible Gradle/JDK versions?
15. Do published plugins have valid marker metadata and implementation artifacts?
16. Are plugin versions, repositories, licenses, and supply-chain policies controlled?
17. Are migration guides provided when upgrading Gradle/plugin major versions?
18. Does CI run from a clean checkout so it does not rely on pre-populated plugin caches on one machine?

## 14. Self-Check Exercises

**Exercise 1.** What type of plugin is id 'java'? Should you write id 'java' version '17'?

**Exercise 2.** Spotless is added via id 'com.diffplug.spotless' version '8.11.0'. Is this an application runtime dependency or a plugin running inside the Gradle build process?

**Exercise 3.** Why does repositories { mavenCentral() } in app/build.gradle not automatically ensure all community plugins resolve?

**Exercise 4.** In main settings.gradle, what role does pluginManagement { includeBuild('build-logic') } play?

**Exercise 5.** Why can app use id 'edu.example.greeting' without specifying a version in the lab?

**Exercise 6.** GreetingPlugin is registered with implementationClass='edu.example.GreetingPlugin', yet the Java source file has package demo.plugin. What might happen?

**Exercise 7.** Why shouldn't a plugin call GreetingTask.greet() directly inside apply(Project), and instead use tasks.register(...)?

**Exercise 8.** How does greeting { recipient.set('Nam') } differ from omitting the block entirely, if the plugin sets convention('Gradle')?

**Exercise 9.** A subproject has not applied the Spotless plugin, though root has id 'com.diffplug.spotless' version '8.11.0' apply false. Does the subproject have the spotlessCheck task yet?

**Exercise 10.** A convention plugin applies java-library and sets toolchain 17 shared across multiple modules. Should this be written as a precompiled script plugin or copy-pasted into every build.gradle?

**Exercise 11.** A custom Java plugin needs to be used across five different repositories. Should you copy the Java classes into every project or publish a versioned binary plugin with a marker?

**Exercise 12.** What is a plugin marker artifact used for in the plugins DSL?

**Exercise 13.** When applying an external plugin from a precompiled script plugin and Gradle cannot find the implementation class, where should you check dependencies?

**Exercise 14.** Do Plugin<Project> and Plugin<Settings> share the same scope and the same tasks API?

**Exercise 15.** If upgrading the Gradle Wrapper causes the core Java Plugin to change behavior, what is a safe way to verify compatibility?

**Exercise 16.** Why should plugin version 8.11.0 be pinned intentionally instead of relying on latest on every build?

**Exercise 17.** When a plugin is simply reported as not found, should you check ID, version, marker, and repositories, or immediately change implementation dependencies?

**Exercise 18.** Why do buildSrc and build-logic, despite both being local plugin sources, have different classpath/configuration performance characteristics?

### Suggested Answers

1. **Core plugin** bundled with Gradle; **do not** attach version '17' to id 'java'. Java version belongs in the toolchain.
2. **Gradle build plugin code**, not a runtime dependency of Main.java.
3. pluginManagement.repositories resolves the plugins DSL; project repositories primarily resolve application/library dependencies.
4. Registers an included plugin build so custom plugin IDs can be found, compiled, and applied to the main build by Gradle.
5. The ID is provided by the included build, so there is no need to resolve a published version from the Portal.
6. Gradle may fail to find the implementation class/descriptor; package and class names must match.
7. Task actions should run in the execution phase; tasks.register provides proper lazy wiring.
8. set('Nam') overrides the default, outputting Nam; omitting the block uses the default Gradle.
9. **No**. apply false does not apply the plugin to root or subprojects; subprojects must apply it explicitly.
10. A **precompiled convention plugin** or binary plugin is appropriate; avoid copy/paste and uncontrolled cross-project configuration.
11. **Publish a binary plugin** with ID/version/marker, test it, and manage its releases.
12. Links a plugin ID + version request to the implementation JAR coordinates in a repository.
13. Inside the **build logic build**: repositories and implementation dependency on the plugin marker/implementation, not just project dependency repositories.
14. **No**. A Project plugin configures project tasks/extensions; a Settings plugin uses the Settings lifecycle/API.
15. TestKit/functional tests, validatePlugins, checking the Gradle/JDK compatibility matrix, and reading upgrade notes.
16. Pinning versions keeps builds reproducible and controls breaking changes/supply-chain risk.
17. Check ID/version, pluginManagement.repositories, marker, includeBuild/buildSrc, credentials, and Gradle logs.
18. buildSrc automatically puts code on the classpath of many projects; an included build isolates build logic, reduces coupling, and makes scaling/testing/publishing easier.

## Official Gradle Documentation

- [Gradle User Manual — Introduction to Plugins](https://docs.gradle.org/current/userguide/plugins.html): three sources (core/community/local) and three ways to write script/precompiled/binary plugins.
- [Gradle User Manual — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): plugins DSL, pluginManagement, plugin repositories, plugin markers, apply false, and legacy apply.
- [Gradle User Manual — Plugin Basics](https://docs.gradle.org/current/userguide/plugin_basics.html): tasks, extensions, and configurations contributed by plugins.
- [Gradle User Manual — Binary Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_binary.html): Plugin<Project>, plugin IDs, implementation classes, and artifacts.
- [Gradle User Manual — Gradle Plugin Development Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html): java-gradle-plugin, descriptors, validation, and TestKit integration.
- [Gradle User Manual — Convention Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_convention.html): convention plugins with buildSrc/included builds.
- [Gradle User Manual — Sharing Build Logic](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): buildSrc, build-logic, and separating configuration across projects.
- [Gradle User Manual — Groovy Gradle Plugin](https://docs.gradle.org/current/userguide/groovy_gradle_plugin.html): precompiled Groovy DSL script plugins.
- [Gradle Plugin Portal — Spotless](https://plugins.gradle.org/plugin/com.diffplug.spotless): plugin ID, versions, usage, and dependencies.
- [Gradle User Manual — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): convention plugins, included builds, and avoiding cross-project configuration.
- [Gradle User Manual — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): JDK/Gradle compatibility.

**Remember:** **Core plugins** ship with Gradle and need no separate version. **External plugins** require a plugin ID, compatible version/source, and resolution onto the plugin classpath. **Custom plugins** are build logic you own: script, precompiled convention, or binary Plugin<Project>. Use the plugins DSL, organize versions with pluginManagement/catalogs, prefer included builds for reusable build logic, register tasks lazily, verify per-project scope, and test plugins before broad adoption.