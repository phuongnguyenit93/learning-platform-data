# Declaring Plugin ID, implementationClass, and Metadata in Gradle

## 1. Problem: having a Plugin<Project> class, yet consumers cannot apply the plugin

A development team writes a Java class implementing `org.gradle.api.Plugin<Project>` and compiles it into a JAR, yet when another project declares:

~~~kotlin
plugins {
    id("dev.example.hello") version "1.0.0"
}
~~~

Gradle may report:

~~~text
Plugin [id: 'dev.example.hello', version: '1.0.0'] was not found
~~~

Or it finds the plugin ID, yet fails to load the implementation class when applying it. The cause is usually not the `apply(Project)` code itself, but **a mismatch across three layers of identity and metadata**:

1. **Plugin ID** — the logical name requested by consumers, e.g., `dev.example.hello`.
2. **Implementation class** — the Java class implementing the plugin, e.g., `dev.example.gradle.HelloPlugin`.
3. **Packaging and publishing metadata** — the descriptor file `META-INF/gradle-plugins/<plugin-id>.properties` inside the JAR, together with the **plugin marker module** if consumers resolve the plugin via `plugins { id(...) version ... }` from Maven/Plugin Portal.

For a binary plugin to apply reliably in another build, you must understand and verify **all three**, rather than just copying Java classes into a JAR.

This lesson belongs to the **Plugin Development** topic of the **Gradle Build Tool** module, focusing directly on **declaring plugin id, implementationClass, and metadata**. The examples throughout use Java 17, Gradle Kotlin DSL, `java-gradle-plugin`, `maven-publish`, a local Maven repository, and a consumer build that actually applies the plugin.

### 1.1. What will you be able to do after this lesson?

- Distinguish the declaration name in `gradlePlugin.plugins.create("hello")` from the plugin ID, Java package, class name, and Maven coordinates.
- Register `id` and `implementationClass` accurately via `java-gradle-plugin`.
- Understand how `pluginDescriptors` generates `META-INF/gradle-plugins/dev.example.hello.properties` and the role of the `implementation-class` key.
- Distinguish the **plugin descriptor inside the JAR** from the **plugin marker artifact in a Maven repository**.
- Understand the relationship between `pluginMaven` and `helloPluginMarkerMaven` created by Gradle when using `maven-publish`.
- Set supplementary metadata `displayName`, `description`, `tags`, and website/VCS fields when publishing.
- Know when Gradle uses `pluginManagement.repositories`, `pluginManagement.includeBuild`, or legacy `buildscript.classpath`.
- Build a runnable Java 17 binary plugin, publish it to a file-based Maven repository, and apply it via `plugins { ... }` from a consumer.
- Inspect the descriptor/class inside a JAR using pure JDK Java 17 (no external libraries).
- Diagnose missing markers, wrong `implementationClass` packages, JARs missing classes, duplicate plugin IDs, wrong Java versions, and mismatched metadata.
- Write a TestKit functional test and inspect publication files prior to promoting a release.

**Scope:** binary plugins implementing `Plugin<Project>`. Plugins at `Settings`/`Gradle` scope, precompiled script plugins, and other publishing methods are explained for contrast without replacing the main lab.

## 2. Identity model: four distinct names

First, look at a plugin registration example:

~~~kotlin
gradlePlugin {
    plugins {
        create("hello") {
            id = "dev.example.hello"
            implementationClass = "dev.example.gradle.HelloPlugin"
            displayName = "Example Hello Plugin"
            description = "Registers a simple greeting task"
        }
    }
}
~~~

And at the top of the producer build script:

~~~kotlin
group = "dev.example"
version = "1.0.0"
~~~

If the producer project has `rootProject.name = "hello-plugin"`, we have **names with distinct roles**:

| Value | Meaning | Where it appears |
| --- | --- | --- |
| `hello` | Internal **declaration name** inside the `gradlePlugin.plugins` container | Producer build script |
| `dev.example.hello` | Public **Plugin ID** applied by consumers | `plugins { id("dev.example.hello") }` |
| `dev.example.gradle.HelloPlugin` | **Fully qualified implementation class** | `implementationClass` and plugin descriptor |
| `dev.example:hello-plugin:1.0.0` | Default **Maven implementation module** of the producer project | Repository hosting the implementation JAR |
| `dev.example.hello:dev.example.hello.gradle.plugin:1.0.0` | **Plugin marker module** following `id:id.gradle.plugin:version` | Repository enabling plugin ID resolution |
| `Example Hello Plugin` | Human-readable display name for plugin discovery | Descriptive metadata/Plugin Portal |
| `1.0.0` | Publication/plugin release version | Consumer `version "1.0.0"` |

This is the core point: **a plugin ID is not a Java class name; nor is a plugin ID the Maven artifactId of the implementation JAR**.

### 2.1. What is create("hello") used for?

`create("hello")` names an element in the `gradlePlugin.plugins` container. This name must be unique **within the producer plugin project** and Gradle uses it when generating task/publication names, for example:

~~~text
helloPluginMarkerMaven
~~~

It does **not** become the default public ID once you declare:

~~~kotlin
id = "dev.example.hello"
~~~

Consumers will write `id("dev.example.hello")`, not `id("hello")` unless another plugin actually has that ID.

### 2.2. A Plugin ID is not a Java package

A plugin ID may look like a package following reverse-DNS conventions, yet Gradle does not derive the implementation class's `package` from it.

~~~text
Plugin ID:           dev.example.hello
Java package:        dev.example.gradle
Implementation type: dev.example.gradle.HelloPlugin
~~~

The three strings do not have to match. **What is mandatory is that the metadata declares the exact implementationClass actually present in the artifact**.

### 2.3. Where does the plugin version come from?

In the example:

~~~kotlin
group = "dev.example"
version = "1.0.0"
~~~

`project.version` sets the publication version. Consumers use `version "1.0.0"` to resolve the plugin marker at the same version. You do not set a separate `version` inside `create("hello")` as an always-independent public field; Maven publication/Plugin Portal workflows take the version from the project publication.

### 2.4. Rules for choosing a plugin ID

Use a clearly namespaced ID, such as:

~~~text
dev.example.hello
dev.example.java-quality
io.example.codegen
~~~

Conventions:

- Use an organization-owned reverse-domain/namespace to avoid collisions.
- Use simple, stable, meaningful characters; avoid names easily confused with core plugins.
- Do not squat on Gradle-reserved namespaces or names owned by other organizations.
- Do not embed versions into the plugin ID like `dev.example.hello.v1` unless product policy genuinely requires two separate plugin IDs.
- Changing a plugin ID is a **breaking change** for `plugins { }` users, requiring a deprecation/alias/migration plan if already released.

Do not infer the exact rules of every plugin repository solely from Java package syntax: a plugin ID must satisfy the validators and policies of Gradle and the target publishing platform.

## 3. What contract must the implementation class obey?

A minimal Java binary plugin looks like:

~~~java
package dev.example.gradle;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class HelloPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        project.getLogger().lifecycle("Hello plugin applied");
    }
}
~~~

This is an **illustrative snippet**, having no task yet and not constituting the entire lab project. Key points:

1. The class is `public`, and `HelloPlugin` must match case exactly.
2. Its package is declared `dev.example.gradle`, so its fully qualified name is `dev.example.gradle.HelloPlugin`.
3. The class implements `Plugin<Project>`.
4. Gradle calls `apply(Project)` when the plugin is **applied**, normally during the configuration phase.
5. The class is loaded by Gradle's plugin classloader, not via a JVM application `main(String[])`.
6. The class has a suitable constructor for Gradle to instantiate it (e.g., a simple class with the default public no-arg constructor).
7. The classfile must be compatible with **the JVM running Gradle**, not only the application's target JDK.
8. Code should configure the project lazily, avoiding eager task creation and not accessing mutable state of other projects unnecessarily.

### 3.1. implementationClass does not contain .java or .class

Right:

~~~kotlin
implementationClass = "dev.example.gradle.HelloPlugin"
~~~

Wrong:

~~~kotlin
implementationClass = "dev/example/gradle/HelloPlugin.class"
~~~

Wrong:

~~~kotlin
implementationClass = "dev.example.gradle.HelloPlugin.java"
~~~

These are **intentionally wrong examples**. The value must be the **binary class name**, with dots separating package/class, not a filesystem path.

### 3.2. Can an implementation class implement Plugin<Settings>?

Gradle supports plugins across multiple scopes, typically:

| Target type | Application scope | Example use case |
| --- | --- | --- |
| `Plugin<Project>` | A single project | Tasks, extensions, dependencies, Java conventions |
| `Plugin<Settings>` | Settings | Repositories, including projects, plugin management |
| `Plugin<Gradle>` | Gradle object/init context | Appropriate global initialization/monitoring logic |

The hands-on exercise uses `Plugin<Project>` and applies it in `consumer/build.gradle.kts`. Do not apply a `Project`-targeted class inside a settings plugins block and blame `implementationClass`; when designing a settings plugin, use the right generic target/interface/lifecycle.

### 3.3. implementationClass need not match a script file name

A binary plugin `HelloPlugin.java` usually resides at:

~~~text
src/main/java/dev/example/gradle/HelloPlugin.java
~~~

By contrast, a precompiled script plugin has a file `hello.gradle.kts` that Gradle automatically compiles into a different plugin implementation. **Do not mix the two workflows**: binary plugins here need `implementationClass` registered explicitly, while precompiled script plugins use script-driven ID and class generation.

## 4. Plugin descriptor: metadata inside the JAR

Gradle identifies the implementation class via a **plugin descriptor** at the path:

~~~text
META-INF/gradle-plugins/<plugin-id>.properties
~~~

For ID `dev.example.hello`, the descriptor sits at:

~~~text
META-INF/gradle-plugins/dev.example.hello.properties
~~~

With main content:

~~~properties
implementation-class=dev.example.gradle.HelloPlugin
~~~

**Note the hyphen:** the key in the descriptor file is `implementation-class`, while in the Kotlin DSL it is `implementationClass`. These are two representations of the **same mapping**, not a typo.

### 4.1. Having a descriptor does not mean the JAR is published

When `java-gradle-plugin` registers a plugin, it creates the `pluginDescriptors` task and puts descriptors into the output JAR. This is metadata **inside the implementation JAR**.

You can check:

~~~bash
gradle pluginDescriptors jar
jar --list --file build/libs/hello-plugin-1.0.0.jar
~~~

Look for:

~~~text
META-INF/gradle-plugins/dev.example.hello.properties
dev/example/gradle/HelloPlugin.class
dev/example/gradle/HelloTask.class
~~~

Other directory entries may appear; ordering is not a contract. If the descriptor exists yet the implementation class is missing, the plugin still cannot be loaded.

### 4.2. Why shouldn't you write descriptors manually in normal cases?

You can manually create `src/main/resources/META-INF/gradle-plugins/...properties` if not using the plugin development plugin, but it is very error-prone:

- Naming the file with the wrong ID.
- Writing the wrong `implementation-class`.
- Forgetting to package the class into the JAR.
- Creating duplicate descriptors when `java-gradle-plugin` also generates the file.
- Forgetting the Maven plugin marker when publishing.
- Missing standard validation/TestKit metadata tasks.

**Recommendation:** use `java-gradle-plugin` to generate descriptors from a **single source of truth** in `gradlePlugin { plugins { ... } }`.

### 4.3. Does the descriptor store displayName/description?

Typically a plugin descriptor `*.properties` file needs the `implementation-class` mapping. Display metadata for the Plugin Portal like `displayName`, `description`, and `tags` are **not** property keys to put inside this file.

That explains why a JAR can have an accurate descriptor yet lack descriptive details when published, or conversely a publication can have a great description yet fail to load its implementation class.

## 5. Plugin marker artifact: metadata in the repository

If a consumer uses:

~~~kotlin
plugins {
    id("dev.example.hello") version "1.0.0"
}
~~~

Gradle only sees **plugin ID + version** and does not know the Maven coordinates of the implementation JAR. To resolve via plugin repositories, Gradle searches for a **plugin marker artifact** following the convention:

~~~text
groupId    = plugin.id
artifactId = plugin.id.gradle.plugin
version    = requested version
~~~

In our example:

~~~text
dev.example.hello:dev.example.hello.gradle.plugin:1.0.0
~~~

The marker module (typically a Maven POM) declares a dependency on the **implementation module**:

~~~text
dev.example:hello-plugin:1.0.0
~~~

Gradle then resolves the implementation JAR and reads the descriptor to load the class.

### 5.1. Diagram of the path from consumer to code

~~~text
consumer/build.gradle.kts
plugins {
  id("dev.example.hello") version "1.0.0"
}
           |
           v
pluginManagement repositories
           |
           v
Marker GAV:
dev.example.hello:dev.example.hello.gradle.plugin:1.0.0
           |
           v
Marker POM dependency:
dev.example:hello-plugin:1.0.0
           |
           v
Implementation JAR:
hello-plugin-1.0.0.jar
           |
           v
META-INF/gradle-plugins/dev.example.hello.properties
  implementation-class=dev.example.gradle.HelloPlugin
           |
           v
dev.example.gradle.HelloPlugin implements Plugin<Project>
           |
           v
apply(Project) -> register pluginHello task
~~~

**A plugin marker is not a descriptor:** the marker is **artifact/module metadata for resolution**, while the descriptor is **a file inside the implementation JAR for runtime class loading**.

### 5.2. Marker coordinates differ from implementation coordinates

| Component | Example |
| --- | --- |
| Plugin ID | `dev.example.hello` |
| Plugin version | `1.0.0` |
| Marker group | `dev.example.hello` |
| Marker artifact | `dev.example.hello.gradle.plugin` |
| Marker module GAV | `dev.example.hello:dev.example.hello.gradle.plugin:1.0.0` |
| Implementation group | `dev.example` |
| Implementation artifact | `hello-plugin` |
| Implementation GAV | `dev.example:hello-plugin:1.0.0` |
| Runtime class | `dev.example.gradle.HelloPlugin` |

If the plugin project has a different name, the implementation artifact can differ; the marker dependency must point to the right publication. Do not deduce the implementation artifactId from the plugin ID.

### 5.3. How are plugin markers generated automatically?

When combining:

~~~kotlin
plugins {
    `java-gradle-plugin`
    `maven-publish`
}
~~~

Gradle automatically configures publications when `gradlePlugin.automatedPublishing` remains enabled by default:

- One main publication named `pluginMaven` containing the implementation component/JAR.
- One marker publication for **each plugin declaration**, named `<declarationName>PluginMarkerMaven`. With `create("hello")`, the name is usually `helloPluginMarkerMaven`.

There is no need to write a marker POM manually in the lab. If you explicitly set `automatedPublishing = false` or heavily customize publications, you must manage the corresponding artifacts/markers yourself; do not assume the plugin will still resolve via `plugins { }`.

### 5.4. What if you publish the JAR but forget the marker?

A consumer using:

~~~kotlin
plugins {
    id("dev.example.hello") version "1.0.0"
}
~~~

may report plugin not found even though `hello-plugin-1.0.0.jar` already sits in the repository. Gradle does not guess `dev.example:hello-plugin` from ID `dev.example.hello`.

You can use `pluginManagement.resolutionStrategy.eachPlugin { useModule(...) }` as a controlled manual mapping workaround; however, for new plugins you should **publish standard markers** with `java-gradle-plugin`.

## 6. Additional metadata in gradlePlugin

A fuller declaration:

~~~kotlin
gradlePlugin {
    plugins {
        create("hello") {
            id = "dev.example.hello"
            implementationClass = "dev.example.gradle.HelloPlugin"
            displayName = "Example Hello Plugin"
            description = "Registers a reproducible greeting task"
            tags = listOf("example", "build-logic", "verification")
        }
    }
}
~~~

### 6.1. What are those fields for?

| Field | Required to load plugin? | Role |
| --- | --- | --- |
| `id` | Yes | Public plugin identity |
| `implementationClass` | Yes | Class Gradle instantiates/applies |
| `displayName` | Not a runtime mapping | Human-readable name for plugin listings |
| `description` | Not a runtime mapping | Functionality description, aids discoverability |
| `tags` | Not a runtime mapping | Topics/categories for the Plugin Portal |
| Project `group`, `version` | Essential when publishing | Maven implementation coordinates/release |
| `website`, `vcsUrl` | Portal publish metadata | Project/source repository links when using Plugin Publish Plugin |

In the lab publishing to a **local Maven repo**, `displayName/description/tags` are declared for illustration. When running the plugin from an included build or local JAR, the presence of tags **does not alter `apply` behavior**.

### 6.2. Where are website and vcsUrl placed?

With the Plugin Publish Plugin on supported versions, `gradlePlugin` has project-level metadata:

~~~kotlin
gradlePlugin {
    website = providers.gradleProperty("pluginWebsite")
        .orElse("https://example.org/gradle-plugins")
        .get()
    vcsUrl = providers.gradleProperty("pluginVcsUrl")
        .orElse("https://example.org/gradle-plugins/source")
        .get()
}
~~~

This snippet **illustrates configuration** and is not part of the runnable lab project. The `example.org` URLs are reserved example domains, not real plugin publication pages. When publishing publicly, use your **project's real** website/VCS URLs in accordance with policy and verify links.

### 6.3. Metadata cannot fix broken code

If the description says "Java 17 support" yet the JAR is compiled at major version 65, the plugin still will not run on a Java 17 Gradle JVM. If `implementationClass` is wrong, a polished `displayName` or `tags` will not help load the class. Build pipelines must verify the **runtime descriptor**, classfile, marker POM, and consumer behavior separately.

## 7. Complete Java 17 project: plugin producer and consumer

This section creates **a real Gradle binary plugin**, publishes it locally, and lets a consumer apply it by ID. There are no third-party libraries beyond Gradle core APIs; the Maven repository uses a workspace file path and requires no public account.

### 7.1. Directory tree

~~~text
plugin-id-metadata-lab/
├── plugin/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/
│       └── main/
│           └── java/
│               └── dev/
│                   └── example/
│                       └── gradle/
│                           ├── HelloPlugin.java
│                           └── HelloTask.java
├── consumer/
│   ├── settings.gradle.kts
│   └── build.gradle.kts
└── verifier/
    └── PluginDescriptorCheck.java
~~~

After publishing, the following will also appear:

~~~text
plugin/build/
├── libs/hello-plugin-1.0.0.jar
└── repo/
    └── (Maven implementation + marker modules)
~~~

**Requirements:** JDK 17, a Gradle release compatible with the JVM/Gradle Java plugin APIs, and network/caches for the Gradle distribution if needed. All Java code uses Java 17-compatible APIs. If the project does not yet have a Wrapper, example commands `gradle -p ...` assume Gradle is installed on PATH; for real projects, generate, pin, and commit a Wrapper.

### 7.2. plugin/settings.gradle.kts

~~~kotlin
rootProject.name = "hello-plugin"
~~~

`rootProject.name` forms the default implementation artifact name (`hello-plugin`). It does **not** determine the plugin ID; the ID is set separately in `gradlePlugin`.

### 7.3. plugin/build.gradle.kts — full version

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    `java-gradle-plugin`
    `maven-publish`
}

group = "dev.example"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
    options.encoding = "UTF-8"
}

gradlePlugin {
    plugins {
        create("hello") {
            id = "dev.example.hello"
            implementationClass = "dev.example.gradle.HelloPlugin"
            displayName = "Example Hello Plugin"
            description = "Adds a greeting task to a Gradle project"
            tags = listOf("example", "build-logic", "verification")
        }
    }
}

publishing {
    repositories {
        maven {
            name = "lab"
            url = uri(layout.buildDirectory.dir("repo"))
        }
    }
}
~~~

Explanation:

- `java-gradle-plugin` is the core plugin supporting binary Gradle plugin development: adds Java/Gradle API support and registers descriptor/validation/testing tasks.
- `maven-publish` registers publish tasks and coordinates with `java-gradle-plugin` to create **implementation publication + marker publication**.
- `group/version` define the release identity.
- `toolchain=17`/`options.release=17` control bytecode; the plugin class must be runnable within a supported Gradle daemon JVM.
- `create("hello")` is the **declaration name**.
- `id="dev.example.hello"` is the public plugin ID.
- `implementationClass="dev.example.gradle.HelloPlugin"` matches the Java source in section 7.4.
- `displayName/description/tags` are human-facing metadata and are not placed in the `implementation-class` descriptor key.
- `publishing.repositories.maven` points to `plugin/build/repo` and does not upload to the Internet.
- There is no need to manually create a `MavenPublication`/marker POM for the lab; Gradle handles it when automated publishing is enabled.

**Runnability:** The code above is **the entire** `plugin/build.gradle.kts`. Do not append a second `plugins { }` block with the same purpose to this file.

### 7.4. plugin/src/main/java/dev/example/gradle/HelloPlugin.java

~~~java
package dev.example.gradle;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class HelloPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        project.getTasks().register(
                "pluginHello",
                HelloTask.class,
                task -> {
                    task.setGroup("verification");
                    task.setDescription(
                            "Prints a deterministic plugin greeting");
                    task.getRecipient().convention("Gradle");
                }
        );
    }
}
~~~

This is the implementation class declared in `implementationClass`. It:

1. Properly implements `Plugin<Project>`.
2. Has an appropriate default constructor.
3. Only affects the **Project that applied the plugin**.
4. Registers `pluginHello` lazily with `TaskContainer.register(...)`, not eager `create(...)`.
5. Passes the default input to the task via a Gradle `Property<String>`.
6. Does not capture `Project` inside `@TaskAction`.
7. Does not run the task immediately during `apply`; the task action runs only when requested.

### 7.5. plugin/src/main/java/dev/example/gradle/HelloTask.java

~~~java
package dev.example.gradle;

import org.gradle.api.DefaultTask;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.TaskAction;

public abstract class HelloTask extends DefaultTask {
    @Input
    public abstract Property<String> getRecipient();

    @TaskAction
    public void sayHello() {
        String recipient = getRecipient().get();
        getLogger().quiet("PLUGIN_HELLO=Hello, " + recipient + "!");
    }
}
~~~

Why use a task type instead of `doLast { ... }` capturing project?

- `@Input` declares the data consumed by the task so Gradle can track it.
- `Property<String>` provides lazy configuration and a default via `convention("Gradle")`.
- `@TaskAction` reads the input from the task itself without accessing the Gradle Project API at runtime.
- `getLogger().quiet(...)` prints the message at QUIET level, so it remains visible even when running with `--quiet`.
- No output is declared because the task only logs; it is not a cacheable artifact-producing task.
- TestKit/`validatePlugins` can check task class metadata at an appropriate level.

### 7.6. Building the plugin and running validation

From the `plugin-id-metadata-lab` directory:

~~~bash
gradle -p plugin clean build
gradle -p plugin pluginDescriptors
gradle -p plugin validatePlugins
~~~

Explanation:

- `build` compiles Java plugin classes and builds the JAR following the Java Gradle Plugin Development task graph.
- `pluginDescriptors` generates descriptors from `gradlePlugin.plugins`.
- `validatePlugins` checks several rules for plugin/task implementations, such as annotations on task properties; it does not automatically run full consumer integration tests.
- If `validatePlugins` reports errors, fix the code/annotations; do not disable the validator just to publish.
- Do not run `pluginDescriptors` manually before every `build` when the task graph already includes it; it is listed separately here for learning/investigation.

### 7.7. Inspecting the output JAR

~~~bash
jar --list --file plugin/build/libs/hello-plugin-1.0.0.jar
~~~

Look for:

~~~text
META-INF/gradle-plugins/dev.example.hello.properties
dev/example/gradle/HelloPlugin.class
dev/example/gradle/HelloTask.class
~~~

The descriptor file must have **the exact key**:

~~~properties
implementation-class=dev.example.gradle.HelloPlugin
~~~

If `unzip` is available:

~~~bash
unzip -p plugin/build/libs/hello-plugin-1.0.0.jar \
  META-INF/gradle-plugins/dev.example.hello.properties
~~~

Some JARs contain additional manifests, directory entries, or compiled metadata; they do not affect the logic of verifying these three core paths.

## 8. Java 17 verifier reading the descriptor without running Gradle

This is **a standalone Java program using the JDK standard library** to inspect the plugin JAR. It has no Gradle API dependency and lets you verify the plugin ID mapping **before running a consumer**.

Create `verifier/PluginDescriptorCheck.java`:

~~~java
import java.io.InputStream;
import java.util.Properties;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

public final class PluginDescriptorCheck {
    private PluginDescriptorCheck() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: PluginDescriptorCheck <jar> <plugin-id>");
        }

        String jarPath = args[0];
        String pluginId = args[1];
        String descriptorName =
                "META-INF/gradle-plugins/" + pluginId + ".properties";

        try (JarFile jar = new JarFile(jarPath)) {
            JarEntry descriptor = jar.getJarEntry(descriptorName);
            if (descriptor == null) {
                throw new IllegalStateException(
                        "Missing descriptor: " + descriptorName);
            }

            Properties metadata = new Properties();
            try (InputStream stream = jar.getInputStream(descriptor)) {
                metadata.load(stream);
            }

            String impl = metadata.getProperty("implementation-class");
            if (impl == null || impl.isBlank()) {
                throw new IllegalStateException(
                        "Missing implementation-class value");
            }

            String classEntryName =
                    impl.replace('.', '/') + ".class";
            if (jar.getJarEntry(classEntryName) == null) {
                throw new IllegalStateException(
                        "Missing implementation class: " + classEntryName);
            }

            System.out.println("PLUGIN_ID=" + pluginId);
            System.out.println("IMPLEMENTATION_CLASS=" + impl);
            System.out.println("DESCRIPTOR_AND_CLASS=OK");
        }
    }
}
~~~

The program checks:

1. The JAR exists/is readable (otherwise `JarFile` throws an exception).
2. A descriptor with the exact plugin ID is present.
3. The descriptor has a non-blank `implementation-class` key.
4. The corresponding class exists inside the JAR.
5. Exit code is non-zero if checks fail, making it suitable for CI.

**Limitation:** Having the class entry does not prove the class properly implements `Plugin<Project>`, has compatible bytecode, or loads cleanly with the Gradle API. `validatePlugins`, consumer builds, and TestKit are still required.

### 8.1. Running the verifier on Linux/macOS

~~~bash
mkdir -p verifier/out

javac --release 17 -d verifier/out \
  verifier/PluginDescriptorCheck.java

java -cp verifier/out PluginDescriptorCheck \
  plugin/build/libs/hello-plugin-1.0.0.jar \
  dev.example.hello
~~~

If the plugin JAR was built properly as in section 7, **stdout of the Java program**:

~~~text
PLUGIN_ID=dev.example.hello
IMPLEMENTATION_CLASS=dev.example.gradle.HelloPlugin
DESCRIPTOR_AND_CLASS=OK
~~~

### 8.2. Running the verifier on Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force verifier\out | Out-Null

javac --release 17 -d verifier\out verifier\PluginDescriptorCheck.java

java -cp verifier\out PluginDescriptorCheck plugin\build\libs\hello-plugin-1.0.0.jar dev.example.hello
~~~

Expected stdout is the same as section 8.1.

### 8.3. Checking plugin bytecode with javap

~~~bash
javap -verbose \
  -classpath plugin/build/libs/hello-plugin-1.0.0.jar \
  dev.example.gradle.HelloPlugin
~~~

Look for:

~~~text
minor version: 0
major version: 61
~~~

Java 17 normally produces class major version 61. Java 21 is major 65; a plugin compiled targeting 21 **will not run** inside a Java 17 Gradle daemon JVM. Do not confuse the plugin's bytecode target with the consumer project's Java application runtime/toolchain.

## 9. Publishing the plugin and marker to a local Maven repository

### 9.1. Publish both implementation and marker

~~~bash
gradle -p plugin publish
~~~

Because the producer has `maven-publish` and `publishing.repositories.maven { name = "lab" }`, the aggregate `publish` task publishes configured Maven publications into `plugin/build/repo`.

Two main artifact groups are expected:

~~~text
plugin/build/repo/
├── dev/example/hello-plugin/1.0.0/
│   ├── hello-plugin-1.0.0.jar
│   ├── hello-plugin-1.0.0.pom
│   └── hello-plugin-1.0.0.module
└── dev/example/hello/
    └── dev.example.hello.gradle.plugin/1.0.0/
        └── dev.example.hello.gradle.plugin-1.0.0.pom
~~~

Checksums, sources/docs JARs, and Maven metadata may also appear. The path under `dev/example/hello` comes from **marker group `dev.example.hello`**. The tree above illustrates the key artifacts, not every required file on every Gradle release.

### 9.2. Publication names and task names

With `create("hello")`, the Gradle development plugin + Maven Publish automatically creates:

~~~text
pluginMaven
helloPluginMarkerMaven
~~~

Useful tasks, following naming conventions:

~~~bash
gradle -p plugin tasks --all
gradle -p plugin generatePomFileForPluginMavenPublication
gradle -p plugin generatePomFileForHelloPluginMarkerMavenPublication
~~~

Task names may change if the declaration name or Gradle/publishing configuration changes. `tasks --all` is the actual way to check.

A way to publish each publication individually to the repository named `lab`:

~~~bash
gradle -p plugin publishPluginMavenPublicationToLabRepository
gradle -p plugin publishHelloPluginMarkerMavenPublicationToLabRepository
~~~

If you only publish the **implementation publication** and forget the marker, consumers using `plugins { }` may fail to find the plugin. For the lab, use `publish` to produce both, then inspect the repository.

### 9.3. Reading the marker POM

~~~bash
cat plugin/build/repo/dev/example/hello/dev.example.hello.gradle.plugin/1.0.0/dev.example.hello.gradle.plugin-1.0.0.pom
~~~

Specific XML namespaces, metadata, and wrapper comments vary by Gradle version. What you need to confirm is that the marker declares a dependency pointing to:

~~~text
dev.example:hello-plugin:1.0.0
~~~

The Maven marker does not need to contain compiled `HelloPlugin.class`; the class resides in the implementation JAR pulled in by resolution.

### 9.4. Checking Gradle Module Metadata

`hello-plugin-1.0.0.module` can describe variants and attributes of the implementation module. Read it if Gradle consumers fail to find a compatible variant or encounter JVM/Gradle attribute conflicts.

The presence of a marker POM **does not replace** checking that the implementation JAR contains the descriptor/class and is compatible with the consumer JVM.

## 10. Consumer applying the plugin via the plugins DSL

### 10.1. consumer/settings.gradle.kts

~~~kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("../plugin/build/repo")
        }
        gradlePluginPortal()
    }
}

rootProject.name = "hello-consumer"
~~~

Explanation:

- `pluginManagement.repositories` is used for **plugin resolution** in `plugins { }`.
- The local repository contains the **marker POM and implementation JAR** from the publish step.
- `gradlePluginPortal()` is listed as a fallback in the example; no Internet access is required if the plugin resolves completely from the local repo.
- The consumer root does not necessarily need `repositories { mavenCentral() }`, because plugin resolution and application/library dependency resolution are **two separate paths**.
- `pluginManagement { }` must sit in a valid position at the top of the settings script per Gradle syntax.
- The path `../plugin/build/repo` here is relative to `consumer`.

### 10.2. consumer/build.gradle.kts

~~~kotlin
plugins {
    id("dev.example.hello") version "1.0.0"
}
~~~

**This is the entire minimal consumer build script.** It needs no Java sources or external libraries to run the `pluginHello` task. When Gradle evaluates the consumer project, the plugin marker resolves the implementation JAR, the descriptor identifies the implementation class, Gradle invokes `apply(Project)`, and registers the task.

### 10.3. Running the consumer

From the `plugin-id-metadata-lab` directory:

~~~bash
gradle -p consumer pluginHello --quiet
~~~

With unchanged lab code, **stdout from the QUIET logger**:

~~~text
PLUGIN_HELLO=Hello, Gradle!
~~~

If `--quiet` is omitted, Gradle may add task labels/build summary; the main line is still emitted by `HelloTask.sayHello`.

### 10.4. Verifying the task was registered

~~~bash
gradle -p consumer tasks --all
~~~

You should see the `pluginHello` task in the consumer project after the plugin applies. If `plugins{ }` resolves successfully yet the task is missing:

- Check whether `HelloPlugin.apply` registers the task.
- Check task name/casing.
- Is there a condition in the plugin causing the task to register only when another core plugin is present?
- Was the plugin applied to a different project rather than the consumer root?
- Are there task collisions or configuration errors?

## 11. Testing local plugins without publishing: composite builds

While developing plugin source, you can use an **included plugin build** instead of publishing to Maven after every change.

In consumer settings, **replace** `pluginManagement.repositories` from section 10.1 with:

~~~kotlin
pluginManagement {
    includeBuild("../plugin")
}

rootProject.name = "hello-consumer"
~~~

The consumer build script when using an included plugin build can be written as:

~~~kotlin
plugins {
    id("dev.example.hello")
}
~~~

Gradle finds plugins registered by the included build. With this approach, **a marker publication in a Maven repository is not required**, because plugin resolution comes from the source plugin build.

**Important warning:** A consumer working with `includeBuild` only proves the plugin build/source can be applied in a composite. It **does not prove the marker artifact and POM publish correctly**. Before releasing, still test the binary consumer from the repository as in sections 9–10.

### 11.1. Two modes solve different problems

| Mode | What is needed? | What it verifies |
| --- | --- | --- |
| Included plugin build | `pluginManagement.includeBuild("../plugin")` | Source plugin can be registered/applied |
| Published plugin repository | Marker POM + implementation module/JAR/descriptor | Plugin ID/version can be resolved by external consumers |
| Legacy buildscript classpath | Implementation JAR and descriptor, explicit dependency | Apply class/ID via legacy mechanism, does not necessarily use marker |
| Plugin Portal | Plugin Publish Plugin, metadata/approval/credentials | Public users resolve plugin via the Portal |

Do not use source mode to conclude that a release marker is properly published.

### 11.2. Avoiding two conflicting definitions

If you include the source build and also resolve a published version at the same time, Gradle may prefer the included build under plugin resolution rules. In the lab, keep the two consumer settings **mutually exclusive**, or use two consumer test jobs/settings variants to verify independently.

## 12. Legacy apply(plugin=...) and buildscript classpath

A consumer **not using the plugins DSL** can declare the implementation artifact directly:

~~~kotlin
buildscript {
    repositories {
        maven {
            url = uri("../plugin/build/repo")
        }
    }
    dependencies {
        classpath("dev.example:hello-plugin:1.0.0")
    }
}

apply(plugin = "dev.example.hello")
~~~

This is an **alternative Kotlin DSL option for `consumer/build.gradle.kts`**, not used alongside `plugins { id(...) version ... }` in section 10.

Differences:

- `buildscript.dependencies.classpath` requires Maven implementation coordinates directly.
- `apply(plugin = "...")` requires the descriptor inside the implementation JAR to map ID to class.
- The consumer does not necessarily resolve the plugin marker module via the `plugins DSL` path.
- `pluginManagement.repositories` does not replace `buildscript.repositories`.
- Gradle recommends `plugins { }` for most modern cases because it clearly declares ID/version and plugin resolution.

With a source included build, the legacy buildscript path does not automatically switch into source mode; appropriate custom dependency/classpath wiring would be required.

## 13. Groovy DSL equivalents for producer and consumer

### 13.1. Producer build.gradle (Groovy)

~~~groovy
plugins {
    id 'java-gradle-plugin'
    id 'maven-publish'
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
        hello {
            id = 'dev.example.hello'
            implementationClass = 'dev.example.gradle.HelloPlugin'
            displayName = 'Example Hello Plugin'
            description = 'Adds a greeting task to a Gradle project'
            tags.addAll('example', 'build-logic', 'verification')
        }
    }
}

publishing {
    repositories {
        maven {
            name = 'lab'
            url = uri(layout.buildDirectory.dir('repo'))
        }
    }
}
~~~

Producer `settings.gradle`:

~~~groovy
rootProject.name = 'hello-plugin'
~~~

Java `HelloPlugin.java` and `HelloTask.java` remain unchanged; Groovy is only an **alternative DSL** for build scripts, not a change in implementation language.

### 13.2. Consumer settings.gradle (Groovy)

~~~groovy
pluginManagement {
    repositories {
        maven {
            url = uri('../plugin/build/repo')
        }
        gradlePluginPortal()
    }
}

rootProject.name = 'hello-consumer'
~~~

Consumer `build.gradle`:

~~~groovy
plugins {
    id 'dev.example.hello' version '1.0.0'
}
~~~

Run:

~~~bash
gradle -p plugin publish
gradle -p consumer pluginHello --quiet
~~~

Line printed by the plugin task:

~~~text
PLUGIN_HELLO=Hello, Gradle!
~~~

### 13.3. How does Groovy DSL differ from Kotlin DSL?

| Item | Kotlin DSL | Groovy DSL |
| --- | --- | --- |
| Apply core plugin | `` `java-gradle-plugin` `` | `id 'java-gradle-plugin'` |
| Declaration | `create("hello") { ... }` | `hello { ... }` |
| Plugin ID | `id = "dev.example.hello"` | `id = 'dev.example.hello'` |
| Implementation class | `implementationClass = "..."` | `implementationClass = '...'` |
| Tags | `tags = listOf(...)` | `tags.addAll(...)` |
| Consumer | `id("dev.example.hello") version "1.0.0"` | `id 'dev.example.hello' version '1.0.0'` |

Choose **one** DSL per build script; do not keep both `build.gradle` and `build.gradle.kts` as two conflicting configuration sources in a sample project.

## 14. Plugin Portal: metadata for public users

If you want to publish to the **Gradle Plugin Portal**, beyond `java-gradle-plugin` and Maven publishing you must follow the Plugin Publish Plugin workflow.

Per current Gradle Plugin Portal documentation, you can use:

~~~kotlin
plugins {
    id("com.gradle.plugin-publish") version "2.2.1"
}
~~~

Since version 1.0.0 of the Plugin Publish Plugin, it automatically applies `java-gradle-plugin` and `maven-publish`. Therefore, the snippet above is an **alternative configuration for the producer plugins block** when switching to public publishing, not a requirement to add plugin publish for the runnable local example.

### 14.1. Metadata used for the Portal

The Plugin Portal typically requires:

- Valid and unique plugin ID.
- Successfully published implementation class.
- Clear display name/description/tags.
- Real, accessible website/VCS URLs.
- Consistent group/version/publication identity.
- Author/organization holding proper namespace ownership.
- Plugin license and security/compliance per policy.
- Compatibility with published Gradle/JDK versions.

The lab does not attach real URLs and **does not publish to the Portal**, so no login or token is required.

### 14.2. Validation-only vs. actual publish

Per Plugin Publish Plugin documentation:

~~~bash
./gradlew publishPlugins --validate-only
~~~

Runs validation without uploading the plugin. Actual publish command:

~~~bash
./gradlew publishPlugins
~~~

Run this only once you have a valid account, metadata, and credentials; it is a public release action, **not** a default step when learning the local lab.

### 14.3. Do not store credentials in source control

The Portal can read `gradle.publish.key` and `gradle.publish.secret` from user-home Gradle properties or environment variables `GRADLE_PUBLISH_KEY` and `GRADLE_PUBLISH_SECRET`, per current Portal policy. Never commit keys/secrets into the repository and never copy full Gradle/HTTP debug logs publicly if they might contain sensitive data.

### 14.4. Portal publication and Maven publication have different scopes

A local Maven repository suffices to demonstrate marker resolution. Portal publication adds account/approval/search metadata and policy. Using Maven `maven-publish` does not make the plugin appear on the public Plugin Portal; conversely, publishing to the Portal should not cause you to skip checking implementation JAR/marker metadata.

## 15. Gradle tasks related to metadata

With `java-gradle-plugin`, key tasks include:

| Task | Role |
| --- | --- |
| `compileJava` | Compiles Java implementation/task classes |
| `pluginDescriptors` | Generates plugin ID -> implementation-class descriptors |
| `processResources` | Copies resources/descriptors into output resources per task graph |
| `jar` | Packages classes and descriptor into the implementation JAR |
| `validatePlugins` | Checks various rules of Gradle plugin/task API usage |
| `pluginUnderTestMetadata` | Generates classpath metadata for Gradle TestKit functional tests |
| `generatePomFileForPluginMavenPublication` | Generates the implementation module POM |
| `generatePomFileForHelloPluginMarkerMavenPublication` | Generates the marker POM |
| `publish` | Publishes configured Maven publications to declared repositories |
| `publishPlugins` | Publishes to the Plugin Portal when Plugin Publish Plugin is present |

Not every task exists in every project: `pluginUnderTestMetadata` and `validatePlugins` come from plugin development; `generatePom...` and `publish` require Maven Publish; `publishPlugins` requires the Plugin Publish Plugin.

### 15.1. Checking tasks in the right build

~~~bash
gradle -p plugin tasks --all
~~~

When seeing "Task not found", verify the plugin was applied to the **producer** and check publication declaration names. Do not invoke publication tasks on the consumer or assume every project has `publishPlugins`.

### 15.2. Debugging descriptor generation

~~~bash
gradle -p plugin clean pluginDescriptors --info
gradle -p plugin jar --stacktrace
~~~

`pluginDescriptors` can succeed while `compileJava` fails separately; descriptor generation and implementation compilation are two distinct steps. The producer's `jar` needs both the generated descriptor and the compiled class for the consumer to load it.

### 15.3. Verifying artifacts along actual paths

Instead of merely seeing `BUILD SUCCESSFUL`, inspect:

~~~bash
jar tf plugin/build/libs/hello-plugin-1.0.0.jar
~~~

and the Maven repository tree. If the publication module name changes due to `rootProject.name`, file paths change even though the plugin ID/descriptor may remain the same. Check the producer's `group/version/name` before debugging.

## 16. Automated verification with Gradle TestKit

You must test not only descriptors, but also **behavior when a consumer applies the plugin**. Gradle TestKit creates a temporary Gradle build and invokes GradleRunner.

### 16.1. Adding test dependencies to the plugin project

In `plugin/build.gradle.kts` from section 7, if you want to add functional tests using JUnit Jupiter, **append**:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    testImplementation(gradleTestKit())
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

This is an **optional extension**. It requires network/cached JUnit dependencies; it is not part of the minimal runnable setup, which uses no external libraries. With another JUnit version, pin coherent Jupiter/Platform modules via a team-verified BOM.

### 16.2. Java 17 TestKit test

Create `plugin/src/test/java/dev/example/gradle/HelloPluginFunctionalTest.java`:

~~~java
package dev.example.gradle;

import java.nio.file.Files;
import java.nio.file.Path;
import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertTrue;

public final class HelloPluginFunctionalTest {
    @TempDir
    Path temporaryProject;

    @Test
    void appliesByPluginIdAndRunsTask() throws Exception {
        Files.writeString(
                temporaryProject.resolve("settings.gradle.kts"),
                "rootProject.name = \"test-consumer\"\n"
        );
        Files.writeString(
                temporaryProject.resolve("build.gradle.kts"),
                "plugins { id(\"dev.example.hello\") }\n"
        );

        BuildResult result = GradleRunner.create()
                .withProjectDir(temporaryProject.toFile())
                .withArguments("pluginHello", "--quiet", "--stacktrace")
                .withPluginClasspath()
                .build();

        assertTrue(
                result.getOutput().contains(
                        "PLUGIN_HELLO=Hello, Gradle!"
                )
        );
    }
}
~~~

**Why not specify a version in the temporary consumer?** `withPluginClasspath()` supplies TestKit with the plugin-under-test classpath via Gradle-generated metadata; this functional test does not need to fetch a plugin marker from a remote Maven repository. It tests **plugin ID/descriptor/class/task behavior in the source build**, not the published artifact itself.

### 16.3. Running TestKit

~~~bash
gradle -p plugin test --stacktrace
~~~

When the plugin development plugin has configured the plugin-under-test classpath for Gradle TestKit, `GradleRunner.withPluginClasspath()` uses it. If the test cannot find classpath metadata, check the `pluginUnderTestMetadata` task, dependencies, and test runner setup; do not tweak the plugin ID at random.

### 16.4. TestKit does not replace an external consumer test

Because TestKit puts the plugin-under-test on the classpath, this test can pass even if the Maven marker POM is missing. **To verify a release**, you must run `gradle -p plugin publish` followed by `gradle -p consumer pluginHello --quiet` with `pluginManagement.repositories` pointing to the real binary repository. Both are complementary QA layers.

## 17. Validation and the Configuration Cache

### 17.1. Plugin metadata validation

`validatePlugins` checks many things about task properties, nested inputs, and artifact transforms in the plugin. For `HelloTask`:

~~~java
@Input
public abstract Property<String> getRecipient();
~~~

Gradle knows the task input is a managed property. If a task defines a file property without the required annotation or uses the wrong annotation, validation may emit warnings/failures depending on Gradle version and task type.

### 17.2. Why not capture Project inside @TaskAction?

Bad pattern:

~~~java
@Override
public void apply(Project project) {
    project.getTasks().register("badGreeting", task -> {
        task.doLast(ignored ->
                System.out.println(project.getName()));
    });
}
~~~

This is an **illustrative anti-pattern**, not part of the runnable project. The task action captures `Project` from configuration code, which can violate Configuration Cache requirements and make execution depend on the mutable Gradle model.

Good pattern in the lab:

~~~java
task.getRecipient().convention("Gradle");
~~~

and `@TaskAction` reads `getRecipient().get()`. The plugin configures the target project during `apply`, while the task action runs based on declared inputs.

### 17.3. Smoke-testing the Configuration Cache

Consumer from repository:

~~~bash
gradle -p consumer pluginHello --configuration-cache
gradle -p consumer pluginHello --configuration-cache
~~~

Check the log to see if the next run reuses configuration when inputs are stable and the Gradle version supports it. Do not claim "using `Property` guarantees Configuration Cache passes" if the plugin has other custom tasks or third-party dependencies.

### 17.4. Gradle daemon JVM and plugin bytecode

The plugin JAR is loaded into Gradle's JVM. `java.toolchain=17` in the **plugin build** selects a Java 17 compiler, yet the JVM running consumer Gradle must be compatible with major version 61 plugin classes as well as the Gradle version itself. When plugin code requires Java 21 APIs/major version 65 classfiles, running consumer Gradle on Java 17 will fail, even if a Java 21 toolchain is declared for the app project.

**Do not fix plugin bytecode errors by setting `sourceCompatibility` on the application project.** Build the plugin for the proper target or use a supported Gradle runtime JVM.

## 18. One producer JAR can contain multiple plugin IDs

An implementation artifact does not have to contain only a single plugin. For example, in the same project:

~~~kotlin
gradlePlugin {
    plugins {
        create("hello") {
            id = "dev.example.hello"
            implementationClass = "dev.example.gradle.HelloPlugin"
        }

        create("quality") {
            id = "dev.example.quality"
            implementationClass = "dev.example.gradle.QualityPlugin"
        }
    }
}
~~~

**This is an extension snippet, not standalone**: to run it, you must create the `QualityPlugin` Java class yourself. When complete, Gradle can generate:

~~~text
META-INF/gradle-plugins/dev.example.hello.properties
META-INF/gradle-plugins/dev.example.quality.properties
~~~

And Maven Publish creates **two marker publications**, pointing to the same implementation module if they share the same producer JAR.

### 18.1. Can one class back two IDs?

You can declare multiple plugin IDs pointing to the same implementation class if needed for compatibility/migration and accepted by Gradle/plugin validation, yet you **should not** create undocumented ambiguous aliases. Users need to know the canonical ID and when an old ID is deprecated.

### 18.2. Do not create duplicate IDs in a single publication

Two declarations:

~~~kotlin
create("first") {
    id = "dev.example.hello"
    implementationClass = "dev.example.gradle.HelloPlugin"
}
create("second") {
    id = "dev.example.hello"
    implementationClass = "dev.example.gradle.HelloPlugin"
}
~~~

are an **intentionally wrong pattern**: the same ID can cause marker/descriptor conflicts. Keep only one canonical declaration per plugin ID in the producer; if an alias migration is needed, design an explicit version/migration policy instead of accidental duplication.

## 19. Publication metadata is not the JAR manifest

Three layers often appear together:

| File/metadata | Meaning |
| --- | --- |
| `META-INF/MANIFEST.MF` | JAR manifest (`Implementation-Version`, `Automatic-Module-Name`...) |
| `META-INF/gradle-plugins/<id>.properties` | **Gradle plugin descriptor** pointing to the implementation class |
| Maven marker POM | Maps plugin ID/version to the implementation dependency |
| Maven implementation POM | Maven module coordinates and transitive dependencies |
| Gradle Module Metadata `.module` | Variants/attributes/capabilities for Gradle consumers |
| Plugin Portal metadata | Display name, description, tags, website, VCS, and portal listing |

For example, a JAR manifest having:

~~~text
Implementation-Version: 1.0.0
~~~

does not define a plugin ID. Gradle must see the descriptor `META-INF/gradle-plugins/dev.example.hello.properties` to apply an ID from the classpath.

Conversely, a marker POM points to the implementation dependency; it is not "a Java properties file" residing inside the JAR.

### 19.1. Metadata GAV and implementation class must belong to the same release

If marker plugin `1.0.1` points to implementation JAR `1.0.0` due to a custom POM mistake, consumers may download stale code. If the new JAR removes the old class while the descriptor still points to the old name, Gradle fails upon apply.

Every release QA should check the chain:

~~~text
plugin ID + version
       -> marker publication
       -> implementation group:artifact:version
       -> implementation JAR
       -> descriptor
       -> actual Java class
       -> apply behavior
~~~

### 19.2. Changing group/name vs. changing plugin ID

If the implementation GAV moves from `dev.example:hello-plugin` to `dev.example.gradle:plugin-core`, the plugin ID `dev.example.hello` **can still remain unchanged** if the new marker publication points to the new implementation GAV. Still, changing metadata requires a migration plan, checking repository caching, and accounting for consumers with pinned versions.

### 19.3. Checksums and signatures

Verify SHA-256 of the JAR/marker POM after build/publish. Artifact signatures only have value when consumers verify them against the right trust keys/identities. Because plugins have permission to execute code inside a Gradle build, trust and supply-chain management matter more than for a data-only library.

Do not store publishing credentials/keys in source control or print them raw in debug logs.

## 20. Common errors: reading symptoms to pinpoint the right layer

### 20.1. Plugin not found right when parsing the plugins block

~~~text
Plugin [id: 'dev.example.hello', version: '1.0.0'] was not found
~~~

**Check first:**

1. Does consumer `pluginManagement.repositories` include the repository containing the marker?
2. Was `plugin/build/repo` created via `publish`?
3. Does the marker match GAV `dev.example.hello:dev.example.hello.gradle.plugin:1.0.0`?
4. Do group/version in producer and consumer match?
5. Is the consumer requesting an unpublished version?
6. Are there repository policy/credentials/offline issues?
7. Are you in `pluginManagement.includeBuild` source mode or published mode?

**Do not** edit `HelloPlugin.apply` before Gradle actually resolves the plugin metadata.

### 20.2. Marker exists, yet dependency to implementation JAR fails

Symptom may be:

~~~text
Could not find dev.example:hello-plugin:1.0.0
~~~

Check marker POM dependencies, main `pluginMaven` publication, repository contents, `group/version`, and any custom `artifactId`. Do not merely copy a JAR into a folder without generating its corresponding POM/module metadata.

### 20.3. Descriptor missing inside the JAR

Maven resolution succeeds, yet Gradle reports the plugin ID was not found on the classpath.

Check:

~~~bash
jar tf plugin/build/libs/hello-plugin-1.0.0.jar
~~~

If `META-INF/gradle-plugins/dev.example.hello.properties` is missing, verify `java-gradle-plugin` was applied, `pluginDescriptors/jar` ran, and no custom `Jar.exclude`/copy spec excluded `META-INF/gradle-plugins/**`.

### 20.4. Descriptor exists, yet implementationClass is wrong

For example, the descriptor says:

~~~properties
implementation-class=dev.example.gradle.HelloPlugIn
~~~

Inside the JAR there is only `dev/example/gradle/HelloPlugin.class`. Java class names are case-sensitive; Gradle fails to load it. Fix **`gradlePlugin.implementationClass`** (the primary source of declaration) to the exact fully qualified name and rebuild.

### 20.5. Class exists, yet does not implement Plugin for the right target

If the class is a plain POJO or implements `Plugin<Settings>` while being applied to a project, Gradle can fail when instantiating/applying the plugin. Classpath presence **does not prove** the type/lifecycle is right.

### 20.6. New plugin file, yet consumer still uses old version

The consumer specifies `version "1.0.0"`, you publish `1.0.1` without updating the consumer version; runtime continues using the old release. Do not fix this by overwriting immutable `1.0.0`; bump the consumer pin to `1.0.1` or use a staging candidate version per policy.

### 20.7. Java 21 plugin bytecode, Java 17 daemon

~~~text
java.lang.UnsupportedClassVersionError
~~~

Check `javap -verbose` on the implementation JAR, consumer `gradle --version`, and the Gradle/JDK compatibility matrix. Do not infer plugin runtime from the application's JDK toolchain.

### 20.8. Plugin DSL version differs from Maven marker version

Consumer has `version("2.0")`, while producer only published `1.0.0`. Gradle seeks the marker GAV for the consumer's requested version; mismatched versions lead to not found. There is no mechanism to auto-pick the newest version just because one implementation JAR exists in the repository.

### 20.9. Gradle Plugin Portal cannot find a new plugin

Perhaps `publishPlugins` has not been run, account/credentials/metadata are incomplete, it is awaiting approval, or namespace policy failed. Running `gradle -p plugin publish` into a file repo is **not** equivalent to Portal publication.

### 20.10. buildscript classpath has the JAR, yet plugins DSL does not resolve

`buildscript.dependencies.classpath(...)` is the legacy mechanism; `plugins { id... version... }` uses `pluginManagement` and marker mapping. Do not declare a repository in the wrong scope and expect both mechanisms to pick it up.

### 20.11. Plugin ID collides with a core plugin

Avoid IDs such as `java` or reserved namespaces to prevent collisions. Custom plugins should carry a team/company namespace and be registered on the Gradle Plugin Portal per rules.

### 20.12. Duplicate descriptor when copying resources

You used `java-gradle-plugin` to generate the descriptor, yet also manually added `src/main/resources/META-INF/gradle-plugins/dev.example.hello.properties`. `processResources` or `jar` may encounter duplicates/conflicts or pick the unintended file. Keep **one single source of truth**, preferably `gradlePlugin`.

### 20.13. Task does not appear after plugin applies

Resolution/descriptor/class loading succeeded, yet `pluginHello` is missing. Check `apply(Project)` and task registration; perhaps plugin code only registers the task when another core plugin is applied, or uses a different task name.

### 20.14. Task behavior is wrong despite a valid plugin id

`displayName`/`description` do not control runtime logic. You must test `@TaskAction` and inputs/extensions. A plugin with spotless metadata can still have bugs.

### 20.15. Testing only includeBuild without testing the marker

Source plugin tests pass, yet consumers pulling the artifact from Maven fail to apply it due to a missing marker. Maintain two test lanes: included plugin build/TestKit and published binary consumer.

### 20.16. Manual marker POM has the wrong dependency scope

If the marker points to the wrong implementation module or drops the dependency, `plugins DSL` resolution fails. Use `java-gradle-plugin`'s automated publishing unless customization is truly needed, and inspect the generated POM prior to release.

### 20.17. Public ID/description are inconsistent

The plugin ID is `dev.example.hello`, while `displayName` describes a completely different codegen plugin; users struggle to discover and understand its purpose. Keep docs/metadata aligned with real behavior and release notes for breaking changes.

### 20.18. Plugin tests fail due to missing repositories in the TestKit fixture

TestKit with `withPluginClasspath` needs no Maven marker for the plugin-under-test, yet a fixture with external dependencies still needs repositories. Distinguish fixture dependency resolution errors from plugin descriptor resolution errors.

### 20.19. Wrong publish task name

You guessed `publishHelloPublicationToMavenRepository`, whereas Gradle creates `helloPluginMarkerMaven` and `pluginMaven`. Use `tasks --all` to read actual task names instead of guessing.

### 20.20. Turning off automatedPublishing and forgetting the marker

When customizing `gradlePlugin { automatedPublishing = false }`, Gradle stops generating publications automatically as before. If you want `plugins DSL` to work from Maven, you must publish the marker following the proper chain yourself. Do not disable it lightly.

## 21. QA workflow prior to releasing a plugin

An ordered checklist matching observable steps:

### Step 1 — Source/class compile

~~~bash
gradle -p plugin clean compileJava
~~~

Verify classes `dev/example/gradle/HelloPlugin.class` and `HelloTask.class`. Java 17 bytecode major 61.

### Step 2 — Descriptor generation

~~~bash
gradle -p plugin pluginDescriptors jar
~~~

Verify `META-INF/gradle-plugins/dev.example.hello.properties` inside the JAR has `implementation-class=dev.example.gradle.HelloPlugin` and the class actually exists.

### Step 3 — Plugin API validation

~~~bash
gradle -p plugin validatePlugins
~~~

Address meaningful warnings/errors regarding task inputs/annotations/implementation.

### Step 4 — TestKit behavior

If using the optional functional tests from section 16:

~~~bash
gradle -p plugin test
~~~

Verify the consumer fixture can apply by ID and run the task. Note that source TestKit tests do not verify the Maven marker.

### Step 5 — Local Maven publish

~~~bash
gradle -p plugin publish
~~~

Verify the `pluginMaven` implementation publication and `helloPluginMarkerMaven` marker publication; inspect generated POM/module metadata.

### Step 6 — Binary consumer

~~~bash
gradle -p consumer pluginHello --quiet
~~~

Expected:

~~~text
PLUGIN_HELLO=Hello, Gradle!
~~~

This layer confirms plugin resolution **via marker + implementation JAR from a repository**.

### Step 7 — Java descriptor verifier

~~~bash
java -cp verifier/out PluginDescriptorCheck \
  plugin/build/libs/hello-plugin-1.0.0.jar \
  dev.example.hello
~~~

Run only after compiling the verifier in section 8. Checks the exact mapping inside the JAR; do not confuse with marker resolution.

### Step 8 — Security, compatibility, and release

- Matching Gradle Wrapper/JDK matrix.
- Plugin JAR target bytecode supports the lowest committed Gradle JVM.
- Unit/functional tests pass, plus Configuration Cache tests where needed.
- API compatibility/semantic behavior checked upon version bumps.
- Marker POM dependencies/implementation version accurate.
- No secrets; license/NOTICE per policy.
- SHA-256/signature/provenance of **actually published artifacts**.
- Verify a consumer against the new staging repository before promoting a public release.

## 22. Frequently Asked Questions (FAQ)

### Q1. Can one implementation class back multiple plugin IDs?

You can design alias IDs, though they should be clearly bounded; each ID must have a matching descriptor/marker. Avoid duplicates with the same ID and establish a migration policy for old IDs.

### Q2. Must the name in create("hello") match the .hello suffix of the plugin ID?

No. The declaration name is the local name of the object in the plugin development extension. Keep it meaningful so task/publication names are easy to read.

### Q3. If the consumer already has the implementation JAR on the classpath, is a marker needed?

With legacy `buildscript.classpath` + `apply(plugin=...)`, a JAR with a descriptor suffices for ID mapping; markers serve `plugins DSL` resolution from repositories. For included plugin builds, Gradle uses a different source-build plugin resolution mechanism.

### Q4. If displayName/description/tags are omitted, will the plugin run at runtime?

Runtime mapping relies on `id`/`implementationClass`/descriptor. However, the public Plugin Portal enforces metadata quality/acceptance requirements; when publishing publicly, provide complete metadata per docs and policy.

### Q5. Should `implementationClass` include the `apply` method name?

No. It names only the Java class implementing the `Plugin` interface; Gradle calls `apply` per the interface contract. Do not write `HelloPlugin.apply`.

### Q6. Do you need to add gradleApi() manually when using java-gradle-plugin?

The plugin development plugin configures the Gradle API dependency required to compile the plugin. Do not manually declare an arbitrary-version Gradle API dependency just to fix import errors before checking whether the plugin itself was applied.

### Q7. Why does the descriptor in the JAR only contain implementation-class?

It is solely the plugin ID → class mapping. Other metadata belongs to the Maven/Portal publication layer or JAR manifest, not as required keys in the descriptor.

### Q8. Does the plugin ID have to match the Maven group?

Not required. The marker group is derived from the plugin ID; the implementation module group is derived from the project group. The two coordinates can differ, as in this lab.

### Q9. Does Maven publishing automatically generate markers for every Java library?

No. Automatic markers for Gradle plugins are a combined feature of `java-gradle-plugin` + a publishing plugin when automated publishing is enabled. Ordinary Java libraries using only `java-library` + `maven-publish` have no plugin ID mapping.

### Q10. If a plugin ID changes its implementation class, must consumers change the ID?

Not necessarily. Keeping the public plugin ID and publishing a new version can point to the new class, provided the descriptor/behavior contract and compatibility are managed. Changing `implementationClass` can be an internal refactor.

### Q11. Can you publish a private plugin without going to the Portal?

Yes. Use a file-based Maven repo, Nexus/Artifactory, or an internal repository with complete marker/implementation modules. Consumers must configure `pluginManagement` repositories and credentials properly.

### Q12. Why does a source build apply, yet the published version fails to apply?

A source included build bypasses Maven marker lookup; public binary consumers require proper marker POM/JAR/descriptor/implementation dependencies. Compare the two workflows separately.

## 23. Practice exercises with answers

### Exercise 1 — Distinguishing ID and class

~~~kotlin
create("hello") {
    id = "dev.example.hello"
    implementationClass = "dev.example.gradle.HelloPlugin"
}
~~~

**Question:** Which ID does the consumer apply?

**Answer:** `id("dev.example.hello")`. `hello` is only the declaration name.

### Exercise 2 — Descriptor filename

Plugin ID `dev.example.hello`. Correct descriptor name?

**Answer:** `META-INF/gradle-plugins/dev.example.hello.properties`.

### Exercise 3 — Descriptor property key

Correct descriptor content?

**Answer:**

~~~properties
implementation-class=dev.example.gradle.HelloPlugin
~~~

Do not use `implementationClass=...` in the properties file.

### Exercise 4 — Plugin marker GAV

Plugin ID `dev.example.hello` version 1.0.0.

**Answer:** `dev.example.hello:dev.example.hello.gradle.plugin:1.0.0`.

### Exercise 5 — Implementation GAV

Producer group `dev.example`, project name `hello-plugin`, version 1.0.0.

**Answer:** `dev.example:hello-plugin:1.0.0` per Java/Maven publication defaults in the lab.

### Exercise 6 — Consumer plugin DSL

Correct code:

~~~kotlin
plugins {
    id("dev.example.hello") version "1.0.0"
}
~~~

**Explanation:** Gradle locates the marker module, then the implementation JAR and descriptor.

### Exercise 7 — Only JAR, no marker

Will consumer `plugins DSL` automatically find `dev.example:hello-plugin:1.0.0`?

**Answer:** No. A marker or explicit plugin resolution strategy is needed when using a remote plugin repository.

### Exercise 8 — Publish tasks

Using `java-gradle-plugin` + `maven-publish` with `create("hello")`.

**Answer:** Gradle normally creates `pluginMaven` and `helloPluginMarkerMaven` publications; `publish` pushes both to configured Maven repos.

### Exercise 9 — Wrong Java class package

Source package `dev.example.gradle` yet `implementationClass` is `dev.example.HelloPlugin`.

**Answer:** Metadata has the wrong FQCN; fix `implementationClass` to `dev.example.gradle.HelloPlugin` and rebuild.

### Exercise 10 — Class bytecode

JAR `HelloPlugin.class` major 61 is compiled for which Java release?

**Answer:** Java 17.

### Exercise 11 — Plugin JVM vs. application JVM

Consumer app uses toolchain 21, Gradle daemon runs Java 17, plugin class is major 65. Does the plugin run?

**Answer:** No, the Gradle JVM must load the plugin class and Java 17 cannot understand major 65. Fix the plugin target or use a valid Gradle JVM/Wrapper.

### Exercise 12 — Task stdout

Consumer set up as in the lab, running:

~~~bash
gradle -p consumer pluginHello --quiet
~~~

**Answer:**

~~~text
PLUGIN_HELLO=Hello, Gradle!
~~~

### Exercise 13 — Java verifier stdout

After building the plugin and compiling the verifier:

~~~bash
java -cp verifier/out PluginDescriptorCheck \
  plugin/build/libs/hello-plugin-1.0.0.jar \
  dev.example.hello
~~~

**Answer:**

~~~text
PLUGIN_ID=dev.example.hello
IMPLEMENTATION_CLASS=dev.example.gradle.HelloPlugin
DESCRIPTOR_AND_CLASS=OK
~~~

### Exercise 14 — Missing marker yet TestKit passes

Why?

**Answer:** `withPluginClasspath()` puts the plugin-under-test implementation into the fixture without using a remote Maven marker. A published binary consumer test is still required.

### Exercise 15 — Wrong displayName metadata

Does `displayName="Some Other Plugin"` cause Gradle to load the wrong class?

**Answer:** Not directly. Loading relies on the descriptor mapping; `displayName` is public/human metadata, though it should be fixed to avoid misleading users.

### Exercise 16 — includeBuild vs. pluginManagement.repositories

Want to test an unpublished local source plugin—what do you choose?

**Answer:** `pluginManagement { includeBuild("../plugin") }` in consumer settings; the consumer applies the ID without a version per the source-mode sample.

### Exercise 17 — Legacy apply

Plugin JAR has a descriptor, and the consumer uses buildscript classpath instead of the plugins DSL.

**Answer:** Declare the implementation JAR via `buildscript.dependencies.classpath`, then `apply(plugin="dev.example.hello")`; no marker lookup via the plugins DSL path is needed.

### Exercise 18 — Gradle Portal

Does running `gradle -p plugin publish` into a file repo make the plugin appear on the Plugin Portal?

**Answer:** No. That requires the Plugin Publish Plugin, portal metadata/credentials, and `publishPlugins`, following the approval process.

### Exercise 19 — Duplicate IDs

Two plugin declarations share `id="dev.example.hello"`.

**Answer:** Design error/metadata conflict. Use one canonical declaration; use a different ID for an alias if genuinely needed and managed.

### Exercise 20 — Release QA sequence

A team runs only `gradle compileJava` and then publishes. What is missing?

**Answer:** Descriptor/JAR validation, marker POM, TestKit functional tests, published consumer apply, JVM compatibility, and artifact checksum/security checks.

## 24. Pull request reviewer checklist

| Check | Question |
| --- | --- |
| ID | Is `id` clearly namespaced, stable, valid, and free of conflicts? |
| Declaration name | Is `create("hello")` unique and self-explanatory? |
| Implementation | Is `implementationClass` the exact FQCN of a public `Plugin<Project>`? |
| Source file | Do package/file/class match `implementationClass` literally? |
| Descriptor | Does the JAR have the exact `META-INF/gradle-plugins/<id>.properties`? |
| Property | Does it have the `implementation-class` key with the exact FQCN? |
| Compiled class | Does the JAR contain the classfile and can the Gradle JVM read its major version? |
| `java-gradle-plugin` | Is it applied to generate descriptors/validation/marker? |
| `maven-publish` | Are both main `pluginMaven` + marker `helloPluginMarkerMaven` published? |
| Marker | Does `id:id.gradle.plugin:version` point to the right implementation GAV? |
| Consumer | Do `pluginManagement.repositories` and `plugins DSL` resolve in practice? |
| Included mode | Does the source plugin apply and work via `includeBuild`/TestKit? |
| TestKit | Do functional tests assert task behavior without substituting for binary consumer tests? |
| Public metadata | Do `displayName`, `description`, `tags`, and `website/VCS` accurately match functionality and ownership? |
| Version | Do producer `group/name/version` and consumer requested version match the release? |
| Configuration Cache | Do task actions rely on inputs rather than capturing `Project` at runtime? |
| Security | No tokens/secrets published; dependency trust and signing policy verified? |
| Release artifacts | Are JAR, POM, module metadata, marker, and checksums in the staging repo properly? |
| QA | Fails on missing/mismatched items rather than merely printing warnings? |

**Conclusion:** For a Gradle binary plugin to be applied reliably, you must understand the exact path **plugin ID → plugin marker module → implementation JAR → descriptor `implementation-class` → Java class implementing `Plugin<Project>` → `apply(Project)`**. `java-gradle-plugin` generates descriptors/validation/markers, while `maven-publish`/Plugin Publish Plugin deliver artifacts and metadata to the right repository. Verify both **metadata inside the JAR** and **resolution metadata in the repository**, and run a real consumer across supported Java/Gradle versions before releasing.

## 25. Official documentation

- [Gradle — Introduction to Plugins](https://docs.gradle.org/current/userguide/custom_plugins.html) — core, custom, script/precompiled/binary plugins, and scope.
- [Gradle — Binary Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_binary.html) — `Plugin<Project>`, class implementation, and plugin development projects.
- [Gradle — Java Gradle Plugin Development Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html) — `gradlePlugin { plugins { ... } }`, `pluginDescriptors`, `validatePlugins`, `pluginUnderTestMetadata`.
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html) — `pluginManagement`, plugin marker coordinates, and resolution.
- [Gradle — Preparing to Publish Plugins](https://docs.gradle.org/current/userguide/preparing_to_publish.html) — Maven plugin markers, implementation artifacts, and local consumers.
- [Gradle — Publishing Plugins to the Gradle Plugin Portal](https://docs.gradle.org/current/userguide/publishing_gradle_plugins.html) — `displayName`, `description`, `tags`, `website/VCS`, `publishPlugins`.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — publication tasks, POM, repository settings, and versions.
- [Gradle — Testing Gradle Plugins](https://docs.gradle.org/current/userguide/testing_gradle_plugins.html) — TestKit, `GradleRunner`, and functional tests.
- [Gradle — Configuring Plugin Management](https://docs.gradle.org/current/userguide/plugins_intermediate.html#sec:plugin_management) — plugin repositories and resolution strategy.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) — JDK compiler/launcher and `--release`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html) — requirements for tasks/plugins.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — JDK running Gradle and supported toolchains per release.
