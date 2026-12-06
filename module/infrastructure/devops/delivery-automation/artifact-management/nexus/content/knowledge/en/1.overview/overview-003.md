# Relationship Between Source Code, Build Process, Artifacts, and Releases

## 1. Four Links in a Software Delivery Chain

When developing a feature, developers typically look at **source code** in Git. However, application servers in production do not necessarily fetch that source code and compile it again. In a controlled DevOps process, the CI system produces an **artifact** from a specific version of source code; the artifact is stored in a **repository** such as Sonatype Nexus Repository; then the release process selects the exact verified artifact to deploy.

You can picture it as:

> **Source code** describes *what to build* → **build** executes *the process of creating it* → **artifact** is *the storable and distributable output* → **release** identifies *the version approved for delivery or production use*.

For example, a team develops a Java service called **catalog-api**:

- Git commit <code>abc1234</code> contains the feature's source code and build configuration.
- The CI pipeline checks out that commit, resolves dependencies through Nexus, and runs Maven to compile and test.
- The build produces <code>catalog-api-1.8.0.jar</code>; the team can package this JAR into a Docker image.
- The Maven artifact and Docker image are pushed to the appropriate **hosted repositories** on Nexus.
- Release <code>1.8.0</code> references the exact artifacts that passed testing, security checks, and approval.
- The deployment system pulls the selected image from the registry to run in staging or production.

In this chain, **Nexus is where artifacts are stored, organized, distributed, and controlled**. Git manages source code history; CI/build tools create and verify artifacts; release/deployment mechanisms decide which version is distributed and operated. These tools complement one another while addressing distinct responsibilities.

## 2. Flow Diagram from Commit to Production

~~~mermaid
flowchart LR
    A["Git: source commit/tag"] --> C["CI: resolve dependencies, build"]
    B["Nexus proxy/group: dependencies"] --> C
    C --> D["Output artifacts"]
    D --> E["Test, scan, verify provenance"]
    E --> F["Nexus hosted: Maven/npm/Docker"]
    F --> G["Select artifact, record release manifest, approve"]
    G --> H["CD: fetch exact artifact and deploy"]
    H --> I["Staging / Production"]
~~~

Two data flow directions involving Nexus are easily confused:

1. **Build inputs:** CI downloads dependencies (Java libraries, npm packages, base images, etc.) from group or proxy repositories. Nexus can serve cached copies of external sources per proxy policy.
2. **Build outputs:** CI publishes the development team's own artifacts to a **hosted** repository with appropriate write permissions. CD systems or other consumers download this artifact.

Nexus does not turn source code into an executable program by itself. Building is still performed by Maven, npm, Docker, Gradle, or the corresponding tool. Nexus sits on both the **dependency-serving** side and the **build-output receiving and distributing** side.

## 3. Distinguishing Commonly Confused Concepts

| Concept | Nature | Example | Traceability question |
|---|---|---|---|
| **Source code** | Code files, configuration, tests, and build definitions managed by version control | Git commit <code>abc1234</code> | Which source code version produced this output? |
| **Build** | A single execution taking inputs, resolving dependencies, compiling/packaging, and checking | CI run <code>#482</code>, Maven <code>package</code> | Which tools, config, and dependencies participated? |
| **Artifact** | Build output that can be stored, verified, and reused | JAR, npm package tarball, Docker/OCI image | Which exact binary content was published? |
| **Artifact repository/registry** | System for storing, retrieving, authorizing, and retaining artifacts | Nexus Maven hosted, npm hosted, Docker hosted | Where is the artifact and who can read/write it? |
| **Release** | A set of artifact versions along with metadata, verification, and release decision | Catalog API release <code>1.8.0</code> | Which artifact was approved as a release? |
| **Deployment** | The action of putting a release's artifact or config into a runtime environment | Deploying an image to Kubernetes | Which environment is running which digest? |

**A successful build does not equal a release.** A pipeline might produce a JAR that passes unit tests but fails integration tests, vulnerability scans, or approval. Similarly, **pushing an artifact to Nexus does not automatically mean it is released**: that is merely publishing a package to a repository. Organizational policy defines when an artifact is considered a release.

**Release and deployment also differ.** A release can be created before deploying to production; a single release can also be deployed multiple times across multiple environments. In models with feature flags or canary deployments, having software deployed does not necessarily mean the feature is enabled for all users.

## 4. Source Code Is a Crucial Input, But Not the Only Input

A Git commit is the starting point for reconstructing a build, but **the same commit does not guarantee the same artifact** if other inputs change. The output also depends on:

- **Build configuration:** <code>pom.xml</code>, <code>package.json</code>, <code>Dockerfile</code>, profiles, task control variables.
- **Dependencies and their versions:** direct libraries, transitive libraries, lockfiles, base images, build plugins.
- **Toolchain:** JDK, Maven, Node.js, compiler versions, operating system, CPU architecture.
- **Build parameters and environment:** build arguments, metadata generation timestamps, locale, package sources, access permissions.
- **Dependency provenance and state:** upstream registries, proxy caches, package blocking policies, and security verification processes.

Therefore, a verifiable workflow should record at least the **full commit**, **CI run**, **tool versions**, **dependency identifiers**, **artifact version**, and **output checksum/digest**. When stricter requirements apply, teams use dependency manifests, SBOMs (Software Bill of Materials), signatures, and provenance/attestation data to document the build's origin.

A **reproducible build** aims to make builds from identical pinned inputs produce equivalent outputs, ideally byte-for-byte identical. Moving toward this goal requires locking dependencies, pinning the toolchain, and controlling time-varying data. Merely adding a Git tag does not guarantee build reproducibility.

A common scenario: source code is unchanged, but `Dockerfile` uses a base image tagged `latest`. If the upstream image updates its contents, two builds from the same commit can yield different outputs. Pinning dependencies to specific versions or **digests** helps reduce this risk.

## 5. Where Does Nexus Fit in the Build Chain?

Sonatype Nexus Repository provides multiple repository formats. The three core repository types fulfill different roles:

| Repository type | Role in the chain | Typical scenario |
|---|---|---|
| **Hosted** | Stores artifacts owned or directly published by the organization | CI pushes JAR <code>1.8.0</code> to Maven hosted; pushes images to Docker hosted |
| **Proxy** | Accesses and caches packages from upstream sources | Maven Central, npm public registry, or an external Docker registry |
| **Group** | Provides a single read access point across configured member repositories | Build uses one Maven group to pull both internal libraries and public dependencies |

An easy rule of thumb is **builds read dependencies via group/proxy and write new artifacts to the corresponding hosted repository**. Do not configure a standard group repository as a CI upload destination.

Maven example:

~~~text
CI / Maven
  ├─ download dependencies ──> Nexus maven-public (group)
  │                             ├─ maven-internal (hosted)
  │                             └─ maven-central (proxy)
  └─ publish artifact ───────> Nexus maven-releases (hosted)

CD / other services
  └─ download catalog-api:1.8.0 from a read-authorized endpoint
~~~

The repository names above **are examples only**; actual names are configured by administrators. How Docker registries, ports, or reverse proxies are accessed also depends on your specific Nexus setup. Do not assume download addresses for Maven, npm, and Docker are interchangeable.

An artifact repository **is not a Git repository**. Git primarily stores source code versions and change history; an artifact repository stores installable or runnable packages and supports ecosystem-specific protocols. Putting JARs or large images into Git history does not substitute for artifact management with versioning, access control, and retention policies.

## 6. Version Identity vs. Content Identity

Operators need to know how to find the *exact* artifact, not just search by a friendly name.

| Ecosystem | Common identifier | Content-verification identifier |
|---|---|---|
| **Maven** | <code>groupId:artifactId:version</code>, optionally with classifier/packaging | SHA-256 checksum (or repository/tool-provided checksum) of JAR/POM |
| **npm** | <code>@scope/package@version</code> or <code>package@version</code> | Integrity/checksum value of the tarball package |
| **Docker/OCI** | <code>registry/repository:tag</code> | <code>registry/repository@sha256:...</code> (manifest digest) |

For example, the Maven coordinate <code>com.example:catalog-api:1.8.0</code> denotes a **logical name and version**. The JAR checksum verifies the specific **content bytes**. With Docker, the tag <code>1.8.0</code> is a readable reference name, yet some registries/policies allow tags to be updated to point to another image. The digest uniquely identifies the exact image manifest pushed to the registry.

Thus, in sensitive environments like production, release records should store **both the human-readable version name and the actual checksum/digest**. When deploying images, referencing by digest avoids pulling the wrong content due to a changed tag. Checksums detect data differences; verifying who built or approved an artifact additionally requires signatures, provenance, and corresponding trust controls.

Note: a JAR file's checksum is not identical to the digest of the Docker image packaging that JAR. These are **two distinct artifacts** with separate contents and identifiers, even though they belong to the same release.

## 7. End-to-End Example: Releasing a Java Service with Maven and Docker

Suppose a team has a Git repository containing the Maven project <code>catalog-api</code>, version <code>1.8.0</code>, and a <code>Dockerfile</code> that packages the Maven-built JAR. A typical pipeline can be structured in the following sequence.

### Step 1 — Pin Source and Prepare the Build Environment

The pipeline is triggered on a specified commit, e.g., <code>abc1234</code>. CI records the full commit SHA, job ID, and Maven/JDK versions. The build is configured to fetch dependencies from a Nexus Maven group while declaring the target hosted repository for upload via Maven <code>distributionManagement</code> or an equivalent mechanism.

Required credentials are provided via a secret store and service account permissions; never put Nexus accounts or passwords into Git or CI logs.

### Step 2 — Build, Test, and Publish the Java Artifact

In this example, the project has configured the Maven Deploy Plugin and publish permissions to Maven hosted. Illustrative command:

~~~bash
# Command executed in workspace checked out at the exact commit
mvn -B -ntp clean deploy
~~~

Maven's lifecycle executes relevant phases such as compile, test, package, and <code>deploy</code> of the artifact to the configured repository. If tests or mandatory steps fail, the pipeline must stop and not approve that artifact as a release. A successful run might publish:

~~~text
com.example:catalog-api:1.8.0
  ├── catalog-api-1.8.0.jar
  └── catalog-api-1.8.0.pom
~~~

In a real pipeline, integration tests, license checks, and vulnerability scans can be stages before or after the build depending on design. The **release approval gate** must evaluate the results of all mandatory checks, not just the Maven command's exit code.

### Step 3 — Package and Push the Docker Image to the Registry

Once a passing JAR is produced, the pipeline uses the JAR **from this exact build** as the input for building the Docker image:

~~~bash
# The example Dockerfile copies target/catalog-api-1.8.0.jar
docker build -t nexus.example.internal:5000/team/catalog-api:1.8.0 .
docker push nexus.example.internal:5000/team/catalog-api:1.8.0
~~~

In the example, <code>nexus.example.internal:5000</code> is a hypothetical Docker hosted endpoint. The Docker build produces a new artifact from the JAR, base OS, and Dockerfile configuration. CI records the **image digest after pushing** so the release references the exact content. An organization may distribute only the JAR, only the image, or both, depending on deployment architecture.

### Step 4 — Record the Release Manifest and Approve

A minimal release record/manifest could take the following illustrative form:

~~~yaml
release: catalog-api/1.8.0
source:
  repository: team/catalog-api
  commit: "FULL_GIT_COMMIT_SHA"
build:
  ci_run: "482"
artifacts:
  maven:
    coordinate: "com.example:catalog-api:1.8.0"
    jar_sha256: "SHA256_OF_PUBLISHED_JAR"
  container:
    image: "nexus.example.internal:5000/team/catalog-api"
    digest: "sha256:IMAGE_MANIFEST_DIGEST"
checks:
  tests: passed
  security_scan: passed
approval: approved
~~~

This is an **illustrative format**, not a required Nexus configuration file or a single universal release-system syntax. Values for SHA, digest, scan results, and approvals must come from real pipeline data. If a check has not run, never fill in <code>passed</code> by assumption.

The release record links **commit → build run → Maven artifact → Docker image → release decision**. During an incident, the team can trace back to the exact source code and dependencies rather than relying solely on a version name.

### Step 5 — Deploy the Same Artifact Across Environments

The CD process can pull the image using the saved digest and deploy sequentially to dev, staging, and production. Each environment can use its own runtime configuration, such as database URLs, replica counts, or feature flags, while **the selected image content remains unchanged**.

~~~text
Nexus Docker hosted
  └─ catalog-api@sha256:IMAGE_MANIFEST_DIGEST
       ├─ deploy dev
       ├─ deploy staging -> acceptance testing
       └─ deploy production -> monitor / roll back if needed
~~~

If staging runs fine while production fails, you can compare digests between the two environments before investigating configuration or infrastructure. If the application fails after release, rolling back to a previously verified digest is generally safer and more traceable than rebuilding from an old commit during an incident.

## 8. Why Is the "Build Once, Deploy Many" Principle Important?

**Build once, deploy many** means the exact **same tested artifact** is used throughout promotion across environments. When moving from staging to production, the pipeline primarily changes the **deployment target** and runtime configuration; it does not silently recompile source code into a different image.

Rebuilding for production introduces variables that can change: unpinned dependency versions, upstream base images, build plugins, release timestamps, or build configurations differing from staging. In that case, staging test results do not necessarily apply to the artifact in production.

Comparing two ways of organizing the workflow:

| Approach | Consequence |
|---|---|
| Rebuild separately for dev, staging, production | Risk of environments running different bytes despite identical displayed versions |
| Build once, store in Nexus, reference checksum/digest for deployment | Checks and approvals stay bound to the same artifact; easy traceability and rollback |
| Allow uncontrolled overwrites of same-version artifacts or Docker tags | Hard to be certain the running version matches the tested content |
| Enforce immutable version policies and store release manifests | Improves auditability and prevents out-of-process changes |

In the Maven ecosystem, versions like <code>1.8.1-SNAPSHOT</code> can be used for active development and <code>1.8.1</code> for stable releases. Snapshots can be updated across builds per repository semantics/configuration; release artifacts should have a policy preventing redeploy/overwrite once published. With Docker, tags are just references; the digest is the content identifier that should be recorded.

Nexus supports configuration options for write permissions and redeploy rules per repository format. Check the actual policies on your hosted repositories; do not assume all artifacts are immutable by default.

## 9. How Does "Promotion" Relate to Release?

**Promotion** is moving a verified artifact through trust levels or stages of the release process, such as from candidate to approved/release. The core requirement is **preserving the exact content of the selected artifact**.

Depending on your workflow and the Nexus features in use, an organization can:

- Use the same hosted repository and update approval status in the CI/CD or release management system.
- Organize separate repositories/distribution channels for candidate and release, performing copies/promotions with checksum verification.
- Use permission policies and write locks to prevent unapproved artifacts from entering the release channel.

Do not assume every Nexus version/edition includes the exact same automated staging/promotion mechanism out of the box. Confirm the specific capabilities of your Nexus version and current CI/CD tools.

**Promotion is not a rebuild.** Whenever promotion alters package content, it creates a new artifact requiring its own identity, checks, and history. For Docker images, retagging or copying across registries must verify the actual digest afterward rather than just comparing tag names.

## 10. Controls That Make the Release Chain Reliable

### End-to-End Source-to-Artifact Traceability

Each artifact must link to its commit, pipeline run, and version. CI records test results, scan results, SBOM if applicable, checksum/digest, and publish timestamp. The release record identifies which artifact was approved; the deployment tool reports back which artifact/digest is running.

### Integrity Protection

Avoid overwriting release artifacts, restrict direct pushes from personal machines, and allow only authorized jobs to publish to hosted repositories. Checksum verification detects unexpected content changes; signing/provenance supports origin verification when the trust model requires it.

### Least Privilege

CI builds typically need read access to dependencies from group/proxy repositories and write access to the target hosted repository. CD typically only needs read access to released artifacts. Nexus administrator accounts should not be used as shared credentials across all pipelines. Use a secret store, HTTPS/TLS, and token rotation per internal standards.

### Dependency Management and Supply Chain Risk

Proxy caches stabilize access speeds and provide a dependency control point, but **caching does not mean a dependency is safe**. Pipelines still must evaluate package origin, vulnerabilities, licenses, dependency confusion, and update intake policies. Pinning dependency versions and controlling resolution paths across hosted/proxy members in groups helps reduce build variability.

### Retention, Backup, and Recovery

Temporary artifacts, snapshots, and unreferenced packages can be subject to cleanup policies. Conversely, artifacts tied to active production releases or rollback needs must be retained long enough per policy. When designing Nexus cleanup and backups, preserve artifact retrievability, configuration, related metadata, and release documentation. Do not delete artifacts that running environments or recovery procedures depend on.

## 11. Diagnosing Issues by Link in the Chain

| Symptom | Link to check first | Verification steps |
|---|---|---|
| Git has a new commit, yet the application is still the old version | CI trigger, release approval, CD | Did the commit trigger a build? Did the release record pick the right artifact? Which digest is the environment running? |
| Build fails when downloading dependencies | Build → Nexus group/proxy | Dependency coordinates, mirror/registry config, read permissions, upstream, cache status |
| Build succeeds, yet CD cannot find the package | Publish → Nexus hosted → CD | Did the job upload it, to the right hosted/format/path/version, and does CD have read permission? |
| Same version has different JAR checksum or image digest | Artifact immutability | Was there a redeploy, rebuild, retag, or dependency change? |
| Staging is fine, yet production fails | CD, runtime configuration, artifact | Compare running digests; if identical, investigate environment, secrets, and runtime config |
| Rollback fails because the old version is gone | Retention and recovery | Is the previous artifact still on Nexus/in backups? Did cleanup delete a package still needed for rollback? |

When analyzing incidents, investigate along the chain **commit → CI run → artifact checksum/digest → Nexus repository → release record → deployment state**. This quickly isolates whether the fault lies in source, build, artifact distribution, or runtime, avoiding mistakenly blaming every error on source code.

## 12. Checklist for a Traceable Release

Before promoting software into critical environments, operators can verify:

1. **Source:** Are the full commit SHA and corresponding source version/branch/tag present?
2. **Build:** Are the CI run, build config, toolchain, and dependencies recorded?
3. **Quality:** Have mandatory tests, scans, and policies passed with recorded evidence?
4. **Artifact:** Is it stored in the right Nexus hosted repository format; is the JAR/npm tarball checksum or Docker digest recorded?
5. **Release:** Does the release explicitly name the specific artifact and its approval status?
6. **Deployment:** Do dev/staging/production pull the exact approved artifact, avoiding out-of-process rebuilds?
7. **Operations:** Is the artifact retained for auditing and rollback; are read/write permissions scoped to least privilege?

The most critical link connecting **source code, build, artifact, and release** is the **identity and integrity of the build output**. When every release points to a verifiable artifact on Nexus, the team can answer three essential questions: *where was this software built from, how was it verified, and what exactly is running in production?*
