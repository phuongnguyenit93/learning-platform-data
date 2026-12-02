# Distinguishing POM from Gradle Module Metadata

When a JVM library is released to Maven Central, the JAR files contain only the compiled artifacts. Build tools also need **metadata** to know the library's coordinates, which dependencies must be downloaded next, and how to select the appropriate components. Two common formats are **Maven POM** (`.pom`) and **Gradle Module Metadata** (`.module`). They can describe the same release yet represent information at different levels of detail.

In the **Dependencies and Metadata** chapter of module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL`, understanding this difference helps learners use Maven/Gradle properly, design JVM library releases with clear provenance, and verify distribution results on Maven Central using CI/CD.

## 1. Two Metadata Files for the Same Coordinate

Consider a hypothetical GAV coordinate:

```text
dev.acme:retry-client:1.6.0
```

Following the Maven Repository Layout, the files can appear in the same version directory:

```text
dev/acme/retry-client/1.6.0/
├── retry-client-1.6.0.pom
├── retry-client-1.6.0.module
├── retry-client-1.6.0.jar
├── retry-client-1.6.0-sources.jar
├── retry-client-1.6.0-javadoc.jar
└── ... (signatures, checksums if any)
```

This is a structural example and does not claim the GAV above exists on Maven Central.

- **POM** is an XML file describing the Maven project model. Maven relies on the POM to identify artifacts and resolve dependencies; Gradle also reads the POM when using a Maven-style repository.
- **Gradle Module Metadata (GMM)** is a JSON file in Gradle's own format. It can describe **multiple variants** of a component, attributes of each variant, corresponding dependencies, dependency constraints, and additional information that a traditional POM cannot fully express.
- **JAR** is the binary file being used; the JAR itself does not replace metadata about dependencies, licenses, or variants.

The `.pom` and `.module` filenames both carry `artifactId-version` because they belong to the **same GAV**. Having a `.module` file does not create a new version and does not automatically make `.pom` unnecessary. A library published with Maven may have only a POM; a library published with Gradle can provide both.

## 2. What Does a Maven POM Represent?

A POM is XML conforming to the Maven Project Object Model. It contains fields such as `groupId`, `artifactId`, `version`, `packaging`, project metadata, developer info, licenses, SCM, dependencies, and dependency management.

An **abbreviated educational** POM example of `dev.acme:retry-client:1.6.0`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>dev.acme</groupId>
  <artifactId>retry-client</artifactId>
  <version>1.6.0</version>
  <packaging>jar</packaging>

  <dependencies>
    <dependency>
      <groupId>dev.acme</groupId>
      <artifactId>retry-api</artifactId>
      <version>1.2.0</version>
      <scope>compile</scope>
    </dependency>
    <dependency>
      <groupId>dev.acme</groupId>
      <artifactId>retry-transport</artifactId>
      <version>2.1.0</version>
      <scope>runtime</scope>
    </dependency>
  </dependencies>
</project>
```

This example intentionally omits other POM fields required for actual publishing to Maven Central, such as project name/description, URL, licenses, developers, and SCM.

In the `dependencies` field, Maven uses **scope** to control the presence of dependencies on classpaths. Some common scopes:

| Scope in POM | Main Meaning |
| --- | --- |
| `compile` | Present during compile, test, and runtime; usually propagated along the dependency graph. |
| `runtime` | Needed at runtime and test; not a dependency used to directly compile consumer code. |
| `provided` | Needed to compile/test, yet expected to be supplied by the runtime environment; not propagated as a normal runtime dependency of the consumer. |
| `test` | Only used during testing of the declaring project; not propagated to consumers. |
| `optional=true` | The dependency is declared optional; consumers usually must add it explicitly if the corresponding feature requires it. |

A POM can also use `dependencyManagement` to manage versions, `<exclusions>` to exclude transitive dependencies, and `<parent>` to inherit configuration. A BOM is typically an artifact with `packaging=pom`, imported in `dependencyManagement` using `type=pom` and `scope=import`.

**Core limitation:** A POM presents dependencies primarily through scopes and a few additional fields. It does not share the same attribute-based variant selection model as Gradle. Therefore, if a library publishes multiple variants compatible with different environments, the POM usually offers only a simpler view of the release.

## 3. Gradle Module Metadata Describes Variants

Gradle Module Metadata is JSON generated by Gradle when publishing an appropriately configured component. The most important concept in GMM is the **variant**: a specific usage of the same component, accompanied by its corresponding attributes and dependencies.

For example, a Java library can publish:

- `apiElements`: variant for the consumer's compile classpath.
- `runtimeElements`: variant for the consumer's runtime classpath.
- Additional variants for sources, documentation, platforms, JDK sets, features, or other targets when actually configured by the producer.

Below is an **illustrative JSON excerpt**, with auto-generated fields and file verification details omitted; do not use this snippet verbatim for manual upload:

```json
{
  "formatVersion": "1.1",
  "component": {
    "group": "dev.acme",
    "module": "retry-client",
    "version": "1.6.0"
  },
  "variants": [
    {
      "name": "apiElements",
      "attributes": {
        "org.gradle.category": "library",
        "org.gradle.usage": "java-api",
        "org.gradle.libraryelements": "jar",
        "org.gradle.jvm.version": 11
      },
      "dependencies": [
        {
          "group": "dev.acme",
          "module": "retry-api",
          "version": { "requires": "1.2.0" }
        }
      ],
      "files": [
        {
          "name": "retry-client-1.6.0.jar",
          "url": "retry-client-1.6.0.jar"
        }
      ]
    },
    {
      "name": "runtimeElements",
      "attributes": {
        "org.gradle.category": "library",
        "org.gradle.usage": "java-runtime",
        "org.gradle.libraryelements": "jar",
        "org.gradle.jvm.version": 11
      },
      "dependencies": [
        {
          "group": "dev.acme",
          "module": "retry-api",
          "version": { "requires": "1.2.0" }
        },
        {
          "group": "dev.acme",
          "module": "retry-transport",
          "version": { "requires": "2.1.0" }
        }
      ],
      "files": [
        {
          "name": "retry-client-1.6.0.jar",
          "url": "retry-client-1.6.0.jar"
        }
      ]
    }
  ]
}
```

Both variants above reference **the same JAR**, yet provide **two different dependency sets** depending on the requested classpath. Another release may also attach different JARs to different variants; learners should not assume every variant necessarily has its own separate JAR.

| GMM Attribute / Field | Role |
| --- | --- |
| `component.group/module/version` | Identifies the component; `module` corresponds to the artifact name in the GAV. |
| `variants[].name` | Variant name published by the producer, such as `apiElements`. |
| `org.gradle.usage` | Describes usage, typically `java-api` or `java-runtime`. |
| `org.gradle.jvm.version` | Minimum JVM level the variant is declared compatible with; distinguish from the JDK running the build tool. |
| `org.gradle.category` | Component type, such as `library` or `platform`. |
| `dependencies` | Set of dependencies published specifically for the variant. |
| `dependencyConstraints` | Version constraints on dependencies, if published by the producer. |
| `files` | Actual files attached to the variant, including name/path and potentially size and checksums. |
| `capabilities` | Capabilities provided by the variant; helps Gradle detect and resolve conflicts between components/variants offering the same capability. |

GMM can also express richer version requirements such as `requires`, `prefers`, and `strictly` (depending on the case), along with variant selection attributes for complex ecosystems like Android or Kotlin Multiplatform. These details explain why looking only at the POM may not fully reveal how Gradle resolves a library.

## 4. Key Difference: Maven Scopes and Gradle Variants

Suppose a developer uses the `java-library` plugin in Gradle:

```kotlin
plugins {
    `java-library`
}

dependencies {
    api("dev.acme:retry-api:1.2.0")
    implementation("dev.acme:retry-transport:2.1.0")
    runtimeOnly("dev.acme:metrics-agent:3.0.0")
}
```

The three dependency configurations serve different purposes:

- `api` is the public part of the library needed for compiling consumer code, and is also needed at runtime.
- `implementation` serves the library's implementation; consumers must not have this dependency put on their compile classpath just because the library depends on it, yet the dependency is typically needed at runtime.
- `runtimeOnly` is needed only at runtime, such as an implementation/plugin loaded dynamically at runtime.

When publishing a Java component, Gradle can express these dependency groups as different variants in `.module`. For the POM, Gradle needs to **map** the model above into scopes that Maven understands; typically `api` dependencies become `compile`, while `implementation` and `runtimeOnly` become `runtime`. The exact mapping also depends on the plugin/component and publishing configuration; inspect the generated POM file to confirm.

This does not mean Maven always lacks needed dependencies: for a simple Java library, scopes in the POM can be sufficient for compiling and running properly. Differences become clearer when the producer needs multiple options not fully expressible via scopes, such as multiple JVM variants, platform constraints, component substitution capabilities, or specific compatibility attributes.

### Context-Based Variant Selection Example

A Gradle project can request:

```text
compileClasspath  -> usage=java-api
runtimeClasspath  -> usage=java-runtime
```

Gradle matches the requested attributes against the attributes published by metadata to choose a compatible variant. Do not interpret this as matching solely by the names `apiElements`/`runtimeElements`; **attributes and resolution rules** determine the selected variant.

If a producer publishes a variant compatible only with JVM 17 and above while a consumer needs to run on JVM 11, Gradle can reject the incompatible variant with an attribute error message. Maven does not apply GMM's variant selection mechanism, so Maven users must pay attention to JDK requirements in documentation and artifacts published via the POM.

## 5. Comparison Table of POM and Gradle Module Metadata

| Criterion | Maven POM (`.pom`) | Gradle Module Metadata (`.module`) |
| --- | --- | --- |
| Format | XML following the Maven Project Object Model. | JSON following Gradle's format. |
| Primary consuming tools | Maven; readable by Gradle and many other JVM ecosystem tools. | Primarily Gradle and tools understanding this format. |
| Dependency model | Dependencies with scope, optional, exclusions, dependencyManagement, etc. | Dependencies/constraints attached per variant along with selection attributes. |
| Component variants | Does not have the same attribute-based variant model as Gradle. | Can have multiple variants for compile, runtime, platform, or other environments. |
| JVM compatibility | Usually via config/plugins, documentation, other attributes; no JVM variant selection rule like GMM. | Can publish `org.gradle.jvm.version` on each variant. |
| Project publishing metadata | Name, description, URL, license, developers, SCM, etc. | Focuses on describing component, variants, and how to resolve. |
| Role in Maven Central publishing | Essential file for Maven consumption and meeting release POM requirements. | Supplements rich metadata for Gradle; does not replace the POM. |
| When file is absent | Maven generally cannot consume standard dependencies from a Maven repository normally. | Gradle can usually use the POM to resolve with a simpler level of information. |

**Do not pick one by discarding the other** when wanting to support both Maven and Gradle. The POM provides broad interoperability and project descriptive metadata. GMM helps Gradle preserve a variant model that the POM cannot fully express.

Another point to distinguish: **Gradle Module Metadata is not a Gradle build file**. `build.gradle` or `build.gradle.kts` is the build configuration in the source project; the `.module` file is generated metadata for consumers to download from the repository.

## 6. How Will Maven and Gradle Read Metadata?

For the hypothetical release `dev.acme:retry-client:1.6.0`, the expected URLs are:

```text
https://repo.maven.apache.org/maven2/dev/acme/retry-client/1.6.0/retry-client-1.6.0.pom
https://repo.maven.apache.org/maven2/dev/acme/retry-client/1.6.0/retry-client-1.6.0.module
```

These are **illustrative URL formulas only**, not claims that the hypothetical artifact exists.

Maven reads the POM and resolves dependencies according to the Maven model. Maven does not use `.module` to decide variants. Gradle can understand both POM and GMM when working with a Maven repository. When Gradle metadata is validly published and the metadata source configuration permits it, Gradle can use GMM to select variants; when no suitable GMM is present, Gradle can derive the component model from the POM.

When Gradle publishes both, the generated POM may contain a special marker telling Gradle that detailed metadata resides in the `.module` file:

```xml
<!-- do_not_remove: published-with-gradle-metadata -->
```

This marker is generated by Gradle in an appropriate publishing context; do not manually insert it into a POM when not actually publishing the corresponding `.module` metadata. The presence of the marker does not guarantee the `.module` file has been uploaded or is downloadable: verify against the target repository.

**Metadata sources can be configured.** For instance, Gradle allows adjusting `metadataSources` of a Maven repository; if a consumer forces Gradle to read only the POM, GMM-specific variants may not be used. When diagnosing differing results between Gradle and Maven, check metadata sources, Gradle version, and requested attributes.

## 7. Generating and Checking Both Files When Publishing with Gradle

For a Java library, the `maven-publish` plugin combined with the `java` component can generate both the POM and Gradle Module Metadata for a publication. Example `build.gradle.kts` (illustrative code, lacking credentials/namespace/signing configuration for real publishing):

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "dev.acme"
version = "1.6.0"

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api("dev.acme:retry-api:1.2.0")
    implementation("dev.acme:retry-transport:2.1.0")
    runtimeOnly("dev.acme:metrics-agent:3.0.0")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                name.set("Retry Client")
                description.set("Example JVM library with API and runtime dependencies")
                url.set("https://example.org/retry-client")
            }
        }
    }
}
```

The configuration snippet above illustrates how **a Java component** is attached to a Maven publication; it is not yet a complete configuration for Maven Central. A real publication requires valid POM metadata for license/developer/SCM, a verified namespace, artifact signatures, repository/portal setup, and credentials for the publishing channel being used.

Once an appropriate publication is configured, Gradle tasks are typically generated to produce the POM and module metadata, for example:

```bash
./gradlew generatePomFileForMavenJavaPublication
./gradlew generateMetadataFileForMavenJavaPublication
```

The example task names correspond to the `mavenJava` publication; actual names depend on configuration and plugin version. Inspect **the output generated by Gradle**; do not hand-craft a `.module` file by renaming `.pom`.

Check consistency between the two files on these points:

1. **GAV:** `groupId/artifactId/version` in the POM must match `component.group/module/version` in GMM.
2. **Dependencies:** the mapping of `api`, `implementation`, and `runtimeOnly` in the POM must align with the variants Gradle publishes. The two files are not required to have identical structures.
3. **Physical files:** JAR or artifact filenames in GMM's `files` must exist in the release bundle; the POM and main artifact must be accessible via Maven Repository Layout paths.
4. **Variant attributes:** JVM target, usage, and other key attributes must accurately reflect the built artifact, avoiding false compatibility claims.
5. **Signatures and verification:** if `.module` is included, process it according to the signing and distribution requirements of the target repository; check both uploaded files and what users can actually download.

When publishing with plain Maven, a POM is normally produced, **without automatically generating Gradle Module Metadata**. That is not an error for typical Java libraries; advanced variant support is only needed when the problem genuinely calls for it.

## 8. Verifying from Independent Consumer Projects

Test the same GAV from two projects—one Maven and one Gradle—with clean local caches and explicit repositories. Do not use a JAR on the publisher's machine to conclude the release was distributed successfully.

**Maven consumer** declares:

```xml
<dependency>
    <groupId>dev.acme</groupId>
    <artifactId>retry-client</artifactId>
    <version>1.6.0</version>
</dependency>
```

Then run in the consumer project:

```bash
mvn dependency:tree -Dincludes=dev.acme:retry-client
```

What needs checking is the resolved coordinate and transitive dependencies per the POM. A real project should add a `mvn verify` step with tests calling the library's API. If a dependency is found missing from the public repository, fix the published POM/dependencies or the accessibility of that dependency.

**Gradle Kotlin DSL consumer** declares:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("dev.acme:retry-client:1.6.0")
}
```

Can run (in a project that has the `runtimeClasspath` configuration):

```bash
./gradlew dependencyInsight --dependency retry-client --configuration runtimeClasspath
./gradlew dependencies --configuration compileClasspath
```

For deeper analysis, check `--info` logs or the variant and resolution reports of your Gradle version. Verify which component/variant Gradle selected, which dependencies were brought onto the compile/runtime classpaths, and which repository the metadata came from. If the consumer is Android/Kotlin Multiplatform, configuration names and requested attributes may differ.

Different results between Maven and Gradle **can be valid** if GMM publishes multiple variants while the POM only describes a broader-compatibility form. If one side fails, identify the root cause: missing dependency in POM, missing `.module`, incompatible variant, artifact absent from repository, or consumer configuration differences.

### Post-Publish Verification Table

| Question | Evidence to Retain |
| --- | --- |
| Is the release on Maven Central at the expected GAV? | POM URL and main artifact returning exact content from the public repository. |
| Was GMM published? | Presence of `artifactId-version.module` if the release was designed with GMM. |
| Does the GAV match in both metadata files? | Comparison of POM fields with `component` in the JSON. |
| Can Maven use the library? | Independent Maven consumer resolves, compiles, and passes smoke tests. |
| Does Gradle select the right variant? | Dependency insight / resolution log and Gradle consumer tests. |
| Is authenticity verification needed? | Signatures, checksums, and verification keys of published files, per the release process. |
| Is CI/CD reproducible? | Logs on an independent runner with fresh cache, recorded JDK, and tool versions. |

Do not treat `mvn install` on the publisher's machine as a substitute for an independent consumer test: the local Maven repository may contain unreleased artifacts. Likewise, a Gradle build succeeding with an old cache does not prove the POM, GMM, and artifacts are currently available on Maven Central.

## 9. Practice Scenario: Same GAV, Two Dependency Models

A hypothetical library `io.demo:codec-kit:2.4.0` is published with:

- A POM declaring `io.demo:codec-api:1.0.0` in `compile` scope and `io.demo:codec-engine:3.2.0` in `runtime` scope.
- Gradle Module Metadata declaring `apiElements` depending only on `codec-api`, while `runtimeElements` depends on both `codec-api` and `codec-engine`. Both variants reference `codec-kit-2.4.0.jar`.
- A Gradle consumer requesting `java-api` at compile time and `java-runtime` at runtime.

**Questions:**

1. Are the two metadata files describing **two artifacts with different versions**? Why?
2. When the Gradle consumer resolves the compile classpath, which dependencies can be present from the described variants? What about when resolving the runtime classpath?
3. Does Maven need to read `codec-kit-2.4.0.module` to get `codec-engine` at runtime?
4. If the `.module` file is deleted while the valid POM and JAR remain, how might Maven and Gradle users be affected?
5. If `.module` points to a nonexistent JAR while the standard POM and JAR are valid, which layer should be inspected?

**Answers and Explanations:**

1. No. Both belong to the same GAV `io.demo:codec-kit:2.4.0`; one file follows the Maven model, and the other follows Gradle's variant model.
2. `apiElements` lists `codec-api` for the compile context; `runtimeElements` lists both `codec-api` and `codec-engine`. Other dependencies in the consumer project can also affect the final resolution result.
3. No. Maven uses the `compile` and `runtime` scopes from the POM to place dependencies onto the appropriate classpaths.
4. Maven is normally unaffected by the missing GMM. Gradle can fall back to the POM and lose richer variant information; depending on the marker and metadata source configuration, it may also emit warnings or errors if the `.module` file is expected yet cannot be downloaded.
5. That is a consistency error in the published metadata/artifact bundle: inspect `files` in GMM, uploaded filenames, the Gradle publication, and the target repository. One cannot infer that Gradle is using the wrong GAV from this symptom alone.

When consuming or publishing libraries to Maven Central, **the POM ensures the Maven interoperability path**, while **Gradle Module Metadata provides a more detailed variant model for Gradle**. Reading both files according to their respective roles, verifying consistency with the JAR, and testing consumption with both Maven and Gradle helps catch dependency mistakes early before putting a release into widespread use.
