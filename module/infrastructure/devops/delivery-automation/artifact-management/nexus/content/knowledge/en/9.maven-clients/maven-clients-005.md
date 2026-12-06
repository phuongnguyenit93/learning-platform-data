# Publishing with the Maven Deploy Plugin

## 1. Lesson Objectives

In a DevOps pipeline, Maven compiles, tests, and packages Java applications; **Sonatype Nexus Repository** manages and distributes artifacts so other builds, test environments, and release processes can consume them. To upload Maven build outputs to Nexus consistently, you must understand the **Apache Maven Deploy Plugin** and its relationship with the POM, Maven settings, CI/CD accounts, and **Maven hosted repositories**.

After this lesson in the **Maven client** chapter, you will be able to:

1. Distinguish Maven's <code>install</code> phase (installing artifacts into the local repository) from <code>deploy</code> (publishing to a remote repository).
2. Configure <code>distributionManagement</code> for both releases and snapshots.
3. Bind <code>server.id</code> in <code>settings.xml</code> to <code>repository.id</code> so Maven sends authentication credentials to the right target.
4. Run Maven Deploy Plugin to publish JARs/POMs from a Maven project or a pre-built JAR file.
5. Verify artifacts are actually stored in Nexus; distinguish access permission errors, version policy errors, network issues, metadata, and caches.
6. Integrate publishing into CI/CD with least-privilege permissions, testing, and traceability from commits to artifacts.

The running example uses the <code>catalog-api</code> application with Maven coordinates <code>com.example:catalog-api</code>. URLs and repository names such as <code>https://nexus.example.internal/repository/maven-releases/</code> are **illustrative values**; replace them according to your actual Nexus configuration.

## 2. Where Does the Maven Deploy Plugin Fit in the Maven Lifecycle?

Maven executes a **lifecycle** of sequential phases. For a typical JAR-packaged project, key milestones include:

| Phase | Relevant Effect | Output Location |
|---|---|---|
| <code>compile</code> | Compiles source code | Build directory, typically <code>target/</code> |
| <code>test</code> | Runs tests configured in the lifecycle | Test results in workspace |
| <code>package</code> | Creates artifacts, such as JAR/WAR | <code>target/catalog-api-1.4.0.jar</code> |
| <code>verify</code> | Executes checks bound to this phase | Build verification results |
| <code>install</code> | Places artifacts into the **Maven local repository** | Typically <code>~/.m2/repository</code> |
| <code>deploy</code> | Places artifacts into a **remote repository** via Maven Deploy Plugin | Nexus Maven hosted repo |

When running <code>mvn clean deploy</code>, Maven walks through all phases preceding <code>deploy</code> and runs the plugin goals bound to them. However, a project can explicitly skip tests or alter bindings, so **a successful deploy does not by itself prove all quality or security checks ran**. The pipeline must still enforce required gates.

Common points of confusion:

- <code>mvn package</code> creates files without uploading them to Nexus.
- <code>mvn install</code> lets other projects on the **same machine** resolve the artifact, but does not share it with the team.
- <code>mvn deploy</code> publishes artifacts/POMs to the configured remote repository so others can download them via Nexus.
- <code>mvn deploy:deploy-file</code> is a dedicated goal mainly used when you already have **a standalone artifact file** to upload, including files not built by Maven.

~~~mermaid
flowchart LR
    G["Git commit"] --> B["Maven build + test"]
    B --> P["package: JAR / POM"]
    P --> I["install: ~/.m2/repository"]
    I --> D["deploy: Maven Deploy Plugin"]
    D --> N["Nexus maven2 hosted"]
    N --> C["Maven consumer / CI-CD"]
~~~

**Nexus stores and serves artifacts**, whereas the Maven Deploy Plugin is the client component responsible for uploading according to Maven's layout and metadata. Calling the <code>deploy</code> phase in Maven does not mean deploying the application to Kubernetes or production; runtime deployment is a separate CD step.

## 3. Nexus Architecture: Hosted Is for Writing, Group/Proxy Are for Reading

To publish with Maven Deploy Plugin, you first need a **maven2 (hosted)** repository in Nexus:

| Repository | Function | Valid Target for Maven Deploy Plugin? |
|---|---|---|
| **Hosted** | Stores artifacts published by the organization | **Yes**, when the account has write permissions and version policy matches |
| **Proxy** | Downloads/caches dependencies from Maven Central or upstream | **No**, proxies do not accept internal artifacts like hosted repos |
| **Group** | Provides a unified read URL combining hosted/proxy members | **No**, not used as a normal upload target |

Example:

~~~text
Nexus Repository
  maven-releases    (hosted: Version policy = Release)
  maven-snapshots   (hosted: Version policy = Snapshot)
  maven-central     (proxy : Maven Central)
  maven-public      (group : releases + snapshots + central, if policy permits)

Maven publisher (CI):
  1.4.0          -> maven-releases
  1.5.0-SNAPSHOT -> maven-snapshots

Maven consumer:
  dependency download -> read URL of hosted/group per policy
~~~

In Nexus, the **Version policy** must accept the published version type. A <code>Release</code> repository typically rejects versions ending in <code>-SNAPSHOT</code>; a <code>Snapshot</code> repository typically rejects release versions. **Deployment policy** controls whether overwriting the same artifact is allowed: releases should use a disable-redeploy policy, while snapshots may need to allow metadata updates and subsequent builds. Verify actual settings in Nexus rather than assuming defaults are identical across environments.

Separate the CI publish account from read-only dependency download accounts. On a hosted repository, an upload account needs appropriate repository privileges such as <code>add</code> and potentially <code>edit</code> when updating metadata/snapshots; a consumer account only needs <code>read</code> and, where needed, <code>browse</code>. Never use a Nexus administrator account as a pipeline credential.

## 4. Declaring Maven Coordinates and Versions

A Maven artifact is typically identified by:

~~~text
groupId:artifactId:version[:packaging[:classifier]]

com.example:catalog-api:1.4.0
com.example:catalog-api:1.5.0-SNAPSHOT
~~~

The three core parts are:

- **groupId:** organization/team namespace, e.g., <code>com.example</code>.
- **artifactId:** module name, e.g., <code>catalog-api</code>.
- **version:** logical version number; the <code>-SNAPSHOT</code> suffix distinguishes in-development builds from releases.

Project <code>packaging</code> is usually <code>jar</code>, <code>war</code>, or <code>pom</code>. One deploy run can publish the JAR, POM, and classifier-attached artifacts such as <code>sources</code> and <code>javadoc</code> if the pipeline configures plugins to generate and attach them.

Standard Maven path for a release:

~~~text
com/example/catalog-api/1.4.0/
  catalog-api-1.4.0.jar
  catalog-api-1.4.0.pom
~~~

For snapshots, Maven typically publishes a **unique snapshot** containing a timestamp and build number while updating <code>maven-metadata.xml</code>. Thus, version <code>1.5.0-SNAPSHOT</code> can resolve to different binaries over time. For build traceability, record the commit, CI run, timestamped filename, and checksum rather than only the base version.

## 5. Configuring `pom.xml` with `distributionManagement`

Maven looks up **publish destinations** in the POM's <code>distributionManagement</code>. This is separate from <code>repositories</code>, which serves **dependency downloads**, and from <code>pluginRepositories</code>, which serves Maven plugin downloads.

A minimal POM illustrating publish configuration for both releases and snapshots:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>catalog-api</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <url>https://nexus.example.internal/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <url>https://nexus.example.internal/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-deploy-plugin</artifactId>
        <version>3.2.0</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

Version <code>3.2.0</code> illustrates the **Maven Deploy Plugin 3.x line for Maven 3**. When using Maven 4 or another plugin/version, check compatibility and syntax for that exact line; do not switch to a beta version just because it has a higher version number.

**URL selection rule:** when <code>project.version</code> ends with <code>-SNAPSHOT</code>, Maven uses <code>snapshotRepository</code> if present; for <code>1.4.0</code>, Maven uses <code>repository</code>. The <code>id</code> is a logical identifier for looking up credentials, whereas <code>url</code> specifies the actual endpoint on Nexus. There is no requirement for <code>id</code> to match the Nexus repository name, though clear and consistent naming is good practice.

**Multi-module POM note:** a parent POM can provide <code>distributionManagement</code> to child modules. Inspect the **effective POM** of the module being deployed to avoid inheriting the wrong URL/ID. Do not copy duplicate <code>distributionManagement</code> blocks into the same project.

## 6. Configuring `settings.xml` and Protecting Credentials

**Never put Nexus passwords or tokens in the POM** because POMs live in Git and are distributed with artifacts. Maven retrieves credentials from the <code>servers</code> section of <code>settings.xml</code>; <code>server.id</code> must match <code>distributionManagement.repository.id</code> or <code>snapshotRepository.id</code>.

Example <code>settings.xml</code> using environment variables supplied by a CI secret store:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

In Maven settings syntax, the example uses <code>${env.NEXUS_USERNAME}</code> and <code>${env.NEXUS_PASSWORD}</code> to read environment variables. This is a **template example**; never commit a file containing real secret values. In production, use **two separate publisher identities** for snapshots and releases if possible, each restricted to write permissions on its own repository. If using Nexus-specific tokens, username/token values must follow the instance's authentication mechanism.

On CI runners, keep <code>settings.xml</code> readable only by the authorized job and never print it to logs. A project can reference a dedicated settings file with <code>-s</code>; the CI release account should not be exposed to snapshot-publishing pipelines.

~~~bash
# Run in the Java project workspace after CI has injected secrets.
mvn -B -ntp -s ./ci-settings.xml clean deploy
~~~

Use HTTPS to Nexus with valid certificates only. Do not disable TLS checks to bypass certificate errors, do not pass secrets in command-line flags like <code>-Dpassword=...</code>, and avoid printing Maven debug logs containing auth config. Passwords stored in a developer's <code>~/.m2/settings.xml</code> should be encrypted/protected per appropriate Maven tools and policies.

### Reference Table of IDs, URLs, and Credentials

| Location | Example Value | Meaning |
|---|---|---|
| <code>distributionManagement/repository/id</code> | <code>nexus-releases</code> | Credential lookup key for releases |
| <code>distributionManagement/snapshotRepository/id</code> | <code>nexus-snapshots</code> | Credential lookup key for snapshots |
| <code>settings.xml/servers/server/id</code> | <code>nexus-releases</code> | Credentials used when uploading releases |
| <code>settings.xml/servers/server/id</code> | <code>nexus-snapshots</code> | Credentials used when uploading snapshots |
| <code>distributionManagement/.../url</code> | <code>/repository/maven-releases/</code> | HTTP upload destination |

A common mistake is declaring <code>id=nexus-release</code> in the POM while settings only defines <code>id=nexus-releases</code>; Maven fails to retrieve the intended credentials even though the URL is valid. Match IDs **character for character**.

## 7. Publishing a Maven Project with `mvn deploy`

### Step 1 — Pre-Run Preparation

Confirm Nexus has **maven2 hosted** repositories for releases and snapshots, appropriate version/layout/deployment policies, available blob store capacity, and upload privileges for the publisher account. On the build machine, verify:

~~~bash
mvn -version
git rev-parse HEAD
~~~

Maven/JDK must match the POM and plugins. The Git command records the exact commit; pipelines should record the **full commit SHA** to link artifacts to source code.

### Step 2 — Build, Test, and Deploy

~~~bash
mvn -B -ntp -s ./ci-settings.xml clean deploy
~~~

Flags:

- <code>-B</code>: non-interactive (batch mode), suitable for CI.
- <code>-ntp</code>: suppresses download progress messages.
- <code>-s</code>: uses the prepared Maven settings file.
- <code>clean</code>: deletes previous build outputs before running the lifecycle (assuming Maven Clean Plugin is configured/resolved).
- <code>deploy</code>: executes the lifecycle through the deploy phase, invoking Deploy Plugin to upload artifacts/POMs to Nexus.

A successful deploy should log uploaded files and finish with **BUILD SUCCESS**. If the project also attaches <code>sources</code>, <code>javadoc</code>, checksums, or artifact signatures via other plugins, those extras are published only if generated and properly attached to the project.

**Do not equate BUILD SUCCESS with production release.** The build could be on a development branch without integration tests or approvals. Release management/CD must pick only verified artifacts to promote to staging/production.

### Step 3 — Verify Output in Nexus

Open **Browse** or **Search** in Nexus, select the target hosted repository, and check:

~~~text
Repository: maven-releases
groupId:    com.example
artifactId: catalog-api
version:    1.4.0

Maven path:
com/example/catalog-api/1.4.0/catalog-api-1.4.0.jar
com/example/catalog-api/1.4.0/catalog-api-1.4.0.pom
~~~

Verify the corresponding assets can be **re-downloaded** from the repository endpoint using a read-authorized user, then compare the SHA-256 checksum against the newly built artifact. If Nexus lists the component yet the payload fails to download, check the blob store, read permissions, logs, and metadata; UI visibility alone does not prove a complete publish.

Read-only example for a public repository or a URL where the client has read permission:

~~~bash
sha256sum target/catalog-api-1.4.0.jar

curl --fail --location --show-error --silent \
  -o /tmp/catalog-api-1.4.0-from-nexus.jar \
  "https://nexus.example.internal/repository/maven-releases/com/example/catalog-api/1.4.0/catalog-api-1.4.0.jar"

sha256sum /tmp/catalog-api-1.4.0-from-nexus.jar
~~~

For private repositories, the <code>curl</code> command above returns HTTP 401/403 without credentials; use an authorized account, an organization-approved auth method, or a Maven consumer with a valid <code>settings.xml</code>. Never embed passwords directly in the URL. Compare checksums only between **identical artifact types**, such as the packaged JAR, not against the POM.

## 8. How Snapshot Publishing Differs from Release Publishing

Suppose you update <code>pom.xml</code> to:

~~~xml
<version>1.5.0-SNAPSHOT</version>
~~~

When running the Maven <code>deploy</code> lifecycle, Maven selects the URL in <code>snapshotRepository</code>. A unique snapshot may be published with a timestamped filename:

~~~text
catalog-api-1.5.0-20261130.031000-2.jar
catalog-api-1.5.0-20261130.031000-2.pom
maven-metadata.xml
~~~

The filename above only illustrates the mechanism; **do not compute timestamps manually** from pipeline clock time to guess which artifact file was created. Inspect the uploaded metadata, actual timestamped version/build number, and checksum.

| Aspect | Snapshot | Release |
|---|---|---|
| <code>project.version</code> | <code>1.5.0-SNAPSHOT</code> | <code>1.4.0</code> |
| Publish target | Hosted snapshot | Hosted release |
| Mutability | Updates across subsequent builds | Should remain immutable |
| Typical config | Version policy Snapshot; upload/metadata per policy | Version policy Release; disable redeploy |
| Purpose | Integration testing, continuous development | Verified releases, traceable deployments |
| Evidence to record | CI run, commit, timestamped snapshot, SHA-256 | CI run, commit, coordinates, and SHA-256 |

If a pipeline attempts to deploy <code>1.5.0-SNAPSHOT</code> to a Release hosted repo, Nexus rejects it due to **version policy**. Once release <code>1.4.0</code> exists and redeploy is disabled, uploading the same asset again is rejected. **Do not loosen policies just to let an old CI job re-run**; check the version, checksum, and release management strategy.

## 9. When to Use `deploy:deploy-file`?

The <code>deploy:deploy-file</code> goal handles cases where a JAR/WAR/file was built outside Maven or a third-party artifact needs to be imported into a hosted repository under a controlled workflow. It is **not** a default replacement for running <code>mvn deploy</code> on a full Maven project.

Example: an approved third-party library <code>vendor-lib-1.0.0.jar</code> has no original Maven project. Illustrative command with **Maven Deploy Plugin 3.2.0**:

~~~bash
mvn -B -ntp -s ./ci-settings.xml \
  org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file \
  -Dfile=./vendor-lib-1.0.0.jar \
  -DgroupId=com.example.vendor \
  -DartifactId=vendor-lib \
  -Dversion=1.0.0 \
  -Dpackaging=jar \
  -DrepositoryId=nexus-releases \
  -Durl=https://nexus.example.internal/repository/maven-releases/ \
  -DgeneratePom=true
~~~

**Important parameters:**

| Parameter | Meaning |
|---|---|
| <code>-Dfile</code> | Path to the existing artifact |
| <code>-DgroupId</code>, <code>-DartifactId</code>, <code>-Dversion</code> | Maven coordinates of the artifact |
| <code>-Dpackaging</code> | Artifact type, e.g., JAR |
| <code>-DrepositoryId</code> | Lookup key in <code>settings.xml/servers/server/id</code> |
| <code>-Durl</code> | Target **hosted repository** endpoint |
| <code>-DgeneratePom=true</code> | Generates a minimal POM when no original POM is provided |
| <code>-DpomFile</code> | Uses an existing POM to preserve real metadata and dependencies |

**Metadata warning:** an auto-generated POM is minimal and may omit real dependencies, licenses, SCM info, and required library attributes. If the vendor published a standard POM, prefer supplying <code>-DpomFile=...</code> and verifying coordinates before upload; do not rely on a generated POM to mask missing metadata for an unverified package.

**Provenance warning:** import third-party libraries only after verifying the download source, checksums/signatures if available, licenses, and security rules. Never upload a JAR from an untrusted source just to "make Maven resolve it."

If you also need to publish classifiers such as sources or javadoc, Maven Deploy Plugin has matching options whose syntax depends on the plugin branch. Check documentation for your exact version and confirm every secondary artifact actually exists and shares the exact GAV.

## 10. Advanced Deploy Parameters Commonly Used in CI

### Controlled Deploy Target Overrides

In Maven Deploy Plugin 3.x, you can specify an alternate target via:

~~~bash
mvn -B -ntp -s ./ci-settings.xml clean deploy \
  -DaltDeploymentRepository=nexus-releases::https://nexus.example.internal/repository/maven-releases/
~~~

The 3.x syntax is <code>id::url</code>. In older 2.x branches, the syntax was <code>id::layout::url</code>; do not apply that legacy syntax to plugin 3.x.

Besides <code>altDeploymentRepository</code>, plugin 3.x supports <code>altReleaseDeploymentRepository</code> and <code>altSnapshotDeploymentRepository</code> to select targets by version type. These are useful for specialized pipelines, though for normal workflows **declaring a clear, stable <code>distributionManagement</code>** reduces the risk of publishing to the wrong environment.

**Do not allow unauthorized users to change deploy URLs** in a job with strong upload privileges. Combining a valid credential ID with an unexpected URL can send artifacts or credentials to the wrong place; CI must pin and validate target URLs prior to execution.

### Multi-Module Maven Builds

In a multi-module reactor build, each module produces its own POM/JAR. Deploy Plugin's <code>deployAtEnd</code> parameter **defers uploads until the end of the multi-module build**:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-deploy-plugin</artifactId>
  <version>3.2.0</version>
  <configuration>
    <deployAtEnd>true</deployAtEnd>
  </configuration>
</plugin>
~~~

This helps prevent early modules from uploading if later modules fail. However, **deployAtEnd does not create an atomic transaction** on Nexus: some uploads may finish before another fails, and the plugin does not automatically roll back the already-published batch. Multi-module releases require thorough pre-checks and a recovery procedure for partial releases.

### Skipping Deploy and Retries

Some pipelines only build/test without publishing. <code>-Dmaven.deploy.skip=true</code> skips the deploy goal; the 3.x line also supports version-type values like <code>releases</code> or <code>snapshots</code>. To retry transient network failures, the plugin offers <code>retryFailedDeploymentCount</code> depending on version. Do not abuse retries for permission or version-policy errors that will deterministically fail again.

## 11. CI/CD: Publish Only Verified Artifacts

A typical pipeline:

~~~mermaid
flowchart TD
    A["Checkout specific commit"] --> B["Verify version / branch / permissions"]
    B --> C["Build + unit/integration tests"]
    C --> S["Security/license policy and mandatory gates"]
    S --> D["mvn clean deploy with CI credentials"]
    D --> V["Re-download, compare checksum, check metadata"]
    V --> R["Write build record / release manifest"]
    R --> E["CD selects approved artifact"]
~~~

Example role separation:

| Identity | Nexus Permissions | Tasks |
|---|---|---|
| **CI snapshot publisher** | Read dependencies; <code>add/edit</code> on target snapshot hosted repo | Publish in-development builds |
| **CI release publisher** | Read dependencies; <code>add</code> on release hosted repo per policy | Publish approved releases |
| **Developer/consumer** | <code>read</code> on required repositories | Download dependencies, no upload |
| **CD deployer** | <code>read</code> on target release artifacts | Deploy selected binaries |
| **Nexus admin** | Administrative rights via separate role | Configure repos, RBAC, retention, backup |

Keep secrets in the CI secret manager; avoid admin tokens, long-lived shared tokens, or printing passwords to logs. On ephemeral runners, generate <code>settings.xml</code> only for the duration of the job, set restrictive file permissions, and delete it during runner cleanup. Separate **dependency read** credentials for groups/proxies from **artifact write** credentials for hosted repos; a single settings file may define multiple <code>server</code> IDs, each scoped with least privilege.

### Metadata to Record After Each Publish

~~~yaml
build:
  project: "catalog-api"
  git_commit: "FULL_COMMIT_SHA"
  ci_run: "482"
  maven_version: "ACTUAL_VERSION"
artifact:
  coordinate: "com.example:catalog-api:1.4.0"
  repository: "maven-releases"
  sha256: "SHA256_OF_PUBLISHED_JAR"
quality:
  tests: "PASSED_OR_PENDING"
  policy: "PASSED_OR_PENDING"
release_approval: "PENDING"
~~~

This is an **illustrative record**, not a mandatory Nexus configuration. Populate fields from actual CI/Nexus outputs; never mark <code>PASSED</code> before checks actually execute. For snapshots, include the timestamped version and metadata so exact binaries can be reproduced.

## 12. Diagnosing Maven Deploy Errors Layer by Layer

| Symptom | Possible Cause | First Check |
|---|---|---|
| <code>repository element was not specified</code> or missing repository | Missing <code>distributionManagement</code> or alt repository | Inspect effective POM, <code>repository</code>/<code>snapshotRepository</code> config |
| HTTP 401 | Wrong credential ID, expired token, or realm mismatch | Compare POM <code>id</code> and settings <code>server.id</code>; check account |
| HTTP 403 | Account authenticated but lacks upload/edit privilege | Check role on target hosted repo, Nexus logs, and CI permissions |
| HTTP 400 when uploading snapshot/release | Mismatched version policy or layout policy; invalid metadata/coordinates | Check <code>project.version</code>, hosted format/version policy |
| HTTP 405 or method error | Wrong URL pointing to group/proxy/read-only, or reverse proxy blocks PUT | Verify hosted URL, HTTP method, and deployment policy |
| HTTP 409, redeploy error, artifact already exists | Release hosted repo forbids overwrite or build conflict | Compare version/checksum; pick a new version if needed |
| <code>PKIX path building failed</code> | TLS certificate/CA not trusted by JVM | Check certificate chain, JDK truststore, and reverse proxy |
| Timeout, connection refused | DNS, firewall, Nexus offline, overloaded network/DB/blob store | Check endpoint from runner, logs, and infrastructure health |
| Upload finished yet consumer cannot see it | Group excludes hosted repo, wrong mirror, Maven cache, or snapshots disabled | Check <code>settings.xml</code>, metadata, and access logs |
| UI lists component yet JAR fails to download | Unreadable blob store, broken metadata/asset, missing read permission | Test real download, check checksum, logs, and backend storage |
| One module in reactor missing artifact | Plugin binding/skipped module, earlier build failure, or deployAtEnd | Read reactor summary and upload logs per module |

**Lesson from HTTP status codes:** 401/403 usually point to authentication/authorization; 400 may come from format/version policies; 5xx calls for checking Nexus, DB, blob store, or reverse proxy. These are **triage hints**, not substitutes for detailed logs and live request verification.

### Minimal Investigation Path

1. Record <code>mvn -version</code>, plugin version, command, CI run, commit, and POM version.
2. Confirm the **hosted URL** and Version/Deployment policies in Nexus.
3. Confirm the service account, <code>server.id</code>, and appropriate <code>add/edit</code> permissions.
4. Inspect Maven logs and HTTP status; correlate timestamps with Nexus logs.
5. If upload succeeded, re-download the exact asset and verify SHA-256.
6. If consumers fail, check the read endpoint, group membership, metadata, and an isolated local cache.

Do not fix deploy errors by granting <code>nx-admin</code> to CI or enabling anonymous write. Never modify blob store or database internals directly to "place files in Nexus"; Maven Deploy Plugin and repository protocols are the controlled integration path.

## 13. Comprehensive Practical Scenario

**Context:** the <code>catalog-api</code> development team needs to publish two artifact streams:

- <code>1.5.0-SNAPSHOT</code> from the integration branch for QA testing.
- <code>1.4.0</code> from an approved commit/tag for staging and production distribution.

**Requirements:** both streams use Maven Deploy Plugin, target the right hosted repositories, never overwrite releases, and retain content-verification evidence.

Execution:

1. Verify Nexus has <code>maven-snapshots</code> (Version policy Snapshot) and <code>maven-releases</code> (Version policy Release); both are **maven2 hosted**.
2. Create separate snapshot and release publisher service accounts/roles with least privilege.
3. Configure <code>distributionManagement</code> with both endpoints and matching <code>id</code> values.
4. Provision <code>settings.xml</code> on the runner from the secret store; match <code>server.id</code> and never log secrets.
5. Deploy <code>1.5.0-SNAPSHOT</code>; locate timestamped assets and <code>maven-metadata.xml</code> in the snapshot hosted repo.
6. Deploy <code>1.4.0</code> after passing test gates; locate the JAR/POM in the release hosted repo.
7. Re-download the published artifact and compare SHA-256 against the exact build output.
8. Attempt to re-upload release <code>1.4.0</code> in a **test repository** with disable-redeploy policy: confirm it is rejected.
9. Test with a read-only consumer account: verify it resolves with read permissions and cannot publish.
10. Record a release manifest linking Git commit, CI run, POM coordinates, Nexus repository, checksum, test results, and approval.

**Acceptance criteria:** both artifact types land in their respective hosted repos; snapshots have valid metadata; releases cannot be overwritten; CI permissions are scoped; all key artifacts match checksums upon re-download and trace back to commits.

## 14. Key Takeaways and Self-Check Questions

| Question | Answer Guidance |
|---|---|
| Does <code>mvn install</code> publish artifacts for the team? | No. It installs into the local Maven repository; remote publishing requires <code>deploy</code>. |
| How does <code>distributionManagement</code> differ from <code>repositories</code>? | One specifies **where to publish**, the other **where to resolve dependencies**. |
| Is <code>server.id</code> a Nexus URL? | No. It is the key Maven uses to look up credentials in settings. |
| Why maintain separate hosted repos for snapshots and releases? | The two version types have different publishing, overwrite, and retention policies. |
| Why shouldn't <code>deploy:deploy-file</code> replace <code>mvn deploy</code> on every project? | It handles pre-built files and usually lacks the project's full lifecycle and POM context. |
| Does <code>deployAtEnd</code> guarantee atomic uploads? | No. It defers uploads, and does not automatically roll back partial successes. |
| How do you reliably verify a publish? | Check logs, query the target hosted repo, re-download JAR/POM and compare checksums, and record CI run/commit. |

## 15. Checklist Before Enabling a Production Publishing Pipeline

- [ ] Nexus has separate **maven2 hosted** repos for releases and snapshots with correct URLs and version policies.
- [ ] POM declares <code>distributionManagement</code>; the module's effective POM contains the expected URLs.
- [ ] Maven Deploy Plugin version matches Maven/JDK, and flag syntax matches that version line.
- [ ] <code>settings.xml</code> has <code>server.id</code> matching repository IDs; secrets are securely provisioned by CI.
- [ ] Service accounts have least-privilege access; no admin credentials and no anonymous uploads.
- [ ] Build/test/security policies pass before release publishing is permitted.
- [ ] Verified <code>mvn clean deploy</code> into the proper hosted repo, checking JAR/POM/metadata and checksums.
- [ ] Verified consumer read permissions and group/proxy resolution where needed.
- [ ] Releases forbid arbitrary redeploys; snapshots have controlled retention/cleanup.
- [ ] Version, commit, CI run, checksum, and storage location are recorded for release or rollback traceability.

Maven Deploy Plugin bridges **build outputs** to the **Nexus artifact repository**. A reliable publish pipeline requires accurate target configuration, scoped credentials, post-upload artifact verification, and version provenance tracking. With these in place, CI/CD can distribute Maven artifacts repeatably while preserving auditability, release control, and recovery.

## 16. References

1. [Apache Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html): purpose of the deploy phase and deploy-file.
2. [Apache Maven Deploy Plugin — deploy:deploy](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html): 3.x parameters, altDeploymentRepository, deployAtEnd, and skip.
3. [Apache Maven Deploy Plugin — deploy:deploy-file](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-file-mojo.html): parameters for uploading pre-built files.
4. [Apache Maven — Deploying over HTTP, FTP and SSH](https://maven.apache.org/guides/mini/guide-deployment-transports.html): link between distributionManagement and Maven settings credentials.
5. [Sonatype Nexus Repository — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): hosted repositories and configuring Maven with Nexus.
6. [Sonatype Nexus Repository — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Version/Deployment policies and repository fields.

These links are learning references for core mechanics; in production deployments, verify behavior against the exact versions and editions of Maven, Deploy Plugin, and Nexus Repository in use.
