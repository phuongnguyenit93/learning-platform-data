# Linking Artifact Versions to Commits, Tags, and CI Results

A released artifact must answer three questions: **which version is this, from which source code was it built, and by which CI run was it created?** Artifact coordinates tell consumers which module and version they use. A Git commit identifies the exact source state. A Git tag commonly marks a meaningful release milestone. CI results record the verification and artifact creation process.

Without linking these pieces of information, a team may know the application is running `order-service:1.4.0` yet be unable to identify the commit that built the JAR, which tag represents the release, or which pipeline tested the artifact. When investigating an incident, patching a security issue, or proving a release passed checks, missing links slow traceability and introduce confusion.

This lesson explains how to establish a verifiable link among version, commit SHA, Git tag, CI run, artifact digest, and test status in a Java release workflow.

## 1. Four Identifiers Answer Four Different Questions

A release workflow typically has at least four types of identifiers:

| Identifier | Example | Question Answered |
|---|---|---|
| Artifact version | `1.4.0` | Which module version are consumers using? |
| Git commit SHA | `a1b2c3d4...` | Which exact source revision was checked out? |
| Git tag | `v1.4.0` | Which release or source milestone was named? |
| CI run identity | workflow `release`, run `8421`, attempt `2` | Which pipeline built and verified the artifact? |

In addition, an **artifact digest** (such as SHA-256) is needed to uniquely identify the byte contents of the generated file. Two JARs with the same name and same version coordinates can still differ in contents if the repository allows overwrites or pipelines build from different sources.

A trustworthy release record connects these identifiers:

```text
Artifact coordinate: com.example.orders:order-service:1.4.0
Git repository:      https://git.example.com/orders/order-service
Git commit:          a1b2c3d4e5f6...
Git tag:             v1.4.0
CI workflow:         release.yml
CI run:              8421, attempt 1
CI result:           success
Artifact:            order-service-1.4.0.jar
SHA-256:             <digest of the published file>
```

The values above are illustrative. In real systems, every field must come from the exact checkout, the exact CI run, and the exact released artifact file.

## 2. An Artifact Version Is Not a Git Tag

In Maven, the basic coordinates of an artifact are:

```text
groupId:artifactId:version
```

Example:

```text
com.example.orders:order-service:1.4.0
```

Gradle uses module coordinates of the form `group:name:version` when publishing. `version` is the release identifier consumers declare in dependencies.

A Git tag is a label in the source repository. Teams commonly name tags like `v1.4.0` to mark a release commit. The leading `v` is a common naming convention, not mandatory, and does not automatically change the artifact version.

Example:

| Component | Value |
|---|---|
| Maven/Gradle artifact version | `1.4.0` |
| Git tag | `v1.4.0` |
| Tagged commit | `a1b2c3d4...` |

A pipeline may strip the `v` prefix when setting the project version from a tag, provided the conversion rule is explicitly defined. Do not assume every tag is a valid version or blindly use the tag name as the artifact version.

### 2.1. Version Is a Contract with Consumers

The artifact version is used in dependency declarations, repository paths, POMs, and metadata. It must comply with the project's versioning policy, such as Semantic Versioning:

```text
MAJOR.MINOR.PATCH
```

- MAJOR typically increases for incompatible changes.
- MINOR typically increases when adding backward-compatible functionality.
- PATCH typically increases for backward-compatible bug fixes.

SemVer is a release convention applied by the team. Build tools do not automatically prove API changes obey the rules merely because a version has three numeric parts.

### 2.2. A Tag Is a Source Milestone, Not an Artifact

Tag `v1.4.0` can point to a commit. It does not contain the JAR, does not record that CI tests passed, and does not by itself prove the published artifact was built from that commit.

A release pipeline must build the artifact from the commit the tag points to, record CI results, and link the artifact's digest to the commit. Merely creating a tag or merely publishing version coordinates is insufficient to build a traceability chain.

## 3. Commit SHA Is the Exact Source Revision Identifier

A Git commit has an identifier (SHA) computed from commit contents and related metadata. In practice, pipelines typically record the full commit SHA into build metadata.

Common commands:

```bash
# Current checked-out commit
git rev-parse HEAD

# Commit that a tag points to, including annotated tags
git rev-parse 'v1.4.0^{commit}'

# View tag and commit details
git show --no-patch --decorate v1.4.0

# Check working tree
git status --short
```

`git rev-parse HEAD` retrieves the current checkout commit. The `^{commit}` expression dereferences a tag to the commit it points to; this is helpful when the tag is an annotated tag.

### 3.1. Use Full SHA Instead of Branch Names

Branch names like `main`, `release/1.4`, or `feature/order` move as new commits arrive. Therefore, a branch name is insufficient to identify the built source revision.

Record the full commit SHA. You may store the branch or ref name as supplementary metadata to see what triggered the build, but never use a branch name in place of a commit SHA.

### 3.2. Verify the Working Tree Is Clean

A build from a commit can still contain uncommitted changes if the pipeline or a developer modifies files after checkout. In that case, recording `git rev-parse HEAD` alone does not fully describe the actual source contents.

For releases, normally require a clean working tree:

```bash
if [ -n "$(git status --porcelain)" ]; then
  echo "Working tree is not clean" >&2
  exit 1
fi
```

If a build intentionally creates files or modifies source during preparation, distinguish generated outputs from committed source changes. Never ignore a dirty state without recording it.

### 3.3. Shallow Checkouts and Tags

CI may check out repositories in shallow mode to reduce download time. Shallow checkouts sometimes lack tags or history needed for `git describe` and tag verification.

If a release pipeline must verify tags and commits, configure checkout to fetch the required tags/history. With GitHub Actions, for example, `fetch-depth: 0` is commonly used to fetch full history and tags:

```yaml
- uses: actions/checkout@v4
  with:
    fetch-depth: 0
```

Fetch full history only when the workflow requires it; regular builds can use shallow checkouts. However, release jobs must have enough data to verify tags and commits.

## 4. Git Tags and Release Immutability

A tag is a named reference. A tag can be either a lightweight tag or an annotated tag.

### 4.1. Lightweight vs. Annotated Tags

Create a lightweight tag:

```bash
git tag v1.4.0
```

Create an annotated tag:

```bash
git tag -a v1.4.0 -m "Release 1.4.0"
```

Annotated tags store metadata such as tagger, timestamp, and message. Tags can be signed using appropriate GPG/SSH mechanisms:

```bash
git tag -s v1.4.0 -m "Release 1.4.0"
```

Tag signing allows recipients to verify the signer's identity if appropriate public keys and trust policies are in place. A tag signature does not by itself verify the published artifact; it verifies the tag object under Git's signing mechanism.

### 4.2. Tags Can Be Moved If Unprotected

A tag name is not inherently immutable. Someone with permissions can delete and recreate a tag or force-update the reference on the remote, depending on permissions and server policy.

For releases, you should:

- Use annotated tags; consider signing tags per organizational policy.
- Protect release tag patterns on the Git host.
- Restrict permissions to create, delete, or update released tags.
- Never reuse a tag name for a different commit.
- Record both the tag object and commit SHA in the release record.

If tag `v1.4.0` is moved after artifact `1.4.0` was published, the tag name is no longer reliable evidence of the source that built the artifact. Recorded commit SHAs and attestations/digests help detect such drift.

### 4.3. Release Tags Must Match Artifact Versions

Establish a clear convention, for example:

```text
Git tag:            v1.4.0
Project version:    1.4.0
Published artifact: com.example.orders:order-service:1.4.0
```

CI must verify that the version extracted from the tag matches the expected build version. If the tag is `v1.4.0` yet the POM or Gradle publication produces `1.3.9`, the pipeline should fail or enforce an explicitly defined conversion rule.

## 5. Linking Artifact Versions with Git in Gradle

A Gradle project can set `group` and `version` in the build script or accept the version via a property passed by CI.

Example:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example.orders'
version = providers.gradleProperty('releaseVersion').orElse('0.0.0-dev').get()

publishing {
    publications {
        create('mavenJava', MavenPublication) {
            from components.java
            artifactId = 'order-service'
        }
    }
}
```

CI can pass `-PreleaseVersion=1.4.0` when building a release tag. Local builds can use a default development version, while the release pipeline must supply the exact version.

### 5.1. Writing Commit and CI Metadata into the JAR Manifest

A simple way to assist operators with lookup is writing non-sensitive metadata into `META-INF/MANIFEST.MF`.

```groovy
def gitCommit = providers.environmentVariable('GIT_COMMIT').orElse('unknown')
def gitTag = providers.environmentVariable('GIT_TAG').orElse('')
def ciRunId = providers.environmentVariable('CI_RUN_ID').orElse('local')
def ciRunUrl = providers.environmentVariable('CI_RUN_URL').orElse('')

tasks.named('jar') {
    manifest {
        attributes(
            'Implementation-Title': project.name,
            'Implementation-Version': project.version,
            'Build-Revision': gitCommit.get(),
            'Build-Tag': gitTag.get(),
            'Build-CI-Run': ciRunId.get(),
            'Build-CI-URL': ciRunUrl.get()
        )
    }
}
```

The fields `Build-Revision`, `Build-Tag`, `Build-CI-Run`, and `Build-CI-URL` are custom manifest attributes defined by project convention. Not every build tool populates these fields automatically.

The manifest is a convenient place for quick inspection. It is not cryptographic proof that the artifact was built from the recorded commit. For stronger assurance, bind the artifact digest to provenance/attestation stored and verified separately.

### 5.2. Verifying the Commit Before Building a Release

In the release job, read the commit from the actual checkout and verify it matches the commit pointed to by the tag. Shell example:

```bash
COMMIT_SHA="$(git rev-parse HEAD)"
TAG_COMMIT="$(git rev-parse "refs/tags/${GIT_TAG}^{commit}")"

if [ "$COMMIT_SHA" != "$TAG_COMMIT" ]; then
  echo "Checked-out commit does not match release tag" >&2
  exit 1
fi

export GIT_COMMIT="$COMMIT_SHA"
```

`GIT_TAG` must be set by the pipeline from the tag ref that triggered the release. The tag dereference syntax handles annotated tags. Before running, ensure the tag exists in the checkout and has been fetched.

Do not take a commit SHA from an unrelated variable without verifying it against the checkout. The goal is for artifact metadata to reflect the exact source revision built.

## 6. Linking Artifact Versions with Git in Maven

Maven declares GAV in `pom.xml`:

```xml
<groupId>com.example.orders</groupId>
<artifactId>order-service</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
```

For automated releases, versions can be managed via properties or a CI release workflow. Using properties:

```xml
<properties>
    <revision>1.4.0</revision>
    <scm.revision>unknown</scm.revision>
</properties>

<version>${revision}</version>
```

Maven supports certain CI-friendly version conventions such as `${revision}`, `${sha1}`, and `${changelist}` in appropriate scenarios. When using them in multi-module projects or when publishing, configure flatten/deployment metadata per Maven guidelines so consumers receive resolved versions rather than unsubstituted placeholders.

### 6.1. Recording SCM Metadata in the POM

POM supports the `scm` element:

```xml
<scm>
    <connection>scm:git:https://git.example.com/orders/order-service.git</connection>
    <developerConnection>scm:git:ssh://git.example.com/orders/order-service.git</developerConnection>
    <url>https://git.example.com/orders/order-service</url>
    <tag>v1.4.0</tag>
</scm>
```

This helps consumers locate the repository and tag per release convention. The `tag` value does not replace commit SHA; tags can be moved if the server does not protect them.

### 6.2. Recording Commit and CI Metadata in the Manifest

The Maven Jar Plugin can add manifest entries. Example:

```xml
<properties>
    <scm.revision>unknown</scm.revision>
    <release.tag>unknown</release.tag>
    <ci.run.id>local</ci.run.id>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.4.2</version>
            <configuration>
                <archive>
                    <manifestEntries>
                        <Implementation-Version>${project.version}</Implementation-Version>
                        <Build-Revision>${scm.revision}</Build-Revision>
                        <Build-Tag>${release.tag}</Build-Tag>
                        <Build-CI-Run>${ci.run.id}</Build-CI-Run>
                    </manifestEntries>
                </archive>
            </configuration>
        </plugin>
    </plugins>
</build>
```

CI passes the values when invoking Maven:

```bash
./mvnw -Dscm.revision="$GIT_COMMIT" \
       -Drelease.tag="$GIT_TAG" \
       -Dci.run.id="$CI_RUN_ID" \
       clean verify
```

For releases, the pipeline should enforce that required properties have valid values rather than accepting `unknown`. Local builds can use defaults so developers do not need Git/CI metadata for every compile.

## 7. CI Run Identity: Recording the Exact Run

A CI run identity typically consists of multiple fields:

- Workflow or pipeline name.
- Run ID.
- Attempt or retry number for that run.
- Job/stage that built the artifact.
- Repository and source ref.
- Checked-out commit SHA.
- Start/end timestamps.
- Runner image or build environment.

Do not record only a string like `build-8421` when the CI system may have multiple repositories, workflows, or attempts sharing numbers. Record enough details to open the exact run.

### 7.1. Example Metadata from GitHub Actions

GitHub Actions provides environment variables such as:

| Variable | Meaning |
|---|---|
| `GITHUB_REPOSITORY` | Repository executing the workflow. |
| `GITHUB_SHA` | Commit SHA tied to the event/workflow context. |
| `GITHUB_REF` | Ref that triggered the workflow. |
| `GITHUB_REF_NAME` | Branch or tag name of the ref. |
| `GITHUB_RUN_ID` | ID of the workflow run. |
| `GITHUB_RUN_ATTEMPT` | Attempt number of the run. |
| `GITHUB_WORKFLOW` | Workflow name. |
| `GITHUB_SERVER_URL` | GitHub server URL. |

A run URL can be constructed from server URL, repository, and run ID:

```text
${GITHUB_SERVER_URL}/${GITHUB_REPOSITORY}/actions/runs/${GITHUB_RUN_ID}
```

For GitHub Enterprise or other CI platforms, use the URL and variables specific to that system. Do not hard-code `github.com` if the organization uses GitHub Enterprise Server.

### 7.2. CI Status Must Tie to the Exact Commit and Run

A generic `success` status is insufficient without knowing which commit, workflow, and job it belongs to. Determine:

- Which required checks completed?
- Did all mandatory jobs pass?
- Was any job skipped due to an incorrect condition or workflow filter?
- In which job and from which commit was the artifact created?
- Did the publish job use the exact artifact that was verified?

A pipeline is release-ready only when clearly defined gates complete successfully. Do not rely solely on a single job turning green when the workflow has other testing or security jobs.

## 8. Building a Release Pipeline from Tags

A common workflow triggers a release when a tag matches a pattern such as `v*`.

High-level GitHub Actions example:

```yaml
name: Release

on:
  push:
    tags:
      - 'v*'

jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Verify tag and checkout
        shell: bash
        run: |
          TAG_COMMIT="$(git rev-parse "refs/tags/${GITHUB_REF_NAME}^{commit}")"
          test "$TAG_COMMIT" = "$(git rev-parse HEAD)"
          test -z "$(git status --porcelain)"

      - name: Build and test
        env:
          GIT_COMMIT: ${{ github.sha }}
          GIT_TAG: ${{ github.ref_name }}
          CI_RUN_ID: ${{ github.run_id }}
          CI_RUN_URL: ${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}
        run: ./gradlew clean build
```

This is a condensed example. A complete release workflow also verifies the tag version matches the project version, publishes to the release repository, computes digests, records provenance, and protects publish permissions. If using Maven, substitute the Maven Wrapper command and configure the matching properties.

### 8.1. Checking Tag Name vs. Artifact Version

If the tag is `v1.4.0`, the pipeline can extract the version by stripping the `v` prefix per convention, then compare it against the version in build metadata.

```bash
TAG_VERSION="${GITHUB_REF_NAME#v}"
```

Do not use this string stripping if the team has varying tag formats. Validate the pattern and fail if the tag does not conform to standards. Stripping a `v` prefix is a pipeline convention, not a universal Git rule.

### 8.2. Build Once, Promote the Same Artifact

A reliable process typically builds the artifact once from the commit/tag, runs tests, computes the digest, and publishes those exact tested bytes.

```text
Tag v1.4.0
    ↓
Checkout commit A
    ↓
Build artifact version 1.4.0
    ↓
Run tests and required checks
    ↓
Compute SHA-256 and create provenance
    ↓
Publish artifact
    ↓
Promote the same artifact to the next repository/environment
```

Do not rebuild the same version in another job and assume identical output. Differences in JDK, dependency resolution, timestamps, environment, or build parameters can alter the digest. When promoting across staging and production, promote the verified artifact rather than regenerating it with a separate build.

## 9. Linking CI Results to Specific Artifacts

CI results are typically stored in the CI platform, while artifacts live in a Maven repository, package registry, or artifact store. There must be a durable link between them.

A release record should store at minimum:

| Field | Contents |
|---|---|
| Artifact coordinate | Group, artifact/module, version, classifier/extension if any. |
| Artifact location | Repository URL and artifact path. |
| Artifact digest | SHA-256 of the exact published file. |
| Source repository | Git repository URL. |
| Source commit | Full commit SHA. |
| Release tag | Tag name and the commit the tag points to. |
| CI workflow | Workflow/pipeline name and job that created the artifact. |
| CI run | Run ID, attempt, and URL. |
| CI outcome | Results of required checks, not just a single aggregate status. |
| Toolchain | JDK, Gradle/Maven, and plugin/build tool versions. |
| Build inputs | Key dependencies/materials or SBOM reference. |

The record can be stored in release metadata, artifact repository properties, build provenance, or a release management system. Pick a storage location that remains searchable after CI logs expire past retention.

### 9.1. Build Logs Are Not Long-Term Release Records

CI logs may be purged per retention policy, jobs may be retried, or run URLs may change with access permissions. Important release metadata should therefore be stored alongside the artifact or in a provenance/release-record system with appropriate retention.

### 9.2. A Single CI Run Can Produce Multiple Artifacts

A multi-module build can create many JARs, sources JARs, Javadoc JARs, POMs, SBOMs, and archives. Record the digest for each individual file rather than a single digest for the entire run.

Example:

```text
com.example.orders:order-api:1.4.0
  order-api-1.4.0.jar          SHA-256: ...
  order-api-1.4.0-sources.jar  SHA-256: ...
  order-api-1.4.0-javadoc.jar  SHA-256: ...
  order-api-1.4.0.pom          SHA-256: ...
```

If the repository generates metadata after publishing, clarify which files belong to the release and which are repository-generated metadata.

## 10. Artifact Digest: Binding Metadata to Exact Byte Contents

Artifact version and commit SHA describe the module/source, yet do not uniquely identify the file. A digest identifies the artifact's exact byte contents.

Compute SHA-256:

```bash
sha256sum order-service-1.4.0.jar
```

On PowerShell:

```powershell
Get-FileHash .\order-service-1.4.0.jar -Algorithm SHA256
```

After publishing, re-download the artifact from the repository and recompute the digest. The digest must match the recorded value from the file CI built/published.

A digest answers "are these the exact same byte contents?" It does not by itself prove who built the file or which commit produced it. If an attacker can alter both the artifact and a checksum file in the same location, a checksum stored there is insufficient to verify origin.

For stronger trust, bind the digest to provenance or an attestation signed by a trusted builder.

## 11. Build Provenance and Attestation

**Build provenance** describes the origin and creation process of an artifact. A provenance record may document:

- Source repository and commit SHA.
- Tag/ref used to trigger the build.
- Builder identity and CI workflow.
- Build parameters and toolchain.
- Input dependencies/materials.
- Output artifacts and digests.
- Build timestamp or run identifier.

**Attestation** is a structured statement about a subject, typically signed or verified through a trust mechanism. Attestations can bind an artifact digest to provenance for consumer verification.

Frameworks such as SLSA provenance or in-toto attestations provide formats and models for describing origin. Organizations can adopt tools compatible with their CI and artifact registry rather than inventing an ad-hoc JSON file and treating it as verified evidence.

### 11.1. Manifests Are Only Convenience Metadata

A manifest can say `Build-Revision: a1b2...`, yet anyone building a JAR can put any string there. Manifests aid quick operator lookups; they do not prove the build actually ran on that commit.

Trustworthy provenance must be generated by a builder/workflow with verified identity and linked to the artifact digest. Consumers must verify signatures or trust policies instead of trusting self-declared artifact metadata alone.

### 11.2. SBOM and Provenance Complement Each Other

An SBOM (Software Bill of Materials) lists software components included in the artifact. Provenance describes which source, builder, and inputs produced the artifact.

| Document | Question Answered |
|---|---|
| SBOM | Which components/dependencies does the artifact contain? |
| Provenance | From which source and process was the artifact built? |
| Digest | What are the exact byte contents of a specific artifact? |
| Signature/attestation | Can we verify who or which system signed statements about the artifact? |

In release workflows with supply-chain security requirements, link both SBOM and provenance to the same artifact digest.

## 12. CI Results Must Reflect Mandatory Gates

Not every green pipeline carries the same meaning. A release may require multiple check categories:

- Unit tests and integration tests.
- Static analysis, linting, and quality checks.
- Dependency vulnerability scans.
- License/compliance checks.
- Package verification and smoke tests.
- SBOM/provenance generation.
- Signature or policy verification.

Define required checks in release policy. If a job is skipped conditionally, never interpret it as passed. If tests are retried, record the initial failure and retry status. If the pipeline includes manual approval, store approval records via the CI/release system.

### 12.1. Build Success Is Different from Test Success

A `build` or `package` command can succeed even when tests are skipped via flags or profiles. The release record must know whether tests actually ran.

Maven example:

```bash
./mvnw clean verify
```

typically runs the lifecycle through `verify`, including configured testing phases. Conversely:

```bash
./mvnw -DskipTests package
```

can skip test execution. An artifact produced by the second command must not be recorded as if all tests passed.

With Gradle, `./gradlew build` normally depends on `check` and configured test tasks, yet build scripts can alter those relationships. Inspect the task graph and test reports rather than relying solely on task names.

## 13. Release Record and Traceability Example

Suppose production is running:

```text
com.example.orders:order-service:1.4.0
```

When investigating a bug, operators need to determine:

1. What digest does the running JAR have?
2. Which repository artifact corresponds to that digest?
3. From which commit SHA was the artifact built?
4. Does tag `v1.4.0` point to that commit?
5. Which CI run created the artifact?
6. Did required checks pass?
7. Which JDK, Gradle/Maven, and dependency materials were used?

Traceability chain:

```mermaid
flowchart TD
    A["Running JAR"] --> B["Compute/read SHA-256"]
    B --> C["Look up artifact release record"]
    C --> D["Coordinates and repository location"]
    C --> E["Provenance / attestation"]
    E --> F["Source commit and tag"]
    E --> G["CI workflow, run, and builder"]
    G --> H["Required checks and test results"]
```

If an artifact lacks a digest or provenance, you may have to fall back on CI logs, manifests, and repository metadata. Those remain useful, though they provide weaker verification and may be insufficient if logs have expired or artifacts were overwritten.

## 14. Avoiding Version, Tag, and CI Linking Mistakes

### 14.1. Tag Points to a Different Commit Than the Build Commit

Causes may include checking out the wrong ref, a moved tag, a shallow clone missing tags, or the pipeline using a commit variable that does not match the checkout.

Solution: fetch required tags, resolve the tag to a commit, compare with `HEAD`, record the full SHA, and protect release tags.

### 14.2. Artifact Version Does Not Match the Tag

Causes may include old hard-coded versions in POM/Gradle, incorrect prefix stripping in the pipeline, or submodules having separate versions.

Solution: define one rule for converting tags to versions, validate before building, and inspect coordinates in the POM/artifact after publishing.

### 14.3. Green CI Status Yet Artifact Built by a Different Run

Causes may include the publish job downloading an artifact from a previous run, picking artifacts by generic names, or rebuilding from a branch rather than the exact commit.

Solution: pass artifacts between jobs by explicit ID/digest, verify commit and digest prior to publishing, and avoid looking up artifacts solely by non-unique names.

### 14.4. Same Coordinates Yet Artifact Contents Changed

Causes may include the repository allowing release version overwrites, snapshots being updated, or the pipeline rebuilding the same version with different inputs.

Solution: keep release versions immutable, never reuse GAV for different contents, record digests, and promote identical artifact bytes.

### 14.5. Build Metadata Records `unknown`

Causes may include local builds lacking CI variables or pipelines failing to pass required properties.

Solution: allow defaults for local development if needed, yet require the release pipeline to verify valid commit/tag/run ID values before publishing.

### 14.6. Tag Exists Without Required Checks

A tag push can trigger a release workflow before all required checks finish, or workflow filters can skip a job.

Solution: make the release job depend on required jobs, verify status explicitly, and publish only after all mandatory gates pass.

## 15. Snapshot, Pre-release, and Release Versions

Not every CI build is an official release.

| Build type | Example version | Tag/ref | Usage |
|---|---|---|---|
| Development | `1.5.0-SNAPSHOT` or internal dev version | Branch/commit | Integration during active development. |
| Pre-release | `1.5.0-rc.1` | Tag `v1.5.0-rc.1` | Candidate testing prior to release. |
| Release | `1.5.0` | Tag `v1.5.0` | Stable artifact, never overwritten. |

Maven snapshots can be republished under the same logical version, with repository metadata distinguishing timestamps/build numbers. Thus snapshots are not immutable artifacts like releases. Gradle can also resolve snapshots or dynamic versions from Maven repositories per metadata and cache policies.

For official releases, use fixed versions and repository policies blocking overwrites. If a post-release bug occurs, create a new version per policy rather than replacing contents under the same coordinates.

## 16. Reproducible Builds and Traceability

**Traceability** answers where an artifact came from. **Reproducible builds** aim to ensure rebuilding from the same source and controlled inputs produces byte-identical outputs.

The two goals are related yet not synonymous:

| Goal | Evidence/Mechanism |
|---|---|
| Source traceability | Commit SHA, repository URL, tag/ref. |
| CI traceability | Workflow/run ID, builder identity, logs, and required checks. |
| Artifact identity | SHA-256 digest. |
| Authenticity | Verified signature or attestation. |
| Reproducibility | Toolchain, dependency versions, build parameters, and deterministic outputs. |

An artifact can have strong traceability yet fail to reproduce byte-for-byte if archives contain timestamps or unstable environment data. Conversely, two builds may produce identical digests, yet without saved commit and CI provenance it remains hard to determine creation history.

To improve reproducibility:

- Use Gradle Wrapper or Maven Wrapper.
- Lock JDK/toolchain and plugin versions.
- Use fixed dependency versions or appropriate locking/constraints.
- Avoid dynamic versions in release builds.
- Control locale, timezone, and encoding.
- Avoid embedding current timestamps or absolute paths in archives unless needed.
- Record build parameters and dependency materials.
- Use archive configurations supporting reproducible timestamps/entry ordering when byte-for-byte reproducibility is needed.

## 17. Inspecting Artifacts After Building and Publishing

After CI builds the artifact, inspect embedded metadata:

```bash
unzip -p order-service-1.4.0.jar META-INF/MANIFEST.MF
```

Confirm:

- `Implementation-Version` matches the release version.
- `Build-Revision` is the exact full commit SHA.
- `Build-Tag` matches the release tag.
- `Build-CI-Run` points to the run that created the artifact.
- No secrets or sensitive data appear in manifests/resources.

Compute digest:

```bash
sha256sum order-service-1.4.0.jar
```

After publishing, re-download the exact artifact from the repository and compare digests. If digests differ, halt promotion/release and investigate the cause.

Do not inspect only the local file before publishing. Verify that the artifact actually stored in the repository holds the exact contents tested by CI.

## 18. Maven and Gradle: SCM Metadata and Release Process

### 18.1. Gradle

Gradle `maven-publish` creates publications from components and uses `group`, `name`/`artifactId`, and `version`. Build scripts can embed commit/tag/CI metadata into manifests or generated resources. Publications should be created after build and verification tasks finish.

Example release invocation:

```bash
./gradlew clean build publish -PreleaseVersion=1.4.0
```

In real pipelines, `releaseVersion` must be verified against the tag; publish credentials are supplied via secret stores; artifact digests and provenance are generated/stored post-build.

### 18.2. Maven

Maven POM declares GAV and SCM metadata. `maven-jar-plugin` can add manifest entries; `maven-deploy-plugin` or the `deploy` lifecycle publishes artifacts per `distributionManagement`.

Example:

```bash
./mvnw -Drevision=1.4.0 \
       -Dscm.revision="$GIT_COMMIT" \
       -Drelease.tag="$GIT_TAG" \
       -Dci.run.id="$CI_RUN_ID" \
       clean verify deploy
```

The command is illustrative; projects must configure CI-friendly versions, manifest properties, and distribution repositories accordingly. For releases, separate verification and publishing per policy to guarantee deploy occurs only when required checks pass.

## 19. Example Release Record

A YAML release record might look like this:

```yaml
artifact:
  group: com.example.orders
  name: order-service
  version: 1.4.0
  file: order-service-1.4.0.jar
  sha256: "<sha256-digest>"
source:
  repository: https://git.example.com/orders/order-service
  commit: "a1b2c3d4e5f6..."
  tag: v1.4.0
ci:
  provider: github-actions
  workflow: release.yml
  runId: "8421"
  attempt: 1
  result: success
  runUrl: https://github.example.com/example/orders/actions/runs/8421
build:
  java: 21
  gradle: 8.x
  requiredChecks:
    unitTests: success
    integrationTests: success
    dependencyScan: success
```

This is an illustrative schema, not a mandatory standard format. Choose a format compatible with your organization's release registry/provenance tooling. The digest value must be the actual artifact digest; URLs must point to the real CI server; never store tokens, passwords, or secrets.

## 20. Workflow for Tracing a Production Incident Back to a Commit

Suppose production logs report the application is running `order-service:1.4.0` and operators have the actual JAR file.

1. Compute the SHA-256 of the running JAR or retrieve the digest from deployment metadata.
2. Locate the artifact in the repository by coordinates and verify the digest matches.
3. Read the manifest for commit SHA, tag, and CI run as initial clues.
4. Locate provenance/attestation bound to the digest and verify signatures/trust policy.
5. Open the commit SHA in the source repository; check whether the release tag points to that commit.
6. Open the CI run and verify the workflow, attempt, runner/toolchain, and required checks.
7. If reproduction is needed, check out that exact commit, using the wrapper/toolchain and dependency inputs recorded in the release record.
8. Compare the reproduced build's artifact digest against the released digest if reproducibility is required.

If the manifest says commit A while provenance binds the digest to commit B, do not pick one intuitively. Halt promotion/investigate, and verify the artifact digest, CI run, and actual source checkout.

## 21. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Tag `v1.4.0` points to a different commit than JAR metadata | Tag was moved or pipeline checked out the wrong ref. | Resolve tag to commit, compare with `HEAD`, protect tags, and record SHA. |
| Artifact version differs from tag | Hard-coded version or wrong tag prefix stripping rule. | Validate tag pattern and compare with project version before publishing. |
| Manifest says `unknown` in release | CI did not pass variables/properties or build script failed to read them. | Check env mapping and fail release if mandatory metadata is missing. |
| CI is green yet release record lacks tests | Gates were skipped or pipeline checked only the build job. | Declare required checks and record results of each job/test suite. |
| Repository artifact has a different digest than CI file | Wrong artifact published, overwritten, or modified post-digest. | Compute digest at the right time, re-download after publish, and compare prior to promotion. |
| Same GAV yet contents changed | Repository allows release overwrites or pipeline rebuilt same version. | Enable immutable release policy and issue a new version when contents change. |
| Tag not found in CI | Shallow checkout failed to fetch tags or wrong ref. | Fetch required tags/history and check `GITHUB_REF`/corresponding ref. |
| CI run URL does not identify exact build | Stored only run number without repository/workflow/attempt. | Record provider, repository, workflow, run ID, attempt, and URL. |
| Rebuild produces a different digest | Different toolchain, dependencies, timestamps, or environment. | Control inputs, wrapper, JDK, dependency locking, and archive reproducibility. |
| Signed tag yet artifact cannot be verified | Tag signature verifies only the tag object, not the artifact. | Sign artifacts or provenance/attestations per separate policy. |

## 22. Design Principles for Release Traceability

1. **Use explicit versions.** Artifact versions are a contract with consumers; never infer them solely from branch names.
2. **Record full commit SHAs.** Branch and tag names do not substitute for source revisions.
3. **Protect release tags.** Disallow moving published tags via repository policy.
4. **Verify tag matches checkout.** Resolve tag to commit and compare with `HEAD` before building.
5. **Attach full CI run identity.** Store workflow, run ID, attempt, repository, and URL.
6. **Publish only after required checks.** Distinguish build success, test success, and skipped checks.
7. **Compute digests per artifact.** Digests must bind to the exact published files.
8. **Publish immutable artifacts.** Never reuse release coordinates for different contents.
9. **Promote identical bytes.** Never rebuild a new version per environment if the goal is to promote the verified artifact.
10. **Store provenance.** Bind source, builder, materials, and artifact digest; verify signatures where needed.
11. **Never leak secrets.** Manifests, release records, and provenance must contain only non-sensitive metadata.
12. **Retain records long-term.** Do not rely solely on short-retention CI logs.

## 23. Hands-On Practice: Linking a Release to Commit and CI

In a Java project using Gradle Wrapper or Maven Wrapper, set up a test workflow:

1. Select a specific source commit and confirm the working tree is clean.
2. Create a test annotated tag matching a version, e.g., `v0.1.0-rc.1`.
3. Resolve the tag to a commit with `git rev-parse 'v0.1.0-rc.1^{commit}'` and compare against `HEAD`.
4. Pass the full commit SHA and tag name into the build as environment variables or Maven properties.
5. Configure the manifest to record artifact version, commit SHA, tag, and CI run identity.
6. Run the wrapper with required verification tasks/phases.
7. Confirm test reports and required CI jobs have expected statuses.
8. Build the artifacts and compute SHA-256 for every released file.
9. Publish to a test repository with an appropriate versioning policy.
10. Re-download the artifact from the repository and compare digests.
11. Store a release record linking GAV, commit, tag, CI run, outcome, and digest.
12. Practice tracing from the JAR back to the commit and CI run.

After practicing, answer for yourself:

- How does an artifact version differ from a Git tag?
- Why is a full commit SHA more reliable than a branch name?
- Why must tags be protected after release?
- How do you verify that the tag being built points to `HEAD`?
- Which fields do CI run ID and CI status require for traceability?
- Why does build success not guarantee all tests passed?
- What does a digest verify, and what does it not verify?
- Is a manifest enough to prove source provenance?
- Why promote identical artifact bytes rather than rebuilding per environment?
- How do SBOM, provenance, and attestation complement one another?

## 24. Conclusion

Artifact version, Git commit, tag, and CI run are distinct identifiers that must be linked within the release workflow. Version identifies the module consumers use; commit SHA pinpoints the exact source revision; tag marks the release milestone; CI run records the builder and verification steps. The artifact digest ties all of that information to the exact released byte contents.

Verify that the tag points to the checked-out commit, confirm the version matches the tag, embed commit and CI metadata into artifacts, record required check results, compute digests, and publish immutable releases. For supply-chain security requirements, generate verified provenance/attestations bound to the digest. When these relationships are fully preserved, teams can trace a production artifact back to its source, tag, and CI run clearly and verifiably.
