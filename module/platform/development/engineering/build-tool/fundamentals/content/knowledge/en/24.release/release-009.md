# Distinguishing Library Publishing from Application Deployment

A Java project can produce a JAR, a ZIP distribution, or a container image, yet producing an artifact does not dictate how it will be used after the build. A library is published for other projects to declare and consume; an application is deployed to an environment to execute and serve users or other systems. Both activities may share build tools and repositories, yet they have different goals, metadata, versioning, distribution mechanisms, and operational responsibilities.

**Library release** produces a component that consumers can integrate into their dependency graph. Consumers need artifact coordinates, version, public API, transitive dependencies, variants, and compatibility terms.

**Application deployment** delivers an executable program into a specific environment. The deployment unit may be an executable JAR, application distribution, container image, or platform-specific package. That environment requires a runtime, configuration, secrets, access rights, resources, and update/rollback procedures.

Distinguishing the two activities helps teams choose the right Gradle/Maven tasks, repositories, versioning rules, and release pipelines. A library JAR can be published to a Maven repository without needing to run directly. An application JAR can also be stored in an artifact repository, yet storing the artifact does not mean the application has been deployed and is serving traffic.

## 1. Two Different Goals

| Aspect | Library release | Application deployment |
|---|---|---|
| Recipient / audience | Developers, consumer project builds, or dependent systems | Runtime environment, servers, container platforms, or operators |
| Goal | Provide reusable API/implementation | Launch a program to perform functionality |
| Common artifacts | Library JAR, POM, Gradle Module Metadata, sources/Javadoc JARs, signatures, and checksums | Executable JAR, distribution ZIP/TAR, container image, installer package |
| Key metadata | Coordinates, version, dependency graph, variants, API/ABI, license | Entry point, runtime requirements, config, ports, health checks, resources, and deployment manifests |
| Versioning | Communicates level of contract and compatibility changes | Identifies the deployed application release or image |
| Distribution target | Maven-compatible repository, artifact registry | Registry, server, container registry, package store, or deployment platform |
| Primary verification | Can consumers resolve and properly use the API/dependencies? | Does the application start, function, and satisfy operational requirements? |
| Updates | Consumers bump dependency versions and rebuild | Replace the application version in the target environment |
| Rollback | Consumers revert to a prior library version in their dependency graph | Redeploy the prior application image/package/version |

High-level flow:

~~~text
                 Source code
                      |
                      v
                    Build
                      |
             +--------+--------+
             |                 |
             v                 v
       Library artifact   Application artifact
             |                 |
             v                 v
      Publish to repo     Package for runtime
             |                 |
             v                 v
      Consumer resolves   Deploy to environment
      dependency          and starts application
             |                 |
             v                 v
      Consumer compiles   Monitor / update / rollback
      and runs
~~~

Build is the step that produces output. Publish is the step that places artifacts and metadata where consumers can retrieve them. Deploy is the step that places an application into a runtime environment and activates it per operational procedures. Steps may live in the same CI pipeline, yet should never be treated as a single action.

## 2. Releasing a Library Means Publishing a Contract

### 2.1. Libraries Provide Components for Consumers

A library typically exposes one or more public packages, for example:

~~~java
package com.example.money;

import java.math.BigDecimal;

public final class Money {
    private final BigDecimal amount;
    private final String currency;

    public Money(BigDecimal amount, String currency) {
        this.amount = amount;
        this.currency = currency;
    }

    public BigDecimal amount() {
        return amount;
    }

    public String currency() {
        return currency;
    }
}
~~~

Consumers declare a dependency on the artifact containing the `Money` class, then import and use the API. Consumers do not need to run the library as an independent process.

A library release must therefore care about:

- Stable artifact name and coordinates.
- Versions meaningful for compatibility.
- Public APIs and changes that may impact consumers.
- Accurately published transitive dependencies.
- Variants suited for compile/runtime or platforms.
- Sufficient metadata for build tools to resolve the artifact.
- Licenses, origin, signatures, and checksums per release policy.
- Documentation and examples for consumer integration.

### 2.2. Maven Coordinates Identify Artifacts

Maven artifacts are typically identified by `groupId`, `artifactId`, `version`, `packaging`/`type`, and `classifier` if any. Example:

~~~text
com.example.platform:money-core:2.4.1
~~~

Maven consumer declares:

~~~xml
<dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>money-core</artifactId>
    <version>2.4.1</version>
</dependency>
~~~

Gradle consumer declares:

~~~kotlin
dependencies {
    implementation("com.example.platform:money-core:2.4.1")
}
~~~

Coordinates must remain stable, and contents of an already-released version must not change. Once `2.4.1` has been downloaded by consumers, overwriting the repository file with different contents can cause two builds declaring `2.4.1` to receive different bytecode. That breaks reproducibility and makes bug investigation very hard.

### 2.3. Metadata Matters Beyond the JAR File

A library release generally needs metadata alongside the JAR:

- Maven POM describes coordinates, dependencies, scopes, packaging, and project info.
- Gradle Module Metadata can describe variants, capabilities, and richer dependency details for Gradle consumers.
- Sources JAR helps consumers read sources during debugging or lets IDEs display implementations.
- Javadoc JAR provides API documentation.
- Checksums and signatures support integrity and publisher verification.
- Licenses/notices and release notes help consumers assess usage rights and changes.

If you merely copy a JAR into a directory without publishing metadata, consumers may have to manage transitive dependencies and versions manually. Publishing in the proper repository format enables build tools to resolve the graph automatically.

## 3. Library Versioning and Compatibility

### 3.1. Version Is Part of the Contract

Libraries commonly use semantic versioning or an equivalent versioning policy. In the form `MAJOR.MINOR.PATCH`:

- MAJOR: incompatible changes for consumers per the published contract.
- MINOR: backward-compatible feature additions.
- PATCH: backward-compatible bug fixes without intentionally altering the API contract.

For example, `2.4.1` to `2.4.2` is usually a bug fix; `2.4.1` to `2.5.0` is usually a compatible feature addition; `2.4.1` to `3.0.0` may include breaking changes.

Semantic versioning works only when the team clearly defines its public API and follows the policy. Never bump PATCH for a change that breaks consumer compilation. Nor should you bump MINOR when removing a public method unless a different compatibility convention was explicitly published.

### 3.2. API Compatibility and Binary Compatibility

A change can affect consumers in several ways:

- Source compatibility: does consumer source code still compile?
- Binary compatibility: does previously compiled consumer bytecode still link and execute?
- Behavioral compatibility: does behavior still conform to the contract?
- Serialization/data compatibility: can data written by an older version be read by the new version?
- Runtime compatibility: does the library still support published Java runtimes and dependency versions?

For instance, renaming a public method can break consumer source compilation. Removing a method or changing a signature can cause existing bytecode to fail with `NoSuchMethodError`. Altering null handling or rounding can preserve compile/binary compatibility while breaking behavioral compatibility.

### 3.3. Deprecation Before Removing APIs

For libraries with multiple consumers, follow a staged path:

1. Introduce the new API.
2. Mark the old API deprecated and explain how to migrate.
3. Provide release notes and migration guides.
4. Give consumers sufficient transition time per support policy.
5. Remove the old API only in a release whose version level reflects a breaking change.

Example:

~~~java
public class MoneyFormatter {
    @Deprecated
    public String formatLegacy(Money money) {
        return format(money);
    }

    public String format(Money money) {
        return money.amount() + " " + money.currency();
    }
}
~~~

In real code, add Javadoc pointing to the replacement API. Version levels and removal timing must adhere to the library's policy.

### 3.4. Versioning Does Not Automatically Guarantee Compatibility

Two artifacts sharing the same major version are not automatically compatible if the team does not control APIs, dependencies, or behavior. Use API compatibility checkers, binary compatibility validators, compile tests with sample consumers, and integration tests to catch unintended changes.

For public libraries, a sample consumer or compatibility test is often more informative than running unit tests inside the library alone. Unit tests validate the implementation; consumer tests validate that the published artifact can be used as recipients expect.

## 4. Dependency Metadata and API Boundaries

### 4.1. Transitive Dependencies

Suppose the `money-core` library uses `slf4j-api`. Consumers declare `money-core`, and the build tool needs to know which dependencies must sit on the classpath.

If library metadata publishes dependencies accurately, consumers can resolve transitive dependencies. If only the JAR is released without POM/Module Metadata, consumers may lack libraries at compile or runtime.

The Gradle Java Library plugin distinguishes dependencies exposed through the API from internal implementation dependencies. Example:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    api("com.example.platform:money-types:1.3.0")
    implementation("org.slf4j:slf4j-api:2.0.13")
}
~~~

If types from `money-types` appear in the library's public API, `api` may be appropriate. If SLF4J is used only inside the implementation, `implementation` prevents that dependency from becoming part of the consumer's compile API.

In Maven, scopes and `dependencyManagement` likewise shape the metadata consumers receive. Select scopes based on how the library uses the dependency and how consumers need to see it.

### 4.2. Optional Dependencies and Exclusions

Not every library dependency needs to propagate automatically to consumers. Optional integrations can be published as optional or placed in separate modules/artifacts. Consumers add the integration only when needed.

Exclusions can suppress a transitive dependency, though using them broadly can leave consumers missing classes or receiving incompatible graphs. Libraries should publish an intentional dependency graph and verify it with an independent consumer project.

### 4.3. Platforms and BOMs

If multiple libraries share a release train, a BOM/platform can be released so consumers align versions. For instance, a platform can manage versions of `money-core`, `money-format`, and `money-jdbc`.

Maven consumers import the BOM inside `dependencyManagement`; Gradle consumers can use a `platform` dependency. A BOM does not force every library onto the classpath; consumers still declare the modules they need.

## 5. Snapshot, Pre-release, and Release Versions

### 5.1. Snapshots Represent Development State

In Maven, versions with a `SNAPSHOT` suffix such as `2.5.0-SNAPSHOT` typically represent mutable development state rather than an immutable release. Snapshot repositories can update artifacts over time, with metadata pointing to specific timestamped snapshots.

Snapshots help teams coordinate across modules prior to official release, yet should not serve as long-term production dependencies when reproducible builds are required. A build run today and tomorrow may resolve different snapshots.

Gradle lacks a special built-in `SNAPSHOT` version type in core like Maven, though organizations can use naming conventions, repository policies, and dynamic/changing module semantics for development artifacts. Understand cache and refresh behavior of your build tool.

### 5.2. Release Versions Should Be Immutable

Once a release version is published, never overwrite the same coordinates with new contents. When bug fixes are needed, publish the next version. This enables consumers to reproduce builds, maintain consistent caches, preserve stable checksums/provenance, and trace artifacts in production.

### 5.3. Pre-releases

Alpha, beta, milestone, or release candidate versions allow consumers to test early. Version conventions must be clear, and repositories should separate access/pre-releases from stable releases. Ensure pre-releases are not accidentally picked up in production merely due to version ranges or dependency resolution.

## 6. Publishing Libraries with Gradle

### 6.1. Configuring the Maven Publish Plugin

The Gradle Maven Publish Plugin creates publications from project components. Example:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example.platform"
version = "2.4.1"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "money-core"
        }
    }

    repositories {
        maven {
            name = "internalReleases"
            url = uri("https://repo.example.com/releases")
            credentials {
                username = providers.gradleProperty("repoUser").orNull
                password = providers.gradleProperty("repoPassword").orNull
            }
        }
    }
}
~~~

In this example:

- `java-library` creates the Java library component.
- `maven-publish` enables publishing Maven-compatible publications.
- `group`, `version`, and `artifactId` establish coordinates.
- `from(components["java"])` places the Java component into the publication.
- `withSourcesJar()` and `withJavadocJar()` create supplementary artifacts if required by release policy.
- Repositories under `publishing` are publish targets; they differ from repositories used to resolve dependencies.

Credentials are read from Gradle properties for illustration. In real environments, supply secrets from CI secret stores or secure credential mechanisms; never commit usernames/passwords into build files or shared `gradle.properties`.

### 6.2. Publish Tasks

Gradle creates tasks per publication and repository, e.g.:

~~~bash
./gradlew tasks --all
./gradlew publishToMavenLocal
./gradlew publish
~~~

`publishToMavenLocal` places publications into the user's local Maven repository for integration testing. It does not prove the artifact was published to a shared repository.

`publish` executes configured publish tasks to declared repositories. In CI, verify credentials, URLs, versions, and branch/tag policies before running this task.

### 6.3. Inspecting Publications Before Publishing

You can inspect:

- JAR contains the right classes/resources.
- POM and Gradle Module Metadata describe accurate coordinates/dependencies.
- Sources/Javadoc artifacts are present if required.
- Version is not an already-existing release.
- Public API has no unintended changes.
- Dependency graph matches consumer expectations.
- Checksums/signatures are generated per repository policy.

Use `jar tf` to inspect JAR contents and check generated POM/Module Metadata in publication staging/build outputs or local repositories. Do not rely solely on the publish task exiting cleanly.

### 6.4. Testing with an Independent Consumer

A valuable check is creating a small project without direct project dependencies that instead resolves the exact coordinates from a local or staging repository.

A consumer test can:

1. Declare dependency by coordinates.
2. Resolve compile/runtime classpaths.
3. Compile code exercising the public API.
4. Run tests or a small smoke test.
5. Inspect transitive dependencies and selected versions.

This confirms the published artifact and its metadata can be used standalone. Using only project dependencies inside a multi-project build can mask publication metadata defects.

## 7. Publishing Libraries with Maven

### 7.1. POM Describes the Artifact

A Maven library typically has packaging `jar` and coordinates:

~~~xml
<groupId>com.example.platform</groupId>
<artifactId>money-core</artifactId>
<version>2.4.1</version>
<packaging>jar</packaging>
~~~

The POM can declare dependencies, properties, licenses, developers, SCM, issue management, and other fields depending on repository/organization requirements.

Dependency example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.13</version>
    </dependency>
</dependencies>
~~~

Maven places appropriate dependency metadata into the released POM so consumers can resolve transitive dependencies by scope.

### 7.2. Target Repository via `distributionManagement`

The POM can declare publish repositories:

~~~xml
<distributionManagement>
    <repository>
        <id>internal-releases</id>
        <url>https://repo.example.com/releases</url>
    </repository>
    <snapshotRepository>
        <id>internal-snapshots</id>
        <url>https://repo.example.com/snapshots</url>
    </snapshotRepository>
</distributionManagement>
~~~

Repository IDs map to credentials in user/CI `settings.xml`; never place secrets directly in the POM.

Example `settings.xml`:

~~~xml
<settings>
    <servers>
        <server>
            <id>internal-releases</id>
            <username>CI_USER</username>
            <password>INJECTED_SECRET</password>
        </server>
    </servers>
</settings>
~~~

Values in the example are placeholders. CI should generate appropriate settings from a secret store or use an organization-supported credential mechanism.

### 7.3. Publishing via the `deploy` Lifecycle

Run:

~~~bash
./mvnw deploy
~~~

Maven executes preceding phases in the default lifecycle, including compile, test, package, verify, and deploy per plugin bindings/configuration. Thus, `deploy` both builds/tests and uploads artifacts and metadata to the repository.

If you only want to create a local artifact for inspection, use `package` or `install` as appropriate. `install` places the artifact into the local Maven repository; `deploy` sends the artifact to the configured remote repository. The two steps are not the same.

### 7.4. Distinguishing Local Install from Remote Deploy

| Command | Target | Consumers |
|---|---|---|
| `mvnw package` | Project's `target` directory | Builder inspecting artifact locally |
| `mvnw install` | User's local Maven repository | Project builds on the same machine |
| `mvnw deploy` | Remote repository in `distributionManagement` or deploy config | Consumers granted access |

Do not treat local install as proof a release was published. Other machines cannot automatically see artifacts inside your local Maven repository.

## 8. Application Deployment Means Putting Artifacts into a Runtime Environment

### 8.1. Applications Have Entry Points and Runtime Contracts

A Java application normally has a main class or a framework-provided launcher. Example:

~~~java
package com.example.order;

public class OrderApplication {
    public static void main(String[] args) {
        System.out.println("Order service starting");
    }
}
~~~

To deploy, you need to know launch commands and JVM flags, Java runtime version, runtime dependencies, resources, ports/protocols, network access, environment configuration, secrets, permissions, health checks, logging, metrics, shutdown behavior, and CPU/RAM resources. Having only a JAR does not guarantee those requirements are met.

### 8.2. Types of Application Artifacts

| Form | Characteristics | When Appropriate |
|---|---|---|
| Thin executable JAR | Application JAR with dependencies supplied externally | Simple apps or distributions with a `lib/` folder and scripts |
| Fat/uber JAR | Bundles dependencies into one archive | Single-file deployment where plugins handle resources/metadata properly |
| Framework executable JAR | Archive with framework-defined launcher and layout | Apps built on frameworks supporting this packaging style |
| Application distribution | JARs, dependencies, and scripts in ZIP/TAR | Needs JVM options, launch scripts, multiple runtime files |
| Container image | App paired with runtime/base image and required files | Deploying to container platforms or orchestrators |
| Native image/package | Tool/framework-specific executable or package | When specific native/runtime tradeoffs have been evaluated |

No single format fits every application. Choice depends on the operational platform, runtime management, scaling needs, startup characteristics, observability, and update workflows.

### 8.3. Application Distributions with Gradle

The Gradle Application plugin creates a distribution containing the application JAR, runtime dependencies, and launch scripts:

~~~kotlin
plugins {
    id("application")
}

application {
    mainClass.set("com.example.order.OrderApplication")
}
~~~

Run the application during build:

~~~bash
./gradlew run
~~~

Create distributions:

~~~bash
./gradlew installDist
./gradlew distZip
./gradlew distTar
~~~

A distribution typically has a `bin` directory with scripts and a `lib` directory with JARs. Scripts set up the classpath and invoke the main class. Distribution artifacts can be uploaded as build artifacts or fed into packaging/deployment pipelines.

### 8.4. An Executable JAR Does Not Mean Deployed

A JAR with `Main-Class` can run via `java -jar` if runtime dependencies are supplied. However, it is not deployed merely because a test run succeeded on a developer machine.

Deployment also requires placing the artifact in the target environment, supplying configuration, secrets, network policies, permissions, resources, and monitoring. An application that runs in a local terminal can fail in a container if certificates, timezone, filesystem permissions, or environment variables are missing.

## 9. Environment-Specific Application Configuration

### 9.1. Do Not Hard-Code Production Config into Artifacts

A single artifact should work across multiple environments when designed properly. Environment-varying configuration such as database URLs, endpoints, feature flags, and log levels are normally supplied externally.

For instance, the application can read environment variables:

~~~java
String databaseUrl = System.getenv("DATABASE_URL");
String portValue = System.getenv().getOrDefault("PORT", "8080");
~~~

Or use system properties:

~~~bash
java -Dapp.environment=staging -jar order-service.jar
~~~

Exact configuration depends on the framework, yet the general principle is separating code/artifacts from mutable environment values.

### 9.2. Secrets Must Be Supplied Securely

Never put production passwords, tokens, private keys, or credentials inside source code, JARs, Version Catalogs/POMs, committed properties files, public Docker image layers, or build logs.

Use a secret manager, CI/CD secret store, or the deployment platform's credential injection. Scope each secret tightly and avoid printing values to logs.

### 9.3. Default Config and External Config

Default properties can be packaged inside resources while allowing external configuration to override them. Precedence order must be clearly defined so operators know which value wins across multiple sources. Avoid reading identical keys from ambiguous precedence orders.

### 9.4. One Artifact, Multiple Environments

A well-designed pipeline builds the artifact once from a verified source revision, then promotes that same artifact through dev/test/staging/production with environment-specific configs. This reduces the risk of environments running different binaries caused by rebuilding with different properties.

If a build must produce distinct per-environment artifacts, document why and preserve matching metadata/provenance. Do not default to rebuilding for production when the goal is promoting a single tested artifact.

## 10. Container Images and Application Deployment

### 10.1. Container Images Package the Runtime Contract

A container image typically holds the application, runtime or base image, system libraries, and startup command. Simple Dockerfile example:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/order-service.jar app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

This example illustrates an image with JRE 21 and the application JAR. In production, pin base images by digest or an appropriate version policy, scan images, run as a least-privilege user, manage certificates/timezones, and never bake secrets into images.

### 10.2. Building an Image and Deploying an Image Are Two Steps

- Build image: create container image from JAR, base image, and filesystem layers.
- Push image: upload image to a container registry.
- Deploy image: configure the platform to run the image, replica counts, resource limits, networking, secrets, and health checks.
- Rollout: replace running workloads with the new version using the selected strategy.

A successful image push does not mean the workload deployed cleanly. Deployments can be rejected, containers can crash, health checks can fail, or dependent services can be unreachable.

### 10.3. Image Tags and Immutability

Tags like `latest` or `staging` can be moved to point to different digests over time. For traceable releases, record image digests and use immutable identifiers when promoting/rolling back.

~~~text
registry.example.com/order-service:2.4.1
registry.example.com/order-service@sha256:...
~~~

Tags are convenient for humans; digests uniquely identify image contents. Specific policies depend on the registry and deployment platform.

## 11. Publishing Application Artifacts and Deploying Can Be Decoupled

Applications can also be stored in an artifact repository. For example, CI uploads an executable JAR or distribution ZIP to a repository for a deployment job to retrieve. Publishing here is storing and distributing the file; deployment is installing/updating the runtime.

~~~text
Commit / Tag
     |
     v
Compile + Test
     |
     v
Package application
     |
     v
Publish artifact to repository
     |
     v
Deploy to test environment
     |
     v
Smoke / integration checks
     |
     v
Promote same artifact to production
     |
     v
Monitor / rollback if required
~~~

For a library, publishing to a repository makes a new version available to consumers. For an application, uploading the artifact is one stage in the delivery chain; an additional step must place it into the runtime environment.

## 12. Application Versioning and Release Strategies

### 12.1. Application Version

Applications also need versions for release traceability. Versions can follow semantic versioning, calendar versioning, or internal policy. Beyond the display version, a release should record Git commit/tag, build run ID, artifact checksums, dependency lock/graph, build tool and JDK versions, image digest if applicable, and related schema/migration versions.

This record reveals the exact code and dependencies running in production.

### 12.2. Library Versions and Application Versions Can Be Independent

An application may depend on `money-core` `2.4.1` while carrying its own version `7.8.0`. When `money-core` `2.4.2` is released, the application does not automatically change its dependency version until its build is updated and released through the application's workflow.

Conversely, an application release can change application code without releasing any new library. The two release cycles serve different consumers.

### 12.3. Release Candidates and Promotion

An application release candidate can deploy to staging, pass smoke/integration checks, and then promote the exact same artifact/image digest to production. Rebuilding in each environment risks producing differing artifacts due to dependencies, timestamps, configuration filtering, or build environment differences.

For libraries, release candidates can publish to a staging repository for consumer testing first. Once verified, the artifact is promoted or published to the immutable release repository.

## 13. Release Repositories and Deployment Environments

| Storage/Platform | Role | Users |
|---|---|---|
| Maven repository | Stores JARs/POMs and metadata by coordinates | Maven/Gradle consumers |
| Gradle-compatible repository | Stores modules, metadata, and variants | Gradle consumers |
| General artifact registry | Stores build outputs, ZIP/TAR, packages, or release assets | CI/CD and operators |
| Container registry | Stores container images by tag/digest | Container runtimes/orchestrators |
| Deployment platform | Stores workload/configuration state and manages rollouts | Runtime/operators |

One repository service can host multiple artifact types, yet policies must separate snapshots/releases, read/write rights, and retention. Do not grant publish rights to every developer if the organization requires controlled production releases.

## 14. Gradle: Separating Publishing from Application Distribution

### 14.1. Library Project

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example.platform"
version = "2.4.1"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("library") {
            from(components["java"])
            artifactId = "money-core"
        }
    }

    repositories {
        maven {
            name = "staging"
            url = uri("https://repo.example.com/staging")
        }
    }
}
~~~

The `publish` task creates a publication for consumers. There is no need to configure a main class if the artifact is strictly a library.

### 14.2. Application Project

~~~kotlin
plugins {
    id("application")
}

group = "com.example.apps"
version = "7.8.0"

application {
    mainClass.set("com.example.order.OrderApplication")
}
~~~

The Application plugin supports `run` and distribution creation. Example:

~~~bash
./gradlew run
./gradlew installDist
./gradlew distZip
~~~

If the organization wants to archive the ZIP distribution in an artifact repository, pipelines can upload the distribution output or configure an appropriate publication. However, deployment still requires delivering the distribution to the runtime environment, configuring it, and starting the application.

### 14.3. Do Not Use One Publication Pattern Without Identifying Consumers

Gradle Maven Publish can publish both library and application artifacts. Simply because the plugin permits publishing does not mean an artifact suits consumption as a library dependency. Decide whether consumers expect an API component or a deployable package with an entry point and runtime dependencies.

## 15. Maven: Separating Artifact Install/Deploy from Application Deployment

### 15.1. Library

For a library project, the POM describes coordinates and dependencies. Run:

~~~bash
./mvnw verify
./mvnw deploy
~~~

`verify` checks the artifact across configured phases; `deploy` uploads artifacts and metadata to the target repository.

### 15.2. Application

A Maven application can build an executable JAR or distribution via appropriate plugins. After packaging, CI can store the JAR/ZIP as an artifact and hand it off to a deployment job.

~~~bash
./mvnw package
~~~

This command creates the package per project configuration; it does not install the application to production. Deployment may be performed by container pipelines, scripts, Ansible, Kubernetes, service managers, or other platforms.

### 15.3. Maven `deploy` Does Not Mean Application Deployment

The Maven `deploy` phase means uploading Maven project artifacts to a configured remote repository. It does not mean connecting to production servers, restarting services, or updating workloads. The phase name easily causes confusion if build lifecycles are not distinguished from application operations.

## 16. Pre-Release Verification for Libraries

Before publishing a library, confirm the artifact actually works from a consumer's perspective.

### 16.1. Build and Test

Run tests, verify Javadoc/sources if required, and confirm there are no API or dependency errors. For multi-module libraries, verify related artifacts share consistent versioning.

### 16.2. Inspect Publication Metadata

Confirm POM/Gradle Module Metadata contains accurate group/artifact/version, dependencies and scopes/variants, license and SCM details if required by the repository, sources/Javadoc artifacts if required by policy, and no local repository URLs or build-machine secrets.

### 16.3. Consumer Verification

Use an independent consumer project to resolve the exact coordinates. Compile code exercising the public API, run smoke tests, and inspect the dependency tree. This catches metadata bugs that internal tests can miss.

### 16.4. Integrity and Origin Verification

Compute checksums of the final artifact, sign per policy if needed, and record provenance and release notes. Consumers or repository policies can use these to verify origin and contents.

## 17. Pre-Deployment Verification for Applications

An application requires verifying both the artifact and operational readiness.

### 17.1. Artifact and Runtime

- Correct entry point or launcher.
- Complete runtime dependencies.
- Correct Java runtime version.
- Required resources and files packaged.
- Native dependencies compatible with OS/architecture if any.
- Image/package built from the expected source revision.

### 17.2. Configuration and Secrets

- Mandatory config values supplied.
- Secrets sourced securely.
- No secrets baked into JARs/images/logs.
- External configs have appropriate read permissions.
- Environment-specific configuration reviewed.

### 17.3. Readiness and Health

- Application starts cleanly.
- Health endpoint or equivalent check responds properly.
- Connections to databases/message brokers/external services verified.
- Logs and metrics collected.
- Shutdown/restart behaves per policy.

### 17.4. Rollout and Rollback

The deployment plan must specify sequential vs. rolling/canary/blue-green updates, criteria to advance or halt rollout, observation windows and health thresholds, how to revert to the prior version/image digest, database schema compatibility between old and new versions, and who is authorized to execute/approve deployments.

A running container does not guarantee a complete deployment. Verify the application is ready to serve and does not break dependent systems.

## 18. Database Migrations and Deployment Compatibility

Applications often depend on database schemas. If a new version requires columns or tables that do not yet exist, rollout fails. If a migration breaks compatibility immediately while old instances are still running, rolling deployments can fail.

A common strategy is expand-and-contract:

1. Add new schema changes in a manner compatible with the currently running application version.
2. Deploy an application version capable of reading/writing against the transitional schema.
3. Migrate data or shift traffic gradually.
4. Confirm no old instances/code still require the legacy schema.
5. Remove the legacy schema in a subsequent release.

Not every migration requires multiple phases, yet zero-downtime or rolling rollouts require evaluating compatibility between application versions and schema versions.

Libraries can also affect serialization or schema contracts, though migrating a consuming application's database belongs to application/deployment responsibility rather than library publishing alone.

## 19. Promotion, Rollback, and Release Traceability

### 19.1. Promoting the Same Artifact

A safe workflow builds once, tests the artifact, and promotes that same artifact across environments. Recording checksums/digests confirms staging and production receive the exact tested contents.

For libraries, a staging repository can hold release candidates for consumer testing. Once approved, the artifact moves to the release repository per policy.

For applications, a registry can store images and digests. Staging deployment uses that digest; production promotes the same digest rather than rebuilding from source.

### 19.2. Application Rollback

Rollback typically means redeploying the previous application version or image digest. Ensure old artifacts remain stored, configuration remains compatible with the old version, database migrations do not prevent the old version from running, secrets and external contracts remain valid, and health checks and monitoring confirm rollback success.

### 19.3. Library Rollback

Published library releases should generally not be deleted or overwritten because consumers may already depend on them. When a release has a bug, publish a fix version and guide consumers to upgrade. Consumers can pin back to a prior version while awaiting the fix.

For internal repositories, policy may permit quarantining or deprecating a release, yet never swap bytes at the same coordinates/version without a clear notification and remediation process.

## 20. Security and Permissions Across Both Workflows

Library publishing and application deployment typically require different permissions.

| Permission | Library release | Application deployment |
|---|---|---|
| Write artifact repository | May be needed | May be needed to store build outputs |
| Write container registry | Not necessarily | Usually needed if deploying containers |
| Access production secrets | Not needed for routine compile/publish | Only authorized deployment jobs/runtimes |
| Modify production workloads | Not needed | Only authorized deployment identities/operators |
| Sign artifacts | Per release policy | Per release/image policy |
| Delete/overwrite releases | Usually restricted | Tags may update per policy; digests should be immutably tracked |

Never grant untrusted pull request build jobs permission to publish releases or deploy to production. Separating build/test, publishing, and deployment across trust boundaries reduces risk when unreviewed code changes arrive.

Credentials should be scoped per repository/environment with expiration or rotation per policy. Do not pass secrets via command-line arguments if they risk appearing in process lists or logs; use platform-supported secret injection.

## 21. Common Misconceptions

- **Assuming a successful build means released.** Building only creates outputs; publishing requires metadata, repositories, and release permissions.
- **Assuming Maven `deploy` means deploying an application.** Maven `deploy` uploads artifacts to a repository; operational deployment is a separate step.
- **Assuming every JAR is a library.** Executable JARs can be applications; roles depend on consumers and usage.
- **Assuming every executable JAR contains its dependencies.** Thin JARs may require an external classpath or `lib` directory.
- **Using `SNAPSHOT` as an uncontrolled production dependency.** Contents can change between resolution runs.
- **Overwriting already-published release versions.** This breaks immutability, caches, and reproducibility.
- **Omitting dependency metadata.** Consumers may fail to compile or run even after downloading the JAR.
- **Testing libraries solely internally.** Consumers may hit errors from POM/variants/API publication.
- **Rebuilding artifacts per environment.** Environments may run different bytecode; promote the same artifact when workflow requires.
- **Baking production secrets into JARs or images.** Artifacts are widely stored/shared and must never contain secrets.
- **Treating an image push as a successful deployment.** Workloads must still launch, pass health checks, and be monitored.
- **Having no rollback plan.** Releases can still fail even when builds/tests pass.
- **Ignoring database compatibility.** Schema changes can break rolling deployments or rollbacks.

## 22. Workflow Selection Table by Project Type

| Project type | Build output | Main next step | Verification question |
|---|---|---|---|
| Java library | JAR + POM/Module Metadata, optionally sources/Javadoc | Publish to Maven-compatible repository | Can consumers resolve, compile, and run? |
| Shared platform/BOM | POM/platform metadata | Publish version policy for multiple consumers | Are version constraints accurate and consistent? |
| CLI application | Executable JAR or application distribution | Distribute package and configure runtime | Are launch commands and dependencies complete? |
| Web/service application | Executable JAR, distribution, or container image | Deploy to server/container platform | Are health, config, network, and resources right? |
| Batch application | JAR/image and job configuration | Register/run job in scheduler | Are inputs, retries, idempotency, and outputs right? |
| Framework/plugin extension | Plugin/library artifact and metadata | Publish for host application resolution | Are host framework version and extension contract compatible? |

## 23. Example: A Repository Containing a Library and an Application

Suppose a system has two Gradle projects: `domain` as a shared library and `application` as a runnable program.

Structure:

~~~text
order-platform/
├── settings.gradle.kts
├── domain/
│   └── build.gradle.kts
└── application/
    └── build.gradle.kts
~~~

Module `domain`:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example.order"
version = "1.5.0"

publishing {
    publications {
        create<MavenPublication>("domainLibrary") {
            from(components["java"])
            artifactId = "order-domain"
        }
    }
}
~~~

Module `application`:

~~~kotlin
plugins {
    id("application")
}

group = "com.example.order"
version = "4.2.0"

application {
    mainClass.set("com.example.order.OrderApplication")
}

dependencies {
    implementation(project(":domain"))
}
~~~

Two independent versions:

- `order-domain` `1.5.0` is the version of the library contract.
- `order` application `4.2.0` is the version of the deployed application.

When `domain` updates, `application` must rebuild/retest against the updated version or project output. `application` can then produce a distribution or container image for deployment. Publishing `domain` does not automatically deploy `application`; building `application` does not automatically release `domain` to a repository unless the pipeline explicitly configures it.

## 24. Example Pipeline: Library Release

A library release pipeline might look like:

~~~text
Checkout tagged source
        |
        v
Validate version and working tree
        |
        v
Compile + unit tests
        |
        v
API compatibility checks
        |
        v
Build JAR + sources/Javadoc
        |
        v
Inspect POM / Gradle metadata
        |
        v
Consumer integration test
        |
        v
Sign + checksum + provenance
        |
        v
Publish immutable release
        |
        v
Release notes / announce to consumers
~~~

Exact steps depend on repository and organizational policy. What matters is verifying consumer metadata/APIs before publishing, and keeping release versions immutable after publication.

## 25. Example Pipeline: Application Deployment

An application pipeline might look like:

~~~text
Checkout source revision
        |
        v
Compile + unit/integration tests
        |
        v
Package executable artifact
        |
        v
Create image/distribution
        |
        v
Scan + sign + store artifact
        |
        v
Deploy to staging
        |
        v
Smoke / health / integration checks
        |
        v
Promote same digest to production
        |
        v
Monitor rollout
        |
        +---- healthy ----> Complete
        |
        +---- unhealthy --> Rollback / investigate
~~~

An artifact repository or container registry is a storage location; the deployment platform manages running workloads. Pipelines must separate publish permissions from deploy permissions and grant production permissions only at controlled stages.

## 26. Practice Exercise

An organization has the `order-domain` library and the `order-service` application. The library provides a public API for multiple internal applications; `order-service` uses the library, connects to PostgreSQL, and runs in a container.

Determine:

1. Which artifact should be released as a library, and what components make up its coordinates?
2. Why does a library release require a POM or Gradle Module Metadata in addition to the JAR?
3. When the library's public API makes an incompatible change, what should its version reflect?
4. Which issues do consumer tests catch that internal unit tests may miss?
5. Why should contents at the same release coordinates/version never be overwritten?
6. How do `publishToMavenLocal`, Maven `install`, and remote `deploy` differ?
7. Which runtime conditions does the `order-service` executable JAR require?
8. Why does publishing a JAR to an artifact repository not mean the service has been deployed?
9. How should database config and passwords be supplied to the container?
10. Why promote the exact same image digest from staging to production?
11. If the database schema changes, how must compatibility with the old application version be verified?
12. How do rollback strategies differ between a buggy library release and a buggy application deployment?
13. Which job should hold write permission to the release repository, and which job needs permission to alter production workloads?
14. Which information must be recorded to trace a running application release?

You can practice by creating a Gradle Java Library project and an Application project depending on it. Publish the library to Maven local, create a consumer project resolving the coordinates, and then create an application distribution. Finally, package the application into a test container image and clearly distinguish building the image, pushing the image, and running the workload.

## 27. Long-Term Maintenance Principles

- Identify consumers before choosing how to release an artifact.
- Keep library coordinates and release versions stable and immutable.
- Publish accurate dependency metadata, variants, and API documentation.
- Use versioning that reflects compatibility of the public contract.
- Verify libraries from an independent consumer before publishing.
- Separate release, snapshot, and staging repositories per policy.
- Supply publish credentials through secret stores and restrict permissions.
- Select application packaging based on runtime/deployment platforms.
- Separate environment configuration and secrets from artifacts.
- Build artifacts once and promote the same artifact/digest when required by workflow.
- Verify health, observability, resources, and database compatibility after deployment.
- Retain checksums, signatures, provenance, source revisions, and release metadata.
- Prepare rollback plans prior to deploying risky changes.

Publishing a library means releasing a contracted component for consumers to integrate; deploying an application means placing a program into a runtime environment and taking responsibility for operating it. Keeping these two goals distinct lets teams use the right Gradle/Maven publishing mechanisms for libraries and the right distribution/container/deployment workflows for applications, while managing versioning, metadata, security, and rollbacks appropriately for each artifact type.
