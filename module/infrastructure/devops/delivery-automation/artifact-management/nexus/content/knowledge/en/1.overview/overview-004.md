# Distinguishing Source Repositories, Artifact Repositories, and Build Tool Caches

## 1. Why Distinguish Between These Three Storage Locations?

In a CI/CD system, the same application can appear in several forms: source code in Git, JAR files or npm packages in Sonatype Nexus Repository, images in a Docker registry, and temporary files stored on build machines. They are related, yet **they cannot substitute for one another**.

For example, the development team just merged code for the `checkout-api` service into the `main` branch. CI runs successfully and produces `checkout-api-1.4.2.jar`. Afterward, production needs to deploy version `1.4.2`. If only source code were stored, production would have to rebuild it; if you relied solely on the CI machine's cache, the file could vanish when the runner is replaced. A managed artifact repository stores and distributes the exact file that passed testing.

Within the scope of artifact management using **Sonatype Nexus Repository**, you need to understand three concepts:

1. A **source code repository** manages the change history of code and project configuration files.
2. An **artifact repository/registry** stores packages, libraries, and images produced or needed during the build and release process.
3. A **build tool cache** holds reusable data so subsequent builds run faster; this data can usually be deleted and regenerated.

> **Core question:** If you need to know *which code changed*, look in the source code repository; if you need to get *which package was released*, look in the artifact repository; if you need to know *why this build ran faster*, look at the caching mechanism.

## 2. Comparing Nature and Responsibilities

| Criterion | Source code repository | Artifact repository | Build cache |
| --- | --- | --- | --- |
| Primary purpose | Collaborative development, change tracking, code review | Distributing and controlling build outputs or packaged dependencies | Reducing dependency download and/or recomputation time |
| Typical data | `.java`, `.ts`, `Dockerfile`, `pom.xml`, `package.json`, pipeline YAML | JAR, WAR, npm packages, Docker/OCI images, metadata, and checksums | Downloaded dependencies, compiled task outputs, Docker build layers |
| Identification | Repository, branch, tag, commit SHA | Package coordinates + version, or image digest; tags are also commonly used for lookup | Path, cache key, input fingerprint |
| Who writes data? | Developers, bots, code management systems | CI/release workflows, authorized users or publish tools; proxies may fetch from upstream | Maven, npm, Gradle, BuildKit, CI runners, etc. |
| When used | Writing, reviewing, checking out code | Resolving dependencies, publishing, deploying, rolling back | During or between builds |
| Lifecycle | Follows git history and code retention policies | Follows versions, access permissions, retention, cleanup, backups | Follows TTL, storage quota, cache key, runner lifecycle |
| If deleted | Risk losing history and code traceability if no copy exists | Risk losing released outputs and rollback capability | Primarily makes builds slower; may require re-downloading/recomputing |
| Examples | GitHub, GitLab, Gitea | Sonatype Nexus Repository, package registries | `~/.m2/repository`, npm cache, Gradle build cache, Docker BuildKit cache |

Note two important boundaries:

- `~/.m2/repository` is **Maven's local repository**: it contains downloaded dependencies and artifacts installed via `mvn install`. In terms of pipeline role, the downloaded dependencies act like a cache, though it is not synonymous with the full concept of *task/output build caches* in Gradle or BuildKit.
- A **proxy repository in Nexus also stores copies of packages fetched from upstream**, giving it server-level caching behavior. Even so, it still belongs to the repository management system, with its own endpoints, metadata, authorization, and policies; it is not a runner's local cache directory.

## 3. Journey from Commit to Production

```mermaid
flowchart TD
    A[Developer edits code] --> B[Git: commit / pull request / tag]
    B --> C[CI checks out exact commit]
    C --> D[Build and test]
    L[Local or remote build tool cache] <-->|Reuse dependencies / intermediate outputs| D
    N[Nexus group: unified dependency source] -->|Download dependencies| D
    U[Upstream registry, e.g. Maven Central] -->|Nexus proxy fetches when needed| N
    D -->|Publish build passing tests| H[Nexus hosted: specific versioned artifact]
    H --> E[Deploy staging / production]
    E --> F[Observe, reconcile versions, roll back]
    F -->|Re-fetch released artifact on rollback| H
```

The diagram shows the logical flow: a group repository can contain hosted and proxy members; the arrow from upstream represents the proxy fetching packages when needed, not that every package is re-downloaded from the Internet. In Docker setups, push/pull endpoints and permissions are configured via the corresponding Docker repository/connector.

Let's follow a hypothetical release:

1. Git records commit `a1b2c3d` containing source code and dependency declarations. A commit identifies the *source input*, not proof that a specific deployable file has been built.
2. CI checks out the exact commit and resolves libraries from a Nexus Maven group. Maven can reuse dependencies already present in `~/.m2/repository`.
3. CI runs tests, packages the JAR file, and publishes release `com.example:checkout-api:1.4.2` to Nexus Maven hosted.
4. The deployment pipeline takes **the exact published artifact** to staging, then promotes that same artifact to production. It does not rebuild from the `main` branch in each environment.
5. When an incident occurs, operations can retrieve the previous artifact version retained in Nexus to roll back; inspect the Git SHA and build metadata to trace origin.

Git SHAs, artifact versions, and cache keys represent **three different types of identity**. For accurate traceability, CI should record the link between commit, build run, version, and artifact checksum/digest.

## 4. Nexus Manages Artifacts via Hosted, Proxy, and Group

Nexus Repository centralizes storage, distribution, and control for formats such as Maven, npm, and Docker. Three common repository types address distinct needs:

| Nexus repository type | What is it used for? | Data source | Examples |
| --- | --- | --- | --- |
| **Hosted** | Receives and serves artifacts published by the organization | CI or accounts granted upload/push permissions | `maven-releases`, `maven-snapshots`, `npm-hosted`, `docker-hosted` |
| **Proxy** | Represents an external registry, fetches and caches copies on demand | Maven Central, npm registry, or other upstream | `maven-central-proxy`, `npm-proxy` |
| **Group** | Gives clients a single read endpoint across multiple hosted/proxy repositories | Configured member repositories | `maven-public`, `npm-group`, `docker-group` |

Maven example: `maven-public` can aggregate `maven-releases`, `maven-snapshots`, and `maven-central-proxy`. Developers only configure one read URL. When an internal library is needed, the group can look it up in hosted; when a public library is needed, it can go through the proxy. **Publishing** still must target a writable repository, usually the appropriate hosted one, rather than defaulting to pushing into a group or proxy.

Some easily confused points:

- **Hosted stores the organization's artifacts**, yet does not automatically ensure immutability if policy allows overwrites. Configure deployment/retention policies appropriate for releases.
- **Proxy has a cache** to reduce upstream hits, yet state and availability still depend on TTL, metadata, cleanup, network policy, and upstream; do not treat a proxy as permanent storage for every dependency.
- **Group creates a logical access point** over member repositories; it is not an independent physical folder storing copies of every package.
- **Nexus does not replace Git or CI**: Nexus manages packages and registries; Git tracks code changes; CI handles building, testing, and publishing.

## 5. Identifying Each Data Type Accurately

### 5.1. Commits, Branches, and Tags in Git

A commit SHA like `a1b2c3d...` identifies a commit and its corresponding file tree state. A branch like `main` is a movable reference that can advance to new commits; tags are often used to mark releases, though they too can be moved if workflows do not protect them. Source code can build into different outputs if compilers, base images, dynamic dependencies, or environments change.

Thus, **the same commit does not automatically guarantee the same artifact**. To reproduce builds, control tool versions, dependencies, configurations, and download sources. To deploy the exact tested build, distribute the exact artifact that was produced.

### 5.2. Artifact Coordinates and Checksums/Digests

Each format identifies artifacts using its own conventions:

| Format | Identifier example | What to watch out for |
| --- | --- | --- |
| Maven | `com.example:checkout-api:1.4.2` | `groupId:artifactId:version`; may include `classifier` and `packaging` |
| npm | `@example/ui-kit@2.3.1` | Package name + version; a `dist-tag` like `latest` is a mutable pointer |
| Docker/OCI | `registry.example.org/checkout-api:1.4.2` | Tags are convenient yet reassignable; `sha256:...` digests identify manifest content |

Human-readable versions serve people and release workflows; checksums or digests verify **exact content**. For Docker, deploying by digest is useful when you must guarantee pulling the exact image, since tags are not necessarily immutable. For Maven releases, redeploying the same version should generally be prevented; Maven `-SNAPSHOT` has development semantics and separate metadata behavior.

### 5.3. Cache Keys Can Change or Expire

Caches compute keys from inputs such as OS version, lockfile, dependency hashes, or task fingerprints. An incorrect key can cause the system to reuse stale, inappropriate data; an overly granular key lowers the cache hit rate.

- **Dependency/download cache**: reduces library downloads from registries; Maven local repository or npm cache are common examples.
- **Build output/task cache**: reuses compilation or task outputs when corresponding inputs are unchanged; Gradle build cache is an example.
- **Layer cache**: Docker BuildKit reuses image build steps while cache conditions remain valid.

A cache hit **speeds up builds**; it is not evidence that a build has been tested, approved, or released. Caches can be purged by storage quota policies or when a runner machine is replaced.

## 6. Illustrations with Maven, npm, and Docker

The URLs, package names, and versions below are **hypothetical examples** and must be replaced with your system's real endpoints and credentials.

### 6.1. Maven: Dependencies via Group, Publish to Hosted

A Java application can configure Maven to read dependencies from `maven-public`. In developer/CI `settings.xml`, a mirror routes requests through Nexus:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

When running:

```bash
mvn -B -s settings.xml clean verify
```

Maven checks the local repository (`~/.m2/repository` on typical Unix environments) before fetching needed data from remote sources. The Nexus group serves packages from its member repositories or via proxy to upstream when needed. The `verify` command executes lifecycle phases up through `verify`; it **does not automatically publish** the JAR to Nexus hosted.

To publish with the Maven Deploy Plugin, the project must declare the target destination, e.g., in `pom.xml`:

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Once CI meets the organization's testing/approval conditions, the `deploy` phase can upload the artifact to the appropriate hosted repository:

```bash
mvn -B -s settings.xml deploy
```

`<server>` credentials matching the deploy `id`s must reside in CI's secure Maven configuration, not hard-coded in `pom.xml` or Git. The `settings.xml` example above only configures the read mirror and **contains no credentials**; if the environment requires authentication, credentials must be added via CI's secret management mechanism.

**Comparing the three locations:** `pom.xml` lives in Git; the published JAR lives in Nexus hosted; dependencies downloaded to `~/.m2/repository` are reused on the runner while still valid.

### 6.2. npm: Install via Group, Publish Private Packages

The npm client can read dependencies from a group:

```ini
# .npmrc for install operations
registry=https://nexus.example.org/repository/npm-group/
```

```bash
npm ci
```

`npm ci` installs dependencies from the lockfile and requires the lockfile to match the manifest; npm uses an internal cache (typically `~/.npm/_cacache` on Unix) to avoid re-downloading when possible. For internal packages, the publish step specifies hosted:

```bash
npm publish --registry=https://nexus.example.org/repository/npm-hosted/
```

Publishing requires write permissions and proper token/credential provisioning. `package-lock.json` stored in Git pins the dependency graph as needed for installation; this file **does not replace** the tarballs served by the registry. Running `npm ci` does not mean a package is published to Nexus.

### 6.3. Docker: Images in the Registry, Layer Cache on the Builder

Suppose Nexus Docker hosted is exposed via connector `registry.example.org:5001`. CI can run:

```bash
docker build -t registry.example.org:5001/checkout-api:1.4.2 .
docker push registry.example.org:5001/checkout-api:1.4.2
```

`docker build` creates the image and can leverage layer/BuildKit caches on the builder; `docker push` uploads the image and manifest to the Docker hosted repository configured to accept pushes. At deploy time, the runtime pulls the image from the registry and can use the digest recorded after publishing to guarantee content.

Depending on deployment design, operations may provide a Docker group connector to pull images across multiple hosted/proxy repositories. **Docker registries are typically accessed via an appropriate host/port connector**; do not construct Docker push URLs by arbitrarily appending `/repository/<name>/` like Maven endpoints. Configure TLS, access permissions, and Nexus ports before applying the example commands.

**Comparing the three locations:** `Dockerfile` and service code live in Git; pushed images live in Nexus Docker hosted; temporary layers supporting builds live in the builder's cache and can disappear when the builder is deleted.

## 7. Design and Operational Principles

### 7.1. Build Once, Deploy Across Multiple Environments

The goal of a release pipeline is: **the exact same artifact passes through testing, staging, and production**. If each environment checks out `main` and rebuilds, dependencies or toolchains may change between runs. Instead:

1. Bind the artifact to its version, commit SHA, CI run, and checksum/digest.
2. Publish artifacts meeting release criteria to a repository with clear policies.
3. Deploy using the confirmed version/digest; when rollback is needed, retrieve the previous artifact from the repository.

Promotion can be implemented by updating metadata/approval workflows or moving/copying artifacts via supported mechanisms; the core point is **never silently rebuilding content**.

### 7.2. Set Permissions and Policies by Role

| Need | Appropriate configuration/control |
| --- | --- |
| Developers reading dependencies | Read permissions on required group/proxy/hosted repositories |
| CI publishing internal outputs | Service account with write permissions limited to target hosted repository; least privilege |
| Production pulling packages/images | Read permissions on allowed repositories; no deploy permissions needed |
| Protecting releases | Policies restricting redeploy/overwrite, version management, and tag controls |
| Controlling storage | Distinct cleanup/retention policies for snapshots, releases, and proxy caches |
| Protecting recovery | Consistent backups of artifact data and Nexus metadata/database; test restores |

Do not treat CI caches as a backup mechanism, and do not assume Git can reconstruct every artifact verbatim: upstream packages, build tools, and environments may have changed. Component checks, vulnerability scanning, signatures, and SBOMs must be integrated with specific tools and policies; storing artifacts on Nexus alone does not make packages safe.

### 7.3. Troubleshooting by Data Location

| Symptom | What to check first | Reason |
| --- | --- | --- |
| CI checks out wrong code version | Git ref, job commit SHA, webhook/trigger | Wrong input from source repository |
| Build cannot find library | Version declaration, Nexus group read permissions, members/proxy, upstream, network, local cache | Dependency resolution errors can occur at multiple layers |
| `mvn deploy` rejected | Hosted URL, credentials, write permissions, version/redeploy policy | Build success does not guarantee publish permission |
| npm installs old package | Lockfile, version range, npm cache, proxy metadata/TTL | Package resolution and cache layers are separate concerns |
| Docker pulls tag but content differs from expected | Image digest, push history, tag policy, and registry endpoint | Tags can be repointed to another image |
| New runner builds slowly | Cache key, cache store, local dependency cache, network | Missing cache hurts performance, not necessarily missing releases |
| Cannot roll back old release | Hosted retention, artifact version/digest, read permissions, backups | Released artifacts must be retained per recovery requirements |

When you need to eliminate stale cache, identify **the exact layer** before acting: local Maven/npm cache, task cache, Docker layer cache, or Nexus proxy cache. Clearing cache on one runner does not clear Nexus proxy cache; changing proxy policies does not fix Gradle task caches. Perform deletions or invalidations deliberately, as they can trigger heavy re-downloads, longer build times, or disrupt running pipelines.

## 8. Self-Check Exercises

**Scenario A.** You need to know who edited `pom.xml`, which lines changed, and which pull request reviewed it. What is the primary source of truth?

**Answer:** The source code repository (Git): commit history, diffs, and pull requests.

**Scenario B.** CI has tested `checkout-api:1.4.2`, and production needs to run that exact tested version. Should you check out the branch and rebuild?

**Answer:** Retrieve the published artifact/image from Nexus by managed version and verify checksum/digest. Rebuilding may produce different content if inputs or environments changed.

**Scenario C.** A new runner takes a long time to download dependencies, while old releases still pull normally. Which mechanism is involved?

**Answer:** First check the build tool's local/remote cache, Nexus group/proxy configuration, and network path. Having a release in Nexus hosted does not mean a fresh runner already has dependencies in its own cache.

**Scenario D.** In Nexus, `npm-group` reads both internal and public packages. A pipeline wants to publish a new internal package; which endpoint should it use?

**Answer:** The npm **hosted** endpoint granted publish permissions, such as `npm-hosted`. Groups are normally for aggregated reads, while proxies are read paths to external registries.

## 9. Takeaways for Pipeline Design

Separate responsibilities cleanly: **Git holds source and change history; Nexus holds and distributes artifacts; caches make builds faster**. In Nexus, pick **hosted** for packages to publish, **proxy** for controlled upstream access, and **group** to simplify client read endpoints. Link every release to its commit, CI run, and checksum/digest, then configure access permissions, retention policies, and backups according to artifact criticality.
