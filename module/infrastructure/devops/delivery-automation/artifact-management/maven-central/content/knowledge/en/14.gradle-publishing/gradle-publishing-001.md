# Role of maven-publish in Creating Publications and Metadata

In a JVM project, Gradle can compile source code and produce a JAR, but a standalone JAR file is not enough for others to consume the library via Maven Central. Consumers need GAV coordinates, dependency metadata, project information, and secondary artifacts such as sources/Javadoc. The **Maven Publish** plugin (`maven-publish`) provides a model to turn build outputs into a **publication** in Maven format, generate a POM and Gradle Module Metadata, and send the publication to a configured Maven-compatible repository.

In the **Publishing with Gradle** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson focuses on the role of `maven-publish` in creating publications and metadata. Learners will distinguish between a component and a publication, configure `MavenPublication`, define GAV, add POM metadata, understand dependency scopes and artifact classifiers, inspect generated files before publishing, and distinguish publishing to a Maven repository from the release workflow to the Central Publisher Portal.

## 1. What part of the workflow does maven-publish solve?

A released library requires multiple coordinated outputs:

- **Primary artifact:** usually a JAR containing bytecode and resources.
- **Maven metadata:** a POM describing GAV, dependencies, license, SCM, and project information.
- **Gradle Module Metadata:** a `.module` file holding Gradle's variants and semantically rich attributes.
- **Secondary artifacts:** for example, `-sources.jar`, `-javadoc.jar`, or variants published by the project.
- **Distribution information:** the target repository and authentication credentials required to transfer the publication to storage.

`maven-publish` is a Gradle core plugin used to model and publish those outputs in the Maven repository format. The plugin provides the `publishing` extension, where publications and target repositories are declared. It also creates corresponding tasks to generate metadata, publish each publication, and run aggregate operations.

The main flow can be visualized as:

~~~mermaid
flowchart TD
    A["Build plugin: java-library"] --> B["Software component: java"]
    B --> C["MavenPublication"]
    C --> D["Artifact set: JAR, sources, Javadoc"]
    C --> E["Maven POM"]
    C --> F["Gradle Module Metadata"]
    D --> G["Publication output"]
    E --> G
    F --> G
    G --> H["Maven-compatible repository"]
~~~

Point to remember: `maven-publish` defines **what is published and the metadata describing it**. The repository configuration determines **where it is published**. Signing mechanisms, namespace verification, Central Portal tokens, and Maven Central validation workflows are separate related tasks.

## 2. Distinguishing component, publication, and repository

These three concepts play different roles in Gradle:

| Concept | Role | Example |
| --- | --- | --- |
| Software component | Describes the product provided by a build plugin, including artifacts and dependency/variant information | `components["java"]` |
| Publication | How a component or specific artifacts are packaged for publishing in a given format | `MavenPublication("mavenJava")` |
| Publishing repository | The destination receiving the publication | Internal Maven repository, file-based test repository, Maven Local |

The `java` or `java-library` plugin creates the `java` component. The `java-platform` plugin creates the `javaPlatform` component for publishing a platform/BOM. `maven-publish` does not automatically guess which module is the product to release; the build script must select a component and register a publication.

The publication name is an internal name within the build, used to generate tasks and distinguish publications. For example, a publication named `mavenJava` does not mean its artifactId must be `mavenJava`. The final coordinates are determined by the publication's `groupId`, `artifactId`, and `version`.

A project can create multiple publications. For example, a module can declare a Maven publication for a Java library, another publication for a BOM, or a publication for a separate packaging variant. Each publication must have valid coordinates and a valid set of artifacts, without accidentally creating two publications with duplicate identifiers in the same repository.

## 3. Enabling the plugin and declaring GAV

Kotlin DSL example in `build.gradle.kts`:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.libs"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}
~~~

`java-library` creates the Java library component and configurations for API/implementation. `maven-publish` adds the publication model. `withSourcesJar()` and `withJavadocJar()` instruct Gradle to generate source and Javadoc artifacts; if not enabled or if the corresponding artifacts are not configured manually, `maven-publish` does not automatically create these two JARs merely because a publication exists.

By default, Gradle maps project properties to coordinates in the POM:

| Maven field | Default value in Gradle |
| --- | --- |
| `groupId` | `project.group` |
| `artifactId` | `project.name` |
| `version` | `project.version` |

For example, if `rootProject.name` or a subproject name changes, `project.name` may also change and cause the artifactId to differ from expectations. For publicly released libraries, it is best to declare the artifactId explicitly in the publication to avoid unintended dependence on the directory name or project name.

Each GAV field can be overridden directly on `MavenPublication`. Before publishing, verify that the GAV matches the verified namespace, the module name in the documentation, and the project's version plan.

## 4. Creating a MavenPublication from a software component

A more complete example:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.libs"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "vector-core"
        }
    }
}
~~~

`create<MavenPublication>("mavenJava")` registers a publication with the internal name `mavenJava`. `from(components["java"])` uses the Java component as the source. From the component, Gradle determines the primary artifact, the published variants, and the corresponding dependencies to generate metadata. In this example, the publication typically includes the primary JAR along with the sources/Javadoc enabled in the `java` block.

`from(component)` is the recommended starting point for a standard Java library because Gradle can maintain the link between artifacts and the dependency model. If you only create a publication by attaching a standalone JAR file, the build must take responsibility for describing the coordinates and related metadata manually; it is easy to miss dependency information.

### 4.1. Customizing publication coordinates

Properties can be set directly:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            groupId = "com.acme.libs"
            artifactId = "vector-core"
            version = "1.0.0"
        }
    }
}
~~~

If `group` and `version` are already declared on the project, there is no need to repeat them unless the publication intentionally uses different coordinates. Overrides should be documented because the coordinates in the POM will follow the publication. Do not let the project's and publication's group/version differ without a clear reason.

## 5. Publications generate POM and Gradle Module Metadata

When publishing to a Maven repository, Gradle can generate two forms of metadata:

| File | Primary consumer tool | Contents |
| --- | --- | --- |
| `vector-core-1.0.0.pom` | Maven and tools that understand Maven POM | GAV, dependencies, scope, and Maven metadata |
| `vector-core-1.0.0.module` | Gradle | Variants, attributes, capabilities, dependency constraints, and per-variant dependencies |

The POM provides compatibility with the Maven ecosystem. Gradle Module Metadata (GMM) represents Gradle's dependency model better, especially when a component has multiple variants or uses concepts that do not map completely to a POM.

When using `maven-publish`, Gradle automatically publishes Gradle Module Metadata alongside the POM. The POM includes a marker so Gradle recognizes that `.module` metadata exists and can use it. Maven does not need to read GMM; Maven continues to use the POM according to its standard.

**Do not treat the POM and `.module` as two completely identical copies.** The POM is a broadly compatible format with expressive limitations; GMM can preserve additional information about variants and dependency constraints. When inspecting a publication, review both files if the project needs to support both Gradle and Maven.

## 6. POM metadata: project description and provenance

A POM is not just a place to record GAV. For public libraries, metadata helps users identify the project, license, maintainers, and source repository. `MavenPublication.pom { ... }` provides a typed DSL to configure these fields.

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "vector-core"

            pom {
                name.set("Vector Core")
                description.set("Core vector operations for JVM applications.")
                url.set("https://example.org/vector-core")

                licenses {
                    license {
                        name.set("Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                        distribution.set("repo")
                    }
                }

                developers {
                    developer {
                        id.set("release-maintainer")
                        name.set("Example Release Maintainer")
                        organization.set("Example Engineering")
                        organizationUrl.set("https://example.org")
                        roles.set(listOf("maintainer", "release-manager"))
                    }
                }

                scm {
                    connection.set("scm:git:https://github.com/acme-example/vector-core.git")
                    developerConnection.set("scm:git:ssh://git@github.com/acme-example/vector-core.git")
                    url.set("https://github.com/acme-example/vector-core")
                    tag.set("vector-core-1.0.0")
                }
            }
        }
    }
}
~~~

The domains and identities in the example are placeholders and must be replaced with real information approved by the organization. Do not publish personal email addresses, credentials, or private information in the POM. `scm.tag` should point to the specific release tag corresponding to the source that produced the artifact.

Some POM metadata fields commonly reviewed:

- `name`, `description`, `url`: identify and describe the project.
- `licenses`: the license applied to the source and artifacts.
- `developers`: the people or teams responsible for development.
- `scm`: repository URL, connection methods, and release tag.
- `issueManagement`, `ciManagement`: issue tracking and CI system information if the project wishes to publish it.

`pom { }` should be the first choice. `pom.withXml { ... }` allows direct XML manipulation but is a lower-level approach; use it only when the DSL does not yet support the required case. Manual XML editing can create duplicate elements, incorrect ordering, or invalid namespaces if the generated POM is not checked.

## 7. Dependency metadata: api, implementation, and Maven scopes

With the `java-library` plugin, how dependencies are declared affects the metadata that the publication exposes.

~~~kotlin
dependencies {
    api("org.slf4j:slf4j-api:2.0.13")
    implementation("com.google.guava:guava:33.2.1-jre")
    runtimeOnly("org.example:runtime-adapter:1.0.0")
}
~~~

The coordinates in the example illustrate how to declare dependencies; choose actual versions according to the project's dependency policy.

| Gradle configuration | Meaning during development | Common mapping in POM |
| --- | --- | --- |
| `api` | Dependency appears in the public API, needed by consumers to compile when using that API | `compile` |
| `implementation` | Dependency needed for implementation and runtime, not exposed as public compile API | `runtime` |
| `runtimeOnly` | Needed only at runtime | `runtime` |
| `compileOnly` | Needed only when compiling the project, not a runtime dependency of consumers | Not published as a regular runtime dependency |
| `compileOnlyApi` | Needed on the consumer's compile classpath but not needed at runtime | No exact equivalent Maven scope; inspect the generated POM and GMM |

Maven POM does not have Gradle's `api`/`implementation` model. For publications from `java-library`, Gradle maps `api` dependencies to the `compile` scope and `implementation` dependencies to the `runtime` scope. Gradle Module Metadata preserves the more detailed variant model.

`compileOnlyApi` is a case that requires attention: the dependency must be present when consumers compile against the public API, but is not needed at runtime. Maven has no exact transitive scope equivalent for this semantics. Therefore, if using this configuration, read Gradle's metadata compatibility warnings and inspect both the POM and GMM rather than assuming both formats represent it identically.

Use `api` when types from the dependency appear in public API signatures, public superclasses/interfaces, or contracts that consumers must see at compile time. Use `implementation` when the dependency is only for internal use. If all dependencies are placed in `api`, consumers may receive a bloated compile classpath and depend on implementation details. If a dependency needed for the public API is declared as `implementation`, Maven consumers may fail to compile when calling APIs that expose types from that dependency.

### 7.1. Versions recorded in metadata

By default, Gradle publishes the version declared in the dependency declaration. If the build uses dynamic versions, resolution rules, dependency locking, or conflict resolution, the resolved version may differ from the declared version. `versionMapping` allows the publication to use the resolved version for certain usages/variants.

Therefore, make a deliberate decision on whether metadata should reflect declared versions or the actual tested resolved versions. For library releases, avoid dynamic dependency versions that could cause consumers to receive different results depending on the time of resolution.

## 8. Secondary artifacts and classifiers in a publication

A publication can include a primary artifact and secondary artifacts. When using the Java plugin, `withSourcesJar()` and `withJavadocJar()` create standard secondary artifacts:

| Example filename | Classifier | Purpose |
| --- | --- | --- |
| `vector-core-1.0.0.jar` | None | Primary binary |
| `vector-core-1.0.0-sources.jar` | `sources` | Source code |
| `vector-core-1.0.0-javadoc.jar` | `javadoc` | API documentation |

For custom artifacts, `artifact(...)` can be used:

~~~kotlin
val testFixturesJar = tasks.register<Jar>("testFixturesJar") {
    archiveClassifier.set("test-fixtures")
    from(sourceSets["testFixtures"].output)
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifact(testFixturesJar)
        }
    }
}
~~~

The example above requires the `testFixtures` source set created by the corresponding configuration/plugin; `sourceSets["testFixtures"]` cannot be used if the project has not defined that source set. Each custom artifact needs a unique classifier/extension within the publication.

There is an important difference: an artifact attached directly via `artifact(...)` may be published **outside the variant context**. Maven POM does not fully describe variant information for this secondary artifact; consumers typically have to request it by classifier. If the artifact is a variant that Gradle consumers need to select automatically, consider adding the variant to the software component using the appropriate API rather than just attaching a standalone file.

## 9. Creating multiple publications and selecting the right component

A build can have multiple components. For example:

- `java` from `java` or `java-library`: JAR library.
- `javaPlatform` from `java-platform`: platform/BOM managing dependency versions.
- Custom component: product defined by a plugin or custom build logic.

BOM publication example:

~~~kotlin
plugins {
    id("java-platform")
    id("maven-publish")
}

group = "com.acme.libs"
version = "1.0.0"

javaPlatform {
    allowDependencies()
}

dependencies {
    constraints {
        api("org.slf4j:slf4j-api:2.0.13")
        api("com.google.guava:guava:33.2.1-jre")
    }
}

publishing {
    publications {
        create<MavenPublication>("platformBom") {
            from(components["javaPlatform"])
            artifactId = "platform-bom"
        }
    }
}
~~~

This publication publishes platform metadata in POM packaging suitable for a BOM; it is not a library JAR containing classes. Maven consumers can import the BOM in `dependencyManagement`, while Gradle can use `platform(...)`.

Do not use `from(components["java"])` for a BOM just because you want to produce a POM. Selecting the right component ensures Gradle generates metadata that accurately reflects the product's role.

## 10. Target repositories and generated tasks

A repository used to **download dependencies into the build** and a repository used to **receive publications** are two separate configurations. In `maven-publish`, target repositories are declared inside `publishing.repositories`.

Example creating a file-based Maven repository for local testing:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "localTest"
            url = uri(layout.buildDirectory.dir("test-repo"))
        }
    }
}
~~~

With a publication named `mavenJava` and a repository named `localTest`, Gradle generates the corresponding tasks:

| Task | Role |
| --- | --- |
| `generatePomFileForMavenJavaPublication` | Generates the POM for the publication |
| `generateMetadataFileForMavenJavaPublication` | Generates Gradle Module Metadata |
| `publishMavenJavaPublicationToLocalTestRepository` | Publishes the publication to the `localTest` repository |
| `publishMavenJavaPublicationToMavenLocal` | Installs the publication into Maven Local |
| `publishToMavenLocal` | Aggregate task for publishing publications to Maven Local |
| `publish` | Aggregate task publishing to repositories declared in `publishing.repositories` |

Specific tasks are generated from the publication and repository names. Use `./gradlew tasks --all` to inspect the tasks of the actual build; do not guess task names if publications/repositories are named differently.

## 11. Inspecting a publication before release

There is no need to send artifacts to a public repository to inspect the POM. You can generate and review the metadata first:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
./gradlew generateMetadataFileForMavenJavaPublication
~~~

The default POM is usually located at:

~~~text
build/publications/mavenJava/pom-default.xml
~~~

Check:

- Does the GAV match the namespace, artifactId, and release version?
- Are `name`, `description`, `url`, license, developers, and SCM accurate?
- Do dependencies have the right scopes and versions?
- Are sources/Javadoc attached if the publication requires them?
- Does `.module` contain the appropriate variants/attributes?
- Do custom artifacts have the right classifier/extension?
- Is any unwanted metadata or file being included in the publication?

Next, publish to Maven Local for testing:

~~~bash
./gradlew publishToMavenLocal
~~~

Maven Local is typically located in `~/.m2/repository`. You can create a separate Maven/Gradle consumer, declare a dependency with the exact GAV, and test resolution, compilation, and runtime. This helps catch missing POM dependencies or incorrect artifacts/classifiers before public release.

Alternatively, publish to the declared `build/test-repo` file repository, then point a consumer to that repository. This is useful when you need to inspect the layout contents without polluting the default Maven Local.

## 12. maven-publish and the Maven Central Publisher Portal

Two things must be distinguished:

1. `maven-publish` creates publications and publishes them to a Maven-compatible repository using Gradle's protocol/repository configuration.
2. Maven Central currently uses the Central Publisher Portal to receive deployment bundles, perform validation, and publish releases.

According to current Sonatype documentation, **there is no official Sonatype Gradle plugin for the Central Publisher Portal**. Sonatype lists several community plugins such as JReleaser and other options, while explicitly stating that those plugins are not officially supported by Sonatype. See [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/).

Therefore, do not treat a standard `publishing.repositories { maven { url = ... } }` block as the complete configuration for releasing to the Central Portal. A project can use `maven-publish` to create components, POMs, and artifacts, and then use an appropriate Portal integration (a community plugin, JReleaser, or the Publisher API) to build/upload the bundle and monitor validation according to that tool's documentation.

Since June 30, 2025, Maven Central no longer supports the legacy deployment protocol used by the Maven Deploy Plugin. Consequently, a Gradle configuration that only points to legacy OSSRH endpoints is not the current Central publishing method. Verify the Portal workflow, namespace, token, signatures, and validation before releasing.

`maven-publish` also does not automatically guarantee all Central prerequisites. The project still needs to configure sources/Javadoc, required POM metadata, PGP signatures, and checksums as required; a Portal integration may assist with bundle/checksum creation but does not replace inspecting the outputs. See [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/).

## 13. Common misconceptions

| Misconception | Reality | How to handle |
| --- | --- | --- |
| Publication name is the artifactId | Publication name is an internal name; artifactId is a Maven coordinate | Set `artifactId` explicitly in `MavenPublication` |
| `from(components["java"])` alone is enough for Central | The component creates artifacts/metadata but does not automatically satisfy all Central requirements | Verify POM, sources/Javadoc, signatures, and bundle |
| POM and `.module` are identical | POM has limitations; GMM preserves Gradle variants/attributes | Inspect both if supporting both Maven and Gradle |
| Adding `artifact(file)` automatically creates a variant | Directly attached artifacts may exist outside the variant context | Use component variants when consumers need variant selection |
| `repositories { }` and `publishing.repositories { }` are the same | One block is for dependency resolution, the other is the publishing destination | Place repositories in the correct scope |
| `publishToMavenLocal` releases to Central | The task only installs the publication into Maven Local | Use a separate Portal publishing workflow |
| `maven-publish` automatically signs artifacts | The publishing plugin does not replace Signing/PGP configuration | Integrate the Signing Plugin or an appropriate signing tool |
| Successful publish to an internal repository means Central accepts it | Internal repositories do not necessarily enforce Central's validation rules | Validate the bundle with the Portal before release |

## 14. Practical exercise and self-check questions

**Exercise.** A team has a Java library named `vector-core`, namespace `com.acme.libs`, version `1.0.0`. The team wants to publish binary, sources, Javadoc, and a POM with license, developers, and SCM. Perform the following:

1. Apply `java-library` and `maven-publish`.
2. Set `group`, `version`, and `artifactId` to the intended GAV.
3. Enable `withSourcesJar()` and `withJavadocJar()`.
4. Create a `MavenPublication` from `components["java"]`.
5. Declare POM metadata including `name`, `description`, `url`, `licenses`, `developers`, and `scm`.
6. Configure a `localTest` file repository for test publishing.
7. Run the POM/Module Metadata generation tasks, read the contents, and confirm dependencies.
8. Run `publishToMavenLocal` or publish to the file repository, then verify with an independent consumer.
9. Write notes specifying which parts are produced by `maven-publish` and which parts require separate Signing/Portal integration.

**Question 1.** What role does `from(components["java"])` play in a `MavenPublication`?

**Answer:** It selects the Java software component as the source of the publication. Gradle uses the component to determine the artifacts and dependency/variant metadata to publish.

**Question 2.** If the project is named `core` but the artifactId needs to be `vector-core`, where should it be configured?

**Answer:** Set `artifactId = "vector-core"` inside `MavenPublication`. By default, artifactId is taken from `project.name`, so it must be overridden when the module name differs from the release coordinates.

**Question 3.** Why should both the POM and Gradle Module Metadata be inspected?

**Answer:** The POM serves Maven and Maven-compatible tools; GMM stores additional Gradle variant/attribute information and the Gradle dependency model. The two formats do not represent the same level of information.

**Question 4.** How is `implementation` mapped to the POM when publishing a Java library?

**Answer:** Typically to the `runtime` dependency scope; `api` is mapped to `compile`. This ensures consumers receive dependencies accurately on their compile/runtime classpaths.

**Question 5.** Does `publishToMavenLocal` push artifacts to Maven Central?

**Answer:** No. It installs the publication into Maven Local on the machine running the build. The Central Publisher Portal requires a separate upload/validation workflow.

**Question 6.** Why is `maven-publish` not sufficient on its own to release to the Central Portal?

**Answer:** The plugin creates publications and supports Maven-compatible repositories, but it does not provide the full Portal workflow, namespace verification, tokens, signatures, and validation. Sonatype currently has no official Portal Gradle plugin; an integration supported by project policy or a community/API solution is needed.

---

## Official references

- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Gradle — Customizing Publishing](https://docs.gradle.org/current/userguide/publishing_customization.html)
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html)
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle — MavenPublication API](https://docs.gradle.org/current/dsl/org.gradle.api.publish.maven.MavenPublication.html)
- [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/)
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/)

DSL APIs and Portal workflows may change across Gradle/Sonatype versions. Use the project's Gradle Wrapper, read the documentation matching the running version, and inspect publication outputs before every release.

**Guiding principle:** Use `maven-publish` to clearly describe components, publications, GAV, artifacts, and metadata. Generate the POM/GMM, verify the dependency model, and test with an independent consumer before handing the publication over to signing and Central Publisher Portal integration.
