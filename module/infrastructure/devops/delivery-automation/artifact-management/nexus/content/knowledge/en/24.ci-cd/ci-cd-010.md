# Storing Traceability Information Between Commits, Pipelines, and Artifacts

> **Chapter:** CI/CD. **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — operating Nexus Repository to manage and distribute artifacts across the build/release chain, including hosted/proxy/group repositories, Maven, npm, Docker registry, retention, access control, CI/CD, backup, and troubleshooting.

## 1. The Problem: An Artifact Must Trace Back to the Build That Created It

A service is deployed to production and encounters an issue. The operations team knows the running image has tag `3.8.2`, yet cannot answer:

- Which commit produced the image?
- Which branch, pull request, or release tag did the commit belong to?
- Which pipeline run built it and who triggered it?
- Which workflow/configuration and builder image version did the build use?
- Which dependencies/SBOM were used?
- Which image digest was scanned, approved, and published?
- Does the artifact in Nexus match the exact bytes deployed, or was it replaced afterward?

A standalone filename or version tag is insufficient to prove these relationships. Tags can move; a single commit can be built multiple times; a single pipeline run can produce multiple artifacts; a release can contain binaries for multiple platforms. To investigate incidents or reproduce releases, an organization needs traceability records connecting identifiers with digests and evidence of clear origin.

Nexus Repository stores, manages, and distributes components/assets. The pipeline is responsible for collecting Git and build information, computing digests, generating manifests/provenance/SBOMs, and publishing them alongside the artifacts. Consumers use those records to verify artifacts prior to deployment.

After this lesson, learners will be able to:

1. Design a traceability chain from Git commits to pipeline runs and artifacts in Nexus.
2. Distinguish names/versions/tags from content identification via digests.
3. Produce build manifests containing source revisions, pipeline identities, builders, dependencies, and artifact inventories.
4. Incorporate provenance/SBOM into release processes and store them alongside releases.
5. Organize paths/coordinates to query artifacts by product, version, platform, and build.
6. Verify that artifacts downloaded from Nexus match the digests built, scanned, and approved.
7. Build dashboards/runbooks for bidirectional investigation starting from either commits or digests.

Hostnames, repositories, and data in this lesson are examples. Substitute your organization's identifiers and policies.

## 2. End-to-End Traceability Model

A release can be represented as a chain of linked entities:

```mermaid
flowchart LR
    G["Git repository + commit SHA"] --> P["Pipeline run ID / attempt"]
    P --> B["Builder + workflow/config + inputs"]
    B --> A["Artifact bytes"]
    A --> D["SHA-256 / OCI digest"]
    B --> V["Provenance + SBOM"]
    D --> V
    D --> N["Nexus component / asset URL"]
    V --> N
    N --> S["Scan + approval record"]
    S --> R["Release / deployment"]
```

Each link must have evidence. A pipeline ID in a manifest is merely pipeline-recorded data; if higher trust is required, provenance must be generated and signed by a trusted build platform/identity, and then consumers verify signatures and digests.

### 2.1. Identifiers Do Not Substitute for One Another

| Identifier | Answers | Limitation |
| --- | --- | --- |
| Git commit SHA | Which source tree was checked out? | Does not indicate whether the pipeline built successfully or which artifacts were produced |
| Branch/tag | What is the development stream or release label? | Mutable; not immutable like a commit SHA |
| Pipeline run ID | Which CI execution? | CI-system-specific; needs instance/project alongside it |
| Job ID / attempt | Which specific job/attempt within the run? | A run can have multiple jobs/attempts |
| Build ID | Organizational build identifier | Requires uniqueness and clear mapping |
| Package coordinates | Package name/group/version/architecture | Does not prove bytes or source revision |
| SHA-256 digest | Which exact byte content? | Does not independently prove who built it or how |
| OCI manifest digest | Which exact image manifest/index? | Tags can point to a different digest |
| Provenance attestation | Where, when, and from what inputs was the artifact built? | Requires verifying signer/identity and predicate |
| SBOM | Which components are inside the artifact? | Does not independently prove build origin or safety |

A build can reuse the same commit yet produce different bytes due to dependencies, timestamps, build environments, or nondeterministic behavior. A commit SHA does not substitute for an artifact digest.

### 2.2. One-to-Many Relationships

Do not design data schemas assuming one commit always produces one artifact:

- One commit can produce Linux, Windows, and macOS binaries, container images, and SBOMs.
- One pipeline run can build multiple services.
- One artifact can be promoted across dev, staging, and production without rebuilding.
- One version can have multiple build attempts; only one attempt is selected as the release.
- One digest can be published to multiple repositories/mirrors, but content must remain identical.

Manifests must contain an `artifacts` list instead of a single filename. Separate release versions from pipeline run IDs and build attempts so history is never lost.

## 3. Standardizing Source and Pipeline Information

### 3.1. Source Identity

Each build must record at least:

| Field | Example | Reason |
| --- | --- | --- |
| Repository URL | `https://git.example.internal/platform/payments-api.git` | Identifies source project |
| Commit SHA | `4d3c2b1...` | Immutable source revision |
| Ref | `refs/tags/v3.8.2` | Release/branch context |
| Branch | `release/3.8` | Branch at build time |
| Pull request/change ID | `PR-1842` | Review/change traceability |
| Dirty state | `false` | Confirms workspace has no uncommitted changes |
| Submodule revisions | Path → commit mapping | Avoids missing secondary sources |

Do not record only a branch or tag. Branches/tags can be moved post-build. The commit SHA is the required value identifying a specific source tree; if submodules or Git LFS are used, record their revisions/object identities per policy.

CI should verify a clean workspace before building. If the pipeline injects files or patches outside Git, explicitly record those inputs in provenance/build manifests.

### 3.2. Pipeline Identity

Record information identifying the execution:

- CI provider and instance base URL.
- Organization/group/project/repository identity.
- Pipeline/workflow run ID.
- Run attempt or retry number.
- Job/stage ID and build job name.
- Trigger source: push, tag, pull request, schedule, or manual.
- Actor/invoker identity if policy permits storing it.
- Started/finished timestamps in UTC.
- Run URL to open logs and execution details.

A standalone numeric run ID can collide across two projects or Git servers. Always combine CI instance + project identity + run ID + attempt.

### 3.3. Builder and Build Configuration

Explicitly record execution environment details affecting output:

- Builder identity, runner image, or container image digest.
- OS, architecture, and toolchain/compiler versions.
- Workflow file path and workflow/config commit.
- Build command/target/profile.
- Relevant build parameters.
- Dependency lockfile revision and dependency resolution result.
- Trusted signing identity if a signing step exists.

Avoid storing secrets, tokens, private keys, or credential values in manifests. If a build parameter holds sensitive data, record only the parameter name or a safe reference instead of the secret value.

## 4. Artifact Identity: Coordinates Combined with Digests

### 4.1. Package Coordinates Describe Logical Location

Nexus stores artifacts by format-specific identities:

| Format | Commonly Used Identity | Example |
| --- | --- | --- |
| Maven | `groupId`, `artifactId`, `version`, `classifier`, `extension` | `com.acme:payments-api:3.8.2:jar` |
| npm | package name and version | `@acme/payments-api@3.8.2` |
| NuGet | package ID and version | `Acme.Payments.Api 3.8.2` |
| PyPI | normalized project name and version | `acme-payments-api 3.8.2` |
| Raw | repository path and filename by convention | `acme/payments-api/3.8.2/linux-x64/app.tar.gz` |
| Docker/OCI | registry/repository and tag | `nexus.example.internal/docker-release/acme/payments-api:3.8.2` |

Coordinates are useful for locating packages, but a version can be republished or a repository configured to allow overwrites. Do not use coordinates as proof of immutable bytes.

### 4.2. Digests Identify Content

Compute SHA-256 for each built file:

```bash
sha256sum dist/payments-api-linux-amd64.tar.gz
sha256sum dist/payments-api-windows-amd64.zip
```

Storage example:

```text
sha256:9d6f...64-hex-characters...a102
```

Digests must be computed on the exact files to be published. If the pipeline compresses, signs, adds metadata, or repacks after hashing, recompute the digest of the final output. Never use a staging directory digest in place of individual artifact digests.

With Docker/OCI, image tags are only mutable references. Capture the manifest or image index digest after pushing and use that digest for deployment/verification:

```bash
docker build -t nexus.example.internal/docker-release/acme/payments-api:3.8.2 .
docker push nexus.example.internal/docker-release/acme/payments-api:3.8.2
docker buildx imagetools inspect nexus.example.internal/docker-release/acme/payments-api:3.8.2
```

The inspect command must return the manifest/index digest of the pushed image. Save the exact digest in the release manifest; for multi-platform images, distinguish the index digest from platform-specific manifest digests.

## 5. Build Manifests Linking Commits, Pipelines, and Artifacts

A manifest is a pipeline-generated metadata file. It can be stored alongside artifacts in a Raw hosted repository or as a separate artifact in the same release. Do not confuse an internal manifest with signed SLSA provenance.

### 5.1. Manifest Example

```json
{
  "schemaVersion": 1,
  "release": {
    "product": "payments-api",
    "version": "3.8.2",
    "channel": "stable"
  },
  "source": {
    "repository": "https://git.example.internal/platform/payments-api.git",
    "commit": "4d3c2b1a9f00112233445566778899aabbccddee",
    "ref": "refs/tags/v3.8.2",
    "branch": "release/3.8",
    "dirty": false
  },
  "pipeline": {
    "provider": "github-actions",
    "instance": "https://github.example.internal",
    "project": "platform/payments-api",
    "runId": "842190",
    "runAttempt": 1,
    "job": "build-release",
    "runUrl": "https://github.example.internal/platform/payments-api/actions/runs/842190",
    "startedAt": "2026-11-30T02:10:00Z",
    "finishedAt": "2026-11-30T02:18:41Z"
  },
  "builder": {
    "image": "registry.example.internal/ci/build-tools@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "os": "linux",
    "architecture": "amd64",
    "toolchain": {
      "go": "1.24.2"
    }
  },
  "artifacts": [
    {
      "name": "payments-api-linux-amd64.tar.gz",
      "format": "raw",
      "repository": "raw-releases",
      "path": "acme/payments-api/stable/3.8.2/linux-amd64/payments-api-linux-amd64.tar.gz",
      "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "sizeBytes": 48219304
    },
    {
      "name": "payments-api-sbom.cdx.json",
      "format": "raw",
      "repository": "raw-releases",
      "path": "acme/payments-api/stable/3.8.2/metadata/payments-api-sbom.cdx.json",
      "sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
      "sizeBytes": 18240
    }
  ],
  "dependencies": {
    "lockfiles": [
      {
        "path": "go.sum",
        "sha256": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"
      }
    ]
  }
}
```

Digests, commits, run IDs, and URLs are examples. Pipelines must substitute real data; placeholder digests are invalid for artifact verification.

### 5.2. Schema Rules

- Version the schema independently of product versions: increment `schemaVersion` when the manifest format changes.
- Use UTC ISO 8601 timestamps; never record local time without a timezone.
- Use strings for IDs that may have leading zeros or special formats.
- Use relative artifact paths with repository ID, or full URLs per policy; avoid session-dependent URLs.
- Record digest algorithms explicitly; never store bare hex strings without knowing the algorithm.
- The `artifacts` list can cover multiple OSes/architectures/classifiers.
- Never embed credentials or secrets in repository URLs, run URLs, or environment dumps.
- A manifest merely describes relationships; if cryptographic proof of origin is needed, sign it or use standard attestations.

## 6. Provenance and SBOM: Additional Evidence of How Artifacts Were Built

### 6.1. Manifests and Provenance Differ

A manifest is data produced by a pipeline or release tooling using an organizational schema. Standards-based provenance is a structured attestation binding a subject digest to a build definition and run details. Trustworthy provenance must be generated by a verifiable build platform/identity and signed or protected under an appropriate trust model.

SLSA Provenance v1 defines:

- `subject`: output artifacts and digests.
- `buildDefinition`: build type, external parameters, and resolved dependencies.
- `runDetails`: builder, run metadata, and useful byproducts.

The goal is for consumers to verify where, when, from which source/dependencies, and by what build process an artifact was created. See [SLSA Build Provenance v1](https://slsa.dev/spec/v1.2/provenance).

### 6.2. Abbreviated Provenance Example

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "payments-api-linux-amd64.tar.gz",
      "digest": {
        "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://ci.example.internal/buildtypes/release/v1",
      "externalParameters": {
        "repository": "https://git.example.internal/platform/payments-api",
        "ref": "refs/tags/v3.8.2"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://git.example.internal/platform/payments-api@refs/tags/v3.8.2",
          "digest": {
            "gitCommit": "4d3c2b1a9f00112233445566778899aabbccddee"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.internal/runners/release-linux-amd64"
      },
      "metadata": {
        "invocationId": "https://ci.example.internal/platform/payments-api/runs/842190/attempts/1",
        "startedOn": "2026-11-30T02:10:00Z",
        "finishedOn": "2026-11-30T02:18:41Z"
      }
    }
  }
}
```

This is an abbreviated example illustrating linkages. Real implementations must fully comply with SLSA/in-toto schemas, predicates, parsing rules, and trust models; do not claim a SLSA Build Level solely because a JSON file resembles the structure.

### 6.3. SBOM

An SBOM describes components/dependencies contained in a product. You can generate SPDX or CycloneDX and record:

- SBOM file and SHA-256.
- Tool/version that generated the SBOM.
- Creation timestamp and build ID.
- Artifact subject described by the SBOM.
- Relationship between SBOM digest and binary/image digest.

SBOMs should be generated from appropriate build outputs/dependency resolutions. An SBOM generated solely from source manifests prior to building does not necessarily reflect final content accurately.

## 7. Organizing Artifacts and Metadata in Nexus

### 7.1. Versioned Paths and Release Bundles

With a Raw hosted repository, you can organize:

```text
raw-releases/
  acme/
    payments-api/
      stable/
        3.8.2/
          linux-amd64/
            payments-api-linux-amd64.tar.gz
          windows-amd64/
            payments-api-windows-amd64.zip
          metadata/
            build-manifest.json
            provenance.intoto.jsonl
            sbom.cdx.json
            checksums.txt
            release-notes.md
```

For Maven/npm/NuGet, packages are published via native clients according to format coordinates. Manifests, SBOMs, and provenance can be stored as Raw files under the same release or as assets/classifiers if supported by the ecosystem and internal convention. Do not assume every format allows uploading arbitrary metadata files into package paths.

### 7.2. Paths Should Not Hold All Metadata

Paths should be stable and readable:

```text
<team>/<product>/<channel>/<version>/<platform>/<filename>
```

Do not cram commit SHAs, pipeline URLs, and dozens of fields into paths. Store those fields inside manifests/provenance; paths serve to locate artifacts. Versioned paths should become immutable once the release is verified.

### 7.3. Nexus APIs and Native Clients

For Raw hosted, files can be uploaded via HTTP PUT:

```bash
curl --fail-with-body --show-error --silent \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --upload-file ./dist/build-manifest.json \
  "https://nexus.example.internal/repository/raw-releases/acme/payments-api/stable/3.8.2/metadata/build-manifest.json"
```

For Maven/npm/NuGet/Docker, use Maven deploy, npm publish, `dotnet nuget push`, or Docker/OCI push per format. Avoid uploading directly to blob stores or writing files outside APIs, as this bypasses metadata, checksums, transactions, and repository management mechanisms.

The Components API can list components by repository and the Assets API can inspect component assets. Exact REST APIs differ by format and version; obtain OpenAPI/Swagger from your instance before automating:

```text
GET /service/rest/v1/components?repository=<repository-name>
GET /service/rest/v1/assets?repository=<repository-name>
GET /service/rest/swagger.json
```

For pagination, follow the `continuationToken` returned by the API. Do not assume a single response contains the entire release history.

## 8. Pipeline: Build, Hash, Publish, Verify, Promote

### 8.1. Recommended Stages

1. Check out a pinned commit; record repository/ref/commit and verify a clean workspace.
2. Resolve dependencies from a managed Nexus group/proxy; keep lockfiles.
3. Build in a runner/toolchain pinned by version or image digest.
4. Produce artifacts and SBOM; do not modify artifacts after hashing without recomputing.
5. Compute digest/size for each output.
6. Generate build manifest and provenance; sign attestations if supported by the pipeline/trust platform.
7. Publish artifacts and metadata to a Nexus hosted/versioned path.
8. Re-download/read metadata from Nexus; recompute digests and compare against build outputs.
9. Scan/test/approve and record results in the release record.
10. Promote the exact artifact/digest to the release channel or deploy by verified digest.

### 8.2. Platform-Neutral Shell Pipeline Example

The following example assumes the CI runner injected environment variables from a secret manager: `NEXUS_URL`, `NEXUS_USER`, `NEXUS_PASSWORD`, `PRODUCT`, `VERSION`, `CI_INSTANCE`, `CI_PROJECT`, `CI_RUN_ID`, `CI_RUN_ATTEMPT`, and `CI_RUN_URL`. Build commands depend on the project. Tokens are granted only to protected release jobs.

```bash
set -euo pipefail

mkdir -p dist
./scripts/build-release.sh

test -z "$(git status --porcelain)"
SOURCE_COMMIT="$(git rev-parse HEAD)"
SOURCE_REF="$(git describe --tags --exact-match HEAD)"

ARTIFACT="dist/payments-api-linux-amd64.tar.gz"
ARTIFACT_SHA256="$(sha256sum "$ARTIFACT" | cut -d ' ' -f 1)"
ARTIFACT_SIZE="$(wc -c < "$ARTIFACT" | tr -d ' ')"
LOCKFILE_SHA256="$(sha256sum go.sum | cut -d ' ' -f 1)"

jq -n \
  --arg product "$PRODUCT" \
  --arg version "$VERSION" \
  --arg repository "$CI_PROJECT" \
  --arg commit "$SOURCE_COMMIT" \
  --arg ref "$SOURCE_REF" \
  --arg ciInstance "$CI_INSTANCE" \
  --arg runId "$CI_RUN_ID" \
  --arg attempt "$CI_RUN_ATTEMPT" \
  --arg runUrl "$CI_RUN_URL" \
  --arg digest "$ARTIFACT_SHA256" \
  --arg size "$ARTIFACT_SIZE" \
  --arg lockDigest "$LOCKFILE_SHA256" \
  '{
    schemaVersion: 1,
    product: $product,
    version: $version,
    source: {repository: $repository, commit: $commit, ref: $ref, dirty: false},
    pipeline: {instance: $ciInstance, project: $repository, runId: $runId,
      runAttempt: $attempt, runUrl: $runUrl},
    dependencies: {lockfiles: [{path: "go.sum", sha256: $lockDigest}]},
    artifacts: [{name: "payments-api-linux-amd64.tar.gz",
      sha256: $digest, sizeBytes: ($size | tonumber)}]
  }' > dist/build-manifest.json

BASE_URL="$NEXUS_URL/repository/raw-releases/acme/$PRODUCT/stable/$VERSION"

curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --upload-file "$ARTIFACT" \
  "$BASE_URL/linux-amd64/payments-api-linux-amd64.tar.gz"

curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --upload-file dist/build-manifest.json \
  "$BASE_URL/metadata/build-manifest.json"

curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --output dist/downloaded.tar.gz \
  "$BASE_URL/linux-amd64/payments-api-linux-amd64.tar.gz"

DOWNLOADED_SHA256="$(sha256sum dist/downloaded.tar.gz | cut -d ' ' -f 1)"
test "$DOWNLOADED_SHA256" = "$ARTIFACT_SHA256"
```

This is a learning example using Raw hosted. Verify JSON/YAML syntax, environment variables, paths, and build commands in actual CI. Pipelines need to add SBOM/provenance/signatures, scans/approvals, and matching artifact formats. If a source checkout lacks an exact tag, handle `ref` per policy instead of letting commands fail cryptically. Never enable secrets on jobs running from untrusted pull requests.

### 8.3. Attestations in GitHub Actions

When using GitHub Actions, artifact attestations can be added after building. The current action is `actions/attest`; binaries need `id-token: write` and `attestations: write` permissions, with `subject-path` pointing to outputs. Availability for private repositories depends on the GitHub plan. Attestations are stored on GitHub; if consumers on Nexus need to locate them, also publish provenance files or metadata references alongside the release and record attestation URLs in the manifest. See [GitHub artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations).

### 8.4. Controlling Pipeline Secrets

- Only protected release branches/tags receive publisher secrets.
- Pull requests from forks/untrusted sources only build/test, never publish.
- Consumer credentials have read only; publisher credentials have write only on the required hosted repository.
- Never print command lines containing passwords, Authorization headers, or secret environments.
- Use expiring/rotated tokens and audit by service account.
- Separate signing identities from Nexus upload identities; someone allowed to upload does not automatically have permission to sign provenance.

## 9. Recording Scans, Approvals, and Promotions

Artifacts should only be released when the built, scanned, and approved digests are the exact same digest.

### 9.1. Release Record

In addition to the build manifest, store a release record containing:

| Field | Purpose |
| --- | --- |
| Release ID/version | Identifies business release |
| Source commit | Traces back to Git |
| Pipeline run/attempt | Opens exact CI execution |
| Artifact digest | Locks exact approved bytes |
| Nexus repository/path/component URL | Downloads and checks artifact |
| Provenance reference/digest | Verifies origin |
| SBOM reference/digest | Analyzes dependencies |
| Scan engine/policy/result | Identifies applied security checks |
| Approval identity/time | Audits release decision |
| Deployment environment/time | Traces where deployed |

If an artifact is promoted across repositories or environments, copy/promote the exact bytes and compare digests after promotion. Do not rebuild merely to move the same version to production without a valid reason; rebuilding can yield a different digest.

### 9.2. Deploying by Digest

For OCI images, use the approved digest:

```text
nexus.example.internal/docker-release/acme/payments-api@sha256:<manifest-digest>
```

Tags are useful for humans, but deployment specs should pin digests when ensuring the exact scanned image is required. For installer/binary files, the release record logs the SHA-256 and consumers check it before execution.

## 10. Bidirectional Querying and Investigation

### 10.1. From Commit to Artifact

1. Find the pipeline run by repository + commit SHA.
2. Open the run/attempt and locate the successful build job.
3. Read the build manifest/provenance to get artifact names, digests, and repository/path.
4. Query Nexus by coordinates/component/path.
5. Download the artifact and compute its digest.
6. Compare against the digest in the manifest/provenance.
7. Inspect scan/approval/deployment records for that same digest.

### 10.2. From Artifact/Digest Back to Commit

1. Obtain the SHA-256/OCI digest of the file/image.
2. Locate the manifest/provenance with a matching subject digest.
3. Verify signatures/attestations and issuer/builder identity.
4. Read source repository + commit SHA and CI run ID.
5. Open the pipeline run to inspect logs, workflow revision, and dependency inputs.
6. Identify other releases/deployments that used the same digest.

### 10.3. Do Not Trace Solely by Filename or Tag

Two different artifacts can share the same filename across two releases; image tags can change digests; multiple pipeline runs can generate the same version string. Queries should rely on digests or the full combination of package coordinates + repository + version + build ID.

Nexus Components/Assets APIs can locate components/assets inside repositories; pipeline manifests connect components back to commits/pipelines if the organization has no separate provenance catalog. Never assume Nexus automatically knows the Git commit for every uploaded file.

## 11. Change Control and Immutability

- Never overwrite stable artifacts at the same version/path.
- Use distinct build attempts/build IDs when storing multiple builds.
- Never reuse versions after a release has been promoted.
- Use checksums to detect modified files.
- Restrict edit/delete permissions; retain audit logs.
- Separate mutable pointers like `latest`/`current` from immutable release paths.

If mutable tags must be supported, clearly document them as pointers. Release records must point to immutable digests, not mutable tags.

### 11.1. Rebuilds and Reproducibility

The same source commit does not guarantee the same output bytes. To improve reproducibility:

- Pin toolchains and builder images by digest.
- Pin dependency versions and keep lockfiles.
- Keep build scripts/workflows under version control.
- Record input artifacts and their digests.
- Normalize timestamps/locales/paths if supported by build tools.
- Store build log/config digests for investigation.

If rebuilding the same commit produces a different digest, do not automatically conclude an attack occurred. Compare builders, dependencies, environments, timestamps, generated metadata, and input artifacts; document the cause of divergence.

## 12. Security and Access Control for Metadata

Manifests, provenance, and SBOMs can reveal project names, internal hosts, dependency versions, source revisions, and build layouts. Not all metadata is public.

Design:

- Public downloads contain only metadata approved for public release.
- Internal provenance and build logs can reside in private repositories.
- Never embed URLs containing usernames/passwords/tokens.
- Use HTTPS and verify certificates.
- Grant publishers add/edit permissions within required namespaces/repositories.
- Grant consumers read access for required groups.
- Protect signing keys separately; never store them in Nexus repositories.
- Inspect SBOMs/provenance before publishing to avoid leaking secrets or sensitive internal paths.

Nexus stores and distributes metadata according to repository permissions. Permissions to download artifacts and permissions to access Git/CI run logs may differ; ensure consumers have appropriate access paths or provide sanitized public provenance.

## 13. Lab Exercise: Tracing a Release from Commit to Nexus

**Lab scenario:** Service `payments-api` is built from tag `v3.8.2`. The pipeline produces a Linux Raw archive and SBOM; Nexus has Raw hosted repository `raw-releases`. The goal is to trace from commit to the file in Nexus and from the file's digest back to the exact pipeline run.

### Execution

1. **Select source:** identify Git repository, tag, commit SHA, and verify a clean workspace.
2. **Identify pipeline:** record CI instance/project, run ID, attempt, job name, and URL.
3. **Pin builder:** record runner/OS/architecture/toolchain and builder image digest if applicable.
4. **Build:** produce release archive in a staging directory; record UTC build start/finish times.
5. **Generate SBOM:** export SPDX or CycloneDX; record tool/version and source inputs.
6. **Compute digests:** compute SHA-256 for the archive, SBOM, and all output artifacts.
7. **Create manifest:** link product/version, commit/ref, pipeline/run attempt, builder, artifact paths, digests, sizes, and lockfile digest.
8. **Generate provenance:** if supported by your build platform, generate SLSA/in-toto provenance and sign/attest with a trusted identity.
9. **Publish:** upload archive, manifest, SBOM, provenance, and checksums to the same versioned path in Raw hosted. Do not use admin credentials.
10. **Verify:** re-download each file from Nexus, compute hashes, and compare against the manifest.
11. **Record release:** record Nexus URL, digest, scan results, approval identity, and release ID.
12. **Reverse lookup:** start from the archive digest, find the manifest/provenance, and open the exact pipeline run.
13. **Tamper test:** in a lab repository, replace a file or create a different file with the same filename; confirm the digest mismatch is detected.
14. **Promotion test:** promote/copy the artifact to a release repository and verify the digest stays unchanged.
15. **Runbook:** document how to search by commit, run ID, package coordinates, filename, and digest.

### Acceptance Sheet

| Code | PASS Condition | Evidence |
| --- | --- | --- |
| TRACE-01 | Git source identity has repository + commit SHA | Build manifest |
| TRACE-02 | Pipeline identity has instance/project/run/attempt | Build manifest and run URL |
| TRACE-03 | Builder/toolchain recorded | Provenance/manifest |
| TRACE-04 | Artifact has SHA-256 or OCI digest | Digest inventory |
| TRACE-05 | Manifest links source, pipeline, and artifacts | JSON manifest |
| TRACE-06 | SBOM bound to exact artifact digest | SBOM + manifest |
| TRACE-07 | Provenance has subject digest and build/run details | Attestation |
| TRACE-08 | Artifacts and metadata published to Nexus | Repository URL/component/assets |
| TRACE-09 | Download from Nexus matches build output hash | Verify log |
| TRACE-10 | Reverse lookup from digest finds commit and pipeline run | Reverse lookup evidence |
| TRACE-11 | Promotion does not alter artifact digest | Before/after digests |
| TRACE-12 | Tamper test detected | Hash mismatch test |
| TRACE-13 | Publisher/consumer/signing identities separated | Role/secret review |

**Self-check questions:** Why is a commit SHA insufficient to identify an artifact? Which components does a pipeline run ID need to be unique? How do package coordinates differ from digests? How does a manifest differ from signed provenance? What questions does an SBOM answer and what does it not prove? Why should images deploy by digest instead of mutable tags? How do you trace backward from a file in Nexus to a commit? Why must digests be verified after promotion? When should traceability metadata be placed in a private repository?

Learners pass when they can start from either a commit or an artifact digest, find the corresponding pipeline run, download the exact artifact from Nexus, verify the digest, and provide provenance/SBOM/release records sufficient for auditing or incident response.

## 14. Official References

- [Sonatype — REST API](https://help.sonatype.com/en/rest-apis.html): OpenAPI/Swagger and APIs for managing components/assets by Nexus version.
- [Sonatype — Components API](https://help.sonatype.com/en/components-api.html): querying components and assets in repositories.
- [Sonatype — Raw Repositories](https://help.sonatype.com/en/raw-repositories.html): storing and uploading/downloading arbitrary files via Raw hosted.
- [SLSA — Build Provenance v1](https://slsa.dev/spec/v1.2/provenance): provenance predicate describing build definitions, resolved dependencies, and run details.
- [SLSA — Terminology](https://slsa.dev/spec/v1.2/terminology): source, build, package, distribution, and provenance.
- [GitHub Docs — Using artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations): generating build provenance attestations in GitHub Actions.
- [GitHub — actions/attest](https://github.com/actions/attest): action generating attestations binding subject digests to in-toto predicates.
