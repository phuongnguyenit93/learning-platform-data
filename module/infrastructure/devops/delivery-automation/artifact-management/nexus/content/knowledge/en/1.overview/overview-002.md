# Distributing Internal Libraries and External Dependencies

## 1. Why Does a Software System Need a Place to Distribute Artifacts?

Suppose a company has dozens of Java services, JavaScript web applications, and containerized services. Multiple teams develop in parallel:

- The Java library `com.acme:pricing-core` contains pricing rules used by many Maven services.
- The npm package `@acme/design-system` contains shared UI components for multiple applications.
- The Docker image `payment-api` is built once and deployed across test, staging, and production environments.
- External dependencies include libraries on Maven Central, packages from the npm registry, and images from Docker Hub.

When a team releases `pricing-core:1.4.2`, other teams need to know **where to download the exact version, who is allowed to download it, whether the content has changed, and whether that version has been verified**. Similarly, a build should not depend entirely on the instantaneous availability of public registries. This is the problem of **artifact management and distribution**, a critical link in the build and release chain (software delivery/supply chain).

An **artifact** is an output created or packaged for distribution, reuse, or deployment: `.jar` files, `.pom` files, `.tgz` archives, npm libraries, Docker images, etc. An artifact differs from source code: source code is the input to the build process; an artifact is the result that another process can consume without recompiling from scratch. **Repository** in this lesson refers to an artifact storage repository, not a Git repository containing source code.

| Component | Identifier example | What needs to be controlled |
| --- | --- | --- |
| Maven package | `com.acme:pricing-core:1.4.2` | `groupId`, `artifactId`, version, POM, and transitive dependencies |
| npm package | `@acme/design-system@2.3.0` | Package name, scope, version, metadata, and tarball |
| Docker image | `registry.example.internal:5001/payment-api:1.3.0` | Registry, repository, tag; should also record the immutable **digest** |

In this example, `acme`, `nexus.example.internal`, and `registry.example.internal` are **illustrative names** and should be replaced with your organization's actual names and endpoints.

## 2. Two Distinct Yet Closely Related Distribution Flows

### 2.1. Publishing Internal Libraries for Teams to Share

A team develops a shared library, runs tests, and produces a versioned artifact. CI/CD publishes/deploys that artifact to an internal repository. Other services declare the version they need and download it from the repository instead of copying files manually or pointing directly at the producing team's build directory.

The desired flow is:

1. **Producer** (the library-creating team) builds, tests, versions, and publishes the artifact.
2. **Artifact repository** receives the artifact, stores metadata, enforces write permissions, and provides a stable retrieval address.
3. **Consumer** (the using application) declares the dependency, authenticates if required, downloads the appropriate version, and runs its build.
4. **Release pipeline** uses the exact verified artifact, optionally checking version, checksum, or digest.

Sending JAR files over chat, copying packages into a shared folder, or committing build outputs into Git only solves immediate file sharing; these approaches lack standard mechanisms for managing versioning, transitive dependencies, access permissions, and publish traceability at multi-team scale.

### 2.2. Downloading External Dependencies Proactively

A project often needs dozens or hundreds of direct and transitive packages from Maven Central, the npm registry, or Docker Hub. If every CI runner accesses the Internet directly, the organization can face several issues:

- Builds slow down or fail when upstream is slow, disrupted, rate-limited, or changes access policies.
- Runners repeatedly download the same packages, increasing outbound Internet traffic and making download sources hard to control.
- Build machines in network-restricted environments lack an approved access path.
- It is difficult to know which dependency versions passed through the system and apply centralized control rules.
- When an internal package name matches an external package, misconfigured resolution can create **dependency confusion** risk.

The solution is a unified access point for build tools. An intermediary repository fetches artifacts from external sources when needed and stores a cached copy; on subsequent downloads, it can serve from cache according to metadata and expiration check policies. **Caching increases availability, but does not guarantee every dependency will be downloadable when the Internet is down**: an uncached artifact or one requiring fresh metadata checks may still need upstream access.

## 3. Practical Requirements for a Distribution System

| Challenge | Symptom without management | Requirement |
| --- | --- | --- |
| Availability | CI fails due to upstream outage or a publisher's machine going offline | Stable endpoints, dependency caching, backups, and a recovery plan |
| Consistency | Same name/version with altered content; teams running different builds | Clear versioning, dependency locking, and policies restricting release overwrites |
| Security | Public registry tokens committed to source code; users overwriting shared libraries | TLS, read/write separation, CI-injected secrets, audit logs |
| Origin trust | Unclear which artifacts were built internally vs. sourced externally | Repository classification, upstream source control, and pipeline traceability |
| Performance/cost | Multiple runners repeating identical Internet downloads | Proxy caching, storage monitoring, retention policies |
| Operations | Full disks or backups missing metadata | Disk monitoring, appropriate cleanup, tested backup/restore |

No single tool automatically guarantees all of the above goals. A repository manager centralizes storage and distribution; **testing processes, vulnerability scanning, quality policies, and artifact signing and verification** still must be implemented with appropriate other tools or mechanisms.

## 4. How Sonatype Nexus Repository Solves This Problem

Sonatype Nexus Repository is a **repository manager** capable of serving multiple artifact formats. The three core repository types are:

| Repository type | Function | Example | Notes |
| --- | --- | --- | --- |
| **Hosted** | Stores artifacts published by the organization | `maven-releases`, `npm-hosted`, `docker-hosted` | **Write/publish** target for producers; must control deploys and overwrites |
| **Proxy** | Represents an external registry and stores a cache | `maven-central-proxy`, `npmjs-proxy`, `dockerhub-proxy` | Depends on upstream config, cache, metadata refresh intervals, and networking |
| **Group** | Provides a single **read** endpoint aggregating repositories of the same format | `maven-public`, `npm-group`, `docker-group` | Consumers read through the group; member order can affect package lookup |

A group **is not a separate storage repository** and is normally **not a deploy target**. CI must publish to the appropriate hosted repository. Each format has its own repository and endpoint system: Maven, npm, and Docker cannot be combined into a single group sharing one protocol.

```mermaid
flowchart LR
    Producer["Development team / CI publish"] --> Hosted["Hosted: internal artifacts"]
    Consumer["Applications / CI download dependencies"] --> Group["Group: read endpoint"]
    Group --> Hosted
    Group --> Proxy["Proxy: external dependency cache"]
    Proxy --> Upstream["Maven Central / npm / Docker Hub"]
```

**Reading the diagram:** When a consumer requests `pricing-core:1.4.2`, the group looks in hosted. When a consumer requests a public library not in hosted, the group can look through the proxy; the proxy fetches from upstream if needed. Actual lookup behavior depends on each format's configuration and member ordering. The organization must avoid colliding package names or resolution orders that cause unintended content to be selected.

### Repository Structure Outline by Ecosystem

| Ecosystem | Internal hosted | External proxy | Group for consumers |
| --- | --- | --- | --- |
| Maven | `maven-releases`, `maven-snapshots` | `maven-central-proxy` | `maven-public` |
| npm | `npm-hosted` | `npmjs-proxy` | `npm-group` |
| Docker | `docker-hosted` | `dockerhub-proxy` | `docker-group` |

For Maven, a **release** version like `1.4.2` must have fixed content. A **snapshot** version like `1.5.0-SNAPSHOT` is for development/testing and can be republished per configuration; consumers should understand that snapshots are unsuitable as immutable deployment milestones. A Docker tag like `1.3.0` is only a pointer name to an image and **can technically be reassigned**; when reproducibility is required, store and deploy by `sha256` digest.

## 5. Complete Example: Releasing a Shared Maven Library

The platform team develops `pricing-core` and needs `order-service` to consume it. Assume Nexus has Maven repositories following the model above.

### Step 1: Producer Specifies Where to Publish

In the library's `pom.xml`, `distributionManagement` selects **hosted releases** for stable versions and **hosted snapshots** for development versions:

```xml
<distributionManagement>
  <repository>
    <id>nexus-maven-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-maven-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

The pipeline runs `mvn -B deploy` after ensuring all mandatory tests and quality checks pass. Maven executes the corresponding lifecycle phases and uses the configuration in `distributionManagement` to publish the package. The CI account needs **write permission to the target hosted repository**; you should not grant full Nexus admin rights to a publish job.

In `settings.xml` for CI, `server.id` must match the `id` in `distributionManagement`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-maven-releases</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
    <server>
      <id>nexus-maven-snapshots</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
  </servers>
</settings>
```

This is an illustrative configuration: CI provides `NEXUS_USER` and `NEXUS_TOKEN` through a secret management system. Do not commit real tokens or a `settings.xml` containing passwords into Git; restrict permissions and rotate credentials per organizational policy.

### Step 2: Consumer Uses the Published Artifact

In `order-service`'s `pom.xml`:

```xml
<dependency>
  <groupId>com.acme</groupId>
  <artifactId>pricing-core</artifactId>
  <version>1.4.2</version>
</dependency>
```

Maven can be configured to download via the `maven-public` group using a mirror in the runner's `settings.xml`:

```xml
<mirrors>
  <mirror>
    <id>nexus-maven-public</id>
    <mirrorOf>*</mirrorOf>
    <url>https://nexus.example.internal/repository/maven-public/</url>
  </mirror>
</mirrors>
```

`mirrorOf=*` routes Maven repository requests through this mirror, so the group must be configured to contain **all approved sources** (including required plugin/dependency repositories, plus snapshots if allowed by the organization). If the group only contains releases, projects needing snapshots cannot resolve them even if snapshots exist in another hosted repository. When the group requires login, add a `<server>` with `id=nexus-maven-public` and corresponding **read** permissions. Read credentials should be separated from publish accounts.

### Step 3: Verify Traceability

From `order-service`, it must be possible to determine at a minimum: the `pricing-core` version in use, the pipeline that published that version, the publish timestamp, and the checksum of the downloaded file. For releases, **redeploy/overwrite should be prohibited** after a successful release according to repository capabilities and policy. Source code changes require creating a new version, such as `1.4.3`.

## 6. npm and Docker Examples: Same Problem, Different Protocols

### 6.1. Internal npm UI Library

The package `@acme/design-system@2.3.0` is published to npm hosted; applications install dependencies via the group to fetch both internal and public packages:

```bash
# From the application project; group serves dependency installation.
npm ci --registry=https://nexus.example.internal/repository/npm-group/

# From the library pipeline; hosted is the publish target.
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
```

For npm, configure authentication matching the endpoint and avoid keeping real tokens inside committed `.npmrc` files. `package-lock.json` may store `resolved` URLs from the original registry; before claiming all requests go through Nexus, **inspect the lockfile and CI network logs**. `npm ci` installs according to the lockfile, so switching `--registry` does not always automatically change already-locked URLs.

Use clearly namespaced names (such as the `@acme` scope) and control publish permissions. Simply having a separate group does not eliminate dependency confusion risk if internal names collide with an external registry or if the package manager is misconfigured.

### 6.2. Distributing Docker Images via an Internal Registry

A Docker registry uses endpoints by **hostname and port** (or dedicated hostname), rather than operating with `/repository/...` paths like Maven/npm in Docker CLI commands. For example, suppose there is a hosted write endpoint on port `5001` and a group read endpoint on port `5000`, configured with TLS and appropriate reverse proxy/connectors:

```bash
docker build -t registry.example.internal:5001/payment-api:1.3.0 .
docker login registry.example.internal:5001
docker push registry.example.internal:5001/payment-api:1.3.0

# Consumer pulls via the read endpoint if the group includes docker-hosted.
docker login registry.example.internal:5000
docker pull registry.example.internal:5000/payment-api:1.3.0
```

The two full names differ because the endpoints differ; an image published to hosted can only be pulled through the group if the group is configured to serve that same repository. Ensure the deployment platform has pull permissions, the build machine has push permissions, and record the **image digest** to identify the exact released content. When promoting from staging to production, prefer promoting/deploying the already-tested image rather than rebuilding from a Git branch that may have changed.

## 7. From Repository Model to Controlled CI/CD Process

A practical deployment workflow usually has two main paths:

**Internal publish path:** source code → build/test/scan → produce versioned artifact → publish to hosted → record version, checksum/digest, pipeline, and source commit → make available to consumers.

**Consume path:** read manifest (`pom.xml`, `package.json`, Docker reference) and lockfile if present → send request to group → group checks hosted or proxy → proxy checks cache and upstream per configuration → return artifact to runner.

Principles to apply throughout:

1. **Least privilege:** separate read, publish, and admin permissions; CI jobs use dedicated credentials and are only allowed to write to the exact target repository.
2. **Build reproducibility:** pin dependencies by version, lockfile, or digest; manage plugins, base images, and transitive dependencies; avoid dynamic versions or `latest` in release pipelines.
3. **Content control:** enforce testing, vulnerability scanning, license checks, and approval policies at appropriate stages. Having a package cached in Nexus **does not mean** that package is safe or permitted under all licenses.
4. **Lifecycle management:** separate snapshots from releases, restrict release overwrites, define artifact retention periods and cache cleanup lifetimes. Do not automatically delete versions currently used in production.
5. **Recovery:** back up **both metadata/database and blob store** consistently, along with required configurations and secrets per operational procedures; test restores regularly. Simply copying a binary folder without metadata may be insufficient for recovery.
6. **Observability:** track artifact download success rates, latency, upstream connection errors, storage usage, cache growth rate, and authentication failures.

### Common Misconceptions

| Error-prone practice | Consequence | Corrective action |
| --- | --- | --- |
| Publishing to a group instead of hosted | Deploy request fails | Only publish to a hosted repository with write permission granted |
| Treating snapshots or Docker tags as immutable | Different environments may run different content despite identical labels | Use immutable releases and Docker digests for releases |
| Letting all CI jobs use the Nexus admin account | A leaked secret can affect all repositories | Use per-application accounts/tokens with least privilege |
| Adding every upstream into a group without name controls | Hard to trace which package was selected; risk of name collisions | Standardize namespaces, inspect member ordering and source policies |
| Deleting artifacts strictly by age | Cannot roll back or rebuild old versions | Define retention based on deployment lifecycles and audit needs |
| Treating proxy cache as a complete mirror of upstream | Offline builds fail on uncached packages | Verify cache scope and establish an operational plan when upstream is unavailable |

## 8. Common Troubleshooting Scenarios

**Scenario A — CI receives `401 Unauthorized` or `403 Forbidden` when publishing.** Check whether the job uses the correct hosted endpoint, credentials are supplied and valid, `server.id` in Maven matches, the npm token is bound to the correct registry URL, and the role grants deploy permission rather than read-only. For Docker, verify `docker login` targets the exact host/port used for pushing. Distinguish **authentication** errors (who is connecting) from **authorization** errors (what the account is allowed to do).

**Scenario B — A public dependency returns `404 Not Found`.** Check the identifier and version, repository format, group member list/order, and upstream URL. A proxy may cache not-found responses (negative cache), so even if a new package just appeared upstream, metadata or negative-cache TTL can delay retries from succeeding. Only invalidate/clear cache deliberately after identifying the root cause; do not wipe blob stores indiscriminately.

**Scenario C — Same version behaves differently across runners.** Check whether a snapshot or tag was mutated, dependency lockfiles, mirror/registry configuration, local caches, metadata, and digests. For npm, look for `resolved` URLs still pointing directly to the Internet; for Maven, inspect effective settings and mirrored repositories; for Docker, compare digests instead of just tags.

**Scenario D — CI downloads are slow, `5xx`, or timing out.** Verify whether downloads hit cache or contact upstream, network/TLS/DNS status, external registry rate limits, disk capacity, and Nexus resources. Measure latency and error rates before adjusting cache timeouts or increasing capacity; increasing cache TTL can improve performance at the cost of delayed pickup of new metadata.

## 9. Designing a Minimal Model and Verifying Results

For an organization newly adopting Nexus, start with `maven-releases`, `maven-snapshots`, `maven-central-proxy`, and `maven-public` for Java; expand with hosted/proxy/group sets for npm or Docker as needed. Create a `ci-publisher` account permitted to write to specific hosted repositories and a `ci-consumer` account with read-only access via groups; publish endpoints, versioning rules, permission-request processes, and cleanup/backup plans.

**Suggested lab exercise:** publish `com.acme:pricing-core:1.4.2` from a sample pipeline, configure another application to download via `maven-public`, run a build on a fresh runner, and then disconnect upstream in a lab environment to observe the difference between **cached** and **uncached** dependencies. Next, try republishing the same release to verify that the overwrite policy blocks it and confirm the consumer account lacks publish permission.

Results can be evaluated using verification questions:

- Can consumers declare **a single stable read endpoint** and still properly resolve both internal libraries and public dependencies?
- From an artifact in use, can you trace the **exact version, publish source, and content** via checksum/digest?
- Can only authorized pipelines/accounts publish; are published releases protected from overwrites?
- When upstream temporarily goes down, can cached versions still be downloaded per policy, and are cache limitations clearly documented?
- Does the repository have retention, backup, recovery, and capacity-monitoring policies for long-term operations?

Once these questions can be answered, Nexus has become a managed artifact distribution point in your CI/CD chain: internal libraries have a clear release channel, external dependencies are retrieved in a controlled way, and builds/deployments have a stronger foundation for reproducibility and provenance verification.
