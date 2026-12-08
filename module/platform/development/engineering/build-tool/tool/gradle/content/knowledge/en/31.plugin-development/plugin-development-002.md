# Plugin<Project>, Plugin<Settings>, and Application Scope in Gradle

## Lesson Objectives

A **Gradle plugin** is reusable build logic code. When developing a plugin, what matters is not only the **plugin ID** or JAR file, but also **the Gradle target object to which the plugin is applied**. Two common plugin types are:

- **Plugin<Project>**: receives a **Project**, configuring tasks, source sets, dependencies, extensions, Java toolchains, and conventions **for that project**.
- **Plugin<Settings>**: receives a **Settings**, configuring **build structure** and initialization-phase settings such as including projects, managing repository/dependency resolution, plugin resolution, and settings-level policies.

Both implement the **org.gradle.api.Plugin<T>** interface and the **void apply(T target)** method, but **different T types lead to different scopes and application timings**. A Project plugin does not become a Settings plugin just because a user puts its plugin ID in settings.gradle; and a Settings plugin has no Project task container to register tasks on directly.

After this lesson, you will be able to:

1. Distinguish **Project**, **Settings**, and **Gradle** as three plugin targets with different lifecycles.
2. Explain how **settings.gradle(.kts)** differs from **build.gradle(.kts)** regarding the object receiving the plugin.
3. Choose **Plugin<Project>** for project configuration and **Plugin<Settings>** for early build-wide configuration.
4. Create **two binary Gradle plugins in Java 17**, register them with **java-gradle-plugin**, and apply each to the correct target.
5. Use **pluginManagement { includeBuild('plugin-build') }** so a local settings plugin is available early enough.
6. Understand **Plugin ID**, **implementationClass**, **plugin descriptors**, **plugin marker artifacts**, and when publishing is needed.
7. Run a standalone lab with a task type safe for the Gradle Provider API and predictable stdout.
8. Distinguish actions inside **apply()** during the configuration phase from **@TaskAction** during the execution phase.
9. Recognize that a project plugin only affects the project to which it is applied, without automatically propagating to subprojects or included builds.
10. Test scenarios of applying plugins to the wrong target, wrong plugin path, or missing repositories/markers and diagnose them accurately.
11. Write a functional test using **Gradle TestKit** for both a Settings plugin and a Project plugin.
12. Understand choosing between **precompiled script plugins**, **binary plugins**, and the limitations of mixing both scopes in a single plugin.
13. Apply safe plugin design policies for CI, configuration cache, isolated projects, and Gradle upgrades.

The hands-on lab uses **Java 17+** and the **Groovy DSL**, accompanied by Kotlin DSL equivalents. A Gradle Wrapper compatible with the running JDK is required; use Gradle 8.5+ or Gradle 9.x according to project policy. The main lab uses only the core **java-gradle-plugin** without downloading external Java libraries. The TestKit/JUnit section is an extension and requires a dependency repository such as Maven Central or a mirror/cache.

---

## 1. Plugin<T> is the common contract

In Java, the root interface conceptually looks like:

~~~java
package org.gradle.api;

public interface Plugin<T> {
    void apply(T target);
}
~~~

This is a **conceptual signature**, not a file you have to create in your project. The real interface already exists in the Gradle API. The type **T** determines the kind of target passed to the apply method.

Example Project plugin:

~~~java
import org.gradle.api.Plugin;
import org.gradle.api.Project;

public class ExampleProjectPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        // Build logic for the Project receiving the plugin.
    }
}
~~~

Example Settings plugin:

~~~java
import org.gradle.api.Plugin;
import org.gradle.api.initialization.Settings;

public class ExampleSettingsPlugin implements Plugin<Settings> {
    @Override
    public void apply(Settings settings) {
        // Build logic for the Settings being configured.
    }
}
~~~

The two snippets above only illustrate signatures and are not complete Java source files in the lab since they lack a package and useful behavior. The complete lab is in section 6.

### 1.1. Gradle has three main plugin scopes

| Plugin target | Java interface | Typical application site | Suitable responsibilities |
| --- | --- | --- | --- |
| **Project** | Plugin<Project> | **build.gradle(.kts)** | Tasks, extensions, dependency configurations, source sets, Java compilation, reporting |
| **Settings** | Plugin<Settings> | **settings.gradle(.kts)** | Include projects/builds, plugin management, repository management, build structure |
| **Gradle** | Plugin<Gradle> | Init script / Gradle runtime | Initialization/global tooling, build-wide hooks requiring special care |

**Plugin<Gradle>** is mentioned for completeness, but this lesson only practices Project and Settings plugins. A plugin targeting Gradle does not automatically substitute for a Settings or Project plugin.

### 1.2. What does Plugin<Project> have access to?

The **Project** object gives the plugin access to:

- **project.getTasks()**: TaskContainer; register tasks with **tasks.register(...)**.
- **project.getConfigurations()**: dependency configurations.
- **project.getDependencies()**: declaring dependencies.
- **project.getExtensions()**: creating DSL extensions.
- **project.getPlugins() / getPluginManager()**: coordinating with other plugins.
- **project.getLayout()**, **project.getProviders()**: lazy locations/providers.
- **project.getPath()**, **getName()**, **getProjectDir()**: project identity and location.

Appropriate example:

~~~groovy
plugins {
    id 'java'
    id 'dev.example.project-greeting'
}
~~~

This block sits in **build.gradle**, so Gradle applies the project plugin to the **corresponding Project**. If declared in the root build.gradle, its default scope is the root project, not automatically every subproject.

### 1.3. What does Plugin<Settings> have access to?

The **Settings** object gives the plugin access to:

- **settings.include(...)** to define subprojects.
- **settings.includeBuild(...)** to define included builds.
- **settings.getRootProject()** returns a **ProjectDescriptor**, not an already-configured Project object.
- **settings.getPluginManagement()** and **getDependencyResolutionManagement()** for appropriate settings-level policies.
- **settings.getExtensions()** to create Settings extensions/properties.
- **settings.getSettingsDir()**, **getRootDir()**, and settings-level providers.
- **settings.getGradle()** if access to the Gradle build invocation is needed via supported APIs.

Example in **settings.gradle**:

~~~groovy
pluginManagement {
    includeBuild('plugin-build')
}

plugins {
    id 'dev.example.settings-greeting'
}

rootProject.name = 'hello-app'
~~~

A plugin inside settings' **plugins** block is applied to **Settings**. It does not create a Project task using project.getTasks(), because a Project object is not the target supplied to apply.

### 1.4. Do not equate scope with where plugin code is stored

A plugin implementation in **plugin-build/src/main/java** can be a Project plugin or a Settings plugin depending on its generic type and how it is applied. The same JAR can expose **two plugin IDs** backed by two implementation classes with different targets.

Where the code sits—an included build, buildSrc, or a repository—only determines **how the plugin is found**. It does not change the target type.

---

## 2. Gradle lifecycle: Settings runs before Project

Gradle has major phases:

1. **Initialization**: locates settings.gradle(.kts), creates Settings, processes plugin management, applies settings plugins, and determines the list of projects and included builds.
2. **Configuration**: creates and configures Project objects, evaluates build.gradle(.kts), applies project plugins, and registers tasks/configurations/extensions.
3. **Execution**: constructs the requested task graph and executes the required tasks.

### 2.1. Abbreviated timeline

~~~text
Gradle invocation
       |
       v
Initialization
  settings.gradle
    pluginManagement {...}
    plugins {...}  ---> Plugin<Settings>.apply(settings)
    rootProject.name
    include(...)
       |
       v
Configuration
  root build.gradle   ---> Plugin<Project>.apply(rootProject)
  module build.gradle ---> Plugin<Project>.apply(moduleProject)
  tasks.register(...)
       |
       v
Execution
  tasks selected by CLI/task graph
  @TaskAction, doLast, compiler/Test actions
~~~

Gradle may perform lazy configuration and configuration caching; this diagram expresses **scope of responsibility** rather than promising that every task is realized in a fixed order.

### 2.2. Plugin.apply is not a task action

When a Project plugin has:

~~~java
@Override
public void apply(Project project) {
    project.getTasks().register("helloProject", GreetingTask.class);
}
~~~

**apply() runs when the plugin is applied during configuration**; it registers the task. The **@TaskAction** body runs only when Gradle decides that task is in the execution graph and not SKIPPED/UP-TO-DATE per actual logic.

Therefore, running **./gradlew help** may apply the Project plugin yet **not execute helloProject**. A plugin should not create build output files or launch external processes directly inside apply() just to simulate task execution.

### 2.3. Settings plugins act early

A Settings plugin is applied during initialization, while Gradle is deciding which projects belong to the build. Thus it is the natural place to perform:

~~~groovy
include 'app', 'domain'
~~~

or set up settings-level dependency repositories.

**A Project plugin cannot assume it is early enough to alter the list of projects**. By the time build.gradle is evaluated, the project hierarchy has already been determined.

### 2.4. Do not read Project from Settings prematurely

During the Settings phase, **settings.rootProject** is a **ProjectDescriptor** for the root project; it describes name/path/projectDir, not a Project instance with a TaskContainer.

Do not write:

~~~java
// ARCHITECTURALLY WRONG:
settings.getRootProject().getTasks().register("hello");
~~~

**ProjectDescriptor** has no getTasks() like Project. To register project tasks, create a separate Plugin<Project> and apply it in the project phase.

### 2.5. Scope is not automatically shared across included builds

Each included build has its own settings and projects. A Settings plugin applied to the including build **does not mean** it automatically applies to all included builds. To apply the same policy, distribute/apply conventions explicitly to each build.

---

## 3. Files where plugins are applied and plugins DSL syntax

### 3.1. Settings plugin in settings.gradle

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

plugins {
    id 'dev.example.settings-greeting' version '1.0.0'
}
~~~

This is an example **when the plugin is already published and has a plugin marker in the configured repository**. The plugin ID/version are examples and do not assert that this artifact exists on the Plugin Portal.

### 3.2. Project plugin in build.gradle

~~~groovy
plugins {
    id 'dev.example.project-greeting' version '1.0.0'
}
~~~

The Project plugin receives **this script's Project**, not Settings, and does not automatically cover all other projects.

### 3.3. pluginManagement must be placed at the right phase

**pluginManagement** in settings must appear early enough, before the plugins block that needs to resolve the plugin. In the local lab:

~~~groovy
pluginManagement {
    includeBuild('plugin-build')
}

plugins {
    id 'dev.example.settings-greeting'
}
~~~

Gradle becomes aware of the local plugin build right at plugin resolution. Putting **includeBuild 'plugin-build'** at the bottom of settings.gradle after **plugins { ... }** has already resolved the settings plugin can be **too late to find that plugin**.

This is why Gradle docs require **pluginManagement.includeBuild** for Settings plugins from included plugin builds.

### 3.4. pluginManagement.repositories vs. dependencyResolutionManagement.repositories

In settings:

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
~~~

These are two distinct repository groups:
- **pluginManagement.repositories** resolves plugins by plugin IDs/markers.
- **dependencyResolutionManagement.repositories** resolves project module dependencies.

Adding Maven Central only in dependencyResolutionManagement **does not guarantee** a custom Settings plugin will be found via the plugins DSL. Conversely, gradlePluginPortal is not automatically the repository for all project libraries.

### 3.5. apply plugin: ... vs. the plugins DSL

In Groovy, the legacy syntax:

~~~groovy
apply plugin: 'dev.example.project-greeting'
~~~

can apply a plugin when its implementation is already on the script classpath or resolved appropriately. However, in new projects, **plugins { id '...' }** is usually clearer and easier to manage for plugin resolution/versioning.

Similarly for settings plugins, ensure the target matches. Do not use legacy apply to work around a target mismatch error: an implementation of Plugin<Project> is still incompatible with Settings.

---

## 4. Comparison table: Project plugin vs. Settings plugin

| Question | Plugin<Project> | Plugin<Settings> |
| --- | --- | --- |
| Generic type | **Project** | **Settings** |
| apply method | **apply(Project project)** | **apply(Settings settings)** |
| Typical application site | **build.gradle(.kts)** | **settings.gradle(.kts)** |
| Primary timing | Configuration | Initialization |
| Project TaskContainer | Direct access via project.tasks | No direct TaskContainer on Settings |
| Registering JavaCompile/Test tasks | Appropriate | Not a direct responsibility |
| Creating a DSL extension | Yes, on Project | Yes, on Settings |
| include subprojects | Not primary scope | Yes, **settings.include** |
| includeBuild composite | Not primary scope | Yes, **settings.includeBuild** |
| Plugin repository policy | Typically governed by settings | Can be configured in Settings |
| Project dependency declarations | Yes, via Project | Cannot directly mutate dependencies of every project |
| Broad application across modules | Must apply plugin per Project | One Settings plugin per build |
| Auto-runs tasks during apply | No | No |
| Applied from plugin JAR | Yes | Yes |
| Can coexist in one JAR | Yes | Yes |
| Receiving wrong target type | Plugin application error | Plugin application error |

Key point: **A Settings plugin serving the whole build does not mean it directly configures every Project**. It configures Settings and Settings-owned policies/build layout. Per-Project task/dependency settings should be handled by Project plugins.

---

## 5. Lab design: two plugin IDs, two target types

We create two Java binary plugins in an included build **plugin-build**:

1. **dev.example.settings-greeting** → **SettingsGreetingPlugin implements Plugin<Settings>**.
2. **dev.example.project-greeting** → **ProjectGreetingPlugin implements Plugin<Project>**.

The Settings plugin sets an extra property named **dev.example.scope** on Settings. After applying it, settings.gradle prints the marker.

The Project plugin registers a task **helloProject** of type **GreetingTask** (DefaultTask subclass), using a Gradle Property<String> and @TaskAction to print the project path.

When run from the lab root:

~~~bash
./gradlew -q helloProject
~~~

Reliable stdout is:

~~~text
SETTINGS_PLUGIN_MARKER=settings
PROJECT_PLUGIN_OK path=:
~~~

**The two lines are output printed by the settings script and the task action**. The first line appears during initialization; the second during task execution. Conditions: the files below are created properly, Gradle Wrapper and JDK are compatible, and no other plugin adds output or fails prior to execution.

### 5.1. Complete directory structure

~~~text
gradle-plugin-scope-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── plugin-build/
    ├── settings.gradle
    ├── build.gradle
    └── src/main/java/dev/example/plugins/
        ├── GreetingTask.java
        ├── ProjectGreetingPlugin.java
        └── SettingsGreetingPlugin.java
~~~

**The Wrapper** must be generated by Gradle or obtained from a trusted source; this text does not create the JAR file manually. Java sources must be saved with matching file names and packages so the compiler can find the classes.

### 5.2. plugin-build/settings.gradle

~~~groovy
rootProject.name = 'plugin-build'
~~~

This is the **settings of the included plugin build**, separate from the consuming build's settings. It is independent and can be compiled on its own using a suitable Gradle Wrapper/Gradle installation.

### 5.3. plugin-build/build.gradle

~~~groovy
plugins {
    id 'java-gradle-plugin'
}

group = 'dev.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}

gradlePlugin {
    plugins {
        projectGreeting {
            id = 'dev.example.project-greeting'
            implementationClass =
                    'dev.example.plugins.ProjectGreetingPlugin'
        }

        settingsGreeting {
            id = 'dev.example.settings-greeting'
            implementationClass =
                    'dev.example.plugins.SettingsGreetingPlugin'
        }
    }
}
~~~

**java-gradle-plugin** is the core Gradle Plugin Development Plugin. It:
- Applies Java Library conventions for the plugin implementation.
- Adds the Gradle API dependency required to compile **Plugin**, **Project**, **Settings**, and **DefaultTask**.
- Generates plugin descriptors in the plugin JAR according to **gradlePlugin.plugins**.
- Provides **validatePlugins** and TestKit integration.
- When combined with publishing plugins, supports plugin marker publications.

You **do not** have to manually write implementation artifact coordinates or META-INF plugin descriptors in the lab. **gradlePlugin** registers both plugin IDs and their corresponding implementationClass values.

### 5.4. plugin-build/src/main/java/dev/example/plugins/GreetingTask.java

~~~java
package dev.example.plugins;

import org.gradle.api.DefaultTask;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.TaskAction;

public abstract class GreetingTask extends DefaultTask {
    @Input
    public abstract Property<String> getGreeting();

    @TaskAction
    public void sayGreeting() {
        System.out.println(getGreeting().get());
    }
}
~~~

This is valid Java 17 using a **Gradle-managed abstract Property<String>**. **@Input** informs Gradle of the task input; **@TaskAction** marks the execution method.

**GreetingTask does not need its own constructor**. Gradle generates the managed task type and provides the abstract property implementation. Setting inputs with the Provider API inside the plugin keeps configuration and execution cleanly separated.

### 5.5. plugin-build/src/main/java/dev/example/plugins/ProjectGreetingPlugin.java

~~~java
package dev.example.plugins;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class ProjectGreetingPlugin
        implements Plugin<Project> {

    @Override
    public void apply(Project project) {
        String projectPath = project.getPath();

        project.getTasks().register(
                "helloProject",
                GreetingTask.class,
                task -> {
                    task.setGroup("verification");
                    task.setDescription(
                            "Print a greeting for this Gradle Project"
                    );
                    task.getGreeting().set(
                            "PROJECT_PLUGIN_OK path=" + projectPath
                    );
                }
        );
    }
}
~~~

**projectPath** is read when the plugin applies during the configuration phase and recorded as an input string. The task action in GreetingTask only reads the Property, without accessing the Project object at execution time, which is better for the configuration cache and isolated task logic than a closure capturing Project and reading arbitrarily inside doLast.

Because the plugin is applied to the root project, **project.getPath() = ":"**. If applied to subproject :app, the path will be **:app** and the task is registered in that subproject.

### 5.6. plugin-build/src/main/java/dev/example/plugins/SettingsGreetingPlugin.java

~~~java
package dev.example.plugins;

import org.gradle.api.Plugin;
import org.gradle.api.initialization.Settings;

public final class SettingsGreetingPlugin
        implements Plugin<Settings> {

    @Override
    public void apply(Settings settings) {
        settings.getExtensions()
                .getExtraProperties()
                .set("dev.example.scope", "settings");
    }
}
~~~

**Settings extends ExtensionAware**, so it has **getExtensions()**. Here the plugin only sets a property on **Settings** to prove the target is correct. It **registers no Task** and does not assume an already-configured Project object exists.

In real projects, a Settings plugin can replace this behavior with settings-level policies, project structure, repositories, or plugin resolution via the respective APIs.

### 5.7. gradle-plugin-scope-lab/settings.gradle

~~~groovy
pluginManagement {
    includeBuild('plugin-build')
}

plugins {
    id 'dev.example.settings-greeting'
}

rootProject.name = 'gradle-plugin-scope-lab'

println 'SETTINGS_PLUGIN_MARKER=' +
        extensions.extraProperties.get('dev.example.scope')
~~~

Note the **order**:

1. **pluginManagement.includeBuild** makes plugin implementations available during plugin resolution.
2. **plugins** requests the settings plugin ID, and Gradle invokes **apply(Settings)**.
3. **rootProject.name** sets the root project name.
4. **println** reads the extra property set by the Settings plugin.

We intentionally print in the settings script instead of inside apply() to easily confirm the plugin actually affected the **Settings object**.

### 5.8. gradle-plugin-scope-lab/build.gradle

~~~groovy
plugins {
    id 'dev.example.project-greeting'
}
~~~

This is the root **Project** build script. The second plugin ID receives the Project target and registers the **helloProject** task. No extra buildscript classpath or version is needed when the local plugin build has been included via pluginManagement.

### 5.9. Running the lab on Linux/macOS

~~~bash
./gradlew -q helloProject
~~~

Stdout:

~~~text
SETTINGS_PLUGIN_MARKER=settings
PROJECT_PLUGIN_OK path=:
~~~

Running only **help**:

~~~bash
./gradlew -q help
~~~

Lab-printed stdout:

~~~text
SETTINGS_PLUGIN_MARKER=settings
~~~

**helloProject does not run automatically when invoking help**. The Settings plugin still applies on every normal configuration invocation; tasks registered by the Project plugin are not always selected for execution.

### 5.10. Running the lab on Windows PowerShell

~~~powershell
.\gradlew.bat -q helloProject
.\gradlew.bat -q help
~~~

Both commands use the same Gradle scripts and Java code. If it reports Java 17 toolchain not found, check:

~~~powershell
.\gradlew.bat -q javaToolchains
~~~

**Note:** in a build without the javaToolchains task from the Java toolchain configuration plugin, the command may vary by Gradle; the common approach noted in Gradle docs is **./gradlew -q javaToolchains** when toolchain tooling is applied. If the task does not exist, use **java -version**, **./gradlew --version**, and check JDK installations in Gradle settings.

### 5.11. Inspecting tasks and plugin metadata

~~~bash
./gradlew tasks --all
./gradlew :plugin-build:validatePlugins
./gradlew :plugin-build:pluginDescriptors
./gradlew :plugin-build:jar
~~~

**plugin-build** is an included plugin build, so from the composite root you can invoke its tasks via build-tree paths. The build path name depends on the included build identity; the lab uses plugin-build.

The plugin JAR may contain descriptors like:

~~~text
META-INF/gradle-plugins/dev.example.project-greeting.properties
META-INF/gradle-plugins/dev.example.settings-greeting.properties
~~~

Descriptors map a plugin ID to its implementationClass. That metadata enables Gradle to invoke the right class when the plugin is applied.

### 5.12. Minimal Java 17 code to understand type safety outside Gradle

This is a **standalone Java program**, requiring no Gradle API, illustrating generic Plugin<T> using a custom interface with a different name:

File **ScopeDemo.java**:

~~~java
public final class ScopeDemo {
    interface Action<T> {
        void apply(T target);
    }

    static final class ProjectScope {
        String name() {
            return "project";
        }
    }

    static final class SettingsScope {
        String name() {
            return "settings";
        }
    }

    public static void main(String[] args) {
        Action<ProjectScope> projectAction =
                target -> System.out.println(
                        "PROJECT " + target.name()
                );

        Action<SettingsScope> settingsAction =
                target -> System.out.println(
                        "SETTINGS " + target.name()
                );

        projectAction.apply(new ProjectScope());
        settingsAction.apply(new SettingsScope());
    }
}
~~~

Compile/run:

~~~bash
javac --release 17 ScopeDemo.java
java ScopeDemo
~~~

Exact stdout:

~~~text
PROJECT project
SETTINGS settings
~~~

This is **not a Gradle plugin implementation**; it only illustrates the type parameter. You cannot pass SettingsScope to projectAction at compile time when using proper types, for the same reason you should choose the right Plugin<Project> or Plugin<Settings>.

---

## 6. Why can a single JAR contain two plugins?

Gradle **plugin artifact** and **plugin application** are two concepts:

- Artifact: the JAR containing classes, plugin descriptors, and resources.
- Plugin ID: the logical identifier consumers request.
- Implementation class: the class implementing a specific Plugin<T>.
- Application target: the real object Gradle passes into apply().

In the lab:

~~~text
plugin-build.jar
  ├── dev/example/plugins/GreetingTask.class
  ├── dev/example/plugins/ProjectGreetingPlugin.class
  ├── dev/example/plugins/SettingsGreetingPlugin.class
  └── META-INF/gradle-plugins/
       ├── dev.example.project-greeting.properties
       └── dev.example.settings-greeting.properties
~~~

**One JAR** but **two IDs**:

| ID | Implementation | Target |
| --- | --- | --- |
| dev.example.project-greeting | ProjectGreetingPlugin | Project |
| dev.example.settings-greeting | SettingsGreetingPlugin | Settings |

When settings.gradle requests settings-greeting, Gradle does not automatically run project-greeting even though they share the same JAR. To use both, apply them explicitly in their proper script contexts.

### 6.1. Why not use a single Plugin<Object> for both?

You might try writing one plugin taking **Object** and checking instanceof Settings/Project. However, this approach:
- Loses explicit target typing and IDE/static type safety.
- Increases branching logic across two different lifecycles.
- Easily calls APIs when a target is not ready.
- Makes the plugin contract confusing for users.
- Makes functional tests and error messages harder to write.

When two scopes are genuinely needed, **two plugin implementation classes** can share internal utility classes while preserving accurate target types.

### 6.2. Can one class implement both Plugin<Project> and Plugin<Settings>?

Java does not let a class directly implement two different instantiations of the same generic interface straightforwardly due to **type erasure** and conflicting inherited interfaces. Do not work around this with raw Plugin or reflection just to use a single plugin ID. Separate classes by purpose.

### 6.3. Distinguishing plugin ID and class name

~~~groovy
gradlePlugin {
    plugins {
        settingsGreeting {
            id = 'dev.example.settings-greeting'
            implementationClass =
                    'dev.example.plugins.SettingsGreetingPlugin'
        }
    }
}
~~~

**settingsGreeting** is the entry name in the gradlePlugin.plugins container. **dev.example.settings-greeting** is the ID consumers apply. **dev.example.plugins.SettingsGreetingPlugin** is the fully qualified Java class name that must exist in the compiled artifact. Do not swap the three concepts.

---

## 7. Wrong-target application and common errors

### 7.1. Wrong: Project plugin in settings.gradle

~~~groovy
plugins {
    id 'dev.example.project-greeting'
}
~~~

If placed in **settings.gradle**, the plugin implementation expects **Plugin<Project>**, but Gradle supplies **Settings**. The result is a **plugin application failure**; the message may surface as ClassCastException or a corresponding target-type error depending on the Gradle version.

**Do not fix this by adding project('...') in settings.** Move the plugin ID to the **build.gradle** of the Project that needs it.

### 7.2. Wrong: Settings plugin in build.gradle

~~~groovy
plugins {
    id 'dev.example.settings-greeting'
}
~~~

If placed in **build.gradle**, Gradle applies it to **Project**, yet the implementation requires **Settings**. Move it to settings.gradle, or create a separate Project plugin if the work truly belongs to a Project.

### 7.3. Wrong: Using apply to solve a target mismatch

~~~groovy
apply plugin: 'dev.example.settings-greeting'
~~~

placed in build.gradle still applies to Project. **apply plugin:** is not a command to coerce the target into Settings.

### 7.4. Wrong: Project plugin trying to include a subproject late

~~~java
// Incorrect scope concept:
public void apply(Project project) {
    // There is no project.include(...) like Settings.
}
~~~

Use a Settings plugin or settings.gradle itself to call **include(...)** when defining the build layout. Do not use cross-project callbacks to try to alter structure after projects have been created.

### 7.5. Wrong: Settings plugin trying to register tasks directly

~~~java
// Invalid:
settings.getTasks().register("hello");
~~~

Settings does not provide a Project **TaskContainer** like that. Create a Project plugin for tasks.

### 7.6. Wrong: valid plugin class, but descriptor declares the wrong implementation

If **settingsGreeting** points to **ProjectGreetingPlugin**, settings application will receive the wrong target. Hence test the whole chain **plugin ID → implementation class → target type**. A plugin class compiling does not guarantee runtime application is right.

---

## 8. A Project plugin is scoped only to the Project it is applied to

### 8.1. Root project does not mean every subproject

Root settings:

~~~groovy
rootProject.name = 'company-app'
include 'api', 'service'
~~~

Root build.gradle:

~~~groovy
plugins {
    id 'dev.example.project-greeting'
}
~~~

This registers **:helloProject** on the root, **without automatically creating :api:helloProject** and **:service:helloProject**.

If you want **api** to also have the task, apply the plugin in **api/build.gradle**:

~~~groovy
plugins {
    id 'dev.example.project-greeting'
}
~~~

### 8.2. A convention plugin can be applied per module

In multi-module builds, a clear approach is declaring the plugin ID in each corresponding module's build.gradle. If Java rules are also desired, Plugin<Project> can do:

~~~java
@Override
public void apply(Project project) {
    project.getPluginManager().apply("java-library");
    // Configure Java conventions in this Project.
}
~~~

This is only a fragment, not a standalone Java source file. It shows a **Project plugin** can apply the core Java plugin for its own Project.

There is no need for the root to use **subprojects { ... }** to spray plugins everywhere if each module has an explicit build.gradle. Cross-configuration patterns can make configuration cache/isolated projects harder to handle.

### 8.3. When you want it applied across every project

Options include:
- Each project declares its convention plugin ID.
- Convention plugins are packaged in an included build `build-logic`.
- Repository scaffolding/module generators produce consistent build scripts.

Choose an appropriate **opt-in/ownership** approach. Do not claim a Plugin<Settings> is the solution to automatically add all Java tasks to every project; a Settings plugin does not manage TaskContainer directly.

### 8.4. Plugin.apply does not automatically run subproject tasks

Even when applied to three projects, the **helloProject** task is registered in three separate TaskContainers. Running **./gradlew :api:helloProject** executes only `:api`'s task. For root **:helloProject**, Gradle runs only the root task unless the task graph is configured to depend on the other tasks.

### 8.5. Configuration avoidance

Prefer:

~~~java
project.getTasks().register(
        "helloProject",
        GreetingTask.class,
        task -> task.getGreeting().set("Hello")
);
~~~

over eager **create(...)** and configuring every task up front. **tasks.register** returns a TaskProvider; the task is realized when needed. This is a good habit for plugin performance, especially in multi-project builds.

---

## 9. Settings plugins are for managing structure and policies

### 9.1. Including projects based on configuration

Example of a Settings plugin adding a module whose source directory already exists:

~~~java
@Override
public void apply(Settings settings) {
    settings.include("shared");
}
~~~

This is a conceptual fragment; run it only when the **shared/** directory actually exists and has valid configuration. It illustrates work suited to the Settings target.

**Do not** do this in a Project plugin and expect the build layout to change.

### 9.2. Settings.getRootProject is a ProjectDescriptor

Example:

~~~java
settings.getRootProject().setName("company-platform");
~~~

This configures the root project descriptor's name; it is not equivalent to **Project.setName** on an already-configured Project. Settings manages the project hierarchy before Project objects are configured.

### 9.3. Repository policy in Settings

In **settings.gradle**:

~~~groovy
dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
~~~

Similarly, a Settings plugin can use the typed Settings API to set repository policies and rules at the right time. In organizations with dependency governance, policies should be centralized and reviewed.

**Distinction:** pluginManagement repositories resolve plugin implementations; dependencyResolutionManagement repositories resolve project module dependencies.

### 9.4. Do not force pluginManagement too late

Plugin resolution must know repositories/versions/build-logic early enough. A Settings plugin that has already been resolved cannot "go back in time" to help itself be found via a repository configured at the end of settings.

For a local plugin used in the settings script itself, the clearest pattern is:

~~~groovy
pluginManagement {
    includeBuild('plugin-build')
}

plugins {
    id 'dev.example.settings-greeting'
}
~~~

### 9.5. Performance considerations of early build logic

A Settings plugin build must be ready before Settings is evaluated. Packing all heavy Project convention plugins into the same included build used for Settings forces Gradle to prepare much more build logic very early. Gradle best practices recommend considering **a minimal included build for Settings plugins**, separate from complex project convention plugins if performance impact is significant.

The lab bundles both plugins together for ease of learning, whereas large repositories may choose:

~~~text
build-logic-settings/    # Plugin<Settings>, small and initialized early
build-logic-projects/    # Plugin<Project> / convention plugins
~~~

This is an architectural recommendation based on need, not a requirement that every build split in two.

---

## 10. Binary plugins, precompiled script plugins, and script plugins

### 10.1. Binary plugin in Java

The lab uses Java classes:

~~~java
public final class ProjectGreetingPlugin
        implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        // ...
    }
}
~~~

Advantages:
- Explicit target type.
- Compiler verifies API usage.
- Can be packaged into a JAR/published.
- Convenient for unit/functional tests.
- Suitable for build logic with complex processing.

### 10.2. Precompiled script plugin

Gradle supports precompiled script plugins in **buildSrc** or an included build. The file suffix determines the target:

| Precompiled script file | Plugin scope |
| --- | --- |
| **name.gradle(.kts)** | Project plugin |
| **name.settings.gradle(.kts)** | Settings plugin |
| **name.init.gradle(.kts)** | Gradle/init plugin |

Example Kotlin DSL files:

~~~text
src/main/kotlin/company-java.gradle.kts
src/main/kotlin/company-settings.settings.gradle.kts
~~~

They must reside in a plugin build configured with the appropriate precompiled scripts development plugin. **The file suffix matters**: a **company-java.gradle.kts** file does not become a Settings plugin merely because you put its ID into settings.plugins.

Generated plugin IDs also depend on package/name conventions; consult Gradle documentation for the exact plugin build version when using precompiled script plugins.

### 10.3. Script plugin

Simple script plugins can use **apply from:**:

~~~groovy
apply from: 'gradle/legacy-conventions.gradle'
~~~

However, they are generally harder to reuse/test/control APIs for. Gradle docs encourage using precompiled script or binary plugins for production build logic. Script plugins are not a workaround for target type mismatches.

### 10.4. Choosing by complexity

| Need | Suitable option |
| --- | --- |
| Short experimental configuration snippet | Inline script in build/settings |
| Repeated set of Java conventions across modules | Precompiled Project convention plugin |
| Shared build initialization/repository policy | Precompiled Settings plugin or Plugin<Settings> |
| Complex Java logic, custom task types | Binary Plugin<Project> |
| Special settings structure, plugin resolution logic | Binary Plugin<Settings> |
| Machine-wide tooling, init scripts | Plugin<Gradle> when truly needed |

Do not try to force everything into **Plugin<Settings>** just to "apply once for the whole build." A Plugin<Project> intentionally applied to each module is usually a cleaner design.

---

## 11. Adding configurability with an extension in the right scope

### 11.1. Project extension

A Project plugin can register an extension:

~~~java
project.getExtensions().create(
        "greeting",
        GreetingExtension.class
);
~~~

Consumers then configure:

~~~groovy
greeting {
    // Properties of the Project extension.
}
~~~

This is a fragment; to be runnable it requires a **GreetingExtension** class with appropriate managed properties. If a task uses that configuration, the task should read a **Provider** rather than an arbitrary value at execution time.

### 11.2. Settings extension

A Settings plugin also has **settings.getExtensions()**. The extension is added to the **Settings object**, so users configure it in **settings.gradle**, not **build.gradle**:

~~~groovy
settingsGreetingPolicy {
    // Configure the extension if the Settings plugin exposes it.
}
~~~

The snippet above illustrates where configuration goes, not part of the lab since the lab only sets an ExtraProperty marker instead of defining settingsGreetingPolicy.

### 11.3. Identical extension names do not share state

If both Settings and Project have an extension named **greeting**, they are still two distinct objects on two different plugin targets. A value set on the Settings extension does not automatically appear in the Project extension.

If project build logic needs a policy established in Settings, design a clear contract or appropriate convention distribution rather than implicitly reading Settings.extraProperties from Project task actions.

### 11.4. Provider API

On the Task:

~~~java
@Input
public abstract Property<String> getGreeting();
~~~

and in the plugin:

~~~java
task.getGreeting().set("PROJECT_PLUGIN_OK path=" + projectPath);
~~~

This is an explicit way to represent an input that Gradle can snapshot to support up-to-date checks/configuration cache. Do not store global mutable static settings and read them from TaskAction if you want isolated/reproducible builds.

---

## 12. Publishing and plugin marker artifacts

### 12.1. Plugin ID and binary coordinates

With the plugins DSL, Gradle can look up a **plugin marker artifact** by convention:

~~~text
plugin.id : plugin.id.gradle.plugin : plugin.version
~~~

The marker artifact directs Gradle to the implementation artifact. **java-gradle-plugin** automatically generates descriptors and helps configure marker publications when appropriate publishing plugins are applied.

In the lab, **pluginManagement.includeBuild('plugin-build')** uses the plugin implementation from the local included build. You do not need to publish a marker to a remote repository.

### 12.2. When publishing to a Maven repository

In `plugin-build/build.gradle`, you can add the plugin:

~~~groovy
plugins {
    id 'java-gradle-plugin'
    id 'maven-publish'
}
~~~

And configure:

~~~groovy
publishing {
    repositories {
        maven {
            url = layout.buildDirectory.dir('published-repo')
        }
    }
}
~~~

This is a **fragment** to be combined with the full gradlePlugin/group/version from the lab. It lets you publish metadata to a local repository for verification. It does not upload to the Plugin Portal; publishing to the Portal requires the corresponding plugin/configuration/credentials and review process.

### 12.3. What happens if the plugin marker is missing?

If you manually publish only the implementation JAR without a marker for the ID, consumers using **plugins { id ... version ... }** may fail to resolve by plugin ID. The fix is to publish markers via java-gradle-plugin/maven-publish or configure **pluginManagement.resolutionStrategy** deliberately when justified.

Do not change the target type to cure a missing marker. These are two separate errors: plugin resolution and plugin application.

### 12.4. Versions in a local included build

When applying a local plugin via **includeBuild inside pluginManagement**, plugin IDs are found in the included build without needing a version in the consumer plugins block:

~~~groovy
plugins {
    id 'dev.example.settings-greeting'
}
~~~

If the plugin is published to a repository, users normally pin a version:

~~~groovy
plugins {
    id 'dev.example.settings-greeting' version '1.0.0'
}
~~~

This example version only illustrates syntax and does not imply a public plugin exists. In production, use a plugin version catalog/policy or pluginManagement versions per team standards.

---

## 13. Functional testing with Gradle TestKit

Ideally, a plugin needs tests that do not merely check that apply() returns, but actually run a real Gradle build to verify the right target and plugin resolution.

### 13.1. Why is TestKit needed?

**ProjectBuilder** can assist with some configuration-level tests but does not simulate a full real-world Gradle build. **Gradle TestKit**'s **GradleRunner** executes a real build in a temporary directory, capable of:

- Creating settings.gradle and build.gradle fixtures.
- Applying the Settings plugin in the Settings phase.
- Applying the Project plugin in the Project phase.
- Running helloProject.
- Asserting exact output and task results.
- Verifying that wrong-target application produces a proper build failure.

### 13.2. Adding JUnit Jupiter for plugin-build tests

In **plugin-build/build.gradle**, add:

~~~groovy
repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

**java-gradle-plugin** automatically adds the TestKit dependency for the default test source set; the JUnit framework still needs to be declared. This fragment must be inserted into the lab's plugin-build/build.gradle file, not used as a standalone file.

### 13.3. Full Java 17 test: PluginScopeFunctionalTest.java

Create **plugin-build/src/test/java/dev/example/plugins/PluginScopeFunctionalTest.java**:

~~~java
package dev.example.plugins;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertTrue;

public final class PluginScopeFunctionalTest {
    @TempDir
    Path projectDirectory;

    @Test
    void settingsAndProjectPluginsApplyToCorrectTargets()
            throws IOException {

        Files.writeString(
                projectDirectory.resolve("settings.gradle"),
                "plugins { id 'dev.example.settings-greeting' }\n" +
                "rootProject.name = 'test-consumer'\n" +
                "println 'SETTINGS_PLUGIN_MARKER=' + " +
                "extensions.extraProperties.get('dev.example.scope')\n",
                StandardCharsets.UTF_8
        );

        Files.writeString(
                projectDirectory.resolve("build.gradle"),
                "plugins { id 'dev.example.project-greeting' }\n",
                StandardCharsets.UTF_8
        );

        BuildResult result = GradleRunner.create()
                .withProjectDir(projectDirectory.toFile())
                .withArguments("--quiet", "helloProject")
                .withPluginClasspath()
                .build();

        assertTrue(
                result.getOutput()
                        .contains("SETTINGS_PLUGIN_MARKER=settings")
        );
        assertTrue(
                result.getOutput()
                        .contains("PROJECT_PLUGIN_OK path=:")
        );
    }
}
~~~

**Why is this runnable?**
- JUnit Jupiter is declared in testImplementation.
- Gradle TestKit classpath is integrated by the Plugin Development Plugin.
- **withPluginClasspath()** adds the plugin under test to the fixture build.
- Fixture settings.gradle applies the Settings plugin properly.
- Fixture build.gradle applies the Project plugin properly.
- The **helloProject** task prints the marker from the Java task class.
- The test checks the markers without depending on the full Gradle console logs.

**Note:** GradleRunner is a separate build executed via the Gradle Tooling API. It does not automatically use the settings.gradle of plugin-build or the root composite lab. With TestKit's automatic classpath injection, the fixture applies plugins using the plugins DSL as shown. If the plugin under test has a compileOnly dependency on an external plugin's API, the TestKit classpath may lack it; in that case, set up a test fixture repository/publishing per docs.

### 13.4. Running the test

Linux/macOS, from the lab root:

~~~bash
./gradlew :plugin-build:test
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :plugin-build:test
~~~

**Expected result:** The Gradle TestKit test passes without assertion failure, and the :plugin-build:test task succeeds. The Test task may write XML/HTML reports in plugin-build/build/reports/tests/test/ depending on the Gradle version.

### 13.5. Testing the wrong-target case

An additional functional test can create a fixture:

~~~groovy
// settings.gradle - INTENTIONALLY WRONG:
plugins {
    id 'dev.example.project-greeting'
}
~~~

and call **GradleRunner.buildAndFail()** to confirm plugin application fails. Similarly, apply the settings plugin in build.gradle to verify the wrong-target error. Do not assert the verbatim stacktrace because messages can change across Gradle versions; assert indicators of the target error and plugin ID/class where possible.

### 13.6. Checking validatePlugins

~~~bash
./gradlew :plugin-build:validatePlugins
~~~

This task checks task property annotations/Gradle API patterns such as **@Input**, **@OutputFile**, and **@Internal** as appropriate. **validatePlugins PASS does not replace TestKit**: a plugin descriptor may be valid while users still apply it to the wrong target.

### 13.7. Separating test fixtures between the two scopes

For large plugin projects, create two groups of tests:
- **SettingsPluginFunctionalTest**: settings.gradle fixtures, include/repository policies, plugin resolution.
- **ProjectPluginFunctionalTest**: build.gradle fixtures, task registration, Provider inputs, Java task graph.

Each group tests the exact lifecycle it owns. A single test running everything can mask bugs due to accidentally preconfigured fixtures.

---

## 14. Real-world architectural scenarios

### 14.1. Setting a default Java toolchain for a module

**Plugin<Project>** is suitable:

~~~java
@Override
public void apply(Project project) {
    project.getPluginManager().apply("java");
    // Configure this Project's JavaPluginExtension.
}
~~~

This fragment shows the plugin applying the Java plugin itself and configuring the Project's toolchain/compile tasks. It does not fit Plugin<Settings> because Settings is not a Project target and does not have every subproject's JavaPluginExtension.

### 14.2. Automatically including modules by repository layout

**Plugin<Settings>** is suitable:

~~~java
@Override
public void apply(Settings settings) {
    settings.include("app", "shared");
}
~~~

The corresponding project directories must exist. If the repository layout changes, the Settings plugin must manage project descriptors transparently. Do not perform uncontrolled filesystem scanning that alters the build layout without the team's knowledge.

### 14.3. Centralizing repository policy

**Plugin<Settings>** is suitable for configuring dependencyResolutionManagement, pluginManagement, or repositoriesMode via the Settings API and organizational policy.

A Project plugin can configure a Project's repositories, but it cannot completely replace initialization-time repository policy, especially when the team uses FAIL_ON_PROJECT_REPOS to prevent scattered repository declarations.

### 14.4. Creating a dependency architecture check task

**Plugin<Project>** can register a custom verification task, obtain project dependency metadata via providers/tasks when needed, and wire into the check lifecycle if the Java/base plugin is present. A Settings plugin can select which projects appear, but task logic should reside in a Project plugin.

### 14.5. Configuring a composite build

**Settings** has the includeBuild and pluginManagement.includeBuild APIs. A Plugin<Project> in app/build.gradle is not appropriate for "adding an included build now and then resolving plugins in settings."

### 14.6. Build scans and enterprise policies

Plugins used for build-wide tooling may target Settings or Gradle depending on the API and phase to hook, rather than automatically being Project plugins. Read the actual plugin interface instead of guessing solely from names like "enterprise" or "build".

### 14.7. A plugin needing both settings and project behavior

A good design can use **two IDs**:
- **company.settings-policy**: Plugin<Settings>, sets repositories/project include policy.
- **company.java-conventions**: Plugin<Project>, sets Java toolchain, tasks, and dependencies.

Both can be published together or separately, but consumers must apply each in the proper place. Do not try to make Plugin<Settings> invoke Project tasks directly at initialization.

---

## 15. Equivalent Kotlin DSL usage

Java implementation classes **do not change** when the consuming build switches from Groovy to Kotlin DSL. Only the syntax of the Gradle script files changes.

### 15.1. plugin-build/build.gradle.kts

~~~kotlin
plugins {
    id("java-gradle-plugin")
}

group = "dev.example"
version = "1.0.0"

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 17
    options.encoding = "UTF-8"
}

gradlePlugin {
    plugins {
        create("projectGreeting") {
            id = "dev.example.project-greeting"
            implementationClass =
                "dev.example.plugins.ProjectGreetingPlugin"
        }

        create("settingsGreeting") {
            id = "dev.example.settings-greeting"
            implementationClass =
                "dev.example.plugins.SettingsGreetingPlugin"
        }
    }
}
~~~

### 15.2. Consumer settings.gradle.kts

~~~kotlin
pluginManagement {
    includeBuild("plugin-build")
}

plugins {
    id("dev.example.settings-greeting")
}

rootProject.name = "gradle-plugin-scope-lab"

println(
    "SETTINGS_PLUGIN_MARKER=" +
        extensions.extraProperties.get("dev.example.scope")
)
~~~

### 15.3. Consumer build.gradle.kts

~~~kotlin
plugins {
    id("dev.example.project-greeting")
}
~~~

Run command:

~~~bash
./gradlew -q helloProject
~~~

Stdout matches the Groovy lab:

~~~text
SETTINGS_PLUGIN_MARKER=settings
PROJECT_PLUGIN_OK path=:
~~~

### 15.4. Kotlin with subprojects

In **api/build.gradle.kts**:

~~~kotlin
plugins {
    id("dev.example.project-greeting")
}
~~~

The task's project path is **:api** if settings included api; when running:

~~~bash
./gradlew -q :api:helloProject
~~~

Task line:

~~~text
PROJECT_PLUGIN_OK path=:api
~~~

If settings still has the println marker, the console also prints SETTINGS_PLUGIN_MARKER=settings beforehand; this is an extended variant, not the basic file layout of section 5.

### 15.5. Kotlin plugin scope does not change

The syntax:

~~~kotlin
plugins {
    id("dev.example.settings-greeting")
}
~~~

**is still wrong** if placed in build.gradle.kts. The Kotlin DSL provides type-safe accessors, yet the plugin application target is determined by the script context, not by string id syntax.

---

## 16. Configuration cache and performance

### 16.1. Avoid heavy work inside apply()

Avoid:
- Writing output files into buildDirectory during apply.
- Running the Java compiler or external processes during apply.
- Traversing the entire file tree and loading contents into global mutable state.
- Making network connections whenever the plugin is applied.
- Eagerly configuring thousands of tasks needlessly.

Instead, register tasks/Providers during configuration, letting task actions perform the work when selected by Gradle.

### 16.2. Task type with Property and @Input

The lab uses:

~~~java
@Input
public abstract Property<String> getGreeting();
~~~

and:

~~~java
@TaskAction
public void sayGreeting() {
    System.out.println(getGreeting().get());
}
~~~

TaskAction reads a Gradle-managed Property instead of reading the mutable Project model. This pattern is far more compatible with the configuration cache than a doLast closure capturing Project/Gradle. To make task outputs cacheable, you must declare output properties and ensure reproducibility, rather than assuming @Input alone makes a task auto-cacheable.

### 16.3. Project plugin only registers necessary tasks

~~~java
project.getTasks().register("helloProject", GreetingTask.class, ...);
~~~

**register** is a lazy API. Do not call **get()** or **tasks.all** early just to ensure a task appears in the list. With many modules, eager configuration can slow down the configuration phase.

### 16.4. Keep Settings plugins minimal

Settings plugins run very early. A Settings plugin depending on many heavy project convention plugins can increase startup/build logic overhead. Split out a minimal settings plugin build when needed and measure performance using a profiler/build scans per policy.

### 16.5. Do not access rootProject mutable model from TaskAction

In the Project plugin, read **project.getPath()** inside apply and set it as an input as in the lab. Do not do:

~~~java
// ANTI-PATTERN - illustrative only:
task.doLast(t ->
        System.out.println(project.getPath())
);
~~~

when the goal is an isolated, configuration-cacheable task; this captures Project in the execution action and easily violates configuration cache requirements.

### 16.6. Plugin.apply invoked multiple times?

Gradle's PluginManager normally avoids re-applying the same plugin ID to the same target once applied. However, **each Project** is a separate target; a plugin may run apply for :api and :service separately. Do not use a static flag to block other Projects from using the plugin.

### 16.7. Cross-configuration and isolated projects

Modern Gradle moves toward project isolation, avoiding code in a root Plugin<Project> that directly mutates other Project objects in unsupported ways. Use convention plugins applied per project and APIs with clear lifecycles.

A Settings plugin owns build layout/policies, not a series of uncontrolled Project object mutations.

---

## 17. Security, publishing, and version compatibility

### 17.1. A plugin is executable code within the build

A custom plugin can register tasks, read environment/repositories, alter compiler flags, and execute code inside the build process. **Plugin resolution is not a security sandbox**.

Only include trusted plugin builds, review sources/commits, and pin plugin versions when fetched externally. Never print secrets to stdout from settings or project plugins.

### 17.2. Settings plugins have wide blast radius

A Settings plugin can alter:
- Included modules.
- Repositories and resolution rules.
- Plugin resolution policies.
- Build cache/settings governance (when using appropriate APIs).

Mistakes in a Settings plugin can prevent the entire build from configuring, unlike a Project plugin that only breaks the module where it is applied. Thus settings plugins need tests for clean setups and recovery.

### 17.3. Plugin binary compatibility with the Gradle API

A plugin compiled against an old Gradle API version may call APIs deprecated/removed in newer Gradle. A plugin compiled to Java 21 bytecode will not run if the Gradle daemon runs on Java 17.

Use the Gradle Wrapper, a compatibility matrix, Java toolchain/release policy, and a TestKit matrix if the organization supports multiple Gradle versions.

### 17.4. Plugin IDs must be unique

A plugin ID is a contract for consumers. Avoid ambiguous names or collisions with core plugins. Use an organizational namespace, such as **dev.example.settings-greeting** and **dev.example.project-greeting** in the lab.

If you change `implementationClass`, keeping the plugin ID can be an internal change; however, changing the target type from Project to Settings under the same ID is usually a **breaking change** because users must move where the plugin is applied.

### 17.5. Publishing is not automatic from declaring gradlePlugin

The **gradlePlugin.plugins** block generates metadata/descriptors and publication support. It does not automatically push the JAR to the Plugin Portal or a Maven registry. Publishing requires the appropriate plugin, repository, credentials, and task invocation, such as **publish** or **publishPlugins** depending on the chosen mechanism.

---

## 18. Troubleshooting typical errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| **Plugin not found** in settings | `pluginManagement` missing `includeBuild` or repo/marker | Put `includeBuild` inside `pluginManagement`, check plugin ID |
| **Plugin not found** in build.gradle | Plugin build not resolved/published | Check `pluginManagement` and marker/version |
| **Failed to apply plugin** with target mismatch | `Plugin<Project>` applied to `Settings` or vice versa | Apply to the right script target |
| **ClassCastException** in apply | Implementation type mismatches target | Check `Plugin<T>` and `gradlePlugin.implementationClass` |
| **UnknownPluginException** | Wrong plugin ID or missing marker | Check `gradlePlugin.plugins` IDs and repositories |
| **ClassNotFoundException implementationClass** | Wrong package/class or descriptor | Check Java source file path and `pluginDescriptors`/JAR |
| Settings extra property not found | Settings plugin not applied or wrong key | Check `plugins` block in settings and property key |
| Task **helloProject** does not exist | Project plugin not applied to the target Project | Check `build.gradle` in the right module |
| Task exists only on root, missing on subprojects | Project scope does not propagate automatically | Apply plugin in each subproject |
| Settings plugin does not create helloProject | Settings has no `TaskContainer` like Project | Split out a Project plugin |
| Project plugin does not create new module | Including projects belongs to Settings phase | Use `Settings.include` in a settings plugin |
| **pluginManagement not first** | Logic/blocks appear before `pluginManagement` | Move `pluginManagement` to the top of settings |
| Settings plugin `includeBuild` too late | `includeBuild` placed outside `pluginManagement` | Move inside `pluginManagement` |
| Plugin class builds but apply fails | `gradlePlugin` entry points to wrong target class | Fix `implementationClass` mapping |
| JDK toolchain missing | Plugin build requires Java 17 but machine lacks it | Install JDK or configure appropriate provisioning |
| Java class file version error | Java bytecode newer than JVM running Gradle | Align release/JDK per compatibility matrix |
| `validatePlugins` PASSES but runtime fails | Validation does not test target application | Add TestKit functional tests |
| TestKit Plugin not found | Missing `withPluginClasspath` or manifest | Use `java-gradle-plugin` and `withPluginClasspath` |
| TestKit JUnit error | JUnit Jupiter engine/launcher not declared | Add dependencies and `useJUnitPlatform` |
| TestKit `compileOnly` plugin API missing | Plugin TestKit classpath lacks external plugin | Use publication/repository fixture per docs |
| Project plugin calls Project in TaskAction, config cache fails | Task action captures mutable Project | Use Property inputs/Providers and custom Task type |
| Settings policy does not affect included build | Included builds have independent settings | Apply policy per build or share a settings plugin |
| Settings plugin too slow | Early build logic is too heavy | Split out a minimal settings plugin build |
| Plugin ID present but task does not run on `help` | `apply` registers the task rather than executing it | Invoke task `helloProject` |
| `build.gradle` plugins block places `settings-greeting` | Wrong application target | Move to `settings.gradle` |
| `settings.gradle` plugins block places `project-greeting` | Wrong application target | Move to `build.gradle` |

### 18.1. Useful debugging commands

~~~bash
./gradlew projects
./gradlew tasks --all
./gradlew help --task helloProject
./gradlew -q helloProject
./gradlew :plugin-build:pluginDescriptors
./gradlew :plugin-build:validatePlugins
./gradlew :plugin-build:jar
./gradlew :plugin-build:test
~~~

**projects** shows the build structure, **tasks --all** shows registered tasks, **pluginDescriptors** verifies plugin ID mapping, **validatePlugins** checks metadata/task property annotations, and **test** runs TestKit if JUnit tests were added.

### 18.2. Distinguishing failure stages

- **Plugin resolution failure**: unable to locate plugin ID/version/implementation artifact.
- **Plugin application failure**: located, but wrong apply target or code inside `apply` throws an exception.
- **Project configuration failure**: plugin applied, but task/configuration setup failed.
- **Task execution failure**: plugin configured validly, task action fails during execution.
- **Functional test failure**: fixture/GradleRunner/assertions are wrong, or the plugin truly misbehaves.

Stratifying errors prevents wrong fixes: a project plugin not running its task is not because the Settings plugin auto-received the wrong type; a missing plugin marker is not because a Java task lacks `@TaskAction`.

---

## 19. Self-check exercises with answers

### Exercise 1 — What does Plugin<Project> receive?

**Answer:** receives a **Project** via `apply(Project project)`, used to configure tasks, configurations, and conventions of that Project.

### Exercise 2 — What does Plugin<Settings> receive?

**Answer:** receives **Settings** via `apply(Settings settings)`, used to configure build layout, include subprojects, and Settings-owned repository/plugin policies.

### Exercise 3 — Does Plugin<Project> at root auto-apply to :api?

**Answer:** no. The plugin must be applied to **:api** or via intentional convention application in the proper scope.

### Exercise 4 — Why can't a Settings plugin call settings.getTasks()?

**Answer:** Settings has no TaskContainer like Project. Task creation belongs to the Project/Task API; split out a Project plugin.

### Exercise 5 — What is settings.rootProject?

**Answer:** A ProjectDescriptor, not a fully configured Project object.

### Exercise 6 — When is Plugin.apply called?

**Answer:** when the plugin is applied to its target in the corresponding phase; Project plugins normally in configuration, Settings plugins in initialization. It does not wait for a task to be selected.

### Exercise 7 — When does @TaskAction run?

**Answer:** in the execution phase when the task is in the graph and needs to execute. It is not synonymous with `apply()`.

### Exercise 8 — Can two plugins share the same JAR with different targets?

**Answer:** yes. Register two different plugin IDs/`implementationClass` entries in `gradlePlugin.plugins`. Each ID is applied separately to its matching target.

### Exercise 9 — Is the plugin ID derived from the Java class name?

**Answer:** not necessarily. The plugin ID is the `id` value in the `gradlePlugin` entry, `implementationClass` is the Java fully qualified name, and the container registration name is also distinct.

### Exercise 10 — When is pluginManagement.includeBuild used?

**Answer:** when a plugin needs to be resolved early enough from a local included plugin build, especially a Settings plugin applied inside `settings.gradle` itself.

### Exercise 11 — Where is the Settings plugin from plugin-build applied?

**Answer:** in the `settings.gradle(.kts)` plugins block, not in the root `build.gradle`.

### Exercise 12 — Where is a Project plugin applied?

**Answer:** the `build.gradle(.kts)` of the corresponding Project.

### Exercise 13 — Adding `apply plugin` in build.gradle to use a Settings plugin?

**Answer:** does not solve the target mismatch; the build script still has a Project target.

### Exercise 14 — Why use tasks.register instead of tasks.create?

**Answer:** lazy task registration reduces eager realization and supports configuration avoidance in large builds.

### Exercise 15 — What does running root helloProject in the lab return?

**Answer:** task stdout **PROJECT_PLUGIN_OK path=:**, preceded by the settings script printing **SETTINGS_PLUGIN_MARKER=settings**.

### Exercise 16 — Does running help execute helloProject?

**Answer:** no. The Project plugin is applied and the task is registered, but not selected. The Settings marker can still print because it resides in the settings script body.

### Exercise 17 — Which Java property does the task use?

**Answer:** **Property<String> getGreeting()** annotated with `@Input`; `@TaskAction` reads `getGreeting().get()`.

### Exercise 18 — Why not read the Project object inside doLast?

**Answer:** capturing mutable model state can break configuration cache/isolated project behavior; using Providers/typed task properties makes inputs explicit and reproducible.

### Exercise 19 — How do you test a real Settings plugin?

**Answer:** use TestKit `GradleRunner` with a `settings.gradle` fixture applying the Settings plugin, asserting settings behavior such as extra property markers/includes/selected repositories.

### Exercise 20 — What does java-gradle-plugin create?

**Answer:** Java library conventions, the Gradle API compile dependency, plugin descriptors, plugin validation, and TestKit integration; combined with publishing plugins it creates marker artifacts.

### Exercise 21 — What is a plugin marker used for?

**Answer:** links a plugin ID/version in the plugins DSL to the plugin implementation artifact, supporting resolution from repositories.

### Exercise 22 — Can Plugin<Project> change the project hierarchy after the settings phase?

**Answer:** not a Project plugin's responsibility. Including projects belongs to Settings initialization; design a Settings plugin if build layout must change.

### Exercise 23 — Does a Settings plugin automatically propagate to included builds?

**Answer:** no. Each included build has its own Settings and lifecycle and needs its own policy application if uniformity is desired.

### Exercise 24 — What does the .settings.gradle.kts suffix in a precompiled plugin indicate?

**Answer:** identifies it as a precompiled **Settings** script plugin, distinct from a precompiled Project script plugin ending in `.gradle.kts`.

### Exercise 25 — Can Plugin<Object> be used for both scopes?

**Answer:** technically possible to try, but inadvisable because the target contract is vague, prone to lifecycle bugs, and loses type safety. Use two distinct plugin IDs/classes.

### Exercise 26 — Does validatePlugins PASS guarantee the plugin applies to the right target?

**Answer:** no. Functional tests applying the plugins in real Settings/Project contexts and executing real tasks are still required.

### Exercise 27 — What if the plugin build compiles with Java 21 while the Gradle daemon runs Java 17?

**Answer:** may fail with `UnsupportedClassVersionError` or class file version mismatch. Choose a release/JDK compatible with supported Gradle runtimes.

### Exercise 28 — What if both Settings and Project plugins must be published?

**Answer:** they can be published in a shared artifact with two markers/IDs or split into separate artifacts; keep version/support policies clear and test both targets in TestKit.

---

## 20. Real-world plugin deployment checklist

- [ ] Identified whether the problem solved by the plugin belongs to **Project** or **Settings**?
- [ ] Implementation's target generic type matches the script applying the plugin?
- [ ] `Plugin<Project>` only registers/configures tasks/dependencies of the Project to which it is applied?
- [ ] `Plugin<Settings>` does not call TaskContainer or Project objects prematurely?
- [ ] Uses **pluginManagement** at the top of settings when a local settings plugin is needed?
- [ ] Distinguishes **pluginManagement.repositories** from **dependencyResolutionManagement.repositories**?
- [ ] Included plugin build has its own `settings.gradle`/`build.gradle` and builds cleanly?
- [ ] **java-gradle-plugin** declares plugin IDs/`implementationClass` accurately?
- [ ] Java source files/package names match `implementationClass`?
- [ ] Verified **pluginDescriptors**, **validatePlugins**, and **jar**?
- [ ] Gradle Wrapper/JDK matches the plugin's bytecode target?
- [ ] Project tasks use **tasks.register** and the Provider API where appropriate?
- [ ] `@Input`/`@OutputFile`/`@Internal` annotations are accurate for custom task properties?
- [ ] `@TaskAction` does not depend on a captured mutable Project model?
- [ ] Task execution is not performed directly inside `apply()`?
- [ ] Settings plugin runs early and stays minimal for initialization performance?
- [ ] Plugin applied at root is not mistakenly assumed to apply to all subprojects?
- [ ] Included builds are not assumed to automatically share Settings policies?
- [ ] Build layout changes use Settings APIs in the proper phase?
- [ ] Extensions are defined on the right target object?
- [ ] Java/toolchain conventions reside in a Project plugin where appropriate?
- [ ] Plugin ID/version/repository policy is transparent to consumers?
- [ ] Published plugin includes marker artifacts when consumed via the plugins DSL from a remote repository?
- [ ] TestKit has at least one Settings plugin fixture and one Project plugin fixture?
- [ ] Tested wrong-target application failures to catch regressions?
- [ ] When upgrading Gradle/JDK, ran `validatePlugins` and functional tests across the matrix?
- [ ] No secrets/credentials printed from Settings/Project plugins?
- [ ] Not relying on root `build.gradle` to decide plugin resolution too late?
- [ ] Code review confirms no cross-project configuration or heavy I/O inside `apply()`?

## Official References

- [Gradle — Introduction to Plugins](https://docs.gradle.org/current/userguide/plugins.html): plugin interface, Project/Settings/Gradle types, scope, and precompiled script plugin suffixes.
- [Gradle — Custom Plugins](https://docs.gradle.org/current/userguide/custom_plugins.html): script, precompiled script, binary plugins, plugin IDs, and implementation patterns.
- [Gradle — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): pluginManagement, settings plugins, initialization/configuration/execution.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): pluginManagement.includeBuild, especially for Settings plugins.
- [Gradle — Java Gradle Plugin Development Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html): gradlePlugin DSL, descriptors, validation, and TestKit integration.
- [Gradle — Testing Plugins](https://docs.gradle.org/current/userguide/testing_gradle_plugins.html): functional testing and GradleRunner.
- [Gradle — TestKit](https://docs.gradle.org/current/userguide/test_kit.html): withPluginClasspath, GradleRunner, plugin functional tests.
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): plugin marker artifacts, plugin resolution, and publishing.
- [Gradle — Settings API](https://docs.gradle.org/current/javadoc/org/gradle/api/initialization/Settings.html): include, includeBuild, Settings extensions, and ProjectDescriptor.
- [Gradle — Plugin API](https://docs.gradle.org/current/javadoc/org/gradle/api/Plugin.html): generic apply(T target).
- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): included build `build-logic`, early build-logic costs for Settings plugins.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Gradle daemon JDK and toolchain support.

**Conclusion:** **Plugin<Project>** and **Plugin<Settings>** both follow **Plugin<T>**, yet solve problems at different timings and scopes. A Project plugin configures **a single Project** (tasks, dependencies, Java conventions), while a Settings plugin configures **build structure and initialization-time policies**. Java plugin implementations can share a JAR, but each plugin ID must point to the right implementation class and be applied to the right target. Use **pluginManagement.includeBuild** when a local settings plugin must be available early, **java-gradle-plugin** to manage descriptors/TestKit, and verify both configuration and task execution rather than assuming compilation alone is enough.
