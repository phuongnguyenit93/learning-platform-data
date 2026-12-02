# Managing versions with platform, constraints, or version catalogs

## 1. Why does Gradle need multiple version management mechanisms?

When a JVM application declares a library from Maven Central, the basic identifier is **GAV** (*group*, *artifact*, *version*). For example:

~~~kotlin
dependencies {
    implementation("org.slf4j:slf4j-api:2.0.13")
}
~~~

In a single-module project, writing versions inline may suffice. However, with multiple modules and transitive dependencies, engineering teams often encounter the following problems:

- Module `:api` and module `:worker` request different versions of the same library.
- A direct dependency pulls in a different version of a library that the project also uses.
- An ecosystem such as JUnit, Jackson, or Spring has many modules that need mutually compatible versions.
- The team wants to bump versions in one place, document the rationale, and verify in CI/CD.
- A library about to be published to Maven Central must record dependency metadata clearly enough for consumers' Maven and Gradle builds to resolve it.

Gradle provides three complementary mechanisms:

1. **Version catalog** centralizes aliases, GAVs, and versions for use in build scripts.
2. **Dependency constraints** place version requirements when a module appears in the dependency graph, including from transitive dependencies.
3. **Platform/BOM** groups constraints into a rule set so multiple modules or projects use coordinated versions.

All three relate to versions, but **each mechanism operates at a different stage**. You must distinguish the *declared* (requested) version from the version Gradle *chooses after resolution* (selected).

> Versions such as `2.0.13`, `5.10.0`, or `33.0.0-jre` in this lesson are fixed to illustrate configuration. Do not assume they are the latest or suitable for every application.

## 2. Context: how does Gradle resolve versions?

Suppose an application uses A `1.0` and C `3.0`. A depends on B `2.0`, while C depends on B `2.5`. Gradle constructs a dependency graph from direct declarations together with POM/Gradle Module Metadata downloaded from repositories, then chooses a version of B that satisfies the requests in the graph.

~~~mermaid
flowchart TB
    APP["Application"] --> A["A:1.0"]
    APP --> C["C:3.0"]
    A --> B1["B:2.0"]
    C --> B2["B:2.5"]
    B1 --> R["Gradle dependency resolution"]
    B2 --> R
    POLICY["Platform / constraints"] --> R
    R --> SELECTED["Actual selected version of B"]
~~~

Under default conflict resolution rules and without other restrictions, Gradle usually picks the newer version, B `2.5`. If `strictly`, version ranges, rejections, or additional resolution rules are present, the result may differ or the build may fail due to conflict.

In terms of responsibilities:

- **Repositories** like `mavenCentral()` decide where Gradle looks for POMs, JARs, and metadata.
- **Dependency declarations** bring required modules into the graph.
- **Version catalogs** standardize how dependency declarations are written.
- **Constraints and platforms** influence version selection within the graph.
- **Dependency locking** records and enforces resolved results for build reproducibility.

Always examine the right **configuration**. For instance, `runtimeClasspath` describes dependencies when running the main application; `testRuntimeClasspath` describes dependencies for testing. A BOM imported into `testImplementation` does not automatically manage production versions on `runtimeClasspath`.

Common configurations:

| Configuration | Meaning |
| --- | --- |
| `implementation` | Dependency used for implementation; participates in relevant classpaths |
| `api` | Dependency that must appear in the API of a library using the `java-library` plugin |
| `runtimeOnly` | Dependency needed for runtime |
| `compileOnly` | Dependency needed only for compilation |
| `testImplementation` | Dependency for testing |
| `compileClasspath` | Resolved graph when compiling main code |
| `runtimeClasspath` | Resolved graph for main code runtime |
| `testRuntimeClasspath` | Resolved graph for test runtime |

## 3. Quick comparison of the mechanisms

| Mechanism | Common declaration | Affects version resolution? | Automatically adds libraries to classpath? | When to use? |
| --- | --- | --- | --- | --- |
| Direct GAV | `implementation("g:a:1.0")` | Yes, as a direct request | Yes | Few dependencies, small examples |
| **Version catalog** | `implementation(libs.some.lib)` | Catalog alone has no effect; referenced dependencies create requests | Only when an alias is used | Standardizing GAVs across modules |
| **Constraint** | `constraints { implementation("g:a:1.0") }` | Yes, if the module is present in the graph | No | Constraining direct or transitive versions |
| **Platform/BOM** | `implementation(platform("g:bom:1.0"))` | Yes, introduces a set of constraints into the graph | Does not add modules listed in the BOM | Aligning a related suite of libraries |
| **enforcedPlatform** | `implementation(enforcedPlatform(...))` | Yes, enforces strict constraints per the BOM | No | Only when a version set must be locked down |
| Dependency locking | `gradle.lockfile` | Yes, controls resolved versions | No | Reproducible builds locally and on CI |

**Key point:** putting `1.0` in a version catalog does not guarantee Gradle will use `1.0`. Other dependencies can cause the selected version to be higher; changing a variable in the catalog alone will not resolve every conflict.

## 4. Platform: using a BOM from Maven Central

### 4.1. What is a BOM?

A **BOM** (*Bill of Materials*) is typically a Maven POM with `packaging=pom` and a `<dependencyManagement>` section listing versions of modules designed to work together. Gradle imports this information as a **platform dependency**, converting managed version entries into constraints.

For example, JUnit publishes `org.junit:junit-bom` on Maven Central to coordinate JUnit Jupiter and JUnit Platform versions. In a Java project's `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    // Import the BOM as a platform.
    testImplementation(platform("org.junit:junit-bom:5.10.0"))

    // Modules can omit their individual versions because the BOM supplies constraints.
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Analysis:

- `platform(...)` tells Gradle to treat this POM as a set of version constraints.
- The BOM **does not automatically add JUnit Jupiter or the launcher**; you must declare the modules the application needs.
- Modules listed in the BOM can omit versions in their declarations; Gradle picks versions based on the BOM together with any other requests.
- `useJUnitPlatform()` is test runner configuration, independent of version management.

Syntax without the `platform` modifier changes the meaning of the dependency; avoid writing `testImplementation("org.junit:junit-bom:5.10.0")` and expecting it to manage versions automatically.

### 4.2. Why is a BOM more useful than a shared version variable?

You could write:

~~~kotlin
val junitVersion = "5.10.0"

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:$junitVersion")
}
~~~

However, components in the same ecosystem **do not necessarily share the same version string**: JUnit Jupiter `5.10.0` may pair with JUnit Platform `1.10.0`. A BOM describes the exact set of versions coordinated by the publisher, without forcing users to maintain a conversion table across module groups.

Versions supplied by a BOM are **constraints**, not absolute locks by default. If another dependency requests a higher compatible version, Gradle can upgrade the selected version. By contrast, `strictly` constraints published by a platform author have stricter rules; `platform(...)` endorses strict versions by default and can cause resolution to fail on conflict.

### 4.3. How is `enforcedPlatform` different?

If you genuinely need to force all versions according to the BOM:

~~~kotlin
dependencies {
    testImplementation(enforcedPlatform("org.junit:junit-bom:5.10.0"))
    testImplementation("org.junit.jupiter:junit-jupiter")
}
~~~

`enforcedPlatform` turns the BOM's version constraints into strict constraints in the graph. This can cause Gradle to reject incompatible requests; for a **published library**, an enforced platform can also propagate its impact downstream to consumers of the library.

Therefore, prefer `platform` in shared libraries. Use `enforcedPlatform` when you intentionally control the entire graph and understand its transitive impact, typically in a centrally managed standalone application.

## 5. Creating an internal platform with java-platform

When no suitable BOM exists for a group of libraries you need to manage, you can define a platform in a dedicated module of a multi-project build.

Structure:

~~~text
sample/
├── settings.gradle.kts
├── platform/
│   └── build.gradle.kts
└── app/
    └── build.gradle.kts
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "sample"
include(":platform", ":app")
~~~

`platform/build.gradle.kts`:

~~~kotlin
plugins {
    `java-platform`
}

dependencies {
    constraints {
        api("org.slf4j:slf4j-api:2.0.13")
        api("com.google.guava:guava:33.0.0-jre")
    }
}
~~~

`app/build.gradle.kts`:

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(platform(project(":platform")))
    implementation("org.slf4j:slf4j-api")
    implementation("com.google.guava:guava")
}
~~~

The `:platform` module does not produce a JAR containing application code. It provides version constraints for projects to share; `api` inside `java-platform` means the constraint is exposed to consumers of the platform. In `java-library`, `api` has a different meaning: a dependency exposed through the library's API.

To use the platform across different repositories, the team can publish it as a Maven BOM with `maven-publish`, after which consumers declare:

~~~kotlin
dependencies {
    implementation(platform("com.example.build:company-bom:1.0.0"))
}
~~~

`com.example.build:company-bom:1.0.0` is an illustrative GAV; it is not asserted to exist on Maven Central. An actual publishing workflow requires a verified namespace, valid POM metadata, artifact signing, Central Portal authentication, and release verification.

If an ecosystem already has an official BOM, prefer evaluating and verifying that BOM before manually maintaining per-module versions.

## 6. Dependency constraints: controlling individual modules

### 6.1. A constraint is not a direct dependency

Suppose an application uses Apache HttpClient `4.5.13`, which can bring `commons-codec` into the graph. To require at least `commons-codec:1.15` within the implementation scope:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.httpcomponents:httpclient:4.5.13")

    constraints {
        implementation("commons-codec:commons-codec:1.15") {
            because("version tested by the team")
        }
    }
}
~~~

A **constraint only takes effect when the module is requested from elsewhere**. If no dependency brings `commons-codec` into the graph, a standalone constraint will not download `commons-codec.jar`.

By contrast:

~~~kotlin
implementation("commons-codec:commons-codec:1.15")
~~~

adds the module as a direct dependency, even if no other library requests it.

By default, a constraint specifying `1.15` usually acts as a minimum requirement; Gradle can still pick a higher version if other requests lead to that outcome. Do not write `1.15` in a regular constraint expecting it to lock `1.15` exclusively.

### 6.2. Rich version constraints

Gradle supports multiple levels of control:

| Component | Meaning | What to watch out for |
| --- | --- | --- |
| `require("1.15")` | Minimum version requirement as interpreted by Gradle | A higher version can still be selected |
| `prefer("1.15")` | Prefers this version if no stronger constraint exists | Does not guarantee this exact version is selected |
| `strictly("1.15")` | Enforces the exact version | Conflicts with other requests can fail the build |
| `strictly("[1.15,2.0[")` | Allows versions only within the range | Requires understanding version range syntax |
| `reject("1.16")` | Excludes a specific version | Can leave no valid version available |
| `rejectAll()` | Excludes all versions for that request | Use only for special policies |

Example of locking a single exact version:

~~~kotlin
dependencies {
    constraints {
        implementation("commons-codec:commons-codec") {
            version {
                strictly("1.15")
            }
            because("verified compatibility with this version")
        }
    }
}
~~~

Example of constraining within a range, preferring one version, and rejecting another:

~~~kotlin
dependencies {
    constraints {
        implementation("commons-codec:commons-codec") {
            version {
                strictly("[1.15,2.0[")
                prefer("1.15")
                reject("1.16")
            }
        }
    }
}
~~~

The numbers above only illustrate syntax and are not statements about vulnerabilities or compatibility policies of `commons-codec`. With `strictly`, if an out-of-range request cannot be satisfied simultaneously, Gradle will report an error; do not rush to fix it with `resolutionStrategy.force(...)` before understanding the source of the conflict.

### 6.3. Constraints in libraries published to Maven Central

Constraints can propagate to consumers when a Gradle library is published with **Gradle Module Metadata**. However, according to Gradle documentation, constraints are fully published via Gradle Module Metadata and may **not be preserved** when a Maven/Ivy consumer reads only the POM.

If uniform version management is needed across Maven and Gradle, consider publishing a compatible **Maven BOM** and testing resolution in both tools. Do not assume that because a Gradle build works, Maven consumers will understand all of the publisher's rich constraints.

## 7. Version catalog: centralizing aliases and versions

### 7.1. Creating `gradle/libs.versions.toml`

Gradle automatically detects the default catalog file at `gradle/libs.versions.toml` in the root project and provides a type-safe accessor named `libs` in build scripts.

~~~toml
# gradle/libs.versions.toml

[versions]
junit = "5.10.0"
slf4j = "2.0.13"
guava = "33.0.0-jre"

[libraries]
junit-bom = { module = "org.junit:junit-bom", version.ref = "junit" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter" }
junit-launcher = { module = "org.junit.platform:junit-platform-launcher" }
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }
guava = { module = "com.google.guava:guava", version.ref = "guava" }

[bundles]
logging = ["slf4j-api"]
~~~

Meaning:

- `[versions]` declares version labels reused across multiple dependencies.
- `[libraries]` maps aliases to group, artifact, and optional version.
- `[bundles]` groups aliases commonly used together, but is **not a BOM/platform**.
- `[plugins]` (if present) declares Gradle plugins, distinct from application dependencies.

The two aliases `junit-jupiter` and `junit-launcher` intentionally have no version so they receive constraints from the JUnit BOM. `slf4j-api` and `guava` use versions managed directly in the catalog.

### 7.2. Using aliases in Kotlin DSL

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(libs.guava)
    implementation(libs.slf4j.api)

    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.launcher)
}

tasks.test {
    useJUnitPlatform()
}
~~~

Gradle generates type-safe accessors from aliases: `slf4j-api` becomes `libs.slf4j.api`, and `junit-bom` becomes `libs.junit.bom`.

**Note:** `platform(libs.junit.bom)` still requires the `platform` modifier. The catalog only supplies the BOM's coordinates; importing a BOM as a regular dependency does not tell Gradle to treat it as a platform.

A catalog also does not automatically add libraries just because they appear in TOML. Aliases must be referenced from `dependencies` or constraints in the appropriate places.

### 7.3. Declaring rich versions in TOML

A catalog can hold rich versions:

~~~toml
[versions]
codec-policy = { strictly = "[1.15,2.0[", prefer = "1.15", reject = ["1.16"] }

[libraries]
commons-codec = { module = "commons-codec:commons-codec", version.ref = "codec-policy" }
~~~

If you want this alias to be a **constraint** rather than adding a direct dependency:

~~~kotlin
dependencies {
    constraints {
        implementation(libs.commons.codec)
    }
}
~~~

Here the catalog helps share the GAV together with the version policy, while `constraints { ... }` is what introduces the constraint into the dependency graph.

### 7.4. Limitations of version catalogs

- Version catalogs do not by themselves enforce a version across the entire graph.
- Aliases present in TOML but unused do not participate in resolution.
- Bundles group multiple dependency declarations; they do not align versions like a BOM.
- TOML does not directly express all advanced dependency attributes such as classifiers, artifact types, excludes, and capabilities; configure those at the dependency declaration site.
- A catalog does not automatically become metadata received by Maven/Gradle users in other projects when the team publishes a JAR.
- For multiple catalogs or published catalogs, configuration can be done via `dependencyResolutionManagement.versionCatalogs` in `settings.gradle.kts`.

When there are many modules, establish clear alias naming conventions and review TOML changes alongside changes to the code that uses them.

## 8. Combining catalogs, platforms, and constraints in an application

Example of a Java project with module `:app` using Maven Central.

~~~text
product/
├── settings.gradle.kts
├── gradle/
│   └── libs.versions.toml
└── app/
    └── build.gradle.kts
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "product"
include(":app")

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
~~~

`gradle/libs.versions.toml`:

~~~toml
[versions]
junit = "5.10.0"
httpclient = "4.5.13"

[libraries]
junit-bom = { module = "org.junit:junit-bom", version.ref = "junit" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter" }
junit-launcher = { module = "org.junit.platform:junit-platform-launcher" }
httpclient = { module = "org.apache.httpcomponents:httpclient", version.ref = "httpclient" }
commons-codec = { module = "commons-codec:commons-codec", version = "1.15" }
~~~

`app/build.gradle.kts`:

~~~kotlin
plugins {
    java
}

dependencies {
    // 1. Catalog: use standardized GAVs.
    implementation(libs.httpclient)

    // 2. Constraint: control codec version when appearing transitively.
    constraints {
        implementation(libs.commons.codec) {
            because("tested this version")
        }
    }

    // 3. Platform: coordinate JUnit versions.
    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.launcher)
}

tasks.test {
    useJUnitPlatform()
}
~~~

The configuration above has a clear separation of concerns:

| Component | Responsibility |
| --- | --- |
| `mavenCentral()` | Choose the repository for fetching POMs/JARs/metadata |
| `libs.httpclient` | Centralize direct identifier and version |
| `constraints { implementation(libs.commons.codec) }` | Control version requirement of a transitive dependency |
| `platform(libs.junit.bom)` | Import the constraint set published by the JUnit authors |
| `libs.junit.jupiter`, `libs.junit.launcher` | Specify the JUnit modules actually needed |
| `dependencyInsight` | Reveal the selected version and selection reason |

If a company uses a Nexus or Artifactory proxy, Gradle can download files via the internal repository. The version management mechanisms remain unchanged, though you must know **which repository actually serves the artifact** when verifying releases.

## 9. Checking actual versions and diagnosing conflicts

### 9.1. Viewing the dependency tree

For project `:app`:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencies --configuration testRuntimeClasspath
~~~

Illustrative **hypothetical** output snippet:

~~~text
runtimeClasspath
+--- org.apache.httpcomponents:httpclient:4.5.13
|    \--- commons-codec:commons-codec:1.11 -> 1.15
\--- commons-codec:commons-codec:1.15 (c)
~~~

The notation `1.11 -> 1.15` indicates a requested version resolved to a different version. `(c)` usually denotes a constraint, not that the module's JAR is placed into the graph twice. `(*)` in the Gradle tree indicates a repeated branch already displayed elsewhere.

### 9.2. Explaining reasons with dependencyInsight

~~~bash
./gradlew :app:dependencyInsight \
  --dependency commons-codec \
  --configuration runtimeClasspath
~~~

In PowerShell on Windows, you can run it on one line:

~~~powershell
.\gradlew.bat :app:dependencyInsight --dependency commons-codec --configuration runtimeClasspath
~~~

`dependencyInsight` shows which branch brought the module into the graph and the reason for the selected version (e.g., conflict resolution, constraint, strict version). When a BOM, catalog, and constraint yield unexpected results, this is the first command to run.

### 9.3. When a strict constraint causes an error

Suppose a constraint sets `strictly("1.15")` while another dependency has a requirement that cannot be satisfied alongside this version. Gradle may report that no valid version exists.

How to handle it:

1. Identify the failing configuration and run `dependencyInsight` if Gradle can produce a report.
2. Trace the constraint back to build scripts, platforms, or metadata of transitive dependencies.
3. Compare compatibility requirements and release notes of the relevant libraries.
4. Relax or adjust the constraint once technical evidence supports it, then re-test.
5. Inspect both `runtimeClasspath` and `testRuntimeClasspath` because each graph may be subject to different policies.

Do not use `resolutionStrategy.force` merely to make the build green: blind forcing can turn a resolution error into a `NoSuchMethodError` or `ClassNotFoundException` at runtime.

## 10. Version catalogs and platforms do not replace dependency locking

For example, a catalog records `codec:2.1`, yet another dependency requests `codec:2.3`, so Gradle selects `2.3`. The catalog remains consistent in how declarations are written, but is not enough to ensure the next build picks the exact same set of transitive dependencies.

**Dependency locking** records the actually resolved versions into a lockfile and helps Gradle detect unexpected changes. Example enabling it in `app/build.gradle.kts`:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Generate the lock state for configurations that need control:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath --write-locks
./gradlew :app:dependencies --configuration testRuntimeClasspath --write-locks
~~~

Gradle creates/updates `gradle.lockfile` in the corresponding project. Review and commit the lockfile alongside changes to TOML/BOM/constraints. When intentionally upgrading versions, update the lock state and review the diff before merging.

Locking is effective at controlling resolved versions; it **does not prove artifact contents are trustworthy**. Avoid using `-SNAPSHOT` or versions whose contents mutate under the same GAV for releases requiring reproducibility, because version locking does not by itself lock the bytes of a mutable artifact.

## 11. Integrating version management with CI/CD and provenance security

For a JVM application or library to use dependencies with clear provenance:

- Only configure repositories approved by the organization, such as Maven Central or a managed internal proxy.
- Prefer fixed release versions; be cautious with `1.+`, `latest.release`, and `-SNAPSHOT` in release pipelines.
- Whenever modifying a BOM, catalog, or constraint, re-run dependency reports and compatibility tests.
- Consider dependency locking to compare graphs between developer machines and CI.
- Use **Gradle dependency verification** to verify checksums/signatures per policy; the configuration file lives at `gradle/verification-metadata.xml`.
- For libraries published to Maven Central, verify the POM, Gradle Module Metadata if present, namespace, signatures, and artifact list, then test consumption with both Maven and Gradle.

Example command to generate checksum verification metadata for review in a real project:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath --write-verification-metadata sha256
~~~

The command above illustrates a task that actually resolves `:app`'s dependencies to generate metadata; adjust the module name and configuration for your project. Generated metadata must be cross-checked against trusted sources before committing. A **checksum** proves bytes match the recorded value, not the publisher's identity. A **signature** only authenticates the author when the public key is trusted.

A CI workflow can be organized as:

~~~mermaid
flowchart LR
    CHANGE["Edit catalog/BOM/constraint"] --> RESOLVE["Resolve with approved repositories"]
    RESOLVE --> REPORT["Inspect dependency graph/lockfile"]
    REPORT --> VERIFY["Check integrity if applied"]
    VERIFY --> TEST["Compile/test/integration test"]
    TEST --> REVIEW["Review diff and release"]
~~~

If CI resolves a different version than a personal machine, check the Gradle Wrapper version, repository/mirror configuration, lock state, metadata cache, and specific configurations before editing the BOM.

## 12. Common errors

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Catalog lists `2.0.13` but Gradle picks another version | Alias only creates a request; conflict or platform changes selected version | Run `dependencyInsight` and inspect constraints |
| Dependency not found despite valid GAV | Wrong repository, proxy, network, or unpublished version | Cross-check Maven Central POM/JAR and `repositories` config |
| Imported BOM but Gradle looks for a BOM JAR | Missing `platform(...)` | Import the BOM with the appropriate modifier |
| BOM present but JUnit modules do not appear | A BOM does not add modules automatically | Declare `testImplementation` or `testRuntimeOnly` |
| Added constraint but JAR does not appear | Constraints do not add dependencies | Check direct/transitive dependency paths |
| `strictly` causes resolution to fail | Version requirements cannot be satisfied simultaneously | Inspect graph, release notes, adjust policy |
| `libs.x.y` not recognized | Invalid TOML alias or nested accessor differs from expected | Check file, alias, Gradle sync |
| Test and runtime use different versions | Different configurations and platform scope | Compare both dependency trees |
| Maven consumers do not see Gradle constraints | Gradle metadata is not fully represented in POM | Check POM and consider publishing a BOM |
| Build changes versions even though TOML did not change | Dynamic/transitive dependencies or missing lock state | Inspect actual graph and locking |
| Version selected but runtime hits API error | Binary incompatibility/missing implementation | Check classpath, API, integration tests |

## 13. Choosing the approach by scenario

A **Version catalog** fits when many modules repeat GAVs and you need an easy-to-review source of declarations. A **Platform/BOM** fits when you need to coordinate versions across a suite of libraries or adopt a publisher-tested policy. **Constraints** fit when you need to bound the version of an individual module, especially a transitive dependency, without pulling it into the graph as a direct dependency.

For an application requiring build reproducibility, combine **locking** with the mechanisms above. For artifact provenance requirements, add **dependency verification** alongside repository controls. Choose tools based on each layer's responsibility rather than expecting a single TOML file to solve every dependency problem.

## 14. Practice exercises

1. In a Java application, declare `org.apache.httpcomponents:httpclient:4.5.13`. Run `dependencies` and `dependencyInsight` to determine the actual `commons-codec` version. Add a constraint, record the change, and explain why the constraint does not add the module by itself.
2. Import `org.junit:junit-bom:5.10.0` via `platform(...)`, and declare `junit-jupiter` and `junit-platform-launcher` without versions. Inspect `testRuntimeClasspath`.
3. Move dependencies in `build.gradle.kts` to `gradle/libs.versions.toml`, using at least one `version.ref`. Demonstrate that a catalog is a source of declarations, not a graph-locking mechanism.
4. Create a `java-platform` module with constraints for SLF4J and Guava; have two application modules import the platform. Compare dependency trees before and after changing a version constraint in the platform.
5. Create an intentional `strictly` conflict, read the error, and propose a fix based on compatibility requirements.
6. Design a CI pipeline checking the dependency graph, lockfile, checksums, and metadata of a library intended for Maven Central publication. Explain the limitations of each kind of evidence.

## References

- Gradle — [Platforms](https://docs.gradle.org/current/userguide/platforms.html): using BOMs, `platform`, `enforcedPlatform`, and creating a Java platform.
- Gradle — [Declaring Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html): constraints, rich versions, propagating constraints via metadata.
- Gradle — [Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): TOML, type-safe aliases, bundles, and limitations.
- Gradle — [Using Catalogs with Platforms](https://docs.gradle.org/current/userguide/centralizing_catalog_platform.html): distinguishing the roles of catalogs and platforms.
- Gradle — [Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html): creating and maintaining lock state.
- Gradle — [Securing Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html): checksums/signatures and verification metadata.
- Gradle — [Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` and `dependencyInsight`.
- Sonatype — [Consume Maven Central](https://central.sonatype.org/consume/): accessing official artifacts and repositories.
