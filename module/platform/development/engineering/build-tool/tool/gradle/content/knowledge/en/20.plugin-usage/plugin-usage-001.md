# Plugins Provide Tasks, Extensions, Configurations, and Conventions in Gradle

## 1. Learning Objectives and Real-World Scenario

When reading a **build.gradle** file containing lines like **plugins { id 'java-library' }**, **tasks.named('test')**, **java { toolchain { ... } }**, or **dependencies { implementation(...) }**, newcomers easily think all those names and blocks are built-in syntax of the Groovy language. In reality, most of them exist because **a Gradle plugin has been applied to the project**.

A plugin is a way to package and reuse build logic. A plugin can:

- **Register new tasks** and configure existing ones.
- **Provide extensions**: typed configuration objects, typically creating a new DSL block in the build script.
- **Create dependency configurations**: scopes used to declare, resolve, or publish dependencies.
- **Set conventions (default values/conventions)** for properties, tasks, toolchains, outputs, or how other plugins are configured.
- Apply other plugins, register callbacks, add components/artifacts, and integrate into existing lifecycle tasks.

This lesson belongs to the topic **Plugin Usage**, focusing directly on the question: **How do plugins provide tasks, extensions, configurations, and conventions, and how do build.gradle authors use them?**

After completing this lesson, you will be able to:

1. Explain the difference between **Plugin**, **Project**, **Task**, **Extension**, **Configuration**, **Property/Provider**, and **Convention**.
2. Recognize the effects of **java**, **java-library**, **application**, as well as the effects of a custom-written plugin.
3. Apply plugins at the right scope, and understand the **apply** phase versus when task actions execute.
4. Use **tasks.register**, **tasks.named**, **configureEach**, **extensions.create**, and **Property.convention**.
5. Distinguish between **declarable**, **resolvable**, and **consumable configurations**, without mistakenly resolving **implementation**.
6. Write a plugin in Java 17 that provides all four: **task**, **extension**, **configuration**, and **default conventions**.
7. Run a multi-project example using the Gradle Wrapper; independently verify Java sources with **javac --release 17** and **java**.
8. Diagnose **task not found**, **unknown property**, **configuration not found**, unresolved plugin ID, and incorrect output/cache errors.

## 2. Mental Model: Plugins Add Capabilities to a Project

A **Project** in Gradle is the model of a build component, such as module **:core** or **:app**. A Project has built-in collections/APIs such as **plugins**, **tasks**, **extensions**, **configurations**, and **dependencies**. Plugins use these APIs to add or modify elements.

~~~text
                         :app's build.gradle
                                |
                   plugins { id 'application' }
                                |
                                v
                       Gradle applies Plugin
                                |
              +-----------------+------------------+
              |                 |                  |
              v                 v                  v
         TASKS             EXTENSIONS         CONFIGURATIONS
       compileJava          java              implementation
       run                  application       runtimeClasspath
       test                 ...               testImplementation
              |                 |                  |
              +-----------------+------------------+
                                |
                                v
                   Plugin sets conventions:
                  toolchain, output, task wiring...
                                |
                                v
                   Gradle builds graph and executes
                       the requested tasks
~~~

For example, when applying the **application** plugin:

~~~groovy
plugins {
    id 'application'
}

application {
    mainClass = 'demo.Main'
}

tasks.named('run', JavaExec) {
    args 'hello'
}
~~~

- **application** is a built-in Gradle plugin that brings the **run** task, the **application** extension, and applies the capabilities of the Java plugin.
- **application { ... }** configures an extension, and is **not** an arbitrary Groovy command recognized in every project.
- **tasks.named('run', JavaExec)** configures the **run** task already registered by the plugin; if the application plugin has not been applied, this task usually does not exist.
- Only when running **./gradlew run** does Gradle execute the **run** task along with its required task dependencies. The **plugins { ... }** snippet is build configuration, not a command that directly runs the application.

### 2.1. Quick Comparison Table

| Concept | Which question does it answer? | Examples |
| --- | --- | --- |
| **Plugin** | Who adds capabilities to the build? | **java-library**, **application**, **demo.greeting** |
| **Task** | What work does the build need to do? | **compileJava**, **test**, **generateGreeting** |
| **Extension** | How do users configure the feature? | **java { ... }**, **application { ... }**, **greeting { ... }** |
| **Configuration** | In which scope are dependencies declared, resolved, or published? | **implementation**, **runtimeClasspath**, **greetingTools** |
| **Property/Provider** | When is data configured and supplied? | **Property<String>**, **RegularFileProperty** |
| **Convention** | What is a sensible default value if the user does not override it? | Java 17 target, default recipient **Gradle**, output under **build/** |

**A plugin can provide all four types; not every plugin is required to provide all four.** For example, a checkstyle plugin focuses on code quality tasks, configurations, and extensions; a convention plugin might only configure an already-existing Java plugin.

### 2.2. What Scope Is a Plugin Applied To?

Gradle supports different plugin targets:

- **Plugin<Project>**: applies to an individual project, typically plugins you apply in **build.gradle**.
- **Plugin<Settings>**: handles settings, plugin resolution, project inclusion, or policies during initialization.
- **Plugin<Gradle>**: operates at the Gradle object/invocation level, typically used in init plugins or organizational infrastructure.

The examples in this lesson use **Plugin<Project>**. Applying a plugin to **:core** does not automatically make its extensions appear in **:app**, unless you also apply the plugin to :app. Each project has its own **task container**, **extension container**, and **configuration container**.

## 3. Applying Plugins: Core, External, and Custom

### 3.1. Core Plugins

Common plugins bundled with the Gradle distribution:

~~~groovy
plugins {
    id 'java'
}
~~~

or:

~~~groovy
plugins {
    id 'java-library'
}
~~~

or:

~~~groovy
plugins {
    id 'application'
}
~~~

Use the plugin that matches the module's role:

- **java**: Java source model, compilation, testing, JAR packaging.
- **java-library**: in addition to Java, adds separation between **api** and **implementation** for libraries.
- **application**: provides the application extension and **run** task, as well as distribution/install tasks.

These are separate examples; it is not the case that only one plugin can be applied. **application** applies the Java plugin under the hood, so it is not strictly necessary to also declare **id 'java'**.

### 3.2. External Plugins

External plugins have an ID, version, and plugin resolution source:

~~~groovy
plugins {
    id 'com.diffplug.spotless' version '7.0.2'
}
~~~

This snippet **illustrates plugin version syntax** and is not a required part of the runnable demo below. In real usage, check compatibility with Gradle/JDK and verify that the plugin is published on a repository allowed by your organization. A plugin can add formatter tasks, extensions, and its own configurations.

**External plugin repositories** are typically configured in **settings.gradle**:

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
~~~

Whereas external **library dependencies** of the project are configured separately:

~~~groovy
dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
~~~

Do not assume **mavenCentral()** in dependencyResolutionManagement is enough to resolve every plugin ID; these are two separate resolution mechanisms.

### 3.3. Custom Plugins in Build Logic

When a team wants to standardize tasks or DSL, they can create a plugin in **buildSrc** or an included build **build-logic**:

~~~groovy
plugins {
    id 'demo.greeting'
}
~~~

**demo.greeting** in this lesson is a **custom-written** plugin and only exists after you create all the build logic files in Section 9. It is **not** a core plugin or a plugin that can be fetched from the Gradle Plugin Portal by that ID.

**buildSrc** is suitable for hands-on exercises and small projects. For large repositories, convention plugins in an included build **build-logic** often have advantages in modularity and clearer rebuild scope.

### 3.4. plugins Block vs. apply plugin

The modern form is generally preferred:

~~~groovy
plugins {
    id 'java-library'
}
~~~

Legacy/dynamic form:

~~~groovy
apply plugin: 'java-library'
~~~

Both can apply a plugin, but **plugins { ... }** is typically clearer about plugin requests, versions, and the ability to resolve plugins before the rest of the script is evaluated. Do not casually replace the **plugins block** with **apply plugin** when you do not yet understand plugin resolution or which classpath the plugin is already on.

### 3.5. apply false at Root

In a multi-project build:

~~~groovy
plugins {
    id 'com.diffplug.spotless' version '7.0.2' apply false
}
~~~

**apply false** does not apply the plugin to root, so root does not automatically gain that plugin's tasks/extensions. Subprojects can apply the plugin using an appropriate mechanism. This is a snippet explaining scope, not the root file used in the lab below.

## 4. When Elements Are Created: apply, Configuration, and Execution

A plugin typically has an **apply(Project project)** method. Gradle calls this method when the plugin is applied to a project. Inside **apply**, a plugin can:

1. Create extensions.
2. Set conventions for properties.
3. Register configurations.
4. Register tasks.
5. Wire relationships between task inputs/outputs and dependency configurations.
6. Register configuration callbacks for when other plugins are applied.

**apply() is not a task action.** If a plugin opens network connections, reads the entire filesystem, or performs heavy computation directly in apply, that work will happen at configuration time, even if the user only runs **help**. Good design describes tasks and providers first, and only performs business work inside **@TaskAction** or a task action.

~~~text
INITIALIZATION
  - settings.gradle determines projects, plugin repositories
           |
           v
CONFIGURATION
  - Gradle applies plugins to each Project that needs configuration
  - plugin.apply(project)
  - adds extensions / configurations / task registrations
  - reads build.gradle and user configuration values
  - builds the task graph
           |
           v
EXECUTION
  - Gradle processes the required task graph
  - reads inputs, runs @TaskAction of selected tasks
  - produces outputs, checks UP-TO-DATE/cache if eligible
~~~

Gradle has a configuration cache and other optimizations, so do not assume every Gradle invocation re-runs the entire configuration phase. The diagram illustrates the logical order of a build when configuration is not reused.

### 4.1. A Plugin Can Register a Task Without Executing It

~~~groovy
tasks.register('hello') {
    group = 'demo'
    doLast {
        println 'Hello'
    }
}
~~~

Only after the task is selected (directly or via a dependency) does **doLast** have a chance to run. Running **./gradlew help** has no reason to execute hello just because it has been registered.

Distinguish between:

- **tasks.register(...)**: registers a task in a way that avoids eager realization/configuration.
- **tasks.named(...)**: references/configures an already-registered task by name.
- **tasks.withType(SomeType).configureEach { ... }**: applies configuration to each matching task when it is configured.
- **tasks.create(...)**, **tasks.getByName(...)**, **tasks.all { ... }**: can cause eager task realization, so limit their use in plugins that need to scale well.

### 4.2. Callbacks When Other Plugins Are Applied

A plugin can configure Java plugin tasks only when the Java plugin actually appears:

~~~groovy
pluginManager.withPlugin('java') {
    tasks.withType(Test).configureEach {
        useJUnitPlatform()
    }
}
~~~

This is an **illustrative Groovy DSL snippet**, suitable when a build has Java Test tasks and JUnit Platform dependencies. **withPlugin('java')** avoids hard dependence on plugin ordering: the callback is invoked when the Java plugin is already present or has just been applied. Do not use **afterEvaluate** as a default tool just to wait for a task or extension to appear.

## 5. Plugins Providing Tasks: From Registration to Execution

### 5.1. Creating Tasks Lazily

A plugin should prefer:

~~~java
project.getTasks().register(
    "generateGreeting",
    GenerateGreetingTask.class,
    task -> {
        task.setGroup("demo");
        task.setDescription("Tạo tệp lời chào");
    }
);
~~~

**GenerateGreetingTask** is a custom class that will be defined in Section 9, not a built-in Gradle class. The **register** API returns a **TaskProvider<GenerateGreetingTask>**, allowing configuration or dependency declaration without having to retrieve the Task object immediately.

Conversely:

~~~java
project.getTasks().create("generateGreeting", GenerateGreetingTask.class);
~~~

realizes the task eagerly. In large projects, this difference can impact configuration time, especially if the plugin creates many optional tasks.

### 5.2. Tasks Need Explicit Inputs/Outputs

A reliable custom task should describe what affects its result:

~~~java
@Input
public abstract Property<String> getRecipient();

@OutputFile
public abstract RegularFileProperty getOutputFile();
~~~

- **@Input** tells Gradle that the recipient string is a business input.
- **@OutputFile** declares the file produced by the task.
- **Property** and **RegularFileProperty** support lazy values, conventions, and wiring from extensions.
- **@TaskAction** marks the method that does the work when the task is executed.

Thanks to these declarations, Gradle can determine the task's inputs/outputs to support up-to-date checks; build caching also depends on the task/cache policy and corresponding conditions, and does not automatically guarantee every custom task is cached.

### 5.3. Group, Description, and Plugin Task Discoverability

When a plugin adds a task, it should set **group** and **description**:

~~~groovy
tasks.register('generateGreeting') {
    group = 'documentation'
    description = 'Tạo lời chào cho nhóm'
}
~~~

Users can discover it via:

~~~bash
./gradlew tasks
./gradlew tasks --all
./gradlew help --task generateGreeting
~~~

Do not treat a task group as a dependency or phase: **group** only helps organize display in the task report.

### 5.4. A Plugin Is Applied, Yet Its Task May Not Be Directly Usable Everywhere

If a task is created **conditionally** after another plugin appears, or only exists in a project where the plugin is applied, invoking the task from root can cause confusion.

In a multi-project build:

~~~bash
./gradlew :app:generateGreeting
./gradlew :core:generateGreeting
~~~

full paths **:app:** and **:core:** eliminate ambiguity. A plugin only creates tasks in the projects where it has been applied.

## 6. Plugins Providing Extensions: Typed DSL for Users

### 6.1. Extensions Create a New Block

A plugin can call:

~~~java
GreetingExtension extension = project.getExtensions()
        .create("greeting", GreetingExtension.class);
~~~

Then the build script can configure:

~~~groovy
greeting {
    recipient.set('Java 17')
    outputFile.set(layout.buildDirectory.file('generated/app-hello.txt'))
}
~~~

The **greeting { ... }** block is not a keyword of Java, Groovy, or Gradle core; it is the extension name added to the project by the plugin itself.

Extensions should use **managed properties**:

~~~java
public abstract class GreetingExtension {
    public abstract Property<String> getRecipient();
    public abstract RegularFileProperty getOutputFile();
}
~~~

Gradle generates the implementation for those abstract getters following JavaBeans conventions. You do not need to manually write fields, constructor setters, and regular getters unless there is a special reason.

### 6.2. Extensions Do Not Execute Work on Their Own

Calling:

~~~groovy
greeting {
    recipient.set('Student')
}
~~~

only configures a property. It does not create files, run tasks, or print greetings. To execute work, you still need to run the task provided by the plugin:

~~~bash
./gradlew :app:generateGreeting
~~~

The plugin is responsible for **wiring extension properties to task properties**, usually via Provider:

~~~java
task.getRecipient().set(extension.getRecipient());
task.getOutputFile().set(extension.getOutputFile());
~~~

There is no need to call **extension.getRecipient().get()** inside **apply**: reading eagerly could fetch the default value before the build script overrides it, or cause an error if no value exists yet. **set(provider)** preserves the lazy relationship between extension and task.

### 6.3. More Type-Safe Than Dynamic Maps

An extension with **Property<String>**, **RegularFileProperty**, **DirectoryProperty**, **ListProperty<T>**, or **MapProperty<K,V>** enables:

- Accurate IDE configuration suggestions.
- Earlier data type validation.
- Provider value sources that can be wired to tasks without needing to be read immediately.
- Gradle tracking inputs/outputs when the task type declares the proper annotations.
- Clear DSL documentation.

Avoid overusing **ext.someValue = '...'** as a plugin API when a typed extension is easier to maintain. Extra properties still exist in Gradle, but they do not automatically carry all the traits of typed managed properties.

### 6.4. A Project Can Have Multiple Extensions

The Java plugin provides the **java** extension, the Application plugin provides the **application** extension, and our custom plugin provides **greeting**. They have separate names and types. Do not use two plugins that attempt to create incompatible extensions with the same name; Gradle may report a name conflict or produce unclear DSL behavior.

## 7. Plugins Providing Configurations: Three Different Roles

A **Configuration** in Gradle is part of the dependency management model, not a plugin settings object. The Java plugin provides multiple configurations for users to declare and resolve dependencies.

| Role | What is it used for? | Examples |
| --- | --- | --- |
| **Declarable / dependency scope** | Declaring dependencies; not directly resolved or published | **implementation**, **api**, **testImplementation** |
| **Resolvable** | Computing the dependency graph and retrieving artifact files | **compileClasspath**, **runtimeClasspath** |
| **Consumable** | Publishing variants/artifacts for other projects to consume | **apiElements**, **runtimeElements** |

A plugin can create all three types. Just because something is named **configuration** does not mean it is immediately used to download JARs; its API and role determine that.

### 7.1. Configurations Provided by the Java Plugin

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    api 'org.example:public-contract:1.0'
    implementation 'org.example:internal-codec:1.0'
    testImplementation 'org.example:test-helper:1.0'
}
~~~

The **org.example** coordinates are illustrative only, not real artifacts. **api/implementation/testImplementation** are dependency declaration scopes. When compiling or running, Gradle resolves **compileClasspath/runtimeClasspath** accordingly; the producer has **apiElements/runtimeElements** for other consumers.

The fact that a plugin creates configurations **does not mean** every dependency is downloaded immediately when the plugin is applied. Gradle typically defers resolution until the configuration is needed.

### 7.2. Custom Configurations for Auxiliary Tools

Suppose the Greeting plugin needs **a set of optional tool JARs** without putting them on the Java application's classpath. The plugin can create:

- **greetingTools**: a dependency scope for users to declare libraries used by the helper task.
- **greetingToolClasspath**: a resolvable configuration extending the dependency scope, used as an input to the **showGreetingTools** task.

The user writes:

~~~groovy
dependencies {
    greetingTools 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

This statement is **not** the same as:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

The first declares the library for the plugin's dedicated configuration; the second puts the library into the Java application's dependency scope. Needing a tool classpath does not mean the library belongs on the production runtimeClasspath.

### 7.3. APIs for Creating Role-Based Configurations

Modern Gradle provides factory methods to help set proper roles:

~~~java
var toolScope = project.getConfigurations()
        .dependencyScope("greetingTools");

var toolClasspath = project.getConfigurations()
        .resolvable("greetingToolClasspath");

toolClasspath.configure(configuration ->
        configuration.extendsFrom(toolScope.get()));
~~~

This is a **snippet inside the Plugin<Project> class**, shown in full in the lab in Section 9. The **dependencyScope/resolvable/consumable** methods are still described by Gradle as **incubating** in some Gradle versions; this hands-on lesson uses **Gradle 9.x**, which supports these APIs. If a project uses an older Gradle version without these factories, use **configurations.register** and explicitly set the **canBeDeclared**, **canBeResolved**, and **canBeConsumed** flags according to that version's API.

A configuration should only have **one primary role**. Do not create a custom configuration and leave it declarable, resolvable, and consumable at the same time just because a legacy API enables multiple flags by default.

### 7.4. Configuration Inheritance Does Not Make All Scopes Identical

**greetingToolClasspath** inherits dependencies from **greetingTools**, but that is an intentional relationship designed by the plugin. It does not mean **greetingTools** automatically becomes an implementation or runtime dependency of the application.

If you call:

~~~groovy
configurations.implementation.resolve()
~~~

modern Gradle can report an error because **implementation** is a dependency scope, not a resolvable configuration. To inspect JARs on the application classpath, use:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

And to inspect the plugin's tools, use:

~~~bash
./gradlew :app:dependencies --configuration greetingToolClasspath
~~~

### 7.5. Consumable Configurations and Variants

Plugins that create libraries or code generators may expose a **consumable configuration** with artifacts/attributes so other projects can select the appropriate variant. The Java Library Plugin already provides **apiElements** and **runtimeElements**; a simple plugin does not necessarily need to create an additional consumable variant.

The Greeting lab only needs custom declarable and resolvable configurations. Do not add an extra consumable configuration without a clear artifact or usage just to have all three roles.

## 8. Plugins Providing Conventions: Two Meanings of the Word "Convention"

### 8.1. Convention of a Property

In a custom plugin:

~~~java
extension.getRecipient().convention("Gradle");

extension.getOutputFile().convention(
        project.getLayout().getBuildDirectory()
                .file("generated/greeting.txt"));
~~~

**convention(...)** provides a default value, used only when no other value has overridden it under the Property model. A user can write:

~~~groovy
greeting {
    recipient.set('Java 17')
}
~~~

For a module that does not override it, recipient remains **Gradle**. For a module that overrides it, recipient is **Java 17**. This is a **default convention**, not a hard constraint.

**set(...)** sets an explicit source value; **convention(...)** sets an overridable default. If you write inside the plugin:

~~~java
extension.getRecipient().set("Gradle");
~~~

then the property is set as an initial explicit value rather than just a convention. Users can still change it in many situations, but the intent differs; do not use **set** instead of **convention** when you want to express a clear default policy.

### 8.2. Convention Plugin as a Type of Build Logic

A **convention plugin** is a plugin dedicated to applying or configuring other plugins according to a team's standards: Java toolchain, JUnit, code style, compiler flags, publishing policy, task groups. It is a **plugin**, not the same thing as the **Property.convention** method.

Example code in a Java convention plugin:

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

This is a **Groovy DSL snippet illustrating convention content**, not a fully registered precompiled plugin. When packaged properly, it can standardize Java compilation across multiple modules.

### 8.3. Good Conventions Must Be Overridable When Needed

- Set the **Java 17 toolchain** as the team standard if modules share the same target.
- Set **buildDirectory** for generated outputs instead of writing into the source tree.
- Set a default **recipient** instead of forcing every module to supply a new string.
- Use **Provider** to allow values to come from Gradle properties, the environment, or task outputs when appropriate.
- Only enforce strictly when it is a clear technical policy (e.g., security); distinguish a **default** from a **non-overridable rule**.

If a plugin tries to lock every property with finalize/disallowChanges too early, users will struggle to configure the extension in their project build scripts; do not do that unless there is an explicit requirement.

## 9. Runnable Example: A Java 17 Plugin Providing All Four Components

Let's create a **demo.greeting** plugin in **buildSrc** using Java 17. The plugin will:

1. Create a **greeting** extension with **recipient** and **outputFile**.
2. Set conventions **recipient = Gradle** and output **build/generated/greeting.txt**.
3. Create custom configurations **greetingTools** and **greetingToolClasspath**.
4. Register the **generateGreeting** task with inputs/outputs tracked by Gradle.
5. Register the **showGreetingTools** task to inspect JARs on the tool classpath.
6. Be applied to both **:core** and **:app**, with :app overriding the extension while :core keeps the defaults.
7. Allow running a plain Java application in :app to distinguish **Gradle build logic** from **Java application logic**.

### 9.1. Directory Structure

~~~text
plugin-contract-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── buildSrc/
│   ├── build.gradle
│   └── src/main/java/demo/build/
│       ├── GreetingExtension.java
│       ├── GenerateGreetingTask.java
│       ├── ShowGreetingToolsTask.java
│       └── GreetingPlugin.java
├── core/
│   ├── build.gradle
│   └── src/main/java/demo/core/Message.java
└── app/
    ├── build.gradle
    └── src/main/java/demo/app/Main.java
~~~

**Gradle Wrapper:** If starting a new project, generate the wrapper once using a suitable Gradle CLI (**gradle wrapper**), then use **./gradlew** or **.\gradlew.bat**. The demo uses configuration factory APIs supported in **Gradle 9.x**, **Java toolchain 17**, and **Java 17 source**. You need a compatible JDK to run Gradle and a JDK 17 toolchain either installed locally or supplied via toolchain provisioning configuration.

**buildSrc** is special build logic compiled by Gradle so its classes and plugin descriptors appear on the main build's classpath. You do not include **':buildSrc'** as an application subproject.

### 9.2. settings.gradle

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        mavenCentral()
    }
}

rootProject.name = 'plugin-contract-lab'
include ':core', ':app'
~~~

Maven Central serves the **org.apache.commons:commons-lang3:3.17.0** dependency used by the demo's optional task. The **demo.greeting** plugin comes directly from **buildSrc**, so no extra plugin repository is needed to resolve the demo.greeting ID.

**FAIL_ON_PROJECT_REPOS** causes an error if a subproject declares repositories contrary to policy. Therefore, the build.gradle files below do not declare repositories.

### 9.3. Root build.gradle

~~~groovy
plugins {
    id 'base'
}

tasks.register('greetAll') {
    group = 'demo'
    description = 'Tạo lời chào ở hai subproject'
    dependsOn ':core:generateGreeting', ':app:generateGreeting'
}
~~~

The aggregate task only declares dependencies. The **demo.greeting** plugin is not applied at root, so root does not automatically have the **greeting** extension or **generateGreeting** task. However, **greetAll** can still run subproject tasks via task paths.

### 9.4. buildSrc/build.gradle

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
        greetingPlugin {
            id = 'demo.greeting'
            implementationClass = 'demo.build.GreetingPlugin'
        }
    }
}
~~~

**java-gradle-plugin** compiles the Java plugin, adds the Gradle API on the appropriate configuration, generates the plugin descriptor, and performs validations. The **gradlePlugin.plugins** block maps the **demo.greeting** ID to **GreetingPlugin**. You do not need to manually write **META-INF/gradle-plugins/demo.greeting.properties** in this setup.

### 9.5. buildSrc/src/main/java/demo/build/GreetingExtension.java

~~~java
package demo.build;

import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;

public abstract class GreetingExtension {
    public abstract Property<String> getRecipient();
    public abstract RegularFileProperty getOutputFile();
}
~~~

The class is **abstract** with two managed properties. Gradle generates an appropriate implementation when **extensions.create(...)** is called. Getter names must follow JavaBeans conventions **getRecipient** and **getOutputFile** so Gradle knows how to manage them.

### 9.6. buildSrc/src/main/java/demo/build/GenerateGreetingTask.java

~~~java
package demo.build;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.gradle.api.DefaultTask;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.OutputFile;
import org.gradle.api.tasks.TaskAction;

public abstract class GenerateGreetingTask extends DefaultTask {

    @Input
    public abstract Property<String> getRecipient();

    @OutputFile
    public abstract RegularFileProperty getOutputFile();

    @TaskAction
    public void generateGreeting() throws IOException {
        String recipient = getRecipient().get();
        Path destination = getOutputFile().get().getAsFile().toPath();

        Path parent = destination.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }

        String content = "Xin chào, " + recipient + "!\n";
        Files.writeString(
                destination,
                content,
                StandardCharsets.UTF_8);

        System.out.println("GENERATED=" + destination.getFileName());
    }
}
~~~

Purpose of the code:

- **@Input** tracks changes to recipient.
- **@OutputFile** tracks the resulting file.
- **@TaskAction** runs when the task is actually executed.
- **Files.createDirectories** ensures the output directory exists.
- **Files.writeString** with UTF-8 creates a Vietnamese Unicode file with a trailing newline.
- The task action does not call **getProject()**, mutate the Project model, or resolve other configurations; this is friendlier for the configuration cache.
- If inputs/outputs have not changed and Gradle determines the task is up-to-date, the task action may not run a second time. That is expected behavior, not a broken plugin.

### 9.7. buildSrc/src/main/java/demo/build/ShowGreetingToolsTask.java

~~~java
package demo.build;

import java.io.File;
import java.util.List;
import org.gradle.api.DefaultTask;
import org.gradle.api.file.ConfigurableFileCollection;
import org.gradle.api.tasks.Classpath;
import org.gradle.api.tasks.TaskAction;

public abstract class ShowGreetingToolsTask extends DefaultTask {

    @Classpath
    public abstract ConfigurableFileCollection getToolFiles();

    @TaskAction
    public void showTools() {
        List<String> names = getToolFiles()
                .getFiles()
                .stream()
                .map(File::getName)
                .sorted()
                .toList();

        String description = names.isEmpty()
                ? "(none)"
                : String.join(",", names);

        System.out.println("TOOLS=" + description);
    }
}
~~~

**@Classpath** marks the input as a collection of classpath files so Gradle can track changes appropriately. This task does not package a JAR or download dependencies to run application Java source; it only inspects the names of resolved files in **greetingToolClasspath**.

**Stream.toList()** is supported in Java 17. If the configuration has no dependencies, the task prints **TOOLS=(none)**. If it contains Apache Commons Lang 3.17.0, the output normally includes the JAR name **commons-lang3-3.17.0.jar**; the number of names will change if you add additional transitive dependencies.

### 9.8. buildSrc/src/main/java/demo/build/GreetingPlugin.java

~~~java
package demo.build;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class GreetingPlugin implements Plugin<Project> {

    @Override
    public void apply(Project project) {
        GreetingExtension extension = project.getExtensions()
                .create("greeting", GreetingExtension.class);

        extension.getRecipient().convention("Gradle");
        extension.getOutputFile().convention(
                project.getLayout()
                        .getBuildDirectory()
                        .file("generated/greeting.txt"));

        var toolScope = project.getConfigurations()
                .dependencyScope("greetingTools");

        var toolClasspath = project.getConfigurations()
                .resolvable("greetingToolClasspath");

        toolClasspath.configure(configuration ->
                configuration.extendsFrom(toolScope.get()));

        project.getTasks().register(
                "generateGreeting",
                GenerateGreetingTask.class,
                task -> {
                    task.setGroup("demo");
                    task.setDescription("Tạo file lời chào UTF-8");
                    task.getRecipient().set(extension.getRecipient());
                    task.getOutputFile().set(extension.getOutputFile());
                });

        project.getTasks().register(
                "showGreetingTools",
                ShowGreetingToolsTask.class,
                task -> {
                    task.setGroup("demo");
                    task.setDescription("Liệt kê JARs của greetingToolClasspath");
                    task.getToolFiles().from(toolClasspath.get());
                });
    }
}
~~~

The four responsibilities of the plugin are clearly visible:

1. **Extension:** **extensions.create("greeting", GreetingExtension.class)**.
2. **Conventions:** **recipient.convention("Gradle")** and default outputFile under the build directory.
3. **Configurations:** **dependencyScope("greetingTools")**, **resolvable("greetingToolClasspath")**, connected via **extendsFrom(...)**.
4. **Tasks:** registers **generateGreeting** and **showGreetingTools** using **tasks.register**.

**Why use toolClasspath.get() inside the task configuration action instead of directly in apply?** The **tasks.register** closure only runs when the task is configured, avoiding forcing configuration retrieval on every Gradle invocation. **get()** inside the task configuration block retrieves the Configuration object without resolving artifacts immediately; reading **getFiles()** inside the **showTools** TaskAction is what requests the actual files.

**Why not call extension.getRecipient().get() in apply?** Users may override the extension in build.gradle after the plugin is applied. By calling **task.getRecipient().set(extension.getRecipient())**, the task holds a Provider connected to the configured extension value.

**Do not keep Project inside TaskAction**: the task class only uses managed properties injected by Gradle, avoiding common configuration cache errors.

### 9.9. core/build.gradle

~~~groovy
plugins {
    id 'java-library'
    id 'demo.greeting'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Module **:core** applies the plugin but **does not** override the **greeting** block. Therefore:

- **:core:generateGreeting** uses the default recipient **Gradle**.
- The default output is **core/build/generated/greeting.txt**.
- **:core:showGreetingTools** has no declared dependencies, so running it prints **TOOLS=(none)**.

The Java Library Plugin also creates **compileJava**, **jar**, **test**, the **java** extension, and configurations **implementation**, **api**, **runtimeClasspath**, etc. Those are contributions **of java-library**, not of demo.greeting.

### 9.10. core/src/main/java/demo/core/Message.java

~~~java
package demo.core;

public final class Message {
    private Message() {
    }

    public static String format(String name) {
        return "Java 17: Xin chào, " + name + "!";
    }
}
~~~

This is independent Java application logic. The Greeting plugin does not modify the Message class and does not need to load this class inside apply().

### 9.11. app/build.gradle

~~~groovy
plugins {
    id 'application'
    id 'demo.greeting'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation project(':core')

    greetingTools 'org.apache.commons:commons-lang3:3.17.0'
}

application {
    mainClass = 'demo.app.Main'
}

greeting {
    recipient.set('Java 17')
    outputFile.set(
            layout.buildDirectory.file('generated/app-hello.txt'))
}
~~~

Here:

- **application** provides the application extension, the run task, and Java capabilities.
- **demo.greeting** provides the **greeting** extension and two tasks.
- **implementation project(':core')** is a dependency for the Java application, allowing Main to use Message.
- **greetingTools 'org.apache.commons:commons-lang3:3.17.0'** is a dependency in the plugin's custom configuration; it **does not** automatically become a Java application implementation dependency.
- **greeting { ... }** overrides both plugin conventions specifically for :app.
- **app/build/generated/app-hello.txt** belongs to :app's output and does not touch :core's output.
- The plugin does not automatically attach **generateGreeting** to the **run** task; tasks run independently unless we declare an explicit dependency.

### 9.12. app/src/main/java/demo/app/Main.java

~~~java
package demo.app;

import demo.core.Message;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Message.format("Gradle"));
    }
}
~~~

The Java source only depends on **Message** via **project(':core')**, and does not depend on any custom Gradle plugin API at runtime.

## 10. Running the Example and Checking Output

### 10.1. Gradle Commands on Linux/macOS

~~~bash
./gradlew --version
./gradlew projects
./gradlew :core:tasks --all
./gradlew :app:tasks --all
./gradlew --rerun-tasks -q greetAll
./gradlew -q :core:showGreetingTools
./gradlew -q :app:showGreetingTools
./gradlew -q :app:run
./gradlew :app:dependencies --configuration greetingToolClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

The **greetAll** command requests both **:core:generateGreeting** and **:app:generateGreeting**. With **--rerun-tasks**, task actions are forced to run again instead of being considered UP-TO-DATE. The lines printed by the example task actions (the order between the two projects may vary):

~~~text
GENERATED=greeting.txt
GENERATED=app-hello.txt
~~~

Read the contents of both files:

~~~bash
cat core/build/generated/greeting.txt
cat app/build/generated/app-hello.txt
~~~

The stdout from reading the two files is respectively:

~~~text
Xin chào, Gradle!
Xin chào, Java 17!
~~~

**:core:showGreetingTools** with no declared dependency in its configuration will print:

~~~text
TOOLS=(none)
~~~

**:app:showGreetingTools** will print the JAR list containing **commons-lang3-3.17.0.jar** once Maven Central or a cache/mirror has supplied the artifact. With this dependency and typical metadata, the expected line is:

~~~text
TOOLS=commons-lang3-3.17.0.jar
~~~

If the repository/metadata or dependency graph changes, the list may differ; do not tie production logic to a JAR filename string printed purely for demo purposes.

**:app:run** executes the Java 17 program and the exact stdout of the main method is:

~~~text
Java 17: Xin chào, Gradle!
~~~

Gradle may print additional daemon, task, log, or **BUILD SUCCESSFUL** lines. The stdout blocks above describe only the lines intentionally printed by the example code, not the entire console output.

### 10.2. Windows PowerShell

~~~powershell
.\gradlew.bat --version
.\gradlew.bat projects
.\gradlew.bat :core:tasks --all
.\gradlew.bat :app:tasks --all
.\gradlew.bat --rerun-tasks -q greetAll
.\gradlew.bat -q :core:showGreetingTools
.\gradlew.bat -q :app:showGreetingTools
.\gradlew.bat -q :app:run
.\gradlew.bat :app:dependencies --configuration greetingToolClasspath
.\gradlew.bat :app:dependencies --configuration runtimeClasspath

Get-Content core\build\generated\greeting.txt
Get-Content app\build\generated\app-hello.txt
~~~

If PowerShell displays Vietnamese characters incorrectly, check the console encoding/font; the file created by **Files.writeString(..., UTF_8)** is UTF-8 encoded. Do not alter the source string/encoding just to match a misconfigured console.

### 10.3. Verifying Java 17 Independently of Gradle

The **Message** and **Main** classes do not use the Gradle API; they can be compiled directly:

~~~bash
mkdir -p out

javac --release 17 -d out \
    core/src/main/java/demo/core/Message.java \
    app/src/main/java/demo/app/Main.java

java -cp out demo.app.Main
~~~

Stdout:

~~~text
Java 17: Xin chào, Gradle!
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -d out core\src\main\java\demo\core\Message.java app\src\main\java\demo\app\Main.java
java -cp out demo.app.Main
~~~

The **javac/java** commands only verify the application source code; **they do not prove the plugin provides the right tasks/extensions/configurations/conventions**. To verify those four components, use the **Gradle Wrapper** and the commands in Sections 10.1–10.2.

### 10.4. Distinguishing Task-Generated Greetings from App Stdout

Greetings generated by the plugin:

~~~text
core/build/generated/greeting.txt = Xin chào, Gradle!
app/build/generated/app-hello.txt = Xin chào, Java 17!
~~~

Greeting printed by the Java program when running the application:

~~~text
Java 17: Xin chào, Gradle!
~~~

These two parts are intentionally separate. The Greeting plugin **does not** automatically make the Java application read the task output. If the app needs to read that file, you must explicitly model the file input and producer–consumer task dependency.

## 11. Plugin Application, Task Discovery, and Dependency Graph

### 11.1. Finding Which Plugin a Task Comes From

The commands:

~~~bash
./gradlew :core:tasks --all
./gradlew :app:tasks --all
./gradlew help --task :app:generateGreeting
~~~

help inspect registered tasks. **generateGreeting** and **showGreetingTools** are provided by demo.greeting; **compileJava**, **jar**, and **test** are provided by the Java plugin/application plugin; **run** is provided by the Application plugin.

Do not assume every task shown in **tasks --all** gets executed. Task registration and task execution are two different things.

### 11.2. Plugins Do Not Hook Tasks Into build by Default

A plugin can create **generateGreeting** without wiring it into **build**, **assemble**, or **run**. That is an intentional architectural choice: the task can be optional.

If business requirements dictate that a task depends on generateGreeting, declare the relationship:

~~~groovy
tasks.named('run') {
    dependsOn tasks.named('generateGreeting')
}
~~~

This is an **additional illustrative snippet**, applicable in a module that already has both **run** and **generateGreeting** tasks. However, only add it if running the app actually needs the generated file. If the application does not read that file, adding dependsOn only adds unnecessary work.

### 11.3. Plugins Applying Other Plugins

A custom plugin can choose to:

~~~java
project.getPluginManager().apply("java");
~~~

to ensure the Java plugin is present, or only support projects that already have the Java plugin. This is an **illustrative snippet inside the apply method**; it is not needed for the Greeting plugin because it does not require the Java plugin to generate a greeting file. In the demo, the subprojects themselves apply java-library/application.

Do not automatically apply heavy plugins to all modules if the plugin's tasks do not require them.

### 11.4. Order Matters, Without Relying on Implicit Ordering

If a plugin needs to modify the Java extension or Java tasks, use **pluginManager.withPlugin('java') { ... }** to wait for the Java plugin, rather than directly calling **tasks.getByName('compileJava')** inside apply() and hoping users always list the Java plugin first.

In Groovy DSL:

~~~groovy
pluginManager.withPlugin('java') {
    tasks.withType(JavaCompile).configureEach {
        options.encoding = 'UTF-8'
    }
}
~~~

This snippet illustrates conditional configuration; JavaCompile tasks only exist when an appropriate Java ecosystem plugin is applied.

## 12. Configuration Roles and Separating Tools from App Runtime

In the lab, **:app** has two independent dependency paths:

~~~text
                                :app
                                 |
                    +------------+-------------+
                    |                          |
                    v                          v
              implementation               greetingTools
                    |                          |
                    v                          v
             runtimeClasspath          greetingToolClasspath
                    |                          |
                    v                          v
             task :app:run             task showGreetingTools
                    |                          |
                    v                          v
             :core code/library          Commons Lang JAR
~~~

**What NOT to do:** put all JARs meant for build-time plugins into **implementation**. Doing so can cause the production application to carry unnecessary tools, bloat the runtime classpath, and allow the module's API to accidentally depend on build tools.

**What to do:** declare a custom dependency scope for tools, a resolvable classpath for the task that needs them, and attach that file collection as a task input via **@Classpath**. This is a common design pattern in code generator, static analysis, doc generator, compiler helper, or artifact transform plugins.

### 12.1. Do Not Resolve Configurations Inside apply

An antipattern:

~~~java
public void apply(Project project) {
    var files = project.getConfigurations()
            .getByName("runtimeClasspath")
            .getFiles();
}
~~~

This is an **intentionally wrong timing snippet**. Inside apply(), the build script may not have finished declaring all dependencies; resolving too early can lock metadata, slow down initialization/configuration, and cause errors if other plugins still need to configure the classpath.

Instead, the task receives a **Provider/Configuration/FileCollection** as input, and Gradle resolves it when the task needs it. The lab puts the file collection in the task property **getToolFiles()**, avoiding resolving all tools just because the plugin was applied.

### 12.2. Do Not Call project.repositories If Policy Forbids It

A plugin that adds a repository on its own:

~~~java
project.getRepositories().mavenCentral();
~~~

can fail under **RepositoriesMode.FAIL_ON_PROJECT_REPOS**. This snippet illustrates behavior to be careful about and **does not** appear in the Greeting plugin. Plugin authors should generally let users/organizations control dependency repositories in settings rather than silently adding download sources.

## 13. Conventions, Overrides, and Final Values

### 13.1. Two Projects Using the Same Plugin with Different Configurations

**:core**:

~~~groovy
plugins {
    id 'demo.greeting'
}
~~~

does not override the extension, so it uses:

~~~text
recipient = Gradle
outputFile = core/build/generated/greeting.txt
~~~

**:app**:

~~~groovy
plugins {
    id 'demo.greeting'
}

greeting {
    recipient.set('Java 17')
    outputFile.set(layout.buildDirectory.file('generated/app-hello.txt'))
}
~~~

so it uses:

~~~text
recipient = Java 17
outputFile = app/build/generated/app-hello.txt
~~~

These are values from project-specific extensions. The plugin does not use a static variable shared between :core and :app.

### 13.2. Calling get() Too Early Can Cause Bugs

Snippet to avoid inside apply():

~~~java
String recipient = extension.getRecipient().get();
~~~

Even if the plugin has already set a default, reading recipient early breaks lazy wiring and can prevent the task from picking up values the user sets later if you capture the value into a fixed variable.

The pattern in the lab:

~~~java
task.getRecipient().set(extension.getRecipient());
~~~

retains the Provider so Gradle retrieves the value when the task actually needs it.

### 13.3. Overriding Task Properties vs. Extension Properties

If a user wants a specific task to differ from the default:

~~~groovy
tasks.named('generateGreeting', GenerateGreetingTask) {
    recipient.set('Chỉ riêng task')
}
~~~

this is an illustrative snippet that requires the **GenerateGreetingTask** type to be on the buildscript classpath. It changes that specific task's input configuration without necessarily altering the **greeting.recipient** extension. In plugin API documentation, clarify which is the primary configuration source and which is a task-level override to avoid discrepancies across tasks.

### 13.4. When Is Validation Needed?

If recipient is empty, the generated message may be meaningless. A plugin can:

- Validate inside the task action and throw a **GradleException** with a clear error message.
- Use a constrained type instead of a free-form String if the domain requires it.
- Avoid silently turning invalid input into an output that merely looks valid.

**Do not arbitrarily read environment variables, secrets, or the filesystem inside apply()** just to validate; prefer the Provider API and controlled input properties.

## 14. Configuring the Plugin via Kotlin DSL

Defining a plugin in Java does not force consumers to use Groovy DSL. If a user writes **app/build.gradle.kts**, the semantically equivalent configuration is:

~~~kotlin
plugins {
    application
    id("demo.greeting")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":core"))
    add("greetingTools", "org.apache.commons:commons-lang3:3.17.0")
}

application {
    mainClass.set("demo.app.Main")
}

configure<demo.build.GreetingExtension> {
    recipient.set("Java 17")
    outputFile.set(layout.buildDirectory.file("generated/app-hello.txt"))
}
~~~

This is a Kotlin DSL snippet **illustrating equivalent configuration** and cannot be combined simultaneously with **app/build.gradle** in the same project because the two files are alternatives. With the plugin in buildSrc, Gradle makes the **demo.build.GreetingExtension** class available on project script classpaths.

In Kotlin DSL, if an extension is named **greeting**, users can also configure it via a typed extension function when an accessor is generated; using **configure<...>** directly explicitly names the extension type without assuming the IDE has generated the accessor. For custom configurations, **add("greetingTools", "...")** is a safe syntax if no Kotlin convenience accessor exists yet.

Do not take Groovy syntax **greeting { recipient = '...' }** and paste it verbatim into a .gradle.kts file.

## 15. Binary Plugins, Convention Plugins, Script Plugins, and Distribution Sources

| Type | Usage | Advantages | Notes |
| --- | --- | --- | --- |
| **Core plugin** | **id 'java'**, **id 'application'** | Bundled with Gradle, API/tooling stable per Gradle version | Still need to choose the right plugin for the module type |
| **External binary plugin** | **id 'vendor.plugin' version 'x.y'** | Published, shared across repositories | Requires plugin repository, version, and trust policy |
| **Custom binary plugin** | **id 'demo.greeting'** from buildSrc/build-logic/plugin artifact | Typed API, testable/validatable, well-structured | Requires build logic and compatible Gradle API |
| **Precompiled script/convention plugin** | **id 'my.java-conventions'** | Easy to bundle shared Gradle DSL standards | Requires proper file placement/build logic setup |
| **Legacy script plugin** | **apply from: 'common.gradle'** | Quick for legacy code | Less recommended for large logic; order-dependent and lacks a stable API |

Modern Gradle documentation recommends structured build logic plugins, convention plugins, and lazy APIs instead of duplicating **allprojects { ... }** or using legacy script plugins for large systems.

### 15.1. Do Not Confuse Plugin API with Project API

A plugin does not own a global Project. **apply(Project project)** is invoked for a specific project. If a plugin keeps mutable static state shared across multiple projects, it can cause concurrency/caching bugs. Use Task properties or a Build Service when shared resources are legitimately needed.

### 15.2. When to Move from buildSrc to build-logic?

**buildSrc** is simple and automatically on the build classpath, making it great for demos. In a monorepo, build logic in an included build **build-logic** often provides clearer boundaries and caching, supports specialized convention plugins, and keeps buildSrc from bloating.

Moving requires creating a separate **settings.gradle** for build-logic, registering plugin IDs properly, adding **pluginManagement { includeBuild('build-logic') }** as appropriate, and keeping repositories/classpaths consistent. Do not just move the folder and expect Gradle to automatically find the plugin ID.

## 16. Plugins, Configuration Cache, and Correctness

### 16.1. Limit Side Effects Inside apply()

Do not do any of these at configuration time simply because a plugin was applied:

- Make HTTP requests to check build info.
- Open servers, databases, or sockets used across multiple tasks.
- Resolve the entire runtimeClasspath before dependencies finish being declared.
- Generate business output files when the user only runs **help**.
- Iterate over all tasks and call **get()** to force realization.
- Read secret environment variables and print them to logs.

Such behaviors are slow, hard to reproduce, and can conflict with the configuration cache.

The lab's model puts file writing inside **GenerateGreetingTask.@TaskAction** and passes values via **Property**. Task **showGreetingTools** only retrieves the classpath at execution time; plugin **apply** mainly constructs the model.

### 16.2. UP-TO-DATE Does Not Mean the Plugin Was Not Applied

When running:

~~~bash
./gradlew :app:generateGreeting
./gradlew :app:generateGreeting
~~~

the second run may show **UP-TO-DATE** and not print **GENERATED=...**, because inputs/outputs have not changed. That does not mean the extension disappeared or the plugin was not applied.

You can observe in normal logs:

~~~text
> Task :app:generateGreeting UP-TO-DATE
~~~

If you delete the output file or change **recipient**, the task will be considered for re-execution. Use **--rerun-tasks** to test the action, but do not use it continuously in normal CI.

### 16.3. Configuration Cache vs. Build Cache

- **Configuration cache** saves/reuses configuration results when eligible.
- **Up-to-date checks** skip task actions when inputs/outputs match the previous state.
- **Build cache** can reuse outputs of eligible cacheable tasks.
- **Task configuration avoidance** reduces realizing/configuring unnecessary tasks.

These are different mechanisms. Using **tasks.register** does not automatically guarantee configuration cache compatibility; declaring **@OutputFile** does not automatically make every task cacheable.

Try:

~~~bash
./gradlew --configuration-cache :app:generateGreeting
./gradlew --configuration-cache :app:generateGreeting
~~~

Read the warnings/error reports if a custom plugin accesses unsupported state. In the lab, the task action is designed to use only managed inputs/outputs, making it configuration-cache friendly.

### 16.4. Validating Plugins with validatePlugins

The Gradle Plugin Development Plugin provides a validation task for plugin types:

~~~bash
./gradlew -p buildSrc validatePlugins
~~~

For some buildSrc layouts, this task helps detect unannotated task getters, task property issues, or build logic API problems. Do not claim **validatePlugins** guarantees all business behavior, caching, and concurrency are bug-free. Functional tests/Gradle TestKit are also needed when a plugin becomes a critical part of CI.

## 17. Troubleshooting Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **Plugin with id 'demo.greeting' not found** | Missing descriptor/class in buildSrc, wrong ID, or build logic compile error | Check buildSrc/build.gradle, gradlePlugin registration, class name, and buildSrc errors |
| **Could not find method greeting()** | Plugin not applied to the project or extension has a different name | Check **plugins { id 'demo.greeting' }** and **extensions.create("greeting", ...)** |
| **Could not get unknown property recipient** | Wrong managed getter name or wrong DSL syntax | Check **getRecipient()** and Groovy/Kotlin syntax |
| **Task 'generateGreeting' not found** | Plugin applied in a different project, task registered conditionally, or wrong task path | Use **:app:tasks --all** and target the right project |
| **Configuration with name 'greetingTools' not found** | Plugin not applied, wrong scope name, or registration error | Check **dependencyScope("greetingTools")** and where dependencies are declared |
| **Cannot resolve configuration implementation** | **implementation** is a dependency scope, not resolvable | Use **runtimeClasspath/compileClasspath** or a custom resolvable config |
| Cannot resolve **greetingToolClasspath** | Repository, DNS, TLS, version, or credentials issue | Check Maven Central/mirror and exact resolution error |
| **No value available** error | Task property lacks a convention or was not set | Add a **convention** or configure the required extension input |
| File created at unexpected path | buildDirectory changed or extension outputFile overridden | Print/inspect the property; do not hardcode **projectDir/build** |
| Task always runs even when inputs do not change | Inputs/outputs not properly declared or external side effects | Use @Input/@OutputFile; avoid writing files outside the model |
| Task prints no log on second run | UP-TO-DATE or cached, not a missing plugin | Check task report and output file; use --rerun-tasks to observe the action |
| Plugin makes **help** slow | Resolving dependencies/IO/realizing tasks in apply | Switch to Provider, register, and task actions |
| **A task's properties are not valid** | Custom task getter missing annotation or using wrong annotation | Run **validatePlugins** and fix managed properties |
| **Configuration cache problems found** | Task action accesses Project or unsupported state | Pass data via Property; separate config from execution |
| Plugin adds Maven repo causing FAIL mode | Violates centralized repositories policy | Put approved repositories in settings; do not bypass policy |
| **No matching variant** when fetching JAR | Mismatched producer/consumer attributes/capabilities | Check outgoing/resolvable configurations and metadata |
| **Java 17 toolchain not found** | JDK 17 missing/provisioning not configured | Install/configure Java toolchain properly; do not fake versions |
| Dependent task runs with no output | Task did not create the file, was SKIPPED, or consumer lacks dependency | Model @OutputFile/@InputFile and task wiring |
| Two modules unexpectedly share one recipient | Plugin uses mutable static/global state instead of per-Project extension | Use Project-scoped extensions and Properties |

### 17.1. Outside-In Diagnostic Process

~~~text
Task, extension, or configuration does not exist?
             |
             v
1. Correct Project path and Gradle Wrapper?
             |
             v
2. Was the Plugin ID resolved and applied to that project?
             |
             v
3. If custom plugin: did buildSrc/build-logic build cleanly?
             |
             v
4. Which extension, configuration, and task names does Plugin.apply create?
             |
             v
5. Does the project build.gradle configure the extension validly?
             |
             v
6. Does the dependency scope exist, and is the right configuration being resolved?
             |
             v
7. Is the task selected in the graph, with complete inputs/outputs?
             |
             v
8. Inspect stdout, logs, task outcome, and configuration cache warnings
~~~

Diagnostic commands:

~~~bash
./gradlew --version
./gradlew projects
./gradlew :app:tasks --all
./gradlew help --task :app:generateGreeting
./gradlew :app:dependencies --configuration greetingToolClasspath
./gradlew :app:generateGreeting --info
./gradlew :app:generateGreeting --stacktrace
./gradlew -p buildSrc validatePlugins
~~~

When an actual error occurs, read **the first exception along with its root cause**; do not delete **~/.gradle** or add arbitrary repositories before determining why the plugin/module failed to resolve.

## 18. Extended Exercises

### Exercise 1 — Identify Plugin Contributions

In the lab, record:

- Which tasks come from **java-library** and **application**?
- Which tasks come from **demo.greeting**?
- Who creates the **java**, **application**, and **greeting** extensions?
- Who creates the **implementation** configuration? Who creates **greetingTools**?

Answers must be scoped per project; do not merge :core and :app into a single task container.

### Exercise 2 — Change the Convention, Keep the Override

Change the default recipient in **GreetingPlugin** from **Gradle** to **Team**. Re-run **:core:generateGreeting** and **:app:generateGreeting**. Why does :core's content change while :app still prints **Java 17**? Verify using the output files, not just task logs.

### Exercise 3 — Change Output File via Extension

In app:

~~~groovy
greeting {
    outputFile.set(layout.buildDirectory.file('generated/new-message.txt'))
}
~~~

Run **:app:generateGreeting** and verify the new file. Do not edit the Java task class since the extension already provides an API to configure output.

### Exercise 4 — Add a Tool Dependency

Add another valid artifact to **greetingTools** and run **:app:showGreetingTools**. Verify that the count/names of JARs change while **:app:run** still only needs Java application dependencies. If the tool has transitive dependencies, the JAR count can exceed the number of dependency declarations.

### Exercise 5 — Remove the Plugin and Observe Errors

Temporarily remove **id 'demo.greeting'** from app while keeping:

~~~groovy
greeting {
    recipient.set('Java 17')
}
~~~

or keeping:

~~~groovy
dependencies {
    greetingTools 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

Run Gradle; classify the missing extension/configuration errors. Revert to restore.

### Exercise 6 — Convert an Eager Task to Lazy

An old plugin wrote:

~~~groovy
tasks.create('oldReport') {
    doLast { println 'old' }
}
~~~

Try converting it to **tasks.register('oldReport')**, wiring dependencies via TaskProvider, and using **tasks.named** to configure from a module. Verify **help** does not need to perform task work.

### Exercise 7 — Build a Java Convention Plugin

Write a custom plugin using **java-library**, setting a Java 17 toolchain and UTF-8 encoding, then apply it to two modules. Distinguish a **convention plugin** (standardizing builds) from **Property.convention** (default for a property).

### Exercise 8 — Output Producer–Consumer Problem

Create a consumer task that reads **greeting.outputFile** using **@InputFile RegularFileProperty**, wiring the provider from **GenerateGreetingTask.outputFile** to the consumer task. That gives Gradle producer output and consumer input information to build the proper dependency. Do not retrieve the file at configuration time and read it directly.

## 19. Self-Check Questions

1. Why is **application { ... }** not a built-in block available in every Project?
2. Which plugin typically provides the **run** task?
3. How does **Plugin.apply(Project)** differ from **@TaskAction**?
4. Why should a plugin prefer **tasks.register** over **tasks.create** for optional tasks?
5. What is an **Extension** and why do typed Properties make a DSL easier to maintain?
6. How does **Property.convention(value)** differ from **Property.set(value)** in terms of default semantics?
7. Is the **implementation** configuration declarable, resolvable, or consumable?
8. Why is **greetingToolClasspath** separated from **greetingTools**?
9. Does applying a plugin to :core automatically add tasks to :app?
10. Does **apply false** mean the plugin's tasks are already present at root?
11. If a task action uses Project to resolve a configuration, what problem can occur with the configuration cache?
12. Does adding a **greetingTools** dependency automatically make the Java app see that JAR at compile time?
13. Is the Java toolchain an extension, a task, or a configuration?
14. When a task reports **UP-TO-DATE**, does that mean plugin application failed?
15. Why shouldn't custom plugins add repositories on their own against policy?
16. How does a **convention plugin** differ from **Property.convention**?
17. If you want to process the output file of another task, should you use **Provider/Property** or a static variable?
18. Where is the **demo.greeting** plugin resolved from in the lab?

**Answer Key:** (1) the application plugin creates the extension; (2) Application plugin; (3) apply configures the model, TaskAction does work when the task runs; (4) avoids eager task realization; (5) a typed DSL object; (6) convention is an overridable default; (7) declarable; (8) declaration scope vs. resolvable classpath; (9) no; (10) no; (11) not configuration-cache safe and may resolve too early; (12) no; (13) the **java** extension contains toolchain settings; (14) no, the task simply did not need to re-run; (15) centralized repository policy and security; (16) one is a plugin establishing standards, the other is a property default; (17) Provider/Property and input/output wiring; (18) buildSrc of the main build.

## 20. Application Checklist and References

Before using or writing a Gradle plugin in a real repository:

- [ ] Plugin ID exists and is applied to the **right project**.
- [ ] Plugin/Gradle/JDK versions are compatible; external plugin repositories are configured securely.
- [ ] Task names, group, description, and task paths are clear.
- [ ] Tasks are registered with **register**, configured with **named/configureEach** where possible.
- [ ] Task inputs/outputs are declared using **Property** and accurate annotations.
- [ ] Extensions have managed getters and names that do not conflict with other plugins.
- [ ] Default values use **convention** if users need override rights.
- [ ] Custom configurations each serve only one appropriate role; never mistakenly resolve a dependency scope.
- [ ] Distinguish **dependencyResolutionManagement** from **pluginManagement**.
- [ ] Do not resolve dependencies or perform heavy I/O inside **apply()**.
- [ ] Do not access Project state unsafely from task actions.
- [ ] Task graph, dependencies, and producer/consumer wiring are verified.
- [ ] Tested on the Gradle Wrapper with **tasks**, **dependencies**, **build**, and **validatePlugins**.
- [ ] Tested both default conventions and user overrides across at least two projects.
- [ ] Reviewed configuration cache, UP-TO-DATE behavior, security, and build performance before adopting the plugin in CI.

### Official Gradle Documentation

- [Introduction to Plugins](https://docs.gradle.org/current/userguide/plugins.html)
- [Implementing Gradle Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html)
- [Gradle Plugin Development Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html)
- [Pre-compiled Script Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html)
- [Convention Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_convention.html)
- [Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html)
- [Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html)
- [Custom Gradle Types / Managed Properties](https://docs.gradle.org/current/userguide/custom_gradle_types.html)
- [Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html)
- [Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html)
- [Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html)

**Conclusion:** **A plugin is the unit that extends the Gradle Project model.** When applied, it can provide **tasks to do work**, **extensions for users to configure**, **configurations to manage dependencies**, and **conventions for sensible default values**. build.gradle authors need to understand which element comes from which plugin, at which scope, and in which phase it is used. Good plugins register tasks lazily, wire data with managed properties, keep configuration roles clear, and avoid side effects inside apply. As a result, multi-module Java 17 builds can share logic while remaining easy to verify, optimize, and maintain.
