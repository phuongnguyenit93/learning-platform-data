# Artifacts

In software build and deployment workflows, an **artifact** is a product created from source code, configuration, dependencies, and build steps. An artifact can be an executable file, library, package, container image, frontend bundle, deployment manifest, auto-generated documentation, or another data bundle consumable by downstream systems.

For a **build and deployment DSL**, the artifact is a central concept. The DSL describes input sources, the build engine executes tasks, and then creates artifacts with well-defined names, types, storage locations, and metadata. Subsequent testing, signing, publishing, and deployment steps can reference those artifacts.

Example:

~~~text
project "catalog-service" {
    source = "src/"

    target "java" {
        output = artifact("catalog-service.jar")
    }

    package "container" {
        from = artifact("catalog-service.jar")
        image = "registry.example.com/catalog-service"
        tag = project.version
    }
}
~~~

This is illustrative syntax. The main idea is that the build engine produces a product with a clear identity, and other tasks use that exact product. Artifacts decouple build results from the machine that built them and make testing, storage, sharing, deployment, and rollbacks reproducible.

## 1. What Is an Artifact?

An artifact is an identifiable output of a build or packaging activity. Artifacts are typically stored as files, file sets, images, or objects in an artifact repository.

An artifact can be:

- An executable file or binary.
- A library such as a JAR, DLL, shared library, or package.
- An application package such as a ZIP, TAR, WAR, or native package.
- A container image.
- A frontend bundle containing HTML, CSS, JavaScript, and assets.
- A set of deployment manifests or charts.
- Auto-generated API documentation, schemas, or code.
- A test report, coverage report, or SBOM.
- A plugin, extension, or DSL module package.

An artifact does not have to be directly deployable. A test report is also an artifact of a testing task; an SBOM is an artifact describing software components; a deployment package can contain manifests and references to container images.

### 1.1. Source, Build Output, and Artifact

These three concepts are related but distinct:

| Concept | Meaning | Example |
|---|---|---|
| Source | Input maintained by developers | Java, DSL, TypeScript files |
| Build output | Data produced by a build step | Class files, bundles, generated source |
| Artifact | Identified and managed product for downstream use | Packaged JAR, image, package |

A build output may be an intermediate file not yet considered a releasable artifact. For instance, object files in a temporary directory are compiler outputs, whereas a packaged binary with attached metadata stored in a repository is a distributable artifact.

### 1.2. Artifacts and Releases

An artifact is a technical output. A release is a distribution unit meaningful to users or operations. One release can contain multiple artifacts:

~~~text
Release 2.4.0
├── catalog-service.jar
├── catalog-worker.jar
├── catalog-web.tar.gz
├── container image
├── deployment manifest
└── SBOM
~~~

A release can also include release notes, policies, migration scripts, and compatibility information.

### 1.3. Artifacts and Deployment

Deployment is the process of placing an application version or configuration into a target environment. An artifact is the input to that process.

For example, the exact same container image can be deployed to staging and production with different environment configurations. The image describes the built software; deployment configuration specifies how to run that software in a particular environment.

## 2. Role of Artifacts in Build Pipelines

A build pipeline typically transforms source into one or more artifacts through steps:

~~~text
Source + Configuration + Dependencies
                  |
                  v
             Compile
                  |
                  v
              Package
                  |
                  v
              Artifact
                  |
          +-------+--------+
          |                |
          v                v
        Test             Scan
          |                |
          +-------+--------+
                  |
                  v
          Sign and Publish
                  |
                  v
               Deploy
~~~

Artifacts provide a clear boundary between software creation and software consumption. Once an artifact is created and identified, downstream environments can use the exact same contents rather than rebuilding from source.

### 2.1. Separating Build from Deploy

Building focuses on producing outputs. Deploying focuses on configuring and delivering outputs into environments.

Separating the two phases helps:

- Test the exact binary that will be released.
- Avoid needing compilers or toolchains on production machines.
- Use the same artifact for staging and production.
- Roll back easily to known artifacts.
- Manage build permissions and deploy permissions separately.

### 2.2. Artifacts as Task Outputs

In a build graph, one task can produce an artifact while other tasks depend on it:

~~~text
compile
   |
   v
package-jar
   |
   +----> test-package
   |
   +----> build-image
              |
              v
          publish-image
              |
              v
            deploy
~~~

The build engine needs to know which task creates the artifact, which tasks consume it, and the criteria for considering the artifact valid.

### 2.3. One Task Can Produce Multiple Artifacts

A packaging task can produce an archive file, a checksum, and a manifest:

~~~text
packageRelease
  outputs:
    - catalog-service.tar.gz
    - catalog-service.tar.gz.sha256
    - artifact-manifest.json
~~~

These outputs are interrelated and should be recorded in metadata or an output collection.

## 3. Common Artifact Types

Artifact types depend on language, platform, and distribution purpose.

### 3.1. Binaries and Executables

A binary is an executable file created by a compiler or linker. It may depend on operating system, CPU architecture, runtime, or native libraries.

Filename examples:

~~~text
catalog-server
catalog-server.exe
libcatalog.so
catalog.dll
~~~

Binary artifacts must record target platform and architecture to avoid distribution to incompatible environments.

### 3.2. Libraries and Packages

Libraries are consumed by other applications or modules. Packages typically include binaries, metadata, dependency declarations, and required resources.

Examples:

- JAR or WAR in the Java ecosystem.
- NuGet packages in .NET.
- Wheels or source distributions in Python.
- npm packages in JavaScript.
- Native packages such as DEB or RPM.

### 3.3. Archives

Archives bundle multiple files into a single object:

~~~text
catalog-release/
├── bin/catalog
├── config/default.yml
├── lib/runtime.jar
└── README.txt
~~~

Archives can be used to distribute applications or hand off artifacts to a deployment system.

### 3.4. Container Images

Container images package a filesystem, application binary, runtime, and metadata needed to instantiate containers.

~~~text
registry.example.com/catalog-service:2.4.0
~~~

Images can consist of multiple layers. Tags are human-readable but can move to different contents; digests identify specific immutable contents.

### 3.5. Frontend Bundles

Frontend builds can produce:

~~~text
web-dist/
├── index.html
├── assets/
│   ├── app.8a21c.js
│   └── app.4c92d.css
└── favicon.ico
~~~

Bundles can be stored inside archives or published directly to static hosting.

### 3.6. Deployment Artifacts

Deployment artifacts describe how to deploy one or more products:

- Kubernetes manifests.
- Helm charts.
- Terraform modules or plans.
- Deployment descriptors.
- Service definitions.
- Environment templates.

Deployment artifacts can reference container images by digest rather than solely by tag.

### 3.7. Documentation and Reports

Build pipelines can generate API documentation, schema references, test reports, coverage reports, license reports, and SBOMs. These files are artifacts because they have their own origin, version, and lifecycle.

## 4. Declaring Artifacts in a DSL

A DSL can provide a construct to define artifacts, or allow tasks to declare outputs and have the build engine automatically create artifact records.

One conceptual declaration approach:

~~~text
artifact "server" {
    type = "java-archive"
    file = "build/libs/server.jar"
    version = project.version
    platform = "any"
}
~~~

Another approach is defining outputs inside tasks:

~~~text
task compileServer {
    inputs = files("src/main/")
    outputs = artifact("server-classes")
}

task packageServer {
    dependsOn = [compileServer]
    inputs = [artifact("server-classes")]
    outputs = artifact("server-jar")
}
~~~

### 4.1. Artifact Identity

Artifacts need a stable identifier in the build graph. Identity can be a logical name, coordinates, URI, or internal ID.

Example:

~~~text
group = "com.example"
name = "catalog-service"
version = "2.4.0"
classifier = "sources"
extension = "jar"
~~~

These fields form coordinates distinguishing the artifact from other products in a repository.

### 4.2. Artifact Type

Type indicates whether the artifact is a JAR, image, archive, package, report, or custom format. Type tells consumer tasks how to read or handle the artifact.

### 4.3. Output Paths

The DSL must specify whether output paths are relative to the project root, build directory, or working directory. Output paths must also be constrained to avoid writing outside permitted scopes.

### 4.4. Multi-File Artifacts

An artifact can be a collection:

~~~text
artifact "web-bundle" {
    type = "directory"
    files = directory("build/web/")
}
~~~

When published, collections can be packaged into an archive or uploaded object-by-object. Specify how directory structure and file permissions are preserved.

### 4.5. Artifact Declarations and Generated Outputs

The build engine can generate physical output paths automatically, yet the DSL should still define logical outputs. When physical paths change, downstream tasks do not need every reference rewritten if they use artifact identities.

## 5. Artifact Metadata

Metadata describes the artifact and helps systems identify, search, verify, deploy, or analyze it.

| Field | Meaning |
|---|---|
| Name | Artifact name |
| Group/namespace | Group or organization |
| Version | Logical version |
| Type | Artifact type |
| Classifier | Variant, e.g., `sources` or `javadoc` |
| Extension | File format |
| Digest | Content hash |
| Size | Size |
| Build ID | Build run that created the artifact |
| Source revision | Source commit or revision |
| Created at | Creation timestamp |
| Builder | Tool or pipeline that created the artifact |
| Target | OS, CPU, runtime, or platform |
| Dependencies | Dependent components |

### 5.1. Logical Metadata vs. Physical Metadata

Logical metadata describes name, version, type, and coordinates. Physical metadata describes path, size, digest, media type, and storage location.

Do not use a temporary path on the build machine as the sole identity because that path may not exist on other machines.

### 5.2. Self-Describing Metadata

An artifact manifest can be stored alongside the artifact:

~~~json
{
  "name": "catalog-service",
  "version": "2.4.0",
  "type": "java-archive",
  "file": "catalog-service.jar",
  "sha256": "4f2c...",
  "sourceRevision": "a81c92d",
  "buildId": "build-1842",
  "target": "java-21"
}
~~~

Manifests help downstream systems identify products and verify contents.

### 5.3. Metadata Schemas

Metadata needs a schema and version. If each pipeline adds ad-hoc fields without convention, consumers will struggle to parse or misinterpret them. Define required fields, optional fields, and extension namespaces.

### 5.4. Metadata Does Not Replace Content Verification

A manifest might claim an artifact's version is `2.4.0`, yet this does not prove the file contents actually correspond to that version. Digests or signatures are needed to verify contents.

## 6. Versioning and Coordinates

Versions distinguish releases or variants of an artifact.

### 6.1. Logical Versions

Example:

~~~text
catalog-service:2.4.0
catalog-service:2.5.0-rc.1
catalog-service:2.5.0
~~~

Versions can follow Semantic Versioning or organization-specific rules. The DSL must define how pre-releases, build metadata, and version ranges are handled.

### 6.2. Coordinates

Package repositories typically identify artifacts with multiple components:

~~~text
group:name:version:classifier@extension
~~~

Example:

~~~text
com.example:catalog-service:2.4.0:sources@jar
~~~

Coordinates distinguish artifacts sharing a name but differing in group, version, or classifier.

### 6.3. Version vs. Digest

Version answers "which release is this?" Digest answers "what is the exact content?" Two artifacts can share the same version string yet have different digests if the pipeline allows overwriting or builds are non-reproducible.

### 6.4. Never Overwrite Published Versions

Published artifacts should be treated as immutable. If fixes are required, create a new version or new build ID. Overwriting content under the same coordinates breaks trust in history and caches.

## 7. Digests and Content-Addressed Artifacts

A digest is a hash calculated from artifact contents, typically using SHA-256 or an equivalent strong algorithm.

Example:

~~~text
sha256:4f2c9a...
~~~

### 7.1. Content Verification

When downloading an artifact, consumers recompute the digest and compare it against the published digest. If they differ, the artifact may be corrupted, tampered with, or mis-downloaded.

### 7.2. Content-Addressed Storage

In content-addressed storage, content is identified by its digest:

~~~text
objects/
└── sha256/
    └── 4f2c9a...
~~~

Two builds producing byte-for-byte identical contents can reference the same object. This enables deduplication and caching.

### 7.3. Hashes Do Not Prove Origin

A digest proves contents match the referenced digest. It does not by itself prove who created the artifact or whether it was built from trusted sources. Proving origin requires provenance and trusted signatures.

### 7.4. Canonical Representation

If a digest is computed over a manifest or multi-file structure, define canonicalization: file ordering, encoding, path separators, permission metadata, and timestamp handling. Otherwise, logically identical contents can yield different hashes.

## 8. Artifact Immutability

Published artifacts should be immutable. Once identified and distributed, contents must not be altered in place.

### 8.1. Benefits of Immutability

- Every environment can use the exact same contents.
- Caches do not go stale from overwrites.
- Rollbacks can point to known digests.
- Audits and provenance can pinpoint exact products.
- Incident investigations can retrieve exact historical artifacts.

### 8.2. Mutable Tags vs. Immutable Digests

Container tags like `latest` or `2.4` can be updated to point to different images. Digests identify exact image contents.

~~~text
registry.example.com/catalog:2.4.0
registry.example.com/catalog@sha256:4f2c...
~~~

Tags are convenient for humans; digests are suitable for pinning deployments and verification.

### 8.3. Do Not Reuse Coordinates

If an artifact was released as `2.4.0`, never upload new contents under the same coordinates. Release a new version or new artifact identity.

### 8.4. Immutable Storage

Repositories can enforce overwrite-prohibition policies, retention locks, or object versioning. Build DSLs and publish tasks must respect those policies.

## 9. Reproducible Builds

A reproducible build is the ability to produce the exact same artifact from the same sources and defined build conditions. This underpins artifact verification and reduces dependence on build machines.

### 9.1. Influencing Factors

Artifacts can vary due to changing dependency versions, different compiler or plugin versions, different environment variables, embedded file timestamps, non-deterministic archive file order, different locales or timezones, embedded workspace absolute paths, random values or network responses, and different toolchains or platforms.

### 9.2. Pinning Dependencies

Do not declare only wide version ranges for release builds. Lockfiles or dependency locking fix exact dependency resolution.

~~~text
dependencies {
    library("com.example:core:2.1.4")
}

dependencyLocking {
    enabled = true
}
~~~

Syntax varies by DSL, but the goal is that subsequent builds resolve the exact same dependency graph.

### 9.3. Pinning the Toolchain

Compilers, linkers, formatters, packagers, and plugins can affect output bytes. Declare or record toolchain versions.

### 9.4. Hermetic Builds

Hermetic builds restrict undeclared machine or network dependencies. Task inputs must be explicitly specified; tools must not read arbitrary files outside the build graph.

### 9.5. Deterministic Packaging

For reproducible archives, stabilize file ordering, timestamps, permissions, and compression settings. Some formats support normalized timestamps so build times do not alter digests.

### 9.6. Verifying Reproducibility

Build twice in independent environments and compare digests. If digests differ, identify the source of variation before concluding the build is non-reproducible.

## 10. Dependency Closure and Self-Contained Artifacts

Artifacts may require dependencies to run. A dependency closure is the complete set of components needed to create or use an artifact as defined.

### 10.1. Thin Artifacts

Thin JARs or small packages may contain only application code and declare external dependencies. The runtime must download or supply the corresponding dependencies.

### 10.2. Fat Artifacts

Fat JARs or bundles package many dependencies into one file. This simplifies deployment but can increase size and cause resource conflicts.

### 10.3. Runtime Dependencies

Build dependencies and runtime dependencies differ. A compiler plugin may be needed during build but not in production. Artifact metadata must distinguish scopes.

### 10.4. Dependency Graphs

~~~text
catalog-service
├── catalog-domain
│   └── money-types
├── http-runtime
└── json-library
~~~

Dependency graphs identify which packages need resolution, which are bundled, and which are build-only.

### 10.5. Dependency Conflicts

Two dependencies may require different versions of the same library. The build system needs a resolution strategy and should record the final result in metadata or a lockfile.

## 11. Packaging and Artifact Structure

Packaging turns build outputs into distributable products.

### 11.1. File Layout

A package needs a clear, stable layout:

~~~text
catalog-release/
├── bin/
├── lib/
├── config/
├── docs/
└── manifest.json
~~~

### 11.2. File Permissions

Archives can carry permissions and executable bits. Builds should set proper permissions for scripts and binaries, while avoiding overly permissive read access on config files referencing secrets.

### 11.3. Symbolic Links

If an archive contains symlinks, extractors must handle them safely. Symlinks pointing outside the extraction directory can enable path traversal.

### 11.4. Path Traversal on Extraction

Untrusted archives may contain paths like `../../outside/file`. Extraction tools must normalize paths and ensure every file is written inside the destination root.

### 11.5. Archive Ordering and Metadata

File ordering, timestamps, and owner metadata can change digests. Reproducible builds must normalize these attributes.

### 11.6. Package Manifests

Manifests can describe files, digests, versions, licenses, targets, and entry points. They help installers or deploy tools understand packages without guessing from filenames.

## 12. Artifact Registries and Repositories

An artifact registry stores and distributes artifacts. Repositories can be package repositories, container registries, object storage, or build artifact management services.

### 12.1. Coordinates and Repository URLs

An artifact can be referenced by coordinates or URI:

~~~text
artifact("com.example:catalog-service:2.4.0")
~~~

Or:

~~~text
oci://registry.example.com/catalog-service@sha256:4f2c...
~~~

### 12.2. Repository Types

- Maven-compatible repositories for Java packages.
- npm registries for JavaScript packages.
- NuGet feeds for .NET.
- Python package indexes.
- OCI registries for container images and OCI artifacts.
- Generic artifact stores for archives and reports.

### 12.3. Local vs. Remote Repositories

Local repositories or caches speed up builds and support offline work. Remote repositories share artifacts across teams and pipelines.

### 12.4. Repository Configuration

A DSL can declare repositories:

~~~text
repositories {
    maven("https://repo.example.com/releases")
    oci("registry.example.com")
}
~~~

Credentials must be retrieved from secret stores or credential providers, never hardcoded in DSL sources.

### 12.5. Repository Trust

Not every repository is trustworthy. Allowlists, TLS, scoped credentials, package signature verification, and namespace checks may be needed to prevent dependency confusion.

## 13. Publishing Artifacts

Publishing pushes an artifact to a repository so other consumers can download or reference it.

A publish task can:

1. Identify the artifact and metadata.
2. Check version and repository policies.
3. Compute the digest.
4. Create or attach the manifest.
5. Sign the artifact or attestation if required by policy.
6. Upload contents.
7. Verify the upload.
8. Record a publish event.

### 13.1. Publish Is Not Build

Building creates content. Publishing distributes created content. Separating the two allows building once, testing and approving, and then publishing the same artifact.

### 13.2. Publish Idempotency

If a pipeline retries a publish, define behavior when the artifact already exists. For immutable coordinates, an identical digest can be confirmed as already published; a different digest must trigger a conflict.

### 13.3. Partial Publishes

Multi-artifact releases can fail mid-way. A release manifest or transactional status is needed so consumers do not mistake an incomplete set of artifacts for a complete release.

### 13.4. Access Control

Upload, download, delete, and promote permissions should be separated. Build jobs do not necessarily need permission to delete released artifacts.

## 14. Provenance and the Software Supply Chain

Provenance describes how an artifact was created and from which inputs.

A provenance record may contain source repository and revision, build definition or pipeline revision, builder identity, build environment, dependency materials, build parameters, output artifact digest, and build timestamp.

### 14.1. Source Revision

Recording the commit ID links an artifact to source. A branch name alone is insufficient because branches move.

### 14.2. Builder Identity

Builder identity identifies which pipeline or service created the artifact. For critical builds, define trusted builders and their permissions.

### 14.3. Build Attestations

An attestation is a structured statement about an artifact or build activity, signable so consumers can verify origin.

### 14.4. SBOM

An SBOM (*Software Bill of Materials*) lists software components inside an artifact, such as packages, versions, licenses, and dependency relationships.

SBOMs help locate artifacts containing vulnerable libraries, track licenses, understand transitive dependencies, and support inventory during security advisories.

### 14.5. Vulnerability Scanning

Scanners can analyze packages, binaries, or images. Scan results can also be artifacts linked to the scanned object's digest.

When an artifact's digest changes, old scan results do not automatically certify the new artifact as safe.

## 15. Signing and Verifying Artifacts

Digital signatures allow consumers to verify an artifact or attestation was created by an authorized identity.

### 15.1. Signing

A signing workflow can:

1. Compute the artifact digest.
2. Create a statement containing the digest and metadata.
3. Sign the statement using the builder or release service key.
4. Store the signature and corresponding certificate/reference.

### 15.2. Verification

Consumers verify whether the signature is valid, whether the key or certificate belongs to a trusted identity, whether the signature remains valid under policy, whether the digest in the statement matches the downloaded artifact, and whether provenance meets builder/source requirements.

### 15.3. Signing Keys

Private keys must be protected in a KMS, HSM, or dedicated signing service. Never store private keys in repositories or build scripts.

### 15.4. Key Rotation and Revocation

Keys can expire, leak, or be revoked. Systems must maintain key history to verify older artifacts and define policies when keys are compromised.

### 15.5. Signatures Do Not Alter Artifacts

Signatures are usually stored as metadata or linked objects. Do not modify artifact bytes after computing digests and signing.

## 16. Artifact Promotion Across Environments

Promotion is advancing the exact same artifact across stages such as development, test, staging, and production.

~~~text
Build once
   |
   v
Artifact A (digest X)
   |
   v
Development
   |
   v
Test and approval
   |
   v
Staging
   |
   v
Production
~~~

### 16.1. Build Once, Promote Many

A common principle is building an artifact once, then promoting the same digest across environments. If rebuilt for production, the output may differ from what was tested in staging.

### 16.2. Environment Configuration

Endpoints, replica counts, secret references, and feature flags are typically deployment configuration and should not be baked directly into artifacts if they vary by environment.

### 16.3. Approval Gates

Promotion can require passing tests, security scans, manual approvals, or policy checks. Approvals should bind to artifact digests so different contents cannot be approved by mistake.

### 16.4. Promotion Records

Record artifact digest, source/target environments, actor, timestamp, approval ID, and promotion outcome.

### 16.5. Do Not Rebuild During Promotion

If an artifact must change for production, distinguish valid configuration injection from creating a new artifact. If contents change, the digest also changes and must be re-verified.

## 17. Artifacts and Deployment Configuration

Artifacts and deployment configurations have distinct lifecycles.

Example:

~~~text
artifact:
    image = "registry.example.com/catalog@sha256:4f2c..."

deployment:
    replicas = 4
    region = "asia-southeast1"
    logLevel = "info"
    databaseSecret = secretRef("catalog-db")
~~~

The image contains code and runtime dependencies. Deployment config describes how to run the image in an environment.

### 17.1. Externalizing Configuration

Values varying by environment should be supplied via config, environment, or secret references. This enables the same artifact to run across environments.

### 17.2. Secrets

Secrets must not be packaged inside artifacts or public manifests. Store secrets in a secret manager and reference only keys or resource identities.

### 17.3. Config Compatibility

A new artifact version may require a new config schema. Build/deploy pipelines should validate matching configs before rollout.

### 17.4. Artifacts Are Not Running State

Artifacts describe produced software. Runtime state such as current replica count, pod health, or active traffic belongs to the deployment environment.

## 18. Multi-Platform Artifacts

A project can produce artifacts for multiple OSes, CPU architectures, or runtimes.

~~~text
artifacts/
├── catalog-linux-amd64
├── catalog-linux-arm64
├── catalog-windows-amd64.exe
└── catalog-macos-arm64
~~~

### 18.1. Target Triples

A target can specify architecture, vendor, operating system, and ABI. Build DSLs should describe targets explicitly instead of using generic labels like `linux`.

### 18.2. Cross-Compilation

Cross-compilation creates binaries for a target different from the build host. Toolchains, sysroots, and native dependencies must be compatible with the target.

### 18.3. Platform-Specific Dependencies

Native dependencies can differ across platforms. Artifact metadata must record targets so consumers pick the right variant.

### 18.4. Universal Packages

A package can hold multiple variants or a manifest pointing to each variant. Specify how resolvers select artifacts by environment.

## 19. Artifact Caching

Artifact caches store build outputs to avoid recomputation when inputs do not change.

### 19.1. Cache Keys

Cache keys can depend on source files, build scripts, compiler and plugin versions, dependency locks, build options, target platforms, and declared environment inputs.

If an output-affecting input is omitted from the cache key, the system may erroneously reuse stale artifacts.

### 19.2. Local vs. Remote Caches

Local caches serve a single machine. Remote caches allow multiple machines or CI workers to share results.

### 19.3. Cache Correctness

Cache hits are safe only when keys fully capture every influencing input. Do not cache tasks with unmodeled side effects as if they were pure tasks.

### 19.4. Caching Artifacts by Digest

Content-addressed artifacts support caching and deduplication. The same digest can reference identical content across multiple builds.

### 19.5. Cache Eviction

Caches need policies limiting size and age. Eviction deletes cached entries and must never accidentally delete released artifacts referenced by releases or deployments.

## 20. Artifact Retention and Cleanup

Artifacts can consume significant storage. Retention policies are needed by type, version, and usage status.

### 20.1. Retention Policies

Release artifacts can be retained long-term, snapshot builds by count or age, nightly builds with shorter retention, temporary outputs only for task or pipeline duration, and security evidence per audit requirements.

### 20.2. Do Not Delete Referenced Artifacts

Before cleanup, check whether an artifact is referenced by releases, deployments, rollback plans, or audit records.

### 20.3. Garbage Collection

With content-addressed storage, garbage collectors find objects no longer reachable from any valid reference. The process needs a grace period to avoid deleting newly uploaded objects before references are linked.

### 20.4. Legal Hold and Compliance

Some artifacts must be retained for investigations, regulations, or release records. Retention policies should support holds and deletion audits.

### 20.5. Artifact Deletion

High-privilege deletion can be restricted to administrators or repository owners. Record actor, reason, artifact identity, and timestamp.

## 21. Artifacts in DSL Build Graphs

A build DSL can model artifacts as nodes or output types in the task graph.

Example:

~~~text
task compile {
    inputs = sourceFiles("src/")
    outputs = artifact("classes", type = "directory")
}

task package {
    dependsOn = [compile]
    inputs = [artifact("classes")]
    outputs = artifact("application", type = "jar")
}

task verify {
    inputs = [artifact("application")]
    run = testJar(artifact("application"))
}

task publish {
    dependsOn = [verify]
    inputs = [artifact("application")]
    destination = repository("releases")
}
~~~

### 21.1. Producers and Consumers

Producers create artifacts; consumers read artifacts. The build engine must verify that referenced artifacts are declared by producers and that the dependency graph ensures producers run before consumers.

### 21.2. Typed Artifact References

A task may require a JAR artifact. Passing a directory or test report to that task should be rejected or require an explicit adapter.

### 21.3. Lazy Artifact Providers

An artifact provider can defer path resolution until a task actually needs it. This lets the build graph be configured without executing builds during the configuration phase.

### 21.4. Artifact Collections

A task can consume multiple artifacts:

~~~text
inputs = artifactCollection("runtimeLibraries")
~~~

Collections need rules for ordering, duplicate handling, and preserving metadata for each element.

### 21.5. Optional Outputs

A task may produce an artifact only under certain conditions. Consumers must know an output is optional and handle missing artifacts instead of assuming files always exist.

### 21.6. Output Validation

After a task finishes, the build engine can verify outputs exist, match the expected type, are non-empty when required, and stay within declared output directories.

## 22. Artifact Manifests and SBOMs

Manifests describe a specific artifact. SBOMs describe components inside the artifact.

### 22.1. Manifest

~~~json
{
  "artifact": {
    "name": "catalog-service",
    "version": "2.4.0",
    "type": "container-image",
    "digest": "sha256:4f2c..."
  },
  "build": {
    "id": "build-1842",
    "sourceRevision": "a81c92d",
    "builder": "ci-release"
  }
}
~~~

### 22.2. SBOM

An SBOM can list:

| Component | Version | Type |
|---|---|---|
| `http-runtime` | `4.2.1` | Direct dependency |
| `json-core` | `2.8.0` | Transitive dependency |
| `crypto-provider` | `1.9.3` | Runtime library |

SBOMs must link to the artifact digest so readers know exactly which object the inventory describes.

### 22.3. SBOM Formats

Common formats include SPDX and CycloneDX. Tooling must specify format/version so consumers parse accurately.

### 22.4. Scan Results

Security scan reports should also record the scanned artifact's digest, scanner version, database snapshot or scan timestamp, and policy thresholds. A scan result for an older image digest does not automatically apply to a newer image.

## 23. Artifacts and Rollback

Rollback restores an environment to a previously known working artifact version.

### 23.1. Retaining Historical Artifacts

Rollback is only feasible if older artifacts still exist and can be re-downloaded. Retention policies must cover the supported rollback window.

### 23.2. Deploying by Digest

Using digests ensures rollback reverts to exact image contents even if tags have been updated.

### 23.3. Database Migrations

Rolling back an application artifact does not necessarily reverse database migrations. Manage compatibility between application versions and schema versions.

### 23.4. Rollback Records

Record before/after artifacts, actor, timestamp, reason, deployment ID, and health check results.

### 23.5. Forward Fixes

In some situations, a forward fix is safer than a rollback. Systems still need historical artifacts for investigation and comparison.

## 24. Artifact Compatibility

Artifacts can depend on target runtimes, APIs, schemas, or environments.

### 24.1. Runtime Compatibility

A JAR may require Java 21. Metadata should record minimum runtime or target bytecode versions.

### 24.2. API Compatibility

Newer libraries may change public APIs. Package metadata or release notes can document compatibility ranges.

### 24.3. Config Schema Compatibility

Newer application versions may require new config fields. Build/deploy pipelines should validate configs per artifact version.

### 24.4. OS and Architecture

Native binaries require matching OS, architecture, and ABI. Never share one artifact identity across incompatible binaries if consumers cannot distinguish variants.

### 24.5. Artifact Contracts

Consumers need to know which entry points, ports, files, protocols, or schemas an artifact provides. Contracts can be documented in metadata or deployment descriptors.

## 25. Security When Creating and Distributing Artifacts

Artifacts are part of the software supply chain. Build and publish pipelines must protect both contents and origin.

### 25.1. Do Not Package Secrets

Secrets from sources, environments, or build logs can accidentally be copied into archives, image layers, or metadata. Exclude sensitive files and scan artifacts before publishing.

### 25.2. Build Isolation

Build scripts and dependencies can execute arbitrary code. Runners need least-privilege permissions, workspace isolation, and scoped credentials.

### 25.3. Dependency Verification

Checksums or signatures of dependencies can be verified before use. Lockfiles only fix coordinates/versions; they do not by themselves prove a package is trustworthy.

### 25.4. Artifact Scanning

Scan for malware, vulnerabilities, licenses, and secrets prior to publishing or promoting. Link results to digests.

### 25.5. Trusted Publishers

Only authorized identities may publish to release repositories. Protect tokens, prefer short-lived credentials, and log audit events.

### 25.6. Archive Extraction

Consumers must guard against path traversal, symlink escapes, decompression bombs, and dangerous file permissions when extracting untrusted artifacts.

### 25.7. Verify Before Deploy

Deployment controllers can require digests, signatures, provenance, and scan policies to pass before permitting deployment.

## 26. Artifact Performance and Size

Large artifacts increase upload, download, storage, and deployment times.

### 26.1. Removing Unnecessary Files

Do not bundle source maps, test fixtures, temporary files, or internal docs if the runtime does not need them. Certain files can be published separately under different classifiers.

### 26.2. Compression

Compression reduces storage at the cost of CPU during packaging and extraction. Pick compression levels suited to content types and environments.

### 26.3. Container Layers

Layers can be cached and shared. Reordering layers or copying too many volatile files breaks cache efficiency.

### 26.4. Deduplication

Content-addressed storage stores duplicate content once and lets multiple artifacts reference it. Balance indexing and garbage collection costs.

### 26.5. Splitting Artifacts

Debug symbols, source archives, or optional plugins can be split into separate artifacts to keep runtime packages small.

## 27. Observing and Diagnosing Artifacts

When an artifact is missing, wrong, or fails to deploy, metadata and build records help trace root causes.

Useful information includes:

- Build ID and producing task.
- Artifact identity and digest.
- Source revision.
- Dependency lock state.
- Toolchain versions.
- Build parameters.
- Upload/publish status.
- Scan/signature results.
- Deployment references.

### 27.1. Build Failures and Missing Artifacts

If a compile task fails, the package task must not publish a stale artifact left in the output directory. The build engine must separate current-run outputs from stale outputs.

### 27.2. Artifact Mismatches

If a manifest digest does not match the file, halt promotion and investigate. Never automatically update manifests to mask mismatches.

### 27.3. Unavailable Artifacts

If a repository cannot find an artifact by coordinates, check version, repository, permissions, retention, and publish outcomes.

### 27.4. Traceability

From a deployment, trace back to digest, release, build ID, source revision, and approval policies. From a source revision, find all artifacts built from that revision.

## 28. Comprehensive Example: DSL Building and Publishing Artifacts

A project might declare:

~~~text
project "catalog-service" {
    version = "2.4.0"

    source {
        main = "src/main/"
        resources = "src/resources/"
    }

    toolchain {
        java = "21"
        compiler = "javac-21"
    }

    dependencies {
        library("com.example:http-runtime:4.2.1")
        library("com.example:json-core:2.8.0")
    }

    task compile {
        inputs = source.main
        outputs = artifact("classes", type = "directory")
    }

    task package {
        dependsOn = [compile]
        inputs = [artifact("classes"), source.resources]
        outputs = artifact("application", type = "jar")
        archiveName = "catalog-service-2.4.0.jar"
    }

    task sbom {
        inputs = [artifact("application")]
        outputs = artifact("inventory", type = "cyclonedx-json")
    }

    task verify {
        inputs = [artifact("application"), artifact("inventory")]
        requireTests = true
        requireNoCriticalVulnerabilities = true
    }

    task publish {
        dependsOn = [verify]
        inputs = [artifact("application"), artifact("inventory")]
        repository = "releases"
        immutable = true
    }
}
~~~

Conceptual workflow:

1. Resolve toolchain and dependencies.
2. Compile sources into class files.
3. Package class files and resources into a JAR.
4. Generate an SBOM for the artifact.
5. Run tests and security verification.
6. Compute digest and create metadata.
7. Publish artifact and SBOM to the release repository.
8. Record build provenance and publish records.

Published artifacts can then be referenced by a deployment project:

~~~text
deployment "catalog-production" {
    application = artifact(
        "com.example:catalog-service:2.4.0"
    )

    environment = "production"
    replicas = 4
    region = "asia-southeast1"
}
~~~

In a real pipeline, deployments should pin verified digests so contents cannot change if tags or version aliases move.

## 29. Artifact Design Principles in a DSL

When designing an artifact model and build DSL, clearly define:

1. Artifact identity and coordinates.
2. Artifact type and target platform.
3. Producer tasks and consumer tasks.
4. Inputs, output paths, and output collections.
5. Metadata schema and versioning.
6. Digests and content verification.
7. Immutability after publishing.
8. Dependency closure and lock state.
9. Build reproducibility and toolchain provenance.
10. Repositories, publish policies, and access control.
11. Signatures, attestations, and SBOMs.
12. Promotion, deployment references, and rollbacks.
13. Retention, archiving, and garbage collection.
14. Security checks before distribution.

A clear artifact model enables build engines to validate dependency graphs, cache accurately, publish controllably, and provide traceability across the software lifecycle.

## 30. Common Mistakes

**Equating source with artifacts.** Source is input; an artifact is a created and managed output for downstream use.

**Using temporary paths as identity.** Paths on build machines are not durable identifiers for other systems.

**Overwriting published artifacts.** This breaks immutability, corrupts caches, and prevents rebuilding releases.

**Pinning containers by tag alone.** Tags can change; digests identify exact contents.

**Not recording dependency and toolchain versions.** Subsequent builds can produce different results without obvious causes.

**Rebuilding during promotion.** Production artifacts may differ from artifacts tested in staging.

**Putting environment secrets into packages.** Secrets can linger in image layers or archives longer than intended.

**Not validating archive paths.** Untrusted artifacts can write files outside destinations during extraction.

**Treating hashes as proof of origin.** Hashes verify content; provenance and signatures verify builders and publishers.

**Not binding scan results to digests.** Scan reports from old artifacts do not prove new artifacts are safe.

**Age-based cleanup ignoring references.** Artifacts still referenced by releases or rollbacks may be deleted.

**Dropping old metadata schemas.** Systems may fail to read manifests of historical artifacts.

## 31. Key Takeaways

- An artifact is an identified product of building or packaging, such as a binary, library, archive, container image, deployment package, documentation, or report.
- Artifacts differ from source, intermediate build outputs, releases, and deployments.
- Build graphs must describe producers, consumers, inputs, and artifact outputs.
- Metadata, coordinates, versions, and targets identify and distribute the right artifacts.
- Digests verify content; provenance and signatures verify origin.
- Published artifacts should be immutable; use digests to reference exact contents.
- Reproducible builds need dependency locks, pinned toolchains, and controlled build environments.
- Dependency closures define components required to build or run products.
- Registries store and distribute artifacts; publishing needs policies, permissions, and retry handling.
- SBOMs and scan results must link to specific artifact digests.
- Promotion should carry the exact same artifact across environments; environment configuration is managed separately.
- Retention and garbage collection must respect release, deployment, and rollback references.
- Deployments must verify artifacts before running and record deployed digests.

## 32. Self-Assessment Questions

1. What is an artifact and how does it differ from source code, build output, release, and deployment?
2. Name five types of artifacts a build pipeline can produce.
3. Why do artifacts need stable identities and metadata?
4. Which components usually make up coordinates?
5. What two different questions do version and digest answer?
6. Why should published artifacts be immutable?
7. What is a reproducible build? Which factors make outputs non-reproducible?
8. Distinguish thin artifacts, fat artifacts, and dependency closures.
9. What role do artifact registries play in distribution?
10. What information do provenance and SBOMs provide?
11. How does a hash differ from a digital signature?
12. Why should you build once and promote the same digest across environments?
13. How should artifacts and deployment configuration be separated?
14. Which inputs must a cache key contain to avoid reusing wrong stale outputs?
15. How can cleanup avoid deleting artifacts still referenced by releases or deployments?
16. Why must scan results be attached to artifact digests?
17. Design a build DSL creating a JAR, SBOM, test report, and publish record.
18. When rolling back an application with database migrations, which artifacts and compatibility information must be retained?
