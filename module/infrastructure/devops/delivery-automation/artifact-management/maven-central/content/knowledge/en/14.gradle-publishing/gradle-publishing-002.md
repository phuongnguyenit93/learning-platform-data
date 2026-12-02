# Declaring MavenPublication from the Appropriate Java Component

Gradle does not require publishers to manually assemble JARs and dependency lists into a POM. When applying the `maven-publish` plugin, you can create a `MavenPublication` and connect it to the software component provided by the Java plugin via `from(components["java"])`. Gradle retrieves the artifacts, variants, and dependencies from that component to generate the Maven publication.

Choosing the right component is an important step. For a standard Java library, the `java` component is usually the appropriate choice. If the library has a public API and internal dependencies, the `java-library` plugin helps model the `api`/`implementation` boundary so the POM accurately reflects the dependencies consumers need. If the project produces a BOM, the component to publish is `javaPlatform`, not `java`.

This lesson belongs to the **Publishing with Gradle** chapter in the workflow of distributing JVM libraries to Maven Central. The goal is to create a publication with a stable GAV, containing the right artifacts and dependencies, generating an inspectable POM, and verifying the results before bringing it into the Central publishing workflow.

After this lesson, you will be able to:

- Explain the relationship between `SoftwareComponent` and `MavenPublication`.
- Select `components["java"]` for a Java library and distinguish it from components for a BOM or web application.
- Configure a publication using Kotlin DSL and Groovy DSL.
- Set GAV, add POM metadata, and declare sources/Javadoc artifacts properly.
- Understand how `api` and `implementation` dependencies are mapped into a Maven POM.
- Generate the POM, inspect the publication, and test consuming the artifact before releasing.

## 1. What is MavenPublication?

`MavenPublication` is a model describing **a component to be published in the Maven format**. It resides in the `publishing.publications` container provided by the `maven-publish` plugin.

A publication typically defines four groups of information:

1. **Source component:** the software component Gradle will publish, for example `components["java"]`.
2. **Identity:** `groupId`, `artifactId`, and `version`.
3. **Additional artifacts:** files with classifiers or custom artifacts if consumers genuinely need them.
4. **POM metadata:** name, description, project URL, licenses, developers, SCM, and related POM contents.

Minimal example:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.codec"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
~~~

Here:

- `java-library` creates the Java component named `java` along with the library's variants.
- `maven-publish` creates the DSL and tasks to package the publication in Maven format.
- `create<MavenPublication>("mavenJava")` registers a publication named `mavenJava`.
- `from(components["java"])` brings the Java component into the publication; Gradle determines the artifacts and dependencies from that component.

**The publication name is not the artifactId.** `mavenJava` is the name of the configuration object in the build; it usually appears in task names. The default artifactId is taken from the project name, unless overridden in the publication.

## 2. Selecting the right Java plugin before creating a publication

Gradle has multiple plugins for JVM projects. The component created depends on the plugin applied.

| Plugin | Commonly used component | Suitable for |
| --- | --- | --- |
| `java` | `components["java"]` | Java projects producing a JAR; basic dependency model |
| `java-library` | `components["java"]` | Java libraries with a public API needing separation between API and implementation dependencies |
| `java-platform` | `components["javaPlatform"]` | BOM/platform managing dependency versions; does not contain source code or a library JAR |
| `war` | `components["web"]` | Web applications packaged as WAR |

For libraries whose API will be imported by other applications, `java-library` should generally be used. This plugin extends the `java` plugin and adds the `api` configuration to represent dependencies exposed through the public API.

Example:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

dependencies {
    api("com.fasterxml.jackson.core:jackson-databind:2.18.2")
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
~~~

In the example, consumers may need Jackson when compiling against the library's API, while Commons Lang is only used internally in the implementation. Choosing `api` or `implementation` is based on whether types from the dependency appear in the public API, not on whether the library calls that dependency in its source code.

If the project only produces an executable application and does not intend to provide an API for other modules to depend on, publishing the Java component as a library may not be the appropriate distribution channel. Determine the target consumer before creating a publication.

### When to choose java-platform?

A BOM is modeled using the `java-platform` plugin:

~~~kotlin
plugins {
    id("java-platform")
    id("maven-publish")
}

group = "com.acme.codec"
version = "1.4.0"

dependencies {
    constraints {
        api("com.acme.codec:codec-api:1.4.0")
        api("com.acme.codec:codec-core:1.4.0")
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenBom") {
            from(components["javaPlatform"])
            artifactId = "codec-bom"
        }
    }
}
~~~

`java-platform` creates the `javaPlatform` component and publishes a BOM as a POM with `dependencyManagement`. It is not a JAR containing bytecode. A project must not combine `java-platform` with `java` or `java-library`; place the BOM in a separate module.

## 3. Configuring MavenPublication with Kotlin DSL

For a Java library project, a more complete example:

~~~kotlin
// build.gradle.kts
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.codec"
version = "1.4.0"

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api("com.fasterxml.jackson.core:jackson-databind:2.18.2")
    implementation("org.apache.commons:commons-lang3:3.17.0")
    runtimeOnly("org.slf4j:slf4j-simple:2.0.16")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "codec-core"

            pom {
                name = "Acme Codec Core"
                description = "Data encoding and decoding library for the JVM."
                url = "https://github.com/acme/codec"

                licenses {
                    license {
                        name = "Apache License, Version 2.0"
                        url = "https://www.apache.org/licenses/LICENSE-2.0"
                    }
                }

                developers {
                    developer {
                        id = "acme-platform"
                        name = "Acme Platform Team"
                        email = "platform-maintainers@example.org"
                    }
                }

                scm {
                    connection = "scm:git:https://github.com/acme/codec.git"
                    developerConnection = "scm:git:ssh://git@github.com/acme/codec.git"
                    url = "https://github.com/acme/codec"
                }
            }
        }
    }
}
~~~

The `com.acme` values, versions, URLs, and contact information are examples only; replace them with real data approved for public release.

Configuration explanation:

- `group` and `version` set default values for the project.
- `artifactId = "codec-core"` sets the component name in Maven coordinates.
- `from(components["java"])` retrieves JARs and dependencies from the Java component.
- `withSourcesJar()` and `withJavadocJar()` add the corresponding artifact variants to the Java component.
- `pom { ... }` adds metadata displayed to consumers and Central.

There is no need to write another custom JAR task just to create a standard Java library publication. The component is already wired to the tasks and configurations managed by the Java plugin.

## 4. Equivalent configuration in Groovy DSL

If the project uses `build.gradle`:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.acme.codec'
version = '1.4.0'

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api 'com.fasterxml.jackson.core:jackson-databind:2.18.2'
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    runtimeOnly 'org.slf4j:slf4j-simple:2.0.16'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'codec-core'

            pom {
                name = 'Acme Codec Core'
                description = 'Data encoding and decoding library for the JVM.'
                url = 'https://github.com/acme/codec'

                licenses {
                    license {
                        name = 'Apache License, Version 2.0'
                        url = 'https://www.apache.org/licenses/LICENSE-2.0'
                    }
                }

                developers {
                    developer {
                        id = 'acme-platform'
                        name = 'Acme Platform Team'
                        email = 'platform-maintainers@example.org'
                    }
                }

                scm {
                    connection = 'scm:git:https://github.com/acme/codec.git'
                    developerConnection = 'scm:git:ssh://git@github.com/acme/codec.git'
                    url = 'https://github.com/acme/codec'
                }
            }
        }
    }
}
~~~

Both DSLs express the same publication model. Use the syntax matching the existing build file type; do not mix Kotlin syntax like `create<MavenPublication>()` into Groovy DSL or Groovy closure syntax into Kotlin DSL.

## 5. Understanding Maven coordinates generated from a publication

If not overridden, the identity attributes in the POM are taken from the project:

| Maven field | Default value |
| --- | --- |
| `groupId` | `project.group` |
| `artifactId` | `project.name` |
| `version` | `project.version` |

Each value can be reset directly inside the publication:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            groupId = "com.acme.platform"
            artifactId = "codec-core"
            version = "1.4.0"
        }
    }
}
~~~

In a multi-module project, `project.name` may be a directory/module name such as `core` or `library-impl`. If that name is not suitable as a public artifactId, set the artifactId explicitly in the publication.

Distinguish between:

- **Publication name:** `mavenJava`; used in configuration and tasks.
- **GAV:** `com.acme.platform:codec-core:1.4.0`; identifies the component declared by consumers.
- **Filename:** Gradle generates artifact filenames based on the publication identity and classifier, for example `codec-core-1.4.0.jar`.

Do not change GAV arbitrarily after release. If changing the groupId or artifactId of a library that already has consumers, a proper migration plan and relocation metadata are required, not just changing a single line in the build script.

## 6. Components determine which artifacts and dependencies are included

`from(components["java"])` means much more than adding a JAR file. The Java component describes what Gradle provides to consumers:

- The primary artifact of the main feature, typically a JAR.
- Registered variants and secondary artifacts, such as sources or Javadoc.
- Dependencies attached to each variant.
- Attributes and information required for Gradle to generate publication metadata.

Therefore, when creating a publication, start from the appropriate component. If you manually add a JAR file via `artifact(...)` while skipping the component, the POM may be missing required dependencies and metadata.

A `MavenPublication` only accepts **one SoftwareComponent** via `from(...)`. Custom artifacts can be added via `artifact(...)`, but you cannot call `from(components["java"])` and then call `from(components["javaPlatform"])` in the same publication to merge two components into one. If both a library and a BOM need to be published, create separate publications or modules matching each component.

## 7. How are API and implementation dependencies placed in the POM?

This is an important reason to use `java-library` for libraries.

| Gradle configuration | Meaning | Typical appearance in Maven POM |
| --- | --- | --- |
| `api` | Dependency whose types are used in the public API and must be on the consumer's compile classpath | `scope=compile` |
| `implementation` | Internal dependency of the library that is still needed at runtime | `scope=runtime` |
| `runtimeOnly` | Needed only at runtime | `scope=runtime` |
| `testImplementation` | Only serves compiling/testing the project itself | Not published as a runtime dependency of the library |

Example:

~~~kotlin
dependencies {
    api("com.fasterxml.jackson.core:jackson-databind:2.18.2")
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
~~~

The generated POM will contain the Jackson dependency in the compile scope and Commons Lang in the runtime scope. That allows consumers to compile against the API exposed by the library while receiving implementation dependencies when running the application.

Practical rules:

- If a public method returns or accepts a type from a dependency, or a public class extends/implements a type from a dependency, that dependency usually needs to be `api`.
- If a dependency only appears inside method bodies or internal classes, it should usually be `implementation`.
- Prefer `implementation` whenever possible to avoid bloating the consumer's compile classpath.
- Do not declare test frameworks, mocking libraries, or build tools in the library's public dependencies.

If using the `java` plugin instead of `java-library`, the project does not have the same API/implementation separation model. When a component needs to express a library with a public API, `java-library` helps describe that contract more clearly.

## 8. Adding Sources JAR and Javadoc JAR to the Java component

For JVM library release requirements, sources and Javadoc are typically important supporting artifacts. The Java plugin provides two configurations:

~~~kotlin
java {
    withSourcesJar()
    withJavadocJar()
}
~~~

When enabling these two methods, Gradle creates:

- `sourcesJar`: packages sources of the main source set, classifier `sources`.
- `javadocJar`: packages the output of the Javadoc task, classifier `javadoc`.

These artifacts are registered as variants on the `java` component. Because the publication uses `from(components["java"])`, the corresponding variants are included in the publication without needing to call `artifact(...)` again.

Filenames typically follow this form:

~~~text
codec-core-1.4.0.jar
codec-core-1.4.0-sources.jar
codec-core-1.4.0-javadoc.jar
~~~

Do not confuse generating source/Javadoc artifacts with signing and creating checksums for the bundle. `withSourcesJar()` and `withJavadocJar()` only handle the corresponding artifacts in the Gradle component. The Central publishing workflow still must generate signatures, checksums, and meet current metadata requirements.

If the project has Javadoc errors due to doclint or APIs depending on other modules, fix the Javadoc task and configure the appropriate toolchain. Do not drop the Javadoc JAR just to get a green build if the release process requires that artifact.

## 9. When should custom artifacts be added?

Additional files can be added to a publication using `artifact(...)`. This approach is appropriate when the artifact is a valid part of the same component and has a clear classifier.

Illustrative example creating a JAR containing schemas:

~~~kotlin
val schemaJar by tasks.registering(Jar::class) {
    archiveClassifier.set("schemas")
    from(layout.projectDirectory.dir("src/main/schema"))
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "codec-core"
            artifact(schemaJar)
        }
    }
}
~~~

The publication will have the primary artifact and a secondary artifact with classifier `schemas`. Consumers can request this classifier when genuinely needed.

Do not add every file in the `build` directory to the publication. Each secondary artifact increases the file count, bundle size, and support obligation. Only add sources, documentation, schemas, native libraries, or other files once consumers and compatibility rules are defined.

If a file needs its own GAV coordinates, consider a separate component/publication instead of attaching a classifier to another artifact. A classifier still belongs to the same groupId, artifactId, and version; it does not create an independent artifactId.

## 10. Customizing POM metadata

`from(components["java"])` generates the POM portion from the project/component, but project descriptive information must be fully provided. Use `pom { ... }` instead of editing the generated POM file after each build.

Commonly declared fields:

| POM field | Meaning |
| --- | --- |
| `name` | Library name displayed to users |
| `description` | Description of functionality and scope |
| `url` | Project page or documentation |
| `licenses` | Licenses applied to the artifact |
| `developers` | Maintaining team/individuals |
| `scm` | Connection to the source repository and revision |

Example:

~~~kotlin
pom {
    name = "Acme Codec Core"
    description = "Data encoding and decoding library for the JVM."
    url = "https://github.com/acme/codec"

    licenses {
        license {
            name = "Apache License, Version 2.0"
            url = "https://www.apache.org/licenses/LICENSE-2.0"
            distribution = "repo"
        }
    }

    developers {
        developer {
            id = "acme-platform"
            name = "Acme Platform Team"
            email = "platform-maintainers@example.org"
        }
    }

    scm {
        connection = "scm:git:https://github.com/acme/codec.git"
        developerConnection = "scm:git:ssh://git@github.com/acme/codec.git"
        url = "https://github.com/acme/codec"
    }
}
~~~

Use real data authorized for public disclosure. Do not put tokens, passwords, private keys, or URLs with credentials into the POM. Configuring `pom { ... }` here helps generate metadata; it does not replace verifying the final POM against Maven Central requirements.

## 11. Publications for BOMs differ from publications for JARs

A BOM is a platform component. Do not create a BOM by taking a library's JAR and changing the packaging in the POM. Use the `java-platform` plugin to model dependency constraints.

BOM module example:

~~~kotlin
// codec-bom/build.gradle.kts
plugins {
    id("java-platform")
    id("maven-publish")
}

group = "com.acme.codec"
version = "1.4.0"

dependencies {
    constraints {
        api("com.acme.codec:codec-api:1.4.0")
        api("com.acme.codec:codec-core:1.4.0")
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenBom") {
            from(components["javaPlatform"])
            artifactId = "codec-bom"
        }
    }
}
~~~

Gradle creates a POM with `dependencyManagement` containing the constraints declared in the platform. Maven consumers can import the BOM using `type=pom` and `scope=import`; Gradle consumers can use `platform(...)`.

A BOM does not have a source JAR or Javadoc JAR like a library containing source code. Therefore, choosing the right component from the start avoids manually editing the POM to turn a JAR into a BOM.

## 12. Multiple modules in a Gradle build

In a multi-project build, each module can create its own publication. For example:

~~~text
codec-suite/
├── settings.gradle.kts
├── codec-api/
│   └── build.gradle.kts
├── codec-core/
│   └── build.gradle.kts
└── codec-bom/
    └── build.gradle.kts
~~~

Modules `codec-api` and `codec-core` use `java-library` and `components["java"]`. Module `codec-bom` uses `java-platform` and `components["javaPlatform"]`.

Core module example:

~~~kotlin
// codec-core/build.gradle.kts
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.codec"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "codec-core"
        }
    }
}
~~~

Publication names can be the same across different projects because each project has its own publication container. Tasks are generated based on the project path and publication name. For example, from root you can run module tasks:

~~~bash
./gradlew :codec-core:generatePomFileForMavenJavaPublication
./gradlew :codec-api:generatePomFileForMavenJavaPublication
~~~

Do not configure a publication from another module's Java component by accidentally referencing the wrong project. Each module needs to apply the appropriate plugin and publish the component that the module itself produces.

## 13. Generating the POM and inspecting MavenPublication

Before uploading, inspect the **POM generated by Gradle**, not just the contents of the build script.

For a publication named `mavenJava`:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

The default POM is generated at:

~~~text
build/publications/mavenJava/pom-default.xml
~~~

Open that file and verify:

1. `groupId`, `artifactId`, `version` match the expected GAV.
2. `name`, `description`, `url`, `licenses`, `developers`, and `scm` have accurate values.
3. `api` dependencies appear in the compile scope and `implementation` dependencies in the runtime scope when using `java-library`.
4. Test/build-only dependencies do not appear as consumer runtime dependencies.
5. There are no private repositories or metadata not authorized for public release.
6. The POM does not reference an unreleased or unresolvable parent or BOM.

You can list publication tasks:

~~~bash
./gradlew tasks --all
~~~

Common tasks:

| Task | Effect |
| --- | --- |
| `generatePomFileForMavenJavaPublication` | Generates the POM of the `mavenJava` publication |
| `publishMavenJavaPublicationToMavenLocal` | Installs the publication into Maven Local |
| `publish` | Aggregate task publishing publications to declared repositories |
| `publishToMavenLocal` | Publishes publications to Maven Local |

Task names depend on the publication name and declared repositories. If the publication is renamed to `releaseLibrary`, the corresponding tasks also change accordingly.

## 14. Distinguishing publications from target repositories

Declaring `MavenPublication` describes **the product to be published**. The destination receiving artifacts is configured separately in `publishing.repositories` or through a dedicated plugin/integration.

Example local Maven repository to inspect structure:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "staging"
            url = uri(layout.buildDirectory.dir("staging-repository"))
        }
    }
}
~~~

The snippet above creates a task to publish to a staging repository inside the build directory. It **does not automatically publish to Maven Central**. The Central Publisher Portal has its own authentication, validation, and publishing workflow; an appropriate Central integration plugin or workflow is needed to upload the bundle.

Similarly, `publishToMavenLocal` only puts the publication into Maven Local on the machine running the build. It is useful for testing local consumers, but it is not proof that the artifact has been publicly released.

## 15. Common errors when declaring MavenPublication

| Symptom | Cause | Solution |
| --- | --- | --- |
| `SoftwareComponent with name 'java' not found` | The `java` or `java-library` plugin has not been applied to the current project | Apply the Java plugin before referencing the component |
| `SoftwareComponent with name 'javaPlatform' not found` | The project has not applied `java-platform` | Apply `java-platform` to the BOM module |
| POM has wrong GAV | `group`, `project.name`, `version`, or publication override is incorrect | Set group/version explicitly on the project and artifactId in the publication |
| POM is missing dependencies | The publication did not use the right component or dependencies were declared in the wrong configuration | Use `from(components["java"])` and review `api`/`implementation` |
| Implementation dependency leaks into compile scope | Project uses `java` or metadata does not separate API/implementation as expected | Use `java-library` and declare dependencies along the proper boundary |
| Missing sources/Javadoc JAR | `withSourcesJar()` or `withJavadocJar()` was not called | Add both configurations to the Java extension and verify the corresponding tasks |
| Publication contains unnecessary artifacts | `artifact(...)` was used for build files that are not deliverables | Only register classifiers with a clear consumer need |
| Publish task not visible | `maven-publish` not applied or no target repository configured | Check plugins and `publishing.repositories` |
| Template POM looks right but generated POM is wrong | Project values are inherited or overridden later by the publication | Open `pom-default.xml` of the exact publication to find the final values |
| Java component used to create a BOM | Wrong component type selected | Use `java-platform` and `components["javaPlatform"]` |

## 16. Practical exercise: publishing a Java library with MavenPublication

Create a test module `codec-core` with the structure:

~~~text
codec-core/
├── build.gradle.kts
└── src/
    ├── main/
    │   ├── java/
    │   └── resources/
    └── test/
        └── java/
~~~

Perform the following:

1. Apply `java-library` and `maven-publish`.
2. Set `group` to `com.acme.training` and `version` to `0.1.0`.
3. Add a public API and a dependency used only internally in the implementation.
4. Declare `publishing.publications` with the `mavenJava` publication.
5. Call `from(components["java"])` and set `artifactId` to `codec-core`.
6. Enable `withSourcesJar()` and `withJavadocJar()`.
7. Add POM metadata for name, description, URL, license, developers, and SCM.
8. Run `generatePomFileForMavenJavaPublication`.
9. Open `build/publications/mavenJava/pom-default.xml` and cross-check GAV, metadata, and dependency scopes.
10. Run `publishMavenJavaPublicationToMavenLocal`, then create a consumer project to test resolving the exact GAV from Maven Local.
11. Verify that the consumer can compile the API and receives the implementation dependency at runtime.
12. Record the published files and the remaining items to complete before bringing the publication into Central publishing.

Do not run Central upload tasks in this practical exercise. The objective is to verify the publication's component and POM before moving on to authentication, signing, and deployment workflows.

Self-check questions:

- How does `MavenPublication` differ from `SoftwareComponent`?
- Why is `from(components["java"])` better than just calling `artifact(tasks.jar)` for a standard Java library?
- Is the publication name `mavenJava` the artifactId?
- When a public API uses a type from a dependency, should that dependency be declared with `api` or `implementation`?
- Why must a BOM use `components["javaPlatform"]`?
- Does `publishToMavenLocal` prove that the artifact is on Maven Central?

## 17. Checklist before bringing a publication into Central publishing

- [ ] The module applies the right plugin: `java-library` for libraries or the appropriate plugin for other components.
- [ ] `maven-publish` has been applied.
- [ ] The publication is declared in `publishing.publications` with a clear name.
- [ ] `from(components["java"])` points to the Java component created by the current module.
- [ ] Multiple `from(...)` components are not called within the same `MavenPublication`.
- [ ] GAV has stable groupId, artifactId, and version, with a verified namespace.
- [ ] API/implementation dependencies are properly declared; the POM accurately reflects compile/runtime.
- [ ] Sources/Javadoc JARs are generated if required by the release process.
- [ ] POM metadata accurately reflects license, developers, SCM, and project page.
- [ ] The generated POM has been read and verified from the exact publication.
- [ ] Secondary artifacts are only added when there is a consumer need and an appropriate classifier.
- [ ] BOMs use `java-platform` and `components["javaPlatform"]`.
- [ ] The publication is tested via Maven Local or a staging repository with an independent consumer.
- [ ] The Central Publisher Portal target is configured via an appropriate publishing workflow; not confused with a staging/local repository.

## Official references

- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): `MavenPublication`, components, POM, tasks, and repositories.
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): API/implementation separation and dependency configurations.
- [Gradle — The Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): Java component, sources JAR, and Javadoc JAR.
- [Gradle — The Java Platform Plugin](https://docs.gradle.org/current/userguide/java_platform_plugin.html): `javaPlatform` component and BOM publishing.
- [Gradle — Customizing Publishing](https://docs.gradle.org/current/userguide/publishing_customization.html): adding variants and custom artifacts to components.
- [Gradle API — MavenPublication](https://docs.gradle.org/current/javadoc/org/gradle/api/publish/maven/MavenPublication.html): publication API, default coordinates, and the single-component limit per publication.
- [Gradle — Variants and Attributes](https://docs.gradle.org/current/userguide/variant_attributes.html): how Gradle represents variants when exchanging Maven metadata.
