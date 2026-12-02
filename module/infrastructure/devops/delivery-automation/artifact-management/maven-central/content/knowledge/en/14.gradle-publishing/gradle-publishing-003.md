# Configuring POM Information, sourcesJar, and javadocJar

When releasing a JVM library with Gradle, a publication must fully describe **what the artifact is, who maintains it, where to get the source code, and which license it uses**, while also providing source and documentation packages so users can read, debug, and integrate the library. The Gradle Maven Publish Plugin generates a Maven POM from the publication; the Java plugin can automatically create `sourcesJar` and `javadocJar` and include them in the publication alongside the primary JAR.

These three parts are related but serve different purposes:

- **POM metadata** helps Maven Central and consuming tools identify the project, GAV coordinates, licenses, developers, and SCM.
- **Sources JAR** contains the source code corresponding to the released binary, commonly used by IDEs to open sources, debug, and inspect the implementation.
- **Javadoc JAR** contains generated API documentation, helping IDEs and users look up classes, methods, parameters, and behavior.

Maven Central requires essential POM metadata and requires source/Javadoc JARs for projects with packaging other than `pom`. Therefore, creating only the primary JAR and configuring `pom { }` is not enough for a standard library.

## 1. What does a Gradle publication consist of?

Gradle uses the `maven-publish` plugin to describe how a component is published to the Maven repository format. A `MavenPublication` typically combines:

1. **Component**: describes the software to publish, such as the Java component from `java` or `java-library`.
2. **Artifacts**: primary JAR, sources JAR, Javadoc JAR, and additional artifacts/classifiers.
3. **Identity**: `groupId`, `artifactId`, `version`.
4. **POM metadata**: name, description, URL, licenses, developers, SCM, and other information.

Minimal example:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "io.example"
version = "1.0.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "payment-client"
        }
    }
}
```

In the example, the publication name is `mavenJava`; this name is used to generate Gradle tasks. Default Maven coordinates are taken from the project:

| POM attribute | Default source |
| --- | --- |
| `groupId` | `project.group` |
| `artifactId` | `project.name` |
| `version` | `project.version` |

Those values can be overridden directly inside `MavenPublication`, as shown by setting `artifactId = "payment-client"`. Ensure the GAV in the POM matches the verified namespace and release version. Do not use `-SNAPSHOT` versions for Maven Central releases.

`from(components["java"])` is the key part: Gradle retrieves artifacts and dependency metadata from the Java component to build the publication. When sources/Javadoc variants are enabled on the Java component, they can be included in the publication along with this component.

## 2. Declaring POM metadata with `pom { }`

The POM is the Maven-standard description of a component. Sonatype requires the POM to have valid coordinates and information so users can identify the project. For publicly released libraries, declare at least the following fields:

| POM field | Meaning | How to choose the value |
| --- | --- | --- |
| `groupId` | Release namespace/group | Group authorized for publishing, e.g., `io.example` |
| `artifactId` | Component name | Stable, recognizable name, e.g., `payment-client` |
| `version` | Release version | Concrete version, not ending in `-SNAPSHOT` |
| `name` | Project display name | Clear, understandable library name |
| `description` | Short description | State what problem the library solves, not just repeat the name |
| `url` | Project page | Public homepage or documentation page |
| `licenses` | Licenses applied to the component | Actual license name and license text URL |
| `developers` | Maintainer information | Appropriate public ID/name/email |
| `scm` | Source code management information | Repository URL and valid connection strings |

These fields can be configured inside the `pom` block:

```kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "payment-client"

            pom {
                name = "Payment Client"
                description = "JVM client for the Example payment API."
                url = "https://github.com/example/payment-client"

                licenses {
                    license {
                        name = "The Apache License, Version 2.0"
                        url = "https://www.apache.org/licenses/LICENSE-2.0.txt"
                        distribution = "repo"
                    }
                }

                developers {
                    developer {
                        id = "payment-maintainers"
                        name = "Example Payment Maintainers"
                        email = "maintainers@example.com"
                    }
                }

                scm {
                    connection = "scm:git:https://github.com/example/payment-client.git"
                    developerConnection = "scm:git:ssh://git@github.com/example/payment-client.git"
                    url = "https://github.com/example/payment-client"
                }
            }
        }
    }
}
```

This is an illustrative example. Replace `io.example`, names, emails, URLs, SCM, and license with real project data. Only declare Apache License 2.0 if the owner has the right to license under that license.

### Project name and description

`name` should be the name users see in Central Search or in the POM. `description` should explain the library's functionality and scope in one or two sentences. Avoid generic descriptions such as “A Java library” because they do not help users distinguish the component.

`url` should point to a stable project page, typically the repository page or official website. If a dedicated documentation site is more helpful for consumers, that URL may be used.

### License

Each license needs a name and a URL leading to the corresponding text. Multiple licenses can be listed if the project is genuinely distributed under multiple choices or has multiple applicable terms. Do not copy dependency licenses into the POM as if they were the license of the component itself.

### Developer

Include only contact information that the project can publicly disclose. For organization-maintained projects, a team ID or shared maintainer email can be used instead of unnecessary personal details. Values should help users find the right contact channel.

### SCM

`connection` describes how to access the source repository as an SCM URL. `developerConnection` is typically the URL for users with write access, while `url` is the web address for browsing the repository. The example above uses Git HTTPS for read access and SSH for maintainer access.

Do not include credentials, tokens, or passwords in SCM URLs. Do not use internal URLs only reachable inside a corporate network if consumers need to view public sources.

## 3. Complete POM in Gradle Kotlin DSL

The example below combines identity, component, metadata, and POM fields into a configuration that can serve as a starting point:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "io.example"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "payment-client"

            pom {
                name = "Payment Client"
                description = "JVM client for the Example payment API."
                url = "https://github.com/example/payment-client"

                licenses {
                    license {
                        name = "The Apache License, Version 2.0"
                        url = "https://www.apache.org/licenses/LICENSE-2.0.txt"
                        distribution = "repo"
                    }
                }

                developers {
                    developer {
                        id = "payment-maintainers"
                        name = "Example Payment Maintainers"
                        email = "maintainers@example.com"
                        organization = "Example"
                        organizationUrl = "https://example.com"
                    }
                }

                scm {
                    connection = "scm:git:https://github.com/example/payment-client.git"
                    developerConnection = "scm:git:ssh://git@github.com/example/payment-client.git"
                    url = "https://github.com/example/payment-client"
                }
            }
        }
    }
}
```

The `pom` blocks only add metadata to the generated POM. They do not automatically create a LICENSE file inside the JAR, generate source/Javadoc archives, or verify namespace ownership. Those tasks belong to separate steps in the release process.

If multiple publications are used in one project, each publication can have its own `artifactId` and POM metadata. Configure information matching the component being released, rather than copying another publication's metadata verbatim.

## 4. Creating `sourcesJar` with `withSourcesJar()`

With the Java plugin or Java Library plugin, configure:

```kotlin
java {
    withSourcesJar()
}
```

Gradle automatically creates the `sourcesJar` task, packaging sources from the main source set into a JAR with the `sources` classifier. The artifact is registered as a documentation variant on the Java component and added to the `assemble` lifecycle. When the publication uses `from(components["java"])`, the sources JAR is included in the publication.

With the example coordinates `io.example:payment-client:1.0.0`, the filename is typically:

```text
payment-client-1.0.0-sources.jar
```

The source archive should contain source code corresponding to the binary release:

- Production code in `src/main/java` (and corresponding sources from integrated language plugins).
- `package-info.java` or `module-info.java` files if the project uses them.
- Resources/sources needed for users to understand the component, according to the source set configuration.

Do not include test sources, build files containing secrets, `.env` files, signing keys, credentials, or internal-only content in the sources JAR. If the project has multiple source sets, clearly determine which sources belong to the API and release being published.

### Inspecting the contents of the sources JAR

After running the task, inspect the archive:

```bash
./gradlew :library:sourcesJar
jar tf library/build/libs/payment-client-1.0.0-sources.jar
```

The `:library` path is an example for a subproject named `library`; if the project is at the root, omit that prefix. Verify that the main packages/classes are in the archive and that there are no test sources or sensitive files.

## 5. Creating `javadocJar` with `withJavadocJar()`

Configure:

```kotlin
java {
    withJavadocJar()
}
```

Gradle creates the `javadocJar` task, packaging the output of the `javadoc` task into a JAR with the `javadoc` classifier. This artifact is registered as a documentation variant on the Java component and is published when the Maven Publish Plugin publishes the Java component.

The filename typically looks like:

```text
payment-client-1.0.0-javadoc.jar
```

`javadocJar` does not write documentation content itself. It packages the output generated by the `javadoc` task. Therefore, documentation quality depends on source code, API comments, package documentation, and the project's Javadoc configuration.

Documentation should describe:

- Purpose of public classes/interfaces.
- Meaning of parameters and return values.
- Exceptions that may be thrown and conditions under which they occur.
- Thread-safety, nullability, or lifecycle conditions where meaningful.
- Usage examples for key APIs.
- Limitations and behaviors important to know when integrating.

Do not treat the Javadoc JAR merely as a mandatory file to pass validation. This is documentation that consumers actually download and use in their IDEs.

### Inspecting Javadoc

Run the tasks to generate Javadoc and the archive:

```bash
./gradlew :library:javadoc :library:javadocJar
jar tf library/build/libs/payment-client-1.0.0-javadoc.jar
```

Verify the presence of `index.html`, package/class pages, and required documentation assets. If the `javadoc` task fails, resolve source/doclet/classpath errors before releasing. Do not disable all checks just to produce an empty JAR.

### Kotlin/JVM projects

`withJavadocJar()` uses the Java component's Javadoc task. If the library has Kotlin APIs and needs Kotlin documentation, configure an appropriate documentation tool (such as Dokka) to generate compatible output and attach that output to the publication with the `javadoc` classifier. Do not assume the default Javadoc task will fully document Kotlin declarations.

## 6. Why is `from(components["java"])` important?

Calling `withSourcesJar()` and `withJavadocJar()` registers artifacts as variants on the Java component. The publication needs to consume that component:

```kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

If a publication only declares JARs manually without taking the Java component, the sources/Javadoc variants might not be included as expected. Conversely, if both methods are enabled and `components["java"]` is published, there is usually no need to manually add the same sources/Javadoc JAR again via `artifact(...)`.

Avoid declaring duplicate classifiers. If the same publication contains two `sources` files or two `javadoc` files, consumers may receive artifacts from an unclear source, or Central may reject the bundle due to conflicting contents/filenames.

### When custom artifacts are needed

You may need to create a custom source JAR when selecting specific source sets or a non-default archive structure. If still publishing the Java component, keep `from(components["java"])` so the publication includes the primary JAR and dependency metadata, then attach the custom source artifact exactly once:

```kotlin
val customSourcesJar by tasks.registering(Jar::class) {
    archiveClassifier.set("sources")
    from(sourceSets["main"].allSource)
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifact(customSourcesJar)
        }
    }
}
```

This illustrates a custom publication; you must ensure the task selects the right sources, uses the right classifier, and does not omit dependencies/artifacts provided by the standard component. For typical Java projects, prefer `withSourcesJar()` and `withJavadocJar()`.

## 7. What does Maven Central require?

According to current Sonatype requirements, projects with packaging other than `pom` must provide a source JAR and Javadoc JAR corresponding to the primary JAR. For each released JAR artifact, classifier names must follow Maven convention:

| File | Role |
| --- | --- |
| `payment-client-1.0.0.jar` | Primary binary |
| `payment-client-1.0.0-sources.jar` | Corresponding sources |
| `payment-client-1.0.0-javadoc.jar` | Corresponding Javadoc |
| `payment-client-1.0.0.pom` | Maven metadata |

If a project cannot provide sources or documentation, Sonatype allows uploading placeholder JARs to satisfy validation; the documentation recommends placing a `README.md` inside the JAR directing users to where additional information is available. This is a fallback option, not the preferred way to release when sources and docs can be provided.

The POM must include coordinate information, name, description, URL, licenses, developers, and SCM. Gradle allows configuring these fields via the DSL inside `pom { }`; inspect the generated POM file instead of relying solely on the build script.

## 8. POM and Gradle Module Metadata

When publishing to a Maven repository, Gradle can produce two types of metadata:

- **Maven POM (`.pom`)**: the format understood by Maven and many other tools.
- **Gradle Module Metadata (`.module`)**: describes Gradle's richer variant and dependency model.

Both files are published side-by-side by default in the Maven Publish Plugin; Gradle consumers can use module metadata when recognizing the marker in the POM. The POM remains necessary for Maven compatibility and for Central requirements.

Example publication directory after generation:

```text
build/
└── publications/
    └── mavenJava/
        ├── pom-default.xml
        └── module.json
```

The POM and `.module` do not serve the same purpose and do not replace each other. `pom { }` configures the Maven POM; the component and Gradle variants provide information for Gradle Module Metadata. If you have dependency constraints, capabilities, or special variants, inspect both outputs to avoid losing semantics when consumers use Maven.

## 9. Generating and inspecting outputs before publishing

For a publication named `mavenJava`, key tasks typically include:

| Task | Effect |
| --- | --- |
| `sourcesJar` | Creates the source JAR |
| `javadoc` | Generates API documentation |
| `javadocJar` | Packages Javadoc |
| `generatePomFileForMavenJavaPublication` | Generates the POM |
| `generateMetadataFileForMavenJavaPublication` | Generates Gradle Module Metadata |
| `publishMavenJavaPublicationToMavenLocal` | Publishes the publication to Maven local |
| `publishToMavenLocal` | Aggregate task publishing publications to Maven local |

Tasks can be run in order:

```bash
./gradlew clean
./gradlew :library:sourcesJar :library:javadocJar
./gradlew :library:generatePomFileForMavenJavaPublication
./gradlew :library:generateMetadataFileForMavenJavaPublication
./gradlew :library:publishToMavenLocal
```

If it is a root project, omit `:library:`. Task names are suffixed based on the publication name; if `mavenJava` is changed to `release`, the task names change accordingly.

After running, inspect the files:

```text
library/build/libs/payment-client-1.0.0.jar
library/build/libs/payment-client-1.0.0-sources.jar
library/build/libs/payment-client-1.0.0-javadoc.jar
library/build/publications/mavenJava/pom-default.xml
library/build/publications/mavenJava/module.json
```

The paths above are examples. Project names, archive base names, publications, and build directories may differ.

### POM inspection checklist

Open `pom-default.xml` and check:

- `groupId`, `artifactId`, `version` match the intended GAV.
- `name`, `description`, `url` are present.
- `licenses` lists the right license applied to the component.
- `developers` and `scm` have valid contact/repository information.
- Dependencies generated from the component have the right scopes and versions.
- There are no internal repository URLs, credentials, or private information not meant for consumers.
- There is no POM metadata pointing to defunct websites/repositories.

Sonatype recommends not declaring `<repositories>` and `<pluginRepositories>` in publicly released POMs; required dependencies should be obtainable from Maven Central or an appropriate public repository. Do not require consumers to configure the publisher's internal repositories to download standard dependencies.

### Sources/Javadoc inspection checklist

- The source JAR contains sources for the exact version being released.
- The Javadoc JAR contains documentation for that exact version.
- Both JARs have the `sources` and `javadoc` classifiers following convention.
- They do not contain test sources, secrets, internal build files, or unnecessary binaries.
- Javadoc can be opened and navigated; it is not just an empty archive.
- The files are attached to the right `MavenPublication`.

Archive contents can be inspected with:

```bash
jar tf library/build/libs/payment-client-1.0.0-sources.jar
jar tf library/build/libs/payment-client-1.0.0-javadoc.jar
```

## 10. Local publishing is not Maven Central publishing

`publishToMavenLocal` is a useful testing step: Gradle installs the publication into Maven local, usually `~/.m2/repository`. Another consumer project can read these artifacts to verify GAV, POM, and classifiers.

However, local publishing **does not** prove the Central Portal has received the bundle, validated it, or published the artifacts. These are two different targets:

| Activity | Purpose | Result |
| --- | --- | --- |
| `generatePomFileFor...` | Inspect metadata | POM is generated in the build directory |
| `publishToMavenLocal` | Test publication locally | Artifacts appear in Maven local |
| Central Portal publishing workflow | Upload and release publicly | Deployment is validated/published on Central |

Current Sonatype documentation notes there is no official Gradle plugin released by Sonatype for the Central Publisher Portal. Sonatype lists community plugins and JReleaser as integration options. If using a community plugin, check its documentation, version, maintenance status, and how the plugin creates bundles/signatures before putting it in CI. Configuring the POM and source/Javadoc JARs still belongs to the Gradle publication; the Portal uploader is a separate part of the release workflow.

## 11. Multi-module projects and multiple publications

In a multi-module build, each published module can produce its own POM and archives. Do not configure only the root project and assume all subprojects have correct metadata.

Example library module:

```kotlin
// library/build.gradle.kts
plugins {
    id("java-library")
    id("maven-publish")
}

group = "io.example"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "payment-client"
            pom {
                name = "Payment Client"
                description = "JVM client for the Example payment API."
                url = "https://github.com/example/payment-client"
                // Add licenses, developers, and scm with real information.
            }
        }
    }
}
```

If the root project has a shared convention plugin, the metadata block can be standardized, while still allowing modules to override name, description, SCM, or license when they differ. Inspect the POM of each publication before uploading.

## 12. Common errors

| Symptom | Common cause | Solution |
| --- | --- | --- |
| POM missing `name`, `description`, or `url` | `pom { }` not configured | Add metadata to the right publication |
| POM has wrong GAV | `project.group`, `project.name`, `project.version`, or publication override is wrong | Check identity in `MavenPublication` and the generated POM file |
| Missing `sourcesJar` | `withSourcesJar()` not enabled or wrong Java component used | Enable the source variant and publish `components["java"]` |
| Missing `javadocJar` | `withJavadocJar()` not enabled or Javadoc task failed | Enable the Javadoc variant, fix `javadoc` errors, check output |
| JAR exists in build/libs but missing from publication | Publication did not use the right component or custom artifact was not attached | Use `from(components["java"])` or attach the artifact properly |
| Two `-sources.jar` files published | Both enabling `withSourcesJar()` and manually attaching a duplicate source JAR | Use only one method to generate/attach |
| Javadoc JAR is empty or missing classes | Javadoc task produced no content or source set misconfigured | Inspect `javadoc` output and source sets |
| Source JAR contains test code or sensitive files | Source set or include pattern too broad | Restrict the source archive to distributed sources |
| Maven consumer reads POM fine but Gradle variant is wrong | `.module` or component metadata not checked | Generate and review both POM and Gradle Module Metadata |
| `publishToMavenLocal` succeeds but artifact is not on Central | Confused local install with Portal publishing | Perform Central Portal upload/publish via a separately configured tool |
| Kotlin API lacks documentation in Javadoc JAR | Using default Javadoc for Kotlin sources | Generate documentation with an appropriate Kotlin tool then attach with classifier `javadoc` |

## 13. Scenario exercises with answers

**Scenario A.** A project has a primary JAR and POM, but Central validation reports missing `-sources.jar` and `-javadoc.jar`. How should Gradle be configured?

**Answer:** Apply `java` or `java-library`, enable `java { withSourcesJar(); withJavadocJar() }`, and create the publication from `components["java"]`. Then verify the `sourcesJar` and `javadocJar` tasks and the archive files with the proper classifiers.

**Scenario B.** A team declared `pom { name = ...; description = ... }` but source/Javadoc archives are still missing. Why?

**Answer:** POM metadata only describes the component. It does not create archives. You need to enable the two documentation variants on the Java component or create/attach custom artifacts.

**Scenario C.** A team called `withSourcesJar()` and `withJavadocJar()` but the publication still lacks them. What is the first thing to check?

**Answer:** Check whether the publication has `from(components["java"])`. Both methods register artifacts on the Java component; if the publication does not consume that component, the variants may not be published.

**Scenario D.** A reviewer sees `publishToMavenLocal` succeed and concludes the library is ready on Maven Central. Is this conclusion correct?

**Answer:** No. That task only installs the publication into Maven local. You must run a separate upload/publish workflow via the Central Portal, verifying the bundle, signatures, checksums, and deployment status.

**Scenario E.** A Kotlin/JVM project has Kotlin sources, but `javadocJar` does not document Kotlin APIs. What should be done?

**Answer:** Configure a documentation generation tool suited for Kotlin (such as Dokka), generate Javadoc-compatible output, and attach it to the publication with the `javadoc` classifier. Do not assume the default Javadoc task fully understands Kotlin declarations.

## 14. References

- [Gradle User Manual — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): creating `MavenPublication`, identity, and POM customization.
- [Gradle User Manual — The Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `withSourcesJar()`, `withJavadocJar()`, and archive tasks.
- [Gradle DSL — MavenPublication](https://docs.gradle.org/current/dsl/org.gradle.api.publish.maven.MavenPublication.html): component, artifact, and POM customization.
- [Gradle User Manual — Publishing Customization](https://docs.gradle.org/current/userguide/publishing_customization.html): adjusting variants and artifacts.
- [Gradle User Manual — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): variant metadata published alongside the POM.
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): mandatory POM metadata, source JAR, and Javadoc JAR.
- [Sonatype — Publishing with Gradle](https://central.sonatype.org/publish/publish-portal-gradle/): Gradle support status and Portal upload tool options.
- [Sonatype — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): reviewing artifacts before release.

A Gradle publication meets requirements when the POM accurately describes the component, the sources/Javadoc JARs contain contents matching the binary, and the files are attached to the right `MavenPublication`. Inspect the generated POM and archives before moving to signing, checksum creation, and Central Portal upload.
