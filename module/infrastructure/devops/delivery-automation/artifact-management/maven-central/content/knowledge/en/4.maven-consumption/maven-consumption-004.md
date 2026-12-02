# Distinguishing Dependency Downloading, Installing to Local Repo, and Publishing to Remote Repo

In Maven, the three operations **downloading dependencies (resolve/download)**, **installing an artifact into the local repository (install)**, and **publishing an artifact to a remote repository (deploy/publish)** can all involve a JAR and POM file, yet they solve three completely different needs. Confusion often arises when a project runs on a developer's machine thanks to `mvn install` yet fails on CI or a teammate's machine.

Suppose Team A develops the JVM library `com.example.libs:price-calculator:1.2.0`, while Team B develops an application needing that library. If Team A only runs `mvn install`, the artifact resides in the local repository **of Team A's machine**. Team B cannot automatically download the library from Team A's machine via Maven Central. To distribute the library to independent consumers, Team A must publish the artifact to a remote repository they have permission to use and consumers can access.

This lesson belongs to the **Consuming with Maven** chapter and places the three operations within the JVM library release workflow involving GAV identification, POM, signatures, namespace rights, and release verification on Maven Central.

## 1. Distinguishing the Three Operations by Purpose

| Activity | Who Usually Performs It? | Question Solved | Result |
|---|---|---|---|
| **Resolve/download dependency** | Artifact-consuming project | "Which library and version do I need, and where do I get it?" | Maven checks the local repository, then downloads from remote repositories when needed |
| **Install artifact** | Artifact-producing project or someone manually installing a JAR | "How can another project on **the same machine/environment** use this build via GAV?" | Artifact and POM are installed into the local Maven repository |
| **Deploy/publish artifact** | Library-releasing project and CI/CD pipeline | "How can other machines download the release?" | Artifacts and metadata are transferred to a remote repository per permissions and release workflow |

Three typical commands:

~~~bash
# In a consumer application: can trigger resolving and downloading dependencies
mvn test

# In a library project: package and install artifact into local repository
mvn clean install

# In a library project: run lifecycle through the deploy phase
mvn clean deploy
~~~

`mvn deploy` in the Maven lifecycle means **deploying the artifact to a remote repository**; it does not mean deploying a running application onto a server or Kubernetes. In particular, publishing to **Maven Central** using the Central Publishing Portal has its own tools and workflow, so one cannot assume running default `mvn deploy` will automatically push a library to Central.

~~~mermaid
flowchart LR
    subgraph P["Publisher: library project"]
      A["Source code + pom.xml"] --> B["Build/package"]
      B --> J["JAR + POM"]
    end
    J -->|install| L1["Publisher's<br/>local repository"]
    J -->|publish/deploy| R["Remote repository<br/>internal repo or Maven Central"]
    R -->|resolve/download| L2["Consumer's<br/>local repository"]
    L2 --> C["Maven application<br/>declares dependency"]
~~~

When publisher and consumer run on the same machine, they may share the same local repository. However, that **does not prove the artifact exists on a remote repository**.

## 2. Three Artifact Locations and Usage Scope

### 2.1. The Build Output Directory `target/`

In a project with `<packaging>jar</packaging>`, running:

~~~bash
mvn clean package
~~~

executes the appropriate lifecycle steps and normally produces:

~~~text
price-calculator/
  pom.xml
  src/
  target/
    classes/
    price-calculator-1.2.0.jar
~~~

`target/price-calculator-1.2.0.jar` is the packaging output. It does not automatically become a dependency resolvable by GAV for a project on another machine. Maven still needs POM metadata, artifact storage, and appropriate repository configuration.

### 2.2. Local Maven Repository

The local repository typically resides at:

- Linux/macOS: `~/.m2/repository`.
- Windows: `%USERPROFILE%\.m2\repository`.
- Can be changed via Maven configuration or `-Dmaven.repo.local=<path>`.

With GAV `com.example.libs:price-calculator:1.2.0`, a common structure is:

~~~text
.m2/repository/
  com/example/libs/price-calculator/1.2.0/
    price-calculator-1.2.0.pom
    price-calculator-1.2.0.jar
    ... metadata/tracking files
~~~

The local repository stores dependencies **downloaded from remote** and artifacts **installed by the install command**. Merely seeing files in `.m2` is not enough to identify provenance: it could be a copy downloaded from Central, a newly locally installed build, or a manually installed JAR.

The local repository is typically tied to the account and environment running Maven. An ephemeral CI runner may have its own cache or have its cache wiped after the job. Therefore `mvn install` on the author's machine does not mean CI or another user's machine has that same GAV.

### 2.3. Remote Artifact Repository

A remote repository is a repository distributing artifacts over the network. Examples:

- **Maven Central:** used to download public JVM libraries and publish releases following Central's workflow.
- **Enterprise internal repository:** Nexus Repository, Artifactory, or Maven-compatible repository for internal modules.
- **Snapshot repository:** has policies for in-development versions, separated from stable releases depending on the organization.

A remote repository used to **read dependencies** and a remote repository used to **write artifacts** can differ in URL, credentials, permissions, and policies. Configuring where to find dependencies does not automatically grant publishing permissions.

## 3. Downloading Dependencies When Maven Acts as Consumer

### 3.1. Declaring Dependencies in `pom.xml`

Suppose the `checkout-service` application needs the `price-calculator` library. In the application's POM:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example.libs</groupId>
        <artifactId>price-calculator</artifactId>
        <version>1.2.0</version>
    </dependency>
</dependencies>
~~~

The coordinate is illustrative only and does not claim this artifact exists on Maven Central.

When running `mvn test`, Maven determines the needed dependency set from the POM, parent POM, `dependencyManagement`, BOMs, and transitive dependencies, then resolves artifacts. At a high level, Maven:

1. Checks the coordinate and version to use.
2. Checks available artifacts/metadata in the local repository.
3. If needed, queries active remote repositories according to configuration, mirrors, proxies, and update policies.
4. Downloads the required files into the local repository, then uses them during the build.

Beyond the project's libraries, Maven may also need to download **plugins** and plugin dependencies. Therefore, seeing "Downloading" logs when running a Maven command does not mean that command is publishing a library.

### 3.2. Commands for Checking Dependencies

~~~bash
# View the project's effective dependency tree
mvn dependency:tree

# Try resolving a specific GAV
mvn dependency:get -Dartifact=com.example.libs:price-calculator:1.2.0

# Run tests and let Maven automatically resolve needed dependencies
mvn test
~~~

`dependency:get` requests downloading/resolving the artifact at the specified coordinate and can save files into the local repository. It **does not install a fresh build of the current project** and **does not upload libraries to remote**.

If Maven cannot find the GAV, check: `groupId`, `artifactId`, `version`, repository URL, mirrors, network, credentials, and offline policy. Do not immediately run `mvn install` to "fix" a CI error, as you may just be masking a release that was never distributed.

### 3.3. When Does Maven Not Download Over the Network?

~~~bash
# Use only artifacts and plugins already present locally
mvn -o verify

# Check for snapshot updates and releases previously reported missing
mvn -U verify
~~~

`-o` (offline) tells Maven not to access remote repositories. The command fails if a needed dependency or plugin is not yet present locally. `-U` affects update policies for snapshots and previously unfound releases; it **is not a command that forcefully replaces every cached release JAR**.

To verify that the project actually fetches dependencies from remote, you can use an isolated local repository:

~~~bash
mvn -Dmaven.repo.local=./.m2-consumer-check clean verify
~~~

The first run will need to download appropriate plugins and dependencies. When placing this directory inside the project, add this test cache directory to `.gitignore` or choose a path outside the repository. This check is only meaningful when the required remote repositories/credentials have been configured.

### 3.4. Important Exception: Multi-Module Builds in the Reactor

Suppose a project has a parent/aggregator with two modules:

~~~text
workspace/
  pom.xml
  price-calculator/pom.xml
  checkout-service/pom.xml
~~~

If `checkout-service` depends on `price-calculator` and both participate in the reactor, Maven can supply artifacts between modules right within **the same build**:

~~~bash
mvn -pl checkout-service -am verify
~~~

`-pl` selects the project to build; `-am` also selects required reactor modules. When configured properly, it is not strictly necessary to run `mvn install` for the library first, and no remote publish has happened yet. That is another reason why "monorepo build succeeds" does not prove the library is on Maven Central.

## 4. Installing Artifacts into the Local Repository with `mvn install`

`install` is a phase in the Maven lifecycle. For a regular JAR library project:

~~~bash
mvn clean install
~~~

Maven executes the phases required before `install` per the lifecycle and plugin configuration (such as compile, test, package), then installs the artifact and POM into the local repository.

~~~text
Library project
  target/price-calculator-1.2.0.jar
             |
             | mvn install
             v
Local repository
  ~/.m2/repository/com/example/libs/price-calculator/1.2.0/
    price-calculator-1.2.0.jar
    price-calculator-1.2.0.pom
~~~

Afterward, another Maven application **on the same environment** can declare that GAV and use the installed artifact, even when the GAV does not yet exist on remote.

### 4.1. When Should You Install?

`mvn install` is suitable for testing an in-development library version, integrating two repositories on the same machine, or doing a preliminary check on a build before releasing. For example:

~~~bash
# In the price-calculator library's source repository
mvn clean install

# In the checkout-service source repository on the same machine
mvn test
~~~

If the application builds successfully, the result only proves **the pair of projects works on the current environment**. To prove a consumer on another machine can download it, publish and then test in a clean environment relying solely on the intended remote.

### 4.2. `install:install-file` for Non-Maven JARs

For a JAR file received from another source, the Maven Install Plugin allows manual installation into the local repository:

~~~bash
mvn install:install-file -Dfile=./libs/vendor-sdk.jar -DgroupId=com.example.vendor -DartifactId=vendor-sdk -Dversion=3.0.0 -Dpackaging=jar
~~~

This is an operation that **assigns a local coordinate** to a specific file. It does not guarantee this GAV is a coordinate published by the vendor, nor does it supply complete dependency information if a real POM is missing. An external consumer will not automatically download that JAR just because the install command ran on a developer's machine.

### 4.3. Both Reside in `.m2` Yet Have Different Origins

| Aspect | Artifact Downloaded by Maven | Artifact Installed by Maven |
|---|---|---|
| Content source | Configured remote repository | Build output or manually installed file |
| How it appears locally | Resolve and download | Install plugin |
| Guaranteed to be published? | Depends on remote download source | **No** |
| Can another machine fetch it automatically? | Yes, if able to access the remote holding the artifact | Only if the artifact is also distributed separately |
| Risk | Misconfigured repository/version | Local copy shadows a missing release or differs in content |

Installing a manually modified JAR under **the same GAV** as a public release can cause differing behavior across machines. When debugging, inspect the exact artifact source and test with a fresh cache to ensure reproducibility.

## 5. Publishing Artifacts to Remote with `mvn deploy`

### 5.1. The `deploy` Phase Runs After `install`

In the default Maven lifecycle, the sequence of main phases for a JAR project can be visualized as:

~~~mermaid
flowchart LR
    A["validate"] --> B["compile"]
    B --> C["test"]
    C --> D["package"]
    D --> E["verify"]
    E --> F["install"]
    F --> G["deploy"]
~~~

When running:

~~~bash
mvn clean deploy
~~~

Maven runs the lifecycle through the `deploy` phase; preceding required steps include install. If the project is configured to use the Maven Deploy Plugin with a remote repository accepting uploads, the plugin sends the artifact and appropriate metadata to the target repository.

A `mvn install` run **does not automatically run the `deploy` phase**. Conversely, a normal `mvn deploy` run passes through the install phase in the lifecycle before performing remote deployment.

Note: individual plugins, profiles, packagings, or extensions can alter work in phases. When evaluating a release, inspect the actual configuration and completion status of the upload step.

### 5.2. Configuring an Internal Remote Repository

In the **publisher project's** POM, example destination configuration for the Maven Deploy Plugin:

~~~xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://artifacts.example.org/repository/releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://artifacts.example.org/repository/snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

The URLs are illustrative addresses, not active repositories. The configuration above fits a remote repository supporting the corresponding deploy protocol and plugin; it does not automatically turn that repository into Maven Central.

Credentials should be kept separate from the POM and stored in `settings.xml` on the publisher's machine or CI runner:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>company-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_PASSWORD}</password>
        </server>
        <server>
            <id>company-snapshots</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

The environment variable set above only illustrates how to reference secrets. A real pipeline must supply login credentials through an appropriate secret management mechanism. **The `id` in `settings.xml` must match the `id` in `distributionManagement`** so Maven finds the right credentials.

Releases like `1.2.0` are typically sent to the release repository; versions with a `-SNAPSHOT` suffix are typically sent to the snapshot repository if configured. Acceptance/overwrite policies depend on the target repository, and public releases should be treated as immutable.

### 5.3. Reading Remote and Writing Remote Are Two Different Configurations

- `<repositories>` and corresponding mirrors/profiles tell Maven **where to find dependencies for consumers**.
- `<distributionManagement>` specifies **where the traditional Maven Deploy Plugin sends the publisher's artifacts**.
- `<servers>` in `settings.xml` defines credentials associated with server IDs.
- `<pluginRepositories>` configures where to download Maven plugins, and does not replace regular artifact repositories.

Example consumer POM having:

~~~xml
<repositories>
    <repository>
        <id>company-read</id>
        <url>https://artifacts.example.org/repository/public/</url>
    </repository>
</repositories>
~~~

This tells Maven which repository can be used to **read** dependencies; it **does not** create upload permissions and does not replace the publisher's `distributionManagement`.

## 6. What Is Special About Publishing to Maven Central?

Maven Central serves as a **public remote repository** for JVM project dependencies. However, Central's publishing workflow has its own requirements and ingestion system. Publishers cannot simply pick any URL and expect default `mvn deploy` to push JARs onto Central.

For a library intended to be published to Central, the releasing team needs to:

1. Choose a clear GAV; verify usage rights for the namespace matching `groupId`.
2. Prepare a valid POM and required metadata covering name, description, project URL, license, developers, SCM, and dependencies.
3. Package required artifacts such as the main JAR, sources, and Javadoc in prescribed cases.
4. Generate signatures and prepare artifact verification methods per the applied workflow.
5. Configure tools supporting the **Central Publishing Portal** and submit the bundle/release via the compatible flow.
6. Monitor ingestion/validation/publishing results, then test downloading the published GAV with a **clean consumer**.

A Maven tool used with Central may create and submit a **deployment bundle**, rather than merely invoking the traditional Maven Deploy Plugin against a Maven repository. Exact configuration depends on the publishing plugin/tool and current Central rules. Therefore, do not infer "Central already has the release" merely from the `deploy` phase name or from files being generated in `target/`.

### 6.1. Distinguishing Build Status from Release Status

| Signal | What Can Be Concluded |
|---|---|
| `mvn package` reports `BUILD SUCCESS` | The project packaged according to the build configuration |
| `mvn install` reports `BUILD SUCCESS` | The artifact was installed into the running environment's local repository |
| Upload/publish job succeeds | The repository/publishing method processed the publishing step per the reported status |
| A clean consumer resolves the GAV from Maven Central | There is evidence the artifact was distributed via Central and can be downloaded for use |

These steps do not substitute for one another. For repositories with processing or metadata sync time, wait for confirmed publish status and verify actual resolution. If an already published release has a bug, create a new version such as `1.2.1`; do not rely on a plan to overwrite `1.2.0`.

### 6.2. Recording Release Provenance in CI/CD

A release pipeline should link: source commit/tag, GAV, POM, artifacts and checksums/signatures, authorized namespace identity, the CI job that performed the build, and publishing status. These records help teams verify consumers are downloading the exact verified library version rather than an experimental file existing only on the author's machine.

## 7. Common Errors and How to Identify Root Causes

### 7.1. "Works on my machine": The Library Only Exists in the Local Repository

**Symptom:** A developer builds the library and runs `mvn install`; another application on the same machine runs fine. Independent CI reports:

~~~text
Could not find artifact com.example.libs:price-calculator:jar:1.2.0
~~~

**Possible cause:** The GAV exists only in the developer's local repository, or CI is not accessing the right remote repository.

**Investigation direction:** Compare GAV, repository URLs, mirrors/profiles, access permissions, and publish status; then test from a clean environment. Do not copy one person's entire `.m2` onto a runner and treat the library as published.

### 7.2. Consumer Uses a File with the Same GAV Yet Different Content

**Symptom:** Machine A has a JAR manually installed under GAV `1.2.0`, while machine B has a JAR downloaded from the official repository with the same GAV; application behavior differs.

**Cause:** Machine A's local repository was written with a test build sharing the release's identifier. Local cache does not itself prove an artifact has the same bytes as remote.

**Investigation direction:** Identify artifact source, verify metadata/checksums/signatures where appropriate; rebuild using a fresh local repository and authorized repositories. Do not expect `mvn -U` to automatically wipe every previously locally installed file.

### 7.3. `mvn deploy` Fails Even Though `mvn package` Succeeds

**Symptom:** Deploy reports `401 Unauthorized` or `403 Forbidden`.

**Possible cause:** Wrong remote endpoint, mismatched `server id`, invalid credentials, namespace or write permissions not yet granted, or repository policy rejecting the version.

**Investigation direction:** Cross-check `distributionManagement` with `settings.xml`, inspect upload step logs without leaking secrets, and verify CI account permissions. For Central, also verify the Publishing Portal workflow and namespace rights.

### 7.4. Added `<repositories>` Yet `mvn deploy` Still Fails

**Cause:** `<repositories>` primarily controls the **read** source for dependencies. When the Maven Deploy Plugin publishes, it needs a **write** destination and matching permissions. Consumer and publisher configurations carry different responsibilities.

### 7.5. Monorepo Build Succeeds Yet External Users Cannot Download

**Cause:** The Maven reactor can supply artifacts between modules within a single build. The build does not prove the release exists in a public repository.

**Investigation direction:** Test a separate consumer project with an isolated local repository, no producer modules in the reactor, and only the intended remote repositories declared.

## 8. Choosing the Right Action in Each Scenario

| Goal | Command or Approach | What to Verify |
|---|---|---|
| Build JAR from library source | `mvn clean package` | Artifact created in `target/` |
| View application dependencies | `mvn dependency:tree` | Dependency tree and selected GAVs |
| Test GAV resolution from remote | `mvn dependency:get -Dartifact=group:artifact:version` | Maven finds and downloads GAV per configuration |
| Let an app on the same machine use an in-dev library | `mvn clean install` | Artifact and POM present in local repository |
| Test-install an existing JAR not managed by Maven | `mvn install:install-file ...` | Appropriate coordinate and POM; local effect only |
| Publish to internal Maven repo | Configure remote accepting deploy, credentials, run `mvn clean deploy` | Artifact/metadata actually present on remote |
| Publish to Maven Central | Use compatible Central Publishing workflow with full namespace/POM/signatures | Central confirms release and clean consumer can download |
| Test consumer reproducibility | Use isolated local repository with real repository config | Build does not depend on previously hand-installed JARs |

## 9. Scenario Exercise

A project performs these steps:

1. Runs `mvn clean package`, obtaining `target/price-calculator-1.2.0.jar`.
2. Runs `mvn clean install`, seeing the file in `~/.m2/repository`.
3. Edits `pom.xml` of `checkout-service` on the same machine to use `com.example.libs:price-calculator:1.2.0`. The application builds.
4. A colleague clones `checkout-service` separately, runs `mvn test`, and hits a dependency-not-found error.
5. The team publishes the library to an authorized internal repository, after which the colleague resolves the GAV.

Explain for yourself: **After steps 1 and 2, where was the artifact? Why does step 3 not prove there is a release on Maven Central? What could cause step 4? How do you confirm in step 5 that the consumer actually downloaded from the internal repository? If replacing the internal repository with Central, what additional conditions are needed?**

Verification hint: after `package`, output exists only inside the project; `install` adds the artifact to the local repository; the app's `test` may have used the locally installed artifact. In step 4, check GAV, repository and read permissions, offline/cache state, POM, and transitive dependencies. In step 5, use a clean environment with the intended repository, then inspect the artifact source and contents. With Maven Central, add namespace rights, metadata, signatures, the Publishing Portal workflow, and release confirmation.

In the Maven ecosystem, **downloading dependencies** is how consumers use an existing distribution, **install** is how a project places a build into the running environment's local repository, and **publish/deploy** is how publishers distribute artifacts to remote repositories for independent consumers to access. Properly distinguishing these three operations prevents "works on my machine" failures, builds reproducible CI/CD, and proves a JVM library is truly ready for others to download from Maven Central.
