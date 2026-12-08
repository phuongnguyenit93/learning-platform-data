# Distinguishing Artifact Creation, Local Repository Installation, and Remote Publishing

In the Java build workflow, the terms *package*, *install*, and *publish/deploy* often appear close together, yet they describe different actions. A project can create a JAR file successfully without placing that file into any repository; it can install the artifact into the local Maven repository for another project on the same machine to use; or it can publish the artifact to a remote repository so teammates, CI, and other applications can download it.

These three activities should be clearly distinguished:

- **Artifact creation (package/assemble):** compiling and packaging project outputs into a JAR, WAR, ZIP, or another format.
- **Local repository installation (install to local repository):** saving the artifact along with metadata into the repository on the build machine so other builds on that machine can resolve it.
- **Remote publishing (publish/deploy):** sending the artifact and metadata to a repository server accessible by multiple machines according to granted permissions.

Overview diagram:

```text
Source code + dependencies
          |
          v
     Compile / test
          |
          v
   Create artifact
    JAR / WAR / ZIP
          |
          +--------------------+
          |                    |
          v                    v
  Local repository      Remote repository
  (Maven local)         (Nexus / Artifactory / registry)
          |                    |
          v                    v
  Builds on same       Builds on other machines,
  machine can use it   CI and consumers can use it
```

Creating a JAR file does not automatically mean the artifact has been published. `mvn install` does not upload to a server. Only `mvn deploy` performs the step of deploying the artifact to a remote repository according to the Maven configuration. In Gradle, `assemble` creates outputs, `publishToMavenLocal` places publications into the Maven local repository, and `publish...Repository` tasks send publications to declared repositories.

## 1. What Is an Artifact?

An artifact is a product generated from a project for storage, consumption, or distribution. In the Java ecosystem, common forms include:

| Artifact | Example | Purpose |
|---|---|---|
| JAR | `order-domain-2.4.0.jar` | Java library or packaged application |
| WAR | `order-web-2.4.0.war` | Web application deployed on a servlet container |
| Sources JAR | `order-domain-2.4.0-sources.jar` | Source code accompanying a library |
| Javadoc JAR | `order-domain-2.4.0-javadoc.jar` | API documentation |
| ZIP/TAR distribution | `order-service-2.4.0.zip` | Application with libraries, scripts, and sample configuration |
| Container image | `registry.example.com/order-service:2.4.0` | Application together with its runtime and filesystem image |

Artifacts can be created in the build output directory, such as `target/` with Maven or `build/libs/` with Gradle. At this stage, the file exists only in the build workspace. Another project cannot yet declare a dependency on that artifact via a shared repository if the artifact has not been installed or published to a location where the other project searches.

## 2. Creating an Artifact Is Not the Same as Installing or Publishing

Suppose a module has the coordinates:

```text
groupId:    com.example
artifactId: order-domain
version:    2.4.0
packaging:  jar
```

When packaging, the build produces the file:

```text
order-domain-2.4.0.jar
```

This file may reside in:

```text
Maven:  target/order-domain-2.4.0.jar
Gradle: build/libs/order-domain-2.4.0.jar
```

Those directories are project outputs. They are neither the Maven local repository nor a remote repository. If you merely send the JAR file path to someone else, that person can use the file manually, but the build tool will not automatically locate the artifact by dependency coordinates until the file and metadata are placed in a repository configured by the build.

### 2.1. Why Is the Distinction Necessary?

- When you only need to inspect the newly created product, reading the file in `target/` or `build/libs/` is sufficient.
- When you want another project on the same machine to use the library version under development, the local repository can be convenient.
- When you want multiple machines, CI, or development teams to use the same artifact, a remote repository is needed.
- When issuing a release, artifacts and metadata must be stored in a place with clear versioning, access control, and retention.

## 3. Maven: The `package`, `install`, and `deploy` Phases

Maven organizes builds around lifecycles. In the default lifecycle, three phases directly related to this lesson are:

| Phase | Role |
|---|---|
| `package` | Package outputs into an artifact according to the project's packaging |
| `install` | Install the artifact and metadata into the local repository |
| `deploy` | Publish the artifact and metadata to a remote repository |

Phases are ordered within the same lifecycle. When running a phase, Maven executes the preceding phases in that lifecycle.

### 3.1. `mvn package`: Only Creates the Artifact in Project Output

```bash
mvn package
```

Maven executes phases before `package`, such as validate, compile, test, and package according to the configured lifecycle/plugins. For a standard JAR project, the file is created under `target/`.

This command neither places the artifact into the Maven local repository nor sends it to a remote repository.

### 3.2. `mvn install`: Places the Artifact into the Local Repository

```bash
mvn install
```

Maven runs the phases before `install`, including package, then installs the artifact and corresponding POM into the local repository. The default location is typically:

```text
Linux/macOS: ~/.m2/repository
Windows:     %USERPROFILE%\.m2\repository
```

With the coordinates `com.example:order-domain:2.4.0`, files may be stored at:

```text
~/.m2/repository/com/example/order-domain/2.4.0/
    order-domain-2.4.0.jar
    order-domain-2.4.0.pom
```

Another project on the same machine can declare a dependency on those coordinates. Maven will search for the artifact in the local repository before needing to download from a remote repository according to resolution rules.

`install` here means installing the package into the local Maven repository. It does not install the application as a Windows service, does not copy the JAR into `/usr/bin`, and does not deploy the application to a server.

### 3.3. `mvn deploy`: Publishes to a Remote Repository

```bash
mvn deploy
```

Maven runs the phases before `deploy`, including package and install, and then the deploy plugin sends the artifact along with metadata to the configured remote repository. The remote repository is typically an organization's repository manager or a package hosting service.

Once published successfully, other machines can download the artifact by dependency coordinates if that repository is declared and the user has access permissions.

### 3.4. Direct Maven Comparison

| Command | Creates file in `target/` | Writes to `~/.m2/repository` | Uploads to remote repository |
|---|---:|---:|---:|
| `mvn package` | Yes | No | No |
| `mvn install` | Yes | Yes | No |
| `mvn deploy` | Yes | Yes (per lifecycle) | Yes |

Because Maven runs sequentially through phases, `mvn deploy` does not merely upload an existing file. It executes the lifecycle from the beginning up to the deploy phase. If CI must ensure an artifact is verified before release, configure tests/verification in the appropriate phases and grant deploy permissions only to jobs that satisfy the gates.

## 4. Maven Local Repository and Remote Repository

### 4.1. Local Repository

The local repository is the artifact store on the user's machine. By default it resides in `.m2/repository`, though it can be changed via `settings.xml`:

```xml
<settings>
  <localRepository>D:/maven-cache/repository</localRepository>
</settings>
```

The example above only illustrates a custom location. The local repository typically contains:

- Dependencies downloaded from remote repositories.
- Maven plugins and plugin dependencies.
- Artifacts installed by the user via `mvn install`.
- POMs and metadata required for resolution.

Therefore, deleting the local repository can force Maven to re-download many dependencies and cause the loss of internal artifacts that were only `install`ed on that machine.

### 4.2. Remote Repository

A remote repository is a package store accessed over the network. Examples:

- Maven Central for public libraries.
- Organization-managed Nexus or Artifactory.
- GitHub Packages or another platform's package registry.
- Internal repositories storing release and snapshot artifacts.

A remote repository can serve artifacts to many machines and many pipelines. It is the appropriate place to distribute shared artifacts without depending on a single developer's local repository.

### 4.3. Repositories Used for Reading vs. Publishing

Maven separates repositories for resolving dependencies from publishing targets:

- `<repositories>` declares sources where Maven looks for project dependencies.
- `<pluginRepositories>` declares sources where Maven looks for Maven plugins.
- `<distributionManagement>` declares the deployment target for the project's artifacts.
- `settings.xml` contains mirrors, server credentials, proxies, and user/environment-specific configuration.

Example declaration of release targets in `pom.xml`:

```xml
<distributionManagement>
  <repository>
    <id>company-releases</id>
    <url>https://repo.example.com/maven/releases</url>
  </repository>
  <snapshotRepository>
    <id>company-snapshots</id>
    <url>https://repo.example.com/maven/snapshots</url>
  </snapshotRepository>
</distributionManagement>
```

`repository` is the target for releases; `snapshotRepository` is the target for snapshots. The URLs are placeholders and must be replaced with the organization's actual endpoints.

Do not confuse `<repositories>` with `<distributionManagement>`. One section describes where to download dependencies; the other describes where to upload artifacts produced by the project.

## 5. Configuring Maven Credentials for Publishing

Maven typically matches the `id` in `distributionManagement` with the `id` in `<servers>` of `settings.xml` to locate credentials.

Example `~/.m2/settings.xml`:

```xml
<settings>
  <servers>
    <server>
      <id>company-releases</id>
      <username>${env.REPO_USERNAME}</username>
      <password>${env.REPO_PASSWORD}</password>
    </server>
    <server>
      <id>company-snapshots</id>
      <username>${env.REPO_USERNAME}</username>
      <password>${env.REPO_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

The environment variables are placeholders. In CI, supply values from the platform's secret store. Do not commit tokens/passwords into `pom.xml`, do not print secrets to logs, and do not share credentials with release deploy permissions with untrusted jobs.

Running publish:

```bash
mvn deploy
```

If you encounter 401/403, check that the `id` matches, credentials are still valid, deploy permissions are granted, and the repository URL is correct. Do not resolve permission errors by passing passwords directly on the command line or putting them in source control.

## 6. Gradle: `assemble`, `build`, and Publishing Are Different Tasks

Gradle does not use Maven lifecycle phases in the same way. With the Java plugin, common tasks include:

| Task | Role |
|---|---|
| `jar` | Creates the JAR of the main source set |
| `assemble` | Assembles the artifacts of the project |
| `check` | Runs verification tasks attached to the lifecycle |
| `build` | Aggregates verification and assembly |
| `publishToMavenLocal` | Publishes configured publications to the Maven local repository |
| `publish` | Aggregates publish tasks to declared repositories |

### 6.1. `./gradlew jar` or `assemble`: Creating Artifacts

```bash
./gradlew jar
```

The `jar` task creates a JAR in `build/libs/`. `assemble` is a lifecycle task that creates the project's artifacts, including the JAR when the Java plugin is applied.

```bash
./gradlew assemble
```

These tasks do not automatically publish artifacts to a Maven repository. Files are created in project output for inspection, testing, or consumption by other tasks.

### 6.2. `./gradlew build`: Verification Plus Assembly

```bash
./gradlew build
```

With the Java plugin, `build` depends on `check` and `assemble`. Thus, `build` typically runs tests/verifications wired into `check` and creates artifacts via `assemble`.

`build` does not mean publishing to a remote repository. If you want to publish, you must configure a publication and run the corresponding publish task.

## 7. Gradle `maven-publish`

Gradle provides the `maven-publish` plugin to define Maven publications and send artifacts to a Maven repository.

Example `build.gradle` using Groovy DSL:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example'
version = '2.4.0'

publishing {
    publications {
        create('mavenJava', MavenPublication) {
            from components.java
            artifactId = 'order-domain'
        }
    }
}
```

`from components.java` creates a publication from the Java component, including the main artifact and dependency metadata appropriate for the component. `group`, `artifactId`, and `version` form the publication coordinates.

Once configured, Gradle creates the corresponding publication tasks. You can list the tasks with:

```bash
./gradlew tasks --all
```

### 7.1. Publishing to Maven Local

```bash
./gradlew publishToMavenLocal
```

This task puts configured Maven publications into the user's local Maven repository, usually `~/.m2/repository`.

Another project can consume that artifact via `mavenLocal()` in its repositories:

```groovy
repositories {
    mavenLocal()
    mavenCentral()
}
```

Key distinction:

- `publishToMavenLocal` is the operation of **writing a publication to the local Maven repository**.
- `mavenLocal()` is the declaration to **read dependencies from the local Maven repository** when Gradle resolves dependencies.

The two serve opposite directions. `mavenLocal()` does not publish artifacts; `publishToMavenLocal` does not automatically make another project declare `mavenLocal()`.

### 7.2. Publishing to a Remote Maven Repository

Add the target repository to `publishing.repositories`:

```groovy
publishing {
    publications {
        create('mavenJava', MavenPublication) {
            from components.java
            artifactId = 'order-domain'
        }
    }

    repositories {
        maven {
            name = 'internalReleases'
            url = uri('https://repo.example.com/maven/releases')
            credentials {
                username = providers.environmentVariable('REPO_USERNAME').orNull
                password = providers.environmentVariable('REPO_PASSWORD').orNull
            }
        }
    }
}
```

The URL and environment variables are examples. Credentials must be configured according to the repository manager and organization policy.

The publish task typically has a name of the form:

```text
publishMavenJavaPublicationToInternalReleasesRepository
```

The exact name is generated from the publication name and repository name. You can run:

```bash
./gradlew tasks --all
```

to view the actual tasks. The aggregate task `publish` runs the publication tasks to configured repositories.

```bash
./gradlew publish
```

If you only want to publish to a specific repository or publication, invoke the corresponding task instead of the aggregate task.

### 7.3. `publishToMavenLocal` Does Not Require Declaring a Remote Repository

Gradle creates the `publishToMavenLocal` task from configured publications. This task does not require a remote repository in `publishing.repositories`. It uses the Maven local repository on the machine.

Conversely, remote publish tasks require a declared target repository. Without a matching repository, Gradle has nowhere to send the artifact.

## 8. Publication Metadata: POM and Gradle Module Metadata

Publishing a Java artifact typically involves more than uploading a JAR file. Consumers also need metadata to know coordinates, versions, dependencies, and the information required for resolution.

### 8.1. Maven POM

A publication POM describes:

- `groupId`, `artifactId`, `version`.
- Packaging and project metadata.
- Dependencies and scopes.
- License, developer, and SCM information if configured.
- Other information serving consumers and repositories.

Abbreviated POM example:

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>order-domain</artifactId>
  <version>2.4.0</version>
  <packaging>jar</packaging>
</project>
```

If you only copy a JAR into a directory without appropriate metadata, Maven/Gradle consumers may not resolve transitive dependencies as expected.

### 8.2. Gradle Module Metadata

Gradle can publish an additional `.module` file to describe variants, capabilities, and dependencies according to the Gradle model. POM is the standard format for the Maven ecosystem, while Gradle Module Metadata preserves richer variant-aware information.

When using `maven-publish` with a component, Gradle can publish the corresponding metadata. The repository must store metadata files alongside the artifact. Do not delete `.module` arbitrarily if Gradle consumers rely on variant information.

### 8.3. Why Metadata Matters

An artifact may run when the JAR is added manually to the classpath, yet consumer dependency resolution will still fail if:

- The POM is missing transitive dependencies.
- Scopes are declared incorrectly.
- The version or artifactId does not match the coordinates.
- The classifier/extension is incorrect.
- The publication is missing required variants or metadata.
- The repository does not store all publication files.

Therefore, verifying a publication requires checking both the JAR/WAR and the metadata, not just the binary file.

## 9. Snapshots and Releases When Installing/Publishing

Maven distinguishes release versions from snapshot versions:

| Type | Example | Characteristics |
|---|---|---|
| Release | `2.4.0` | Should be immutable after release |
| Snapshot | `2.5.0-SNAPSHOT` | Can be updated during development |

When running `mvn deploy` with a version ending in `-SNAPSHOT`, Maven uses `snapshotRepository` if configured. For release versions, Maven uses `repository`.

Gradle `maven-publish` also publishes versions according to configured coordinates. Repository managers may apply separate snapshot/release policies.

Do not overwrite a release version with new content. If code changes after `2.4.0` has been published, release a new version according to versioning policy. When using snapshots during development, understand cache policies and snapshot metadata to avoid confusing old builds with new ones.

## 10. When Is Local Install Useful?

The local repository suits single-machine development loops, especially when two projects are developed independently yet have a dependency relationship.

Example:

```text
workspace/
├── order-domain/
└── order-service/
```

A developer modifies `order-domain`, then runs:

```bash
cd order-domain
mvn install
```

The `order-service` project can declare:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>order-domain</artifactId>
  <version>2.5.0-SNAPSHOT</version>
</dependency>
```

and resolve the version installed in the local repository.

With Gradle, you can publish the library module to Maven local:

```bash
./gradlew publishToMavenLocal
```

Then the Gradle consumer declares `mavenLocal()`.

### 10.1. Limitations of the Local Repository

- It exists only on the machine of the user who installed/published the artifact.
- CI machines or other developers cannot automatically see that artifact.
- It may contain stale versions or artifacts built from uncommitted source.
- Traceability becomes difficult if multiple people use the same snapshot/local version.
- It can cause build results to differ between a personal machine and CI.

Do not use the local repository as the official distribution mechanism for the entire team. When an artifact needs to be shared, publish it to a remote repository.

### 10.2. `mavenLocal()` Can Shadow Remote Artifacts

In Gradle:

```groovy
repositories {
    mavenLocal()
    mavenCentral()
}
```

Gradle may find a module in the Maven local repository. If the local repository contains the same coordinates/version as a remote artifact, a developer may use a local build whose contents differ from the server's version. This creates the "works on my machine, fails in CI" phenomenon.

Declare `mavenLocal()` only when local experimentation is needed. For CI/release builds, use shared repositories and explicit versions to keep results consistent.

## 11. Publishing Third-Party Artifacts to the Local Repository

Sometimes you need an external JAR that is not available in configured repositories. Maven can install that file into the local repository via `install:install-file`:

```bash
mvn install:install-file \
  -Dfile=libs/vendor-sdk.jar \
  -DgroupId=com.vendor \
  -DartifactId=vendor-sdk \
  -Dversion=3.2.1 \
  -Dpackaging=jar
```

This command creates a local entry under the declared coordinates. Without providing a suitable POM, Maven does not automatically know all transitive dependencies of the JAR. Metadata/dependencies must be clearly specified.

This solves the problem only for the current machine. If the entire team needs the SDK, publish the artifact and appropriate POM to an internal remote repository through a controlled process.

Maven also has `deploy:deploy-file` to upload an existing artifact to a remote repository, though repository and metadata must be configured accurately. Do not use it to replace a tested build/release process when the artifact is a product of the project itself.

## 12. Publishing Is Not Deploying an Application to Production

In Maven, `deploy` is the phase that uploads an artifact to a remote repository. It does not mean deploying a running application to a production server.

In Gradle, `publish` likewise means sending a publication to a configured repository, not deploying a service to Kubernetes or restarting a server.

Activities to distinguish:

| Term | Meaning in Build Context |
|---|---|
| Package/assemble | Creating a JAR/WAR/distribution |
| Maven install | Installing an artifact into the local Maven repository |
| Gradle `publishToMavenLocal` | Publishing a Maven publication to the local Maven repository |
| Maven deploy / Gradle publish | Uploading packages and metadata to a remote repository |
| Application deployment | Delivering a released artifact into the application runtime environment |
| Gradle `installDist` | Creating an application distribution in a local install directory under build output; not Maven local publishing |

A pipeline may publish an artifact first, and then a separate deployment system downloads the artifact from the repository and deploys it to the runtime environment.

## 13. Verifying Artifacts After Each Step

After packaging, inspect the file in the output directory:

```bash
jar tf target/order-domain-2.4.0.jar
```

With Gradle:

```bash
jar tf build/libs/order-domain-2.4.0.jar
```

After local install, verify the coordinates in the Maven local repository:

```text
~/.m2/repository/com/example/order-domain/2.4.0/
```

After remote publishing, download the artifact from the repository using the released coordinates or consume it as a dependency in a sample consumer project to confirm repository metadata works.

### 13.1. Checksum Verification

Compute SHA-256 on the build output:

```bash
sha256sum target/order-domain-2.4.0.jar
```

After downloading from the remote repository, recompute the checksum and compare. If they differ, stop using the artifact and investigate the transfer, repository, or publishing process.

Checksums confirm that file contents have not changed relative to a recorded value; they do not by themselves prove the publisher's identity. For critical releases, combine them with signatures, provenance, and controlled publish permissions.

### 13.2. Consumer Test

A valuable way to verify a publication is to create a small consumer project that declares only the repository and a dependency on the published coordinates. Then compile/test a representative API.

A consumer test helps detect:

- POM/module metadata missing dependencies.
- The artifact missing from the expected repository.
- Wrong version or classifier.
- Insufficient repository permissions.
- Compile/runtime API incompatibility.

For shared libraries, consumer tests can run in CI before marking a release complete.

## 14. Sample Maven Release Workflow

A basic release workflow:

1. Check out the selected source revision/tag.
2. Select the JDK and Maven Wrapper version per project requirements.
3. Run tests and verifications.
4. Run `mvn clean verify` to build and verify the artifact.
5. Inspect the JAR/WAR, POM, version, and checksums.
6. Only after passing quality gates, grant publish permissions to the release job.
7. Run `mvn deploy` or publish the exact built artifact according to the pipeline mechanism.
8. Download and test the artifact from the remote repository using a consumer or verification step.
9. Record release metadata, checksums, logs, and provenance.

If the pipeline separates the build job and publish job, transfer the built artifact via CI artifact storage and publish that exact file. Avoid checking out the source again and re-packaging in the publish job if the goal is to publish the exact verified artifact.

## 15. Sample Gradle Release Workflow

With Gradle `maven-publish`:

1. Configure the publication from the appropriate component.
2. Run `check` and `build` so verification/assembly complete.
3. Inspect the archive and publication metadata.
4. Publish locally for consumer testing if needed, or publish to a staging/test repository.
5. Verify the artifact from the repository using a consumer project.
6. Publish the release to the official repository after approval.
7. Record version, checksums, and provenance.

Common commands:

```bash
# Create artifacts and run verification
./gradlew clean build

# Test publication to Maven local
./gradlew publishToMavenLocal

# Publish to configured remote repository
./gradlew publish
```

In release CI, ensure the publish task uses the verified publication and that credentials are present only in jobs authorized to publish.

## 16. Release Repositories and Snapshot Repositories

Organizations typically separate two types of repositories:

```text
Repository manager
   |
   +--> snapshots
   |      2.5.0-SNAPSHOT
   |
   +--> releases
          2.4.0
          2.4.1
```

The snapshot repository serves artifacts under active development, which can be updated according to policy. The release repository stores stable released versions and should reject overwriting the same coordinates/version.

Separating repositories helps:

- Control who can publish snapshots and who can publish releases.
- Prevent release versions from having their contents altered.
- Apply retention policies to snapshots.
- Support consumers using only releases in production.
- Separate testing workflows from official release workflows.

Do not publish production artifacts from an uncontrolled snapshot. When releasing, use an immutable version and store the exact verified artifact.

## 17. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| JAR exists in `target/` but another project cannot resolve it | Only `mvn package` was run, not installed/published | Use `mvn install` for local or `mvn deploy` for remote |
| Developer can use dependency but CI cannot find it | Artifact was only installed in the developer's `~/.m2/repository` | Publish to a shared remote repository |
| Gradle consumer does not see the newly built module | Not published or consumer has not declared `mavenLocal()` / matching remote repository | Distinguish publish tasks from repositories used for reading |
| `mvn deploy` returns 401/403 | Incorrect credentials, server id, or publish permission | Match `distributionManagement.id` with `settings.xml` server id |
| Gradle publish fails due to authentication | Incorrect credentials/provider or repository permissions | Check URL, credentials, and write permissions |
| Transitive dependencies are missing | Incomplete POM/module metadata | Check publication component and metadata |
| Personal machine uses a different JAR than CI | Local repository contains an old artifact with the same coordinates | Inspect local artifacts and use a shared repository / new version |
| Same release version has different contents | Repository allows overwriting releases | Enable immutability and release a new version |
| Confusing `installDist` with Maven install | Task name shares the word "install" but serves a different function | `installDist` creates an application distribution; Maven `install` writes to the local repository |
| Confusing publishing an artifact with deploying an application | The two steps have different goals | Separate package repository promotion from runtime deployment |
| JAR exists but consumer compilation fails | Incorrect artifact/metadata/classifier or incompatible API | Run consumer tests and inspect POM/module metadata |

## 18. Key Principles to Remember

- `package`/`assemble` creates artifacts in project outputs.
- Maven `install` writes artifacts and metadata to the local Maven repository.
- Maven `deploy` uploads artifacts and metadata to a remote repository.
- Gradle `assemble` creates outputs; `build` aggregates verification and assembly.
- Gradle `publishToMavenLocal` writes publications to the Maven local repository.
- Gradle `mavenLocal()` is a repository declaration to read artifacts from the local Maven repository.
- Gradle `publish` runs publication tasks to configured remote repositories.
- Maven `<repositories>` is used to read dependencies; `<distributionManagement>` specifies the publish target.
- Maven server credentials are matched by `id`; Gradle credentials must be supplied securely from environment/secret stores.
- Publications generally require both binary artifacts and metadata such as POM/Gradle Module Metadata.
- The local repository is convenient for single-machine testing but is not an official distribution source for the whole team.
- Release versions should be immutable; use a new version when contents change.
- Publishing packages to a repository is distinct from deploying applications to production.
- Verify artifacts using consumer tests, checksums, and access checks after publishing.

Creating an artifact, placing it into the local repository, and publishing it remotely are three steps with different purposes. Maven expresses them clearly via `package`, `install`, and `deploy`; Gradle separates `assemble`/`build`, `publishToMavenLocal`, and `publish...Repository` tasks. Understanding this boundary helps you choose the right commands for local development, internal sharing, and official releases, while avoiding mistaking a newly created JAR file for a package ready for consumers elsewhere.
