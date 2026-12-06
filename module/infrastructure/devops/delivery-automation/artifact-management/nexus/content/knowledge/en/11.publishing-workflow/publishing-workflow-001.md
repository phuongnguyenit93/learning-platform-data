# Distinguishing Artifact Creation, Upload, and Publication for Consumers

> **Chapter:** Publishing Workflow  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Scope:** Sonatype Nexus Repository 3 in the build and release pipeline for Maven, npm, and Docker/OCI; applying hosted/proxy/group concepts, access control, verification, retention, backup, and troubleshooting.  
> **Note:** All hostnames, repository names, versions, and organization names below are examples. In actual implementation, you must verify the edition, Nexus version, permissions, client configuration, and API of your instance.

## 1. Three Actions Commonly Lumped Together as "Publish"

In software projects, a request like "build it and publish it to Nexus" often conflates **three operationally independent milestones**:

1. **Artifact creation (build/package):** compiling, testing, packaging, or building a container image into an identifiable output product.
2. **Uploading to Nexus (upload/deploy/push):** transmitting the artifact along with metadata to a **hosted repository** or a supported writable endpoint, so Nexus manages and serves it via HTTP/registry API.
3. **Publishing for consumers (release/expose/announce):** deciding which artifact is **allowed to be consumed**, at which **URL/group/registry**, with which **version or digest**, under what permissions, after which checks/approvals, and announced to whom.

**Key takeaway:** these three milestones differ in *purpose*, and are **not necessarily three separate buttons or three separate commands**. For example, `mvn deploy` triggers the build phases followed by deploy; `npm publish` can both package and upload; `docker build` and `docker push` are different commands. Depending on the configuration, an artifact just uploaded to a hosted repository may **immediately become readable** through a group. A separate "publish" step only has real enforcement control if designed via repositories/permissions/gates or staging tooling.

### 1.1. Quick Comparison Table

| Aspect | Artifact Creation | Upload to Nexus | Publication for Consumption |
|---|---|---|---|
| **Core question** | "What product was built?" | "Did Nexus receive and store that product?" | "Who can use which version, and when?" |
| **Where it happens** | Build agent, developer machine, Docker daemon/build service | Client communicating with Nexus hosted or writable group | Nexus repository/group, CI/CD release manager, approval and notification systems |
| **Output** | JAR/POM, npm tarball, OCI image, test metadata | Component/asset in Nexus, version/tag/manifest, URL | Approved release; read endpoint, version/digest, permissions, release notes |
| **Passing evidence** | Successful build/test, checksum, SBOM/provenance per policy | Successful upload, Nexus Browse/API shows exact component; direct readback succeeds | Authorized consumer downloads the exact binary; release status is recorded |
| **Means production ready?** | No | No | Only when quality gates and release process confirm |
| **Responsible team** | Developer, build engineer | CI publisher, repository admin | Release manager, security/QA, CD owner |
| **On failure** | Fix source/build/test and create a new artifact | Check credentials, version, policy, network/storage | Keep candidate isolated, do not publish, roll back or release a new fix |

Do not use "BUILD SUCCESS" or "HTTP 201 Created" as final proof that consumers received the exact right version.

## 2. Artifact Path Through Nexus Repository

```mermaid
flowchart LR
  SRC["Source + lockfile\ncommit SHA"] --> B["Build & test\nJAR / .tgz / OCI image"]
  B --> Q["Quality checks\nchecksum · SBOM · scan"]
  Q --> UP["Upload to hosted\nNexus receives binaries"]
  UP --> V["Verify stored\nGAV · version · digest · API"]
  V --> GATE{"Ready for release?"}
  GATE -->|No| HOLD["Keep candidate restricted\nor reject"]
  GATE -->|Yes| REL["Promote / grant access / expose group\nor announce version"]
  REL --> C["Consumer: Maven / npm / Docker / CD"]
```

This diagram is a **recommended workflow**, not a built-in "publish approval" feature present in every Nexus instance.

- **Hosted:** where the organization uploads internal artifacts; has a blob store, metadata, permissions, and deployment/cleanup policies.
- **Proxy:** caches artifacts from remote public/private registries; **not** a publish target for internal products.
- **Group:** logical URL for clients to read from multiple hosted/proxy members in order; **a group does not create a full copy** of the binaries in its members.

Example:

```text
CI publisher --> maven-releases-incoming (hosted, private)
                         |
                         | QA + approval + promotion (if supported)
                         v
                 maven-releases-prod (hosted)
                         |
                         v
                 maven-prod (group, read)
                         |
                         v
                Maven/Gradle consumer
```

If `maven-releases-incoming` is already a member of `maven-prod` and consumers have read access, **the candidate may already be exposed via the group before approval**. For a real gate, you must control **group membership and read permissions** by design; simply naming a repository "incoming" does not block access by itself.

## 3. Stage 1 — Creating a Correct and Verifiable Artifact

Artifact creation is a **build toolchain** activity, not an operation of "storing in Nexus." Inputs must be controlled: source revision, dependency locking/pinning, JDK/Node/Docker toolchain, environment, build flags, and required secrets.

### 3.1. Maven/Gradle: Creating JAR and POM

With Maven:

```bash
# Build and run checks bound to the Maven lifecycle.
mvn -B -ntp clean verify
# Artifacts usually reside in target/, depending on packaging/plugins.
```

Main Maven phases:

| Phase | Meaning |
|---|---|
| `compile` | Compile source code |
| `test` | Run unit tests as configured |
| `package` | Package the JAR/WAR or corresponding artifact |
| `verify` | Run quality and integration checks bound to the lifecycle |
| `install` | Install the artifact into the **local Maven repository** (`~/.m2/repository`), not Nexus |
| `deploy` | Send the artifact to the configured **remote repository**, e.g., Nexus hosted |

**Note:** `mvn deploy` runs preceding phases in the same default lifecycle unless executed otherwise; it does not mean only a single upload action occurs. A successful `mvn install` only confirms the artifact entered **the runner's `.m2`**, not that it has been shared via Nexus. For multi-module projects, a release requires the POM and full metadata/classifiers, not just the JAR alone.

Example evidence record:

```text
GAV: com.acme.platform:billing-api:1.4.2
Source commit: <git-sha>
JDK / Maven version: <toolchain>
Build job/run: <ci-run>
POM + JAR SHA-256: <checksum>
Tests/quality policy: <pass/fail and report link>
```

**Immutability must be designed from here:** the same release version must represent **the exact same content**. If changing source, configuration, or dependencies alters the bytes, release a different version rather than silently overwriting the old release.

### 3.2. npm: `pack` Differs from `publish`

Build a Node.js application or library and inspect package contents:

```bash
npm ci
npm run build
npm pack --dry-run
npm pack
```

- `npm run build` is a project script; it does not automatically create a publishable package unless configured.
- `npm pack --dry-run` shows which files are **expected** in the package (based on `files`, `.npmignore`, and npm defaults).
- `npm pack` creates a `.tgz` tarball locally; it **has not uploaded to Nexus**.
- `npm publish` may automatically run lifecycle scripts and package before uploading, depending on the package/CLI; do not treat "publish" as a pure file transfer.

Ensure you do not accidentally package `.env`, secrets, signing keys, or build files containing credentials. Check the package scope `@acme/*`, SemVer version, and `publishConfig.registry` to avoid accidentally publishing to public npm.

### 3.3. Docker/OCI: `build`, `tag`, and `push` Are Three Different Operations

```bash
# Build image in the build environment (not yet in Nexus).
docker build --tag billing-api:1.4.2 .

# Tag image with the target registry (still no data sent).
docker tag billing-api:1.4.2 \
  nexus.example.internal/docker-hosted/team/billing-api:1.4.2
```

`docker build` creates the image/layers/manifest in the local daemon or build service; `docker tag` assigns another reference to an existing image. Only **`docker push`** transmits data to the registry. With BuildKit/buildx, some builder modes can build **and push** in a single invocation like `docker buildx build --push`; that is step-combining automation, not eliminating the distinction between "create" and "upload."

Store the version, image digest, SBOM, and scan results. An image tag can be repointed if policy allows; **digest** (`sha256:...`) is the content identifier suited for high-precision deployments.

## 4. Stage 2 — Upload: What Does Nexus Receive?

An artifact is considered uploaded when the client sends to the right endpoint, the server accepts it, and the metadata/binaries required by the format are completed. Uploading is not simply `cp`-ing files into Nexus's filesystem.

### 4.1. Write Endpoints Are Typically Hosted

| Format | Client write operation | Example target | Notes |
|---|---|---|---|
| Maven | `mvn deploy`, Maven Deploy Plugin, or Gradle `publish` | `https://nexus.example.internal/repository/maven-releases/` | Choose **Release** or **Snapshot** hosted according to version |
| npm | `npm publish` or `npm publish <tgz>` | `https://nexus.example.internal/repository/npm-hosted/` | Correct registry, scope/version/credentials |
| Docker | `docker push` or buildx push | `nexus.example.internal/docker-hosted/team/billing-api:1.4.2` | **Image reference** syntax depends on Docker routing |
| NuGet | `dotnet nuget push` | NuGet hosted v3 endpoint | API/authorization differs from Maven |
| PyPI | `twine upload` | PyPI hosted | Upload endpoint differs from `pip`'s Simple API |

Repository names are examples; do not assume they exist on every Nexus instance. **Do not push to a proxy.** On licensed editions, an **npm/Docker group** can be configured with a **Writable Repository** to accept writes and route them into a hosted member. **Maven groups do not have an equivalent writable mechanism.** Always verify the version/edition, endpoint, and permissions before letting CI use them.

### 4.2. Maven Deploy: Repo in POM and Credentials in Settings

Example `pom.xml` for release and snapshot:

```xml
<project>
  <!-- Other POM fields -->
  <distributionManagement>
    <repository>
      <id>nexus-release-publisher</id>
      <url>https://nexus.example.internal/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshot-publisher</id>
      <url>https://nexus.example.internal/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
```

In `settings.xml` provided by CI via secrets:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-release-publisher</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_TOKEN}</password>
    </server>
    <server>
      <id>nexus-snapshot-publisher</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_TOKEN}</password>
    </server>
  </servers>
</settings>
```

`server.id` **must match** `distributionManagement.repository.id` or `snapshotRepository.id`; Maven `mirrorOf` is for **reading** dependencies, not for turning a group into a publish target.

```bash
# Run on a build runner with valid POM/settings and publish permissions.
mvn -B -ntp -s ci-settings.xml deploy
```

When Maven deploy succeeds, Nexus hosted receives the POM, main artifact, and project-published classifiers/metadata. **Successful storage in Nexus** must be verified via Browse or GET on the artifact; plugin log lines do not replace end-to-end verification.

### 4.3. npm Publish to Hosted

Can be declared statically in `package.json`:

```json
{
  "name": "@acme/billing-client",
  "version": "1.4.2",
  "publishConfig": {
    "registry": "https://nexus.example.internal/repository/npm-hosted/"
  }
}
```

Or overridden directly:

```bash
# Has WRITE impact; run only with authorized permissions and version.
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
```

**Important:** if `.npmrc` points to `npm-group` for installing, that does not mean `npm publish` will automatically route into a hosted repository. On CE, use the hosted URL. On Pro/Pro+/Enterprise, the **Writable Repository** option on the npm group must be enabled to use a single shared endpoint. After upload, the package may be accessible **immediately** via the group if the hosted repo is already a member and permissions allow.

### 4.4. Docker Push to Registry

On Nexus versions supporting **Docker path-based routing** (from 3.83.0) with this mode configured:

```bash
# Registry host used for login; no /repository/ here.
docker login nexus.example.internal

# Image built and tagged in step 3.
docker push nexus.example.internal/docker-hosted/team/billing-api:1.4.2
```

`nexus.example.internal/docker-hosted/team/billing-api:1.4.2` is an **image reference**, not an HTTP URL like `https://nexus.example.internal/repository/docker-hosted/...`. Older self-hosted deployments may use port connectors, e.g., `nexus.example.internal:5002/team/billing-api:1.4.2`; verify the port and TLS setup on Nexus.

With Docker, a push may send multiple layers and manifests; upon completion, verify both the image reference **and digest**. A successful push to hosted does not guarantee the group used by CD includes that hosted repo in its member list.

### 4.5. Verifying Nexus Stored It Correctly

Before asking the release manager for approval, record explicitly:

- **Format/repo:** exact hosted repo (not a proxy or wrong group).
- **Coordinates:** Maven GAV, npm scope/name/version, or Docker repo/image/tag/digest.
- **Binaries and metadata:** Browse/API or GET succeeds; Maven POM/JAR, npm package version, Docker manifest/layers.
- **Checksum/integrity:** compare SHA-256/digest when measurable and standardized; do not compare file size alone to conclude content accuracy.
- **CI identity:** uploaded using a service account with the right role; secrets do not appear in logs.
- **Policy:** immutable release, no accidental redeploy of the same version; blob store is writable and has free capacity.
- **Verification status:** tests/scans/signatures/SBOM and release candidate ID recorded externally or via supported metadata/tag mechanisms.

**Do not modify the blob store directly using filesystem commands** to "upload" or replace binaries; Nexus requires matching metadata/database state and supported API/protocol operations.

## 5. Stage 3 — What Does "Publication" Mean in Nexus?

**Publication** is a consumption decision: a consumer identifies an approved version and downloads the exact content from a valid **read endpoint**. It may include **changing release status**, **moving artifacts between hosted repositories**, **opening read permissions**, **adding a repository to a group**, **moving a dist-tag**, **publishing release notes**, or updating manifests/deployments.

However, not all of those actions are needed or should be performed in every system.

### 5.1. Uploading May Already Make the Artifact Readable

If `maven-public` already contains `maven-releases`, and build/CD has read access to `maven-public`, a Maven release just deployed to `maven-releases` **can be resolved immediately**. Similarly, a newly published npm package in `npm-hosted` will be installable from `npm-group` when hosted is a member, and a Docker image pushed to `docker-hosted` can be pulled via `docker-group` if configured accordingly.

Therefore, the three concepts **do not automatically create three isolation layers**. If unapproved candidates must not be consumed by users, design repositories/roles/groups around **visibility stages** from the start.

### 5.2. "Publication" Can Simply Be Recording the Release

A team without separate staging requirements might use:

```text
Build/test passes
    -> mvn deploy release to maven-releases (hosted)
    -> verify checksum + GET via maven-public
    -> release approval / generate changelog, version tag, announcement
    -> CD updates consumed version
```

**Risk:** upon upload in step two, the artifact is already potentially visible via the group. Subsequent approval is a **process rule** requiring consumers not to use unapproved versions prematurely, **not a technical barrier in Nexus**. If strict protection is needed, do not include the incoming repository in the production group.

### 5.3. Controlled Publication Using Separate Hosted and Group Repositories

An architecture with real quality gates can use:

| Stage | Storage location | Read endpoint | Who can read? |
|---|---|---|---|
| **Incoming / candidate** | `maven-incoming` hosted | Dedicated `maven-qa` group or direct hosted | CI/QA/testing teams |
| **Accepted / UAT** | `maven-uat` hosted | `maven-uat-public` group | Testers/staging deployments |
| **Production release** | `maven-prod-releases` hosted | `maven-prod` group | Production consumers/CD |

Group member ordering, permissions, and content selectors must ensure **QA sees only candidates while production sees only accepted artifacts**. Group read permissions apply to members when accessed **through the group**; direct hosted URLs must be protected separately. Do not expose the entire incoming repository by adding it to the production group, as that exposes unapproved candidates as well.

### 5.4. Built-In Staging/Promotion Requires a Licensed Edition

Nexus Repository **Pro/Pro+/Enterprise** provides **Staging** capabilities supporting uploading candidates to hosted, testing, **moving/promoting** via component tags through the REST API, and then moving them to production hosted. Formats Sonatype documents as supporting staging include Maven, npm, Docker, Helm, NuGet, PyPI, Raw, and several others.

Important conditions and limitations:

- Requires an **entitlement/license**; do not write pipelines calling staging APIs assuming CE supports them.
- Staging uses **hosted repositories** and can attach **component tags** to group assets from a build; CI/release managers typically orchestrate approvals/gates.
- **Move only between repositories with the same version policy**: cannot move directly from a Snapshot hosted repo to a Release hosted repo. Thus, Maven-style release candidates must be packaged with a version suited to the intended workflow.
- Sonatype does not support staging moves when a hosted repo is a **writable member of a Docker group** under published conditions.
- Move/promotion should not be treated as a rebuild: preserve identity and verify bytes/digest plus metadata after every move.

Refer to [Staging](https://help.sonatype.com/en/staging.html) and [Staging Concepts](https://help.sonatype.com/en/staging-concepts.html). Sonatype documentation illustrates an **incoming → UAT → production** flow. On CE, **design your own workflow** using hosted/role/group and CI approvals; do not misrepresent built-in moves as an out-of-the-box feature.

### 5.5. Publication Points Differ by Protocol

| Format | Uploaded unit | Common additional publication actions | Pitfalls |
|---|---|---|---|
| **Maven** | Release GAV in hosted | Move to production repo (if using staging), expose via production group, announce GAV | Do not redeploy the same GAV; `mvn install` is local only |
| **npm** | Published package/version in hosted | Announce version, update dist-tag like `latest` after approval, or open consumer group | **dist-tag is not an ACL**: a version can be installed directly if the repo is accessible |
| **Docker** | Manifest/layers + image tag in hosted | Promote image, verify digest, place image in production registry/group, update deployment digest | **Tags do not guarantee immutability**; store the digest so CD uses exact bytes |
| **NuGet** | Package ID/version on hosted | Expose via NuGet v3 group/source and release notes | NuGet clients require the appropriate v3 endpoint |
| **PyPI** | Wheel/sdist on hosted | Expose via PyPI group Simple API; announce version/requirements | `pip` reads `/simple`; `twine` uploads to a different hosted endpoint |

Example moving an npm dist-tag **after approval**, only on authorized environments and packages:

```bash
npm dist-tag add @acme/billing-client@1.4.2 latest \
  --registry=https://nexus.example.internal/repository/npm-hosted/
```

Changing a dist-tag is a **metadata change for the default version**; it does not hide old versions or block `npm install @acme/billing-client@1.4.2` if the consumer already has read access. Workflows requiring "strictly unreadable until approved" need isolation via roles/repositories.

## 6. Consistency: One Artifact, Multiple Environments

A common architectural mistake is **rebuilding at every stage** from the same commit:

```text
dev: docker build --> :1.4.2 (digest A)
qa:  docker build --> :1.4.2 (digest B)
prod: docker build --> :1.4.2 (digest C)
```

Even with the same version name, build timestamps, unpinned dependencies, mutable base images, and compiler environments can produce three different binaries. QA tests may not have verified the exact bytes running in production.

**Preferred principle:** *build once, verify once, promote the same content*. If the system must rebuild to release, it must enforce reproducible builds and compare checksums/digests before acceptance.

### 6.1. Identity Evidence to Store

| Format | Logical identifier | Content identifier to keep |
|---|---|---|
| Maven | `groupId:artifactId:version[:classifier]` | SHA-256 of POM/JAR/main asset and signature if present |
| npm | `@scope/name@version` | Tarball SHA-256/integrity in metadata/lockfile, provenance if present |
| Docker | `registry/repository/image:tag` | Manifest/index digest `sha256:...`, accounting for platform-specific manifests |
| NuGet | Package ID + version | Package checksum and signature if applicable |
| PyPI | Distribution name + version + wheel tag | Hash of each wheel/sdist |

Do not compare a Docker image digest with the SHA-256 of a manually downloaded tar file as equivalent quantities by default; each system defines its own objects/digests. For OCI multi-platform images, the **manifest list/index digest** may differ from each architecture's manifest digest. CD should use the exact digest meaningful for the registry source and platform.

### 6.2. Quality Gates to Have Before Publication

- Unit/integration tests, API compatibility, and migration checks.
- SCA/container vulnerability scanning per policy and license compliance; do not assume Nexus Repository performs all security scans by default.
- SBOM, signatures, provenance/attestation meeting organizational standards.
- Complete release metadata: source SHA, build ID, version, owner, changelog, checksum/digest.
- Checksum verification and direct **readback** from Nexus using an authorized identity.
- Retention/backup and rollback readiness check; do not delete candidates too early.
- Approval from QA, product owner, or release manager depending on impact.

If a quality gate fails, **stop publication**. Do not alter hosted policy to allow duplicate version uploads; fix the root cause or create a new release candidate.

## 7. Access Control Across the Three Stages

| Identity | Build | Upload candidate | Read candidate | Publish to production |
|---|---|---|---|---|
| Developer | Can create local artifacts | Not necessarily allowed to publish prod | Per dev/QA repo | No |
| CI builder | Build/test | `add` only to incoming/test hosted | Per test needs | Not automatic |
| QA / tester | No need to rebuild | No write needed | Read QA group | Gate confirmation only |
| Release manager / promotion job | No need to rebuild | Controlled move/promote permission (supported editions) or workflow action | Inspection access | Permission to release approved artifacts |
| CD consumer | No need to build | No write needed | Read production group | Pull/install approved version/digest |
| Nexus admin | Administer per duties | Configuration rights | Per duties | Should not use admin account for routine pipelines |

In Nexus, repository privileges typically include `browse`, `read`, `add`, `edit`, `delete`, and administrative privileges. Actual privilege names must be checked by format, repository, and content selector. **Do not use the `admin` account for CI builds**; separate credentials by role and environment, and automatically revoke/rotate them per policy.

**Be careful with anonymous access:** a candidate hosted repo can become accidentally accessible if the anonymous role is granted broad read/browse privileges. For an embargo/release gate, test both direct hosted URLs and group URLs using both **authorized** and **unauthorized** accounts.

## 8. End-to-End Example: Maven Release from CI to Consumer

A team builds the Java library `com.acme.platform:billing-api:1.4.2`.

### 8.1. Creating the Artifact

Build/test in CI:

```bash
mvn -B -ntp -s ci-settings.xml clean verify
```

Save unit/integration test reports, POM, JAR, SHA-256, and source commit. If quality checks fail, do not proceed to upload.

### 8.2. Uploading to Maven Hosted

When the pipeline uses the appropriate `distributionManagement`, run `mvn deploy`. Remember: running `mvn deploy` after `verify` may **re-execute phases preceding deploy**, depending on build configuration. To practice "build once," design it within the same build job/lifecycle chain or use a mechanism that deploys the exact verified artifact; do not manually grab just a JAR file and deploy it detached from its POM/SBOM.

```xml
<distributionManagement>
  <repository>
    <id>nexus-release-candidate</id>
    <url>https://nexus.example.internal/repository/maven-incoming/</url>
  </repository>
</distributionManagement>
```

In `ci-settings.xml`, `servers/server/id = nexus-release-candidate` must match `repository/id`. Secrets come from the CI secret store. In this example, `maven-incoming` is a **hosted repository with Version Policy Release**, not snapshot; this allows staging to move it to another release hosted repo **with the same version policy** if entitlements support it.

After upload, verify a POM exists using QA's read-only account:

```bash
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_QA_NETRC" \
  --output /dev/null \
  --write-out 'HTTP=%{http_code} bytes=%{size_download}\n' \
  "$NEXUS_URL/repository/maven-incoming/com/acme/platform/billing-api/1.4.2/billing-api-1.4.2.pom"
```

This succeeds only when the repo holds the right artifact and the account has permission. If GET returns 200 but the checksum differs from the built artifact, investigate immediately and do not publish.

### 8.3. Publication After Approval

On a **licensed edition with Staging**, a promotion pipeline can move tagged components from `maven-incoming` to `maven-prod-releases` after QA approval; actual configuration and REST requests must follow the Swagger/documentation for the running version.

For workflows without built-in staging, do not assume a default Maven/Nexus CE `promote` command exists. You can keep the release in an **approved hosted repo** and expose coordinates + consumer permissions/groups only after approval, or build a controlled custom workflow. If the candidate is already in the production group before approval, do not call changing a ticket status "safe isolation."

Example official read group:

```text
https://nexus.example.internal/repository/maven-prod/
```

After approval, the consumer retries Maven resolution using the CD account and a **fresh local Maven repository** or verifies HTTP GET on the exact POM/JAR. Record the approved release version and SHA-256 in the release record.

## 9. Short Examples for npm and Docker

### 9.1. npm: Package → Upload → Choose Official Version

```bash
# 1) Build and inspect package
npm ci
npm run build
npm pack --dry-run

# 2) Upload to hosted per policy (authorized environments ONLY)
npm publish --tag next \
  --registry=https://nexus.example.internal/repository/npm-hosted/
```

`--tag next` updates the `next` dist-tag without changing `latest` right away. After QA/approval, the release manager can move `latest` to the approved version, but note that **an uploaded version can still be installed directly** if the repo is accessible. A dist-tag only guides default version consumption, not a security gate.

If unapproved packages must be isolated, use separate incoming/production repositories with distinct permissions and visibility; staging move support depends on license and format/policy per Sonatype documentation.

### 9.2. Docker: Image → Push → Publish Digest

```bash
# 1) Build local image
docker build --tag billing-api:1.4.2 .

# 2) Tag and push to hosted (path-based routing configured)
docker tag billing-api:1.4.2 \
  nexus.example.internal/docker-incoming/team/billing-api:1.4.2
docker login nexus.example.internal
docker push nexus.example.internal/docker-incoming/team/billing-api:1.4.2
```

The image reference above uses Nexus 3.83.0+ Docker **path-based routing** (must be properly enabled on self-hosted). Deployments using port connectors will have different references; do not use `/repository/docker-incoming/` as an image prefix.

After passing gates and placing the image in the appropriate prod source, CD pulls using the exact reference, preferring the verified digest:

```bash
# Replace <digest> with the value returned by the registry after release.
docker pull nexus.example.internal/docker-prod/team/billing-api@sha256:<digest>
```

This is a **placeholder** example; do not run directly without a real digest. Do not treat `docker tag` as publishing to Nexus: it only assigns a local label. If Docker staging uses a writable member of a Docker group, check Sonatype's staging move limitations before designing promotion.

## 10. Designing a CI/CD Pipeline with Clear Gates

A pipeline can be organized into these logical stages:

| Stage | Entry criteria | Outcome | On failure |
|---|---|---|---|
| **Checkout & resolve** | Selected source SHA, pinned dependencies | Deterministic build context | Stop, do not release |
| **Build** | Valid compiler/Node/Docker toolchain | JAR/tarball/image and metadata | Stop |
| **Verify** | Tests, scans, SBOM/signature per policy | Quality evidence and hash | Stop or open ticket |
| **Upload candidate** | Verify passed, publisher role | Nexus hosted holds candidate | Controlled retry if upload incomplete; do not overwrite immutable release |
| **Readback** | Artifact has URL/coordinates | Exact bytes read back from Nexus | Stop, isolate URL/permissions/checksum |
| **Approval** | QA/security/release manager sign-off | Release decision recorded | Keep candidate isolated |
| **Promote / expose** | Permissions and entitlement supporting chosen approach | Artifact present in target production hosted/group | Stop CD, do not broadly open permissions |
| **Consumer smoke test** | Reader role, CD test environment | Maven/npm/Docker pulls exact version/digest | Roll back visibility change or keep consumer on prior version |
| **Announce / deploy** | Final gate passed, release notes ready | Users/CD know official coordinates | Monitor and roll back deployment if needed |

**This flow is CI-vendor-agnostic.** Jenkins/GitLab/GitHub Actions have different commands and approval semantics; Nexus does not automatically turn a CI job into an approved release. Built-in staging features do not replace quality checks or business decisions.

### 10.1. Sequence and Visibility Diagram

```mermaid
sequenceDiagram
  participant Dev as Git/Developer
  participant CI as CI Builder
  participant QA as QA/Approver
  participant In as Nexus Incoming Hosted
  participant Pr as Nexus Production Hosted/Group
  participant CD as Consumer/CD
  Dev->>CI: Source commit + version
  CI->>CI: Build, test, scan, hash
  CI->>In: Upload artifact + metadata
  In-->>CI: Accepted, artifact location
  CI->>In: Readback and verify checksum
  CI->>QA: Candidate + evidence
  QA-->>CI: Approve / reject
  alt Approved
    CI->>Pr: Promote/make visible via authorized workflow
    CD->>Pr: Resolve version/digest
    Pr-->>CD: Verified artifact
  else Rejected
    CI->>In: Keep isolated or clean up by policy
  end
```

The "Promote/make visible" step may be a **move** using licensed Staging, or a controlled workflow in another system. **Do not write scripts to delete/copy blob files directly.** In workflows using the same hosted repo for all states, visibility already exists prior to approval, and the diagram must be understood as a **process** gate, not a physical ACL.

### 10.2. Information to Include in the Release Record

```text
Product / environment: _____________________________________
Source repo + immutable commit SHA: ________________________
CI job/run ID, toolchain version: ___________________________
Artifact format (Maven/npm/Docker/...): _____________________
Artifact name / GAV / package version / image reference: _____
Build test / scan / SBOM / signature links: _________________
SHA-256 / registry manifest digest: _________________________
Nexus incoming hosted URL/name: ____________________________
Upload timestamp (timezone) / publisher identity: ___________
Readback result + checksum / identity used: _________________
Approval decision / who / when: _____________________________
Promotion method / entitlement / REST job link: _____________
Production hosted + consumer group/registry URL: ____________
Consumer smoke test, resolved version/digest: _______________
Release notes / changelog / team announcement: ______________
Rollback target and last known good artifact: _______________
Backup/retention policy and owner: __________________________
```

## 11. Release, Rollback, and Retention After Publication

**Publication is not the end of the artifact lifecycle.** Nexus hosted retains data so consumers can continue downloading, CI/CD needs monitoring and backups; cleanup must avoid deleting releases still in use.

- **Immutable releases:** never use the same GAV/version/npm version to swap bytes; with Docker, do not rely solely on mutable tags for production.
- **Rollback:** prefer redeploying a **preserved old version/digest**, rather than creating an "old release" by rebuilding old source and reusing the same version.
- **Retention:** candidates can be cleaned up short-term if already copied/moved and no longer needed; production releases, SBOMs, signatures, and recovery data may need much longer retention.
- **Backup and restore:** back up database metadata, blob stores, configuration, and required data consistently; test restores—do not treat seeing JAR files on disk as sufficient.
- **Monitoring:** track component counts, blob capacity, upload/download rates, 401/403/404/409/5xx errors, certificates, backend latency, promotion results, and consumer smoke tests.
- **Governance:** changes to group membership, permissions, and cleanup policies can affect many consumers simultaneously, so they require review and auditing.

If a faulty version was published, appropriate remediation may be **revoking access** to the candidate, halting the release, or returning consumers to a previously approved version/digest. Do not edit blob stores directly and do not reuse immutable release versions.

## 12. Common Misconceptions and How to Spot Them

| Statement / Incident | Accurate Assessment | Remediation |
|---|---|---|
| "Maven `package` succeeded so others can use it." | `package` creates files on the local build agent | Upload and provide a consumption path |
| "Ran `mvn install` so the artifact is in Nexus." | `install` writes to `~/.m2/repository` | Use `deploy` to a remote hosted repo |
| "Artifact shows in Nexus Browse so it is approved." | Browse shows data is stored, not that gates passed | Check release decision/quality evidence |
| "Uploading to hosted means no one can read it yet." | Immediately readable if ACL/group permits | Design separate candidate repos if embargo is required |
| "Naming a repo incoming prevents early use." | Repo name is not an access control mechanism | Restrict direct URLs and group membership |
| "Maven group is a release upload target." | Maven groups serve resolution; hosted receives deploys | Point `distributionManagement` to hosted |
| "npm `pack` sent the tarball to everyone." | `pack` creates a local archive | Run `npm publish` to the right registry when authorized |
| "npm dist-tag `next` hides unapproved packages." | Authorized users can still install the specific version | Isolate repositories/roles if needed |
| "`docker tag` pushes the image to Nexus." | Tag only creates a local reference | Must run `docker push` |
| "Docker tag is an immutable digest." | Tags can be repointed; digests identify content | Record digests and use them in CD |
| "Having a Pro license gives an automatic approval workflow." | Staging provides operations; gates are designed by CI/process | Establish explicit approvals and audits |
| "CE can call the staging move API like Pro." | Built-in staging is a licensed feature | Use supported workflows; never manipulate blobs directly |
| "Staging converts Maven SNAPSHOT to Release." | Cannot move across hosted repos with different Version Policies | Create a valid release version and design separate flows |
| "Any Docker image can be promoted." | Docker group writable hosted repos have staging move limits | Verify topology and entitlements |
| "Fix duplicate deploy errors by enabling Allow redeploy." | Can break build reproducibility | Fix versioning/idempotency; keep immutability |
| "Consumer pulled it, so differing bytes are fine." | Status 200 does not prove integrity | Compare checksum/digest, version, and provenance |
| "Deleting candidates right after approval is always safe." | May still be needed for audit, rollback, and restore | Apply retention matching the approved lifecycle |

## 13. Practical Evaluation Scenarios

### Scenario A — Maven Artifact Not Appearing Downstream

CI builds `billing-api-1.4.2.jar`, `mvn verify` passes, and the artifact is in `target/`, but other teams cannot resolve it.

Analysis steps:

1. Check whether `mvn deploy` (not `install`) was executed.
2. Verify `distributionManagement` points to hosted, the account has `add`, and the Release version is valid.
3. In Nexus Browse/API, check if the artifact has the right GAV, POM/JAR, and checksum.
4. Is the hosted repo a member of the group clients use? Do clients have read permission via the group?
5. Are any approval/visibility gates incomplete?
6. Try resolving with a consumer account from a clean local Maven repo, recording dependency version and checksum.

Conclusion: if the artifact is only in `target/` or `.m2`, it was **not uploaded**. If it is in hosted but missing from the production group, it has **not been published to the consumption endpoint** or group/permissions are misconfigured.

### Scenario B — npm Version Installed Before Approval

CI publishes `@acme/ui@2.0.0-rc.1` to `npm-hosted`, which is in `npm-group` where the whole team has read access. The release manager hasn't approved yet, but a developer runs `npm install @acme/ui@2.0.0-rc.1` and it succeeds.

This is not a bug: the version is already **accessible**. `--tag next` only prevents changing the `latest` dist-tag in certain default flows; it does not block installing a specific version. If policy strictly forbids this, separate the incoming group or ACL so unapproved versions are inaccessible.

### Scenario C — Docker Push Succeeded, Kubernetes Deployed Wrong Bytes

CI pushes `team/api:1.4.2`; QA tests manifest digest `sha256:A`. Later, tag `1.4.2` is pushed again pointing to `sha256:B`. Kubernetes pulls by tag and runs a different image than QA tested.

Fix: enforce immutable tag policies for releases where appropriate, record the approved digest, point deployments to `registry/group/team/api@sha256:<digest>`, and verify the digest on the production registry after promotion. Do not treat "same tag name" as proof of identical content.

### Scenario D — Promotion Unavailable

A team uses Nexus Community Edition and expects an `incoming → UAT → prod` workflow to automatically move components via the staging API. That feature belongs to **licensed entitlements**. The team must check their license/edition, choose a supported process, or use a dedicated hosted repo with an **external gate**. Never write scripts to move blob files directly, as database and blob metadata will lose consistency.

## 14. Hands-On Lab

**Lab Exercise — One Release Across Three Milestones**

Assume two teams use Maven and Docker, and Nexus has two logical environments: candidate and production.

1. **Design:** diagram incoming/prod hosted repos and read groups for QA/CD; check read/write roles and staging capabilities by edition.
2. **Build:** from a fixed commit, build Java library `com.acme.training:demo-api:0.1.0` and Docker image `demo-api:0.1.0`; record test results, Maven asset SHA-256, and Docker digest.
3. **Upload:** use Maven Deploy Plugin to the **lab** Maven hosted repo and Docker push to the **lab** registry; do not touch production repos. Check Browse, manifest/POM, and upload identity.
4. **Quality gate:** write a checklist for QA, security scan, SBOM, license, and approver; test a rejected case and prove production consumers cannot see the candidate.
5. **Publish:** on a licensed edition with Staging, follow the version-supported staging flow; otherwise, simulate approval/visibility with repos and permissions in the lab, **without** mocking Pro APIs.
6. **Readback:** using a read-only CD account, resolve Maven from the production group and Docker pull the prod image; compare coordinates and checksum/digest against what QA approved.
7. **Rollback:** describe how to switch CD back to a previous existing release/digest, and how to avoid republishing bytes under the same version.
8. **Handover:** fill in the release record from Section 10.2, clearly recording the success of each milestone rather than just "publish OK."

### Self-Check Questions

1. How do `mvn package`, `mvn install`, and `mvn deploy` differ? Why might `deploy` include preceding phases?
2. An artifact is visible in Nexus Browse but not in the consumer group. Has it been uploaded? Has it been published?
3. When an incoming hosted repo is inside the production group, is naming it "incoming" enough to enforce an embargo?
4. How does npm `pack` differ from `publish`? Is `--tag next` a permission restriction mechanism?
5. Why does `docker tag` not replace `docker push`? When can a Docker build push directly?
6. Should Maven `distributionManagement` point to a hosted repo or a group? Why?
7. State how to verify consumers received the **exact binary**, not just an HTTP 200.
8. When is Nexus's built-in Staging feature usable? What is the SNAPSHOT/Release move limitation?
9. Why shouldn't a Docker group writable member be assumed to support arbitrary staging moves?
10. If a release was published but failed QA, how do you prevent CD from using that version under two models: shared hosted/group vs. separate hosted?
11. Why is "build once, promote same content" more valuable than rebuilding per environment?
12. Which fields would you record in a release record to support auditing, rollback, and recovery?
13. Why shouldn't Allow redeploy be enabled to accidentally overwrite an already-consumed release?
14. Given a pipeline with three messages—`BUILD SUCCESS`, `Upload OK`, `Release Approved`—what does each prove, and what does each fail to prove?

## 15. Official Sources

Use these URLs to verify concepts and operations by version, especially because staging, Docker routing, and writable groups depend on edition/entitlement.

1. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle) — differences between `package`, `verify`, `install`, and `deploy`.
2. [Apache Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html) — `distributionManagement`, Maven Deploy Plugin, and deploy-file.
3. [Sonatype — Creating Repositories](https://help.sonatype.com/en/creating-repositories.html) — hosted/proxy/group and repository creation.
4. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html) — group members/order and access through groups.
5. [Sonatype — Staging](https://help.sonatype.com/en/staging.html) — licensed staging, incoming/UAT/prod, component tagging, moves, and limitations.
6. [Sonatype — Staging Concepts](https://help.sonatype.com/en/staging-concepts.html) — transitioning artifact states and environment permissions.
7. [Sonatype — Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html) — npm hosted/writable group, registry, and publishing.
8. [Sonatype — Pushing Images](https://help.sonatype.com/en/pushing-images.html) — Docker tag/push to hosted.
9. [Sonatype — Pushing Images to a Group Repository](https://help.sonatype.com/en/pushing-images-to-a-group-repository.html) — licensed writable group conditions and staging move limitations.
10. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html) — Docker registry routing.
11. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — version/write policy, group membership, and permissions.
12. [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html) — release/snapshot, cleanup, and repository administration.

> **Completion Criterion:** Be able to distinguish **artifact created**, **artifact present in Nexus**, and **artifact authorized for consumers**. Each milestone must have evidence, an owner, and failure handling. A release is considered complete only after consumers use the right endpoint/role and verify the exact approved version/digest.
