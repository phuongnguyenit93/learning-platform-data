# Stable Release Versions and In-Development Versions

A Java library or application typically goes through many changes before being released. During development, a team may need to share new builds for testing, integration, or feedback. Once released, users need a version with a clear identity that can be re-downloaded with identical contents.

Therefore, projects commonly distinguish **in-development versions** from **stable release versions**. This distinction affects how versions are assigned, how artifacts are published, how build tools resolve dependencies, and how CI/CD manages releases.

Example of a development cycle:

```text
Developing the next version
          |
          v
     1.5.0-SNAPSHOT
          |
          | Finish features, test, and approve release
          v
        1.5.0
          |
          | Start the next cycle
          v
     1.6.0-SNAPSHOT
```

`1.5.0-SNAPSHOT` denotes an in-development version that is still changing. `1.5.0` denotes a stable release version. Once `1.5.0` is released, the artifact carrying that identifier must retain the exact same content so users can reproduce builds and trust the dependency.

## 1. What Does a Version Identify?

Build tools need to know which artifact is being built and which version it belongs to. For a Java library, the identifier typically consists of three parts:

- **Group:** the owning organization or group, e.g., `com.example`.
- **Artifact:** the library or module name, e.g., `payment-core`.
- **Version:** the specific version, e.g., `1.5.0`.

In Maven, these three parts are commonly called `groupId`, `artifactId`, and `version`. In Gradle, they correspond to `group`, project/module name, and `version` when published.

A dependency can be represented as:

```text
com.example:payment-core:1.5.0
|           |             |
|           |             +-- Version
|           +---------------- Artifact
+---------------------------- Group
```

Build tools use this identifier to find artifacts in repositories, distinguish versions, and place the right JAR onto the compile/runtime classpath. When the version changes, the dependency is treated as a different identifier, and the build tool may have to resolve the corresponding artifact.

An application or library version is also distinct from build tool versions. The following values each serve their own purpose:

| Version Type | Example | Meaning |
|---|---|---|
| Application/library version | `1.5.0` | Identifies the product being built or released. |
| Gradle Wrapper version | `8.5` in `gradle-wrapper.properties` | Selects the Gradle version used to run the build. |
| JDK/toolchain version | `21` | Selects the Java toolchain used for compiling or running. |
| Plugin version | `org.springframework.boot` `3.3.x` | Selects the version of a plugin extending the build process. |

Upgrading the Gradle Wrapper or JDK does not automatically mean the application's release version has increased. Manage each type according to its purpose.

## 2. Stable Release Versions

A stable release version is a version accepted by the team for users or other systems to depend on. For example:

```text
1.0.0
1.2.3
2.0.0
```

A stable build typically has these characteristics:

- Has passed the project's verification checks and release approvals.
- Has a clear version identifier and is published to a release repository.
- Its artifact is considered immutable after release.
- Can be used as a long-term dependency in other projects.
- Can be traced back to a source commit, build process, and used dependencies.

The most important aspect is identifier stability. Once `com.example:payment-core:1.5.0` is released, you should not upload another JAR with modified contents under those exact same coordinates. A team building today and a team building next month must receive the exact same artifact when requesting the same release version.

If a bug is discovered in an already released version, fix the source code and create a new version according to the project's versioning policy, such as `1.5.1`. Overwriting an old release artifact breaks reproducibility and can leave users' caches holding different contents from the repository.

## 3. In-Development Versions

An in-development version represents source code that has not yet been finalized into a stable release. A team can build and share it multiple times within the same development cycle.

For example:

```text
1.5.0-SNAPSHOT
1.5.0-alpha.1
1.5.0-beta.2
1.5.0-rc.1
```

The version formats above are not completely synonymous:

- `1.5.0-SNAPSHOT` is typically used under Maven conventions for an actively developed snapshot build.
- `1.5.0-alpha.1` typically denotes an early experimental build.
- `1.5.0-beta.2` typically denotes a beta build, containing more features while still under verification.
- `1.5.0-rc.1` typically denotes a release candidate awaiting confirmation before release.

Suffixes like `alpha`, `beta`, and `rc` are common versioning conventions. Projects should publish their specific meanings so users know the level of readiness. An `rc` build may be considered close to release, yet it is still not a stable release.

During development, the same version line may be built repeatedly. If a repository allows updating the artifact under the same snapshot coordinates, users can receive new contents after the build tool refreshes metadata or cache timeouts expire. This is convenient for continuous integration, yet makes snapshots unsuitable as long-term stable dependencies.

## 4. Semantic Versioning Convention

A popular convention for assigning versions is Semantic Versioning (SemVer). Basic format:

```text
MAJOR.MINOR.PATCH
```

For example, `2.4.1` consists of:

- `MAJOR = 2`: incremented for changes incompatible with the public API or contract per the project's policy.
- `MINOR = 4`: incremented when adding backward-compatible functionality.
- `PATCH = 1`: incremented for backward-compatible bug fixes.

Illustration for a library with a public API:

| Change | Previous Version | Next Version |
|---|---:|---:|
| Fix a bug without changing the public API | `2.4.1` | `2.4.2` |
| Add a new method while remaining compatible | `2.4.2` | `2.5.0` |
| Remove or alter a public method signature breaking compatibility | `2.5.0` | `3.0.0` |

SemVer also supports pre-release labels:

```text
2.5.0-alpha.1
2.5.0-beta.1
2.5.0-rc.1
2.5.0
```

Under SemVer precedence rules, a release without a pre-release label has higher precedence than pre-releases sharing the same `MAJOR.MINOR.PATCH`. Within pre-release strings, identifiers are compared according to SemVer rules; for instance, `alpha` precedes `beta`, followed by `rc` when project teams follow that ordering.

SemVer describes the meaning of a version based on the public API. It does not automatically inspect source changes or choose versions for you. The development team must evaluate changes and select the appropriate version number.

### Before Version 1.0.0

In SemVer, `0.y.z` versions denote the initial development phase; the API may change. Projects should clearly state the API stability level before releasing `1.0.0`.

### Not All Tools Compare Versions Identically to SemVer

Maven and Gradle have their own mechanisms for parsing, comparing, and selecting dependency versions. Do not rely on complex custom version strings or assume every tool applies all SemVer rules identically. When predictable behavior is required, use standard version formats, explicit versions, and clear repository policies.

## 5. Maven: `SNAPSHOT` Versions and Release Versions

Maven has a well-known convention for distinguishing development builds from release builds: the `-SNAPSHOT` suffix.

Example in `pom.xml`:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>payment-core</artifactId>
    <version>1.5.0-SNAPSHOT</version>
</project>
```

Version `1.5.0-SNAPSHOT` indicates the artifact is under development. Once the release is finalized, the version is changed to:

```xml
<version>1.5.0</version>
```

### Snapshot Repositories and Release Repositories

Maven repositories can be configured to manage snapshots and releases separately. A snapshot repository accepts updatable development versions. A release repository typically accepts only release versions and forbids overwriting existing artifacts.

An illustrative `distributionManagement` configuration:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.com/maven-releases</url>
    </repository>

    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.com/maven-snapshots</url>
    </snapshotRepository>
</distributionManagement>
```

The URLs above are illustrative addresses; replace them with your organization's repositories. Credentials are typically declared in `settings.xml` with `server/id` matching `company-releases` or `company-snapshots`, without placing passwords in a committed `pom.xml`.

When running `mvn deploy`, the Maven Deploy Plugin publishes the artifact to the configured repository. For versions with the `-SNAPSHOT` suffix, Maven uses `snapshotRepository`; for release versions, Maven uses `repository`.

### Timestamped Snapshots

In remote Maven repositories, snapshots are usually stored with artifact names containing a timestamp and build number. For example, a logical version `1.5.0-SNAPSHOT` may be stored as a specific build such as:

```text
payment-core-1.5.0-20261113.061500-4.jar
```

The repository maintains metadata to map version `1.5.0-SNAPSHOT` to the latest specific snapshot according to repository rules. Users declare the dependency with the logical version `1.5.0-SNAPSHOT`; Maven consults metadata to locate the corresponding snapshot.

Timestamps allow the repository to store multiple snapshot deployments without directly overwriting the same physical file. Even so, from a user's perspective, the `1.5.0-SNAPSHOT` coordinates still represent a dependency whose contents can change over time.

### Local Install vs. Remote Deploy

These two commands serve different purposes:

```shell
mvn install
mvn deploy
```

- `mvn install` runs the lifecycle through `install` and places the artifact in the machine's local Maven repository, typically `~/.m2/repository`.
- `mvn deploy` runs through the `deploy` phase and publishes the artifact to the configured remote repository.

Installing into the local repository only allows projects on that machine to reference the artifact. It does not mean the library has been shared with teammates or CI.

## 6. Gradle: Declaring Project Versions

Gradle allows setting `group` and `version` in the build script:

```groovy
group = 'com.example'
version = '1.5.0-SNAPSHOT'
```

These values are project metadata and are used by publishing or packaging plugins and tasks. For example, a JAR created by the Java plugin usually has a name containing the project name and version:

```text
build/libs/payment-core-1.5.0-SNAPSHOT.jar
```

The exact name also depends on `archivesName`, `archiveVersion`, archive settings, and plugins.

### Parameterizing Version via Build Properties

To make changing versions in CI easier, you can read a Gradle project property:

```groovy
group = 'com.example'
version = providers.gradleProperty('releaseVersion')
    .orElse('1.5.0-SNAPSHOT')
    .get()
```

In `gradle.properties`:

```properties
releaseVersion=1.5.0-SNAPSHOT
```

Or pass the value at invocation time:

```shell
./gradlew build -PreleaseVersion=1.5.0
```

On Windows:

```powershell
.\gradlew.bat build -PreleaseVersion=1.5.0
```

If using properties by environment or CI, clearly define which version source takes precedence. Avoid having multiple files and environment variables setting different versions simultaneously without clear rules.

### Viewing the Current Version

Gradle can display project properties:

```shell
./gradlew properties
```

Look for the `group`, `name`, and `version` lines in the output. In multi-module builds, you can inspect a single project by invoking the corresponding task with its project path, or add a task that prints metadata if the project needs a version report across all modules.

## 7. Gradle and Changing Dependencies (Changing Modules)

Gradle manages a dependency cache to avoid re-downloading metadata and artifacts on every build. However, a dependency can change contents even when its version coordinates remain unchanged. This is the case for modules treated as *changing*; Maven SNAPSHOTs are recognized by Gradle as a kind of changing dependency when resolved from Maven repositories.

Example dependency:

```groovy
dependencies {
    implementation 'com.example:payment-core:1.5.0-SNAPSHOT'
}
```

If a team has just deployed a new snapshot to the repository, Gradle might still use cached metadata or artifacts for as long as the cache policy permits. Therefore, developers sometimes need to refresh dependencies to receive the new snapshot.

Run:

```shell
./gradlew build --refresh-dependencies
```

`--refresh-dependencies` instructs Gradle to refresh dependency resolution. It does not mean every file is always re-downloaded from scratch; Gradle can still verify metadata and contents to decide what needs downloading.

### Changing Cache Duration for Changing Modules

You can configure the cache duration for changing dependencies:

```groovy
configurations.configureEach {
    resolutionStrategy.cacheChangingModulesFor 0, 'seconds'
}
```

The example above tells Gradle not to retain changing module results for the normal cache duration. This can be useful during development with continuously updated snapshots, though it increases repository checks and can make builds slower or more network-dependent.

Do not indiscriminately disable caching for all dependencies in shared builds. Choose a policy suited to your development environment, CI, and repository availability.

## 8. Publishing Artifacts with Gradle

Gradle does not enforce a single release/snapshot workflow for every project. Publishing plugins and repository configurations determine where artifacts are sent. With the Maven Publish Plugin, a Java project can declare a publication as follows:

```groovy
plugins {
    id 'java'
    id 'maven-publish'
}

group = 'com.example'
version = '1.5.0-SNAPSHOT'

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }

    repositories {
        maven {
            name = 'internal'
            url = uri(
                version.toString().endsWith('SNAPSHOT')
                    ? 'https://repo.example.com/maven-snapshots'
                    : 'https://repo.example.com/maven-releases'
            )
        }
    }
}
```

The URLs are examples and should be replaced with actual repositories. The configuration above selects the publish destination based on the version suffix. The target repository must also have policies allowing snapshots or releases accordingly.

Gradle generates publish tasks based on declared publications and repositories. You can view the tasks with:

```shell
./gradlew tasks --all
```

With publication named `mavenJava` and repository named `internal`, the task typically has a name like:

```shell
./gradlew publishMavenJavaPublicationToInternalRepository
```

To publish to the local Maven repository:

```shell
./gradlew publishToMavenLocal
```

Exact task names depend on publication names, repository names, and configured plugins. Check your own project's task list before invoking them.

Repository credentials should be supplied via Gradle properties, environment variables, or CI secrets. Do not write tokens or passwords directly in build scripts or committed files.

## 9. Workflow for Transitioning from Development to Stable Release

A release workflow typically includes the following steps:

```text
Source code in development
          |
          v
Development version
          |
          v
Build + unit tests + integration tests
          |
          v
Verify artifacts and metadata
          |
          v
Finalize release version
          |
          v
Build from identified source commit
          |
          v
Publish to release repository
          |
          v
Create tag and write release notes
          |
          v
Increment version for the next cycle
```

Exact steps vary by organization workflow, but you should ensure:

1. **Choose the version before building the release:** versions in source, manifest, POM, and artifacts must be consistent.
2. **Identify the source commit:** artifacts can be traced back to the commit that produced them.
3. **Run mandatory checks:** tests, compatibility checks, security checks, or project approval steps.
4. **Verify artifacts:** confirm name, version, manifest, dependency metadata, and package contents.
5. **Publish once to the release repository:** the repository should reject overwriting an existing release version.
6. **Tag and write release notes:** help the team and users find the source, changes, and artifacts.
7. **Move to the next development version:** for example, after `1.5.0`, begin `1.6.0-SNAPSHOT` according to plan.

With Maven, a release workflow might change `1.5.0-SNAPSHOT` to `1.5.0`, deploy the release, and then update the POM to `1.6.0-SNAPSHOT`. You can use the Maven Release Plugin or a custom CI pipeline to automate this, while understanding the changes the plugin makes to SCM and POMs.

With Gradle, teams can pass `releaseVersion` from the pipeline, produce artifacts from a specific commit/tag, and publish to the release repository. After releasing, update the next development version in source or pipeline version configuration.

## 10. Why Should You Not Overwrite a Release Version?

Suppose two builds produce:

```text
com.example:payment-core:1.5.0
```

The first contains content A. Later, someone uploads content B under the same group, artifact, and version. From that point on, the same dependency declaration can produce different results depending on the repository, cache, or build timing.

Potential consequences include:

- Builds are no longer reproducible from the same source declarations.
- Developer machines and CI can hold two different contents in their caches.
- SBOMs, vulnerability scans, and release reports no longer point to a single artifact.
- Users cannot be certain which JAR was tested or deployed.
- Rollbacks become difficult because the old version no longer represents the same content.

Therefore, release repositories typically enforce an immutability policy: existing release coordinates cannot be overwritten. If you need to re-release after a bug fix, bump the version, such as `1.5.1`, and document the changes clearly.

Snapshot repositories can allow updates to the same logical version because snapshots exist to serve ongoing development. Even so, CI should still record timestamps, build numbers, commit SHAs, or checksums to know exactly which snapshot build was tested.

## 11. Impact on Dependencies and Build Reproducibility

When a project depends on another library, the declared version determines which artifact the build tool needs to resolve.

### Using Specific Versions for Stable Dependencies

Gradle example:

```groovy
dependencies {
    implementation 'com.example:payment-core:1.5.0'
}
```

Maven example:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>payment-core</artifactId>
    <version>1.5.0</version>
</dependency>
```

Declaring a specific version gives the dependency a clear identity. To make builds even more reproducible, you also need to manage repositories, metadata, transitive dependencies, plugins, JDKs, and other inputs.

### Avoiding Dynamic Versions in Builds Requiring Reproducibility

Gradle example:

```groovy
dependencies {
    implementation 'com.example:payment-core:1.+'
}
```

`1.+` is a dynamic version: Gradle can pick a newer matching version depending on repository metadata and cache policies. A build run today and one run tomorrow can pick different versions even though the project's source code has not changed.

Forms such as `latest.release`, Maven version ranges, or similar wildcards can also cause resolution results to change over time. They can be useful in controlled dependency update workflows, but are unsuitable when you want every build to automatically select the exact same dependency.

### Dependency Locking

Gradle supports dependency locking to record resolved versions for configurations where locking is enabled. For example:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

After configuring locking, the project can write lock state using tasks/invocations appropriate for the Gradle version in use. Lock files keep selected versions stable across builds. They do not turn a snapshot into an immutable artifact; if the same snapshot version changes contents, cache and repository management remain crucial.

Maven also has mechanisms to manage dependencies via exact versions, dependency management, and plugins supporting locking/flattening according to project needs. The core requirement is having a clear policy on which versions may change and how they are updated.

## 12. Distinguishing Common Version Forms

| Version Type | Example | Common Purpose | Characteristics |
|---|---|---|---|
| Stable release | `1.5.0` | Official release | Artifact should be immutable. |
| Patch release | `1.5.1` | Backward-compatible bug fix | A new release with a new identifier. |
| Minor release | `1.6.0` | Backward-compatible feature addition | A new release with a new identifier. |
| Major release | `2.0.0` | Incompatible changes | May require migration. |
| Maven snapshot | `1.6.0-SNAPSHOT` | Continuous development build | Can be updated. |
| Alpha | `1.6.0-alpha.1` | Early testing | Pre-release, unstable. |
| Beta | `1.6.0-beta.1` | Broader testing | Pre-release, still subject to change. |
| Release candidate | `1.6.0-rc.1` | Release candidate | Awaiting confirmation before stable release. |

Do not use these labels arbitrarily. Agree on a project policy: which versions go to the snapshot repository, which versions may be published as releases, who approves them, and when a candidate transitions to stable.

## 13. Common Errors and Misunderstandings

| Symptom or Misunderstanding | Cause | How to Handle |
|---|---|---|
| Deployed a new snapshot, yet Gradle still uses old content | Metadata or artifact remains in cache per changing module policy. | Use `--refresh-dependencies`, check repository metadata and cache policy. |
| `mvn deploy` cannot find repository | `distributionManagement` not configured or configuration profile not activated. | Check `pom.xml`, active profiles, and repository IDs. |
| Maven deploy fails authentication | `server/id` in `settings.xml` does not match repository ID or credentials are wrong. | Check login configuration outside the POM and account permissions. |
| Gradle publish lacks expected task | `maven-publish` not applied, or publication/repository not declared. | Check plugins and task list with `tasks --all`. |
| Release repository rejects publish | Version already exists or repository forbids overwrites. | Increment version and create a new release per policy. |
| Two machines build the same version yet get different JARs | Release version was overwritten, snapshot changed, or build inputs differ. | Check checksums, commits, caches, and immutability policies. |
| Version in JAR filename differs from expected version | Project version, archive version, or plugin config set in multiple places. | Check `group`, `version`, archive tasks, and publication metadata. |
| Bumped Gradle version but artifact version stayed the same | Confusing build tool version with application version. | Manage wrapper/toolchain and project version independently. |
| Using `1.+` causes build to pick unexpected newer version | Dynamic version resolved based on metadata and cache. | Use specific versions or dependency locking. |

## 14. Pre-Publish Version Verification Workflow

Before publishing an artifact, confirm these items in the project's development workflow:

1. `group`, `artifact`, and `version` match the module to release.
2. Version is snapshot/prerelease or stable matching the state of the source.
3. Versions in POM, publication metadata, archive name, and manifest information are consistent.
4. The release version has not already been used in the target repository.
5. The build was created from an identified commit and mandatory checks passed.
6. Dependency versions are resolved according to agreed policy.
7. The artifact can be re-downloaded and checksums are stored if required by policy.
8. Credentials are supplied from environment/secrets and are not in the repository.
9. Release notes, tags, and traceability information are updated.
10. The next development version is prepared after the release completes.

This is an operational process that should be automated appropriately for the project. Simply changing the string `1.5.0-SNAPSHOT` to `1.5.0` is not enough to guarantee the artifact was tested, published to the right repository, and not overwritten.

## 15. Hands-On Exercise

Practice on a small Java library that can be packaged as a JAR:

1. Set the project's `group` and `version`, e.g., `com.example` and `1.5.0-SNAPSHOT`.
2. Run a build and observe how the version appears in the JAR filename or artifact metadata.
3. Create a dependency with version `1.5.0-SNAPSHOT` in a test project and identify which repository the build tool uses to resolve it.
4. With Maven, configure separate snapshot and release repositories using test URLs or suitable local repositories.
5. Run `mvn install` and observe the artifact placed in the local repository. Contrast that result with `mvn deploy` to a remote repository.
6. With Gradle, apply the Maven Publish Plugin, declare a publication from the Java component, and inspect the generated publish tasks.
7. Try changing the version to `1.5.0`, build the artifact, and verify the release identity.
8. Try using `1.5.0-rc.1` and `1.5.0`, and explain the pre-release meaning according to the project's chosen versioning convention.
9. Change the content and rebuild under the same snapshot version. Observe the effect of caching and try `--refresh-dependencies` in the consuming project.
10. Write a release procedure for the library: lock the commit, choose the version, run tests, publish, tag the source, and increment the next development version.

After this exercise, you should be able to distinguish stable versions from development versions, understand the meaning of `-SNAPSHOT`, see how SemVer communicates API change magnitude, distinguish local install from remote deploy, and explain why release artifacts must be immutable. This is the foundation for managing dependencies and releasing Java libraries in a traceable, controlled, and reproducible way.
