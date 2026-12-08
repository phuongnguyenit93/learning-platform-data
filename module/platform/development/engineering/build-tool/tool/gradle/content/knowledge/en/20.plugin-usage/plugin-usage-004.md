# Plugin Management, Plugin Markers, and Where Gradle Resolves Plugins

## 1. A Plugin ID Is Not a JAR Filename

Gradle plugins add capabilities to a build: creating tasks, extensions, conventions, testing, packaging, publishing, or integrating external tools. The statement:

```kotlin
plugins {
    id("com.example.greeting") version "1.0.0"
}
```

only declares the **plugin ID** and **version**. It does not specify the Maven group, artifact name, or path to the JAR containing the implementation. Therefore, Gradle must determine where the plugin comes from and map the ID to the actual module containing the plugin code.

Three concepts are tightly connected:

1. **Plugin management**: centralized `pluginManagement { ... }` configuration, normally placed at the top of `settings.gradle(.kts)`, specifying where to find plugins, default versions, and resolution rules.
2. **Plugin marker artifact**: metadata/POM that maps `plugin ID + plugin version` to the **implementation module** when resolving a plugin from a Maven/Ivy plugin repository.
3. **Plugin resolution sources**: Gradle core plugins, the Gradle Plugin Portal, private Maven/Ivy repositories, included plugin builds, or plugin classes already on the build classpath.

Key principle: **plugin repositories and application dependency repositories are two separate contexts**. Adding `mavenCentral()` to `Project.repositories` does not automatically make an external Gradle plugin discoverable; similarly, `gradlePluginPortal()` in `pluginManagement` does not automatically supply dependencies for `implementation(...)`.

Goal of this lesson: read and write `pluginManagement` in Kotlin/Groovy DSL, understand marker GAVs, build a runnable Java 17 plugin via an included build, publish the plugin with its marker to a local Maven repository, understand `useModule`/`useVersion`, and diagnose plugin resolution errors.

## 2. Distinguishing Core, External, and Local Plugins

| Category | Examples | Main Mechanism |
| --- | --- | --- |
| **Core plugin** | `java`, `java-library`, `application`, `maven-publish`, `java-gradle-plugin` | Bundled in the Gradle distribution; no download from the Plugin Portal needed on apply. |
| **External/community plugin** | `com.gradleup.shadow` (external plugin, version-dependent) | Requires ID/version, plugin repositories, and valid metadata/implementation. |
| **Private published plugin** | `com.acme.quality` (illustrative plugin) | Internal Maven/Ivy repository with marker and implementation, or an implementation mapping rule. |
| **Included plugin build** | `com.example.greeting` self-written in `plugin-build` | `pluginManagement.includeBuild(...)` brings the plugin-providing build into resolution. |
| **Plugin on another classpath** | buildscript/plugin from build logic | Can be applied by ID/class if implementation is already on the appropriate classpath; differs from regular plugin DSL resolution. |

**Core plugin:**

```kotlin
plugins {
    id("java")
}
```

Groovy:

```groovy
plugins {
    id 'java'
}
```

Because the `java` plugin ships with Gradle, the fact that this snippet works offline **does not prove** plugin repositories are configured properly for third-party plugins.

An example external plugin from Gradle documentation:

```kotlin
plugins {
    id("com.gradleup.shadow") version "8.3.4"
}
```

This is a standalone illustration; verify plugin version compatibility with your repository's Gradle Wrapper/JDK before using it in production. The internal plugin exercise later **does not require downloading this plugin**.

## 3. Four Kinds of Repositories Commonly Conflated

| Where Configured | Used For | Not For |
| --- | --- | --- |
| `pluginManagement.repositories` in Settings | Resolving plugin requests from `plugins { id(...) version ... }`, plugin markers, and implementations. | Repository for the project's `implementation("g:n:v")`. |
| `repositories` in Project or `dependencyResolutionManagement.repositories` in Settings | External project dependencies such as `implementation`, `testImplementation`. | Default source for the plugin DSL. |
| `buildscript.repositories` | `classpath(...)` dependencies of the build script itself; seen in legacy `apply(plugin=...)`. | Application code's compile/runtime repository. |
| `publishing.repositories` | Target for **uploading** artifacts/plugins/markers when publishing. | Downloading plugins or project dependencies. |

Kotlin example with two separate contexts:

**`settings.gradle.kts`:**

```kotlin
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

rootProject.name = "example"
```

**`build.gradle.kts`:**

```kotlin
plugins {
    id("java")
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

`mavenCentral()` resolves Commons Lang3, while `gradlePluginPortal()` serves external plugin requests. Even though the same Maven server might host both plugin markers and libraries, Gradle **does not automatically merge** these lists.

In `build.gradle.kts`, `plugins` also has syntax constraints: it must appear at the top of project declarations and cannot arbitrarily be placed after arbitrary logic. Putting project `repositories` before `plugins` usually violates the constrained plugins block of Kotlin DSL.

## 4. `pluginManagement` Must Appear Early in Settings

For a standard build, write `pluginManagement` **first** in `settings.gradle.kts` or `settings.gradle`. Gradle must know plugin repositories/rules before processing plugin requests in Settings and Project scripts.

**Kotlin:**

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }

    plugins {
        // Default plugin versions if needed.
    }

    resolutionStrategy {
        // Per-request rules.
    }
}

rootProject.name = "plugin-management-demo"
include(":app")
```

**Groovy:**

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }

    plugins {
        // Default plugin versions if needed.
    }

    resolutionStrategy {
        // Resolution rules.
    }
}

rootProject.name = 'plugin-management-demo'
include 'app'
```

`pluginManagement` is a **Settings context**, not a `repositories`/`dependencies` block that can be placed arbitrarily inside individual Projects. For included builds or `buildSrc`, each build has its own Settings and may need its own plugin management.

**Settings `plugins` block differs from Project `plugins` block:** `plugins { ... }` in Settings applies a matching `Plugin<Settings>`, whereas in `build.gradle(.kts)` it applies a `Plugin<Project>`. A plugin that only supports Project does not magically convert to Settings just because you move where `plugins` is placed.

## 5. Custom Plugin Repositories and the Default Plugin Portal

Gradle searches the **Gradle Plugin Portal** by default for the plugins DSL when no custom configuration overrides it. However, once you **declare `pluginManagement.repositories`**, do not assume the Plugin Portal is still appended automatically. If you want to use it, explicitly add `gradlePluginPortal()`.

Kotlin Settings:

```kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("https://repo.example.org/gradle-plugins")
        }
        gradlePluginPortal()
    }
}
```

Groovy:

```groovy
pluginManagement {
    repositories {
        maven {
            url = uri('https://repo.example.org/gradle-plugins')
        }
        gradlePluginPortal()
    }
}
```

`https://repo.example.org/gradle-plugins` is a **hypothetical** URL, not a real repository. Configurations typically prioritize internal repositories before the Plugin Portal. The plugin version/ID must actually exist and metadata must be valid; adding a repo cannot materialize an unpublished artifact.

You can configure Maven/Ivy or file-based repos:

```kotlin
pluginManagement {
    repositories {
        maven { url = uri("./local-plugin-repo") }
        ivy { url = uri("./local-ivy-repo") }
        gradlePluginPortal()
    }
}
```

In settings, relative paths here must point to a Maven/Ivy repository with real metadata layout. You cannot drop an arbitrary JAR into a folder and treat it as a complete plugin repository.

### 5.1. Ordering, Content, and Security

- Repositories listed earlier are usually checked first; Gradle has specific metadata/artifact source rules. Do not guess which repository was actually used just from a cached build.
- Content filters, `exclusiveContent`, or internal mirrors can be used when you need to control group/module sources.
- Avoid `mavenLocal()` in builds requiring reproducible CI: a developer machine may have different artifacts than the CI runner.
- Use HTTPS and the credentials API/Gradle properties/CI secrets; never commit tokens into `settings.gradle.kts`.
- Only apply plugins from approved sources: plugin code runs inside the Gradle process with user/CI permissions.
- Do not add every public repository into every Settings just to quickly "fix" a not-found error; identify the plugin ID, marker, and actual publisher first.

## 6. Plugin Markers: ID and Maven Module Are Two Different Things

When a project writes:

```kotlin
plugins {
    id("com.example.greeting") version "1.0.0"
}
```

Gradle uses the default marker mechanism for external plugins on Maven/Ivy. A **plugin marker artifact** has the GAV:

```text
<plugin-id>:<plugin-id>.gradle.plugin:<plugin-version>
```

For this example:

```text
group   = com.example.greeting
name    = com.example.greeting.gradle.plugin
version = 1.0.0
```

Full coordinates:

```text
com.example.greeting:com.example.greeting.gradle.plugin:1.0.0
```

**The marker is normally a POM/metadata file**, containing a dependency pointing to the module that actually carries the implementation JAR. Suppose the producer is published as:

```text
com.example.build:greeting-gradle-plugin:1.0.0
```

then plugin resolution essentially flows through:

```text
plugins { id("com.example.greeting") version "1.0.0" }
                     |
                     v
            pluginManagement.repositories
                     |
                     v
     com.example.greeting:
     com.example.greeting.gradle.plugin:1.0.0
             (marker metadata)
                     |
                dependency
                     v
     com.example.build:
     greeting-gradle-plugin:1.0.0
            (implementation JAR)
                     |
                     v
         Plugin descriptor + class
                     |
                     v
              Plugin.apply(...)
```

Important points:

1. **The plugin marker is not the implementation JAR.** The marker only tells Gradle which module carries the plugin code.
2. A plugin ID does not always match the Maven implementation `group:name`.
3. Both the plugin marker and the implementation must be resolvable from plugin repositories with matching metadata/credentials.
4. If a repository has the implementation JAR **without the marker**, `plugins { id(...) version ... }` may report `Plugin ... was not found` even though the implementation module exists.
5. There are two solutions: **publish the standard marker**, or map the request to the module via `pluginManagement.resolutionStrategy.useModule(...)`.
6. Core plugins or plugins supplied by `pluginManagement.includeBuild(...)` do not need a Maven marker to apply under their own mechanisms.

### 6.1. Visualizing File Layout in a Maven Repository

Marker POM in standard Maven layout:

```text
com/example/greeting/
  com.example.greeting.gradle.plugin/
    1.0.0/
      com.example.greeting.gradle.plugin-1.0.0.pom
```

Implementation JAR/POM in a different tree:

```text
com/example/build/
  greeting-gradle-plugin/
    1.0.0/
      greeting-gradle-plugin-1.0.0.jar
      greeting-gradle-plugin-1.0.0.pom
```

Do not mistake the implementation JAR for the marker POM. When diagnosing a private mirror, inspect **both publications**; finding the JAR alone is not enough to confirm the plugins DSL will work.

### 6.2. What Generates the Marker?

`java-gradle-plugin` combined with `maven-publish` normally configures automatically:

- The main `pluginMaven` publication for the implementation.
- Marker publications, one per plugin registered via `gradlePlugin.plugins`; named like `greetingPluginMarkerMaven` when the declaration name is `greeting`.

The plugin development plugin also generates descriptors so Gradle knows the Plugin ID/implementation class. If you disable automated publishing or rewrite publications manually, verify that markers are still generated completely.

## 7. Not Every Plugin Source Goes Through a Marker the Same Way

Cases to distinguish:

| Plugin Source | Example | Needs Maven Plugin Marker Download? |
| --- | --- | --- |
| Gradle core plugin | `id("java")` | No. |
| External plugin via default plugin repository | `id("x.y") version "1.0"` | Usually has a marker, unless another resolution rule applies. |
| Local plugin build included by Settings | `pluginManagement.includeBuild("plugin-build")` | No Maven marker needed to use the local plugin. |
| Plugin already on buildscript classpath | Legacy `buildscript.classpath` + `apply(plugin=...)` | Not the default plugins DSL marker mechanism. |
| Private plugin with implementation module only | `useModule("g:n:v")` | Bypasses default marker mapping, but implementation must still be downloadable. |

This is a **conceptual model**, not a mandatory linear sequence across every Gradle version. Gradle also checks the plugin request, version, classpath, included builds, and proper plugin type. When errors occur, identify the **request context** and the **plugin source actually configured by the build**.

## 8. Setting Default Versions via `pluginManagement.plugins`

Instead of repeating plugin versions across dozens of modules, versions can be declared in Settings.

**`gradle.properties`:**

```properties
greetingPluginVersion=1.0.0
```

**`settings.gradle.kts`:**

```kotlin
pluginManagement {
    val pluginVersion =
        providers.gradleProperty("greetingPluginVersion").get()

    repositories {
        maven {
            url = uri("https://repo.example.org/gradle-plugins")
        }
        gradlePluginPortal()
    }

    plugins {
        id("com.example.greeting") version pluginVersion
    }
}
```

**`app/build.gradle.kts`:**

```kotlin
plugins {
    id("com.example.greeting")
}
```

With Groovy Settings:

```groovy
pluginManagement {
    def pluginVersion =
        providers.gradleProperty('greetingPluginVersion').get()

    repositories {
        maven {
            url = uri('https://repo.example.org/gradle-plugins')
        }
        gradlePluginPortal()
    }

    plugins {
        id 'com.example.greeting' version pluginVersion
    }
}
```

**`app/build.gradle`:**

```groovy
plugins {
    id 'com.example.greeting'
}
```

Here the plugin ID/version **is only an example of a published plugin** and the repository is hypothetical, so it cannot run until a plugin is actually published. `pluginManagement.plugins` defines default versions; it **does not automatically apply plugins** to every project. If the property does not exist, `.get()` may fail right when Settings is evaluated.

Compare: root Project can also use `plugins { id("x.y") version "1.0" apply false }`, and modules then use `id("x.y")` without a version. However, that shares classpath/plugin version from root, is not identical to `pluginManagement.plugins`, and does not replace repository configuration.

## 9. `apply false` and Version Catalogs for Plugin ID/Version

### 9.1. Using `apply false` at Root

**Root `build.gradle.kts`:**

```kotlin
plugins {
    id("com.example.greeting") version "1.0.0" apply false
}
```

**`app/build.gradle.kts`:**

```kotlin
plugins {
    id("com.example.greeting")
}
```

`apply false` ensures root **does not apply** the plugin to the root Project, even though the plugin is requested in the build scope. Child modules can apply the plugin as needed. This is an **additional illustrative snippet**, used when the plugin is published and has a valid repository; it does not need to be combined with the included build demo in Section 11.

Groovy:

```groovy
// Root build.gradle
plugins {
    id 'com.example.greeting' version '1.0.0' apply false
}
```

```groovy
// app/build.gradle
plugins {
    id 'com.example.greeting'
}
```

### 9.2. Aliases from a Version Catalog

**`gradle/libs.versions.toml`:**

```toml
[versions]
greetingPlugin = "1.0.0"

[plugins]
greeting = { id = "com.example.greeting", version.ref = "greetingPlugin" }
```

Kotlin Project build:

```kotlin
plugins {
    alias(libs.plugins.greeting)
}
```

Groovy Project build:

```groovy
plugins {
    alias(libs.plugins.greeting)
}
```

The catalog only manages ID/version/alias; it **contains no repositories**. Gradle still uses `pluginManagement.repositories` or another valid plugin source. `alias(libs.plugins...)` in a Project build script does not apply verbatim inside the `plugins` block of Settings or precompiled script plugins due to differences in timing/catalog/classpath.

## 10. `pluginManagement.resolutionStrategy` — Modifying Plugin Requests

`pluginManagement.resolutionStrategy.eachPlugin` intercepts each request. Two distinct operations:

- `useVersion("...")`: changes the version used for the plugin ID, while still needing an appropriate plugin/marker source.
- `useModule("group:name:version")`: specifies the **implementation module**, bypassing the default mapping from plugin ID to marker coordinates; useful for private/legacy plugins without markers.

### 10.1. `useVersion`

**Kotlin Settings:**

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }

    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == "com.acme.quality") {
                useVersion("2.1.0")
            }
        }
    }
}
```

**Groovy Settings:**

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }

    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == 'com.acme.quality') {
                useVersion('2.1.0')
            }
        }
    }
}
```

Plugin `com.acme.quality` is a hypothetical example. If the plugin ID/marker does not exist on the Plugin Portal, `useVersion` **will not fix** the plugin lookup failure.

### 10.2. `useModule` with an Internal Plugin Implementation

Suppose an internal Maven repository hosts the module:

```text
com.acme.build:quality-gradle-plugin:2.1.0
```

but has not published a marker for `com.acme.quality`. In Settings:

**Kotlin:**

```kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("https://repo.example.org/gradle-plugins")
        }
    }

    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == "com.acme.quality") {
                useModule("com.acme.build:quality-gradle-plugin:2.1.0")
            }
        }
    }
}
```

**Groovy:**

```groovy
pluginManagement {
    repositories {
        maven {
            url = uri('https://repo.example.org/gradle-plugins')
        }
    }

    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == 'com.acme.quality') {
                useModule('com.acme.build:quality-gradle-plugin:2.1.0')
            }
        }
    }
}
```

The project can declare the request:

```kotlin
plugins {
    id("com.acme.quality") version "2.1.0"
}
```

**Limitations explained:**

1. Gradle resolves module `com.acme.build:quality-gradle-plugin:2.1.0` instead of the default marker.
2. The repository must contain both the module and the implementation's dependencies.
3. The JAR must actually contain the matching plugin ID descriptor/code; `useModule` does not turn an ordinary Java JAR into a Gradle plugin.
4. The version in the mapping above is intentionally fixed; if you want to follow the request, you can read `requested.version` and handle the case where no version was supplied.
5. This mapping only applies to **plugin resolution**, and does not alter module dependencies of `implementation(...)`.

If you control the publisher, **prefer publishing standard markers** rather than relying on special mappings for every plugin.

## 11. Lab A — Local Java 17 Plugin via `includeBuild`

This exercise is a **runnable build**, needing no external Gradle plugins or Maven server. The plugin is written in Java, Gradle compiles the plugin via the core `java-gradle-plugin`, and Project `:app` applies the plugin by ID.

### 11.1. Structure

```text
plugin-resolution-lab/
├── settings.gradle.kts
├── plugin-build/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/java/demo/gradle/GreetingPlugin.java
└── app/
    └── build.gradle.kts
```

**Main `settings.gradle.kts`:**

```kotlin
pluginManagement {
    includeBuild("plugin-build")
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = "plugin-resolution-lab"
include(":app")
```

`includeBuild("plugin-build")` sits inside `pluginManagement`, registering the included build as a **plugin supplier** for the plugins DSL.

**`plugin-build/settings.gradle.kts`:**

```kotlin
rootProject.name = "greeting-gradle-plugin"
```

**`plugin-build/build.gradle.kts`:**

```kotlin
plugins {
    `java-gradle-plugin`
}

group = "com.example.build"
version = "1.0.0"

gradlePlugin {
    plugins {
        create("greeting") {
            id = "com.example.greeting"
            implementationClass = "demo.gradle.GreetingPlugin"
        }
    }
}
```

`java-gradle-plugin` configures Gradle plugin sources, the Gradle API classpath, and descriptors. Plugin ID `com.example.greeting` differs from the `greeting-gradle-plugin` project's implementation module coordinates; that is what we want to observe.

**`plugin-build/src/main/java/demo/gradle/GreetingPlugin.java`:**

```java
package demo.gradle;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class GreetingPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        project.getTasks().register("greet", task -> {
            task.setGroup("demo");
            task.setDescription("Print a greeting from a local plugin");
            task.doLast(ignored ->
                System.out.println("Hello from custom Gradle plugin")
            );
        });
    }
}
```

This is a Java 17 class implementing `Plugin<Project>`, **not** a standalone Java program with `main`. It is compiled by Gradle into a plugin and invoked via `apply` on a Project. Therefore, do not run it with `java demo.gradle.GreetingPlugin`; to verify it, use a Gradle task.

**`app/build.gradle.kts`:**

```kotlin
plugins {
    id("com.example.greeting")
}
```

Because the plugin ID is already available from the included plugin build, app does not need to specify a version in the request. Gradle finds the plugin registration from the included build and provides the plugin code without needing a Maven marker.

### 11.2. Running and Exact Stdout

From `plugin-resolution-lab` with a Gradle Wrapper compatible with JDK 17:

```bash
./gradlew -q :app:greet
```

Output printed by the task:

```text
Hello from custom Gradle plugin
```

You can inspect the registered task:

```bash
./gradlew :app:tasks --all
./gradlew :app:greet --info
```

`--info` prints extra Gradle logs depending on version/cache; the output line printed by the action stays fixed. On Windows, use `gradlew.bat`. If a new project lacks a Gradle Wrapper but Gradle is installed locally, run `gradle wrapper` at root to generate the wrapper, then use the wrapper.

### 11.3. Same Demo in Groovy DSL

Use **`settings.gradle`** instead of Kotlin Settings:

```groovy
pluginManagement {
    includeBuild('plugin-build')
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = 'plugin-resolution-lab'
include 'app'
```

`plugin-build/settings.gradle`:

```groovy
rootProject.name = 'greeting-gradle-plugin'
```

`plugin-build/build.gradle`:

```groovy
plugins {
    id 'java-gradle-plugin'
}

group = 'com.example.build'
version = '1.0.0'

gradlePlugin {
    plugins {
        greeting {
            id = 'com.example.greeting'
            implementationClass = 'demo.gradle.GreetingPlugin'
        }
    }
}
```

`app/build.gradle`:

```groovy
plugins {
    id 'com.example.greeting'
}
```

The Java class `GreetingPlugin.java` remains unchanged. Use **one** DSL per script; do not keep both `settings.gradle` and `settings.gradle.kts` and rely on Gradle choosing one. The `:app:greet` output remains `Hello from custom Gradle plugin`.

### 11.4. Why Is No Plugin Marker Needed in Demo A?

`pluginManagement.includeBuild("plugin-build")` tells Gradle this build provides plugin registrations. It can compile the plugin code from source and load the implementation directly. This plugin **does not need to be published to a Maven repository** and needs no marker POM to provide ID `com.example.greeting` in the composite. However, if a Project in an independent repository wants to download the plugin from Maven, we need the published plugin model in Section 12.

## 12. Lab B — Publishing the Plugin Marker and Implementation to Local Maven

Continuing from Demo A. Instead of using an included build for the consumer, we publish the plugin to a **file-based Maven repository**, then create another consumer build that only knows the plugin ID/version and repository. Both parts can run without a Maven server or external libraries (beyond a compatible Gradle distribution/JDK).

### 12.1. Adding `maven-publish` to the Plugin Publisher

Replace the entire `plugin-build/build.gradle.kts` with:

```kotlin
plugins {
    `java-gradle-plugin`
    `maven-publish`
}

group = "com.example.build"
version = "1.0.0"

gradlePlugin {
    plugins {
        create("greeting") {
            id = "com.example.greeting"
            implementationClass = "demo.gradle.GreetingPlugin"
        }
    }
}

publishing {
    repositories {
        maven {
            url = uri(layout.buildDirectory.dir("plugin-repo"))
        }
    }
}
```

Equivalent Groovy publisher:

```groovy
plugins {
    id 'java-gradle-plugin'
    id 'maven-publish'
}

group = 'com.example.build'
version = '1.0.0'

gradlePlugin {
    plugins {
        greeting {
            id = 'com.example.greeting'
            implementationClass = 'demo.gradle.GreetingPlugin'
        }
    }
}

publishing {
    repositories {
        maven {
            url = layout.buildDirectory.dir('plugin-repo')
        }
    }
}
```

`publishing.repositories` is the **publishing destination**, not the repository consumers resolve plugins from. `java-gradle-plugin` combined with `maven-publish` generates both implementation and marker publications. You do not need to write marker POM files by hand.

From root with the Wrapper:

```bash
./gradlew -p plugin-build publish
```

The repository is generated at:

```text
plugin-build/build/plugin-repo/
```

Expect metadata at two coordinates:

```text
Marker:
com.example.greeting:com.example.greeting.gradle.plugin:1.0.0

Implementation:
com.example.build:greeting-gradle-plugin:1.0.0
```

Actual artifacts may also include Gradle module metadata and checksums. The name `greeting-gradle-plugin` in the module GAV comes from the publisher's project name in `plugin-build/settings.gradle.kts`, unless `artifactId` is overridden.

### 12.2. Creating a Separate Consumer Without `includeBuild`

Additional structure (alongside the publisher):

```text
plugin-resolution-lab/
├── plugin-build/
│   └── build/plugin-repo/...
└── consumer-marker/
    ├── settings.gradle.kts
    └── app/
        └── build.gradle.kts
```

**`consumer-marker/settings.gradle.kts`:**

```kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("../plugin-build/build/plugin-repo")
        }
    }
}

rootProject.name = "consumer-marker"
include(":app")
```

**`consumer-marker/app/build.gradle.kts`:**

```kotlin
plugins {
    id("com.example.greeting") version "1.0.0"
}
```

This is an **independent build**. It has no `pluginManagement.includeBuild("plugin-build")`, so the plugin request must be resolved via the marker in the Maven repository.

Run from the lab repository root after publishing:

```bash
./gradlew -p consumer-marker -q :app:greet
```

Stdout:

```text
Hello from custom Gradle plugin
```

Groovy form of the consumer:

```groovy
// consumer-marker/settings.gradle
pluginManagement {
    repositories {
        maven {
            url = uri('../plugin-build/build/plugin-repo')
        }
    }
}

rootProject.name = 'consumer-marker'
include 'app'
```

```groovy
// consumer-marker/app/build.gradle
plugins {
    id 'com.example.greeting' version '1.0.0'
}
```

If either the marker/implementation was not published or the Settings path points to the wrong location, the consumer will fail. Thus, the demo reveals **the difference between local included plugins and published marker resolution**.

### 12.3. Marker and Implementation Are Two Publications

`java-gradle-plugin` + `maven-publish` typically creates:

- `pluginMaven`: publication for the implementation JAR/POM.
- `greetingPluginMarkerMaven`: marker POM for ID `com.example.greeting`.

Illustrative XML snippet showing **the relationship** (not a complete POM file for manual publishing):

```xml
<project>
  <groupId>com.example.greeting</groupId>
  <artifactId>com.example.greeting.gradle.plugin</artifactId>
  <version>1.0.0</version>
  <dependencies>
    <dependency>
      <groupId>com.example.build</groupId>
      <artifactId>greeting-gradle-plugin</artifactId>
      <version>1.0.0</version>
    </dependency>
  </dependencies>
</project>
```

A real Maven POM also has a valid schema, modelVersion, and metadata; here you only need to understand that the marker directs Gradle to the implementation artifact.

| Included Build A | Published Plugin B |
| --- | --- |
| `pluginManagement.includeBuild("plugin-build")` | `pluginManagement.repositories.maven` |
| Plugin request `id("com.example.greeting")` without version | `id("com.example.greeting") version "1.0.0"` |
| Gradle builds/compiles plugin source directly | Gradle fetches marker POM and implementation JAR |
| No publishing needed | Must publish both implementation and marker |
| Fits monorepos/local convention plugins | Fits multiple independent Git repos/builds |

## 13. When Using `buildSrc` or Precompiled Script Plugins

`buildSrc` and included `build-logic` are builds containing custom logic. They **do not automatically inherit** all plugin repositories/settings from the main build.

With precompiled script plugins, an external plugin applied in the script's `plugins` block must have its **implementation JAR on the build-logic classpath**. Gradle documentation notes that `version "..."` and `apply false` syntax in a precompiled script plugin's `plugins` block **are not supported the way they are in regular project build scripts**.

Illustrative snippet showing the idea (not a complete plugin; coordinates are hypothetical):

**`build-logic/build.gradle.kts`:**

```kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}

dependencies {
    implementation("com.acme.build:quality-gradle-plugin:2.1.0")
}
```

**`build-logic/src/main/kotlin/quality-conventions.gradle.kts`:**

```kotlin
plugins {
    id("com.acme.quality")
}
```

This mechanism differs from `pluginManagement.repositories` finding markers from regular Project `plugins` requests. Build logic must resolve implementation modules from its own repositories, and the plugin ID must exist in the metadata.

**Do not assume `alias(libs.plugins.somePlugin)` is supported in a precompiled script plugin's `plugins` block** as it is in a Project's `build.gradle.kts`. When you need to apply an external plugin, declare the plugin implementation on the build-logic classpath and apply it using the appropriate plugin ID.

## 14. Legacy `buildscript.repositories` + `apply(plugin)`

Older Gradle builds may use:

**Groovy:**

```groovy
buildscript {
    repositories {
        maven {
            url = uri('https://repo.example.org/gradle-plugins')
        }
    }
    dependencies {
        classpath 'com.acme.build:quality-gradle-plugin:2.1.0'
    }
}

apply plugin: 'com.acme.quality'
```

**Kotlin:**

```kotlin
buildscript {
    repositories {
        maven {
            url = uri("https://repo.example.org/gradle-plugins")
        }
    }
    dependencies {
        classpath("com.acme.build:quality-gradle-plugin:2.1.0")
    }
}

apply(plugin = "com.acme.quality")
```

This is **buildscript classpath resolution**. Once the implementation is properly on the classpath, Gradle can apply the plugin by ID without needing the default `plugins` DSL marker POM mechanism.

Coordinates `com.acme.build:quality-gradle-plugin:2.1.0` and repo.example.org are examples only; real artifacts are required for execution. Do not use `buildscript.repositories` to "fix" `plugins { id(...) version ... }` errors without reason. If a plugin supports the modern DSL, prefer `plugins` + `pluginManagement`.

## 15. Diagnosing `Plugin ... was not found` Errors

Common message:

```text
Plugin [id: 'com.acme.quality', version: '2.1.0'] was not found
```

This is an **illustrative message**; exact error details depend on the Gradle version and which resolution sources were checked.

### 15.1. Investigation Order

1. **Is the plugin ID correct?** The publisher must register the exact ID; Maven implementation group/name may differ.
2. **Does the version exist?** Do not use a version catalog or `useVersion` with an unpublished version.
3. **Where does the plugin live?** Plugin Portal, internal Maven/Ivy, included plugin build, or classpath?
4. **Does `pluginManagement.repositories` include that source?** Do not look at `Project.repositories` by mistake.
5. **Does the marker POM exist?** Check the `id:id.gradle.plugin:version` GAV, not only the implementation JAR.
6. **Can the implementation/module dependencies be downloaded?** A marker POM may exist yet point to an unpublished JAR/version.
7. **Are the plugin descriptor/class valid?** If it resolves but fails on apply, check the ID, implementation class, and Gradle API/JDK compatibility.
8. **Cache, proxy, credentials, offline mode?** A developer cache can make a plugin work locally even though a fresh CI runner cannot access it.
9. **Classpath/version conflict?** A plugin already on the classpath may reject another versioned request.

### 15.2. Typical Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `mavenCentral()` in project, yet external plugin not found | Project repositories are not plugin repositories. | Check `settings.pluginManagement.repositories`. |
| Public plugins disappear after adding a private repo | Forgot to add `gradlePluginPortal()` to custom plugin repo list. | Add the portal if public plugins are desired. |
| Implementation JAR exists, marker missing | Marker was not published or publisher lacks proper publication config. | `java-gradle-plugin` + `maven-publish` or `useModule`. |
| Marker POM exists, JAR fails to download | Marker POM points to wrong module/version or missing repo/permissions. | Check POM, implementation GAV, authentication. |
| `useVersion` does not make plugin appear | Version override does not create repositories/markers. | Check actual source, or `useModule` mapping. |
| `Plugin already on classpath with an unknown version` error | Plugin classpath provided elsewhere, followed by incompatible version request. | Audit root apply false, buildscript, and convention plugins. |
| Core `java` works offline while external plugin fails | Core plugin ships with Gradle; external plugin must be downloaded. | Check portal/private repo and cache. |
| Included build fails to supply plugin ID | Wrong `includeBuild` path, unregistered plugin ID, or wrong implementation class. | Check `pluginManagement.includeBuild` and `gradlePlugin.plugins`. |
| `buildSrc` works while main build fails, or vice versa | The two builds have separate Settings/classpaths. | Configure plugin resolution properly in each build. |
| Plugin downloads yet tasks do not appear | Conditional apply, different plugin ID, or different task name. | Check `tasks --all`, plugin docs, and `apply` code. |
| 401/403 in CI when downloading plugin | Missing credentials or insufficient permissions. | Use CI secrets and read permissions; never commit tokens. |
| Plugin fails with JVM/Gradle API error | Plugin release incompatible with Gradle Wrapper/JDK. | Check compatibility/release notes and stacktrace. |
| `--offline` fails while online works | Artifact not yet cached. | Allow access to repositories in a valid environment to populate cache. |

### 15.3. Command-Line Tools

For demos A/B:

```bash
./gradlew --version
./gradlew :app:tasks --all
./gradlew -q :app:greet
./gradlew :app:greet --info
./gradlew :app:greet --stacktrace

./gradlew -p plugin-build publish
./gradlew -p consumer-marker :app:greet --info
```

`--info` provides extra logs, and `--stacktrace` helps when plugin classloading/apply fails. Use `--debug` only when necessary because logs may contain internal URLs/sensitive metadata. `--refresh-dependencies` makes Gradle re-check metadata/cache, **it does not create unpublished markers/JARs**. `--offline` only permits already-cached data.

`dependencyInsight` on a Java project's `runtimeClasspath` serves the **module dependency graph**, not as the primary standalone tool for confirming where the plugins DSL fetched a marker. When investigating plugin repositories, inspect Settings, POM/marker GAVs, Gradle logs, and publisher metadata.

## 16. Checklist for Safe, Reproducible Plugin Usage

- **Lock down plugin versions** via Settings `pluginManagement.plugins`, root `apply false`, project `plugins`, or catalog aliases; avoid redundant management in multiple places.
- **Control plugin repositories**, internal mirrors/Plugin Portal per policy, and do not add untrusted repositories.
- **Never expose secrets** in scripts; use Gradle credentials/Gradle properties/CI secret stores.
- **Use HTTPS** where appropriate, control tokens, and review plugin source/publishers.
- **Verify Gradle Wrapper and Java compatibility** of plugins, especially on major upgrades.
- **Do not confuse publish destinations with resolution sources**; publishers use `publishing.repositories`, consumers use `pluginManagement.repositories`.
- **Ensure markers and implementations are published with the same version**, and test applying the plugin from a real repository.
- **Do not rely on personal caches** to validate permissions in CI; test in a controlled clean environment.
- **Distinguish scopes** among main build, `buildSrc`, and included builds; one Settings does not automatically control other builds.
- **Use `includeBuild` for internal convention plugins** sharing the same source tree and development lifecycle; use marker publications when sharing across independent repositories.
- **Never apply a plugin merely because its name sounds familiar**: Gradle plugins execute as build logic code with access to the build environment.

## 17. Quick Decision Table

| Need | Mechanism |
| --- | --- |
| Apply core Java plugin | `plugins { id("java") }`, no external plugin repo needed. |
| External plugin by ID/version | `plugins { id("x.y") version "1.0" }` with proper plugin source. |
| Where to find external plugins | `settings.pluginManagement.repositories`. |
| Keep Plugin Portal after adding custom repos | Explicitly write `gradlePluginPortal()`. |
| Manage plugin versions for many modules | `pluginManagement.plugins`, catalog aliases, or root apply false. |
| Change requested version | `resolutionStrategy.eachPlugin { useVersion(...) }`. |
| Missing plugin marker while implementation module exists | `resolutionStrategy.eachPlugin { useModule("g:n:v") }` or publish marker. |
| Plugin marker GAV | `plugin.id:plugin.id.gradle.plugin:plugin.version`. |
| Generate marker publications automatically | `java-gradle-plugin` + `maven-publish` + `gradlePlugin.plugins`. |
| Local plugin in a monorepo | `pluginManagement { includeBuild("plugin-build") }`. |
| Legacy classpath plugin | `buildscript.repositories` + `classpath(...)` + `apply(plugin=...)`. |
| Project Java libraries | `Project.repositories` / `dependencyResolutionManagement.repositories`, not plugin repos. |
| Plugin upload destination | `publishing.repositories`. |
| Diagnose plugin not found | Check ID/version, Settings, marker, implementation, repo/permissions/cache, and logs. |

**Conclusion:** `pluginManagement` handles **plugin requests**, while **plugin markers** connect ID/version to the implementation module when searching for plugins on Maven/Ivy. Core plugins and plugins from included builds do not need Maven markers; private published plugins require markers or alternative mappings. Mastering the boundaries between plugin repositories, dependency repositories, legacy classpath repositories, and publishing destinations makes builds more reliable, easier to diagnose, and more secure.

### Official Gradle Documentation

- [Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html) — plugin DSL, pluginManagement, versions, repositories, resolution rules, and markers.
- [Gradle Plugin Development Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html) — plugin development, marker publication, Maven/Ivy publishing.
- [Precompiled Script Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html) — buildSrc/build-logic and plugin classpath.
- [Declaring Plugin Repositories](https://docs.gradle.org/current/userguide/declaring_repositories_adv.html) — plugin repositories vs. project dependency repositories.
- [Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html) — Settings/plugin resolution and Project configuration.
- [PluginManagementSpec API](https://docs.gradle.org/current/javadoc/org/gradle/plugin/management/PluginManagementSpec.html) — pluginManagement repositories, plugins, resolutionStrategy, includeBuild.
