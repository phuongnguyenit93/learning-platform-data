# Inspecting Packages and Metadata in a Local Test Repository Before Uploading

## 1. Why test a publication before release?

A successful Gradle build command only indicates that source code was processed according to the project's configuration. It does not prove that the publication contains all artifacts, that the POM accurately describes dependencies, that Gradle Module Metadata reflects the right variants, or that external consumers can download and use the library.

For a JVM library, publishers typically need to verify:

- The primary JAR contains the classes and resources of the intended version.
- The Sources JAR and Javadoc JAR are generated, carry the right classifiers, and share the same version.
- The POM has the right GAV, project metadata, dependency scopes, and license/SCM information.
- Gradle Module Metadata, if published, accurately describes variants, attributes, and dependency constraints.
- Signatures and checksums are properly generated for files per release requirements.
- An independent consumer project can resolve the exact coordinates and run.

A local test repository enables inspecting publication outputs without sending artifacts to Maven Central. This is a useful verification gate in the JVM library publishing workflow: the team can adjust configurations, republish, and test from a consumer's perspective before creating an official deployment.

After this lesson, learners can distinguish Maven Local from a file-based staging repository, configure Gradle Maven Publish, run the right publish tasks, read repository structure, inspect artifacts/metadata/signatures, and verify publications using a Maven or Gradle consumer.

## 2. Two ways to do test publishing in Gradle

The Gradle Maven Publish Plugin supports two common ways to place a publication into a local repository:

| Method | Where it writes | Purpose |
| --- | --- | --- |
| **publishToMavenLocal** | User's Maven local repository, typically the `.m2/repository` directory | Quick testing of installing artifacts into the local Maven repository |
| **Publish to a Maven repository with a `file:` URL** | A directory specified by the project, such as `build/test-repository` | Creating an isolated staging repository, easy to inspect and clean along with build outputs |

Neither method uploads artifacts to Maven Central. They only write to the machine running Gradle.

### 2.1. Maven Local

With the `maven-publish` plugin, Gradle creates the `publishToMavenLocal` task and per-publication tasks, such as `publishMavenJavaPublicationToMavenLocal`. Command:

```bash
./gradlew publishToMavenLocal
```

On Windows:

```powershell
.\gradlew.bat publishToMavenLocal
```

Artifacts are installed into the Maven local repository. On Linux/macOS, the default location is usually `~/.m2/repository`; on Windows, it is the `.m2/repository` folder inside the user profile. The location may vary according to Maven or Gradle configuration.

Consumer projects can declare `mavenLocal()` to resolve installed artifacts. However, Maven Local is a machine-wide shared repository that may contain multiple versions or artifacts produced by other projects. Therefore, tests can easily be affected by stale state on the developer's machine.

### 2.2. File-based staging repository

A more reproducible option is declaring a test repository inside the publisher project's build directory. Example with Groovy DSL:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example'
version = '1.4.0-rc.1'

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'report-core'
        }
    }

    repositories {
        maven {
            name = 'localTest'
            url = layout.buildDirectory.dir('test-repository').get().asFile.toURI()
        }
    }
}
```

The example uses the hypothetical GAV `com.example:report-core:1.4.0-rc.1`. Replace group, artifact, and version with the project's values. A version with the `-rc.1` suffix is only an example for a test candidate; do not release such a test version as a stable release if product policy does not permit it.

Gradle generates tasks based on the publication and repository names. With the example above, you can run:

```bash
./gradlew tasks --all
./gradlew publishMavenJavaPublicationToLocalTestRepository
```

Or publish all publications to the repository named `localTest`:

```bash
./gradlew publishAllPublicationsToLocalTestRepository
```

On Windows, use `.\gradlew.bat` instead of `./gradlew`. Task names are constructed from the publication name and repository name; if `mavenJava` or `localTest` is changed, task names also change. You can use `tasks --all` to inspect the actual tasks Gradle generated.

The output directory in the example is `build/test-repository`. Because it resides inside the build directory, the team can delete the output whenever a clean build is needed. Do not place a staging repository inside source directories that get packaged into a JAR.

## 3. Understanding publications before publishing

The test repository only reflects exactly what Gradle is configured to publish. With `maven-publish`, a publication is typically created from a component:

```groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'report-core'
        }
    }
}
```

`components.java` retrieves the component provided by the Java plugin. If the project uses `java-library`, the component can describe API and runtime variants; Gradle uses that information to generate publication metadata.

For additional artifacts, they can be attached manually if the project has special requirements:

```groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'report-core'
            artifact(tasks.named('customDocsJar'))
        }
    }
}
```

This is only an example when a `customDocsJar` task is declared and produces an appropriate archive. For standard Sources JAR and Javadoc JAR, `withSourcesJar()` and `withJavadocJar()` are usually simpler ways to integrate.

Do not confuse `implementation`/`api` configurations with artifact classifiers. Dependency configurations control dependency metadata; classifiers such as `sources` and `javadoc` identify supplementary archives for the same module/version.

## 4. Publishing and reading the Maven repository structure

After running the publish task to `localTest`, the repository typically has a Maven layout:

```text
build/test-repository/
└── com/
    └── example/
        └── report-core/
            └── 1.4.0-rc.1/
                ├── report-core-1.4.0-rc.1.pom
                ├── report-core-1.4.0-rc.1.module
                ├── report-core-1.4.0-rc.1.jar
                ├── report-core-1.4.0-rc.1-sources.jar
                └── report-core-1.4.0-rc.1-javadoc.jar
```

Actual filenames and files depend on the publication, plugins, and signing configuration. If Gradle Module Metadata is generated, the accompanying `.module` file describes the component's variants in greater detail. If Sources/Javadoc JARs are not configured or attached, they will not appear.

The repository path reflects `groupId` by replacing dots with directories. For example, `com.example` becomes `com/example`; followed by `artifactId` and `version`. Filenames use `artifactId`, `version`, and the corresponding classifier.

### 4.1. Checking GAV and filenames

Verify these points:

- Does the group path directory match `groupId`?
- Does the artifact directory name match `artifactId`?
- Do the version directory name and filenames share the same version?
- Does the primary JAR have an empty classifier?
- Does the Sources JAR have the `-sources` suffix, and the Javadoc JAR have the `-javadoc` suffix?
- Are there no stale files from other versions or artifacts that do not belong to the publication?

If coordinates or filenames are wrong, fix the publication configuration and republish to a clean staging repository. Do not rename files manually after publishing because metadata and signatures may no longer match.

### 4.2. Checking the POM

Open the POM file in the version directory and confirm:

| Element | What to check |
| --- | --- |
| `groupId`, `artifactId`, `version` | Match the expected GAV |
| `name`, `description`, `url` | Accurately describe the library |
| `licenses` | Actual license of the project |
| `developers` | Appropriate publisher details |
| `scm` | URL/connection pointing to the real source repository |
| `dependencies` | Right dependencies and scopes for Maven consumers |
| `dependencyManagement`/BOM | Version constraints and imports described accurately if present |
| `packaging` | Matches the artifact type |

An example POM might contain:

```xml
<groupId>com.example</groupId>
<artifactId>report-core</artifactId>
<version>1.4.0-rc.1</version>
<packaging>jar</packaging>
<dependencies>
  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.16</version>
    <scope>runtime</scope>
  </dependency>
</dependencies>
```

This is an illustrative POM. Actual scopes depend on whether a dependency belongs to API or implementation and metadata generated from the component. Do not edit scopes directly in the output POM as a quick fix; fix the Gradle declarations or publication configuration and regenerate.

## 5. Checking Gradle Module Metadata

Gradle Module Metadata is typically published as a `.module` file. It provides Gradle consumers with additional information on variants, attributes, dependency constraints, and capabilities. The POM remains important because Maven consumers primarily read the POM.

When opening `.module`, look for:

- Component identity: group, module, and version.
- Variants, such as `apiElements` and `runtimeElements`.
- Attributes such as usage, category, library elements, and target JVM version if present.
- Dependencies and constraints attached to each variant.
- Declared files/artifacts and classifiers.

Do not read the `.module` file as an XML copy of the POM. It describes Gradle's variant model; Maven consumers do not fully process these specialized features.

### 5.1. Comparing POM and .module

| Content | POM | Gradle Module Metadata |
| --- | --- | --- |
| Module coordinates | Yes | Yes |
| Dependency scopes | Compile/runtime and Maven scopes | Dependencies attached to variants |
| Variant selection | More limited | Has attributes and variant selection |
| Dependency constraints/platform | Can be partially represented via `dependencyManagement`/BOM | Represented directly in Gradle's model |
| API/runtime separation | Usually mapped via compile/runtime scopes | Can preserve API/runtime variant info |
| Maven compatibility | Primary metadata for Maven | Maven does not fully consume this format |

If a Gradle consumer resolves fine but a Maven consumer is missing a dependency, inspect both the POM and `.module`. Conversely, if Gradle selects the wrong variant, inspect attributes and component publication instead of looking only at the POM.

### 5.2. Metadata marker in the POM

Gradle may add a marker in the POM indicating that corresponding Gradle Module Metadata exists. When Gradle resolves a module from a metadata-supporting repository, it can select `.module` based on this marker. Do not delete the marker or edit `.module` manually in a staging repository; changes must be made in the publication configuration and regenerated by Gradle.

## 6. Checking JAR contents and attached artifacts

### 6.1. Listing archive contents

Use JDK `jar` to inspect entries:

```bash
jar tf build/test-repository/com/example/report-core/1.4.0-rc.1/report-core-1.4.0-rc.1.jar
jar tf build/test-repository/com/example/report-core/1.4.0-rc.1/report-core-1.4.0-rc.1-sources.jar
jar tf build/test-repository/com/example/report-core/1.4.0-rc.1/report-core-1.4.0-rc.1-javadoc.jar
```

On Windows PowerShell, the `jar` command is similar if the JDK `bin` directory is in `PATH`. Replace paths if your project's `groupId`, `artifactId`, or `version` differs from the example.

In the primary JAR, check:

- Packaged classes reside in the expected packages.
- Resources needed at runtime are present.
- No test classes, `.env` files, private keys, tokens, or personal machine configuration files exist.
- `META-INF/services` contains service provider files if the library uses `ServiceLoader`.
- Manifest and `module-info.class` match the project's module configuration.

In the Sources JAR, verify that source code matches the binary and contains no unexpected test sources. In the Javadoc JAR, check generated API pages and required links/resources.

### 6.2. Checking checksums

You can generate checksums to record the exact inspected artifacts:

```bash
sha256sum build/test-repository/com/example/report-core/1.4.0-rc.1/report-core-1.4.0-rc.1.jar
```

On Windows:

```powershell
Get-FileHash build/test-repository/com/example/report-core/1.4.0-rc.1/report-core-1.4.0-rc.1.jar -Algorithm SHA256
```

Save checksums alongside the build record or release candidate report. Checksums enable byte-for-byte comparison between tested files and files prepared for upload; they do not replace digital signatures or publisher identity verification.

## 7. Checking signatures in the test repository

If the project configures the Gradle Signing Plugin, the publication can generate detached signatures for signed artifacts. Basic configuration example:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
    id 'signing'
}

signing {
    sign publishing.publications.mavenJava
}
```

When signing with an in-memory key in CI, the private key and passphrase must come from a secret manager. Never write real values into build scripts or the repository. The syntax for passing keys depends on how the team manages GPG/PGP and the Gradle version.

After publishing, check whether the repository has the corresponding `.asc` files. Verify a specific signature with GnuPG:

```bash
gpg --verify report-core-1.4.0-rc.1.jar.asc report-core-1.4.0-rc.1.jar
```

Run in the directory containing the artifact and signature, or provide full paths. The corresponding public key must be imported into the keyring. Cross-check the fingerprint against the information published by the publisher via a trusted channel.

The test repository only verifies that the build produced what was expected. Before submitting to Central, verify the list of required signatures against current Maven Central requirements; do not infer that just because local publishing succeeded, the bundle is guaranteed valid.

## 8. Testing the publication from an independent consumer project

The most valuable test is creating a separate consumer project that depends solely on the published GAV. Do not use project dependencies, composite builds, or `includeBuild` because those mechanisms can bypass the artifact's Maven metadata.

### 8.1. Gradle consumer with a file repository

In the new consumer project, declare the test repository and Maven Central to download transitive dependencies:

```groovy
repositories {
    maven {
        url = uri('../publisher/build/test-repository')
    }
    mavenCentral()
}

dependencies {
    implementation 'com.example:report-core:1.4.0-rc.1'
}
```

The path `../publisher/build/test-repository` is a relative example from the consumer project. Adjust it to point to the actual staging directory on the machine. The test repository should appear before other sources that might contain the same GAV to avoid accidentally resolving an older version.

Then run:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency report-core --configuration runtimeClasspath
./gradlew test
```

Verify that the consumer compiles when calling public APIs and runs execution paths requiring runtime dependencies. If the project supports multiple variants, test the usages matching the library's commitments.

### 8.2. Maven consumer with a file repository

In the test consumer's POM, declare the file repository and dependency:

```xml
<repositories>
  <repository>
    <id>local-staging</id>
    <url>file:///absolute/path/to/publisher/build/test-repository</url>
  </repository>
</repositories>

<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>report-core</artifactId>
    <version>1.4.0-rc.1</version>
  </dependency>
</dependencies>
```

Replace `file:///absolute/path/to/...` with the absolute path to the test repository. On Windows, use a properly escaped `file` URI; do not use a raw drive path as a Maven URL.

Run:

```bash
mvn dependency:tree
mvn test
```

A Maven consumer reads the POM; it does not fully use Gradle Module Metadata. Therefore, testing both Maven and Gradle helps catch discrepancies between the two metadata types published by the publisher.

### 8.3. Why must the consumer be independent?

An independent consumer reveals issues often hidden inside the publisher project:

- Dependencies present only on the publisher's compile/test classpath but not published.
- Missing POM or wrong scopes.
- Sources/Javadoc artifacts attached with the wrong version/classifier.
- Resources or service providers omitted from the JAR.
- Gradle metadata missing variants or attributes.
- Consumer accidentally resolving an old artifact from Maven Local or another repository.

If testing via `publishToMavenLocal`, the consumer can use `mavenLocal()` to download artifacts. However, a file-based staging repository is usually easier to control because it has a dedicated path for that exact build.

## 9. Checking clean state and avoiding stale artifacts

When publishing the same GAV repeatedly into a staging directory, old files can remain if the new publication does not generate the corresponding artifact. This misleads reviewers into thinking the new build still creates a Sources JAR or signature even when it actually does not.

To avoid this:

1. Use clear and consistent candidate versions.
2. Delete the previous run's staging directory before starting a new test.
3. Run the publish task from the right project and right publication.
4. List all files after publishing and compare against the expected list.
5. Create a fresh consumer or refresh dependency caches when re-verifying.
6. Record checksums to know the consumer used the exact inspected artifact set.

With Maven Local, do not delete the entire `~/.m2/repository` to clean up one artifact. Only operate on the exact `group/artifact/version` folder belonging to the test if needed; Maven Local may hold dependencies and artifacts for many other projects.

## 10. Deciding when to proceed to upload

Only advance a candidate to the upload step once the following criteria are met:

| Check | Pass criteria |
| --- | --- |
| GAV | Namespace, artifactId, and version match the release |
| JAR | Class/resource contents are accurate, no unintended files |
| Sources/Javadoc | All artifacts present, accurate classifier/version, and non-empty content |
| POM | Metadata and dependency scopes are accurate |
| Gradle Module Metadata | Variants, attributes, and dependency constraints are sound if published |
| Signatures | Required files have valid signatures, fingerprint verified |
| Gradle consumer | Resolves, compiles, and tests succeed from the file repository |
| Maven consumer | Resolves and tests succeed from the file repository |
| Provenance | Commit, build ID, and checksums recorded for the inspected artifact set |

A local test repository cannot verify every behavior of the Central Publisher Portal, such as namespace permissions, tokens, server-side validation, or public publish state. Those steps must be verified in the separate upload workflow after the candidate passes local checks.

## 11. Practical exercises and self-check questions

### Exercise 1 — publish to a staging repository

Create a Gradle Java library project with hypothetical GAV `com.example:report-core:1.4.0-rc.1`, configure `maven-publish`, `withSourcesJar()`, and `withJavadocJar()`. Create a file repository inside the build directory, run the corresponding publish task, and list the directory structure.

### Exercise 2 — read metadata

Open the publication's POM and `.module`. Record GAV, dependencies, scopes/variants, classifiers, and attributes. Explain the differences between Maven metadata and Gradle Module Metadata; identify one dependency needed at compile time and one needed only at runtime if present in the example.

### Exercise 3 — independent consumer

Create separate Gradle and Maven projects. Declare only the publication GAV and file repository. Run dependency tree, compile, and test. Record errors if the consumer is missing dependencies or the artifact lacks required resources.

### Exercise 4 — verify integrity

If the publication has signatures, verify `.asc` files with the public key and record the fingerprint. Generate SHA-256 for the JAR, POM, and attached archives. Describe how to cross-check checksums between the staging repository and the bundle about to be uploaded.

### Self-check questions

1. Where does `publishToMavenLocal` write artifacts and how does it differ from a file-based staging repository?
2. Why is a dedicated file repository usually more reproducible than Maven Local?
3. How does Gradle name tasks publishing to a repository?
4. What different information do the POM and `.module` provide?
5. Why should a consumer test not use a project dependency or composite build?
6. Why must the JAR, Sources JAR, and Javadoc JAR be inspected after publishing?
7. What different roles do a valid signature and a checksum play?
8. What still needs to be verified on the Central Publisher Portal even after local staging passes?

Inspecting publications in a local test repository helps publishers catch GAV, artifact, POM, Gradle metadata, and dependency bugs before uploading. When an independent consumer can resolve and use the exact set of files from a local repository, the team has stronger technical evidence to advance the candidate to the Maven Central publishing step.
