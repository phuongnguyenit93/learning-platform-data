# Publishing Complete Binary Data Along with Dependency Metadata in Sonatype Nexus Repository

## Lesson Objectives

A pipeline may report **publish succeeded**, yet downstream applications still fail to build because only the JAR file was uploaded without a POM, an npm package lacks dependency metadata, or a Docker image has a manifest pointing to unreadable layers. For artifacts to be truly reusable through CI/CD, you must publish **both the binary content and meaningful dependency metadata for each format**.

In **Sonatype Nexus Repository**, the release team's responsibility is to ensure a package version can be discovered, read, verified, and properly consumed from a clean client—not merely that a record appears in the admin UI.

After completing this lesson in the **Publishing Workflow** chapter, learners will be able to:

1. Distinguish byte content, package-protocol metadata, internal Nexus management metadata, and supplementary provenance/security data.
2. Identify the publishable artifact set for Maven, npm, and Docker/OCI; understand Maven POMs, npm `package.json`/registry metadata, and Docker manifests/configs/layers.
3. Design a release workflow covering build, test, metadata validation, publishing to hosted, re-downloading via group/read endpoints, and comparing checksums/digests.
4. Handle transitive dependencies, parent/BOMs, npm dependencies/peerDependencies, image tags/digests, and multi-architecture images.
5. Control permissions, version immutability, retries after upload failures, retention/backup, and rollback capability.
6. Distinguish "bytes exist" from "clients can consume it" and write end-to-end verification tests on a clean CI runner.

> **Version note:** Examples focus on Nexus Repository 3, though repository policies, features, HTTP endpoints, and format distribution details may vary by version/edition. Illustrative commands and hostnames must be adapted and verified against your active Maven/npm/Docker/Nexus versions before applying to production.

## 1. What Does "Complete Publication" Mean?

An artifact is considered **ready for consumption** when an authorized client can retrieve the right version along with all required content and dependencies per the package protocol, and pass agreed verification checks.

Simple examples:

- For **Maven**, a JAR must accompany its POM so Maven understands its GAV and dependencies; sometimes parent POMs, BOMs, submodules, or classifiers are also required.
- For **npm**, a tarball containing packaged code must accompany the package/version metadata used by npm registries for resolution, including dependency declarations and valid URLs/integrity.
- For **Docker/OCI**, an image comprises a manifest and the objects it references: config, layers, or child manifests within a multi-platform index.

This does not mean all bytes and metadata live inside a single file. Nexus manages **assets, components, paths, and blobs** according to the corresponding format structure, while clients interact via ecosystem-specific APIs and metadata.

| Layer | Role | Example |
| --- | --- | --- |
| **Binary/content** | Actual bytes of a resource | `.jar`, npm `.tgz`, OCI image layer |
| **Format-specific metadata** | Helps tools resolve packages, dependencies, and downloadable content | Maven POM, npm package metadata, Docker/OCI manifest |
| **Nexus management metadata** | Repository mapping, asset/path, storage info, and state | Component/asset, blob reference, checksum, format info |
| **Supplementary provenance/attestation** | Records who/what conditions built and approved the release | CI run, commit, signature, SBOM, test results |

**A business-level metadata file is still byte data when stored/transmitted.** For example, a POM is XML downloaded as an asset; a Docker manifest is JSON with its own digest. Never equate "metadata" strictly with a single database table.

### 1.1. What Is Insufficient?

| Insufficient practice | Potential consequence |
| --- | --- |
| Uploading only the JAR to hosted | Maven lacks POM/dependencies or fails to resolve modules properly |
| Publishing a POM with wrong version/GAV | Clients download the wrong asset, fail to find it, or get broken dependency trees |
| Publishing an npm tarball outside the registry flow | Registry metadata/versions/dist-tags are incompatible with npm clients |
| Storing a Docker image only as an arbitrary tar file | Docker Registry clients cannot obtain manifests/layers via registry APIs |
| Checking only `200 OK` on one URL | Does not prove transitive dependencies, plugins, or image layers are intact |
| Checking only Nexus UI/search | May not verify actual bytes, client permissions, or runtime behavior |
| Comparing only tag/version names | Mutated tags or overwritten releases can return different bytes than before |
| Backing up blobs without metadata/configuration | Restore may fail to reconstruct mappings from packages to content |

### 1.2. General Workflow

~~~mermaid
flowchart TD
    SRC["Controlled source/commit and dependencies"]
    B["Build + test"]
    PACK["Package binary + format-valid metadata"]
    CHECK["Verify GAV/version, dependencies, checksum, license"]
    PUB["Publish via protocol to Nexus hosted"]
    GET["Clean client downloads from read endpoint"]
    VERIFY["Verify bytes, dependency graph, and smoke test"]
    REC["Record release trace, retention, backup, and rollback readiness"]

    SRC --> B --> PACK --> CHECK --> PUB --> GET --> VERIFY --> REC
~~~

Nexus can contain multiple **hosted** repos for different formats; **proxies** access/cache upstream dependencies, and **groups** typically act as unified read endpoints. In standard workflows, **publish directly to hosted**, then let consumers read via an appropriate group/registry endpoint. Do not assume every group is a write target.

## 2. Designing the Release Contract Before Writing Commands

A release pipeline should explicitly know:

- **Identity:** package name or GAV, version, target repository, format, and classifier/tag when needed.
- **Content set:** JAR/POM/modules, npm tarball/manifest metadata, OCI manifest/config/layers.
- **Dependency relationships:** transitive dependencies, BOM/parent, registry sources, base images, and external runtime prerequisites.
- **Immutability:** the same release version or digest must reference approved content; mutable tags are managed separately.
- **Permissions:** who can write, who can only read; never use admin tokens across all CI jobs.
- **Verification:** expected hash/digest, re-downloading from a separate client, and running smoke tests.
- **Provenance:** commit, CI run, toolchain, environment, approval record, SBOM/signature requirements if applicable.
- **Lifecycle:** retention period, rollback readiness, RPO/RTO, and backups.

Example format-independent release record:

~~~yaml
release:
  service: payment-api
  version: "2.4.0"
  sourceCommit: "<commit-id-from-ci>"
  ciRun: "<ci-run-id>"
  repository: "<hosted-repository>"
  artifacts:
    - name: "<package-or-image-reference>"
      sha256: "<verified-hex-digest>"
  approvedFor: ["staging"]
  provenanceRef: "<immutable-build-record>"
~~~

This is an **illustrative schema for a release record**, not a Nexus configuration YAML, nor a structure Nexus automatically creates or enforces. Link this data with CI, approval systems, or a governed record store.

## 3. Separating Publish Paths and Consume Paths

~~~mermaid
flowchart LR
    CI["CI publisher"]
    MH["Maven hosted"]
    NH["npm hosted"]
    DH["Docker hosted"]
    MG["Maven read group"]
    NG["npm read group"]
    DG["Docker read/group endpoint if supported"]
    MP["Maven proxy"]
    NP["npm proxy"]
    DP["Docker proxy"]
    CONS["Developer / CI / CD consumers"]

    CI -->|"mvn deploy"| MH
    CI -->|"npm publish"| NH
    CI -->|"docker push"| DH

    MH --> MG
    MP --> MG
    NH --> NG
    NP --> NG
    DH --> DG
    DP --> DG

    CONS -->|"Maven resolve"| MG
    CONS -->|"npm install"| NG
    CONS -->|"Docker pull"| DG
~~~

*Logical model; does not imply Maven/npm/Docker share identical URL paths, or that Docker groups are supported uniformly across all versions.*

### 3.1. Hosted Is Where Published Artifacts Are Controlled

- Maven hosted receives JARs, POMs, and accompanying assets via Maven deploy.
- npm hosted receives packages via the npm registry publish protocol.
- Docker hosted receives manifests and blobs via the Docker Registry API.
- Proxies are for **reading/caching from external sources**, not for arbitrarily uploading internal releases.
- Groups provide **aggregated reads** over format-compatible member repositories, without storing an independent copy of all content.

### 3.2. Permissions and Endpoints Must Be Separated

A CI publisher should only have publish access to the required hosted repo. A testing or deployment job only needs read access on authorized endpoints. Maven deployment credentials, npm tokens, and Docker login secrets should be injected at runtime by a secret manager/CI. Never put admin accounts, passwords, or real tokens into `pom.xml`, `package.json`, Dockerfiles, or Git repositories.

For Docker, hostnames/ports/connectors and reverse proxies must be configured appropriately for registry clients; do not blindly apply Maven/npm `/repository/<name>/` URLs to every Docker deployment.

## 4. Maven: Required Publish Content Set

A Java library has coordinates:

~~~text
vn.example.platform:payment-client:2.4.0
~~~

A standard release may contain:

~~~text
vn/example/platform/payment-client/2.4.0/
├── payment-client-2.4.0.jar
├── payment-client-2.4.0.pom
├── payment-client-2.4.0-sources.jar    (if released)
└── payment-client-2.4.0-javadoc.jar    (if released)
~~~

This is the **Maven logical layout**. Nexus decides how bytes are stored in the blob store; checksums and version metadata may also be handled by Maven/Nexus depending on version behavior.

### 4.1. JAR and POM Are Equally Important

- **JAR** provides the compiled library code.
- **POM** describes `groupId`, `artifactId`, `version`, `packaging`, dependencies, and Maven metadata.
- **Parent POM** or **BOM** may provide dependency management; consumers must be able to resolve those references.
- **Classifiers** like `sources`/`javadoc` are supplementary assets under the same GAV when released by the project.
- **`maven-metadata.xml`** participates in Maven version/snapshot resolution; never treat it as a substitute for the POM or JAR.

A JAR compiling on the publisher machine does not prove a fresh runner has all transitive dependencies. Maven clients must read the POM and dependent POMs; therefore **verifying a JAR publish must include verifying the POM and dependency tree**.

### 4.2. Example POM with Real Dependencies

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>vn.example.platform</groupId>
  <artifactId>payment-client</artifactId>
  <version>2.4.0</version>
  <packaging>jar</packaging>

  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.13</version>
    </dependency>
  </dependencies>
</project>
~~~

**Note:** the `slf4j-api` dependency here is only to illustrate Maven metadata, not to assert that a real `payment-client` product uses this dependency. For actual releases, information must come from the tested source/POM.

### 4.3. Special Considerations for Maven SNAPSHOT

Version `2.5.0-SNAPSHOT` can be mapped by Maven to timestamped assets and snapshot metadata. Publishers must use a repository with a matching version policy; consumers must have Maven snapshot resolution enabled. A POM/JAR existing in hosted does not guarantee a Maven client will download it if client settings allow releases only.

**Never substitute a SNAPSHOT for a stable release in production deployments.** For rollback, use a recorded version/digest, retaining the corresponding bytes and POM per policy.

## 5. Maven: Publishing JAR/POM from a CI Project

### 5.1. Declaring the Deploy Target

In a Maven project, configure `distributionManagement` (inside `<project>`):

~~~xml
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
~~~

Release versions deploy to the release hosted repo, and SNAPSHOT versions deploy to the snapshot hosted repo per Maven rules. Maven publishes artifacts attached to the project/lifecycle; **do not assume every file sitting in `target/` is automatically attached and uploaded**. If sources/javadocs or extra artifacts are required, configure the corresponding plugins to attach them properly during build/deploy.

### 5.2. Maven Credentials

The `<server>` entry in settings must have an ID matching `distributionManagement.repository.id` exactly, not just matching the hostname:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-maven-releases</id>
      <username>CI_INJECTS_USER_HERE</username>
      <password>CI_INJECTS_TOKEN_HERE</password>
    </server>
    <server>
      <id>nexus-maven-snapshots</id>
      <username>CI_INJECTS_SNAPSHOT_USER_HERE</username>
      <password>CI_INJECTS_SNAPSHOT_TOKEN_HERE</password>
    </server>
  </servers>
</settings>
~~~

The `CI_INJECTS_...` strings are **placeholders**, not real values and not Maven variable interpolation syntax. In actual runs, CI must inject secrets securely using a mechanism verified for your Maven version and runner. Never commit settings files with credentials or print secrets into logs.

### 5.3. Release Commands

From tested and approved Maven source:

~~~bash
mvn --batch-mode --settings ./ci-publish-settings.xml clean verify
mvn --batch-mode --settings ./ci-publish-settings.xml deploy
~~~

The two commands illustrate the stages. Depending on the Maven lifecycle config, `deploy` may also run preceding phases; in practice, design pipelines to avoid redundant rebuilds and **ensure the tested bytes are the exact bytes published**. You can use a designed and supported build-once/promote workflow instead of rebuilding from source in the release phase when high immutability is required.

Never use `-DskipTests` unconditionally to "speed up the release" without independent test evidence on the exact same artifact. If another tool packages artifacts, record bytes after every stage.

### 5.4. Publishing a JAR File Not Originating from a Project

If a vendor only supplies a verified JAR/POM, you can use `deploy-file`:

~~~bash
mvn --batch-mode --settings ./ci-publish-settings.xml \
  org.apache.maven.plugins:maven-deploy-plugin:3.1.3:deploy-file \
  -Dfile=./incoming/vendor-sdk-1.2.0.jar \
  -DpomFile=./incoming/vendor-sdk-1.2.0.pom \
  -DrepositoryId=nexus-maven-releases \
  -Durl=https://nexus.example.internal/repository/maven-releases/
~~~

Read the original POM to verify GAV, dependencies, BOM/parent, and licensing terms. **Never generate a synthetic POM if the JAR requires transitive dependencies**; if no POM exists, generate a minimal POM only after verifying it is genuinely appropriate. The Maven Deploy Plugin version here is an example—check Maven/JDK compatibility and actual policy.

## 6. Maven: Verifying from a Clean Consumer

After publish, use a **read-only** Maven settings file pointing to the group containing the release hosted repo and approved proxies.

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

If the group requires authentication, provide read credentials in settings with ID `nexus-maven-public`. Do not use publisher credentials by default for consumers.

Example testing download of the dependency and transitive dependencies:

~~~bash
mvn --batch-mode --settings ./ci-read-settings.xml \
  -Dmaven.repo.local=./.m2-release-smoke \
  org.apache.maven.plugins:maven-dependency-plugin:3.6.1:get \
  -Dartifact=vn.example.platform:payment-client:2.4.0 \
  -Dtransitive=true
~~~

Items to verify:

1. Maven retrieves both **POM and JAR** for the exact GAV via the group.
2. Parent/BOM and transitive dependencies resolve from authorized sources.
3. The re-downloaded JAR checksum matches the artifact published by CI.
4. A consumer project compiles/tests—not just running `dependency:get`.
5. The runner uses a clean local repository; avoid stale `.m2` caches masking a broken build.

Do not assume running `mvn dependency:tree` on the publisher machine is sufficient; it may use local artifacts not yet served by Nexus.

## 7. npm: Tarball and Package Metadata Must Be Consistent

For npm, a published package normally includes a **tarball containing package files** and **registry metadata** for name, version, dependencies, distribution details, and dist-tags. The `npm publish` tool handles the protocol so hosted registries serve these properly.

A minimal `package.json`:

~~~json
{
  "name": "@example/ui-kit",
  "version": "1.8.0",
  "description": "Internal UI library",
  "main": "./dist/index.js",
  "files": ["dist", "README.md"],
  "dependencies": {
    "lodash": "^4.17.21"
  },
  "peerDependencies": {
    "react": "^18.0.0"
  }
}
~~~

**This is illustrative data.** Do not claim these packages/versions are required for any real product. For actual releases, dependency metadata, entry points, module types, and other settings must match the tested source code.

### 7.1. Key Dependency Metadata Types

| npm field | Meaning | What to verify |
| --- | --- | --- |
| `dependencies` | Packages needed in standard runtime environments | Version ranges, installability from authorized registries |
| `peerDependencies` | Compatibility with packages supplied by the host application | Version ranges, npm client behavior, integration tests |
| `optionalDependencies` | Packages that may be skipped during install under certain conditions | Which features work when the dependency is absent |
| `devDependencies` | Dependencies used to build/test the package | Do not assume any are installed as consumer runtime dependencies |
| `bundledDependencies` | Dependencies packaged directly inside the tarball | Tarball contents/licenses and bundle size |
| `exports`, `main`, `types` | Define entry points and type definitions | Consumers can import/require/typecheck |
| `files`, `.npmignore` | Control which files enter the tarball | `dist/` is not missing; secrets/sensitive sources are excluded |
| `engines` | Expected runtime compatibility | Node/npm versions supported by the organization |

A **consuming application's** `package-lock.json` pins the dependency tree under appropriate conditions. Do not confuse the lockfile with the metadata needed inside a library's tarball; for libraries, declaring package version and dependency ranges in `package.json` remains crucial.

### 7.2. Inspecting the Package Before Publish

From the npm package directory:

~~~bash
npm run build
npm test
npm pack --dry-run
~~~

The `build`/`test` scripts are examples; run only when defined and configured by the project. `npm pack --dry-run` displays files expected in the package; inspect the output to ensure `dist/` and entrypoints are present while secrets/non-distributable files are excluded.

You can generate a test tarball with `npm pack` to inspect contents, but **never upload a tarball by manually copying files into the blob store**. Publish via the npm CLI/registry protocol supported by Nexus.

### 7.3. Publishing to npm Hosted

Example hosted endpoint:

~~~text
https://nexus.example.internal/repository/npm-hosted/
~~~

The CI publisher uses registry configuration and a token supplied at runtime. Example command:

~~~bash
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
~~~

If the package has a scope and appropriate access policy, check `publishConfig.registry` in `package.json` when needed to avoid accidentally publishing to the public registry. **Never place real tokens in commands or committed files.** npm authentication settings (tokens/path scopes/realms) must be verified on your active npm/Nexus versions.

**Versioning note:** unlike creating a new Git tag, `npm publish` releases a specific package-version. If the same name/version already exists, the registry may block republishing; never bypass immutable release policies to silently modify bytes. Cut a new version following your semver/release policy.

### 7.4. npm dist-tag Is Dynamic Metadata

`latest` is not the name of a fixed binary. A dist-tag can move its pointer across published versions depending on registry policy:

~~~text
@example/ui-kit@1.8.0  -> one published tarball version
@example/ui-kit@1.9.0  -> another published tarball version
dist-tag latest         -> may point to 1.9.0
~~~

Thus, deploying via `npm install @example/ui-kit@latest` can receive a different version later. For reproducible builds, keep a controlled lockfile and run `npm ci` in consuming applications where appropriate, combined with registry access policies.

### 7.5. Verifying npm from a Clean Client

The client reads through an npm group containing the authorized hosted and proxy repos:

~~~bash
npm view @example/ui-kit@1.8.0 --json \
  --registry=https://nexus.example.internal/repository/npm-read/

npm pack @example/ui-kit@1.8.0 \
  --registry=https://nexus.example.internal/repository/npm-read/
~~~

Running `npm pack` against the registry fetches the tarball to inspect the real package. For a full smoke test, create an isolated consumer project, run `npm ci` (if an appropriate lockfile exists), and verify import/typecheck/runtime behavior. Check `dist.tarball`, `dist.integrity` from registry metadata, and actual hash/contents when verification rules require.

A package appearing in `npm view` without a downloadable tarball or missing `dist/index.js` still fails the release contract.

## 8. Docker/OCI: Manifest Must Reference Downloadable Blobs

Docker images differ from Maven/npm: clients interact with the **Registry HTTP API**. An image typically consists of:

- **Tag**: a human-readable name such as `team/payment-api:2.4.0`.
- **Manifest**: a document describing the config and layers by digest; the manifest itself also has a digest.
- **Config**: JSON describing image configuration, layer info, and other attributes.
- **Layers**: blobs holding filesystem changes across layers.
- **Image index/manifest list**: may reference multiple platform-specific manifests when publishing multi-platform images.

~~~mermaid
flowchart TD
    TAG["Tag: payment-api:2.4.0"]
    INDEX["OCI index / manifest list (if multi-platform)"]
    AMD["Manifest linux/amd64"]
    ARM["Manifest linux/arm64"]
    CONF["Config digest"]
    L1["Layer digest A"]
    L2["Layer digest B"]

    TAG --> INDEX
    INDEX --> AMD
    INDEX --> ARM
    AMD --> CONF
    AMD --> L1
    AMD --> L2
~~~

*Platform manifests typically reference their own config/layer sets; this diagram simplifies one branch for illustration. A single-platform image may omit an image index.*

**Never upload a standalone `.tar` file to Maven/npm hosted and call it a Docker registry image.** Docker clients require properly linked metadata and blobs per the registry protocol. Use `docker push` or supported OCI tooling.

### 8.1. Building, Tagging, and Pushing to Docker Hosted

Example registry endpoint configured with appropriate HTTPS, DNS, permissions, and Docker connector/reverse proxy:

~~~bash
docker build -t registry-push.example.internal/team/payment-api:2.4.0 .
docker login registry-push.example.internal
docker push registry-push.example.internal/team/payment-api:2.4.0
~~~

The login account needs push rights to the target Docker hosted repo. On CI, use a credential injection method that does not expose passwords in command history/logs; `docker login --password-stdin` is one approach when integrated with a secret manager. Never expose Docker credentials in Dockerfiles or image layers.

The Docker client/registry transfers the manifest and required blobs per protocol; **it is never a manual file copy into the blob store**.

### 8.2. Verifying Digest Rather Than Tag Alone

After pushing, use a suitable client tool to query the manifest at the registry:

~~~bash
docker buildx imagetools inspect registry-push.example.internal/team/payment-api:2.4.0
~~~

This command requires Docker Buildx with `imagetools`; if unavailable, use an organization-approved registry/OCI client. Save the **appropriate manifest or image index digest** into the release record. Then test pulling from the **real read endpoint** and compare digests:

~~~bash
docker pull registry-read.example.internal/team/payment-api:2.4.0
docker image inspect registry-read.example.internal/team/payment-api:2.4.0
~~~

`docker image inspect` inspects local image details; to compare exact registry manifest/index digests, use the corresponding registry tooling/source. Never assume Image ID, config digest, and manifest digest are the same value.

### 8.3. Tags Are Mutable References

~~~text
Day 1: payment-api:stable -> manifest digest A
Day 5: payment-api:stable -> manifest digest B
~~~

If a deployment specifies `:stable`, a new node pulling on Day 5 may receive content B while older nodes still run A. For releases needing the exact tested bytes, keep a reference like:

~~~text
registry-read.example.internal/team/payment-api@sha256:<manifest-or-index-digest>
~~~

This is only a syntax template, not a real digest. Ensure that digest remains served by the registry and is not cleaned up before the rollback window ends.

### 8.4. Multi-Platform Images

If an application runs on both `linux/amd64` and `linux/arm64`, one tag can point to an image index containing manifests for each platform. Buildx can build/push multi-platform images in pipelines when supported by the builder/registry:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry-push.example.internal/team/payment-api:2.4.0 \
  --push .
~~~

During testing, pull/run on target platforms or matching environments; do not conclude a multi-platform image is complete just because an amd64 machine pulls successfully. Record the **index digest** and/or per-platform manifests as required for deployment.

## 9. Binaries and Metadata Must Match, Not Just Share a Version

One of the most dangerous failures is **metadata saying one thing while bytes do another**:

| Format | Example mismatch | Impact |
| --- | --- | --- |
| Maven | POM version `2.4.0`, JAR from build `2.3.9` | Consumers receive unexpected code; hard to roll back |
| Maven | POM omits transitive dependency | Missing classes at build or runtime |
| Maven | Parent/BOM unresolvable through group | Maven fails building dependency graph |
| npm | `package.json` points `main=dist/index.js` but tarball lacks `dist/` | `import` or `require` fails |
| npm | Registry metadata lists version, tarball fails to download | `npm install` fails |
| npm | Wrong `peerDependencies` compatibility range | Conflicts or failures during integration |
| Docker | Manifest references unreadable layer/config | Docker pull or container startup fails |
| Docker | Tag repointed after testing | Production receives unapproved image |
| General | Only filename checksum exists, no actual content comparison | Cannot verify downloaded bytes match |

**Acceptance rule:** verify published bytes **from the exact endpoint clients will use**, never relying solely on publisher local files or UI status.

## 10. Guarding Against Partial Uploads and Dangerous Retries

A publish can be interrupted mid-flight by timeouts, network drops, full storage backends, expired tokens, or build tool/upstream errors. When CI sees a failed request, it does not guarantee nothing was written.

Examples:

1. Maven uploaded the JAR, but POM or metadata upload failed to complete.
2. `npm publish` failed while the client awaited a response, even though the registry received part or all of the request.
3. Docker pushed layers, but failed to publish the complete manifest/tag; some blobs may exist while the tag remains unresolvable.

Protocols and versions have distinct transaction/retry semantics; **never assume the blob store and metadata/datastore share a single ACID transaction across all artifact types**.

### 10.1. Safe Behavior on Pipeline Timeout

- Check the package/version state on hosted via supported API/clients.
- Re-download content and POM/tarball/manifest from the read endpoint and verify checksum/digest.
- If the entire version is intact and valid, record verified success; avoid republishing just because the response was lost.
- If assets are missing or content is wrong, identify the root cause and use recovery/remediation procedures supported by Nexus and the format.
- If release policy forbids redeploy, never disable immutability to force a retry at the same coordinates.
- Log the incident and potentially affected packages/consumers.

**Never edit the Nexus blob store or database directly** to create assets, fix checksums, or delete a file after a failed upload. Such actions can corrupt metadata–binary relationships.

### 10.2. Idempotent Publishing as a Design Goal

An import or release workflow should safely handle a "pipeline rerun":

~~~text
Read target version/tag state
        |
        +-- Absent --> publish via supported protocol
        |
        +-- Present, bytes + metadata match --> verify and finish cleanly
        |
        +-- Present, bytes/metadata differ --> halt, require investigation
        |
        +-- Unknown / backend error --> do not overwrite; preserve evidence and recover
~~~

For npm, Maven, and Docker, version/tag identification differs; write corresponding check steps. Docker tags can move, whereas digests should not vary for the same content; defining when a tag may move and when it must be blocked is part of release policy.

## 11. Linking Artifacts to Commits, Tests, and Provenance

Nexus Repository provides package storage and distribution; it does not automatically guarantee all evidence of the build process was generated, signed, and approved.

A release needs a record:

| Attribute | Contents |
| --- | --- |
| Source | Commit, Git tag, source repository |
| Build | CI run, pipeline, Maven/npm/Node/Docker/JDK toolchain |
| Tests | Unit, integration, security scans, relevant smoke tests |
| Artifact identity | GAV, npm name/version, Docker repository + digest |
| Byte integrity | SHA-256/registry digest, how and where verified |
| Dependencies | POM/dependency tree, npm lockfile/package metadata, base image digest |
| Approval | Approvers/workflow and environment scope |
| Operational | Retention, rollback window, backup/restore test |

### 11.1. SBOM, Signatures, and Attestations

When required by the organization, SBOMs, provenance, or signatures can prove origin and package composition. However:

- An SBOM does not replace artifact bytes or POM/package metadata.
- A signature/digest does not prove a dependency is vulnerability-free.
- A matching checksum only proves byte identity against a reference value; identifying the publisher requires a trust channel/signature/policy.
- How signatures/SBOMs/attestations are stored for Maven, npm, or OCI depends on tooling and format support in your current Nexus/registry.

Do not assume every Nexus Repository edition includes full built-in SCA, licensing policy enforcement, image signing, and provenance. Those capabilities may require separate products/tools and workflows.

### 11.2. Do Not Confuse Provenance Metadata with Dependency Metadata

`pom.xml` or `package.json` helps clients resolve dependencies. CI runs/commits/signatures help audit **the build and approval process**. Both should be linked for critical releases, yet they are neither the same data type nor interchangeable.

## 12. Access Control and Version Protection

### 12.1. Separating Read and Publish Roles

| Principal | Access target | Minimum privileges to verify |
| --- | --- | --- |
| Maven publisher | Appropriate Maven release/snapshot hosted | Deploy to exact repo; no admin |
| npm publisher | npm hosted | Publish versions per policy; cannot edit roles |
| Docker publisher | Docker hosted registry | Push approved images; cannot delete system-wide |
| CI consumer | Read group/endpoint | Download and view allowed metadata only |
| Deployment agent | Release registry/repository | Pull approved builds by version/digest |
| Nexus admin | System configuration | Admin rights under controlled change process |

Test **negative permissions**: read accounts must be denied publish access, and publisher accounts must not modify roles/repositories. Never use admin secrets as a "quick fix" when a job hits `401` or `403`.

### 12.2. Core Policies

- Maven releases need overwrite-restriction policies; SNAPSHOTs have a different lifecycle.
- Published npm packages/versions must not have bytes swapped arbitrarily; dist-tags may update per workflow.
- Docker deployments needing reproducibility should pin digests, separating mutable tags like `stable` and `latest`.
- Retention must last long enough for production rollback, audits, and rebuilds.
- Cleanup must account for referenced manifests/layers and older packages still deployed; never run direct blob-deletion commands.

## 13. Post-Publish Testing: Three Levels of Evidence

### Level 1 — Tool Reports Publish Success

Check exit codes, HTTP statuses, and CI logs. Necessary, but insufficient.

### Level 2 — Readable Back from Nexus

Test with a **read-only account**, a **different runner**, and an **empty local cache**. Examples:

| Format | Check |
| --- | --- |
| Maven | Download POM/JAR via group; checksum matches |
| npm | `npm view`, `npm pack`/install via group; exact version and tarball |
| Docker | Pull via real registry endpoint; full manifest/layers, digest matches |

### Level 3 — Usable in an Application

- Maven: consuming project runs `dependency:tree`, compiles, tests, and runs key runtime scenarios.
- npm: consuming project installs from registry, imports/typechecks/builds, and exercises functionality using the package.
- Docker: run image/pod on target platform; verify entrypoint, health checks, and runtime dependencies.

Acceptance diagram:

~~~mermaid
flowchart LR
    A["Publish OK"] --> B["GET/PULL from fresh client"]
    B --> C["Integrity + dependency metadata OK"]
    C --> D["Consumer compile / install / run OK"]
    D --> E["Record release evidence + allow promotion"]
~~~

For critical releases, only mark a package **eligible for deployment** after Level 3 passes.

## 14. Standardizing the Workflow in CI/CD

A practical pipeline flow:

~~~text
1. Source commit + pinned build environment
2. Restore/resolve dependencies from approved sources
3. Build, unit/integration/security tests
4. Package binary and format-specific metadata
5. Verify version, POM/package.json/manifest, hash, license
6. Release approval and protect publish secrets
7. Publish to appropriate hosted repository
8. Independent client re-downloads from read endpoint
9. Compare hash/digest and run consumer smoke test
10. Store provenance record + retention/rollback info
11. Promote/deploy the exact verified artifact
~~~

### 14.1. Checkpoints by Format

| Gate | Maven | npm | Docker/OCI |
| --- | --- | --- | --- |
| Pre-build | GAV, dependency/plugin versions | package version, lockfile, Node/npm | Dockerfile, base image digest, platform |
| Post-build | JAR/POM, classifiers, tests | `npm pack --dry-run`, dependency metadata, tests | Manifest/layer/image config, smoke test |
| Publish | `mvn deploy` to hosted | `npm publish` to hosted | `docker push` to hosted registry |
| Verify | Maven group + transitive deps | npm read/group + tarball/integrity | Pull endpoint + manifest/index digest |
| Immutability | No release redeploy at same GAV | No byte swaps at same name/version | Pin digest; explicit tag policy |
| Rollback | Retained GAV | Version + lockfile | Tested image digest |

### 14.2. Beware Rebuilding at the Publish Stage

For instance, Pipeline A builds and tests a JAR, while Pipeline B rebuilds the JAR to deploy it. The two byte streams can differ due to timestamps, toolchains, dependencies, or configs. If the process requires **"release the exact artifact you tested,"** ensure you reuse the exact tested package or use reproducible builds with matching hash verification.

Similarly, rebuilding a Docker image per environment can change base images or dependencies, producing a different digest. Record the tested digest and deploy by digest instead of uncontrolled rebuilds.

## 15. Retention, Cleanup, Backup, and Rollback Readiness

A complete release is not enough if the system deletes needed assets a few days later.

### 15.1. Integrity After Cleanup

- Maven releases keep POM/JAR and required modules/classifiers throughout the rollback window.
- npm packages/versions retain tarballs and valid registry metadata so consumers can reinstall.
- Docker manifests/indexes and all referenced configs/layers must remain downloadable; a tag alone does not prove blobs exist.
- Proxy caches may not hold all upstream content; if upstream goes down, uncached dependencies may fail to download.

When cleanup deletes a component or tag, do not calculate reclaimed space by naively summing nominal sizes while ignoring shared layers, deferred deletion, or backend versioning. Use Nexus-supported policies/tasks; never manipulate the blob store directly.

### 15.2. Backups Must Protect Both Blobs and Metadata

Nexus recovery can require multiple components: **blobs, metadata/datastore, repository configurations, and credentials/secrets under dedicated protection**. Backing up only one side can leave unresolvable references or unmapped byte blobs.

A restore drill should:

1. Select a Maven release, npm package, and Docker image with recorded coordinates/version/digest.
2. Back up via supported procedures, ensuring metadata and blob consistency.
3. Restore into an isolated environment with a compatible version/backend.
4. Verify repositories, roles, and endpoints.
5. Re-download all three artifacts using real clients, compare hashes/digests, and run consumer smoke tests.
6. Measure RPO/RTO and update the runbook.

An object storage bucket with replication/versioning **does not replace** a consistent Nexus backup plan.

## 16. Troubleshooting: Bytes Exist, Yet Clients Cannot Use Them

| Symptom | Cause category | Diagnostic direction |
| --- | --- | --- |
| Maven downloads JAR but missing classes | POM omits dependency, wrong scope, or missing runtime prereq | Check POM, `dependency:tree`, consumer runtime |
| Maven reports missing parent POM | Parent/BOM unavailable via group/proxy | Check `parent`, `dependencyManagement`, repository sources |
| Maven SNAPSHOT not found | Group lacks snapshot member or Maven client hasn't enabled snapshots | Check version policy, profile repositories, metadata |
| npm publish succeeds but package import fails | Tarball missing `dist/`, wrong `main`/`exports`, dependency metadata | `npm pack --dry-run`, `npm view`, smoke test |
| npm fetches unexpected version | `latest`/dist-tag, version range, lockfile, metadata cache | Check `npm view`, `package-lock`, and registry scope |
| Docker pull `manifest unknown` | Tag/manifest not published, wrong endpoint/repository | Compare push logs, registry tags, and client request |
| Docker pull missing layer | Layer/blob unreadable, backend error, or incomplete content | Check Nexus logs, manifest, digest, and storage |
| Docker amd64 works, arm64 fails | Missing platform manifest or wrong-arch build/test | Check image index, per-platform manifests |
| Upload `401/403` | Wrong/expired token, wrong role or endpoint | Check identity, secret scope, repository privileges |
| Upload `400/409` | Format/policy violation, version exists, redeploy blocked | Check detailed error, GAV/name/version, and policy |
| UI shows package, download fails | Asset/metadata points to broken blob, index out of sync, permissions | Test real GET/PULL, logs, backend, backup |
| Published, yet staging fetches different bytes | Tag/version changed, group member conflict, cache | Compare digest/hash, source, lock release |
| Retry fails with "already exists" | Prior publish completed or partial, immutable policy | Verify assets/hashes; never overwrite arbitrarily |

### 16.1. Investigation Runbook

1. Collect **exact identifiers**: GAV/packaging/classifier, npm name/version, or Docker image tag/digest.
2. Check whether the publisher used the right hosted URL/registry and credentials.
3. Inspect format-appropriate metadata: POM, npm registry metadata, or Docker manifest/index.
4. Check whether referenced bytes download cleanly using a read-only client.
5. Compare SHA-256/manifest digest against the approved build record.
6. Run a fresh consumer with a clean cache to rule out local artifacts masking issues.
7. Separate errors in the Nexus backend, reverse proxy/TLS, permissions, group members, or upstream sources.
8. If missing/corrupt blobs are suspected, preserve logs/evidence and use restore/repair methods **supported by your Nexus version**; never edit DB/blobs directly.

## 17. Scenario Exercises

### Exercise 1 — Maven JAR Present, POM Missing Dependency

CI publishes `payment-client:2.4.0.jar` and a POM with no `<dependencies>`. Developer machines build fine, but a fresh runner throws `NoClassDefFoundError`.

**Question:** Can the release be considered complete? What should be checked?

**Suggested answer:** No. Inspect the POM downloaded from hosted/group, transitive dependencies, parent/BOM, scopes, and runtime use cases. Build with a clean local Maven repo and compare the POM against tested source. If the released version is broken, use a new revision/controlled remediation rather than overwriting the release.

### Exercise 2 — npm Tarball Missing Build Files

Package `@example/ui-kit@1.8.0` publishes successfully, yet installing it in a consumer reports `dist/index.js` is missing.

**Question:** Where did the workflow fail?

**Suggested answer:** Tarball packaging/inspection and consumer smoke tests were missing. Check `files`/`.npmignore`, `main`/`exports`, build scripts, and `npm pack --dry-run`. Do not silently fix the same published version; create a new version after testing.

### Exercise 3 — Docker Tag Changes After Staging Passes

Staging tested `payment-api:stable` at digest A. The next day tag `stable` points to digest B, and production pulls using that same tag.

**Question:** Is production guaranteed to run the tested image?

**Suggested answer:** No. Tags can be repointed. Record digest A of the tested manifest/index, deploy via `image@sha256:...`, ensure the registry retains the content, and record provenance/approvals.

### Exercise 4 — Upload Timeout

CI invokes `mvn deploy`; the connection drops near completion. Rerunning returns an error because the release already exists.

**Question:** Should `Disable redeploy` be turned off?

**Suggested answer:** No. First verify the JAR, POM, checksums, and group downloadability. If complete, record the appropriate verified result; if incomplete, use a supported recovery/remediation process while preserving immutable release principles.

### Exercise 5 — Distinguishing Dependency Metadata from SBOM

A team has an SBOM for a Maven release, but the POM omits a dependency declaration. They assume Maven will still pull the package because the SBOM lists it.

**Question:** Where is this reasoning flawed?

**Suggested answer:** An SBOM describes components/provenance; it does not replace the POM for Maven dependency resolution. Fix the Maven-format metadata and test with a client; the SBOM is supplementary evidence.

### Exercise 6 — Backup Contains Only Blobs

A team backs up the entire blob store without metadata/datastore. After an outage, a fresh Nexus UI starts up, yet Maven/npm/Docker clients cannot find the releases.

**Question:** Can this backup be considered complete?

**Suggested answer:** No. You must consistently back up all components supporting package/version-to-byte mappings, configurations, and recovery. Rehearse restores and GET/PULL exact versions/digests from a clean client.

## 18. Release Acceptance Checklist

| Item | Maven | npm | Docker/OCI |
| --- | --- | --- | --- |
| Identity | GAV, packaging, classifier | Package name/version/scope | Repository/tag and digest |
| Binary | JAR/WAR and required assets | Tarball with built files | Manifest, config, layers |
| Metadata | POM, parent/BOM, dependencies | `package.json`, registry metadata, dist-tags | Manifest/index and descriptors |
| Integrity | SHA-256 of downloaded files | Tarball hash/`dist.integrity` | Manifest/index/layer digests |
| Permissions | Deploy hosted; read group | Publish hosted; install read group | Push hosted; pull read endpoint |
| Testing | Maven consumer from clean local repo | npm install/consumer from registry | Pull/run on target platform |
| Immutability | Never overwrite release GAV | Never swap bytes at same name/version | Pin digest; explicit tag policy |
| Provenance | Commit, CI run, tests | Commit, CI run, lock/metadata | Build metadata, base digest, CI run |
| Retention | Retain POM/JAR for rollback | Retain version/tarball | Retain manifest and referenced blobs |
| Recovery | Restore and re-resolve GAV | Restore and install package | Restore and pull by digest |

Before approving deployment, obtain evidence for at least one full **publish → readback → integrity check → consumer smoke test** chain for the format used, alongside backup/restore procedures and a designated release owner.

## 19. Summary

**Complete artifact publishing is not "a file exists in Nexus," but releasing both the exact bytes and dependency metadata so clients can consume them.** Maven needs JAR/POM plus appropriate dependencies/parent/BOM; npm needs a tarball and resolvable package metadata; Docker/OCI needs consistent manifests, configs, layers, and digests.

In Sonatype Nexus Repository, the common practical flow is **build/test → format-valid packaging → publish to hosted with least privilege → clean client readback via read endpoint → verify checksum/digest and run consumer test → store provenance and protect retention/backups**. Post-publish testing must check the full asset set and dependency relationships; checking HTTP 200 or the UI alone is never enough.

For auditable, rollback-capable releases, keep release versions immutable, record exact tested bytes, guard against dangerous overwrite retries, and rehearse restoring both metadata and blobs using supported procedures.
