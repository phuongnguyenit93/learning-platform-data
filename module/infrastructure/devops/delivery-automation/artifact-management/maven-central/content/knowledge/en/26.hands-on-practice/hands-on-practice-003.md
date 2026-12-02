# Gradle Exercise: Resolving the Same Library and Inspecting the Metadata Used

In a Maven repository, the same library can have a JAR, a POM, and Gradle Module Metadata (`.module`). The JAR is the binary file; the POM and `.module` describe how consumers use that binary. When publishing with the Gradle Maven Publish Plugin, Gradle automatically generates both the POM and Gradle Module Metadata. When a Gradle consumer reads a POM containing Gradle's marker, it looks for and uses `.module` to get richer information about variants, capabilities, and dependency constraints.

This lab creates a JVM library with two parts: a main API and an optional JSON feature. After publishing to a local Maven repository, the learner configures a Gradle consumer to resolve the same GAV in two modes: reading only Gradle Module Metadata and reading only the Maven POM. From there, the learner observes the dependency graph, selected variants, feature capability, and differences when metadata is restricted.

This lesson belongs to the **Hands-on Practice** chapter of the service for managing and publishing JVM libraries to Maven Central. The exercise focuses on using Gradle to verify the metadata of published artifacts, an essential skill before releasing a JVM library to a shared repository.

## 1. Objectives and Expected Outcomes

After the lab, learners will be able to:

1. Publish a Java library to a Maven-compatible repository using `maven-publish`.
2. Identify the generated POM, `.module`, JAR, and feature JAR files.
3. Explain the marker in the POM and how Gradle selects Gradle Module Metadata.
4. Configure `metadataSources` to force the consumer to read only `.module` or only the POM.
5. Read the dependency graph in `compileClasspath` and `runtimeClasspath`.
6. Use `dependencyInsight` and `outgoingVariants` to inspect variants, attributes, and capabilities.
7. Demonstrate that a feature variant is selected via capability when using Gradle Module Metadata.
8. Observe information that is lost or represented differently when the consumer reads only the Maven POM.
9. Distinguish metadata errors from missing JAR or dependency errors.
10. Create a metadata verification checklist before releasing a library.

**Expected outcome:** learners can explain, with evidence from metadata files and Gradle output, which metadata the consumer is using, which variants are selected, and which dependencies are on the classpath.

## 2. Lab Architecture

The lab consists of two independent Gradle projects:

- `producer`: creates and publishes the `com.acme.lab:telemetry-kit:1.0.0` library.
- `consumer`: resolves the library from the repository created by the producer.

The producer library has:

- A main API using Apache Commons Lang via the `api` configuration.
- Internal implementation using Guava via the `implementation` configuration.
- A `jsonSupport` feature with its own capability and using Jackson as the feature's dependency.

```text
gradle-metadata-lab/
├── producer/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/com/acme/telemetry/TelemetryEvent.java
│       └── jsonSupport/java/com/acme/telemetry/json/TelemetryJson.java
└── consumer/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/main/java/com/acme/consumer/App.java
```

Execution flow:

```mermaid
flowchart TD
    A["Producer: java-library + maven-publish"] --> B["Build main API and jsonSupport feature"]
    B --> C["Publish to local Maven repository"]
    C --> D["POM + .module + JAR + feature JAR"]
    D --> E["Consumer: metadataSources = gradleMetadata"]
    D --> F["Consumer: metadataSources = mavenPom only"]
    E --> G["Resolve variants and capabilities"]
    F --> H["Resolve POM-derived variants"]
    G --> I["Compare dependency graphs and selected artifacts"]
    H --> I
```

Use a standardized Gradle Wrapper version across the team; the lab is illustrated with Gradle 9.9.3 and JDK 17 or higher. Do not use `mavenLocal()` in this exercise, so the consumer only accesses the repository produced by the producer and avoids accidentally resolving an old version from the local cache.

## 3. Part A — Creating the Producer and Publishing the Library

### 3.1. Create settings.gradle.kts

In the `producer` directory, create the file:

```kotlin
rootProject.name = "telemetry-kit"
```

### 3.2. Declare producer build.gradle.kts

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.lab"
version = "1.0.0"

java {
    withSourcesJar()

    registerFeature("jsonSupport") {
        usingSourceSet(sourceSets.create("jsonSupport"))
    }
}

dependencies {
    // Dependency belonging to the public API.
    api("org.apache.commons:commons-lang3:3.17.0")

    // Dependency used only inside the main library implementation.
    implementation("com.google.guava:guava:33.4.0-jre")

    // Dependency specific to the JSON feature.
    "jsonSupportImplementation"(
        "com.fasterxml.jackson.core:jackson-databind:2.18.3"
    )
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "lab"
            url = uri(layout.buildDirectory.dir("repo"))
        }
    }
}
```

Key points to note:

- `java-library` creates Java variants such as `apiElements` and `runtimeElements`.
- `api(...)` puts dependencies required for the consumer's compile API into API metadata.
- `implementation(...)` keeps internal dependencies in runtime metadata, without placing them in the consumer's compile API.
- `registerFeature("jsonSupport")` creates a separate feature variant, with configurations such as `jsonSupportApi`, `jsonSupportImplementation`, `jsonSupportApiElements`, and `jsonSupportRuntimeElements`.
- The `jsonSupport` feature has the default capability `com.acme.lab:telemetry-kit-json-support:1.0.0`.
- `from(components["java"])` publishes the Java component, including variants registered by the Java Library Plugin.
- Gradle Maven Publish Plugin generates both the POM and Gradle Module Metadata alongside the artifacts.

### 3.3. Create the Main API Source Code

Create `producer/src/main/java/com/acme/telemetry/TelemetryEvent.java`:

```java
package com.acme.telemetry;

import com.google.common.collect.ImmutableList;
import java.util.List;
import org.apache.commons.lang3.tuple.Pair;

public record TelemetryEvent(
    String name,
    Pair<String, String> attribute
) {
    public static List<String> normalizeNames(List<String> names) {
        return ImmutableList.copyOf(names);
    }
}
```

`Pair` appears in the public API, so Commons Lang is declared with `api`. Guava is only used inside the method and the return type is `java.util.List`, so Guava is declared with `implementation`.

### 3.4. Create the JSON Feature Source Code

Create `producer/src/jsonSupport/java/com/acme/telemetry/json/TelemetryJson.java`:

```java
package com.acme.telemetry.json;

import com.acme.telemetry.TelemetryEvent;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class TelemetryJson {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    private TelemetryJson() {
    }

    public static String toJson(TelemetryEvent event) throws Exception {
        return MAPPER.writeValueAsString(event);
    }
}
```

This class belongs to the `jsonSupport` source set, not the main JAR. Jackson is a separate dependency of the feature and does not need to be pulled into a consumer if the consumer only uses the main API.

### 3.5. Publish to the Lab's Local Repository

Run in the `producer` directory:

```bash
./gradlew clean publishMavenJavaPublicationToLabRepository
```

On Windows PowerShell, use:

```powershell
.\gradlew.bat clean publishMavenJavaPublicationToLabRepository
```

The repository is created in:

```text
producer/build/repo/
```

Open the directory by GAV:

```text
producer/build/repo/com/acme/lab/telemetry-kit/1.0.0/
```

Check the main files:

| File | Meaning |
| --- | --- |
| `telemetry-kit-1.0.0.pom` | Maven metadata for the component |
| `telemetry-kit-1.0.0.module` | Gradle Module Metadata |
| `telemetry-kit-1.0.0.jar` | Main JAR |
| `telemetry-kit-1.0.0-jsonSupport.jar` | Artifact of the JSON feature, classifier based on feature name |
| `telemetry-kit-1.0.0-sources.jar` | Source archive of the main component |

The feature artifact name is generated by Gradle according to the feature classifier; inspect the actual file list in the repository rather than guessing the name from the source set.

## 4. Part B — Inspecting the Published Producer Metadata

### 4.1. Read the POM

Open `telemetry-kit-1.0.0.pom` and identify:

1. GAV and packaging.
2. Commons Lang dependency in compile scope.
3. Guava dependency in runtime scope.
4. The Jackson dependency of the JSON feature represented as an optional dependency in the POM.
5. The marker comment published by Gradle to indicate Gradle Module Metadata is present.

Gradle Module Metadata does not replace the POM. Gradle publishes both so Gradle consumers get full metadata, while Maven and other tools can still read the POM.

### 4.2. Read Gradle Module Metadata

Open `telemetry-kit-1.0.0.module`. Find the `variants` field, then identify the corresponding variants:

| Variant | Content to Observe |
| --- | --- |
| `apiElements` | API dependencies and artifact used for compile |
| `runtimeElements` | API dependencies plus implementation dependencies |
| `jsonSupportApiElements` | API variant of the JSON feature |
| `jsonSupportRuntimeElements` | Runtime variant of the JSON feature and Jackson dependency |

Variant names in the file may have suffixes generated by Gradle. Cross-reference `name`, `attributes`, `capabilities`, `dependencies`, and `files`, rather than relying on variant name alone.

Find the capability:

```json
{
  "group": "com.acme.lab",
  "name": "telemetry-kit-json-support",
  "version": "1.0.0"
}
```

Find the Jackson dependency in the feature's runtime variant. This dependency should only appear when the consumer requests the JSON feature.

### 4.3. Comparing POM and .module

| Capability | Gradle Module Metadata | Maven POM |
| --- | --- | --- |
| GAV and basic dependencies | Yes | Yes |
| API/runtime variants | Represented directly via variants and attributes | Inferred by Gradle from Maven scopes |
| Feature variants | Has dedicated variants and capabilities | Approximated using optional dependencies and artifact classifiers |
| Rich version constraints | Preserves full Gradle semantics | Only partially mapped |
| Dependency constraints | Supports transitive constraints | Mapped to dependencyManagement, with different semantics |
| Component capabilities | Yes | No equivalent representation |
| Attributes and variant selection | Yes | No native Gradle variant metadata |

Key point: a POM can help Gradle construct some equivalent variants, but it cannot represent every concept in Gradle's dependency model. For feature variants, the POM only provides an approximate compatibility representation; GMM retains full capabilities and variants.

## 5. Part C — Creating a Consumer Using Gradle Module Metadata

### 5.1. Create consumer settings.gradle.kts

In the `consumer` directory, create:

```kotlin
rootProject.name = "metadata-consumer"

dependencyResolutionManagement {
    repositories {
        maven {
            name = "labRepo"
            url = uri("../producer/build/repo")

            metadataSources {
                gradleMetadata()
            }
        }
    }
}
```

`gradleMetadata()` forces the repository to use only Gradle Module Metadata. If the `.module` file does not exist or is invalid, resolution will fail instead of silently falling back to the POM.

### 5.2. Create consumer build.gradle.kts

```kotlin
plugins {
    application
}

dependencies {
    // Main component.
    implementation("com.acme.lab:telemetry-kit:1.0.0")

    // Same GAV, but requesting the capability of the JSON feature.
    implementation("com.acme.lab:telemetry-kit:1.0.0") {
        capabilities {
            requireCapability(
                "com.acme.lab:telemetry-kit-json-support:1.0.0"
            )
        }
    }
}

application {
    mainClass = "com.acme.consumer.App"
}
```

The two dependencies have the same GAV but request different capabilities. Gradle can include both the main component and the feature variant in the graph because they provide different capabilities.

### 5.3. Create consumer source

Create `consumer/src/main/java/com/acme/consumer/App.java`:

```java
package com.acme.consumer;

import com.acme.telemetry.TelemetryEvent;
import com.acme.telemetry.json.TelemetryJson;
import java.util.List;
import org.apache.commons.lang3.tuple.Pair;

public class App {
    public static void main(String[] args) throws Exception {
        TelemetryEvent event = new TelemetryEvent(
            "deployment-created",
            Pair.of("environment", "lab")
        );

        System.out.println(TelemetryJson.toJson(event));
        System.out.println(
            TelemetryEvent.normalizeNames(List.of("api", "runtime"))
        );
    }
}
```

### 5.4. Resolve and Run the Consumer

Run in `consumer`:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency telemetry-kit --configuration runtimeClasspath --all-variants
./gradlew run
```

On Windows:

```powershell
.\gradlew.bat dependencies --configuration compileClasspath
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency telemetry-kit --configuration runtimeClasspath --all-variants
.\gradlew.bat run
```

Observations:

- `compileClasspath` includes Commons Lang because the public API uses `Pair`.
- `compileClasspath` does not need Guava if Guava is only in the main library's implementation.
- `runtimeClasspath` includes Guava.
- The JSON feature is resolved via the `telemetry-kit-json-support` capability.
- Jackson is brought into the runtime graph of the JSON feature.
- The feature JAR is selected alongside the main JAR.

Use `dependencyInsight` to read the selected variants and attributes. If the output does not show the expected variants, return to the `.module` file and compare the producer's attributes with the consumer configuration being resolved.

## 6. Part D — Switching the Consumer to Use Only Maven POM

Keep the repository URL unchanged, but change the metadata source in `consumer/settings.gradle.kts`:

```kotlin
dependencyResolutionManagement {
    repositories {
        maven {
            name = "labRepo"
            url = uri("../producer/build/repo")

            metadataSources {
                mavenPom()
                ignoreGradleMetadataRedirection()
            }
        }
    }
}
```

`mavenPom()` instructs Gradle to read the POM. `ignoreGradleMetadataRedirection()` prevents the marker in the POM from redirecting Gradle to the `.module` file; thus the experiment genuinely tests POM-only resolution.

### 6.1. Trying with the Capability Dependency Retained

Run again:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew --refresh-dependencies dependencies --configuration runtimeClasspath
```

The second command refreshes cached metadata/artifacts before comparing. It helps avoid using cached resolution results from the previous GMM run; it does not change metadata in the repository.

Gradle is expected to fail to select the `com.acme.lab:telemetry-kit-json-support:1.0.0` capability from POM-derived metadata, because a POM does not represent feature variant capabilities the way GMM does. Inspect the `No matching variant` error or the corresponding capability message for your Gradle version.

This is the expected outcome of the experiment, not a failure in publishing the main JAR. The main GAV can still resolve; feature selection is lost when the consumer reads only the POM.

### 6.2. Removing the Feature Request to Test the Main Component

Temporarily remove the dependency with `requireCapability(...)` in the consumer:

```kotlin
dependencies {
    implementation("com.acme.lab:telemetry-kit:1.0.0")
}
```

Run:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

Observations:

- The main component still resolves via the POM.
- Commons Lang appears with compile semantics.
- Guava appears with runtime semantics.
- Jackson of the JSON feature does not automatically become a runtime dependency of the main component because the feature was published as an optional part.
- The feature's own capability is no longer available for the consumer to request as in GMM.

A POM-only consumer cannot use the feature in the capability-declared way of GMM. To use the feature with only a POM, the consumer must manually manage the artifact classifier and required dependencies according to the producer's conventions. This is why publishers should retain `.module` when a library provides feature variants for Gradle consumers.

After the experiment, restore `gradleMetadata()` and the capability dependency to re-verify GMM mode.

## 7. Part E — Observing the Default Metadata Source

In a Maven repository, Gradle typically checks Gradle Module Metadata and the POM. The POM is used to detect the marker; if the marker indicates `.module` exists, Gradle uses Gradle Module Metadata.

The default configuration can use both metadata sources. To prove which metadata source is used, do not rely solely on the fact that both POM and JAR exist together. Instead:

1. Open the POM and identify the Gradle metadata marker.
2. Confirm the `.module` file exists with the same GAV in the repository.
3. Run the consumer with the default metadata sources (omit the `metadataSources` block).
4. Compare the dependency graph and capability selection with GMM-only mode.
5. Run POM-only mode with `ignoreGradleMetadataRedirection()` and compare the results.
6. Save the command outputs and metadata excerpts as evidence.

Configuring `metadataSources` can change how Gradle interprets a repository. Do not use `artifact()` to “fix” metadata errors of a public library: artifact-only mode infers artifacts from filenames without a POM/`.module` describing dependencies, variants, or integrity. Only consider it for very narrow internal repositories when explicitly accepting that risk.

## 8. Part F — Error and Diagnostic Experiments

Perform each scenario separately, record the output, and restore the configuration after each test.

| Scenario | Action | Result to Observe |
| --- | --- | --- |
| Missing `.module` | Temporarily rename the `.module` file in the lab repo while the consumer uses `gradleMetadata()` | Resolution fails because the required metadata source is absent |
| POM-only | Use `mavenPom()` and remove the capability dependency | Main graph resolves; feature capability is not represented |
| Wrong capability | Change `requireCapability` to a non-existent capability name | Variant selection fails |
| Wrong repository URL | Replace `../producer/build/repo` with a non-existent path | Metadata/artifact not found |
| Missing feature artifact | Temporarily rename the feature JAR while keeping `.module` | Graph may resolve metadata, but artifact download fails |
| Wrong API dependency scope | Change Commons Lang from `api` to `implementation` in the producer and publish a new lab version | Consumer compile no longer receives the dependency through the API variant |
| Stale metadata in cache | Publish a new lab version and compare with the cached version | Distinguish stale cache from new metadata |

Do not modify files in the repository while Gradle is resolving. For file-renaming scenarios, stop the build, back up the original filename, run the experiment, and restore it accurately before running again.

### 8.1. Diagnostic Helper Commands

```bash
# View the consumer's dependency graph
./gradlew dependencies --configuration runtimeClasspath

# View why a module/version was selected and related variants
./gradlew dependencyInsight --dependency telemetry-kit --configuration runtimeClasspath --all-variants

# View variants published by the producer
./gradlew outgoingVariants

# View more detailed resolution logs
./gradlew --info dependencies --configuration runtimeClasspath

# Refresh metadata/artifact cache before comparing again
./gradlew --refresh-dependencies dependencies --configuration runtimeClasspath
```

`dependencies` shows the resolved graph. `dependencyInsight` explains version/selection reasons and can show variants. `outgoingVariants` runs in the producer to show published variants. `--info` helps observe the resolution process; when sharing logs, check that no credentials or internal URLs are exposed.

`--refresh-dependencies` refreshes the cache but does not fix an incorrect `.module` or POM in the repository. If metadata is wrong, fix the producer and publish a new version rather than expecting cache refresh to fix server content.

## 9. Practice Results Table

Fill out the following table with your team's actual results:

| Check | GMM-only | POM-only | Default metadata |
| --- | --- | --- | --- |
| Metadata file read |  |  |  |
| Main component resolves |  |  |  |
| API dependency on compileClasspath |  |  |  |
| Implementation dependency on runtimeClasspath |  |  |  |
| Feature capability selected |  |  |  |
| Jackson feature dependency resolved |  |  |  |
| Feature artifact downloaded |  |  |  |
| `run` succeeds |  |  |  |
| Observed output/error |  |  |  |

**Evidence to submit:**

1. Contents of the published POM.
2. Excerpt of `.module` containing variants, attributes, capabilities, and dependencies.
3. `dependencies` output for compileClasspath and runtimeClasspath in GMM mode.
4. `dependencyInsight` output for the feature capability.
5. POM-only mode output and the capability selection error.
6. Metadata source comparison table and conclusion.

## 10. Assessment Questions

1. Why does Gradle publish both a POM and `.module` to a Maven repository?
2. What effect does the marker in the POM have on Gradle?
3. If a repository only has a JAR without a POM or `.module`, can Gradle build a full transitive dependency graph?
4. What difference do `api` and `implementation` make between the consumer's compileClasspath and runtimeClasspath?
5. Why does the JSON feature have its own capability?
6. Why can a consumer request both the main component and the feature variant of the same GAV?
7. How does GMM represent capabilities and variants?
8. How does a POM map a feature variant and what information is lost?
9. What does `mavenPom()` combined with `ignoreGradleMetadataRedirection()` help test?
10. Why can POM-only mode resolve the main JAR yet fail to select the feature capability?
11. What two different questions do `dependencyInsight` and `outgoingVariants` answer?
12. Does `--refresh-dependencies` fix an incorrectly published `.module`?

**Suggested answers:**

| Question | Answer |
| --- | --- |
| 1 | The POM preserves compatibility with Maven and other tools; `.module` preserves Gradle's full dependency/variant model. |
| 2 | It informs Gradle that Gradle Module Metadata exists and that it should read `.module` instead of relying only on the POM. |
| 3 | Without metadata, Gradle does not know dependencies/variants; artifact-only resolution does not replace full dependency metadata. |
| 4 | `api` is exposed to the consumer's compile API; `implementation` is absent from the compile API but present in the runtime graph. |
| 5 | A capability identifies a feature so consumers can request that specific functionality. |
| 6 | Two dependencies requesting different capabilities can select both the main variant and the feature variant of the same component. |
| 7 | GMM records variants, attributes, capabilities, artifacts, and dependencies directly. |
| 8 | A POM approximates a feature as optional dependencies and an artifact classifier; it does not preserve full capability/variant selection. |
| 9 | Forces Gradle to read the POM, ignoring the marker redirecting to `.module`. |
| 10 | The POM describes the main component but does not represent feature-specific capabilities in the GMM model. |
| 11 | `dependencyInsight` inspects why the consumer chose a module/version/variant; `outgoingVariants` inspects which variants the producer publishes. |
| 12 | No. Refreshing cache only re-downloads metadata; the producer must fix and publish valid metadata, usually under a new version. |

## 11. Lab Completion Checklist

**Producer**

- [ ] Used `java-library` and `maven-publish`.
- [ ] Declared a fixed GAV for the library.
- [ ] `api`, `implementation`, and feature dependencies placed in the right configurations.
- [ ] Published to a local Maven repository.
- [ ] Repository contains POM, `.module`, main JAR, and feature artifact.
- [ ] Read the marker in the POM and variants in `.module`.

**Consumer**

- [ ] GMM-only mode resolves the main component.
- [ ] GMM-only mode selects the feature capability.
- [ ] Compile/runtime dependency graphs match `api` and `implementation`.
- [ ] POM-only mode disabled `.module` redirection.
- [ ] Recorded limitations when requesting a feature capability from a POM.
- [ ] Default metadata mode was compared.

**Evidence**

- [ ] Have `dependencies` output for compileClasspath and runtimeClasspath.
- [ ] Have `dependencyInsight` output.
- [ ] Have `outgoingVariants` output.
- [ ] Have published POM and `.module`.
- [ ] Have conclusion on the metadata used and information lost in POM-only mode.

## 12. Official References

- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): GMM contents, POM marker, mapping limitations, and feature variants.
- [Gradle — Supported Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html): POM, `.module`, metadata sources, and the role of metadata in dependency resolution.
- [Gradle — How to Create Feature Variants for a Library](https://docs.gradle.org/current/userguide/how_to_create_feature_variants_of_a_library.html): registering features, capabilities, publishing, and consuming feature variants.
- [Gradle — Variant Selection and Attribute Matching](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): how consumer attributes are matched against producer variants.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`, and how to read dependency graphs.
- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): creating a MavenPublication, POM, and publishing to a Maven repository.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): `metadataSources` and repository trust boundaries.

The versions, GAVs, and repositories in this exercise are lab examples. When checking real libraries, always cross-check the published POM and `.module` of the same version, the metadata source used by the consumer, the selected variants/attributes, and the actual downloaded artifacts.
