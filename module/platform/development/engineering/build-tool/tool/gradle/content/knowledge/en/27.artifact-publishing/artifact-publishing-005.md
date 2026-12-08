# Distinguishing publishToMavenLocal from Publishing to a Remote Repository

**Topic:** Build Tool Gradle  
**Knowledge group:** Artifact Publishing

## Learning objectives

After this lesson, you will be able to:

1. Correctly explain **publication**, **Maven coordinates**, **artifact**, **POM**, **Gradle Module Metadata**, and **repository**, rather than equating "built a JAR" with "published".
2. Distinguish **publishToMavenLocal** (installing a publication into the machine's local Maven cache) from **publish** (sending publications to repositories declared in **publishing.repositories**).
3. Recognize that **publish does not automatically include publishToMavenLocal**, and **publishToMavenLocal does not require a mavenLocal() entry in publishing.repositories**.
4. Distinguish the two repository declarations: **repositories** or `dependencyResolutionManagement.repositories` for **reading dependencies**, and **publishing.repositories** for **writing artifacts**.
5. Know the auto-generated Gradle task names such as **publishMavenJavaPublicationToMavenLocal** and **publishMavenJavaPublicationToStagingDirectoryRepository**, as well as the meaning of the aggregate task **publish**.
6. Create and run a **Gradle Groovy DSL + Java 17** project with **java-library** and **maven-publish**, producing binary JAR, sources JAR, Javadoc JAR, and publication metadata.
7. Test both routes: publishing to **Maven Local** and publishing to a **Maven-formatted repository inside `build/`** (simulating a publish target without a remote server).
8. Create a separate consumer project, verify it can **resolve the same group:artifact:version** from Maven Local and from the directory repository in turn, and run Java 17 with deterministic stdout.
9. Properly configure a **remote HTTPS repository** when a real server exists, using **credentials(PasswordCredentials)** and Gradle properties/environment variables instead of hardcoding secrets.
10. Design a CI/release workflow including testing, provenance, signing, snapshot/release policy, targeting only the right upload task, verifying artifact presence, and handling 401/403/404/409 errors.
11. Understand why **mavenLocal() should not be a default dependency repository in CI/production**, because artifacts can be overwritten, lack clear provenance, and make builds hard to reproduce.
12. Know the current Maven Central limitation: you cannot assume generic `maven-publish` with an old OSSRH URL is enough to publish to Central.

**Bottom line first:** In the Gradle Maven Publish Plugin, **publishToMavenLocal** serves integration testing on the same machine running Gradle; **publish** publishes to repositories **that the project explicitly declares as artifact destinations**. That repository may be a local directory or a real HTTPS service. Therefore **the task name `publish` does not guarantee a network upload occurred**, and a publication appearing under `~/.m2/repository` **does not mean teammates or CI can resolve it**.

## 1. Foundational terminology: build, publication, and repository

A Java library compiled by Gradle may produce:

~~~text
build/classes/java/main/demo/lib/Greetings.class
build/libs/greeting-kit-1.0.0.jar
~~~

These files are **build outputs** in the workspace. They do not automatically become a dependency that a consumer can resolve by Maven coordinates from a repository.

To publish properly in Maven format, you need:

- **Maven publication**: defines which component/artifacts are published.
- **Identity**: `groupId`, `artifactId`, `version`.
- **Repository destination**: a Maven-structured location to store the files.
- **Metadata**: POM and, when applicable, Gradle Module Metadata.
- **Publish task**: executes publishing to a specific destination.

An example module:

~~~text
groupId    = edu.example
artifactId = greeting-kit
version    = 1.0.0

Dependency notation:
edu.example:greeting-kit:1.0.0
~~~

Maven paths typically map `groupId` into nested directories:

~~~text
edu/example/greeting-kit/1.0.0/
    greeting-kit-1.0.0.jar
    greeting-kit-1.0.0.pom
    greeting-kit-1.0.0-sources.jar
    greeting-kit-1.0.0-javadoc.jar
    greeting-kit-1.0.0.module
    ...
~~~

**Do not confuse:** Filenames/paths in `build/libs` and filenames/paths in a repository may look similar, but where they live and how consumers find them **differ**. Consumers typically resolve dependencies by **coordinates + repository**, not by scanning `build/libs` of an arbitrary project.

### 1.1. Easily confused concepts

| Concept | Role | What it does not do automatically |
|---|---|---|
| **jar** | Builds the binary JAR for the Java component | Does not upload to a Maven repository |
| **assemble/build** | Produces outputs and may run validations | Does not install to `~/.m2` or publish remotely |
| **MavenPublication** | Describes artifacts, coordinates, and metadata | Does not publish unless the corresponding task is invoked |
| **publishToMavenLocal** | Writes all Maven publications to the Maven Local of the user running Gradle | Does not upload to a remote server |
| **publish** | Writes all publications to all repositories in `publishing.repositories` | Does not write to Maven Local |
| **publish<Pub>PublicationTo<Repo>Repository** | Writes one publication to one specific repository | Does not write to other targets by default |
| **mavenLocal() when resolving** | Lets a consumer read Maven Local as a dependency repository | Does not publish artifacts |
| **mavenCentral() when resolving** | Lets a consumer download dependencies from Maven Central | Does not grant permission to publish to Maven Central |

**Key point:** **`maven-publish`** itself is a Gradle core plugin. You do not specify a version for `id 'maven-publish'`; you just need a Gradle distribution supporting the API. You still must declare a **`MavenPublication`** such as `mavenJava(MavenPublication)` in `build.gradle`.

## 2. publishToMavenLocal: "installing" onto the machine currently running Gradle

The Gradle task:

~~~bash
./gradlew publishToMavenLocal
~~~

is created by the Maven Publish Plugin when Maven publications exist. It copies/generates artifacts and metadata into the **Maven Local repository**, typically:

~~~text
~/.m2/repository
~~~

on Linux/macOS and the corresponding user directory on Windows:

~~~text
C:\Users\<user>\.m2\repository
~~~

Here `<user>` is a **placeholder for the username**, not a literal name to type into a Gradle script.

**Maven Local is a per-user repository on the current machine**, not an automatically shared repository. If laptop A runs `publishToMavenLocal`, laptop B and other CI runners **cannot automatically see** that artifact.

### 2.1. Maven Local can reside elsewhere than `~/.m2/repository`

Gradle locates Maven Local using a configuration precedence order:

1. Java system property **`maven.repo.local`**, if set.
2. **`localRepository`** in `~/.m2/settings.xml`, if set.
3. **`localRepository`** in `$M2_HOME/conf/settings.xml`, if configured.
4. Default **`~/.m2/repository`**.

Therefore, do not hardcode `~/.m2/repository` and assume Gradle is broken if the actual file is written elsewhere. Check system properties, Maven settings, and the machine environment.

### 2.2. No need for `publishing.repositories.mavenLocal()`

When a publication exists, Gradle automatically registers tasks of type **`PublishToMavenLocal`**. It **does not require** declaring a `mavenLocal()` target inside `publishing.repositories`.

Example:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }
}
~~~

This configuration alone is enough to provide the **`publishToMavenLocal`** task for publication `mavenJava` (with required `group`/`version` configured in a real build).

**Do not add a repository named `MavenLocal` inside `publishing.repositories` just to make this task appear.** The Maven Publish Plugin already provides a dedicated task for Maven Local.

### 2.3. Task names and scope

Assuming the publication name is **`mavenJava`**, Gradle creates:

~~~text
publishMavenJavaPublicationToMavenLocal
publishToMavenLocal
~~~

- **`publishMavenJavaPublicationToMavenLocal`**: publishes only the `mavenJava` publication to Maven Local.
- **`publishToMavenLocal`**: aggregates all `PublishToMavenLocal` tasks for all Maven publications in that project.
- If there are multiple publications (`mavenJava`, `docs`, `marker`, ...), the aggregate task processes them according to the current model.

**In a multi-project build:** A command **`:lib:publishToMavenLocal`** targets project `:lib`. Do not confuse it with every publication across the entire repository; specify the actual required project paths. A root task does not automatically represent all subprojects.

### 2.4. What is Maven Local good for?

Reasonable use cases:

- You edit a library and want to **quickly test a consumer on the same machine**.
- You need to inspect **POM/Gradle Module Metadata** and sources/Javadoc classifiers before a release.
- You want to verify a migration/relocation POM in a temporary consumer.
- Developing a Maven-linked plugin/module before setting up a remote staging repository.
- Testing **Maven interoperability**: confirming a Maven or Gradle consumer can fetch the freshly installed artifact.

What you **should not use** Maven Local as evidence for:

- It does not prove the artifact is stored on a server accessible to the team.
- It does not prove checksums/signatures/provenance satisfy release requirements.
- It does not prove CI can resolve it if CI lacks the same Maven Local contents.
- It does not prove the version is immutable — local artifacts are very easily overwritten.

### 2.5. PublishToMavenLocal does not generate checksums like repository publishing

According to the Gradle User Manual, **`publishToMavenLocal` does not create checksum files** in Maven Local. When publishing to a configured Maven repository, Gradle can generate checksum files alongside artifacts according to publication/repository policy.

Therefore, if your goal is to inspect **`.sha256`/`.sha512`** files of the release package, test publishing to a Maven-formatted repository via a **`file` URL** first rather than using Maven Local alone as a complete benchmark.

## 3. publish: publishing to configured repositories

The task:

~~~bash
./gradlew publish
~~~

is an **aggregate task**. According to the Maven Publish Plugin, it depends on tasks of the form:

~~~text
publish<PublicationName>PublicationTo<RepositoryName>Repository
~~~

for each configured publication/repository pair.

For example, with one publication `mavenJava` and one repo named **`stagingDirectory`**:

~~~text
publish
    └── publishMavenJavaPublicationToStagingDirectoryRepository
          ├── generatePomFileForMavenJavaPublication
          ├── generateMetadataFileForMavenJavaPublication
          └── tasks building the artifacts to publish
~~~

This is an **illustrative diagram**, not a guarantee of exact names/sets of all dependencies across every Gradle/plugin version. Verify with **`./gradlew tasks --all`** or **`./gradlew publish --dry-run`**.

### 3.1. `publish` is not synonymous with remote

You can declare:

~~~groovy
publishing {
    repositories {
        maven {
            name = 'stagingDirectory'
            url = layout.buildDirectory.dir('demo-repo')
        }
    }
}
~~~

Then:

~~~bash
./gradlew publish
~~~

**writes to the local `build/demo-repo` directory on disk**, sending nothing over the Internet. It is still the **`publish` task** because it uses a configured `MavenArtifactRepository`, yet it is not a **remote deployment**.

To upload to a real HTTPS server, you need a **remote repository URL**, network/permissions, and typically credentials:

~~~groovy
publishing {
    repositories {
        maven {
            name = 'companyReleases'
            url = uri('https://repo.example.invalid/maven/releases')
            // credentials would be configured when a real repo exists.
        }
    }
}
~~~

**The `.invalid` domain and URL above are placeholders only, not a real server.** Do not run publish commands against them and do not treat example URLs as destinations owned by your team.

### 3.2. `publish` does not automatically invoke `publishToMavenLocal`

Even when a build has both tasks:

~~~bash
./gradlew publish
./gradlew publishToMavenLocal
~~~

these are **two separate requests**. Running the first does not mean Gradle installed the artifact into Maven Local. Running the second does not mean Gradle uploaded to repositories in `publishing.repositories`.

**If you genuinely need both** in a local workflow, request both:

~~~bash
./gradlew publishToMavenLocal publish
~~~

However, in CI/production releases, **Maven Local is usually unnecessary**; run the specific named repository target or aggregate `publish` per policy to avoid unintended side effects.

### 3.3. What if `publishing.repositories` is empty?

A project with a `MavenPublication` yet **no publishing repository declared** can still have the aggregate **`publish`** task, but it has no corresponding `PublishToMavenRepository` target. Thus, a `publish` command finishing without uploading anywhere **is not proof that a remote artifact exists**.

**Real-world checks:**
- Is there a repository name + URL in `publishing.repositories`?
- Does a **`publishMavenJavaPublicationTo...Repository`** task appear in the task list?
- Did that command actually execute?
- Did the artifact/POM/module metadata appear at the destination?
- Can another consumer resolve from that URL?

Do not rely solely on **`BUILD SUCCESSFUL`** to conclude a remote publish succeeded.

### 3.4. Multiple configured repositories

If a project has:

~~~groovy
publishing {
    repositories {
        maven {
            name = 'staging'
            url = uri('/some/local/staging/path')
        }
        maven {
            name = 'releases'
            url = uri('https://repo.example.invalid/releases')
        }
    }
}
~~~

the **`publish`** task schedules publishing the publication to **all** matching repositories. One destination is a local directory and the other is a server, so running `publish` can produce side effects at **both**.

To target just one destination:

~~~bash
./gradlew publishMavenJavaPublicationToStagingRepository
~~~

**Note:** The task name derives from the **publication name** and **repository name**, not the `artifactId` or directory path. Using a specific task prevents accidental uploads when a build has multiple destinations.

## 4. Two kinds of repositories: downloading dependencies vs. publishing

In Gradle there are at least three common repository contexts:

| Context | Declaration | Function |
|---|---|---|
| **Project dependency repositories** | `repositories { mavenCentral() }` | Find and download dependencies to compile/run/test |
| **Centralized dependency repositories** | `settings.gradle` `dependencyResolutionManagement { repositories ... }` | Centralize dependency-resolution policy across projects |
| **Publishing repositories** | `publishing { repositories { maven { ... } } }` | Receive Maven publications that the project uploads/writes |
| **Plugin repositories** | `settings.gradle` `pluginManagement { repositories ... }` | Locate Gradle plugin implementations |

Three distinct things:
- **`mavenLocal()` in `repositories` for reading** is not a publish command.
- **A publishing repository in `publishing`** is not automatically used by consumers to resolve dependencies.
- **Plugin Portal** is not Maven Central and is not where a Java library `MavenPublication` automatically goes.

Example:

~~~groovy
repositories {
    mavenCentral()
}

publishing {
    repositories {
        maven {
            name = 'stagingDirectory'
            url = layout.buildDirectory.dir('demo-repo')
        }
    }
}
~~~

- **`mavenCentral()`** in the top block is used to resolve third-party Java dependencies.
- **`stagingDirectory`** in the `publishing` block is where **release artifacts are written**.
- Nothing in this example uploads to Maven Central.

### 4.1. Consumers must declare the repository to read from

After the publisher writes:

~~~text
build/demo-repo/edu/example/greeting-kit/1.0.0/...
~~~

another consumer wanting to resolve the module must declare:

~~~groovy
repositories {
    maven {
        url = uri('/absolute/path/to/demo-repo')
    }
}
dependencies {
    implementation 'edu.example:greeting-kit:1.0.0'
}
~~~

The path above is a **sample** and must be replaced with the actual repository path. A publisher does not "push a config" that makes consumers automatically know the repository URL.

For Maven Local, the consumer uses:

~~~groovy
repositories {
    mavenLocal()
}
~~~

but this only works if the **consumer's Maven Local** actually has the module at the right version. On a clean CI machine, a developer's local artifacts generally do not exist.

### 4.2. Repository order affects resolution

Gradle evaluates repositories in order when resolving metadata/modules. If a consumer has:

~~~groovy
repositories {
    mavenLocal()
    mavenCentral()
}
~~~

a module version with matching coordinates in Maven Local can **shadow** the proper version from the remote. Result:
- Developer's machine compiles against the newly self-published JAR.
- Clean CI resolves an older remote JAR, or fails to find the module.
- Same `group:artifact:version` yet different bytes.
- Bugs are hard to reproduce and reproducibility is lost.

**Gradle documentation recommendation:** Restrict `mavenLocal()` to **prototyping**, avoiding it as a standard dependency source for production/CI. When local testing is needed, scope the repository with content filters or use a separate consumer project rather than enabling Maven Local by default in every build.

## 5. Complete lab: Java 17 library and two publishing targets

We create a **`greeting-kit`** library and an independent consumer. The lab **uploads nothing to a real remote**, yet exercises the two distinct paths Gradle separates:

1. **`publishToMavenLocal`** -> the user's Maven Local.
2. **`publish`** -> a **Maven-formatted** repository at `build/demo-repo` (file-based staging).

Then the consumer uses **`mavenLocal()`** and the **file-based Maven repository** in turn to prove **both** contain the module with the same coordinates and the Java app runs.

### 5.1. Requirements

- JDK 17 or an appropriate Gradle Java 17 toolchain.
- A Gradle Wrapper compatible with JDK/toolchain; using a committed Wrapper is recommended.
- No third-party Java libraries needed for the demo code.
- **Javadoc and Maven publication** use core plugins, requiring no community plugins.
- No remote accounts/credentials needed for the lab.

Structure:

~~~text
publish-destinations-lab/
├── settings.gradle
├── build.gradle
├── gradlew                         # if using Wrapper
├── gradlew.bat
├── gradle/wrapper/...               # if using Wrapper
├── src/main/java/demo/lib/
│   └── Greetings.java
└── consumer/
    ├── settings.gradle
    ├── build.gradle
    └── src/main/java/demo/consumer/
        └── Main.java
~~~

**`consumer`** is an **independent Gradle build** with its own `settings.gradle`, not a subproject included in the parent's `settings.gradle`. We do this to simulate another project consuming the published artifact rather than silently using `project(':lib')` as a dependency.

### 5.2. Parent `settings.gradle`

~~~groovy
rootProject.name = 'greeting-kit'
~~~

The root project name is the default **`artifactId`** when creating a `MavenPublication` from `components.java` without overriding `artifactId`.

### 5.3. Complete parent `build.gradle`

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'edu.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }

    // Generate sourcesJar, javadocJar, and documentation variants.
    withSourcesJar()
    withJavadocJar()
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

tasks.named('javadoc', Javadoc) {
    options.encoding = 'UTF-8'
    options.charSet = 'UTF-8'
    options.docEncoding = 'UTF-8'
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            // Java component: binary + sources/Javadoc variants + metadata.
            from components.java

            pom {
                name = 'Greeting Kit'
                description = 'Java 17 library demonstrating Maven publication targets'
            }
        }
    }

    repositories {
        // File-based Maven repository: an upload destination
        // for demonstration, NOT a remote HTTP server.
        maven {
            name = 'stagingDirectory'
            url = layout.buildDirectory.dir('demo-repo')
        }
    }
}
~~~

**Points to understand:**

- **`java-library`** creates the Java component and compile/jar/Javadoc tasks.
- **`maven-publish`** creates the `publishing` extension and publish tasks.
- **`group`/`version`** together with `project.name` define coordinates **`edu.example:greeting-kit:1.0.0`**.
- **`withSourcesJar()`** creates the sources JAR with standard classifier `sources`.
- **`withJavadocJar()`** creates the Javadoc JAR with standard classifier `javadoc`.
- **`from components.java`** adds the Java binary and documentation variants to the Maven publication.
- **`pom`** supplies illustrative `name`/`description`, not yet sufficient metadata for every public repository.
- **`publishing.repositories.maven`** named `stagingDirectory` receives artifacts when running **`publish`**.
- The `demo-repo` target under `build/` is merely a **local directory**, not a remote server.
- There is no `mavenLocal()` in `publishing.repositories`, yet **`publishToMavenLocal` still exists**.

**Do not add `artifact tasks.named('sourcesJar')` or `artifact tasks.named('javadocJar')` to the same publication**, because `withSourcesJar`/`withJavadocJar` already attached them to the Java component. Attaching them again can cause duplicate classifier conflicts.

### 5.4. `Greetings.java` library

**`src/main/java/demo/lib/Greetings.java`**

~~~java
package demo.lib;

/**
 * Public greeting API for the publishing tutorial.
 *
 * <p>This class is stateless and supports Java 17.</p>
 *
 * @since 1.0.0
 */
public final class Greetings {
    private Greetings() {
    }

    /**
     * Creates a greeting for a nonblank name.
     *
     * @param name a nonblank recipient name
     * @return a deterministic greeting
     * @throws IllegalArgumentException when name is null or blank
     */
    public static String hello(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name is blank");
        }
        return "Hello, " + name.strip() + "!";
    }
}
~~~

The code uses valid Java 17: `String.isBlank()`/`strip()` have existed since Java 11, and the static method returns a deterministic string. API documentation lets the `javadoc` task generate valid HTML.

### 5.5. Building the artifacts without publishing yet

From root **`publish-destinations-lab`**, Linux/macOS:

~~~bash
./gradlew clean build
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean build
~~~

Because the demo library has no test sources declared, test tasks may report **`NO-SOURCE`**. That does not prove a quality test suite ran. The goal of this step is to build/prepare the artifacts and Javadoc as configured.

Typical outputs:

~~~text
build/libs/greeting-kit-1.0.0.jar
build/libs/greeting-kit-1.0.0-sources.jar
build/libs/greeting-kit-1.0.0-javadoc.jar
build/docs/javadoc/index.html
~~~

Note that **`build`** may not automatically run `sourcesJar`/`javadocJar` in every task wiring depending on Gradle lifecycle and plugin version; to build them explicitly for inspection, run:

~~~bash
./gradlew jar sourcesJar javadocJar
~~~

Using the JDK `jar` tool:

~~~bash
jar --list --file build/libs/greeting-kit-1.0.0.jar
jar --list --file build/libs/greeting-kit-1.0.0-sources.jar
jar --list --file build/libs/greeting-kit-1.0.0-javadoc.jar
~~~

Expected entries respectively:
- **`demo/lib/Greetings.class`** in the binary JAR.
- **`demo/lib/Greetings.java`** in the sources JAR.
- **`index.html`** and **`demo/lib/Greetings.html`** in the Javadoc JAR.

**This is only the artifact-building stage**; there is no evidence yet that any consumer repository has received the package.

### 5.6. Route A — `publishToMavenLocal`

Run:

~~~bash
./gradlew publishToMavenLocal --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat publishToMavenLocal --console=plain
~~~

Gradle schedules the task:

~~~text
publishMavenJavaPublicationToMavenLocal
~~~

along with the prerequisites needed to create binary/POM/sources/Javadoc/metadata.

Upon success, the typical Maven Local path is:

~~~text
~/.m2/repository/edu/example/greeting-kit/1.0.0/
    greeting-kit-1.0.0.jar
    greeting-kit-1.0.0.pom
    greeting-kit-1.0.0-sources.jar
    greeting-kit-1.0.0-javadoc.jar
    greeting-kit-1.0.0.module     # when Gradle Module Metadata is published
    ...
~~~

**If Maven Local is redirected**, substitute the actual path for `~/.m2/repository`. **`.sha256` or `.sha512` files are not required** in Maven Local; Gradle documentation notes that `publishToMavenLocal` does not generate checksum files here.

Verify on Unix when using the default path:

~~~bash
jar --list --file "$HOME/.m2/repository/edu/example/greeting-kit/1.0.0/greeting-kit-1.0.0.jar"
~~~

Windows PowerShell with the default path:

~~~powershell
jar --list --file "$HOME\.m2\repository\edu\example\greeting-kit\1.0.0\greeting-kit-1.0.0.jar"
~~~

**Important:** Verify the actual file contents exist; a `SUCCESS` task status is insufficient if you are looking at **another user's Maven Local** or checking the wrong path.

### 5.7. Route B — publishing to the directory repository with the `publish` task

Run:

~~~bash
./gradlew publish --console=plain
~~~

Because there is only **one** named repository **`stagingDirectory`**, the aggregate `publish` task invokes:

~~~text
publishMavenJavaPublicationToStagingDirectoryRepository
~~~

It writes the Maven publication under:

~~~text
build/demo-repo/edu/example/greeting-kit/1.0.0/
    greeting-kit-1.0.0.jar
    greeting-kit-1.0.0.pom
    greeting-kit-1.0.0-sources.jar
    greeting-kit-1.0.0-javadoc.jar
    greeting-kit-1.0.0.module
    checksum files generated per Gradle/repository policy
~~~

**This publishes to a FILE-BASED REPOSITORY, not a remote upload.** The lab uses a file repo so you can safely observe the exact same Maven publish task mechanics before swapping the target to a real HTTPS endpoint.

The effect of this command **does not include `publishToMavenLocal`**. If you only ran Route B after `clean` on a machine without an existing Maven Local artifact, do not look in `~/.m2` and conclude Gradle installed it there automatically.

### 5.8. Route C — publishing only one publication/repository pair

If you do not want to run the aggregate task (especially in projects with multiple repositories), invoke the specific name:

~~~bash
./gradlew publishMavenJavaPublicationToStagingDirectoryRepository --console=plain
~~~

Gradle publishes only **`mavenJava`** to **`stagingDirectory`**. It does not send to other repositories and does not install into Maven Local.

**Read the task name like a sentence:**
- **`publish`**: the action.
- **`MavenJavaPublication`**: the publication named `mavenJava`.
- **`ToStagingDirectoryRepository`**: the repository named `stagingDirectory`.

This is a helpful habit to avoid accidental uploads when a project later has `staging`, `snapshots`, `releases`, and `internalRepository`.

## 6. Standalone Gradle consumer: resolving from the right source

Now create a consumer under **`consumer/`** with its own `settings.gradle`. It uses only **published coordinates**, without directly referencing the source project.

### 6.1. `consumer/settings.gradle`

~~~groovy
rootProject.name = 'greeting-consumer'
~~~

### 6.2. Complete `consumer/build.gradle`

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
    mainClass = 'demo.consumer.Main'
}

repositories {
    // -PrepoMode=staging: read from the file repository the publisher just created.
    // Default: read Maven Local (for demo experimentation only).
    if (findProperty('repoMode') == 'staging') {
        maven {
            url = uri('../build/demo-repo')
        }
    } else {
        mavenLocal()
    }
}

dependencies {
    implementation 'edu.example:greeting-kit:1.0.0'
}
~~~

**Explanation:**
- `application` is a core plugin providing Java tasks and `run`.
- `repoMode` is a **Gradle project property** to select the resolution source.
- When invoked with **`-PrepoMode=staging`**, the consumer reads the parent publisher's file-based repo.
- Without that property, the consumer reads the machine's Maven Local.
- Maven Local in this example is **strictly for learning/testing**, not a recommendation to enable in every production build.
- `implementation` points to **Maven module coordinates**, not `implementation project(':parent')`.

The **relative path** `'../build/demo-repo'` is resolved from the **consumer project directory**. In the lab layout, it resolves to **`publish-destinations-lab/build/demo-repo`**. If you move the consumer to a different repository, update the path/URL accordingly.

### 6.3. `consumer/src/main/java/demo/consumer/Main.java`

~~~java
package demo.consumer;

import demo.lib.Greetings;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greetings.hello(" Linh "));
    }
}
~~~

The class imports the API packaged inside the publisher's JAR and does not depend on the sources JAR or Javadoc JAR at runtime.

### 6.4. Running the consumer from Maven Local

From the root, after **Route A** has run `publishToMavenLocal`:

Linux/macOS:

~~~bash
cd consumer
../gradlew run --quiet
cd ..
~~~

Windows PowerShell:

~~~powershell
Set-Location consumer
..\gradlew.bat run --quiet
Set-Location ..
~~~

**Stdout printed by `Main.main`:**

~~~text
Hello, Linh!
~~~

If Gradle reports **`Could not find edu.example:greeting-kit:1.0.0`**, check:
- Did you run `publishToMavenLocal`?
- Are consumer and publisher using the same Maven Local path/user?
- Are the POM and JAR actually in the `group/artifact/version` directory?
- Is there a typo in `group`/`artifact`/`version`?
- Do corporate settings override the repository policy?

Do not add `mavenCentral()` as a default workaround: the demo module **is not published to Maven Central**.

### 6.5. Running the consumer from the directory repository

After **Route B** has run `publish`:

~~~bash
cd consumer
../gradlew run --quiet -PrepoMode=staging
cd ..
~~~

PowerShell:

~~~powershell
Set-Location consumer
..\gradlew.bat run --quiet -PrepoMode=staging
Set-Location ..
~~~

**Stdout is still:**

~~~text
Hello, Linh!
~~~

Same runtime result, yet **two different ways of fetching the dependency**. That is how to verify the exact publish target rather than just looking at task names.

### 6.6. Using `javac`/`java` directly with the published JAR

To verify the actual JAR contains Java 17 runnable code, you can use the JDK without running the Gradle consumer:

Linux/macOS from root, after Route B:

~~~bash
mkdir -p build/manual-consumer
javac -encoding UTF-8 \
  -cp build/demo-repo/edu/example/greeting-kit/1.0.0/greeting-kit-1.0.0.jar \
  -d build/manual-consumer \
  consumer/src/main/java/demo/consumer/Main.java

java -cp "build/manual-consumer:build/demo-repo/edu/example/greeting-kit/1.0.0/greeting-kit-1.0.0.jar" \
  demo.consumer.Main
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build\manual-consumer | Out-Null
javac -encoding UTF-8 -cp build\demo-repo\edu\example\greeting-kit\1.0.0\greeting-kit-1.0.0.jar -d build\manual-consumer consumer\src\main\java\demo\consumer\Main.java
java -cp "build\manual-consumer;build\demo-repo\edu\example\greeting-kit\1.0.0\greeting-kit-1.0.0.jar" demo.consumer.Main
~~~

**Expected stdout:**

~~~text
Hello, Linh!
~~~

This command verifies the actual **binary artifact**, not Maven POM/dependency metadata or remote publishing capability. Therefore testing via the Gradle consumer in sections 6.4–6.5 remains necessary to verify **repository resolution**.

## 7. Comparing observed results in one table

| Command at publisher | Where written | Writes Maven Local? | Uploads over HTTPS? | How to verify |
|---|---|---|---|---|
| **./gradlew jar** | `build/libs` | No | No | `jar --list` |
| **./gradlew publishToMavenLocal** | User's Maven Local | **Yes** | No | Check coordinates under Maven Local, test `mavenLocal()` consumer |
| **./gradlew publish** with `stagingDirectory=file path` | `build/demo-repo` | Not automatically | **No** | Inspect repo directory, test `-PrepoMode=staging` consumer |
| **./gradlew publishMavenJavaPublicationToStagingDirectoryRepository** | Only `stagingDirectory` | Not automatically | No | Check exact target repo |
| **./gradlew publish** with one configured HTTPS repo | Remote repository server | Not automatically | **Yes, if upload succeeds** | Inspect server, verify with a clean consumer |
| **./gradlew publish** with multiple repos | All configured repository targets | Not automatically | Possibly, if HTTPS is in the list | Inspect each target |

The condition "**if upload succeeds**" is critical: authentication errors, firewalls, server policies, or conflicts can make `publish` `FAILED`. Seeing a publish task in the task graph does not prove artifacts were stored remotely.

### 7.1. Specific task names vs. aggregate tasks

| Task | Scope |
|---|---|
| **publishToMavenLocal** | All Maven publications of the project to Maven Local |
| **publishMavenJavaPublicationToMavenLocal** | Only `mavenJava` to Maven Local |
| **publish** | All publications to all repositories in `publishing.repositories` |
| **publishMavenJavaPublicationToStagingDirectoryRepository** | Only `mavenJava` to `stagingDirectory` |
| **publishAllPublicationsToStagingDirectoryRepository** | All publications to `stagingDirectory` |

Task names are generated from **`publicationName`/`repositoryName`**, not from project `group` or `version`. In a multi-project build, there is a project path prefix such as **`:library:publish...`**.

### 7.2. Checking before execution

~~~bash
./gradlew tasks --all
./gradlew publish --dry-run
./gradlew publishToMavenLocal --dry-run
~~~

**`--dry-run` only previews the task graph; it does not upload artifacts and does not create new publications via task actions.** It helps verify which targets are about to run, but **does not verify credentials, remote permissions, or end-to-end upload**.

If CI needs to publish to exactly one destination, invoke the **named repository task** instead of aggregate `publish` when the project has multiple destinations.

## 8. Configuring a remote HTTPS repository securely

When an organization has Nexus, Artifactory, GitHub Packages, or a standard Maven repository, you need:

1. Exact URL for **releases** or **snapshots**.
2. Clear repository name in Gradle.
3. Credentials with publish permissions (never hardcoded).
4. Appropriate network/TLS, proxy, and authentication setup.
5. Immutable release policy, signing, checksums, and metadata.
6. A CI runner with upload permission and sanitized logs.

**REPLACEMENT configuration example for the publisher's `publishing.repositories` section:**

~~~groovy
import org.gradle.api.credentials.PasswordCredentials

publishing {
    repositories {
        maven {
            name = 'companyReleases'
            url = uri('https://repo.example.invalid/maven/releases')
            credentials(PasswordCredentials)
        }
    }
}
~~~

**This is not a real URL.** Replace it with the endpoint supplied by your organization before running publish. With **`name = 'companyReleases'`**, Gradle looks up credentials from two Gradle properties:

~~~text
companyReleasesUsername
companyReleasesPassword
~~~

You can store these properties safely in the user/CI **`~/.gradle/gradle.properties`** with appropriate file permissions, or use environment variables prefixed with **`ORG_GRADLE_PROJECT_`**:

~~~text
ORG_GRADLE_PROJECT_companyReleasesUsername
ORG_GRADLE_PROJECT_companyReleasesPassword
~~~

**Never commit passwords/tokens** in `build.gradle`, a repository-tracked `~/.m2/settings.xml`, committed `gradle.properties`, or code examples containing real values. In CI, supply them from a secret manager and mask logs.

### 8.1. When does Gradle require credentials?

According to Gradle documentation, `credentials(PasswordCredentials)` resolves values based on the **repository name**. Credentials are required only when a task actually uses that repository; merely running a local build or `publishToMavenLocal` **should not force remote secrets to be present** simply because an HTTPS repository is declared without being used.

If Gradle reports missing **`companyReleasesUsername`/`Password`**, check:
- Does the repository name match exact case?
- Are credentials supplied via Gradle properties/env with the exact prefix?
- Does the CI job have permission to read secrets?
- Is publishing to that repo inadvertently requested even though the workflow was meant to be local?

### 8.2. Example command to publish to one specific repository

Once the URL is replaced with a real endpoint and credentials are provided:

~~~bash
./gradlew publishMavenJavaPublicationToCompanyReleasesRepository
~~~

Or if the build has only one publication + repository to publish:

~~~bash
./gradlew publish
~~~

**Do not use `publish` with multiple repositories without checking the task graph first**; it can upload to snapshots and releases simultaneously if both targets are configured without guards.

### 8.3. HTTPS and authentication types

**`PasswordCredentials`** works for username/password or password-style tokens when the repository supports Basic auth. Some services require:
- Header/token authentication,
- OAuth/personal access token,
- AWS S3 credentials,
- GitHub Packages permissions,
- SSL truststore or corporate proxy.

Gradle supports other credential types such as **`HttpHeaderCredentials`**. Do not force Basic auth on a service that accepts only a bearer token header. Follow the repository provider's official guide and keep secrets outside source.

**Never set `allowInsecureProtocol=true`** just to bypass an HTTPS error in a production pipeline; fix the server certificate/truststore or connect to the proper endpoint.

### 8.4. Snapshot vs. release URL

Organizations typically separate:

~~~text
https://repo.example.invalid/maven/snapshots/
https://repo.example.invalid/maven/releases/
~~~

An illustrative policy:

~~~groovy
publishing {
    repositories {
        maven {
            name = 'company'
            def snapshots = uri('https://repo.example.invalid/maven/snapshots')
            def releases = uri('https://repo.example.invalid/maven/releases')
            url = project.version.toString().endsWith('-SNAPSHOT')
                    ? snapshots : releases

            credentials(PasswordCredentials)
        }
    }
}
~~~

This is an **alternative approach**—do not paste it alongside the file-based repo lab. When naming a repository `company`, the corresponding credential properties are **`companyUsername`/`companyPassword`**.

**Limitation:** Snapshot/release routing does not create the target repositories; the server URLs must exist and the account must have permissions. Many repository managers forbid overwriting release versions while allowing multiple snapshot builds. Follow server policy.

### 8.5. Current Maven Central has its own workflow

The Gradle User Manual notes that **Maven Central no longer supports the legacy OSSRH/Maven Deploy protocol as of June 30, 2025**. Therefore, when publishing to Maven Central, use **a plugin/workflow compatible with the current Central Portal**, with full POM metadata, license, developer/SCM info, sources/Javadoc, signing, and account verification.

**Do not claim** that merely pointing `maven-publish` at an old OSSRH endpoint can publish public artifacts. This lab uses only Maven Local and a file repo, and does not perform a live Maven Central upload.

## 9. Versioning, immutable releases, and overwrite risks

### 9.1. Maven Local can be overwritten at the same version

You publish:

~~~text
edu.example:greeting-kit:1.0.0
~~~

then modify the code while keeping **`version = '1.0.0'`** and re-run `publishToMavenLocal`. Local files change bytes under **the same coordinates**, causing consumers on two machines to receive **two different implementations**.

This is a common root cause of:
- "Works on my machine".
- Local tests pass while CI remote fails.
- Attached sources/Javadoc do not match the release binary.
- Dependency cache diverges from the newly overwritten artifact.
- Hard-to-reproduce bugs because Git version and Maven coordinates disagree on bytes.

**Good policy:** Bump the version when publishing a new release, use `-SNAPSHOT` for development per organizational policy, and never republish a release binary with different contents under the same coordinates.

### 9.2. Repository servers may block release redeploys

A repository manager may:
- Allow the initial upload.
- Return `409 Conflict` when `group`/`artifact`/`version` already exist.
- Forbid overwriting release versions.
- Require artifact signing/metadata/provenance.
- Restrict permissions per group or per repo.

Consequently, **`publishToMavenLocal` succeeding does not predict whether HTTPS `publish` will succeed**. Both targets enforce different controls.

### 9.3. Every artifact version must map to one source commit

A stable release should record:
- Git commit/tag,
- Gradle Wrapper/JDK versions,
- build/test results and CI run ID,
- SHA-256/digest of the artifacts,
- publication coordinates,
- repository URL and publish timestamp,
- signing/provenance details per policy.

This information answers "Which commit produced this JAR?". Maven Local by default offers no approval/provenance system comparable to a repository manager.

### 9.4. Snapshots do not replace integration versioning

`-SNAPSHOT` is only a **version convention**, not a guarantee that library binaries remain compatible. Maven snapshot repositories may have specific metadata/timestamp handling. Consumers may cache metadata per rules and not immediately see a newly published snapshot.

When investigating a specific build, inspect the snapshot version, repository state, and Gradle refresh policy; do not solve it by wiping all of `~/.gradle` or arbitrarily changing versions.

## 10. Publishing metadata and consumer compatibility

### 10.1. What is a POM?

Gradle generates a **Maven POM** describing:
- `groupId`, `artifactId`, `version`.
- Name/description and other declared metadata.
- Dependencies published from the Java component.
- License, developers, and SCM details if declared.
- Packaging and required Maven structures.

Gradle Module Metadata can add **variants, attributes, capabilities, and rich dependency constraints** that a POM cannot fully represent.

**Never manually upload just a `.jar` to an HTTP server** without a POM/Module Metadata and declare it a complete Maven publication. Consumer resolution relies on metadata to resolve dependencies accurately.

### 10.2. `from components.java` is the standard configuration

In `java-library`:

~~~groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }
}
~~~

The Java component brings artifacts and dependency variants defined by the plugin. When you enable **`withSourcesJar()`/`withJavadocJar()`**, documentation variants are added to the component and the Maven publication receives the corresponding `sources`/`javadoc` classifiers.

If replaced with manual attachment:

~~~groovy
artifact tasks.named('jar')
~~~

you become responsible for much of the metadata and variants yourself. For standard Java libraries, **`from components.java`** prevents mistakes.

### 10.3. Direct dependencies vs. resolved versions

Per the Gradle Maven Publish Plugin, by default **published dependency versions** come from **declared versions** in the build script, not necessarily the actual resolved versions after conflict rules/constraints. When you need to publish resolved versions in a controlled way, you can use **`versionMapping`**.

Illustrative example:

~~~groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            versionMapping {
                usage('java-api') {
                    fromResolutionOf('runtimeClasspath')
                }
                usage('java-runtime') {
                    fromResolutionResult()
                }
            }
        }
    }
}
~~~

This snippet is meaningful only for modules with external dependencies and an explicit publication policy; **it is unnecessary** in a lab using only JDK types. This matters when using dependency locking or dynamic versions: `publishToMavenLocal` and remote `publish` use **the same defined publication metadata**, so both will share any POM configuration errors.

### 10.4. Consumer tests are the end-to-end check

A file existing in Maven Local or an HTTP repository **is not enough** if:
- The POM lists the wrong `group`/`artifact`/`version`.
- The binary JAR lacks classes or targets an incompatible Java version.
- API dependencies are missing or in the wrong POM scope.
- Sources/Javadoc classifiers are attached with the wrong version.
- Repository credentials/content filters prevent consumers from downloading.
- Consumers resolve a different module variant than expected.

This lab uses an **independent consumer** to verify the interface. In real CI, run consumers in a **clean environment** against the actual target repository, avoiding stale Maven Local artifacts masking missing publishes.

## 11. Safe CI pattern: test locally then publish remotely

A suggested release pipeline:

~~~text
Git commit/tag
    |
    v
Check Gradle Wrapper, JDK, version
    |
    v
compile + test + code quality + checks
    |
    v
generate publication artifacts/POM/metadata
    |
    v
publish to file repo / staging (dry-run safety)
    |
    v
validate artifacts & clean consumer
    |
    v
approve release + credentials
    |
    v
publish to exact HTTPS release repository
    |
    v
verify server storage + resolve consumer from server
    |
    v
record release artifacts, checksums, provenance
~~~

**`publishToMavenLocal` does not have to be a step in CI release.** It is primarily suited for developers testing integration **on the same machine**. CI should use clean, isolated workspaces, staging repositories, or remote artifact managers with traceable logs.

### 11.1. Preflight before remote upload

1. Are **coordinates** (`group`/`artifact`/`version`) accurate?
2. Is the **version** permitted to publish, not colliding with an immutable release?
3. Is the **repository URL** the right snapshot/release target?
4. Does the **task graph** target only the intended publication/repository?
5. Do **credentials** have least-privilege permissions and stay unprinted in plaintext?
6. Do **artifacts/POM/`.module`** exist with accurate contents?
7. Do **JDK/Gradle** versions match policy?
8. Have required **unit/integration tests** executed, not just a stale cache hit when fresh verification is needed?
9. Are **license/NOTICE/signatures** compliant with the receiving repo?
10. Have **dependency versions** and lock states been reviewed?
11. Are **signing keys** protected?
12. Is **publication identity** tied to the right commit/tag/CI job?
13. Can a **test consumer** resolve the artifact from staging?
14. Is there a rollback/quarantine process if the server receives a bad artifact?
15. Are you avoiding republishing different bytes under the same immutable release version?

### 11.2. CI should not upload via ambiguous `publish`

Example of a release job after all prerequisites pass:

~~~bash
./gradlew clean check
./gradlew publishMavenJavaPublicationToCompanyReleasesRepository
~~~

The second command is valid only when the build has a **`companyReleases`** repository with a **real URL**, valid credentials, and a `mavenJava` `MavenPublication`. Do not copy this onto a real machine without pipeline permissions/approval.

**Advantage of the named task:** A build may define `staging`, `snapshots`, `releases`, and `internal` repositories; **`publish`** could target all of them, whereas the named task targets strictly one.

### 11.3. Do not use `publishToMavenLocal` to "populate dependencies" for CI

If CI needs an artifact built by another module, cleaner options exist:
- **Composite build/project dependency** when modules live in the same source workspace.
- **Published snapshot/staging repository** with explicit permissions and versioning.
- **CI artifact handoff** between stages when supported by the pipeline, with valid metadata.
- **Isolated file-based Maven repository** created within the job (distinct from shared Maven Local).

Populating `~/.m2/repository` and relying on it in production builds breaks hermeticity/reproducibility and prevents other runners from reproducing the build.

### 11.4. Multi-project publishing

Suppose:

~~~text
root/
├── core/
├── api/
└── app/
~~~

Each project can declare its own **`MavenPublication`**. A project-scoped task:

~~~bash
./gradlew :core:publishToMavenLocal
./gradlew :api:publishMavenJavaPublicationToCompanyReleasesRepository
~~~

is not equivalent to publishing all modules. Identify **where `maven-publish` is declared** and the exact **task path** per subproject.

When modules depend on `project(':core')`, the Gradle Maven Publish Plugin expresses the dependency's Maven coordinates in metadata, yet consumers can resolve it only if all required upstream modules are also published/available. **Do not upload only the `:app` JAR and assume the remote already has all project dependencies.**

### 11.5. Verify independently after remote publishing

A `SUCCESS` upload task is a good signal, but not complete verification. You can check:
- Repository manager UI/API shows the right `group`/`artifact`/`version`.
- JAR/POM/`.module`/classifiers and checksums appear.
- The server did not unexpectedly alter metadata.
- A clean consumer **not using `mavenLocal()`** can resolve the exact version.
- The consumer compiles/runs on the published Java/JDK version.
- Repository read access policy for target consumers is configured.

**Do not check only the POM by curling a guessed JAR URL** and conclude Gradle metadata is right too. A consumer test is a much more meaningful measurement.

## 12. Common errors and how to resolve them

### Error 1 — Ran `publishToMavenLocal`, yet teammates cannot see the artifact

**Cause:** Maven Local belongs to the local machine/user; it is not shared automatically.

**Fix:** Publish to a centralized repository configured in `publishing.repositories` and grant read URL/access to consumers. Never randomly copy a developer's `.m2` directory onto a server.

### Error 2 — Ran `publish`, yet no files appear in `~/.m2`

**Cause:** **`publish` does not automatically execute `publishToMavenLocal`**.

**Fix:** If local installation is genuinely wanted, invoke `publishToMavenLocal`. If remote upload was intended, check `publishing.repositories`.

### Error 3 — `publish` succeeded, yet the artifact is not on the remote

**Cause:** The target repo is a **file path** or `publishing.repositories` has no real remote destination.

**Fix:** Inspect the repository URL and task graph; `file://` repos are local staging. With a real HTTPS repo, check logs and the server's artifact listing.

### Error 4 — Task `publishToMavenLocal` not found

**Cause:** **`maven-publish`** is not applied, or no `MavenPublication` was created.

**Fix:** Check `plugins { id 'maven-publish' }`, `publishing.publications`, and `./gradlew tasks --all`. Do not try to fix this by adding `mavenLocal()` to dependency resolution `repositories`.

### Error 5 — `MavenPublication` exists, yet `publish` uploads nothing

**Cause:** No destination in `publishing.repositories`, or the task was not invoked for the right project.

**Fix:** Declare a `MavenArtifactRepository` with a URL, check `publishMavenJavaPublicationTo...Repository`, and use the right project task path.

### Error 6 — Consumer cannot find the module in Maven Local

**Cause:** Different user/Maven Local path, wrong coordinates, different version, or consumer did not declare `mavenLocal()`.

**Fix:** Check location precedence, filesystem path, POM/JAR, and consumer repositories. Do not assume `~/.m2` if a system property or Maven settings overrode it.

### Error 7 — Consumer works locally, fails in CI

**Cause:** Developer has a self-published artifact in Maven Local; the clean CI runner does not.

**Fix:** Publish to a shared/staging repository and have CI resolve from there; do not rely on hidden developer machine state.

### Error 8 — HTTP 401 Unauthorized

**Cause:** Missing/incorrect credentials, expired token, or wrong auth scheme.

**Fix:** Check repository name and corresponding Gradle properties, secret manager, token scope, and authentication type. Never print passwords in build logs to debug.

### Error 9 — HTTP 403 Forbidden

**Cause:** Credentials accepted, yet the user/token lacks permission to publish to that path/repository, or repo policy forbids the action.

**Fix:** Check ACLs/roles, repository target, and endpoint path; request proper permissions rather than switching to public/anonymous upload.

### Error 10 — HTTP 404 Not Found

**Cause:** Wrong URL, publishing endpoint differs from browser/download URL, repository does not exist, or path rewritten by proxy.

**Fix:** Check the documented deployment endpoint of Nexus/Artifactory/hosting service and use the exact releases/snapshots URL.

### Error 11 — HTTP 409 Conflict or server forbids redeploy

**Cause:** Release version already exists in an immutable repository, or snapshot/release policy mismatch.

**Fix:** Never overwrite releases; pick a new version, adjust repo policy via approved process, and verify coordinates before uploading.

### Error 12 — Credentials demanded even for a local build

**Cause:** Build script eagerly reads secrets at configuration time, or a remote publishing task was pulled into the graph unintentionally.

**Fix:** Use lazy `credentials(PasswordCredentials)` lookup by repo name, and avoid calling `providers...get()` unconditionally during configuration when unneeded. Inspect the task graph and build logic/plugin callbacks.

### Error 13 — Sources/Javadoc missing from publication

**Cause:** `withSourcesJar()`/`withJavadocJar()` not called, or publication does not use `from components.java`.

**Fix:** Configure the `java` extension and Java component properly, then check `sourcesJar`/`javadocJar` tasks, metadata, and published files. Do not attach them twice when already component variants.

### Error 14 — POM lacks dependencies or has unexpected versions

**Cause:** Manual publication setup, incorrect `versionMapping`, wrong `api`/`implementation` scope, or Java component metadata bypassed.

**Fix:** Use `from components.java`, review the generated POM, and inspect dependency declarations/constraints and `versionMapping` if needed.

### Error 15 — Same version yet consumer receives an old JAR

**Cause:** Overwritten Maven Local, build/repository metadata caches, stale server copy, repository ordering, or reused release version.

**Fix:** Compare SHA-256/byte contents, trace the artifact source, and bump the version for new releases; never wipe caches blindly or keep redeploying the same release version.

### Error 16 — `mavenLocal()` before Maven Central causes inconsistent machines

**Cause:** Matching local coordinates take precedence according to repository order.

**Fix:** Restrict Maven Local to demo consumers, keep it out of production/CI by default, and use content filters or unified remote repositories.

### Error 17 — Single `publish` uploads to multiple repos unintentionally

**Cause:** Aggregate `publish` targets every configured publishing repository.

**Fix:** Use named task `publish<Publication>PublicationTo<Repository>Repository` or clear task/policy guards. Run `publish --dry-run` before releasing.

### Error 18 — File-based Maven repository mistaken for a remote

**Cause:** Seeing the word `publish` or `MavenArtifactRepository` without checking the URL.

**Fix:** Distinguish **`file://` or local filesystem path** from **`https://`**. The lab publishes to `build/demo-repo`, which is completely local.

### Error 19 — Gradle Maven Local lacks checksum files

**Cause:** Gradle `publishToMavenLocal` does not generate checksum files per documentation.

**Fix:** If you need to verify checksum sidecars, test publishing to a file-based Maven repository or an appropriate remote staging repo; do not treat this difference as a publication bug.

### Error 20 — Maven Central rejects generic deploy

**Cause:** Modern Central Portal does not use the legacy OSSRH deployment protocol shown in older examples.

**Fix:** Choose the current Central Portal workflow/plugin, sign artifacts, complete POM/metadata/license fields, and verify release requirements.

### Error 21 — Artifact is on the server yet consumer cannot resolve it

**Cause:** Repository read credentials differ from publish credentials, broken POM/module metadata, wrong content filters/mirror/proxy, unpublished dependencies, or incompatible Java bytecode.

**Fix:** Test the consumer from a clean workspace with the right repository URL and read permissions; run `dependencies`/`dependencyInsight` as needed and inspect server access logs.

## 13. Practical decision matrix

| Situation | Recommended choice |
|---|---|
| Developer tests a library with another app **on the same laptop** | **`publishToMavenLocal`**, demo consumer using `mavenLocal()` deliberately |
| Want to inspect files/checksums/POM before upload without a server | **`publish`** to a **file-based Maven repo** in `build/` or workspace staging |
| Team needs to share an internal library | **`publish`** to an internal HTTPS Maven repository and grant consumer read access |
| Official CI release | Validate, sign per policy, publish via the exact named remote release task |
| Multi-repository build needing only one destination | Use the **specific `publish...To...Repository` task**, avoiding aggregate `publish` |
| Want to test an internal dependency without publishing to a server | Composite/project dependency or isolated staging repository with provenance |
| Releasing to Maven Central | Use current Central Portal workflow/plugin, not legacy OSSRH |
| Want reproducible CI builds | Avoid `mavenLocal()`; use managed remote repositories, pinned versions, and artifact verification |
| Need to verify published module sources/API | `MavenPublication` from `components.java` and a clean consumer workspace |
| Debugging 401/403/409 | Inspect credentials/ACLs/version/repo policy; never switch to anonymous/insecure |

## 14. Pre-publish knowledge checklist

**Build and publication:**

1. Is the right `MavenPublication` created (e.g., `mavenJava`)?
2. Are `group`, `artifactId`, and `version` accurate?
3. Do the Java component and dependency metadata match consumer needs?
4. Do binary/sources/Javadoc files come from the same commit and version?
5. Were the generated POM and `.module` inspected?
6. Have required test/build checks PASSED?

**Destination and Gradle task:**

7. Is the target **Maven Local**, a **file repo**, or **remote HTTPS**?
8. Did you check `publishing.repositories` rather than project `repositories`?
9. Could `publish` target **multiple repos**?
10. Are you using a specific task if you only want one repo?
11. Did you run `--dry-run` to inspect the task graph when accidental uploads are a risk?
12. Is the Maven Local path overridden by settings or system properties?

**Security and release:**

13. Are credentials in Gradle properties/secret manager rather than hardcoded?
14. Are HTTPS/certificates/proxies appropriate for the environment?
15. Does the repository server allow release overwrites?
16. Is snapshot/release routing selected properly by version?
17. Are signing/checksum/notice/license policies met?
18. Are permissions scoped strictly to the right module path without overly broad tokens?

**Verification of results:**

19. Do the artifact/POM/`.module` actually exist at the destination?
2. Does the consumer read from **the right destination** and right coordinates?
21. Is the clean consumer independent of Maven Local on a laptop?
22. Are artifact hashes and source commit recorded for the release?
23. If a publish failed, did you check for partial uploads before retrying?
24. Is there a rollback/quarantine plan for bad artifacts instead of silently overwriting the same version?

## 15. Practice exercises

**Exercise 1.** In a project with publication `mavenJava` and an empty `publishing.repositories`, does running `publishToMavenLocal` require adding `mavenLocal()` to `publishing.repositories` to work?

**Exercise 2.** In that same project, will running `./gradlew publish` automatically upload to Maven Central? Why or why not?

**Exercise 3.** A project has `publishing.repositories.maven` URL pointing to `build/demo-repo`. Is running `publish` considered a remote upload?

**Exercise 4.** A consumer wants to resolve `edu.example:greeting-kit:1.0.0` that the publisher just installed with `publishToMavenLocal`. Which repository must the consumer configure?

**Exercise 5.** Why can a consumer on laptop A resolve a module via `mavenLocal()`, while laptop B cannot find it?

**Exercise 6.** Which specific task do publication `mavenJava` and repository `stagingDirectory` generate?

**Exercise 7.** How do `publish` and `publishToMavenLocal` differ in task dependencies?

**Exercise 8.** Why does adding `repositories { mavenCentral() }` in the publisher not grant upload permission to Maven Central?

**Exercise 9.** If Maven Local contains module `1.0.0` with different bytes from remote `1.0.0`, why can a consumer with `mavenLocal()` listed first pick the wrong copy?

**Exercise 10.** In the lab, which command writes the library to `~/.m2/repository` and which writes to `build/demo-repo`?

**Exercise 11.** A user runs `jar` and looks for the POM in Maven Local, finding nothing. Is Gradle broken?

**Exercise 12.** Why does a remote HTTPS repository need credentials while `publishToMavenLocal` in the same build may not need remote credentials?

**Exercise 13.** For repo name `companyReleases` and `credentials(PasswordCredentials)`, which Gradle property names must be supplied?

**Exercise 14.** For repo name `companyReleases`, what is the exact command to upload only `mavenJava` there?

**Exercise 15.** Why is `publishToMavenLocal` insufficient to verify checksum sidecars of a remote publication?

**Exercise 16.** If publishing to a file repo succeeds yet the consumer fails to resolve, which files/paths should you inspect?

**Exercise 17.** When a project has two repositories (`staging` and `releases`), how many targets can running `publish` upload to?

**Exercise 18.** Why should you bump the version instead of overwriting `1.0.0` in a release repository?

**Exercise 19.** After publishing a Java library, why test a consumer from a clean workspace instead of relying solely on `build/libs/*.jar`?

**Exercise 20.** A repository manager returns HTTP 409 when publishing a release. What does this usually indicate and how should you handle it?

**Exercise 21.** Why should a GitHub Actions/CI runner not depend on a developer's `~/.m2/repository`?

**Exercise 22.** Should modern Maven Central releases use the legacy OSSRH deploy protocol from pre-2025 guides?

### Suggested answers

1. **No.** The Maven Publish Plugin automatically creates `PublishToMavenLocal` tasks for Maven publications.
2. **No.** `publish` targets `publishing.repositories`; with no destination configured, it does not automatically send to Maven Central.
3. **No.** That is a local filesystem repository configured as the publish destination.
4. The consumer adds **`repositories { mavenLocal() }`** in the demo context, using the same Maven Local.
5. Maven Local is **per-machine/per-user**, not a shared server.
6. **`publishMavenJavaPublicationToStagingDirectoryRepository`**.
7. `publish` aggregates `publication->configured repositories` tasks; `publishToMavenLocal` aggregates `publication->Maven Local` tasks.
8. `mavenCentral()` is a **dependency resolution repository**, not a publish endpoint or authentication config.
9. The local repo can override resolution via repository order, causing differences across machines.
10. **`publishToMavenLocal`** writes to Maven Local; **`publish`** with `stagingDirectory` writes to `build/demo-repo`.
11. **No.** `jar` only builds the JAR in the workspace and does not publish a POM.
12. Maven Local is local filesystem; credentials for a named remote repo are needed only when a task targeting that remote repo is requested.
13. **`companyReleasesUsername`** and **`companyReleasesPassword`**, optionally via `ORG_GRADLE_PROJECT_...` environment variables.
14. **`publishMavenJavaPublicationToCompanyReleasesRepository`**.
15. Per Gradle docs, Maven Local publication does not generate checksum files like repository publishing.
16. Check the `group/artifact/version` path, JAR/POM/`.module`/classifiers, consumer repository URL and project properties, and dependency metadata.
17. **Two** targets if both are configured with an appropriate publication.
18. To preserve immutability and reproducibility, avoiding different bytes under the same coordinates.
19. A clean consumer verifies coordinates, metadata, read permissions, and a classpath independent of local build outputs.
20. Usually a conflict/existing version or a policy forbidding redeploys; choose a new version and check repository policy.
21. A developer's Maven Local does not transfer automatically to CI and may hold overwritten artifacts.
22. **No.** Use the current Central Portal workflow/plugin.

## Official references

- [Gradle User Manual — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): `MavenPublication`, `publish`, `publishToMavenLocal`, tasks, publication/repository mapping, checksum differences, current Maven Central note.
- [Gradle User Manual — Publishing Overview](https://docs.gradle.org/current/userguide/publishing_overview.html): publishing components, artifacts, and Maven/Ivy repositories.
- [Gradle User Manual — Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): reading dependencies, local/remote repositories, and resolution order.
- [Gradle User Manual — Supported Repository Types](https://docs.gradle.org/current/userguide/supported_repository_types.html): Maven Local location and caveats for production use.
- [Gradle User Manual — Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): HTTPS, authentication, and `credentials(PasswordCredentials)`.
- [Gradle User Manual — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): credentials, trust, and repository policies.
- [Gradle API — RepositoryHandler.mavenLocal](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/dsl/RepositoryHandler.html): Maven Local path resolution order.
- [Gradle API — MavenPublication](https://docs.gradle.org/current/javadoc/org/gradle/api/publish/maven/MavenPublication.html): identity, artifacts, `pom`, `versionMapping`.
- [Gradle API — PublishToMavenLocal](https://docs.gradle.org/current/javadoc/org/gradle/api/publish/maven/tasks/PublishToMavenLocal.html): Maven Local publishing task.
- [Gradle API — PublishToMavenRepository](https://docs.gradle.org/current/javadoc/org/gradle/api/publish/maven/tasks/PublishToMavenRepository.html): target Maven repository publishing task.
- [Gradle User Manual — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `java-library` component and dependency metadata.
- [Gradle User Manual — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinning the Gradle version for builds and releases.

**Remember:** **`publishToMavenLocal`** installs all Maven publications of a project into the machine's Maven Local, useful for local consumer testing yet never shared automatically. **`publish`** sends publications to destinations in **`publishing.repositories`**, whether a **file-based repository** or an **HTTPS server**; it **does not automatically `publishToMavenLocal`**. Use the named publish task when targeting a single destination, apply proper credentials and versioning policies for remote uploads, verify POM/JAR/metadata at the destination, and validate with a clean consumer. Never allow `mavenLocal()` to become a hidden dependency source in production or CI.
