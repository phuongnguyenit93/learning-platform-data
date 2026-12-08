# Publishing Plugins Internally or to the Gradle Plugin Portal

## 1. Why does a plugin need its own release process?

A Gradle plugin is code **executed while Gradle runs a build**, commonly used to register tasks, create extensions, apply conventions, control dependencies, or configure tools. A plugin may work smoothly inside `buildSrc` or `includeBuild("build-logic")` yet still not be a **release** consumable from a repository.

To reuse it across multiple independent Gradle builds, developers must provide:

- A stable **Plugin ID** for consumers to declare inside `plugins { ... }`.
- An **Implementation class** implementing `Plugin<Project>`.
- An **Implementation JAR** containing classes and the descriptor.
- A **Plugin marker module** letting Gradle translate the plugin ID into implementation coordinates.
- A **Maven POM** and usually Gradle Module Metadata `.module` describing artifacts and dependencies.
- A **Version** representing a governed release.
- A **Repository** readable by consumers and writable by the producer.
- **Verification and metadata** ensuring external consumers can apply the plugin cleanly.

Two common distribution channels:

1. **Internal publishing** via an organization's Maven-compatible repository: combining `java-gradle-plugin` with `maven-publish`.
2. **Public publishing** via the **Gradle Plugin Portal**: using the `com.gradle.plugin-publish` plugin, public metadata, account/credentials, and the Portal's approval workflow.

A plugin can target both channels, yet **not every internal plugin belongs on the Portal**. Plugins carrying proprietary policies, non-public infrastructure URLs, or sensitive code should remain in a private repository.

### 1.1. Overall flow

```text
Producer Gradle plugin source
   |
   +-- Java Plugin<Project> implementation
   +-- plugin ID / implementationClass registration
   +-- tests + validatePlugins
   |
   v
java-gradle-plugin + maven-publish
   |
   +-- plugin implementation JAR
   +-- main implementation Maven POM / .module
   +-- plugin marker POM
   |
   v
Internal Maven or Portal
   |
   v
Consumer settings.gradle.kts
   pluginManagement { repositories { ... } }
   |
   v
Consumer build.gradle.kts
   plugins { id("dev.learning.greeting") version "1.0.0" }
   |
   v
Marker -> implementation module -> load plugin -> register tasks
```

Key takeaway: **publishing the JAR alone is usually insufficient for the `plugins` DSL to locate the plugin**. Consumers need a plugin marker or an equivalent mapping mechanism.

## 2. How do internal publishing and the Gradle Plugin Portal differ?

| Aspect | Internal Maven repository | Gradle Plugin Portal |
| --- | --- | --- |
| Purpose | Shared within a team/enterprise | Shared publicly |
| Repository | Nexus, Artifactory, GitHub Packages, file/HTTP Maven | Gradle Plugin Portal service |
| Plugin publishing | `java-gradle-plugin` + `maven-publish` | `com.gradle.plugin-publish` |
| Authentication | Token, username/password, or repository-specific auth | Portal API key and secret |
| Access control | Can be restricted internally | Approved plugins are generally downloadable publicly |
| Marker module | Must be published for standard `plugins` DSL | Handled by the plugin publishing tooling |
| Metadata | POM, GMM, JAR, checksums, optional signatures | Adds website, VCS URL, displayName, description, tags, and compatibility info |
| Review process | Per organizational policy | Per Portal terms and approval workflow |
| Fit for company-specific plugins | Ideal fit | Usually not |
| Actual upload | `publish` or specific Maven publication task | `publishPlugins` |

A Maven repository can host many artifact kinds, from libraries to Gradle plugins. It has no built-in knowledge of which plugin ID maps to which implementation artifact without marker metadata. By contrast, the Gradle Plugin Portal has workflows and metadata requirements dedicated to plugins.

## 3. Plugin ID, implementation module, marker: three identities to separate

Suppose this lesson's plugin has:

```text
Plugin ID:
  dev.learning.greeting

Implementation class:
  dev.learning.GreetingPlugin

Implementation Maven module:
  dev.learning:greeting-plugin:1.0.0

Plugin marker Maven module:
  dev.learning.greeting:dev.learning.greeting.gradle.plugin:1.0.0
```

Although these names are related, they are **not identical**.

- `dev.learning.greeting` is the identifier users write in the `plugins` DSL.
- `dev.learning.GreetingPlugin` is the Java class loaded at runtime.
- `dev.learning:greeting-plugin:1.0.0` is the implementation's Maven coordinates.
- Markers follow `plugin-id:plugin-id.gradle.plugin:version`.

When a consumer writes:

```kotlin
plugins {
    id("dev.learning.greeting") version "1.0.0"
}
```

Gradle locates the **plugin marker** across plugin repositories. The marker points to the implementation coordinates. Gradle then fetches the implementation JAR and dependencies needed to run the plugin.

### 3.1. Plugin descriptor inside the JAR

Gradle also needs a descriptor mapping the plugin ID to the implementation class. Here, the implementation JAR contains the path:

```text
META-INF/gradle-plugins/dev.learning.greeting.properties
```

with equivalent content:

```properties
implementation-class=dev.learning.GreetingPlugin
```

`java-gradle-plugin` generates the descriptor from the `gradlePlugin { plugins { ... } }` declaration.

**Clear distinction:** the descriptor lives **inside the JAR** so Gradle can apply the plugin; the marker lives **in the repository** so Gradle can resolve a plugin ID to its JAR.

### 3.2. Do not confuse the plugin marker with the implementation's Maven POM

| File/module | Purpose |
| --- | --- |
| `greeting-plugin-1.0.0.jar` | Bytecode and plugin descriptor |
| `greeting-plugin-1.0.0.pom` | Maven metadata for the implementation module |
| `greeting-plugin-1.0.0.module` | Gradle Module Metadata when published |
| `dev.learning.greeting.gradle.plugin-1.0.0.pom` | Marker POM for the plugin ID |
| `META-INF/gradle-plugins/dev.learning.greeting.properties` | File inside the JAR declaring the implementation class |

Consumers can hit **Plugin not found** even when the main JAR sits in the repository if the marker is missing and no custom resolution strategy is configured.

## 4. What do `java-gradle-plugin` and `maven-publish` create?

Gradle plugin development:

```kotlin
plugins {
    `java-gradle-plugin`
    `maven-publish`
}
```

In Kotlin DSL, hyphenated plugin accessors are written in **backticks**.

- `java-gradle-plugin` enables Java Gradle plugin development, plugin IDs, descriptors, and related tasks/test integration.
- `maven-publish` enables publishing Maven publications to defined repositories.
- When both are applied and automated publishing is not disabled, Gradle creates an implementation publication and corresponding marker publications.

With registration name `greeting`:

- Implementation publication is normally named `pluginMaven`.
- Marker publication is normally named `greetingPluginMarkerMaven`.
- Main POM task: `generatePomFileForPluginMavenPublication`.
- Marker POM task: `generatePomFileForGreetingPluginMarkerMavenPublication`.
- Main GMM task: `generateMetadataFileForPluginMavenPublication`.
- Aggregate Maven publishing task: `publish`.

Do not create another `MavenPublication` attaching `jar` manually when `java-gradle-plugin` already configures publications. Manually publishing artifacts without understanding markers often leaves consumers unable to locate the plugin.

### 4.1. Plugin ID vs. registration name

In:

```kotlin
gradlePlugin {
    plugins {
        create("greeting") {
            id = "dev.learning.greeting"
            implementationClass = "dev.learning.GreetingPlugin"
        }
    }
}
```

`create("greeting")` is the **registration name** used for Gradle model/task/publication naming; `id` is the **public ID** used by consumers. Changing the registration name does not change the plugin ID. Changing `id` can be a breaking change requiring a migration plan.

## 5. Runnable hands-on lab: Java 17, publishing to a file-based Maven repository

We will create **two independent Gradle builds**: `plugin-producer` and `plugin-consumer`. A third directory `plugin-repo` acts as a simulated internal Maven repository.

Advantages: no Internet upload, no Portal API key needed, and no mutation of the machine's local Maven cache. The consumer still exercises the real **plugin marker + implementation artifact** resolution path like an external project.

### 5.1. Directory tree

```text
plugin-publishing-lab/
├── plugin-producer/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/dev/learning/
│       │   ├── GreetingPlugin.java
│       │   └── GreetingTask.java
│       └── test/java/dev/learning/
│           └── GreetingPluginTest.java
├── plugin-consumer/
│   ├── settings.gradle.kts
│   └── build.gradle.kts
└── plugin-repo/
    └── ...             (created upon publish)
```

Both builds have their own settings. The lab picks plugin ID `dev.learning.greeting`, group `dev.learning`, and version `1.0.0` solely within lab scope.

The environment requires a modern Gradle running with Java 17, JDK 17/toolchain, and Maven Central or a cache to fetch JUnit test dependencies. A Gradle Wrapper can be generated for each build if not yet present.

### 5.2. Producer settings

**File `plugin-producer/settings.gradle.kts`:**

```kotlin
rootProject.name = "greeting-plugin"
```

The root project name sets the `artifactId` of the Maven implementation module, producing `dev.learning:greeting-plugin:1.0.0` once `group`/`version` are configured below.

### 5.3. Producer build script

**File `plugin-producer/build.gradle.kts`:**

```kotlin
plugins {
    `java-gradle-plugin`
    `maven-publish`
}

group = "dev.learning"
version = "1.0.0"

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.10.2")
}

gradlePlugin {
    plugins {
        create("greeting") {
            id = "dev.learning.greeting"
            implementationClass = "dev.learning.GreetingPlugin"
        }
    }
}

publishing {
    repositories {
        maven {
            name = "Lab"
            url = uri("../plugin-repo")
        }
    }
}

tasks.test {
    useJUnitPlatform()
}
```

Analysis:

- `java-gradle-plugin` registers the plugin and assists descriptor, publication, and validation generation.
- `maven-publish` provides publishing to Maven repositories.
- `gradlePlugin.plugins` defines the plugin ID and implementation class.
- `group`, root project name, and `version` form the implementation coordinates.
- `publishing.repositories` chooses where to **write artifacts**, not where consumers resolve dependencies.
- JUnit dependencies serve only **producer tests**, not plugin runtime dependencies.
- File repo `../plugin-repo` is created next to the build, not on a public registry.

Do not add `artifact(tasks.jar)` into a duplicate publication when automatic publications already exist.

### 5.4. Java plugin implementation

**File `plugin-producer/src/main/java/dev/learning/GreetingPlugin.java`:**

```java
package dev.learning;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class GreetingPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        project.getTasks().register("greet", GreetingTask.class, task -> {
            task.setGroup("demo");
            task.setDescription("Print a greeting from a Gradle plugin");
        });
    }
}
```

**File `plugin-producer/src/main/java/dev/learning/GreetingTask.java`:**

```java
package dev.learning;

import org.gradle.api.DefaultTask;
import org.gradle.api.tasks.TaskAction;

public abstract class GreetingTask extends DefaultTask {
    @TaskAction
    public void greet() {
        getLogger().lifecycle("Hello from internal plugin!");
    }
}
```

The plugin creates a `greet` task. The task class logs a message via the Gradle logger and writes no output file. For production code producing file outputs, tasks need property/input/output annotations and Gradle Configuration Cache testing.

The log line emitted by the task is:

```text
Hello from internal plugin!
```

This is not the entire Gradle console log, only the task's message.

### 5.5. Testing the plugin with Gradle TestKit

`java-gradle-plugin` integrates plugin-under-test classpath support for Gradle TestKit. The functional test creates a temporary Gradle project, applies the plugin ID, and runs `greet` without publishing artifacts.

**File `plugin-producer/src/test/java/dev/learning/GreetingPluginTest.java`:**

```java
package dev.learning;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertTrue;

final class GreetingPluginTest {
    @TempDir
    Path projectDir;

    @Test
    void appliesPluginAndExecutesTask() throws IOException {
        Files.writeString(
                projectDir.resolve("settings.gradle.kts"),
                "rootProject.name = \"fixture\"\n"
        );
        Files.writeString(
                projectDir.resolve("build.gradle.kts"),
                "plugins { id(\"dev.learning.greeting\") }\n"
        );

        BuildResult result = GradleRunner.create()
                .withProjectDir(projectDir.toFile())
                .withArguments("greet", "--stacktrace")
                .withPluginClasspath()
                .build();

        assertTrue(
                result.getOutput().contains("Hello from internal plugin!")
        );
    }
}
```

Run from `plugin-producer`:

```bash
./gradlew test --console=plain
./gradlew validatePlugins --console=plain
```

TestKit verifies the plugin can be applied and the task executes. `validatePlugins` checks Gradle task/plugin configuration rules. Both steps are valuable, yet **do not prove the published artifact has proper marker/POM metadata**; the next step must verify the repository.

### 5.6. Preparing the Gradle Wrapper

If the repo already has a Gradle Wrapper, use it. If creating fresh directories, use a compatible pre-installed Gradle to generate the Wrapper:

```bash
gradle wrapper
```

Run once per build when needed, then use `./gradlew` or Windows PowerShell `.\gradlew.bat`. Run `./gradlew --version` to verify the Gradle JVM and Gradle version rather than assuming JDK 17 is bundled inside the wrapper.

## 6. Publishing to the simulated internal repository

From `plugin-producer`:

```bash
./gradlew clean check publish --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat clean check publish --console=plain
```

The `publish` task is created by `maven-publish` to push configured publications to publishing repositories. It differs from `publishPlugins` of the Plugin Publish Plugin for the Gradle Plugin Portal.

### 6.1. Implementation publication

Main paths:

```text
plugin-repo/
└── dev/learning/greeting-plugin/1.0.0/
    ├── greeting-plugin-1.0.0.jar
    ├── greeting-plugin-1.0.0.pom
    └── greeting-plugin-1.0.0.module
```

The artifact repository may add checksum sidecars and Maven metadata depending on Gradle/repository settings.

### 6.2. Marker publication

Marker coordinates follow:

```text
group    = dev.learning.greeting
artifact = dev.learning.greeting.gradle.plugin
version  = 1.0.0
```

Maven marker file path:

```text
plugin-repo/
└── dev/learning/greeting/
    └── dev.learning.greeting.gradle.plugin/
        └── 1.0.0/
            └── dev.learning.greeting.gradle.plugin-1.0.0.pom
```

The marker POM references implementation module `dev.learning:greeting-plugin:1.0.0`. When the marker is wrong or missing, consumer `plugins` DSL normally cannot resolve the plugin ID via standard resolution even if the implementation JAR is intact.

### 6.3. Inspecting POM and Gradle metadata

From producer:

```bash
./gradlew generatePomFileForPluginMavenPublication
./gradlew generatePomFileForGreetingPluginMarkerMavenPublication
./gradlew generateMetadataFileForPluginMavenPublication
```

Intermediate outputs typically live at:

```text
build/publications/pluginMaven/pom-default.xml
build/publications/pluginMaven/module.json
build/publications/greetingPluginMarkerMaven/pom-default.xml
```

Inspect:

- Main POM: implementation coordinates and plugin runtime dependencies.
- Main `.module`: Gradle Module Metadata describing variants/artifacts/dependencies.
- Marker POM: plugin-ID coordinates and dependency on the main module.

If these publications do not exist, check plugin IDs, `java-gradle-plugin`, `maven-publish`, and whether someone disabled `gradlePlugin.automatedPublishing` or altered publication setup.

### 6.4. Inspecting the plugin descriptor inside the JAR

With the JDK `jar` tool:

```bash
jar tf build/libs/greeting-plugin-1.0.0.jar
```

Look for:

```text
META-INF/gradle-plugins/dev.learning.greeting.properties
dev/learning/GreetingPlugin.class
dev/learning/GreetingTask.class
```

A JAR with an accurate descriptor is still insufficient if the plugin marker has not been published. Conversely, an accurate marker without the implementation class will fail too.

## 7. Consumer applying the published plugin, not local source

**File `plugin-consumer/settings.gradle.kts`:**

```kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("../plugin-repo")
        }
        gradlePluginPortal()
    }
}

rootProject.name = "plugin-consumer"
```

**File `plugin-consumer/build.gradle.kts`:**

```kotlin
plugins {
    id("dev.learning.greeting") version "1.0.0"
}
```

Run inside `plugin-consumer`:

```bash
./gradlew tasks --all
./gradlew greet --console=plain
```

PowerShell:

```powershell
.\gradlew.bat tasks --all
.\gradlew.bat greet --console=plain
```

Once the plugin resolves, the line printed by the task:

```text
Hello from internal plugin!
```

**This is the end-to-end publish check.** The consumer has no `includeBuild("../plugin-producer")`, uses no TestKit `withPluginClasspath()`, and does not declare the implementation JAR as a Java application dependency. Gradle must fetch the marker and implementation from the repository.

### 7.1. `pluginManagement.repositories` is not the same as `repositories`

The `plugins` DSL must resolve plugins **before** Gradle runs ordinary project build script statements. Plugin repositories are declared in settings:

```kotlin
pluginManagement {
    repositories {
        maven { url = uri("../plugin-repo") }
        gradlePluginPortal()
    }
}
```

This block goes in **`settings.gradle.kts`**. Declaring only:

```kotlin
repositories {
    maven { url = uri("../plugin-repo") }
}
```

inside `build.gradle.kts` only configures project dependency repositories, not a replacement for plugin resolution.

### 7.2. Do not use `implementation` to apply a plugin

Misuse:

```kotlin
dependencies {
    implementation("dev.learning:greeting-plugin:1.0.0")
}
```

This is a dependency for Java application/library code when the project has an `implementation` configuration. It **does not call `Plugin.apply`** or create the `greet` task. To apply a plugin, use the `plugins` DSL or appropriate plugin application mechanism.

### 7.3. TestKit does not replace consumer tests

TestKit with `withPluginClasspath()` verifies current plugin code. A consumer resolving from a repo verifies publication artifacts, marker, POM/GMM, coordinates, plugin implementation, and repository accessibility. Both test layers complement each other.

## 8. When a marker is missing: using `resolutionStrategy`

A legacy plugin might publish only the implementation JAR/POM without a marker. A consumer can map the plugin ID to implementation coordinates inside settings:

```kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("../plugin-repo")
        }
    }

    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == "dev.learning.greeting") {
                useModule("dev.learning:greeting-plugin:1.0.0")
            }
        }
    }
}

rootProject.name = "plugin-consumer"
```

This is an **alternative** to the settings in section 7, not a block to append onto a configuration that already has markers.

Benefit: workaround for a known implementation module.

Limitations:

- Does not fix or create the marker in the repository.
- Hardcodes implementation coordinates, requiring manual version mapping maintenance.
- If a consumer requests `2.0.0` while the rule still pins `1.0.0`, the consumer silently gets the wrong version.
- Overly broad rules can redirect unintended plugin IDs.

The sustainable fix is **correcting producer publishing** to emit proper markers, rather than forcing every consumer to maintain custom workarounds.

## 9. Publishing to a real internal Maven repository

When moving from a file repo to Nexus/Artifactory or another Maven server, determine:

- Accurate HTTPS repository URL, separating snapshot/release endpoints if needed.
- Authentication method: username/password, token, or HTTP header.
- Write permissions for publisher, read-only permissions for consumers.
- Immutable release and retention policies.
- Permitted file types: marker POM, main POM, `.module`, JAR, checksums.
- Mirror/proxy configurations on developer machines and CI.
- Credentials supplied via secret stores, never committed.

Kotlin DSL example **illustrating a private Maven endpoint**:

```kotlin
publishing {
    repositories {
        maven {
            name = "Internal"
            url = uri("https://repo.example.org/repository/gradle-plugins/")

            credentials(PasswordCredentials::class) {
                username = providers.environmentVariable("INTERNAL_REPO_USER").orNull
                password = providers.environmentVariable("INTERNAL_REPO_PASSWORD").orNull
            }
        }
    }
}
```

`example.org` is an illustrative domain, not a specific organization's server. Use the real endpoint provided by repository admins before uploading. For repositories using HTTP header tokens, use the matching auth mechanism; do not assume `PasswordCredentials` fits every service.

### 9.1. Distinguishing the two repository directions

In the producer:

```kotlin
publishing {
    repositories {
        maven { url = uri("https://repo.example.org/repository/gradle-plugins/") }
    }
}
```

specifies **where to write** publications.

In consumer settings:

```kotlin
pluginManagement {
    repositories {
        maven { url = uri("https://repo.example.org/repository/gradle-plugins/") }
    }
}
```

specifies **where to read** plugin markers/implementations when resolving the `plugins` DSL. Both may point to the same URL, yet access permissions and purposes differ.

### 9.2. Plugin dependencies must be resolvable

If the plugin implementation declares:

```kotlin
dependencies {
    implementation("com.google.guava:guava:33.3.0-jre")
}
```

then the plugin's Maven publication must declare the Guava dependency properly; consumers also need plugin repositories/mirrors capable of fetching Guava when Gradle loads the plugin.

Having the main JAR on an internal repo is not enough if a transitive dependency resides on Maven Central and the consumer is network-restricted. Verify both the dependency graph and repository access on the **Gradle plugin classpath**, not just the application's `runtimeClasspath`.

## 10. Gradle Plugin Portal: the public route

The Gradle Plugin Portal provides discovery and application via:

```kotlin
plugins {
    id("dev.learning.greeting") version "1.0.0"
}
```

once the plugin ID and version are published and approved. Unlike private Maven repos, the Portal enforces requirements on accounts, plugin metadata, plugin IDs, documentation, and an approval process.

Per the official documentation referenced for this lesson, the example version of the **Plugin Publish Plugin** is `2.2.1`. Pin a version compatible with your project's Gradle Wrapper and consult release notes before upgrading.

### 10.1. What does the Plugin Publish Plugin do automatically?

When using:

```kotlin
plugins {
    id("com.gradle.plugin-publish") version "2.2.1"
}
```

Modern Plugin Publish Plugin (1.0+) automatically applies the **Gradle Plugin Development Plugin** and **Maven Publish Plugin**. It uses the Maven publication model to generate implementation/marker metadata and provides the **`publishPlugins`** task for the Portal.

You do not need to repeat `java-gradle-plugin`/`maven-publish` just to enable the Portal plugin. However, if the same project also publishes internally, understand its automatic publications to avoid creating duplicates.

### 10.2. Portal configuration in Kotlin DSL

This is a **simulated configuration**, not a project immediately eligible for public release:

```kotlin
plugins {
    id("com.gradle.plugin-publish") version "2.2.1"
}

group = "dev.learning"
version = "1.0.0"

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

gradlePlugin {
    website.set("https://example.org/gradle/greeting")
    vcsUrl.set("https://example.org/scm/greeting-plugin")

    plugins {
        create("greeting") {
            id = "dev.learning.greeting"
            implementationClass = "dev.learning.GreetingPlugin"
            displayName = "Greeting task for Gradle"
            description = "Adds a greet task that prints a greeting"
            tags.set(listOf("greeting", "task", "build"))
        }
    }
}
```

In this exercise, `example.org` only shows URL format; it does not prove real docs/source repos exist. The plugin ID is also purely illustrative in the lab and claims no Portal namespace ownership.

**Before real publishing:** use real website/VCS URLs with proper documentation and source, own or hold rights to the plugin ID, provide broadly useful functionality, meet Portal metadata requirements, and ensure the code can be legally distributed.

### 10.3. Key metadata fields

| Field | Purpose |
| --- | --- |
| `website` | Plugin landing/docs page |
| `vcsUrl` | Source control repository URL |
| `id` | Plugin ID applied by users |
| `implementationClass` | Implementation class loaded in Gradle |
| `displayName` | Display name |
| `description` | Plugin purpose and value |
| `tags` | Categorization/search |
| `group` / `version` | Coordinates and release identity |
| Compatibility declarations | Support status for Gradle features |

A demo plugin that merely prints "Hello world" without broad utility may fail Portal approval. **Never use the Portal as a testbed for unfinished learning plugins**.

### 10.4. Compatibility with Gradle features

With Plugin Publish Plugin 2.1+, an API exists to declare support for configuration cache and certain features. Reference Kotlin DSL snippet:

```kotlin
import org.gradle.plugin.compatibility.compatibility

gradlePlugin {
    plugins {
        create("greeting") {
            id = "dev.learning.greeting"
            implementationClass = "dev.learning.GreetingPlugin"
            displayName = "Greeting task for Gradle"
            description = "Adds a greet task"
            tags.set(listOf("greeting", "task", "build"))

            compatibility {
                features {
                    configurationCache = true
                }
            }
        }
    }
}
```

This **replaces the `greeting` registration in the Portal example**; never declare two registrations with the same name in one project. Only set `configurationCache = true` after actually testing the plugin for compatibility. Never claim support inaccurately just for badges or ranking.

If compatibility has not been verified, evaluate carefully before announcing it publicly. Plugins whose task actions touch `Project` improperly or retain unserializable state will break under the configuration cache.

## 11. Preparing a Portal account and credentials

To publish, developers must register a Portal account and obtain an **API key/secret** from the API Keys management area per official instructions.

Gradle can read two Gradle properties:

```properties
gradle.publish.key=...
gradle.publish.secret=...
```

The ellipsis here represents **secret values provisioned outside source**, not runnable credentials. Never commit real credentials into `gradle.properties` in a repository.

CI environments normally supply:

```text
GRADLE_PUBLISH_KEY
GRADLE_PUBLISH_SECRET
```

Use your CI's secret manager to inject environment variables solely into **release jobs** authorized to publish. Do not pass raw secrets via `-Pgradle.publish.secret=...` on the command line when safer injection mechanisms exist, as CLI arguments can leak into process listings/logs.

### 11.1. Do not confuse internal and Portal credentials

- `INTERNAL_REPO_USER`/`INTERNAL_REPO_PASSWORD` in the example are secrets for internal Maven.
- `GRADLE_PUBLISH_KEY`/`GRADLE_PUBLISH_SECRET` are secrets for the Gradle Plugin Portal.
- They are not interchangeable.
- A CI job testing a local Maven repo needs no Portal credentials.
- PRs from untrusted sources must never receive production/Portal publishing privileges.

### 11.2. Never print secrets while debugging

Wrong:

```kotlin
// DO NOT USE:
println(System.getenv("GRADLE_PUBLISH_SECRET"))
```

If you need to verify a variable is configured, log only **present/missing status**, never its value. If credentials leak into logs, rotate them immediately per your organization's incident policy.

## 12. Pre-upload checks and publishing to the Portal

### 12.1. Checking the producer

In a project with Plugin Publish Plugin configured:

```bash
./gradlew clean check validatePlugins --console=plain
```

Verifies compilation, unit/functional tests, and plugin validation. Depending on test setup, `check` may include more or fewer verifications; know your actual task graph.

### 12.2. Portal validation without uploading

```bash
./gradlew publishPlugins --validate-only --console=plain
```

`--validate-only` validates publication readiness **without uploading the plugin to the Portal**. It does not replace reviewing licenses, plugin ID ownership, source/docs, TestKit, and integration tests against Maven staging.

### 12.3. Actual publish

Only once authorized and approved for public release:

```bash
./gradlew publishPlugins --console=plain
```

**This command has external side effects.** Never run it casually "just to see if it works." After upload, the plugin may undergo Portal review; upload task success does not mean consumers can immediately download it.

Once the plugin is approved/listed, test a **clean consumer** using `gradlePluginPortal()` and the official ID/version. Testing a consumer against a file-based Maven repo does not guarantee Portal approval or indexing has finished.

### 12.4. Do not treat the Portal like an internal Maven SNAPSHOT repository

The Plugin Portal enforces strict version/release policies; never treat it as a Maven snapshot repo allowing repeated overwrites. For public releases, ship stable versions and manage changes via new versions.

If a bug is found in `1.0.0` after release, fix the source, test, and release `1.0.1` (or appropriate version)—never upload different bytes under the same release coordinates.

## 13. Groovy DSL equivalents

A Groovy DSL producer for an internal Maven repo can be written as:

**`plugin-producer/build.gradle`:**

```groovy
plugins {
    id 'java-gradle-plugin'
    id 'maven-publish'
}

group = 'dev.learning'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.10.2'
}

gradlePlugin {
    plugins {
        greeting {
            id = 'dev.learning.greeting'
            implementationClass = 'dev.learning.GreetingPlugin'
        }
    }
}

publishing {
    repositories {
        maven {
            name = 'Lab'
            url = uri('../plugin-repo')
        }
    }
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

**Consumer `settings.gradle`:**

```groovy
pluginManagement {
    repositories {
        maven {
            url = uri('../plugin-repo')
        }
        gradlePluginPortal()
    }
}
rootProject.name = 'plugin-consumer'
```

**Consumer `build.gradle`:**

```groovy
plugins {
    id 'dev.learning.greeting' version '1.0.0'
}
```

Switching DSLs leaves Java classes `GreetingPlugin` and `GreetingTask` unchanged. Pick **one** build script DSL per project; do not leave two conflicting build scripts expecting Gradle to merge them.

Portal Groovy DSL:

```groovy
plugins {
    id 'com.gradle.plugin-publish' version '2.2.1'
}

group = 'dev.learning'
version = '1.0.0'

gradlePlugin {
    website = 'https://example.org/gradle/greeting'
    vcsUrl = 'https://example.org/scm/greeting-plugin'

    plugins {
        greeting {
            id = 'dev.learning.greeting'
            implementationClass = 'dev.learning.GreetingPlugin'
            displayName = 'Greeting task for Gradle'
            description = 'Adds a greet task'
            tags = ['greeting', 'task', 'build']
        }
    }
}
```

This too is only a **syntax example**, not Portal metadata for a real project.

## 14. Combining Portal and a private Maven repository in the same producer

Modern Plugin Publish Plugin applies the Maven Publish Plugin automatically, so public projects can add a Maven staging repository to verify publications before uploading to the Portal.

Additive configuration snippet:

```kotlin
publishing {
    repositories {
        maven {
            name = "Staging"
            url = uri(layout.buildDirectory.dir("staging-plugins"))
        }
    }
}
```

Distinguish:

- `publish` pushes Maven publications to configured `publishing.repositories`.
- `publishPlugins` submits the plugin to the Gradle Plugin Portal.
- `publishPlugins --validate-only` checks metadata/upload readiness per Portal plugin rules without uploading.
- `publishToMavenLocal` writes to the user's local Maven cache, different from a dedicated staging repository.

**Do not create duplicate publications** when the Portal plugin already applies `java-gradle-plugin` and `maven-publish`. Inspect the task list/repository paths before adding customizations.

### 14.1. Why is a staging consumer test essential?

A plugin working via `includeBuild` may still produce Maven publications missing markers or POM dependencies. A consumer reading from a staging repository catches:

- Missing markers.
- Markers pointing to the wrong implementation.
- JARs missing descriptors.
- Unresolvable transitive dependencies.
- Plugin compiled bytecode incompatible with the consumer's Gradle JVM.

Hence include at least **one published-mode test pass** in your release pipeline.

## 15. Source mode and published mode are two distinct checks

**Source mode:**

```kotlin
pluginManagement {
    includeBuild("../plugin-producer")
}
```

The plugin applies directly from the included build without downloading published implementations/markers.

**Published mode:**

```kotlin
pluginManagement {
    repositories {
        maven { url = uri("../plugin-repo") }
    }
}
```

The consumer declares `id("dev.learning.greeting") version "1.0.0"` and must resolve it from the repository.

Source mode speeds up local debugging. Published mode verifies the full post-release contract. **Never leave `includeBuild` enabled in a smoke test and claim the marker works.**

## 16. Supply chain and plugin security

A Gradle plugin runs code inside the build process with access to sources, the filesystem, and the CI environment. Thus it must be reviewed as **executable code**, not an inert library.

Required practices:

1. Pin plugin versions and the Gradle Wrapper version.
2. Review plugin sources/maintainers/permissions.
3. Use trusted HTTPS repositories, restricting mirrors/filters by policy.
4. Never grant production tokens to untrusted PRs.
5. Audit plugin transitive dependency graphs and associated CVEs.
6. Enforce appropriate checksums/signatures/dependency verification.
7. Never log secrets inside task actions or build scans.
8. Rotate/revoke credentials upon exposure or permission changes.
9. Maintain an audit trail for releases and approvals.
10. Never publish sensitive internal code, keys, or endpoints to the public Portal.

### 16.1. Signing

Gradle provides the `signing` plugin to sign artifacts when pipelines supply signing keys. With Plugin Publish Plugin 1.0+, signing integration applies when adding the Signing plugin and proper configuration.

```kotlin
plugins {
    signing
}
```

The snippet above only **applies the Signing plugin**, not a complete signing configuration. Signing keys must be supplied securely via a secrets manager per repository requirements. Never commit private signing keys or passphrases.

### 16.2. Do not confuse the plugin classpath with the application classpath

If plugin code needs Guava:

```kotlin
dependencies {
    implementation("com.google.guava:guava:33.3.0-jre")
}
```

declared inside the **plugin producer**, Guava supports the plugin implementation. It is **not automatically added to the app's `implementation`** merely because the app applies the plugin.

Only if plugin code actively calls `project.dependencies.add(...)` does it alter the app's dependency graph. That is an explicit plugin design decision requiring documentation and tests.

## 17. Organizing release CI/CD

A reliable pipeline can split into two branches:

```text
Pull request:
    compile plugin
         |
    test + TestKit + validatePlugins
         |
    generate implementation POM / marker POM
         |
    publish to staging Maven file repo
         |
    consumer apply plugin / run greet
         |
    required quality checks

Release approval:
         |
    +----+----+
    |         |
    v         v
  Internal  Public Portal
  publish   validate-only
  Maven     publishPlugins
  verify    Portal review
  consumer  consumer after approval
```

PR jobs should have no release secrets. When credentials are required to read dependencies, grant minimum privileges; for publishing, isolate a separate job gated by approval and protected environments.

### 17.1. Internal CI commands

With the lab's file-based repo:

```bash
./gradlew clean check validatePlugins --console=plain
./gradlew publish --console=plain
```

The second command publishes to configured repositories. When pointing the URL to a production registry, ensure only authorized jobs run it.

### 17.2. Public Portal CI commands

With Plugin Publish Plugin configured:

```bash
./gradlew clean check validatePlugins --console=plain
./gradlew publishPlugins --validate-only --console=plain
```

Only after release approval, valid credentials, and plugin ID ownership:

```bash
./gradlew publishPlugins --console=plain
```

### 17.3. Artifact immutability

One plugin release version should correspond to **an immutable set of JAR/POM/GMM/marker artifacts**. Overwriting a version leaves caches and proxies serving inconsistent copies. Ship a new version for fixes, keeping changelogs and support matrices clear.

## 18. Common errors and diagnostics

| Symptom | Possible cause | Check/fix |
| --- | --- | --- |
| `Plugin not found` | Missing proper `pluginManagement.repositories` | Fix consumer settings |
| Plugin JAR present, no marker | Artifact published manually | Use `java-gradle-plugin` + `maven-publish` with automated publishing |
| Marker points to wrong implementation | Group/artifact/version mismatch | Inspect marker POM, main POM |
| Missing plugin descriptor | Wrong plugin ID/implementation registration | Inspect JAR `META-INF/gradle-plugins` |
| `ClassNotFoundException` implementation class | Wrong package, JAR missing class | Check `implementationClass` and archive |
| `UnsupportedClassVersionError` | Gradle daemon JVM too old | Pick compatible JVM/target |
| `NoClassDefFoundError` inside plugin task | Missing or conflicting plugin dependency | Check plugin POM/GMM and repositories |
| Consumer 401/403 | Invalid auth/ACL on plugin repo | Grant proper read access |
| 404 marker | Repo lacks marker or wrong URL | Check marker coordinates |
| 404 implementation | Marker exists yet main module unpublished | Publish both implementation and marker |
| `publishPlugins` missing | Missing Plugin Publish Plugin | Check `plugins` block |
| Portal rejects ID | Namespace/ownership rules unmet | Use an authorized plugin ID |
| Portal rejects metadata | Missing URL, description, tags, utility | Fix metadata and docs |
| Portal listing missing after upload | Review/approval/indexing pending | Check Portal status |
| Upload credential error | Secret not injected or lacks permissions | Check CI secret config without printing secret |
| `publish` ran yet consumer still misses plugin | Wrong repo, missing marker, or cache/proxy | Verify exact endpoint accessed by consumer |
| Portal plugin version error | Plugin Publish Plugin incompatible with Gradle version | Pin a supported version |
| Local source mode passes, published mode fails | Missing/wrong publication metadata | Test consumer from Maven staging |
| POM present yet `.module` missing | GMM not published or blocked by proxy | Check generation and Maven repo policy |
| Plugin Java tests pass yet Portal validation fails | Portal enforces extra metadata/policy | Run `publishPlugins --validate-only` and read errors |
| Consumer loads plugin yet `greet` missing | Wrong code/version or task unregistered | Inspect `tasks --all` and source |
| CI prints token to logs | Bad logging/CLI usage | Rotate token, fix secret handling |

### 18.1. Debugging sequence

1. Identify plugin ID/version in consumer.
2. Read `settings.pluginManagement.repositories` and URL/permissions.
3. Verify marker path via `id:id.gradle.plugin:version`.
4. Read marker POM for implementation coordinates.
5. Check main JAR/POM/GMM and dependencies.
6. Inspect plugin JAR for descriptor/class names.
7. Verify Gradle JVM/Java target compatibility.
8. Run `./gradlew greet --stacktrace --info`.
9. Behind proxies, verify the exact repository endpoint used by the consumer.
10. If publication metadata is wrong, fix the producer and release a new version per policy.

Never start by nuking all Gradle caches. `--refresh-dependencies` cannot conjure a marker that was never published.

## 19. Plugin Publish Plugin versions and metadata compatibility

Plugin Publish Plugin 1.0+ uses Maven publications and automatically applies Java Plugin Development/Maven Publish. Very old guides using `pluginBundle` or `mavenCoordinates` are outdated for newer versions.

When reading examples online:

- Check the **Plugin Publish Plugin version** used in the doc.
- Check the supported **Gradle Wrapper version**.
- Prefer modern `gradlePlugin.website`, `gradlePlugin.vcsUrl`, `gradlePlugin.plugins`.
- Never use legacy `mavenCoordinates` with Plugin Publish Plugin 2.x.
- When using 2.1+ compatibility metadata, follow its extension/imports and verify actual support.
- Never pin a random version differing from an article while assuming identical syntax.

### 19.1. Public versioning and namespaces

A plugin ID is a long-lived API. Before publishing on the Portal, ensure you are authorized to use the plugin ID, never impersonating another organization's namespace or colliding with existing plugins.

Changing a plugin ID forces every consumer to edit their `plugins` DSL. When a rename is unavoidable, release and document a clear migration instead of silently repurposing one implementation module behind unrelated markers.

### 19.2. When should one plugin project host multiple IDs?

A producer can register:

```kotlin
gradlePlugin {
    plugins {
        create("greeting") {
            id = "dev.learning.greeting"
            implementationClass = "dev.learning.GreetingPlugin"
        }
        create("reporting") {
            id = "dev.learning.reporting"
            implementationClass = "dev.learning.ReportingPlugin"
        }
    }
}
```

This is an **architectural snippet**, valid only when `ReportingPlugin` is actually implemented. Each ID gets its own marker pointing to the main implementation module per the publishing model. If plugins diverge significantly in release cycles, dependencies, or support matrices, splitting modules/projects is easier to maintain.

## 20. Practice exercises

**Exercise A — mapping identifiers.** Given `dev.learning.greeting`, `dev.learning:greeting-plugin:1.0.0`, and `dev.learning.greeting:dev.learning.greeting.gradle.plugin:1.0.0`, explain the role of each coordinate.

**Exercise B — build the producer.** Create `plugin-producer` from section 5. Run `test`, `validatePlugins`, and `jar`. Confirm the JAR contains the plugin descriptor and both Java classes.

**Exercise C — private lab publish.** Run `publish`, inspect `plugin-repo` for main JAR/POM/GMM and marker POM. Explain why the marker differs from the implementation JAR.

**Exercise D — run the consumer.** Create `plugin-consumer` using the `plugins` DSL against the Maven repo. Run `greet` and verify log `Hello from internal plugin!`.

**Exercise E — missing marker.** In a test copy of the repository, temporarily delete the marker POM and run the consumer. Why isn't having the JAR alone enough?

**Exercise F — explicit resolution.** Use `pluginManagement.resolutionStrategy` to map the plugin ID to the implementation module, then explain its limits when versions change.

**Exercise G — missing main module.** In the test repo, keep the marker yet remove the implementation JAR. Observe the failure and explain why markers do not carry plugin classes.

**Exercise H — changing plugin ID.** Create a new version with a different plugin ID. Which parts of producer, consumer, and marker must change?

**Exercise I — repository permissions.** Design a private Maven repository separating read and write permissions, with credentials injected from a CI secret store.

**Exercise J — plugin classpath.** Add a library to the plugin implementation. Why must the dependency be declared on the producer and resolvable transitively by consumers, rather than in app `implementation`?

**Exercise K — Portal validation.** Configure public metadata in an authorized environment, run `publishPlugins --validate-only`, and contrast with real upload.

**Exercise L — public vs. private.** Which release channel should a plugin enforcing confidential corporate security policies choose? Explain.

**Exercise M — TestKit vs. published mode.** Write one test using `withPluginClasspath()` and one consumer test against the repository. Which bugs does only published-mode testing catch?

**Exercise N — CI release.** Design a PR job with no tokens and a release job running only after approval; identify where actual upload occurs.

**Exercise O — immutable versions.** After releasing `1.0.0`, a minor bug is found. Why publish `1.0.1` instead of overwriting `1.0.0`?

**Exercise P — Gradle versions.** Use a TestKit matrix to verify the plugin across supported versions. Why never advertise compatibility without testing?

### Self-check questions

1. Must a Gradle plugin implementation be a Java application with `main`?
2. When is `Plugin<Project>.apply` invoked?
3. How does a plugin ID differ from implementation Maven coordinates?
4. What is the group/artifact convention of a plugin marker?
5. What information does the descriptor inside the JAR hold?
6. How do `java-gradle-plugin` and `maven-publish` work together?
7. How does publication `pluginMaven` differ from a marker publication?
8. Why is `publish` not synonymous with `publishPlugins`?
9. How does `pluginManagement.repositories` differ from project `repositories`?
10. Can you use the `plugins` DSL without markers, and via what mechanism?
11. Does a consumer TestKit test using `withPluginClasspath` verify repository uploads?
12. Why test a real consumer against a staging Maven repository?
13. Which foundational plugins does the modern Plugin Publish Plugin apply automatically?
14. How do `website`, `vcsUrl`, `description`, and `tags` help on the Portal?
15. When are `GRADLE_PUBLISH_KEY`/`GRADLE_PUBLISH_SECRET` credentials used?
16. Does `publishPlugins --validate-only` upload publicly?
17. Does publish task success guarantee the Portal has approved the plugin?
18. Why shouldn't sensitive internal plugins be published to the Portal?
19. Does a plugin dependency in the producer automatically become a runtime dependency of the Java app?
20. Why must plugin code be compatible with the JVM running Gradle?
21. If a marker POM is missing, can `--refresh-dependencies` fix it?
22. If a repository proxy blocks `.module` files, what should you check?
23. What cache errors do immutable release versions prevent?
24. Why doesn't signing replace source review and functional tests?
25. When is a Gradle TestKit matrix used?
26. Why must a new plugin ID consider namespace/ownership?
27. Why shouldn't PR jobs receive Portal publishing secrets?
28. How many marker publications does a plugin project registering two IDs create?
29. Why shouldn't all plugin implementation dependencies be copied into `app:implementation`?
30. How should a published plugin maintain documentation and migration policies?

## 21. Official documentation

- [Gradle — Publishing Plugins to the Gradle Plugin Portal](https://docs.gradle.org/current/userguide/publishing_gradle_plugins.html)
- [Gradle Plugin Portal — How to Publish a Plugin](https://plugins.gradle.org/docs/publish-plugin)
- [Gradle — Preparing Plugins for Publication](https://docs.gradle.org/current/userguide/preparing_to_publish.html)
- [Gradle — Working with Plugins / Marker Artifacts](https://docs.gradle.org/current/userguide/plugins_intermediate.html)
- [Gradle — Plugin Development](https://docs.gradle.org/current/userguide/java_gradle_plugin.html)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Gradle — Testing Plugins with TestKit](https://docs.gradle.org/current/userguide/test_kit.html)
- [Gradle Plugin Portal — Plugin Publish Plugin](https://plugins.gradle.org/plugin/com.gradle.plugin-publish)

**Remember:** When publishing a Gradle plugin, you need **both the implementation JAR/POM/GMM and the plugin marker**, so consumers can write `plugins { id("...") version "..." }` and Gradle can resolve the right implementation. For internal plugins, combine `java-gradle-plugin` + `maven-publish` into a controlled Maven repository. For public plugins, use `com.gradle.plugin-publish`, supply real metadata and secure credentials, and follow Portal review policies. Verify **the real plugin from a published repository** prior to release, never confusing `publish` with `publishPlugins`.
