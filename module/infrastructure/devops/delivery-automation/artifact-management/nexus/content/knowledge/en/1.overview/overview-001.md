# What Is Nexus Repository and Its Role in Build Artifact Management

> **Chapter:** Overview  
> **Module Scope:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts across the build and release chain; from hosted/proxy/group repositories, Maven, npm, and Docker to access permissions, retention policies, CI/CD, backups, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what an **artifact** is, why a dedicated artifact repository is needed, and which problems Nexus Repository solves.
2. Distinguish between **hosted**, **proxy**, and **group repositories** and choose the appropriate type for publishing or downloading dependencies.
3. Describe an artifact's journey from source code, CI build, and Nexus to deployment environments.
4. Identify the foundational operational requirements for Nexus: versioning, access permissions, integrity, retention policies, backups, and monitoring.

## 1. From Source Code to Build Artifacts

In a software development system, source code is typically stored using Git. However, what gets deployed or consumed by another application is usually the **output of the build process** (build artifact), for example:

| Ecosystem | Artifact examples | Typical consumers |
| --- | --- | --- |
| Java/Maven | JAR, WAR, POM files | Java applications, build jobs, deployment servers |
| JavaScript/npm | npm packages as tarballs and package metadata | Node.js applications, frontends, internal libraries |
| Container/Docker | Images consisting of a manifest and layers | Kubernetes, Docker Engine, CD systems |
| Other packaging formats | Distributions, libraries, installer packages | Respective deployment systems or development teams |

An **artifact** is an output that can be stored, identified, downloaded, and reused in the development/release process. A single build can produce multiple artifacts; for instance, a Java service can generate a JAR, test reports, and a container image. Not every output needs to go into the same type of repository.

**Scenario:** Team A builds a shared Java library. Teams B and C need that library to build their products. If each team copies the JAR file via a shared folder or rebuilds it from Git, it is easy to run into "works on my machine" issues, use the wrong version, or lose track of which file went to production. An artifact repository enables teams to publish a clearly named version and download the exact version when needed.

Artifact management must answer practical questions:

- **Where to get it?** Which endpoint serves the package or image?
- **Which version to get?** Which version, Maven coordinates, npm package name, or image digest?
- **Who can publish or download?** How are read/write permissions controlled?
- **Can it be reproduced and verified?** Does the data have checksums, provenance, and corresponding pipeline history?
- **How long to keep it?** Which versions must be retained for rollback; which ones can be cleaned up?

## 2. What Is Nexus Repository?

**Sonatype Nexus Repository** is a **repository manager**: a centralized system for storing, serving, and controlling artifacts, packages, and container images using the protocols/formats familiar to build tools. Instead of each project managing a folder of build outputs or accessing every public registry directly, the organization uses repositories on Nexus as a shared hub.

Nexus has a distinct role compared to adjacent tools:

| Component | Primary responsibility | Example question it answers |
| --- | --- | --- |
| **Git** | Stores source code and change history | Which commit is the source code at? |
| **CI** (Jenkins, GitLab CI, etc.) | Runs tests, builds, packages, publishes | Which job built the artifact? |
| **Nexus Repository** | Stores and distributes artifacts by format, permissions, and version | Where is artifact version 1.4.0 downloaded from? |
| **CD / runtime platform** | Delivers the selected version to environments and runs the application | Which artifact is running in staging/production? |

Nexus **does not replace Git, CI, or the deployment system**. CI still performs the build and publish steps, while Nexus receives the artifact and serves subsequent downloads. Certain security testing, release control, or version promotion capabilities may require add-on products or separate integrations; you should not assume that storing an artifact in Nexus means it has already been vulnerability-scanned or approved.

### Key Concepts to Know

- **Repository:** A store with a specific name, type, and format, such as a Maven hosted repository or an npm proxy repository.
- **Format:** The rules of a package ecosystem, such as Maven, npm, and Docker. You cannot assume a Maven endpoint speaks the Docker protocol.
- **Component:** The logical package unit managed by Nexus (format-dependent), such as a package bound to a version.
- **Asset:** A file or object belonging to a component, such as a JAR, POM, or associated metadata. How components/assets are modeled varies by format.
- **Blob store:** The storage area for binary data that repositories are configured to use. Blob store configuration and backups must stay synchronized with repository management data/metadata.
- **Repository endpoint:** The address a client connects to for downloading or publishing. For Docker, the endpoint typically requires configuring an appropriate connector or reverse proxy for the Docker Registry API.

One way to visualize the data flow:

~~~mermaid
flowchart LR
    G["Git / source code"] --> C["CI: test, build, package"]
    C --> H["Nexus: hosted repositories"]
    U["External upstream registries"] --> P["Nexus: proxy repositories"]
    H --> R["Nexus: group repositories"]
    P --> R
    R --> D["Consuming CI / developers"]
    H --> CD["CD fetches selected artifact"]
    CD --> E["Staging / Production"]
~~~

The diagram is a conceptual model. In practice, each format has its own repositories/endpoints; CD can also pull from a group or hosted repository depending on policy.

## 3. Hosted, Proxy, and Group: The Three Core Repository Types

These are the three repository types you will encounter regularly when operating Nexus.

| Type | What does it do? | Use cases | Publish here? |
| --- | --- | --- | --- |
| **Hosted** | Stores artifacts actively uploaded by the organization | Internal JARs, internal npm packages, service Docker images | **Yes**, if format and permissions allow |
| **Proxy** | Represents an upstream registry; downloads and caches content on demand | Maven Central, public npm registry, upstream Docker registry | **No**, not used as an internal package publish target |
| **Group** | Provides a single aggregated read endpoint across multiple member repositories of the same format | Gives developers/CI one URL to resolve both internal and external packages | Usually **no**; publish to the target hosted repository |

### 3.1. Hosted Repository: Where Team Outputs Are Stored

Maven configuration example:

- **maven-releases**: receives stable release versions such as 1.4.0.
- **maven-snapshots**: receives in-development versions such as 1.5.0-SNAPSHOT.

A Java team builds a shared library, CI runs tests, and then deploys the JAR/POM to the appropriate hosted repository. Other projects can download the published version without rebuilding from source.

For npm, you can use **npm-hosted** to publish internal packages. For Docker, use **docker-hosted** to receive images built by pipelines. Repository names are illustrative conventions, not mandatory Nexus names.

### 3.2. Proxy Repository: The Dependency Caching Hub

For example, **maven-central-proxy** points to Maven Central. When a client requests a dependency that is not yet cached or needs revalidation per cache rules:

1. The client sends a request to the Nexus endpoint.
2. Nexus looks up the content/metadata in the cache and applies the cache policy.
3. When needed, Nexus sends a request to upstream; eligible content is stored/updated in Nexus.
4. Nexus returns the content to the client.

As a result, the enterprise can reduce direct Internet access, centralize upstream control, and improve speed for repeated downloads. **Proxy does not mean "every dependency can always be downloaded when the Internet is down"**: uncached packages, expired metadata, or deleted content may still require upstream access. Actual behavior also depends on cache configuration, networking, access permissions, and upstream status.

### 3.3. Group Repository: One URL for Multiple Read Sources

For example, **maven-public** aggregates **maven-releases**, **maven-snapshots**, and **maven-central-proxy**. Clients only need a single endpoint for most dependency resolution operations.

Member ordering and resolution rules can affect which source serves a response when package coordinates collide. Avoid placing the same coordinates/version with different content in multiple repositories; naming, versioning, and group membership design must be consistent.

**Practical rule:** clients typically **read from a group**; pipelines **publish to hosted**. Each format should have endpoints configured properly for its corresponding client. A Docker group may require its own Docker endpoint and connector/reverse proxy configuration.

## 4. Where Does Nexus Sit in the Build and Release Chain?

Suppose a company develops the **inventory-api** service version **1.4.0**.

1. **Commit and CI trigger.** A developer pushes a commit; CI checks out the exact revision.
2. **Build and test.** CI compiles, runs tests, and packages a JAR and/or Docker image.
3. **Build identification.** The pipeline records the version, commit, build ID, and checksum/image digest; it may generate an SBOM or provenance if required by the process.
4. **Publish to a hosted repository.** CI uses an account with only the required write permissions to upload the artifact.
5. **Consume via Nexus.** Another pipeline downloads the exact Maven coordinates or the exact image tag/digest. External dependencies can be resolved through proxy/group repositories.
6. **Deploy.** CD selects the tested artifact and deploys the exact same content sequentially across environments.
7. **Monitor and roll back.** When recovery is needed, CD reuses the version/digest retained in the repository.

A key operational principle is **build once, deploy many**: the exact same verified artifact is promoted through staging and then production, rather than rebuilding separately in each environment and accidentally producing different content. Nexus contributes by storing and distributing build outputs, while the pipeline must actively ensure identification and prevent overwriting releases.

### Why Not Just Use Temporary CI Artifacts?

Temporary CI artifacts are usually tied to job retention periods, runner infrastructure, or pipeline-scoped access permissions. A dedicated repository manager provides standard endpoints for each package manager, access governance, cache management, and retention policies independent of a single CI job's lifecycle. Both storage types can coexist: CI retains logs/reports for testing; Nexus retains outputs that need sharing, releasing, or long-term use.

## 5. Three Practical Interaction Examples

The URLs below are **illustrative**. Repository paths, usernames, Docker endpoints, and HTTPS certificates must match your actual Nexus configuration. Do not commit passwords or tokens to Git; use CI secret mechanisms.

### 5.1. Maven: Publish JAR to Hosted, Download Dependencies from Group

A Maven project can specify its deployment target in **pom.xml**:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Credentials are provided via **settings.xml** in the build environment, with server IDs matching the IDs in the deployment configuration:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>CI_USER_FROM_SECRET</username>
      <password>CI_TOKEN_FROM_SECRET</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>CI_USER_FROM_SECRET</username>
      <password>CI_TOKEN_FROM_SECRET</password>
    </server>
  </servers>
</settings>
~~~

These are placeholder values; the pipeline must securely generate/provide the settings file from secrets and restrict file read permissions. A common publish command is:

~~~bash
mvn -B -s /path/to/ci-settings.xml clean deploy
~~~

Maven's **deploy** lifecycle runs the required phases before uploading. For a regular version like **1.4.0**, Maven uses the release repository; for **1.5.0-SNAPSHOT**, it uses the snapshot repository as configured. Dependency resolution can be configured via mirrors/groups in `settings.xml`, for example pointing to **maven-public**; **distributionManagement** only specifies the publish destination and does not automatically configure all dependency downloads.

### 5.2. npm: Group for Installing, Hosted for Publishing

For example, when an organization has **npm-group** aggregating **npm-hosted** and **npm-proxy**:

~~~bash
npm ci --registry=https://nexus.example.com/repository/npm-group/
npm publish --registry=https://nexus.example.com/repository/npm-hosted/
~~~

The first command installs dependencies according to the lockfile and configured registry; the second command publishes the current package to the hosted registry provided the account has write permissions and valid authentication. Check URLs stored in the lockfile, package scopes, auth/token configuration, and version rules; do not assume a CLI registry override automatically rewrites all URLs locked in the lockfile.

### 5.3. Docker: Publish an Image Then Pull the Exact Version

Suppose the Docker hosted registry is exposed via **nexus.example.com:5000** with TLS and a configured Docker connector/reverse proxy:

~~~bash
docker build -t inventory-api:1.4.0 .
docker tag inventory-api:1.4.0 nexus.example.com:5000/team/inventory-api:1.4.0
docker login nexus.example.com:5000
docker push nexus.example.com:5000/team/inventory-api:1.4.0
docker pull nexus.example.com:5000/team/inventory-api:1.4.0
~~~

The **docker login** command prompts for credentials in interactive environments; in CI, use secrets and an authentication method that does not expose passwords in logs (such as the **--password-stdin** option). Do not assume that Maven-style paths like **/repository/.../** are also Docker Registry API addresses. Docker is typically accessed via a separately configured host/port or reverse proxy route.

**Note:** A Docker **tag** can be reassigned to point to a different image if policy allows. When deploying immutable content is required, record the **image digest** after pushing and prefer deploying by digest, combined with a no-overwrite policy for releases.

## 6. Version Management, Integrity, and Traceability

Nexus stores versions, but traceability quality also depends on how the organization handles **naming**, **publishing**, and **recording metadata** in pipelines.

| Aspect | Recommended practice | Risk if ignored |
| --- | --- | --- |
| Version | Use consistent conventions (Maven versions, npm SemVer, Docker tags) | Cannot distinguish test builds from release builds |
| Immutability | Do not overwrite release versions; for containers, store digests | Same version name but changed content |
| Source-build linkage | Attach commit SHA, CI run ID, and version to build metadata or release records | Unknown which source code produced an artifact |
| Integrity | Verify checksums/digests on distribution; use signing/signature verification when required by process | Failing to detect unexpected or altered content |
| Access | Separate read, publish, and admin permissions; grant permissions per repository | Build accounts can delete/modify artifacts out of scope |
| Retention | Clearly define lifetimes for snapshots, caches, and still-deployed releases | Running out of disk space or losing versions needed for rollback |

**Release** and **snapshot** carry specific meaning in Maven: releases are ideally published once and kept unchanged; snapshots support continuous development and can change across builds. For npm, published versions should be paired with a policy disallowing replacement of published releases. For Docker, tags are human-readable, but digests are a stronger content identifier.

The fact that Nexus can store checksums or display asset metadata **does not replace** an artifact provenance governance process. Signing, SBOMs, vulnerability scanning, and release gating policies must be designed around organizational requirements; specific capabilities depend on Nexus version/edition and integrated tools.

## 7. What Matters When Operating Nexus?

Although this is an overview lesson, operating an artifact repository does not stop at creating three repository types.

### 7.1. Permissions and Access Secrets

- Grant **read permissions** to developers/CI consuming packages; grant **write permissions** only to the appropriate hosted repository for release pipelines; restrict admin accounts.
- Use service accounts or tokens/credentials stored in CI secret managers with an appropriate rotation policy.
- Enable HTTPS, manage certificates, and avoid exposing internal repositories publicly. For Docker, verify TLS/connector settings and client permissions at the registry endpoint.
- Capture publish, delete, and authentication failure events via appropriate logs/monitoring.

### 7.2. Storage Capacity and Retention Policies

Hosted repositories accumulate builds over time; proxy repositories accumulate cached content. Clearly define which policies apply to unused snapshots, stale caches, and end-of-life releases. Do not apply cleanup mechanically across every repository: a version currently running in production or needed for rollback may need to be kept longer than test builds.

Cleaning up metadata/assets, blobs, and reclaiming physical disk space can involve separate steps/tasks depending on configuration and Nexus version; after changing policies, monitor both artifact counts and actual storage consumption.

### 7.3. Backup and Recovery

Recovery capability requires consistent backups of **component/metadata data** and **blob stores**, along with the configuration and details needed to rebuild the service. Copying only the blob store cannot be considered a complete backup. Exact backup procedures depend on the Nexus version, storage architecture, and corresponding documentation; test restores regularly to verify them.

A repository manager outage can block many pipelines simultaneously. Operations should monitor disk space, response latency, download/publish error rates, upstream connectivity, service health, and recovery readiness.

### 7.4. Common Errors and Initial Investigation Steps

| Symptom | Hypotheses to check first |
| --- | --- |
| Maven returns **401/403** on deploy | Wrong credentials, mismatched server ID in settings, or missing write permission |
| Maven receives **404** when downloading dependencies | Wrong URL/group, missing package, wrong version, or group member configuration |
| npm dependency install fails | Registry/auth config, lockfile, upstream proxy, or missing package/version |
| Docker push/pull fails | Connector host/port, TLS, registry permissions, image name, or reverse proxy config |
| Public package downloads are slow/timing out | Upstream connectivity, proxy/cache, DNS, networking, or disk capacity |
| Publish succeeds but storage runs out | Blob store, cleanup, version retention policies, and maintenance tasks |

Read the exact HTTP status, client logs, Nexus logs, and repository path before changing permissions or deleting data. **401** usually indicates reviewing authentication, while **403** usually indicates reviewing authorization; however, actual behavior depends on the auth flow, reverse proxy, and how the client sends requests.

## 8. Sample Deployment Model for an Organization

A starter design might look like this:

| Format | Hosted | Proxy | Group for reading |
| --- | --- | --- | --- |
| Maven | maven-releases, maven-snapshots | maven-central-proxy | maven-public |
| npm | npm-hosted | npm-proxy | npm-group |
| Docker | docker-hosted | docker-proxy (when needed) | docker-group (when needed) |

The names above are illustrative only. Each format has different authentication mechanisms, endpoints, and cache behaviors; **do not** mix Maven/npm/Docker into the same repository. A group can include multiple hosted/proxy repositories of the same format, but choosing a group requires considering policy and member ordering.

Permission breakdown example:

- **Developer:** read access to groups; no permission to delete releases.
- **Library build CI:** permission to read dependencies and publish to the hosted repository matching the format/team.
- **CD:** permission to read only the artifacts used for deployment.
- **Nexus administrator:** manages repositories, blob stores, backups, cleanup, roles, and operational audits.

As scale grows, repositories can be separated by product group, sensitivity level, or release environment. Splitting should aid permission and lifecycle control, rather than creating numerous repositories without conventions.

## 9. Scenario Exercise

A company has 15 Java projects, three Node.js frontends, and five services running on Docker. Currently, jobs download packages directly from the Internet, while internal JARs and images are shared via a shared folder. The company wants to reduce repeated downloads, have versioned releases, and achieve reliable rollbacks.

**Minimum design with Nexus:**

1. Create **proxies** for approved external sources: Maven Central and npm upstream; add a Docker proxy if genuinely needed.
2. Create **hosted** repositories to receive release/snapshot JARs, internal npm packages, and service Docker images.
3. Create **read groups** per format to simplify client configuration, and clearly define which hosted repository each pipeline publishes to directly.
4. Configure CI to record version, commit, build ID, and checksum/digest; grant only appropriate publish permissions.
5. Set up retention and backups: keep active releases and rollback versions; clean up snapshots/caches according to tested policies.
6. Test end-to-end: build → publish → download from another machine/CI → deploy staging → roll back to the exact previous version.

**Self-check questions:**

- If a Java team needs to download both public and private libraries through the same URL, which repository type should be configured, and why?
- If CI needs to upload the company's JAR 1.4.0 to Nexus, why not publish it to a proxy?
- Why does having image tag **1.4.0** still not guarantee that two deployments use the same content?
- What problems can occur during recovery if you back up the blob store while skipping metadata?
- When Internet connectivity is lost, why might a proxy be able to download dependency A but fail to download dependency B?

## 10. Key Takeaways

**Nexus Repository is the artifact distribution point between where software is built and where it is consumed/deployed.** Hosted stores internal outputs; proxy accesses and caches upstream registries; group aggregates read sources by format. Combined with CI/CD, Nexus gives build versions clear addresses, enables reuse across environments, and allows controlling permissions, retention periods, integrity, and recovery procedures. The greatest value comes from a **consistent release process**: every artifact has an identity, provenance trace, storage policy, and the exact verified version is deployed.
