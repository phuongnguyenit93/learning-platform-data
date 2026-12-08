# Maven Publish Plugin and the Publication, Component, and Repository Model in Gradle

A Java project being able to produce `build/libs/my-library.jar` via `./gradlew jar` does not mean another project can already declare `implementation("com.example:my-library:1.0.0")`. For a library to be resolved by Maven coordinates, it is necessary to publish **the artifact, metadata, and module identity** to a **Maven-compatible repository**. Gradle provides the `maven-publish` plugin for this workflow.

This lesson belongs to the **Artifact Publishing** section of *Build Tool Gradle*. Key topics include: `SoftwareComponent`, `MavenPublication`, `MavenArtifactRepository`, generated publishing tasks, Maven POM, Gradle Module Metadata, Java API/runtime dependencies, and how consumers use the artifact. The hands-on example builds a **Java 17 + Gradle Kotlin DSL** library, publishes it to a directory-based repository, and then uses a **standalone Gradle consumer** to resolve the artifact by GAV. The end of the lesson covers publishing to Maven Local, remote repositories, snapshot/release, signing, CI, and error diagnosis.

## 1. Three foundational concepts

| Concept | Gradle object | Question answered |
| --- | --- | --- |
| Component | `SoftwareComponent` | **What** does the project produce, including which artifacts and variants/dependencies? |
| Publication | `MavenPublication` | What **GAV coordinates, artifacts, and metadata** does the Maven release have? |
| Repository | `MavenArtifactRepository` | **Where** is the publication uploaded? |

Diagram:

~~~text
src/main/java
    |
    v
Java library component: components["java"]
    | Java API/runtime variants + artifacts + dependencies
    |
    v
MavenPublication "mavenJava"
    | groupId:artifactId:version
    | JAR, POM, Gradle .module, sources/Javadoc
    |
    v
publishing.repositories.maven("file/remote URL")
    |
    v
Maven repository
    |
    v
Consumer repositories + implementation("group:artifact:version")
~~~

**A component is not a JAR directory**, a publication is not a repository name, and a repository for **publishing** is not a repository for **downloading source dependencies**.

## 2. Building a JAR is not publishing a Maven module

The `java-library` plugin creates Java tasks such as `compileJava`, `jar`, and `build`:

~~~kotlin
plugins {
    id("java-library")
}
~~~

The command:

~~~bash
./gradlew jar
~~~

creates a JAR in `build/libs/`, but does not provide full GAV resolution capability on a registry. A Maven consumer also needs:

- `groupId`, `artifactId`, `version`.
- The `group/path/artifact/version/` repository layout.
- A Maven POM containing identity and external dependencies.
- Gradle Module Metadata if using variant-aware resolution.
- Sources/Javadoc artifacts if required by the publisher.
- An actual upload destination accessible to consumers.

Add the plugin:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}
~~~

`maven-publish` creates the `publishing` infrastructure, but you still must define the publication/component and destination repository for a `publish` to a registry to be meaningful.

## 3. Maven coordinates GAV

A dependency has the form:

~~~text
groupId:artifactId:version

com.example.learning:greeting-lib:1.0.0
~~~

By default, `MavenPublication` obtains the information from:

| Publication | Source |
| --- | --- |
| `groupId` | `project.group` |
| `artifactId` | `project.name` |
| `version` | `project.version` |

Example:

~~~kotlin
group = "com.example.learning"
version = "1.0.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
~~~

If the project name is `greeting-lib`, the default GAV is `com.example.learning:greeting-lib:1.0.0`. The name `mavenJava` is the **Gradle publication** name, not the Maven artifactId.

It can be overridden:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            groupId = "com.example.learning"
            artifactId = "greeting-api"
            version = "2.0.0"
            from(components["java"])
        }
    }
}
~~~

This is a **configuration snippet** that requires a Java component and repository in order to publish. Gradle project path, artifactId, Java package, and JPMS module name are distinct identifiers; do not assume they must match.

## 4. What does `components["java"]` actually carry?

With the Java Library plugin:

~~~text
SoftwareComponent "java"
  |
  +-- apiElements
  |     usage = java-api
  |     main JAR + API dependencies
  |
  +-- runtimeElements
        usage = java-runtime
        main JAR + runtime dependencies
~~~

Each variant has appropriate attributes and dependencies. Consumer compilers typically need the API variant; consumer runtimes need the runtime variant.

A proper publication for a Java library typically uses:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
~~~

Calling `from(components["java"])` brings the **artifacts and dependency metadata** from the Java component into the publication. It is especially important when the library has `api` and `implementation` dependencies.

Do not attach only the JAR and assume metadata is automatically sufficient:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("rawJar") {
            artifact(tasks.named("jar"))
        }
    }
}
~~~

This snippet can upload a JAR when combined with a repository, but it **does not automatically publish Java component variants/dependencies** the way `from(components["java"])` does. For a standard library, use the component rather than just a single archive file.

## 5. A publication is not just a single JAR

A typical `MavenPublication` has:

- A Gradle publication name (for example `mavenJava`).
- GAV, POM name/description/license/SCM/developers.
- A component or custom artifacts.
- Main JAR.
- Sources/Javadoc JARs if enabled.
- Maven POM and Gradle Module Metadata.

The same publication can produce:

~~~text
greeting-lib-1.0.0.jar
greeting-lib-1.0.0-sources.jar
greeting-lib-1.0.0-javadoc.jar
greeting-lib-1.0.0.pom
greeting-lib-1.0.0.module
~~~

**You do not need to create one MavenPublication per JAR.** Additional artifacts usually share the same GAV and use classifiers/extensions to distinguish themselves.

A `MavenPublication` should take only one `SoftwareComponent` via `from(...)`; when multiple distinct product shapes are needed, design appropriate separate publications/variants instead of trying to mix incompatible components.

## 6. `publishing.repositories` is different from `repositories`

For example:

~~~kotlin
repositories {
    mavenCentral()
}
~~~

is where external dependencies are **downloaded** for the build. Meanwhile:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "demoFileRepo"
            url = uri(layout.buildDirectory.dir("repo"))
        }
    }
}
~~~

is where Maven publications are **uploaded**.

| Block | Purpose |
| --- | --- |
| Project `repositories` | Resolve `implementation`, `testImplementation`, etc. |
| Settings `dependencyResolutionManagement.repositories` | Centrally manage dependency-resolution repositories |
| Settings `pluginManagement.repositories` | Locate Gradle plugins |
| `buildscript.repositories` | Download libraries for the buildscript classpath |
| `publishing.repositories` | Publish releases to a Maven-compatible repository |

**`repositories { mavenCentral() }` does not automatically publish to Maven Central.** Nor does a consumer automatically know the producer's `publishing.repositories`: the consumer must declare the appropriate repo in its own build.

The repository name `demoFileRepo` contributes to forming the publishing task name, not the Maven GAV.

## 7. Runnable example: Java 17 library -> Maven file repository -> consumer

The exercise uses **two separate Gradle builds** in one directory, requiring no network upload or registry credentials. The producer builds the library and publishes it into `build/repo`; the consumer depends on the artifact via GAV instead of a project dependency.

### 7.1. Directory tree

~~~text
greeting-publish-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── src/main/java/demo/library/GreetingService.java
└── consumer-demo/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/main/java/demo/consumer/Main.java
~~~

`consumer-demo` has its own `settings.gradle.kts` and **must not be included** in the root settings; it is an independent build. If you replace it with `project(":consumer")` and a project dependency, you are not actually testing Maven publishing.

You need a valid Gradle Wrapper and a Java 17 toolchain compatible with the Gradle version in use. You can generate the Wrapper using a suitable Gradle installation when needed; do not write `gradle-wrapper.jar` manually.

### 7.2. Producer `settings.gradle.kts`

~~~kotlin
rootProject.name = "greeting-lib"
~~~

### 7.3. Producer `build.gradle.kts` — complete

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example.learning"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }

    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            pom {
                name.set("Greeting Library")
                description.set(
                    "Java 17 library used to demonstrate Maven publishing"
                )
            }
        }
    }

    repositories {
        maven {
            name = "demoFileRepo"
            url = uri(layout.buildDirectory.dir("repo"))
        }
    }
}
~~~

Meaning:

1. `java-library` creates the Java component.
2. `maven-publish` adds the `publishing` extension.
3. `group`, project name, and `version` form the GAV.
4. `withSourcesJar()` and `withJavadocJar()` create source/docs artifacts.
5. `MavenPublication("mavenJava")` describes the Maven module.
6. `from(components["java"])` pulls in the Java JAR, variants, and dependencies.
7. `pom` adds human-readable metadata to the POM.
8. The `demoFileRepo` repository has its URL set to the `build/repo` folder.

This is the **complete producer file**. `repositories { mavenCentral() }` is not declared because the demo library uses no external dependencies. Because the target repository is file-based, it requires no credentials.

### 7.4. Producer Java source

`src/main/java/demo/library/GreetingService.java`:

~~~java
package demo.library;

/** A small public API for a published library. */
public final class GreetingService {

    /** Returns a greeting for the supplied name. */
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

Public method, no third-party libraries used. The Javadoc gives the `javadoc` task content to generate.

### 7.5. Build and publish

From the producer root, Linux/macOS:

~~~bash
./gradlew clean build publish --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean build publish --console=plain
~~~

Steps:

- `clean` deletes previous outputs (including `build/repo` if it exists).
- `build` compiles Java and runs lifecycle checks; the demo has no test sources so `test` may report `NO-SOURCE`.
- `publish` runs the appropriate publishing tasks to generate POM/module metadata, JARs, and write them to `demoFileRepo`.
- There is no remote network upload; the Maven repository files reside in the project's `build/repo`.

**Do not run a separate `clean` between the publish step and the consumer run**: it will delete the repository files that the consumer needs to read.

### 7.6. Directory after publish

Expected structure:

~~~text
build/
├── libs/
│   ├── greeting-lib-1.0.0.jar
│   ├── greeting-lib-1.0.0-sources.jar
│   └── greeting-lib-1.0.0-javadoc.jar
├── publications/
│   └── mavenJava/
│       └── pom-default.xml
└── repo/
    └── com/example/learning/greeting-lib/1.0.0/
        ├── greeting-lib-1.0.0.jar
        ├── greeting-lib-1.0.0.pom
        ├── greeting-lib-1.0.0.module
        ├── greeting-lib-1.0.0-sources.jar
        ├── greeting-lib-1.0.0-javadoc.jar
        └── ... checksums or other metadata
~~~

**The tree above illustrates the output layout**, not an exact inventory printout of a single real build. Maven GAV is mapped to a path:

~~~text
com.example.learning -> com/example/learning
greeting-lib         -> greeting-lib
1.0.0                -> 1.0.0

=> com/example/learning/greeting-lib/1.0.0/
~~~

Placing the JAR directly at `build/repo/greeting-lib.jar` is not equivalent to publishing with Maven layout + metadata.

### 7.7. Consumer settings

`consumer-demo/settings.gradle.kts`:

~~~kotlin
rootProject.name = "greeting-consumer"
~~~

### 7.8. Consumer build script

`consumer-demo/build.gradle.kts`:

~~~kotlin
plugins {
    application
}

repositories {
    maven {
        url = uri("../build/repo")
    }
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation("com.example.learning:greeting-lib:1.0.0")
}

application {
    mainClass.set("demo.consumer.Main")
}
~~~

`../build/repo` is the relative path from the consumer directory to the file repo in the producer. If you change the folder tree, you must adjust the repository URL. `maven-publish` is not needed in the consumer.

### 7.9. Consumer Java source

`consumer-demo/src/main/java/demo/consumer/Main.java`:

~~~java
package demo.consumer;

import demo.library.GreetingService;

public final class Main {
    public static void main(String[] args) {
        GreetingService service = new GreetingService();
        System.out.println(service.greet("Gradle"));
    }
}
~~~

### 7.10. Running the consumer after publish

From the **producer root**:

~~~bash
./gradlew -p consumer-demo run --quiet
~~~

PowerShell:

~~~powershell
.\gradlew.bat -p consumer-demo run --quiet
~~~

**Exact stdout printed by Java `Main.main`**:

~~~text
Hello, Gradle!
~~~

This is proof that the consumer uses the artifact through its Maven GAV. Gradle may add environment-dependent logs/warnings, but the line above is the intended Java output.

Inspect the consumer's dependency graph:

~~~bash
./gradlew -p consumer-demo dependencies --configuration compileClasspath
./gradlew -p consumer-demo dependencyInsight --configuration runtimeClasspath --dependency greeting-lib
~~~

You should see `com.example.learning:greeting-lib:1.0.0` selected. If not, check the GAV, file repo path, and publishing task before editing Java source.

## 8. Generated Maven publishing tasks

With publication `mavenJava` and publishing repository `demoFileRepo`:

| Task | Role |
| --- | --- |
| `generatePomFileForMavenJavaPublication` | Generate the Maven POM |
| `generateMetadataFileForMavenJavaPublication` | Generate Gradle Module Metadata |
| `publishMavenJavaPublicationToDemoFileRepoRepository` | Publish a single publication to a single repo |
| `publish` | Aggregate, publish all publications to all configured publishing repos |
| `publishMavenJavaPublicationToMavenLocal` | Publish this publication to Maven Local |
| `publishToMavenLocal` | Maven Local aggregate for all publications |

View actual tasks:

~~~bash
./gradlew tasks --all
~~~

Generate only the POM:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

Publish only one publication/repo pair:

~~~bash
./gradlew publishMavenJavaPublicationToDemoFileRepoRepository
~~~

**`publish` does not write to Maven Local by default.** That is the separate `publishToMavenLocal` task. If you have multiple remote repositories including staging and production, **do not invoke the aggregate `publish`** when you only want to upload to one destination; choose the exact per-repo task.

## 9. Maven POM and Gradle Module Metadata

When publishing a Java component, you typically see:

~~~text
greeting-lib-1.0.0.pom
greeting-lib-1.0.0.module
~~~

The **POM** is XML metadata for Maven-compatible consumers, containing GAV, dependencies, and description. **Gradle Module Metadata (`.module`)** supports richer concepts:

- `java-api`/`java-runtime` variants.
- Attributes such as Java version, usage, and library elements.
- Variant-specific dependencies/constraints.
- Rich versions and component capabilities.
- Feature variants if the library provides them.

The POM cannot express all of Gradle's variant/capability concepts. Gradle publishes `.module` **alongside** the POM to support both Maven clients and Gradle clients. Gradle may include a marker comment in the POM indicating that richer metadata is available.

**Illustrative** POM snippet, not a full XML file with namespaces:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.learning</groupId>
  <artifactId>greeting-lib</artifactId>
  <version>1.0.0</version>
  <name>Greeting Library</name>
</project>
~~~

Inspect the **actual** POM from `build/publications/mavenJava/pom-default.xml` or `build/repo/.../greeting-lib-1.0.0.pom`. Do not edit the generated POM by hand; configure `publishing.publications...pom` in the Gradle DSL.

## 10. How Java `api` and `implementation` become published dependencies

Example of a library using Gson in its **public API** and Commons Lang in its **implementation**:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

repositories {
    mavenCentral()
}

dependencies {
    api("com.google.code.gson:gson:2.13.1")
    implementation("org.apache.commons:commons-lang3:3.17.0")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
~~~

This is a **dependency metadata illustration snippet**, not the complete build file of the file-repo demo.

| Gradle producer scope | Consumer compile API | Consumer runtime | Typical Maven POM mapping |
| --- | --- | --- | --- |
| `api` | Yes | Yes | `compile` |
| `implementation` | Not automatically exposed via API variant | Yes | `runtime` |
| `runtimeOnly` | No | Yes | `runtime` |
| `compileOnly` | Only for producer compiler | Not automatically published as runtime dependency | Not a main dependency by default |
| `compileOnlyApi` | Compile-only public contract | Not automatically included at runtime | Limited representation in Maven POM |

If a library public method returns a Gson type, Gson must be exposed to the consumer compiler. Commons Lang called only inside a method body should not be automatically exposed in the public API.

`from(components["java"])` does this reliably because it carries the Java component's metadata. Simply uploading a JAR with `artifact(...)` does not provide the same contract.

## 11. Sources and Javadoc

In the Java extension:

~~~kotlin
java {
    withSourcesJar()
    withJavadocJar()
}
~~~

Gradle creates sources/Javadoc artifacts for the Java component:

~~~text
greeting-lib-1.0.0.jar
greeting-lib-1.0.0-sources.jar
greeting-lib-1.0.0-javadoc.jar
~~~

The main JAR is bytecode; the sources JAR is for IDE/debugging; the Javadoc JAR contains API documentation HTML. The two additional files are not runtime dependencies.

You do not need to write custom `Jar` tasks for sources/docs when the Java component already supports them. Both enabling `withSourcesJar` and adding a custom sources JAR with the same classifier can cause a duplicate artifact validation failure.

Inspect the output:

~~~bash
./gradlew jar sourcesJar javadocJar
~~~

A public library should provide complete metadata and sources as required by consumers/registries, while still avoiding Javadoc build failures due to invalid documentation or sources.

## 12. Structured POM customization

Example extending the publication (illustrative snippet for a project with the Maven Publish plugin and Java component):

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            pom {
                name.set("Greeting Library")
                description.set("Reusable Java library for greeting examples")

                licenses {
                    license {
                        name.set("Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0")
                    }
                }

                developers {
                    developer {
                        id.set("java-team")
                        name.set("Java Team")
                    }
                }
            }
        }
    }
}
~~~

This is **illustrative syntax**. For real products, declare license/developer/SCM/project URL according to actual data; do not claim a license that does not belong to the project.

Maven Central and many registries may require specific POM fields, signatures, or namespace ownership. If the POM must be changed, **modify Gradle's `pom { ... }`**, not the XML output generated by Gradle.

## 13. Declared versions vs. resolved versions with `versionMapping`

If a producer uses dynamic dependency versions or dependency locking, the **declared** version and the **resolved/tested** version may differ. Gradle Maven Publish provides `versionMapping` to use resolved versions in metadata when needed:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            versionMapping {
                usage("java-api") {
                    fromResolutionOf("runtimeClasspath")
                }
                usage("java-runtime") {
                    fromResolutionResult()
                }
            }
        }
    }
}
~~~

This is a **configuration snippet** that requires an appropriate Java component and dependencies. It makes sense when you want a public release to reflect tested versions, especially with dynamic selectors or dependency locking.

However, the producer's version resolution is not always the best contract for every consumer. You should review the public ABI, Maven POM mapping, and transitive compatibility before applying it. Version Catalogs manage aliases declared in the producer; consumers do not need to download the producer's TOML file to resolve a published GAV.

## 14. Multiple publications and repositories

A project can declare multiple publications, such as a primary Java library and a secondary artifact with a different Maven identity. A single publication can also publish to multiple repositories.

When there are two publishing repositories:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "preview"
            url = uri(layout.buildDirectory.dir("preview-repo"))
        }
        maven {
            name = "staging"
            url = uri(layout.buildDirectory.dir("staging-repo"))
        }
    }
}
~~~

Gradle generates per-repository tasks such as:

~~~text
publishMavenJavaPublicationToPreviewRepository
publishMavenJavaPublicationToStagingRepository
~~~

`publish` invokes both destinations. With **2 publications x 3 repos**, there can be 6 task pairs. Design CI so staging does not accidentally upload to production.

**Do not create multiple publications just for main/sources/Javadoc files.** A single publication can carry multiple artifacts using classifiers. Only when a project truly produces a separate product such as a Maven BOM distinct from a Java library does it need a separate component/publication.

## 15. Publishing to Maven Local

Only a valid publication is required:

~~~bash
./gradlew publishToMavenLocal
~~~

Gradle writes the module into the local Maven repository, usually:

~~~text
~/.m2/repository/
~~~

Consumer:

~~~kotlin
repositories {
    mavenLocal()
}
~~~

These are two distinct operations: `publishToMavenLocal` is **writing**; `mavenLocal()` in the consumer is **reading**. Maven Local is not a shared production registry, generally lacks checksums compared to a file-backed Maven repo, and can hold stale artifacts that cause discrepancies with CI.

Do not add `mavenLocal()` to every project just to mask a publishing error; it can cause consumers to pick up an unpublished local build.

## 16. Remote Maven repository with credentials

When uploading to Nexus/Artifactory/GitHub Packages or an internal Maven server, use HTTPS and appropriate credentials:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "internalRelease"
            url = uri(providers.gradleProperty("publishRepositoryUrl").get())
            credentials(PasswordCredentials::class)
        }
    }
}
~~~

**The snippet above requires the `publishRepositoryUrl` Gradle property to be a real endpoint**, along with credentials provided by CI. Based on the repository name `internalRelease`, Gradle can automatically resolve the properties:

~~~text
internalReleaseUsername
internalReleasePassword
~~~

They can be passed via CI environment variables:

~~~text
ORG_GRADLE_PROJECT_publishRepositoryUrl
ORG_GRADLE_PROJECT_internalReleaseUsername
ORG_GRADLE_PROJECT_internalReleasePassword
~~~

These are **environment variable names**, not passwords. Do not hard-code secrets into buildscripts, Git, or logs. Some registries require a token in an HTTP header or a different authentication method, which must follow the provider's documentation.

Do not disable TLS verification or allow insecure HTTP just to make publishing "stop failing"; fix the URL, certificates, or network policy properly.

## 17. Snapshots, releases, and Maven Central

A versioning convention:

~~~text
1.3.0-SNAPSHOT  -> changing/experimental build
1.3.0           -> release
~~~

Snapshots and releases can use separate repositories with distinct retention and overwrite permissions. Release repos typically forbid overwriting an already-published GAV; a `409 Conflict` error can indicate the version already exists.

For Maven Central, **do not assume an old OSSRH URL can accept default `maven-publish`**. According to Gradle documentation, since **June 30, 2025**, Maven Central no longer supports the legacy deployment protocol/old OSSRH upload workflow. Public Central releases require a plugin/workflow compatible with the **modern Central Portal**, along with namespace ownership, POM metadata, and a signing policy.

`maven-publish` remains the core tool for Maven-compatible repositories and the publication model. However, the **Maven format** and the **registry's upload/approval service** are two separate layers.

## 18. Signing, checksums, and supply-chain safety

A public repository may require signing artifacts. Gradle has the core `signing` plugin:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("signing")
}

// Publication "mavenJava" must be created first.

signing {
    sign(publishing.publications["mavenJava"])
}
~~~

This is an **add-on snippet**, not a mandatory part of the demo. When applying signing, configure keys and passphrases securely; never put plaintext private keys in the source repo.

| Output | Purpose |
| --- | --- |
| `*.jar` | Binary library |
| `*.pom` | Maven metadata |
| `*.module` | Gradle variant metadata |
| `*-sources.jar` | Source attachment |
| `*-javadoc.jar` | Documentation attachment |
| `*.sha256`/`*.sha512` | Checksums for byte verification |
| Signature artifacts | Verify publisher/content under a trust model |

A checksum does not prove publisher identity if an attacker can replace **both the JAR and the checksum**. Signing/verification and repository access controls provide different layers of protection. `publishToMavenLocal` generally does not generate checksum files in the local Maven repository the way file-backed publishing does.

## 19. CI/CD: verifying before a real upload

A local sequence you can run:

~~~bash
./gradlew clean build
./gradlew generatePomFileForMavenJavaPublication
./gradlew generateMetadataFileForMavenJavaPublication
./gradlew publishMavenJavaPublicationToDemoFileRepoRepository
./gradlew -p consumer-demo run
~~~

Four steps to understand:

1. **Build/test**: producer code actually compiles and passes checks.
2. **Inspect metadata**: POM, Gradle Module Metadata, variants.
3. **Staging/file publish**: verify artifact GAV/layout is correct.
4. **Consumer smoke test**: another project resolves the module and runs.

Production releases additionally require approved tags/versions, CI secret management, signing, an immutable artifact policy, and the proper registry endpoint.

The command:

~~~bash
./gradlew publish --dry-run
~~~

only shows **planned tasks**; it does not execute upload actions and therefore **does not prove that registry credentials, TLS, or permissions work**.

## 20. Systematic troubleshooting

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `Unresolved reference: publishing` | `maven-publish` not applied | Add the plugin to the corresponding project |
| `SoftwareComponent with name 'java' not found` | Missing `java`/`java-library` or configured on wrong project | Apply the plugin that creates the component |
| `build/libs/*.jar` exists but `publish` does nothing | Missing publication/repository | Check `publishing` |
| Consumer misses transitive dependencies | Published only the JAR instead of the Java component | Use `from(components["java"])` |
| `Could not find group:artifact:version` | Wrong GAV, wrong file repo URL, not published yet | Compare POM/Maven repository path |
| POM lacks license/SCM | Metadata not configured | Edit `pom { ... }` DSL |
| No `*-sources.jar` | `withSourcesJar()` not enabled | Enable the Java sources variant |
| `Javadoc` fails during publish | Source doc errors or wrong task configuration | Fix Javadoc diagnostics |
| `401 Unauthorized` | Incorrect credentials/token | Check CI secrets/auth scheme |
| `403 Forbidden` | No permission for namespace/repo | Check publish permissions |
| `404 Not Found` | Wrong endpoint or auth server masks errors | Verify URL/provider docs |
| `409 Conflict` | Version already exists, repo forbids overwrite | Bump version/follow release policy |
| SSL handshake fails | Truststore/cert/proxy | Fix TLS, do not disable verification |
| `No matching variant` | JVM version/attributes/capabilities mismatch | Inspect `.module` and consumer environment |
| `publish` uploads to multiple destinations | Aggregates publication x repo | Invoke the specific target task |
| `publish` not visible in Maven Local | Maven Local has its own task | Use `publishToMavenLocal` |
| Consumer picks up stale local build | `mavenLocal()`/cache precedence | Check selected artifact/repo order |
| Maven Central rejects legacy upload | Central Portal changed workflow | Use modern compatible plugin/workflow |
| `clean` deletes demo file repository | Repo resides in `build/repo` | Re-publish before running consumer |
| Duplicate artifact classifier | Duplicate custom source/doc JAR | Remove duplicate artifact |
| Hand-edited generated POM does not persist | Gradle regenerates the POM | Configure `pom` on the publication |

### Producer diagnostic commands

~~~bash
./gradlew --version
./gradlew tasks --all
./gradlew components
./gradlew outgoingVariants
./gradlew generatePomFileForMavenJavaPublication
./gradlew generateMetadataFileForMavenJavaPublication
./gradlew publishMavenJavaPublicationToDemoFileRepoRepository --info
~~~

`components` and `outgoingVariants` show the project's current `SoftwareComponent` and variants. `tasks --all` lists the exact publishing task names. If an upload task requires secrets, do not expose unvetted raw logs publicly.

Inspect the JAR (using JDK tools):

~~~bash
jar tf build/libs/greeting-lib-1.0.0.jar
~~~

Expected to include:

~~~text
demo/library/GreetingService.class
~~~

This is one expected entry in the JAR, not the sole output of `jar tf`.

### Consumer diagnostic commands

~~~bash
./gradlew -p consumer-demo dependencies --configuration compileClasspath
./gradlew -p consumer-demo dependencyInsight --configuration runtimeClasspath --dependency greeting-lib
~~~

Distinguish between **repository missing the artifact**, **metadata present but variant mismatch**, **Java source compile failure**, and **runtime binary incompatibility**. They do not share the same root cause and cannot be fixed by blindly deleting caches.

## 21. Self-check

**Q1.** How do `SoftwareComponent` and `MavenPublication` differ?

**A:** The component describes the product/variants/dependencies; the publication identifies and packages that content into a Maven module.

**Q2.** Does `create<MavenPublication>("mavenJava")` make the Maven artifactId `mavenJava`?

**A:** No. `mavenJava` is the publication name in Gradle; `artifactId` defaults to the project name or an explicit override.

**Q3.** Does `repositories { mavenCentral() }` upload artifacts to Central?

**A:** No. That is a repository for downloading dependencies; publishing is configured via `publishing.repositories`.

**Q4.** Why should you not use only `artifact(tasks.named("jar"))` when publishing a Java library?

**A:** Because it lacks the Java component's dependency/variant model; consumers may fail to receive transitive dependencies properly.

**Q5.** What do you use to publish to Maven Local?

**A:** `./gradlew publishToMavenLocal`. The `publish` task does not do this automatically.

**Q6.** Do `withSourcesJar()` and `withJavadocJar()` each require adding a separate `MavenPublication`?

**A:** No. They normally become supplementary artifacts within the same Java publication.

**Q7.** Which Maven scopes do `api` and `implementation` in a Java library typically map to?

**A:** `api` typically maps to `compile` and `implementation` to `runtime`, alongside more detailed Gradle Module Metadata.

**Q8.** Does a Maven POM store all Gradle capabilities/variants?

**A:** No. `.module` describes Gradle-specific concepts more completely.

**Q9.** A project has 2 publications and 3 publishing repositories. How many pairs can aggregate `publish` publish to?

**A:** Up to 6 validly configured publication-repository pairs.

**Q10.** In the demo, why shouldn't you run `clean` after publishing before running the consumer?

**A:** Because the demo repository lives in `build/repo`; `clean` will delete it.

**Q11.** Why doesn't `publish --dry-run` guarantee HTTPS credentials are valid?

**A:** Dry-run does not execute uploads or perform actual server authentication.

**Q12.** Why shouldn't Maven Central use an old OSSRH URL?

**A:** Central Portal changed its deployment workflow; a currently compatible plugin/flow is needed, along with meeting signing/metadata requirements.

## 22. Pre-release checklist

- [ ] `java-library` and `maven-publish` plugins are applied to the right project.
- [ ] The publication has a correct, stable, and valid GAV.
- [ ] `from(components["java"])` is used for the Java library.
- [ ] Dependency-resolution repositories are not confused with publishing target repositories.
- [ ] Main JAR, source/Javadoc artifacts are complete and not duplicated.
- [ ] POM metadata, dependencies, and Gradle Module Metadata have been reviewed.
- [ ] `api`/`implementation` accurately reflect the public ABI.
- [ ] Toolchain/JVM variant target matches consumers.
- [ ] Producer build/tests PASS.
- [ ] Standalone consumer build resolves the exact GAV from the target repository.
- [ ] CI publish task writes only to approved environments.
- [ ] Credentials/signing keys are stored securely, with no secrets committed.
- [ ] Snapshot/release/versioning policy is clear, with no arbitrary release overwrites.
- [ ] Maven Central workflow aligns with the current Central Portal.
- [ ] Repository errors 401/403/404/409 and TLS have been verified.
- [ ] Generated POM or metadata is not hand-edited to mask DSL errors.

## Official documentation

- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publications, repositories, tasks, POM, version mapping, Maven Local, and Maven Central.
- [Gradle — Publishing a Project as a Module](https://docs.gradle.org/current/userguide/publishing_setup.html): what/where/how and artifact metadata.
- [Gradle — Customizing Publishing](https://docs.gradle.org/current/userguide/publishing_customization.html): custom artifacts, multiple publications/repos.
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): variants, capabilities, constraints, and Maven POM mapping.
- [Gradle — Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): HTTPS, auth schemes, and Gradle credentials.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation` and Java component.
- [Gradle — MavenPublication API](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.publish.maven/-maven-publication/index.html): `from`, `artifact`, GAV, and POM.
- [Gradle — Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): artifact signing.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): consumer dependency reports.
