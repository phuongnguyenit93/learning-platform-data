# Distinguishing Artifact Management from Source Code Storage and Application Deployment

In a JVM project, developers may push code to Git, build a JAR file, publish a library to Maven Central, and then use that library in an application. These four actions are related yet solve **different problems**. A commit existing in Git does not mean users can download the library; a release on Maven Central also does not mean an application is running in production.

This lesson puts **artifact management** in its proper place in the software development and distribution chain, especially for Java/Kotlin libraries using Maven, Gradle, and CI/CD.

## 1. Three Different Concerns in the Software Lifecycle

### 1.1. Source Code Storage: Managing How Software Is Created

A source repository, usually managed with Git, stores code change history, build configuration, tests, documentation, and files needed to develop the project.

- **Identifying units:** repository, branch, commit hash, and tag.
- **Questions to answer:** Who changed what, when, and why? At which commit does this version's source code live?
- **Primary activities:** commit, push, pull request, review, merge, tagging.
- **Direct users:** developers, test systems, and build pipelines.

For example, tag `v1.3.0` points to commit `a1b2c3d` of a Java library. The tag identifies a source code state, yet by itself **does not build a JAR, sign a JAR, or publish a JAR to Maven Central**.

Git is the right tool for collaboration and tracking source history. Committing built JAR files into Git does not replace a dependency publishing workflow: users still lack version resolution mechanisms, dependency metadata, and release verification as provided when fetching libraries from an artifact repository.

### 1.2. Artifact Management: Managing Distributable Build Outputs

An **artifact** is an output produced by building or packaging to be stored, verified, and used in subsequent steps. For JVM libraries, artifacts are typically `.jar` files accompanied by `.pom` files, sometimes with `-sources.jar`, `-javadoc.jar`, signatures, and checksums.

An **artifact repository** is where users or build tools find and download those products. **Maven Central** is the widely used public artifact repository for the JVM ecosystem. Internal repositories like Nexus or Artifactory can also serve this role within an organization.

- **Identifying units:** Maven **GAV** coordinates consisting of `groupId`, `artifactId`, and `version`, combined with extension/classifier when identifying specific files.
- **Questions to answer:** Which library versions are downloadable? Do metadata, dependencies, releases, and signatures match?
- **Primary activities:** packaging, metadata checking, signing, publishing, version storage, distribution, and artifact verification.
- **Direct users:** Maven, Gradle, CI/CD pipelines, and projects declaring dependencies.

For example, the illustrative coordinate `com.example:currency-parser:1.3.0` identifies one library version. Each component has a distinct meaning:

| Component | Example | Meaning |
|---|---|---|
| `groupId` | `com.example` | Group or namespace owning the library; publishing to Central requires permissions for that namespace |
| `artifactId` | `currency-parser` | Module/library name within the group |
| `version` | `1.3.0` | Specific version consumers can request |
| `packaging` | `jar` | Packaging type; determines main artifact type |
| POM | `currency-parser-1.3.0.pom` | Metadata such as name, description, license, developers, and dependency declarations |
| Main artifact | `currency-parser-1.3.0.jar` | Bytecode and resources for other applications to use |

A Maven Central release is typically organized along a path matching its GAV, illustrative example:

~~~text
com/example/currency-parser/1.3.0/
  currency-parser-1.3.0.pom
  currency-parser-1.3.0.jar
  currency-parser-1.3.0-sources.jar
  currency-parser-1.3.0-javadoc.jar
  ... corresponding signatures and verification files
~~~

This layout helps Maven/Gradle locate the exact version and download needed components. Sources and Javadoc files assist lookup, debugging, and meeting respective publishing requirements; the POM tells tools which dependent libraries must be resolved next.

**A release published to Maven Central must be treated as immutable.** If a bug is found, fix the code, rebuild, and publish a new version such as `1.3.1`. Do not treat overwriting the `1.3.0` JAR with different contents as a valid update.

### 1.3. Application Deployment: Putting Software into a Runtime Environment

**Deployment** in the operational sense means delivering an application version to where it can execute, such as a virtual machine, application server, or Kubernetes cluster.

- **Identifying units:** deployed build or image, environment, release/deployment revision, and rollout timestamp.
- **Questions to answer:** Which version is running in staging or production? Is the application healthy and can it roll back?
- **Primary activities:** supplying configuration, deploying, starting, health checks, monitoring, scaling, and rollback.
- **Direct users:** operations systems, deployment pipelines, and service consumers.

For example, the `order-service` application using `currency-parser:1.3.0` can be packaged into a container image and deployed to production. **Maven Central stores the library for the application to download at build time; Maven Central does not run the `order-service` process.**

For a standalone library, publishing to Maven Central is usually the destination of the library distribution pipeline. For a backend application, deploying also requires runtime environments, configuration, and operational health checks.

## 2. Direct Comparison

| Aspect | Source Code Storage | Artifact Management | Application Deployment |
|---|---|---|---|
| Primary subject | Source code and change history | Packages, POMs, metadata, signatures | Running application instances and environment configuration |
| Typical tools | Git, GitHub/GitLab | Maven Central, Nexus, Artifactory | Kubernetes, VMs, hosting platforms |
| Identifiers to record | Commit hash, branch, tag | GAV, classifier/extension, checksum | Image digest or build ID, environment, revision |
| Typical action | `git push` | Publish a JAR version | Roll out application to staging/production |
| Consumers | Developers, CI | Maven/Gradle, CI, other projects | End users, calling services |
| Verification | Reviews, tests on commit | Metadata, signatures, checksums, re-downloading exact GAV | Health checks, metrics, logs, smoke tests |
| Desired outcome | Know exactly what code changed | Download the exact published artifact | Service actually runs properly |

What all three share is the need for **traceability**, yet they trace different entities. A sound workflow links the commit that built the library, the GAV of the published artifact, and the application version actually deployed.

## 3. An End-to-End Example: Releasing a Library and Using It

Suppose Team A develops the Java library `currency-parser`; Team B develops the `order-service` application that needs this library.

~~~mermaid
flowchart TD
    A["Team A: Git repository<br/>commit + tag v1.3.0"] --> B["Library CI<br/>test + build + create POM + sign"]
    B --> C["Release<br/>com.example:currency-parser:1.3.0"]
    C --> D["Maven Central<br/>store and distribute artifact"]
    D --> E["Team B: Maven/Gradle<br/>resolve dependency"]
    E --> F["Application CI<br/>test + build order-service"]
    F --> G["Application image/build repository"]
    G --> H["Deployment pipeline<br/>deploy staging/production"]
~~~

The workflow proceeds as follows:

1. **Team A stores source:** edits code, reviews, runs tests, merges, and creates tag `v1.3.0` on the finalized commit.
2. **Library CI builds:** compiles, runs tests, packages the JAR, generates the POM and supplemental docs/artifacts per publishing requirements.
3. **Team A publishes:** verifies namespace rights, provides complete POM metadata, signs required files, and submits the bundle through the Maven Central publishing workflow in use.
4. **Team A verifies:** checks release status, re-resolves the GAV from the repository, and confirms artifacts, POM, dependencies, signatures, or checksums match.
5. **Team B declares dependency:** Maven/Gradle downloads library version `1.3.0` to compile or run the application.
6. **Team B deploys application:** a separate pipeline builds `order-service`, produces a runnable build/image, and rolls out to staging or production.

Days or months may separate step 4 and step 6. A published library may be used by many applications, or by none yet. Therefore, never use a library's "published" status to infer an application's "deployed" status.

### 3.1. Consumer Using Maven

In the consuming application's `pom.xml` file:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>currency-parser</artifactId>
        <version>1.3.0</version>
    </dependency>
</dependencies>
~~~

Maven reads the coordinates and related metadata to find the artifact in configured repositories. The coordinates above are **only an illustrative example**, not a claim that a real library with that name exists on Central.

### 3.2. Consumer Using Gradle Kotlin DSL

In `build.gradle.kts`:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:currency-parser:1.3.0")
}
~~~

The consumer's build commands use the published artifact. Declaring `mavenCentral()` or downloading dependencies **neither publishes** a new library to Central nor **deploys** the application.

### 3.3. Easy-to-Confuse Spot: Maven's `deploy` Command Name

Goals in Maven's lifecycle have specific meanings:

| Command | Result in a Library Project |
|---|---|
| `mvn package` | Packages artifacts inside the project's build directory |
| `mvn install` | Places artifacts into the **local Maven repository** on the machine running the command, typically at `~/.m2/repository` |
| `mvn deploy` | Runs Maven's `deploy` phase, intended to push artifacts to a configured remote repository |

**`mvn deploy` here means deploying an artifact to a Maven repository, not deploying an application to a production server.** Current Maven Central publishing workflows may use plugins and Central Publishing Portal's separate release confirmation steps; you cannot infer that invoking `mvn deploy` automatically publishes to Central by default.

To deploy `order-service` in Kubernetes, pipelines may use operational tools like `kubectl`, Helm, or a GitOps system. That is a different workflow, even though both workflows are commonly automated by CI/CD.

## 4. What Responsibilities Does Artifact Management Cover?

Artifact management spans wider than "producing a JAR file". A trustworthy JVM library release workflow must address the following concerns.

### 4.1. Identification and Versioning

GAVs must be stable, unique within the owned namespace, and clearly documented. Once consumers depend on `com.example:currency-parser:1.3.0`, they expect every resolution of this version to return the exact same release contents.

- Use a separate release version for each change requiring publication.
- Avoid overwriting an already published version.
- Distinguish stable releases from `SNAPSHOT` builds used for development. Maven Central is for distributing releases; `SNAPSHOT`s are typically kept in separate snapshot-supporting repositories.

### 4.2. Metadata and Dependencies

The POM does not merely hold a filename. It provides identity, description, project URL, license, developers, SCM, and dependency relationships. If a POM omits or misdeclares dependencies, consumers may download the JAR yet fail to build due to missing classes or wrong version selection.

For Maven Central, publishing teams must ensure namespace permissions and provide metadata, artifacts, and signatures per the rules of the publishing workflow in use.

### 4.3. Integrity and Provenance

Checksums detect downloaded bytes that do not match expected bytes. Digital signatures allow verification against a trusted signing key that the artifact belongs to the signer and contents were unaltered after signing; **signatures do not prove source code is free of vulnerabilities**.

When investigating incidents, traceability should answer: which commit created the release, which pipeline ran, who held publishing permissions, whether the build was tested, and which GAV consumers downloaded. Build provenance/SBOMs can be added per organizational governance levels.

### 4.4. Distribution and Post-Publish Verification

A CI job reporting "build succeeded" only proves the build step completed. You must separately verify the release was accepted by the repository and became accessible to consumers:

- GAV coordinates exist and the version is published.
- JAR, POM, and supplemental files can be resolved.
- Metadata contents match the intended release.
- The library can be consumed in a clean consumer project through the actual distribution repository.

With Maven Central, there may be processing and sync stages between bundle submission and when dependencies resolve everywhere. Pipelines must monitor publishing outcomes and verify, rather than trusting packaging results alone.

## 5. Separating Responsibilities in CI/CD

A pipeline may consist of sequential stages, yet completion criteria differ for each stage.

| Stage | Input | Output / Completion Condition |
|---|---|---|
| Source | Selected commit or tag | Exact revision ready to build |
| Build & test | Source, build tool, dependencies | Tests pass; JAR/POM and related files generated |
| Publish library | Verified artifacts, metadata, namespace permissions, signing key | Release accepted by Maven Central and verifiable |
| Consume | Fixed GAV, configured repositories | Application downloads dependency to build |
| Deploy application | Application build/image and environment config | New build runs and passes health checks in target environment |

**Not every pipeline needs all five stages.** A library project may end at publish/verify. An application project may only consume dependencies and deploy. An internal library may publish to a private repository rather than Maven Central.

When teams collaborate, record relationships across versions:

~~~text
Library Git commit
    a1b2c3d, tag v1.3.0
        |
        v
Library artifact
    com.example:currency-parser:1.3.0
        |
        v
Application using dependency
    order-service build 2026.11.30.1
        |
        v
Application deployment
    production, image digest sha256:..., revision N
~~~

Commit hashes, GAVs, and image digests are not interchangeable. They link steps yet identify different entities. When rolling back an application, operations teams usually re-select a known-good build or image; that action **does not require modifying or deleting a Maven Central release**.

## 6. Common Misconceptions and Accurate Understanding

| Misconception | Accurate Understanding |
|---|---|
| "`git push` succeeded means the library is released." | Git only receives source code. Artifacts must be built, published, and verified separately. |
| "Tag `v1.3.0` is literally dependency version `1.3.0`." | A tag is a reference to a commit; a dependency is the coordinates and contents of a published artifact. Pipelines must link them. |
| "Put the JAR in Git and Maven/Gradle will find it automatically." | Consumers need an artifact repository or explicit file dependency config. A Git repository does not inherently provide Maven GAV resolution. |
| "Running `mvn install` publishes to Maven Central." | `install` writes only to the local repository of the environment running the command. |
| "Running `mvn deploy` means the application is running on the server." | In Maven, the `deploy` phase pushes artifacts to a remote repository; runtime deployment is a separate process. |
| "Publish succeeded means production already uses the new version." | Consumers must actively update dependencies, rebuild, and roll out the application. |
| "Having checksums/signatures means the library is definitely safe." | They support integrity and origin verification under an appropriate trust model; testing and security evaluation are still required. |
| "If a bug is found, replacing the JAR contents under the same version is enough." | Public releases must preserve immutability; fix by issuing a new release and letting consumers upgrade. |

## 7. Thought Exercise

A project has Git repository `currency-parser`, a build pipeline producing `target/currency-parser-1.3.0.jar`, and an `order-service` application running in production. Identify the action required in each case:

1. **Want to know who changed the rounding algorithm:** inspect commits, diffs, pull requests, and review history in Git.
2. **Want another team to declare `com.example:currency-parser:1.3.0`:** publish the proper artifact set, POM, and metadata to Maven Central through an authorized workflow; then verify consumers can download it.
3. **Want to prove the downloaded file matches the release:** cross-check GAV, metadata, and checksums/signatures per trust policy and build provenance.
4. **Want `order-service` to use the fixed library:** create a new release (e.g. `1.3.1`), update the application's dependency, run tests, rebuild, and deploy the application.
5. **Want to know which version production is currently running:** inspect the running deployment revision or image, cross-checking against the build manifest and locked dependencies of that build; do not merely look at the latest tag in Git.

You can self-check with three questions: *Is the subject under consideration source code, a distributable package, or a running process? Which identifier proves the exact version? Which system stores and verifies that entity?*

Once these three layers are distinguished, development teams design clearer Maven/Gradle pipelines: Git manages the history creating the library, Maven Central distributes library versions with verifiable metadata and provenance, and deployment systems are responsible for getting applications running in target environments.
