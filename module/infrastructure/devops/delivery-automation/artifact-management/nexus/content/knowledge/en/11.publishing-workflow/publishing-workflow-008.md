# Linking Artifacts to Source Commits and Build Runs

## 1. Objective and the Traceability Problem

When Nexus Repository manages artifacts in a CI/CD pipeline, operations teams must be able to answer a critical question: **which source commit and which build run produced the JAR, npm package, or Docker image currently deployed?** Knowing a version string like `1.4.0` is insufficient to prove binary origin.

Within the Sonatype Nexus Repository operations module, hosted repositories receive organization-published artifacts while proxies and groups serve developer/CI downloads. This lesson in the **Publishing Workflow** chapter focuses on maintaining an unbroken link across **source code → build → artifact → Nexus → deployment**.

After this lesson, you will be able to:

1. Distinguish Git commits, Git tags, CI run IDs, run attempts, package versions, and checksums/digests.
2. Design a provenance record (build record) for every published artifact.
3. Embed source revisions into POM/JAR, npm packages, or Docker images when appropriate.
4. Reconcile Nexus data against build records and verify bytes by hash.
5. Distinguish self-asserted metadata from SBOMs, signatures, and provenance attestations.
6. Investigate cases of identical versions with differing bytes, reruns, and repointed tags.

> **Core takeaway:** A traceable release needs at least **source repository + full commit ID + CI run/attempt + artifact identity + digest of published bytes**. Nexus stores artifacts, but that link does not appear automatically simply because a package carries a version.

## 2. Identifiers That Cannot Substitute for One Another

| Information | Question it answers | Illustrative example | Limitation |
|---|---|---|---|
| Source repository | Where the code lives | `https://git.example.org/platform/billing` | Does not identify source revision |
| Git commit ID | Exact source snapshot | Full SHA from `git rev-parse HEAD` | Does not identify build environment/inputs |
| Git ref/tag | Branch/tag referencing source | `refs/tags/v1.4.0` | Refs can move unless protected |
| CI run ID + attempt | Specific pipeline execution | `run 84271 / attempt 2` | One run can produce multiple outputs |
| Artifact GAV/name/version | Package consumers request | `com.acme:billing-sdk:1.4.0` | Not always immutable if redeploys are permitted |
| Digest | Exact bytes/manifest | `sha256:<hash>` | Does not inherently prove who built it |
| Release approval | Who approved and under which policy | Gate/ticket ID | Needs evidence linking to the exact digest |

Relationships are **not 1–1**:

- One Git commit can be built multiple times across different runners.
- One CI run can produce POM, JAR, sources JAR, npm tarball, SBOM, and multiple Docker images.
- One Maven or npm version can contain multiple assets, each with its own bytes and checksum.
- One Docker tag can point to different digests over time if the registry permits updates.
- Two builds of the same commit can yield different bytes if dependencies, timestamps, toolchains, or environments change.

### 2.1. Traceability Diagram

~~~mermaid
flowchart TD
  SRC["Source repo + full commit SHA"] --> RUN["CI workflow + run ID + attempt"]
  RUN --> BUILD["Build, tests, policy gates"]
  BUILD --> M["Maven POM / JAR"]
  BUILD --> N["npm tarball"]
  BUILD --> D["Docker OCI manifest / index"]
  M --> H["Content digest per output"]
  N --> H
  D --> H
  H --> NX["Nexus hosted: repository + path + digest"]
  SRC --> REC["Release build record"]
  RUN --> REC
  NX --> REC
  REC --> CD["CD reconciles then deploys"]
~~~

Arrows represent evidence **CI must capture**; Nexus does not automatically collect all source/run metadata on its own.

## 3. Minimum Data Standard for a Build Record

A traceability record must support lookups **from artifact back to source** and **from a build run forward to all generated artifacts**.

| Group | Recommended fields | Purpose |
|---|---|---|
| Source | `repositoryUrl`, `commit`, `ref`, `dirty` | Identify checked-out source |
| CI | `system`, `project`, `workflow`, `runId`, `attempt`, `runUrl` | Locate logs and build configuration |
| Artifact | `format`, `hostedRepository`, `coordinate`, `path`, `downloadUrl` | Locate artifact in Nexus |
| Integrity | `sha256` or registry manifest digest | Verify bytes |
| Input/build | Toolchain, lockfile digest, dependency/base-image digests | Aid reproducibility |
| Governance | Checks, approvals, publish timestamp, publisher | Control releases |
| Links | SBOM, attestation, signatures, release ticket | Supply-chain investigation |

### 3.1. Example Manifest Linking a Maven JAR

This is an **illustrative internal schema**, neither a JSON structure Nexus generates nor an SLSA attestation:

~~~json
{
  "schema": "https://example.org/build-record/v1",
  "source": {
    "repositoryUrl": "https://git.example.org/platform/billing-sdk",
    "commit": "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
    "ref": "refs/tags/v1.4.0",
    "dirty": false
  },
  "ci": {
    "system": "example-ci",
    "workflow": "release-billing-sdk",
    "runId": "84271",
    "attempt": 2,
    "runUrl": "https://ci.example.org/builds/84271/attempts/2"
  },
  "artifact": {
    "format": "maven2",
    "repository": "maven-releases",
    "coordinate": "com.acme.billing:billing-sdk:1.4.0",
    "path": "com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar",
    "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  },
  "verification": {
    "tests": "passed",
    "publishedArtifactDigest": "matched"
  }
}
~~~

All SHAs and host/run values here are **synthetic placeholders**. A string of `a`s is not a real JAR hash. Real builds must extract the SHA from checkout and compute digests on **final outputs**. If a release produces four assets, record all four outputs or four records referencing the same run and commit.

### 3.2. Using Sufficiently Specific Identification Keys

For Maven:

~~~text
format + nexus repository + groupId + artifactId + version + asset path + sha256
~~~

For npm:

~~~text
registry + package name + version + tarball URL + integrity/digest
~~~

For Docker:

~~~text
registry + image path + manifest/index digest
~~~

Using only `billing-sdk` or version `1.4.0` can match multiple binaries across multiple repositories. For multi-platform Docker images, distinguish the **index/manifest list** digest from each **platform manifest** digest.

## 4. Capturing the Exact Commit from Checked-Out Source

On a runner with an actual Git checkout:

~~~bash
git rev-parse --verify HEAD
git status --porcelain
git remote get-url origin
~~~

- `git rev-parse HEAD` outputs the full commit ID of the checked-out tree.
- `git status --porcelain` detects tracked/untracked changes that could taint the build.
- `git remote get-url origin` returns the current remote, though you must normalize the URL and avoid accidentally logging embedded credentials.

**Never infer the commit from a branch name post-publish**: branches move forward. For tag-based releases, verify the tag is protected, points to the right commit, and the job checked out that exact commit.

**Pull request workflows:** some CI systems build a synthetic merge commit. Always store the actual checked-out SHA rather than assuming the event SHA equals the contributor branch SHA. With submodules, record each submodule commit. If builds include generated files or dynamic external dependencies, record extra inputs to explain differences across builds of the same commit.

### 4.1. Distinguishing CI Run and Attempt

For example, GitHub Actions exposes:

~~~text
GITHUB_REPOSITORY  -> workflow repository
GITHUB_SHA         -> event SHA
GITHUB_REF         -> event ref
GITHUB_RUN_ID      -> run ID
GITHUB_RUN_ATTEMPT -> execution/re-run attempt number
GITHUB_SERVER_URL  -> instance URL
~~~

GitHub documents that workflow reruns reuse the original event's `GITHUB_SHA` and `GITHUB_REF`, yet `attempt` increments and environments/build outputs can still differ. For GitLab/Jenkins, map equivalent variables to your common schema; do not assume identical variable names across systems.

A clear build key:

~~~text
<ci-system>/<ci-project>/<workflow>/<run-id>/<attempt>/<output-id>
~~~

Include `output-id` when a build matrix generates multiple images or JARs in a single run.

## 5. Binding Digests to Final Bytes

### 5.1. Maven/npm or File-Based Assets

On Linux:

~~~bash
sha256sum target/billing-sdk-1.4.0.jar
sha256sum pom.xml
sha256sum dist/billing-client-1.4.0.tgz
~~~

Filenames are examples; compute only when the files exist. File SHA-256 **differs** from Git commit SHA. A JAR's hash does not cover a separate POM file for that version; therefore, for strict Maven releases, record digests for **both POM and JAR**, plus any attached published assets.

### 5.2. Where to Compute Digests in the Pipeline

1. Check out fixed commit and verify source cleanliness.
2. Resolve dependencies per policy, build, and test.
3. Package the complete output.
4. Compute digests **before upload**, on the exact files to be uploaded.
5. Publish to Nexus hosted.
6. Query/re-download outputs from Nexus and compare digests.
7. Mark `verified` only after byte equality and required checks pass.

If a pipeline **repackages** between hashing and publishing, the initial hash is invalidated. An upload returning `200/201` also never replaces checking artifact paths and file checksums on hosted.

### 5.3. Does SHA-256 Prove Origin?

No. SHA-256 binds only to **byte content**. Anyone can hash a forged file. To prove which CI system built from which commit, you need records from a **trusted builder** and optionally signatures/attestations with verification policies.

## 6. Maven: Recording SCM in the POM, Commit in the JAR When Needed

### 6.1. Declaring Source in the POM

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.billing</groupId>
  <artifactId>billing-sdk</artifactId>
  <version>1.4.0</version>

  <scm>
    <connection>scm:git:https://git.example.org/platform/billing-sdk.git</connection>
    <url>https://git.example.org/platform/billing-sdk</url>
    <tag>v1.4.0</tag>
  </scm>
</project>
~~~

`scm.url`/`scm.connection` help users find the source repository, while `scm.tag` notes the release ref. **This is self-declared metadata**, not proof the JAR was built from that tag. Build records must still capture the full commit SHA and digests.

### 6.2. Embedding Revisions in the JAR Manifest

If operators want to inspect metadata right inside the JAR, Maven JAR Plugin can read CI-provided environment variables:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-jar-plugin</artifactId>
      <version>3.4.2</version>
      <configuration>
        <archive>
          <manifestEntries>
            <Build-Commit>${env.BUILD_COMMIT}</Build-Commit>
            <Build-Run>${env.BUILD_RUN_ID}</Build-Run>
          </manifestEntries>
        </archive>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

Example verification:

~~~bash
unzip -p target/billing-sdk-1.4.0.jar META-INF/MANIFEST.MF
sha256sum target/billing-sdk-1.4.0.jar
~~~

Use `BUILD_COMMIT` and `BUILD_RUN_ID` only after verifying they are non-empty and originate from a trusted job. Embedding **run IDs/timestamps inside bytes** makes two builds of the same commit produce different binaries; for reproducible builds, embed only stable revisions and store run IDs in records **outside** the JAR.

### 6.3. Remember to Verify Individual Assets

One `mvn deploy` can publish POM, JAR, sources, Javadoc, checksums, and metadata across multiple HTTP requests. Record digests for each key versioned file. `maven-metadata.xml` changes whenever other versions are published, so never treat it as exclusive immutable bytes of a single release.

## 7. Gradle: Putting Revisions in `MavenPublication`

With `maven-publish`, a Gradle project can publish source URL/tag in POM metadata:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.billing"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                scm {
                    url.set("https://git.example.org/platform/billing-sdk")
                    tag.set("v1.4.0")
                }
            }
        }
    }
}
~~~

You can add `Build-Commit` to the JAR manifest via Java task config, ensuring the value is resolved at build time and tracked by Gradle as an **input** to avoid broken caching/up-to-date checks. Another simple approach is omitting run IDs from the JAR and using an independent build record storing GAV, POM/JAR SHA-256, and CI run.

**Note:** `mavenJava` is the Gradle publication name, not an identifier replacing the Nexus hosted repository or artifact GAV.

## 8. npm: Package Version and Tarball

`package.json` can describe the source repository:

~~~json
{
  "name": "@acme/billing-client",
  "version": "1.4.0",
  "repository": {
    "type": "git",
    "url": "git+https://git.example.org/platform/billing-client.git"
  }
}
~~~

However, `repository` does not identify the commit of a specific publish. Pipelines must record:

~~~text
source commit + CI run/attempt
+ npm registry hosted URL
+ package name/version
+ tarball digest/integrity
~~~

To inspect what a package will contain:

~~~bash
npm ci
npm test
npm pack --dry-run
npm pack
~~~

Once the actual tarball is generated, compute SHA-256. If `npm publish` **repacks a modified workspace**, the uploaded tarball can differ from the earlier file; publish the exact verified bytes or re-download the tarball from hosted to reconcile.

`npm publish --provenance` and trusted publishing/OIDC are documented by npm for ecosystems with specific registry support. **Do not assume Nexus npm hosted provides the exact same built-in feature.** For internal Nexus, use external build records/attestations unless a supported mechanism is verified.

## 9. Docker/OCI: OCI Revision Labels and Image Digests

OCI defines standard labels/annotations aiding source traceability:

- `org.opencontainers.image.source`: source URL.
- `org.opencontainers.image.revision`: source revision.
- `org.opencontainers.image.version`: logical version.
- `org.opencontainers.image.created`: build date/time.

Example Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
ARG SOURCE_COMMIT
ARG APP_VERSION
LABEL org.opencontainers.image.source="https://git.example.org/platform/billing"
LABEL org.opencontainers.image.revision="${SOURCE_COMMIT}"
LABEL org.opencontainers.image.version="${APP_VERSION}"
COPY build/libs/billing-app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Illustrative commands for a properly configured Docker hosted connector:

~~~bash
SOURCE_COMMIT="$(git rev-parse HEAD)"
docker build \
  --build-arg SOURCE_COMMIT="$SOURCE_COMMIT" \
  --build-arg APP_VERSION="1.4.0" \
  -t registry.example.org:5001/team/billing:1.4.0 .
docker push registry.example.org:5001/team/billing:1.4.0
~~~

`registry.example.org:5001` is a sample address, not a default connector. In production, pin base images by digest to prevent `FROM` tags from changing silently.

Post-push, obtain the **manifest/index digest from the registry** using appropriate tooling (such as `docker buildx imagetools inspect`). Store the digest in the record and deploy via:

~~~text
registry.example.org:5001/team/billing@sha256:<manifest-or-index-digest>
~~~

Docker **tags can be repointed**, whereas digests identify specific manifests/indexes. For multi-platform images, record the digest type and required platforms. **A revision label is not a signature**: anyone with build/push rights can write an arbitrary fake SHA into image labels.

## 10. Finding Artifacts in Nexus and Reconciling Build Records

Nexus supports **Browse/Search**, plus REST APIs for **Components** and **Assets**. Useful reconciliation fields:

~~~text
repository, format, group/name/version,
asset path, download URL, checksum (if returned by API)
~~~

Common read endpoints:

~~~http
GET /service/rest/v1/search?repository=maven-releases
GET /service/rest/v1/components?repository=maven-releases
GET /service/rest/v1/assets?repository=maven-releases
GET /service/rest/v1/components/{id}
GET /service/rest/v1/assets/{id}
~~~

Listings may paginate via `continuationToken`: never conclude all items were listed after reading only the first page. For Maven, filter by exact **hosted repository** and `asset.path`; groups may serve from another hosted or proxy member. For Docker, fetch the manifest digest from the registry to reconcile images.

**Abbreviated** JSON asset example showing illustrative fields only:

~~~json
{
  "repository": "maven-releases",
  "format": "maven2",
  "path": "com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar",
  "downloadUrl": "https://nexus.example.org/repository/maven-releases/com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar",
  "checksum": {
    "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  }
}
~~~

Not every version/API exposes SHA-256. If the API lacks the hash algorithm you need, download bytes from Nexus and hash them with a trusted tool—never attempt to derive SHA-256 from SHA-1 or filenames.

### 10.1. Nexus Tagging Is a Licensed Feature

Sonatype offers **Tagging** in certain licensed editions to attach tags to **components**, grouping artifacts from a CI run or release train.

Example tag naming convention:

~~~text
billing-build-84271
~~~

Tagging has an API and requires appropriate `nx-tags` privileges. **Tags attach to components, not individual assets**, so they do not prove per-file hashes. Do not assume Nexus Community includes this feature. Without Tagging, CI can still store build records in a release catalog or protected CI artifact store.

## 11. Where to Store Build Records and How Much to Trust Them

| Storage approach | Advantages | Limitations |
|---|---|---|
| Version/tag or commit in artifact name | Easy lookup | Does not prove binary content or CI run |
| POM SCM, JAR manifest, OCI revision label | Readable directly on the package | Self-declared; easily forged or mis-set |
| Nexus Tagging (when licensed) | Groups multiple components per build | Unsigned metadata; not per-asset |
| JSON record in CI/release catalog | Connects source/run/output/digest | Needs tamper/delete protection, backups, and retention |
| SBOM bound to digest | Software composition visibility | Does not prove source build origin |
| Signed provenance/attestation | Verifiable claims on builder/inputs/outputs | Requires trusted builders, signing, policies, and storage |

Workflows should track explicit states:

| State | Meaning |
|---|---|
| `candidate` | Build/tests done; local digest computed |
| `published` | Artifact uploaded to Nexus |
| `verified` | Read back from Nexus; bytes confirmed matching |
| `released` | Approval/policy gates passed; CD authorized to consume |
| `partial/failed` | Partial upload/verification failed or blocked |

**Never mark `released` merely because one POM file was uploaded.** A Maven publication can span POM, JAR, sources/Javadoc, and metadata; uploads can fail mid-way.

Build records should be writable only by trusted CI/publishers, retained long enough for rollback/audits, and free of secrets/tokens/private keys. For tamper resistance, use cryptographic signing/attestations or immutable storage policies.

## 12. SBOM and Build Provenance Are Not the Same Thing

Under SLSA, provenance is verifiable information about **where, when, how, and by which builder** an artifact was created. In an in-toto statement, subject digests bind claims to specific output bytes.

Common conceptual fields:

- `subject`: artifact name and digest.
- `predicateType`: `https://slsa.dev/provenance/v1` when using SLSA v1 schema.
- `buildDefinition`: build type, parameters, and resolved inputs.
- `runDetails.builder.id`: builder identity.
- `runDetails.metadata.invocationId`: execution ID if supplied.

**A self-written JSON build record does not automatically constitute a valid SLSA attestation.** For trustworthy attestation, the builder must be hardened/controlled, statements must satisfy the schema and be signed/issued by a trusted identity, and consumers must verify signatures and policies.

| Evidence | Verifies | Cannot prove alone |
|---|---|---|
| SHA-256 | Do bytes match? | Who built it |
| SBOM | Software components/dependencies | Source commit and run |
| GAV/version | Package requested by consumer | Bytes were never overwritten |
| Build record | Links source, run, digest, approvals | Tamper resistance without protection |
| Verified attestation | What inputs/workflow/outputs the builder declared | Code is completely vulnerability-free |

Sonatype Lifecycle and Repository Firewall help assess dependency risk in separate workflows; they do not replace tracing output commits and build runs.

## 13. Verified Publishing Workflow

~~~mermaid
sequenceDiagram
  autonumber
  participant Git as Git Repository
  participant CI as CI Pipeline
  participant NX as Nexus Hosted
  participant REC as Release Catalog
  participant CD as CD/Consumer
  CI->>Git: Check out full commit
  CI->>CI: Build, tests, policy gates
  CI->>CI: Package + compute digest per output
  CI->>NX: Publish to hosted
  NX-->>CI: Upload response
  CI->>NX: Download/inspect and verify digest
  NX-->>CI: Bytes/digest to verify
  CI->>REC: Write verified record + approvals
  CD->>REC: Fetch approved release
  REC-->>CD: Reference + digest
  CD->>NX: Resolve/pull exact artifact
  CD->>CD: Verify integrity then deploy
~~~

A short Bash snippet to capture initial evidence (Linux lab runner, CI variables pre-populated):

~~~bash
set -euo pipefail
SOURCE_COMMIT="$(git rev-parse --verify HEAD)"
test -n "$SOURCE_COMMIT"
test -n "$CI_RUN_ID"
test -n "$CI_RUN_ATTEMPT"

# Check clean workspace BEFORE building.
if [ -n "$(git status --porcelain)" ]; then
  echo "Workspace is not clean" >&2
  exit 1
fi

mvn -B -ntp clean verify
FILE="target/billing-sdk-1.4.0.jar"
test -f "$FILE"
sha256sum "$FILE"
printf 'source=%s run=%s attempt=%s\n' \
  "$SOURCE_COMMIT" "$CI_RUN_ID" "$CI_RUN_ATTEMPT"
~~~

This only captures evidence; **it has not published yet**. If publishing runs on a separate runner, transfer the exact built/tested file via an artifact store and verify its digest before uploading. Never rebuild from the same commit and assume identical binaries.

**Two-way traceability:**

- From deployment → running digest → Nexus asset → build record → CI run/attempt → commit.
- From commit → all build runs/attempts → output digests → releases → deployed environments.

## 14. Investigating Broken or Inconsistent Links

| Symptom | Causes to inspect | Evidence |
|---|---|---|
| Same GAV, different SHA-256 | Redeploy, multiple hosted repos, group order, proxy cache | Repository/path/digest and publish history |
| Same source SHA, different JAR | JDK/build tools, timestamps, dynamic deps, runner | Run attempt, input digests, toolchain |
| Nexus has file, record stuck at `published` | Verify/record job failed | CI stage logs, Nexus checksum |
| Record `verified`, file missing | Cleanup/retention, permission error, wrong path | Asset API, cleanup history, backups |
| Approved Docker tag changed digest | Tag retargeted or different platform/index | Registry digest, CD image reference |
| npm tarball differs from `npm pack` | Repacked from altered workspace, wrong package | Re-downloaded tarball and hash |
| POM SCM valid, JAR origin unclear | Self-declared metadata proves nothing about build | Trusted CI run and binary digest |
| Nexus Tagging API missing | Edition/license or `nx-tags` privilege | Version, entitlement, REST docs |

### 14.1. Procedure When Same Version Has Differing Bytes

1. Record both URLs, repositories, GAVs, and checksums; **do not clear caches immediately**.
2. Identify which hosted/proxy member served each request.
3. Look up build records by **digest**, not just by version.
4. Compare full commits, CI runs and attempts, toolchains, and publish timestamps.
5. If the approved build cannot be confirmed, pause promotion.
6. Remediate with a new version per policy; avoid silently overwriting releases already consumed.

### 14.2. Rerunning Same Commit Produces Different Binaries

Even when a CI rerun uses the exact same source SHA, bytes can change due to JAR/ZIP timestamps, dynamic dependencies, base image tags, toolchains, locales, or embedded build run IDs. A digest difference is **not automatically an attack**, but is a signal requiring investigation and re-evaluation before release.

### 14.3. Docker Tag Repointed

If the record approved digest A while CD pulls a tag returning digest B, inspect tag history/push permissions, platforms, and manifests/indexes. Pin images by digest, lock down sources/registries, and add digest verification into CD gates.

## 15. Policies to Maintain an Unbroken Traceability Chain

- Maven/npm releases should enforce immutable versions; separate releases from snapshots.
- Production images should use manifest/index digests rather than standalone tags.
- Only trusted CI pipelines may publish; never grant Nexus admin accounts to routine jobs.
- Protect Git release tags/refs; CI must record the exact checked-out commit.
- Every output gets a digest and a record linking run + attempt.
- Retain policy/test evidence and SBOMs/attestations when required.
- Back up Nexus and the release catalog; align retention with rollback/audit windows.
- Verify bytes post-publish and pre-deployment.

Never treat a hash, tag, commit, or note in a release ticket as complete proof on its own.

## 16. Hands-On Exercise: Tracing a Maven Release Back to Source

**Environment:** Lab Git repo, Nexus `maven-releases` hosted and `maven-public` group, CI with run ID/attempt, and a least-privilege publisher account. Never test overwrites against production artifacts.

### Task A — Collect Source Metadata

1. Check out a commit and record the full SHA.
2. Record source URL, ref, dirty status, and submodule commits (if any).
3. Record CI system, workflow, run ID, attempt, and run URL.
4. Record Maven/JDK versions and required inputs/lockfiles.
5. Run build/tests for the lab library.

### Task B — Publish and Verify

1. Pick an unused GAV and compute hashes for the final POM/JAR.
2. Publish to the exact hosted repo `maven-releases`.
3. Query Nexus Browse/Search or REST Assets API to locate the exact paths.
4. Re-download POM/JAR, compute SHA-256, and reconcile against the record.
5. Mark the record `verified` only when bytes match and evidence is complete.
6. Have a consumer download the same GAV via `maven-public` and verify its checksum.

### Task C — Simulated Scenarios

**Scenario 1:** `run=84271, attempt=1` and `attempt=2` share the same commit yet produce different hashes. List three causes, identify which build was released per the record, and explain how to protect the GAV.

**Scenario 2:** A Maven client downloads `1.4.0` successfully via a group, yet its digest differs from the primary hosted repo. Inspect group member order, caches, permissions, and artifact origins. Never delete/overwrite before gathering evidence.

**Scenario 3:** Docker tag `billing:1.4.0` resolves on a node to a digest differing from the record; propose how to pin digests and validate in CD.

### PASS Criteria

| Criterion | Required outcome |
|---|---|
| Source | Full commit SHA, repository URL, ref |
| Build | CI run ID + attempt, workflow, log URL |
| Output | Hosted repository, artifact path/GAV, or image digest |
| Integrity | SHA-256/digest matches published bytes |
| Policy | Least-privilege publisher, immutable release |
| Verification | Consumer downloads exact artifact; build record `verified` |
| Incident | Explains differences across commit/tag/version/digest |

## 17. Self-Check Questions

1. **Is a commit SHA enough to identify a JAR?** No; byte digests and build runs are needed.
2. **Why record `attempt` alongside run ID?** To distinguish reruns.
3. **Are Docker tags strictly immutable?** No; use digests and protective policies.
4. **Is an SCM tag in a POM a cryptographic signature?** No, only self-declared metadata.
5. **Does Nexus Tagging attach to components or assets?** Components; it is a licensed feature.
6. **Does an SBOM replace provenance?** No; they serve different purposes.
7. **Do two different checksums from the same commit prove an attack?** Insufficient evidence; inspect build inputs first.
8. **When does a record reach `verified`?** After the Nexus artifact's digest is reconciled.
9. **Can one CI run produce multiple outputs?** Yes; record a digest for each output.
10. **What if POM and JAR share the same GAV while the POM changed?** The dependency graph may change; verify the POM too.
11. **What should release catalog retention align with?** Artifact, audit, and rollback requirements.
12. **Where do you start when tracing from production back to source?** Running reference + actual digest, then trace record → run → commit.

## References

- [Sonatype – Component Definitions](https://help.sonatype.com/en/nexus-repository-component-definitions.html): components/assets across formats.
- [Sonatype – API Reference](https://help.sonatype.com/en/api-reference.html) and [Search API](https://help.sonatype.com/en/search-api.html): searching components, assets, pagination.
- [Sonatype – Tagging](https://help.sonatype.com/en/tagging.html) and [Automation](https://help.sonatype.com/en/automation.html): component tagging per entitlement.
- [Apache Maven – SCM URLs](https://maven.apache.org/pom-scm-urls.html): SCM details in POMs.
- [OCI – Image Annotations](https://specs.opencontainers.org/image-spec/annotations/): source, revision, version, created.
- [SLSA – Build Provenance](https://slsa.dev/spec/v1.2/build-provenance): `buildDefinition`, `runDetails`, and subject digest model.
- [GitHub – Re-running workflows](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs): SHA/ref and reruns.
- [npm – Provenance](https://docs.npmjs.com/generating-provenance-statements/) and [Trusted publishing](https://docs.npmjs.com/trusted-publishers/): supported registry scope.

*Hostnames, Maven coordinates, CI runs, commits, and checksum strings in this lesson are illustrative examples. Always align with your Nexus version, edition/license, registry, CI platform, and organizational security/retention policies.*
