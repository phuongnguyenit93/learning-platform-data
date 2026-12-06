# Setting Consistent Release and Development Versions

> **Chapter:** Publishing Workflow  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts across build and release pipelines, including hosted/proxy/group repositories, Maven, npm, Docker registry, access control, retention policies, CI/CD, backup, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **development versions**, **release candidates**, and **stable releases**; identify the purpose and publishing conditions for each type.
2. Version artifacts consistently for **Maven**, **npm**, and **Docker**, respecting the differences among SNAPSHOT, prerelease, registry tags, and digests.
3. Link versions to **Git commits**, build pipelines, artifact checksums/image digests, and release records for traceability or rollback.
4. Design publish targets in **Nexus hosted**, read paths via **group/proxy**, along with version policies, access control, and non-overwrite release policies.
5. Automatically validate Git tags, versions in POM/`package.json`, and artifacts deployed by CI/CD; detect duplicate version errors or wrong release channel usage.

## 1. Why Standardize Versioning Rules?

A CI pipeline can produce JARs, npm packages, and Docker images. Other teams consume those artifacts at different times and across environments. A trustworthy version must answer: which release is this, which commit built it, has it been tested, which repository hosts it, and can **the exact content used** be retrieved later?

For example, if a pipeline publishes a JAR under the same coordinates `com.example:pricing-core:1.0.0` after every commit, a team downloading early gets different bytes than a team downloading later if Nexus allows overwrites. Similarly, a Docker `latest` tag or npm `next` dist-tag can be moved to a new version at any time. If CD only records the tag name, incident investigation and rollback become hard to verify.

Three identification layers should be separated:

| Layer | Answers | Example |
| --- | --- | --- |
| **Component version** | Which logical release is this? | `2.4.0`, `2.4.0-rc.1`, `2.4.0-SNAPSHOT` |
| **Source and build run** | Which source code/pipeline produced the artifact? | Git commit `abc1234`, CI run `build-4812` |
| **Content identifier** | Which exact bytes were stored/deployed? | JAR SHA-256 or Docker `sha256` digest |

**Core rule:** A stable release must be tied to approved content and never silently replaced. Versions help humans understand the lifecycle; checksums/digests and provenance help machines verify the exact artifact.

## 2. Three States: Development, Prerelease, and Release

| State | Purpose | Example | Operational expectation |
| --- | --- | --- | --- |
| **Development / snapshot** | Continuous integration of changes, CI runs, internal testing | Maven `2.4.0-SNAPSHOT`; npm `2.4.0-dev.16` | Frequent new builds possible; requires build identification and cleanup |
| **Release candidate (RC)** | Freeze candidate for integration testing, QA, and sign-off | `2.4.0-rc.1` | Keep candidate content fixed throughout evaluation |
| **Stable release** | Distribute to consumers/production under support contract | `2.4.0` | No overwrites; retain long enough for rollback and audit |

An example lifecycle:

~~~text
2.4.0-SNAPSHOT  ->  2.4.0-rc.1  ->  2.4.0  ->  2.4.1-SNAPSHOT
                trial build     finalize       continue development
~~~

Do not assume `-rc.1` is already stable. In Maven, a version not ending in `-SNAPSHOT` typically falls under the release group when Nexus checks the Maven version policy, but **passing a repository's technical rule does not mean business/QA approval**. If candidates should not appear in the stable repository, use a separate hosted repo or staging/control workflow appropriate for your product and edition.

### 2.1. When to Bump MAJOR, MINOR, or PATCH?

Semantic Versioning (SemVer) is a common reference rule:

- **MAJOR** when making incompatible API changes under the public contract.
- **MINOR** when adding backward-compatible functionality.
- **PATCH** when making backward-compatible bug fixes.

For example, `2.3.2` → `2.3.3` for a bug fix; `2.3.2` → `2.4.0` for a compatible API addition; `2.3.2` → `3.0.0` when breaking the contract. An organization may choose another strategy, provided version semantics are clearly documented and consistently applied.

**Note:** npm follows SemVer structure; Maven has its own version comparison and qualifier rules, not an exact copy of the SemVer ordering algorithm. Docker tags also have distinct character and length rules. Do not pass every SemVer string verbatim into a Docker tag: for instance, the `+` character in SemVer build metadata is invalid in Docker tags.

## 3. Mapping Versions Across Maven, npm, and Docker

| Purpose | Maven | npm | Docker |
| --- | --- | --- | --- |
| Development build #16 | `2.4.0-SNAPSHOT` | `2.4.0-dev.16` | `2.4.0-dev.16-gabc1234` |
| Candidate #1 | `2.4.0-rc.1` | `2.4.0-rc.1` | `2.4.0-rc.1` |
| Stable release | `2.4.0` | `2.4.0` | `2.4.0` |
| Full identifier | `groupId:artifactId:version` | `@scope/name@version` | `registry/team/image:tag` or `@sha256:...` |
| Publish target | Maven hosted | npm hosted | Docker hosted registry |
| Content pinning | Non-overwritable release + checksum | Package version, integrity/lockfile | Digest from registry |

**Maven SNAPSHOT:** The Maven deploy plugin can generate distinct timestamped files under one logical version, e.g., `2.4.0-SNAPSHOT`. Consumers use metadata and update policies to pick a snapshot; the resolved artifact can change over time. To reproduce a failure from a CI run, record the specific timestamped snapshot, checksum, Git SHA, and pipeline ID.

**npm prerelease:** `2.4.0-SNAPSHOT` may be syntactically valid as a prerelease string, but **npm has no Maven SNAPSHOT behavior**. To publish after each build, assign a new version like `2.4.0-dev.16`, `2.4.0-dev.17`. Ensure two parallel jobs do not pick the same version.

**Docker tag:** Tag `2.4.0` is human-readable, but can be reassigned if policy allows. Record the digest after pushing and use the digest for deployments requiring immutable content. For multi-architecture images, distinguish each platform's manifest digest from the image index/manifest list digest.

**Consistency does not require every component to share the exact same version number.** Backend `2.4.0`, UI library `1.9.3`, and worker `3.1.1` can be released together via a `releaseId` recording each version/digest.

## 4. Source of Truth in Git and Build Metadata

A project should have a **canonical version source** and an automated verification rule:

- **Maven:** effective version from the resolved POM (`project.version`); consider parent and multi-module setups if present.
- **npm:** version in `package.json` and matching dependency locks in `package-lock.json`.
- **Docker:** image tag generated by CI from the service version plus Git ref; never taken arbitrarily from an operator's machine.
- **Git:** protected release tags like `v2.4.0` point only to the **finalized commit**. CI must verify that the tag, checked-out commit, and POM/package version match.

| Metadata | What is stored? | Where is it used? |
| --- | --- | --- |
| Git commit SHA | Exact checked-out source code | CI provenance, OCI image labels, release record |
| Git release tag | Approved release point | Triggers release pipeline; version cross-check |
| CI pipeline/job ID | Build execution and test logs | Release report, traceability |
| Component version | Maven GAV, npm package version, image tag | Nexus repository and consumers |
| Checksum / image digest | Published artifact content | Verification, CD, rollback |
| Release manifest | Set of versions/digests deployed together | Staging/production, audit |

A Git tag **does not by itself prove** a JAR or image was built from that exact commit, because toolchains, dependencies, and build environments also affect output. CI must capture this metadata and verify published bytes.

Example product-level release record (this is a record template, not a required Nexus configuration):

~~~yaml
releaseId: platform-2026.11.30
gitRef: refs/tags/v2.4.0
commit: abc1234def5678
components:
  pricing-client:
    maven: com.example.platform:pricing-client:2.4.0
    sha256: "<checksum-JAR-tu-pipeline>"
  ui-kit:
    npm: "@example/ui-kit@1.9.3"
    integrity: "<integrity-thuc-te>"
  inventory-api:
    image: "registry.example.com/team/inventory-api@sha256:<digest-thuc-te>"
~~~

One `releaseId` can contain different component versions. When promoting across environments, reuse the exact manifest tested and approved rather than asking the registry "what is latest right now."

## 5. Nexus Configuration Aligned with the Release Lifecycle

| Example repository | Format + type | Appropriate version/channel | Primary behavior |
| --- | --- | --- | --- |
| `maven-snapshots` | Maven 2 + hosted | `-SNAPSHOT` | CI development publish; policy-driven snapshot cleanup |
| `maven-releases` | Maven 2 + hosted | Without `-SNAPSHOT` | Release pipeline publish; prevent asset redeploy |
| `maven-central-proxy` | Maven 2 + proxy | External dependencies | Resolve/cache upstream; never accepts internal publish |
| `maven-public` | Maven 2 + group | Reads both internal and proxy | Clients resolve dependencies via a single endpoint |
| `npm-internal` | npm + hosted | Prerelease and stable versions | CI publishes packages by version and dist-tag |
| `npm-proxy` / `npm-all` | npm + proxy / group | External dependencies and internal packages | Downloaded via configured endpoint |
| `docker-internal` | Docker + hosted | Images per CI build/tag | Push images, record digests |
| `docker-proxy` / `docker-all` | Docker + proxy / group | External/internal images | Pull/cache via appropriate Docker endpoint |

Names in the table are examples, not default configurations. **Publish to hosted**, while dependencies are fetched from the appropriate group or proxy. Do not mix Maven, npm, and Docker formats in the same group; the Docker Registry API requires an appropriate connector/host/port or reverse proxy.

### 5.1. Version Policy Differs from Deployment/Write Policy

For Maven hosted, options typically include:

- `RELEASE`: accepts versions without `-SNAPSHOT`.
- `SNAPSHOT`: accepts `-SNAPSHOT`.
- `MIXED`: accepts both when a workflow genuinely needs it.

**Deployment/write policy** is a separate configuration layer: are overwrites of existing assets allowed? `RELEASE` **does not automatically prevent overwrites**. Reliable releases also require a no-redeploy policy (e.g., write-once per version), restricted publish permissions, and CI checks.

For candidate `2.4.0-rc.1`, add product-team policy: even though it passes the `RELEASE` version rule, it must not be treated as stable until approved.

### 5.2. Publish Permissions and Retention

Separate **development publisher** and **release publisher** credentials; only release pipelines triggered from protected Git refs should have write access to the stable repository. Developers/CD typically only need read access. Keep secrets in CI secret management—never print them in logs or commit them to Git.

Development/snapshot builds usually have short retention, whereas releases must be kept long enough for active deployments, rollback needs, and governance rules. Proxy caches can be cleaned up independently; groups do not physically copy all members' storage. Blob deletion/compaction and metadata/database + blob store backups must use Nexus-supported methods, avoiding direct filesystem manipulation.

## 6. Flow from Development to Production

~~~mermaid
flowchart TD
    A["Development Git commit"] --> B["CI tests + quality gate checks"]
    B --> C["Publish dev build to hosted"]
    C --> D["Integration testing"]
    D --> E["Select candidate commit & version"]
    E --> F["Release pipeline on protected Git ref"]
    F --> G["Build/package and release tests"]
    G --> H["Publish stable to appropriate hosted"]
    H --> I["Store GAV, npm version, checksum/digest, CI ID"]
    I --> J["Deploy exact artifact to staging"]
    J --> K{"Approved?"}
    K -->|Passed| L["Deploy same content to production"]
    K -->|No| M["Stop, pick another candidate"]
    L --> N["Retain release for rollback"]
~~~

**Build once, deploy to multiple environments**: Staging and production must consume the exact same tested artifact set. If the organization requires approval *before* data enters the release hosted repo, a staging repo and promotion/copy mechanism **supported by the edition/format** can be used while preserving bytes; do not assume every Nexus edition has identical promotion features.

A release pipeline should fail fast on: Git tag mismatching POM/`package.json` version; release version already existing; unauthorized user; failed quality gate; post-upload checksum/digest mismatching the approved artifact.

## 7. Maven Example: Developing SNAPSHOT, Releasing Stable

A Maven project has `groupId=com.example.platform`, `artifactId=pricing-client`. During development, `pom.xml` has `<version>2.4.0-SNAPSHOT</version>`. Publish targets must be explicitly declared:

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

When `project.version` ends with `-SNAPSHOT`, Maven deploy uses `snapshotRepository`; once finalized to `2.4.0`, it uses `repository`. CI's Maven `settings.xml` needs `<server>` entries with matching IDs and secrets; `mirror`/groups are for **downloading dependencies**, not replacing `distributionManagement`.

Example testing and publishing on CI with Maven settings configured:

~~~bash
mvn -B -s /secure/ci-settings.xml clean verify
mvn -B -s /secure/ci-settings.xml deploy
~~~

The `deploy` command also executes preceding Maven lifecycle phases. Two commands illustrate gating then publishing; real pipelines can configure steps to avoid building/testing twice while still enforcing the gate before publish.

When cutting release `2.4.0`:

1. Update the POM and dependent modules so the effective version is `2.4.0`, and test the changes.
2. Commit the release version, and attach protected tag `v2.4.0` to the **exact authorized commit**.
3. CI verifies tag/version/commit, runs tests, and publishes once to the Maven release hosted repo.
4. Record GAV, SHA-256 of required JAR/POM, commit, and pipeline run.
5. After release, advance the development branch to `2.4.1-SNAPSHOT` or `2.5.0-SNAPSHOT` as planned.

The Maven Versions Plugin can help update POMs in a versioning workflow (the commands below **modify the working tree** and must be reviewed and committed before tagging):

~~~bash
mvn -B versions:set -DnewVersion=2.4.0 -DgenerateBackupPoms=false
mvn -B versions:commit
~~~

Choose the plugin version and multi-module handling per organizational standards; never run this on a temporary CI checkout and tag without committing version changes back to Git. For SNAPSHOTs, to reproduce an exact build, also record the resolved timestamped coordinates/metadata and checksum; recording `2.4.0-SNAPSHOT` alone is insufficient because it can update.

## 8. npm Example: Unique Versions for Prereleases, Approved Channels for Stable

Suppose frontend library `@example/ui-kit` is preparing `2.4.0`. npm uses **SemVer** and additionally manages **dist-tags** (such as `next`, `latest`). Do not confuse the two concepts:

| Property | Example | Meaning |
| --- | --- | --- |
| Package version | `@example/ui-kit@2.4.0-dev.16` | A specific version; must not collide with other publishes |
| Prerelease version | `2.4.0-rc.1` | A specific candidate for QA |
| Stable version | `2.4.0` | Official version under release contract |
| Dist-tag `next` | Points to `2.4.0-dev.16` | Mutable alias updated when new trial builds are published |
| Dist-tag `latest` | Points to `2.4.0` | Common default channel; **not** a checksum or QA proof |

### 8.1. Publishing Development Builds

Each time CI publishes a new npm package, it must pick an unused version; e.g., pipeline build #16 produces `2.4.0-dev.16`:

~~~bash
# Run in CI checkout using secret/token for npm hosted.
npm version 2.4.0-dev.16 --no-git-tag-version
npm ci
npm test
npm publish \
  --registry=https://nexus.example.com/repository/npm-internal/ \
  --tag next
~~~

`npm version --no-git-tag-version` updates metadata in the working tree without creating a Git tag; it does not replace saving the canonical version source. CI must log the final package version, commit SHA, and build ID in the manifest. On parallel branches, use a build counter/unique identifier so two jobs never both pick `2.4.0-dev.16`.

Use `--tag next` so in-development builds do not accidentally move `latest`. Applications wanting a specific build should pin `@example/ui-kit@2.4.0-dev.16` or an exact lockfile; relying on the `next` alias can yield different results on subsequent installs.

### 8.2. Publishing Stable

In the finalized release commit, `package.json` must have `"version": "2.4.0"` and the lockfile must be consistent; CI must validate against the Git ref such as `v2.4.0`. After all quality gates pass:

~~~bash
npm ci
npm test
npm publish \
  --registry=https://nexus.example.com/repository/npm-internal/ \
  --tag latest
~~~

This example uses `latest` when it is the organization's designated stable channel. Another organization may use dist-tags per its own product scheme, but must choose intentionally. If stable version `2.4.0` already exists, the pipeline must halt and investigate rather than auto-deleting/republishing; whether unpublish and republish are permitted depends on the registry/version/Nexus policy.

**Never copy real tokens into a committed `.npmrc`.** Use CI secrets, proper registry URLs, and scopes. When consumers run `npm ci`, check the lockfile and embedded resolved URLs: overriding `--registry` on the CLI may not override all existing `resolved` URLs.

## 9. Docker Example: Clear Tags and Digest-Based Deployment

Suppose image `inventory-api` is pushed by CI to a Docker hosted registry:

~~~text
registry.example.com/team/inventory-api:2.4.0-dev.16-gabc1234
registry.example.com/team/inventory-api:2.4.0-rc.1
registry.example.com/team/inventory-api:2.4.0
~~~

For development builds, tags containing target version, build ID, and short Git SHA aid traceability. For stable, tag `2.4.0` is readable, but CD should use the verified **digest**.

Example release pipeline (substitute real registry, version, and Git SHA):

~~~bash
REGISTRY=registry.example.com
IMAGE="$REGISTRY/team/inventory-api"
VERSION=2.4.0
GIT_SHA=abc1234def5678

docker build \
  --label "org.opencontainers.image.version=$VERSION" \
  --label "org.opencontainers.image.revision=$GIT_SHA" \
  -t "$IMAGE:$VERSION" .

# Example where CI provides DOCKER_USER/DOCKER_TOKEN from a secret manager.
printf '%s' "$DOCKER_TOKEN" | \
  docker login "$REGISTRY" -u "$DOCKER_USER" --password-stdin

docker push "$IMAGE:$VERSION"

# If Docker Buildx is available, inspect the digest on the registry after push:
docker buildx imagetools inspect "$IMAGE:$VERSION"
~~~

Record the `sha256` digest returned by the registry (appropriate manifest or manifest index) in the release manifest. Using `docker buildx imagetools inspect` depends on the Docker/Buildx version and access rights; do not assume identical output syntax across all tools.

When deploying:

~~~text
# Example identifier recorded by CD:
registry.example.com/team/inventory-api@sha256:<digest-da-kiem-chung>
~~~

Staging and production must use **the same image digest** if the goal is "build once, deploy many times." Never rebuild from the Git tag in each environment. Two builds from the same commit can still differ in bytes due to base images, timestamps, dependencies, or build tools.

**Docker tag vs. npm dist-tag:** Docker `latest` is just an ordinary image tag; npm `latest` is a dist-tag pointing to a package version. Both are mutable and neither replaces pinning a content identifier for production deployments.

## 10. Version Control Gates in CI/CD

Most versioning errors can be blocked before upload. A release pipeline should check:

| Checkpoint | During development runs | During stable release runs |
| --- | --- | --- |
| Git ref | Authorized branch/commit | Protected release tag/commit |
| Version in source | SNAPSHOT or prerelease per rules | Stable version matching Git tag |
| Build ID | Identifier distinguishing each build | Pipeline ID and provenance attached to release |
| Quality | Tests/scans per branch policy | All quality gates before publish |
| Nexus target | Format-appropriate dev/snapshot hosted | Release hosted with dedicated credentials |
| Collision | SNAPSHOT handled per policy; npm prerelease must be unique | **Reject overwrites** of same release version/content path |
| Output | Record version + commit + checksum/digest | Record approved release manifest |
| CD | Dev/test, can update frequently | Staging → production using the exact same artifact |

### 10.1. Example Check Matching Git Tag with Maven POM

The Bash snippet below applies to a Maven library with a root-level version. It assumes `CI_GIT_TAG` was populated by the pipeline from a **trusted** Git ref and checked out at the exact commit:

~~~bash
set -eu

if [ -z "$CI_GIT_TAG" ]; then
  echo "Missing release Git tag" >&2
  exit 1
fi

case "$CI_GIT_TAG" in
  v*) EXPECTED_VERSION="$(printf '%s' "$CI_GIT_TAG" | sed 's/^v//')" ;;
  *) echo "Git release tag must start with v" >&2; exit 1 ;;
esac

case "$EXPECTED_VERSION" in
  *-SNAPSHOT|*-dev*|*-rc*)
    echo "Stable release version contains a development marker" >&2
    exit 1
    ;;
esac

ACTUAL_VERSION="$(mvn -q -B -s /secure/ci-settings.xml \
  org.apache.maven.plugins:maven-help-plugin:3.5.1:evaluate \
  -Dexpression=project.version -DforceStdout)"

if [ "$ACTUAL_VERSION" != "$EXPECTED_VERSION" ]; then
  echo "Git tag and Maven POM version differ" >&2
  exit 1
fi

echo "Release version verified"
~~~

The Maven Help Plugin version in this example must be verified/pinned per organizational standards. For **multi-module** projects, check the version of **every published module**, not just the root project. Real prerelease detection rules should be an explicit validator suited to your chosen versioning strategy; the example pattern is not a full SemVer parser.

For npm, CI reads `package.json` using Node.js:

~~~bash
PACKAGE_VERSION="$(node -p "require('./package.json').version")"
echo "Package version: $PACKAGE_VERSION"
~~~

Compare this version with the Git tag or approved release metadata; verify the lockfile and registry endpoint before `npm publish`. Docker image tags must be **derived from the same release metadata**; after pushing, compare version/commit labels against the manifest and store the digest.

### 10.2. Storing the Release Manifest After Publication

A minimal manifest includes:

~~~text
Release ID:        platform-2026.11.30
Component:         pricing-client
Version:           2.4.0
Git tag / commit:  v2.4.0 / abc1234def5678
CI run:            release-build-4812
Nexus repository:  maven-releases (hosted)
Artifact:          com.example.platform:pricing-client:2.4.0
SHA-256:           <hash-thuc-te>
Quality gates:     <ket-qua-kiem-thu>
Approval:          <tham-chieu-phe-duyet-neu-co>
~~~

For npm, record package version and integrity; for Docker, record registry URL, tag, and digest. Records should have clear read/write permissions and retention policies. **Never record passwords/tokens in manifests or build logs.**

## 11. Permissions, Retention, and Rollback Capability

**Publish permissions:** Development CI writes only to dev/snapshot hosted repos; release CI has separate credentials and runs only from protected refs. Library consumers/CD have read permissions on the appropriate group/hosted repo. Merely naming a repository `maven-releases` does not protect artifacts if ACLs or write policies permit overwrites.

**Retention:** Maven snapshots, npm prereleases, and trial image builds can be cleaned up by age or count. Releases must be kept long enough for active deployments, rollback workflows, customer support, or audits. Proxy caches have separate retention rules. Do not delete an artifact solely because it has not been downloaded for many days: a running production version may not need to be re-downloaded for a long time.

**Rollback:** When `2.5.0` has a defect, CD selects the stored GAV/version/npm package or Docker digest of `2.4.0` and verifies content. Do not rebuild from the old tag assuming bytes will be identical; use what Nexus retained. If the old artifact is gone and only a version name remains in the manifest, rollback may be impossible.

**Backup:** A persistent volume is not a backup; back up blobs and metadata/database consistently following the instructions for your exact Nexus version, and test restores. Logical cleanup/asset deletion may not immediately reclaim physical blob space, depending on maintenance/compaction tasks; never delete blobs manually via OS commands.

## 12. Common Versioning Failures

| Symptom | Possible cause | Investigation and remediation |
| --- | --- | --- |
| Maven SNAPSHOT deploy to release rejected | `project.version` has `-SNAPSHOT` but URL/version policy is RELEASE | Check POM, `distributionManagement`, and target hosted repo |
| Second Maven release deploy rejected | Write policy forbids redeploy; artifact exists | Check commit, checksum, and cause; usually cut a new version |
| Maven consumer still gets old snapshot | Local Maven cache, snapshot metadata/update policy | Try clean runner/`-U`, inspect timestamped snapshots and Nexus group |
| npm reports version already exists | Two CI jobs picked the same prerelease version or release already published | Assign unique versions, keep collision logs, do not delete old releases casually |
| npm consumer receives unintended dev build | Prerelease published with `--tag latest` or consumer tracks volatile dist-tag | Check `npm dist-tag`, lockfile, and channel policy |
| Production runs different image despite same tag | Docker tag repushed; CD did not pin digest | Verify image digest in registry and deploy manifest |
| Git tag `v2.4.0` but JAR version is `2.5.0-SNAPSHOT` | Pipeline skipped source version/checkout ref check | Block at gate comparing Git tag and POM |
| Teams collide on coordinates/versions | Missing namespace/`groupId`/scope/image path and version contract | Standardize package naming and bump versions properly |
| Cannot roll back | Old artifact cleaned up or missing digest/checksum | Check retention, release manifest, and backup/restore |
| `401/403` on publish | Wrong credentials/role, or CI targeted wrong endpoint | Check auth, hosted target, and write permissions |
| `404` when downloading dependency | Group missing hosted member, wrong GAV, cache/upstream error | Check group, proxy, POM/npm registry, and cache |
| Same commit produces different bytes across staging/prod | Rebuilt per environment; toolchain/dependencies changed | Reuse published artifact, keep checksum/digest, redeploy exact artifact |

During investigation, record **Git ref, actual version, repository URL, CI run, HTTP status/message, and checksum/digest**. Do not edit all policies at once or grant admin permissions just to make a publish command succeed.

## 13. Hands-On Exercise: Standardizing Releases for Three Formats

**Context:** A development team owns Java library `pricing-client`, npm package `@example/ui-kit`, and Docker service `inventory-api`. CI runs on every commit; the company wants to release `2.4.0` with clear evidence so staging/production run identical content.

### Task A — Fill in the Rules Table

Fill in appropriate versions and endpoints:

| Component | Development build #16 | RC #1 | Stable release |
| --- | --- | --- | --- |
| Maven `pricing-client` | ? | ? | ? |
| npm `@example/ui-kit` | ? | ? | ? |
| Docker `inventory-api` | ? | ? | ? |

**Hint:** Maven `2.4.0-SNAPSHOT` → `2.4.0-rc.1` → `2.4.0`; npm `2.4.0-dev.16` → `2.4.0-rc.1` → `2.4.0`; Docker `2.4.0-dev.16-gabc1234` → `2.4.0-rc.1` → `2.4.0`, with a distinct digest per build.

### Task B — Design the Pipeline

1. Diagram the flow Git commit/tag → CI quality gate → Nexus hosted → staging → production and identify when the artifact is finalized.
2. Select Maven/npm/Docker hosted repos for publishing; select group/proxy for clients reading dependencies. Explain why not to publish to a group.
3. Write rules verifying Git tags match POM/`package.json` and image tags; reject duplicate release versions.
4. Record a release manifest with GAV/package/version/image digest, Git SHA, CI run, checksum, and QA status.
5. Design separate publish permissions for development vs. release, retention for snapshots/prereleases, and a rollback plan using older artifacts.

### Task C — Troubleshoot Errors in a Lab Environment

- CI attempts to deploy `2.4.0-SNAPSHOT` to `maven-releases`.
- npm prerelease `2.4.0-dev.16` is published with `--tag latest`.
- CD pulls Docker `inventory-api:latest` instead of an approved digest.

For each scenario, identify the config/version mistake, potential impact, and CI/CD gate preventing recurrence. Operate only on lab artifacts; never delete or overwrite production data for practice.

### Acceptance Record

| Field | Data to record |
| --- | --- |
| Component and version | Maven GAV / npm name@version / Docker tag |
| Lifecycle | Development, RC, or stable |
| Git ref | Commit SHA, tag, or branch |
| CI | Job ID, test/scan/approval per policy |
| Nexus | Target hosted, read group, publish permissions |
| Immutability | JAR checksum/npm integrity/Docker digest |
| Deployment | Exact artifact used by staging and production |
| Rollback | Old version/digest retained and re-downloadable |
| Storage/backup | Retention policy and restore test |

## 14. Self-Assessment Questions

1. What are the differences among Maven `2.4.0-SNAPSHOT`, `2.4.0-rc.1`, and `2.4.0`?
2. Why does `versionPolicy=RELEASE` not automatically prohibit overwriting a release?
3. How does npm dist-tag `latest` differ from package version `2.4.0`?
4. Why do npm development publishes need non-colliding versions across CI runs?
5. Why does Docker tag `2.4.0` not guarantee production runs the same bytes as staging?
6. Is Git tag `v2.4.0` sufficient proof that an image was built from that exact commit?
7. When components release together with different versions, which record defines the deployed artifact set?
8. When a new release fails, why should rollback use the stored artifact/digest instead of rebuilding old source?
9. Why shouldn't snapshots/releases still needed for debugging, support, and rollback be deleted?
10. When a Maven consumer still sees an old SNAPSHOT, which caches and metadata should be checked?
11. How do source version, Git ref, CI run, Nexus hosted, and checksum/digest relate?
12. What control step must be added if a CI job could publish the same release version twice?

## 15. Takeaways

- **Development, RC, and stable** have different version, testing, permission, and retention requirements; classify them in Git/CI before publishing.
- **Maven SNAPSHOT** has timestamp/metadata mechanics; **npm prereleases** need unique versions and dist-tags are only aliases; **Docker tags** are mutable, so store digests.
- **Consistency means rules and traceability**, not forcing every component to share identical version numbers. A release manifest binds the components actually deployed together.
- **CI publishes to hosted**, while consumers read from format-appropriate groups/proxies. Version policies, deployment/write policies, and permissions must work together to protect stable releases.
- **A stable release requires provenance evidence and a content identifier**: Git SHA, CI run, GAV/npm version, checksum/digest; never overwrite the same version after release.
- **Build once, deploy across environments using the exact same artifact.** Retention, consistent backups, and restore testing enable recovery when needed.
