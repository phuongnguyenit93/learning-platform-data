# Building Once and Promoting the Same Artifact Across Environments

## Lesson Objectives

An uncontrolled pipeline often builds separately for development, UAT, and production. Each build may use different dependencies, timestamps, compilers, or source revisions. Even when the displayed version matches, deployed bytes can differ. During an incident, operations teams struggle to prove which binary was tested and which binary is running in production.

The **Build Once, Promote Many** principle solves this problem: the pipeline creates an artifact from a defined source revision, tests it, and stamps its digest; it then moves that exact artifact through the control gates of development, UAT/staging, and production. Every environment downloads the exact same verified artifact. Environment-specific information such as database URLs, endpoints, feature flags, and secrets is supplied at deploy/runtime via separate configuration rather than baked into the binary by rebuilding.

Nexus Repository handles artifact storage, distribution, and lifecycle control. Hosted repositories can represent each stage; group repositories provide per-environment read endpoints; tags and staging REST APIs connect a build to a promotion chain. Full Staging/Build Promotion capabilities are a Nexus Repository Pro entitlement; verify actual edition/licensing before depending on them. (Sonatype: https://help.sonatype.com/en/staging.html)

After this lesson, you will be able to:

- Explain Build Once, Promote Many and why you should not rebuild per environment.
- Design hosted/group repositories following the development → UAT → production lifecycle.
- Separate build artifacts, environment configuration, secrets, and deployment packages.
- Create build IDs/tags and manifests linking artifacts to commits, pipelines, digests, SBOMs, and provenance.
- Organize test gates, security gates, approvals, and promotion policies.
- Use Nexus Staging/Build Promotion REST workflows when supported by entitlement.
- Use the Nexus Repository Maven Plugin for Maven staging when appropriate.
- Build verified upload/copy fallback promotion when Staging is unavailable.
- Pin Docker images by digest and understand Docker staging move limitations.
- Ensure production artifacts have the exact same digest as UAT-approved builds.
- Handle rollbacks, failed promotions, cleanup, audits, and CI credentials.

> **Scope:** Nexus Repository 3.x, CI/CD, and Maven, npm, Docker, PyPI/Raw, and supported package formats. Nexus Staging/Build Promotion is a Nexus Repository Pro entitlement feature; endpoints/permissions and plugin versions depend on the instance. Example repos, URLs, versions, and tokens are illustrative. Environment configs and secrets are managed separately.

## 1. What Is Build Once, Promote Many?

The workflow consists of two distinct parts:

1. **Build:** from a single source commit and locked dependency set, build the artifact once. Attach a version/build ID, compute the digest, generate SBOM/provenance, run tests, and upload to an incoming repository.
2. **Promote:** as the release candidate passes each quality gate, move that exact created artifact to the next repository/stage. Do not recompile or repackage per environment.

~~~mermaid
flowchart LR
    Source["Approved source commit"] --> Build["Build exactly once"]
    Build --> Artifact["Immutable artifact + digest"]
    Artifact --> Incoming["Nexus incoming hosted"]
    Incoming --> Dev["Development validation"]
    Dev --> UAT["UAT / staging"]
    UAT --> Prod["Production release"]
    Dev -->|Fail| Reject["Reject / quarantine"]
    UAT -->|Fail| Reject
    Prod --> Deploy["Deploy same artifact"]
~~~

Example:

- Commit `8d2b7e1a` produces `billing-service` `2.7.1`, build ID `release-4821`.
- The ZIP artifact or container image is created once.
- CI computes the SHA-256/OCI digest and saves a manifest.
- Developers test the artifact from `maven-dev` or `raw-dev`.
- UAT uses the same digest via `maven-uat` or `raw-uat`.
- After approval, production downloads the artifact with the same digest from `maven-prod` or `docker-prod`.
- Deployment injects production config via secret/config services.

Version alone is not enough to prove identical bytes. Two builds of `2.7.1` can still yield different outputs; the digest is the evidence for comparing content.

### 1.1. What Is Allowed to Change Across Environments?

| Component | Changes by Environment? | How Managed |
|---|---|---|
| Binary/JAR/ZIP/package | No | Single artifact and digest throughout |
| Container image | No | Pin image digest |
| Source revision | No | Reviewed commit/tag |
| Dependency graph | No | Lockfile/verification metadata |
| Build SBOM/provenance | No | Attached to the produced artifact |
| Database URLs/credentials | Yes | Runtime secret/config injection |
| External endpoints | Yes | Environment config |
| Feature flags | Yes | Config service/flag platform |
| Replica counts/resource limits | Yes | Per-environment deployment manifests/Helm values |
| Approval/change tickets | Yes | Release governance evidence |

If an app build embeds `API_URL=dev` or compiles a separate production config file, you have created different binaries. Prefer reading config at runtime, mounting config files, or injecting environment variables from the deployment platform.

### 1.2. Build Once Does Not Mean Every Deployment Input Is Identical

The artifact stays the same; deployment descriptors can differ. For example, a Docker image deployed three times with different ConfigMaps/secrets keeps the exact same image digest. Record both the artifact digest and deployment config revision to reconstruct runtime state.

## 2. Designing Repositories by Lifecycle

Nexus should provide separate endpoints for producers and consumers at each stage. Maven model:

| Stage | Hosted Repository | Group Endpoint | Who Can Publish? | Who Can Read? |
|---|---|---|---|---|
| Build/incoming | `maven-incoming` | `maven-dev` | Build CI | Developers/test CI |
| UAT | `maven-uat-hosted` | `maven-uat` | Promotion identity | QA/UAT |
| Production | `maven-prod-hosted` | `maven-prod` | Release promotion | Deploy/production CI |
| Upstream | `maven-central-proxy` | Can be added to dev group | Nexus fetches via proxy | Consumers per policy |

~~~mermaid
flowchart TD
    CI["Build CI"] --> Incoming["maven-incoming hosted"]
    Incoming --> Move1["Staging promotion"]
    Move1 --> UATHosted["maven-uat-hosted"]
    UATHosted --> UATGroup["maven-uat group"]
    UATGroup --> QA["QA / UAT jobs"]
    QA --> Gate{"Quality + approval"}
    Gate -->|Pass| Move2["Staging promotion"]
    Gate -->|Fail| Drop["Drop/reject candidate"]
    Move2 --> ProdHosted["maven-prod-hosted"]
    ProdHosted --> ProdGroup["maven-prod group"]
    ProdGroup --> Deploy["Production deploy"]
~~~

Group repositories are convenient read endpoints; hosted repositories store published/promoted artifacts. Never let developers publish directly into production hosted. Grant separate permissions to build CI, promotion services, and consumers.

### 2.1. Separating Repositories by Lifecycle

Separating hosted repos by stage enables:

- Exposing only verified artifacts to UAT.
- Using separate roles/privileges for QA and production deploys.
- Applying short cleanup retention for build candidates and longer retention for releases.
- Preventing consumers from accidentally downloading snapshot/dev artifacts in production.
- Adjusting group members without changing client endpoints.

Sonatype recommends using group repositories corresponding to lifecycle stages, even when a group initially has only one member; the member set can be adjusted later while keeping the endpoint stable. (https://help.sonatype.com/en/staging-concepts.html)

### 2.2. Repository Naming

~~~text
maven-payments-incoming
maven-payments-uat-hosted
maven-payments-prod-hosted
maven-payments-dev
maven-payments-uat
maven-payments-prod

npm-web-incoming
npm-web-uat-hosted
npm-web-prod-hosted

raw-platform-incoming
raw-platform-uat-hosted
raw-platform-prod-hosted

docker-app-incoming
docker-app-uat
docker-app-prod
~~~

Each application does not necessarily need its own repository; decide based on permissions, cleanup, format, and operability. What matters is not mixing unapproved artifacts with production endpoints.

### 2.3. Version Policy Consistency

Staging moves only transfer between hosted repositories with the same version policy; you cannot move from a snapshot repository to a release repository. Therefore, design source/destination release/snapshot policies consistently from the start. (Sonatype: https://help.sonatype.com/en/staging.html)

For release candidates using immutable versions, prefer finalized release coordinates/versions. Do not use `1.0-SNAPSHOT` as the final release artifact.

## 3. Building the Artifact Exactly Once

### 3.1. Lock Source and Dependencies

Before building:

- Check out a full commit SHA, not just a mutable branch.
- Pin toolchains/compilers/container build images.
- Use lockfiles or dependency verification.
- Resolve dependencies through the designated Nexus group.
- Record necessary build parameters.
- Do not pull production secrets into the build process.

A build can have parallel jobs (unit tests, packaging, SBOM), but the release package is produced in a deterministic step after dependencies and source revision are locked. If a rebuild is needed due to a compile failure, that is a new build with a new build ID and must pass through all release gates again.

### 3.2. Version and Build ID

Distinguish release version (e.g., `2.7.1`), build ID (e.g., `billing-service-4821`), source commit, and artifact digest (SHA-256/OCI digest). A single build may contain multiple artifacts (JAR, POM, SBOM, ZIP, signatures). Use the same build tag to identify the batch and bind files via a manifest.

### 3.3. Maven Example

Build once:

~~~bash
mvn --batch-mode --no-transfer-progress \
  -Drevision=2.7.1 \
  clean verify
~~~

After verification, publish the generated output to the incoming/staging repository. The pipeline does not re-run `mvn package` in UAT or production just to get an "environment-specific" build. If the Maven build uses profiles that change output bytes per environment, move those values to runtime config or redefine the release artifact.

### 3.4. npm Example

In release CI:

~~~bash
npm ci --registry=https://nexus.example.org/repository/npm-public/
npm test
npm run build
npm pack
~~~

Create the tarball once and store that exact tarball. UAT and production install the published package/tarball by version and integrity; do not re-run the bundler with different environment variables per environment. For frontends needing runtime endpoints, load a separate config JSON at startup or deploy time.

### 3.5. Docker Example

Build and push once:

~~~bash
docker build --pull -t nexus.example.org/docker-incoming/billing-service:2.7.1 .
docker push nexus.example.org/docker-incoming/billing-service:2.7.1
docker inspect --format='{{index .RepoDigests 0}}' \
  nexus.example.org/docker-incoming/billing-service:2.7.1
~~~

Record the `sha256` digest returned by the registry. Subsequent environments deploy by digest rather than mutable tags alone. Avoid rebuilding images at every stage; only change deployment values/configs.

## 4. Attaching Build Metadata and Verifying Artifacts

### 4.1. Tag the Entire Build as One Unit

Nexus supports tagging to attach metadata to components/assets and group them into one logical build. Example tag:

~~~text
billing-service-build-4821
~~~

Tags should be short, unique, and follow a convention; they can encode project/job/build IDs. Do not reuse a generic `latest` tag across multiple builds. Sonatype documents that Staging uses component tags to locate the right batch and move or delete them together. (https://help.sonatype.com/en/staging.html)

### 4.2. Release Manifest

~~~json
{
  "schemaVersion": 1,
  "application": "billing-service",
  "version": "2.7.1",
  "buildId": "billing-service-4821",
  "source": {
    "repository": "https://git.example.org/payments/billing-service",
    "commit": "8d2b7e1a-full-commit-sha"
  },
  "builder": {
    "pipeline": "billing-release",
    "runUrl": "https://ci.example.org/job/billing-release/4821"
  },
  "artifacts": [
    {
      "repository": "maven-incoming",
      "path": "com/acme/billing-service/2.7.1/billing-service-2.7.1.jar",
      "sha256": "<EXPECTED_SHA256>"
    },
    {
      "repository": "raw-incoming",
      "path": "billing-service/2.7.1/sbom.cdx.json",
      "sha256": "<EXPECTED_SHA256>"
    }
  ]
}
~~~

Manifests should be generated automatically, schema-validated, and signed or included in attestations. Never leave placeholders in real releases. Record explicit artifact paths/digests so promotion jobs know which batch to move.

### 4.3. Digest Before Publishing

For files:

~~~bash
sha256sum target/billing-service-2.7.1.jar
sha256sum dist/billing-service-2.7.1.zip
~~~

For Docker, store the OCI digest of the image manifest. After publishing to Nexus incoming, re-download or query the registry via an appropriate method to verify the digest. Do not use tags as sole proof because tags can be moved if write policies allow.

### 4.4. Provenance, SBOM, and Signatures

Attach SBOMs, provenance, and signatures/bundles with the same build ID. During promotion, this evidence must accompany the release or be referenced via immutable digests/URLs. Consumers verify digests/signatures/provenance before deployment; a successful promotion in Nexus does not by itself prove an artifact meets security policies.

## 5. Control Gates Before Promotion

Do not promote simply because a build succeeded. Establish risk-based gates:

| Gate | Check | Evidence to Retain |
|---|---|---|
| Unit/integration tests | Tests pass, coverage per policy | Test report, pipeline run |
| Package validation | Coordinates, version, archive layout | Package metadata |
| Integrity | Digest matches manifest | SHA-256/OCI digest |
| Security | Vulnerability, malware, secret scans | Scan report, policy result |
| License/SBOM | Components and licenses per policy | SBOM, license report |
| Provenance/signature | Valid signer/builder/source | Attestation, verification |
| Compatibility | Runtime/platform compatibility | Test matrix |
| Approval | Owner/change manager sign-off | Ticket, approver, timestamp |

Candidates failing a gate must be held or dropped from staging; never admit them to the production group. Exceptions require scope, justification, owner, approver, and expiry.

### 5.1. Separating Build Gates from Environment Gates

Build gates run once to validate the artifact generically. UAT gates validate the artifact against the UAT integration environment (schema/API, migrations, data contracts, performance). Production gates may require change windows, approvals, and readiness checks. These later gates do not alter the binary; if code changes are needed, create a new build candidate from a new commit and run from the beginning.

### 5.2. Database Migrations

Migration scripts can be packaged inside the same release artifact. UAT pipelines test against the UAT database; production executes the same migration artifact with proper backups, locks, and approvals. Do not generate different migration scripts per environment unless they are versioned as separate deployment configs/inputs.

## 6. Nexus Staging and Build Promotion

### 6.1. Entitlement and Architecture

Sonatype documents Staging as a feature of Nexus Repository Pro, Pro+, and corresponding entitlements. Staging provides workflows to move components between hosted repositories, tagging, and REST endpoints; verify instance license/feature status before designing pipelines around it. (https://help.sonatype.com/en/staging.html; https://help.sonatype.com/en/nexus-repository-pro-features.html)

Core building blocks:

- **Hosted repositories:** artifact ingestion and promotion targets.
- **Component tags:** group components/assets into a logical build.
- **REST endpoints:** move or delete components between hosted repositories.
- **CI/CD coordinator:** decides when to promote based on quality gates.

Staging in Nexus 3 differs from legacy Nexus Repository 2 staging workflows. Do not use Nexus 2 staging API docs as if endpoints/semantics were compatible with Nexus 3. (https://help.sonatype.com/en/upgrading-staging.html)

### 6.2. Moving Artifacts Across Hosted Stages

In standard workflows, Nexus manages artifacts in blob stores and repository paths via metadata. Staging moves transfer artifacts between repositories without copying or duplicating binaries as an ordinary upload/download would. Docker is an exception detailed in the limitations section. (https://help.sonatype.com/en/staging-concepts.html)

~~~text
maven-incoming
   |
   | move tag billing-service-build-4821
   v
maven-uat-hosted
   |
   | UAT PASS + approval; move same tag
   v
maven-prod-hosted
~~~

### 6.3. Conceptual REST Workflow

Exact paths/payloads must be taken from your Nexus instance's Swagger and enabled entitlement. Workflow:

1. Upload components/assets to hosted incoming.
2. Apply tag `billing-service-build-4821` to all components of the build.
3. Run build validations and verify digests/manifests.
4. Send a staging move request with source, destination, and tag/build selector.
5. Check the move result and destination repository.
6. Run consumer smoke tests via the UAT group.
7. After approval, move the same tag to production hosted.
8. Read the artifact in production and compare its digest against the original manifest.

Illustrative API request structure, not a universal contract across all versions:

~~~http
POST /service/rest/v1/staging/move/{sourceRepositoryName}
Content-Type: application/json
Authorization: <service credential>

{
  "destination": "maven-uat-hosted",
  "tags": ["billing-service-build-4821"]
}
~~~

**Do not copy illustrative endpoints/payloads verbatim into production.** Staging APIs can change across versions; use the API tab/Swagger on the exact server to find move endpoints and request models. Staging REST APIs require corresponding move/add privileges for the repositories and actions. Read the response, save operation evidence, and GET/search the destination to verify postconditions.

### 6.4. Deleting Rejected Candidates

If a candidate fails validation, the staging delete operation can remove components carrying that build's tag from staging. Before deleting, verify the tag belongs strictly to the build being removed and the source repository is correct. Never use generic tags or overly broad wildcards.

## 7. Maven: Deploy Once, Move Across Stages

The Sonatype Nexus Repository Maven Plugin allows deploying, moving, and deleting packages as part of Nexus Repository 3 staging functionality. The plugin replaces the Maven Deploy Plugin in staging workflow configurations; it requires Java 17 or higher starting from version 1.0.11. Verify plugin/Java/Maven compatibility before integrating. (https://help.sonatype.com/en/nexus-repository-maven-plugin.html)

### 7.1. Plugin Configuration

Example `pom.xml` configuration:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.sonatype.plugins</groupId>
      <artifactId>nexus-repository-maven-plugin</artifactId>
      <version>1.0.11</version>
      <extensions>true</extensions>
      <configuration>
        <serverId>nexus-release</serverId>
        <nexusUrl>https://nexus.example.org</nexusUrl>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

This is directional configuration; credentials belong in `settings.xml` under the matching `serverId`—never put passwords in `pom.xml`. Consult plugin docs for required parameters per workflow/profile.

### 7.2. Staging Deploy

~~~bash
mvn --batch-mode nxrm3:staging-deploy \
  -Dtag=billing-service-build-4821
~~~

The plugin can auto-generate a tag if omitted; release pipelines should specify an explicit, unique tag and record it in manifests/build metadata. The plugin writes `staging.properties` under `target/nexus-staging/staging` to track tags and staging info. Retain this file as evidence if workflows need rollback or moves via the Maven Plugin.

### 7.3. Staging Move

~~~bash
mvn --batch-mode nxrm3:staging-move \
  -Dtag=billing-service-build-4821 \
  -DsourceRepository=maven-uat-hosted \
  -DdestinationRepository=maven-prod-hosted
~~~

The `tag`, `sourceRepository`, and `destinationRepository` parameters must match the actual configuration. Verify components/digests at the destination after moving; never run `mvn deploy` or rebuild to "recreate" production artifacts. (https://help.sonatype.com/en/nexus-repository-maven-plugin.html)

## 8. Without Staging Entitlement: Pipeline-Driven Promotion

If your edition/license does not provide Staging/Build Promotion, you can still apply Build Once. The pipeline coordinator downloads the artifact from incoming, verifies its digest, uploads **those exact built bytes** to UAT hosted, and then proceeds to production after approval.

This is a pipeline-mediated copy, not a Nexus staging move. Controls are needed so nothing accidentally rebuilds or repackages.

### 8.1. Fallback Flow

~~~mermaid
flowchart TD
    Incoming["Nexus incoming artifact"] --> Fetch["Download exact path"]
    Fetch --> Verify["Compare signed manifest digest"]
    Verify -->|PASS| UploadUAT["Upload same file to UAT hosted"]
    Verify -->|FAIL| Block["Block promotion"]
    UploadUAT --> ReadUAT["Download from UAT"]
    ReadUAT --> HashUAT["Verify same digest"]
    HashUAT --> UATTest["UAT test + approval"]
    UATTest -->|PASS| UploadProd["Upload same bytes to prod hosted"]
    UATTest -->|FAIL| Reject["Reject candidate"]
    UploadProd --> ReadProd["Read back from prod"]
    ReadProd --> HashProd["Verify original digest"]
    HashProd --> Release["Publish production release"]
~~~

### 8.2. Illustrative Single-File Raw Transfer Script

~~~bash
set -euo pipefail

ARTIFACT="billing-service-2.7.1.zip"
EXPECTED_SHA256="<EXPECTED_SHA256>"
NEXUS="https://nexus.example.org"

curl --fail --silent --show-error \
  --output "$ARTIFACT" \
  --user "$NEXUS_READ_USER:$NEXUS_READ_TOKEN" \
  "$NEXUS/repository/raw-incoming/billing-service/2.7.1/$ARTIFACT"

actual="$(sha256sum "$ARTIFACT" | awk '{print $1}')"
test "$actual" = "$EXPECTED_SHA256"

curl --fail --silent --show-error \
  --user "$NEXUS_UAT_USER:$NEXUS_UAT_TOKEN" \
  --upload-file "$ARTIFACT" \
  "$NEXUS/repository/raw-uat-hosted/billing-service/2.7.1/$ARTIFACT"
~~~

This is a single-file example and must be expanded to check signatures/manifests, upload all release files, verify every digest post-upload, test paths, and log audits. For Raw, PUT path creates assets by repository path; for Maven/npm/PyPI/Docker, use the format's client/upload flow. Do not use Raw PUT as a substitute for standard package-format protocols.

### 8.3. Idempotency During Fallback

Before re-uploading the same version/path:

- GET destination to see if the artifact already exists.
- If present, download and compare SHA-256 against the manifest.
- If digests match, record that the prior promotion step already succeeded.
- If digests differ, fail and investigate; never enable redeploy to overwrite releases.
- If absent, upload and read back.
- Record source repo, destination repo, build ID, digest, and CI run.

Release hosted repositories should use `Disable redeploy`/`Read-only` per permission model and policy. With fallback copy, the destination must allow the promotion identity to upload during promotion; after release, the repository can be locked or redeploys restricted.

## 9. Docker: Deploy by Digest, Staging Move Caveats

### 9.1. Tags Do Not Guarantee the Same Image

Tags like `billing-service:2.7.1` can be updated if repository/policy allows. To prove the exact same image across environments, record the `sha256` digest and deploy via image reference:

~~~text
nexus.example.org/docker-prod/billing-service@sha256:<IMAGE_DIGEST>
~~~

CI builds/pushes the image once to an incoming repository/group and saves the manifest digest. UAT and production pull that exact digest or use supported promotion; do not rebuild images per environment.

### 9.2. Docker Staging Limitations

Sonatype explicitly notes special behavior for Docker staging moves: image layers are copied to the destination without being deleted from the source because layers may be shared across multiple images. Consequently, moves do not reduce source disk usage. Additionally, staging moves do not support source/destination Docker hosted repositories configured as writable members of a Docker group; pushing images through a writable group can scatter manifests/layers across group members, causing moves to fail. (https://help.sonatype.com/en/staging.html)

For Docker:

- Build/push to a dedicated Docker hosted incoming repository; do not push through a writable group if staging moves will be used.
- Check the image manifest and digest at the destination.
- Do not expect moves to reclaim source disk space.
- If your configuration does not support staging moves, use a digest-based push/copy and destination verification workflow.
- Keep image references by digest in deployment descriptors.

### 9.3. Kubernetes Deployment

Manifests can differ per environment in replica counts, resources, ConfigMaps/Secrets, and ingresses, while the image retains the exact digest:

~~~yaml
containers:
  - name: billing-service
    image: nexus.example.org/docker-prod/billing-service@sha256:<IMAGE_DIGEST>
~~~

Do not switch to mutable tags in production if reproducibility is required. Record the digest in deployment records alongside cluster/namespace, release version, and config revision.

## 10. npm, PyPI, NuGet, and Raw

Not all formats use the same promotion commands:

| Format | Build/Publish Once | Verify Before/After Promote |
|---|---|---|
| npm | `npm pack`, publish tarball/version | `package-lock` integrity, tarball digest |
| PyPI | Build wheel/sdist, upload via Twine | Wheel/sdist hashes, metadata |
| NuGet | `dotnet pack`, push `.nupkg` | Package SHA-256, package ID/version |
| Raw | Create ZIP/docs/installer, PUT asset path | SHA-256 manifest, signature |
| Helm | Package chart and push | Chart version/digest |
| Apt/Yum | Publish package/repository metadata | Package checksums, signed metadata per ecosystem |

Staging in Nexus Repository currently supports hosted Apt, Docker, Helm, Maven, npm, NuGet, PyPI, Raw, and Yum; verify your specific entitlement/version and format limits. (https://help.sonatype.com/en/staging.html)

When not using staging promotion, pipelines copy/publish the exact package bytes per standard format protocols. For example with npm, download the exact tarball from incoming, verify integrity, and upload the package at the same version to destination per policy. Never re-run `npm pack` from source in UAT or production.

## 11. Separating Environment Configuration from Artifacts

### 11.1. Runtime Configuration

~~~text
IMAGE:
  nexus.example.org/docker-prod/billing-service@sha256:<IMAGE_DIGEST>

DEV:
  APP_ENV=dev
  CONFIG_REF=config/billing/dev
  SECRET_REF=secret/billing/dev

UAT:
  APP_ENV=uat
  CONFIG_REF=config/billing/uat
  SECRET_REF=secret/billing/uat

PROD:
  APP_ENV=prod
  CONFIG_REF=config/billing/prod
  SECRET_REF=secret/billing/prod
~~~

The deployment controller injects the appropriate configuration. Never embed passwords/database URLs into image layers, Docker build ARGs, public frontend bundles, or artifact manifests.

### 11.2. Database Migrations and Backward Compatibility

Migration scripts can be packaged inside the same release artifact. UAT pipelines test against the UAT database; production runs the same migration artifact with appropriate backups, locks, and approvals. Use expand/contract:

1. Add backward-compatible schema changes.
2. Deploy the exact tested application artifact.
3. Shift traffic/feature flags in a controlled manner.
4. Verify.
5. Remove old schema only in a later release once no consumers remain.

If the build contains migration scripts, promote the exact same scripts; only parameters/connection targets change per environment.

### 11.3. Do Not Create Per-Env Images

Avoid Dockerfiles like:

~~~dockerfile
ARG ENVIRONMENT
COPY config.$ENVIRONMENT.json /app/config.json
~~~

This produces different images. Externalize configuration to runtime volumes, secret stores, or config endpoints. If creating different artifacts per environment is unavoidable, treat them as distinct artifacts with separate provenance and testing; do not claim Build Once.

## 12. Rollback and Release Recovery

Rollbacks must identify an approved artifact version/digest:

- Retain previous production versions in the release repository.
- Record deployment history: digest, build ID, config revision, time, approver.
- If a new release fails, redeploy the prior artifact using its recorded digest.
- Verify whether database migrations are rollback-compatible.
- Do not rebuild old source tags because today's build output may differ due to toolchains/dependencies.
- If an artifact was compromised, do not roll back to a version with known vulnerabilities; follow incident policy to select a safe version.

With Nexus staging, subsequent promotions can move a new release candidate forward. Moving artifacts backward across repositories depends on API/permissions/policy; usually deployments simply reference the prior production version already retained.

## 13. Lifecycle-Based Cleanup and Retention

Nexus can apply cleanup policies per repository to remove unneeded components. Staging helps classify candidates, UAT, and production:

| Stage | Suggested Retention | Cleanup Style |
|---|---|---|
| Incoming/PR builds | Short; capped build count | Delete old/failed candidates |
| Development | Per dev support window | Remove expired snapshots/previews |
| UAT | Keep active test candidates and needed history | Delete after test/expiry |
| Production releases | Per support/audit policy | Retain long-term; avoid overly broad cleanup |
| SBOM/provenance/evidence | Per audit requirements | Synchronized with release lifecycle |

Never attach cleanup policies that delete active production components or releases needed for rollback. When a build tag groups multiple artifacts, verify cleanup does not delete referenced members. Review policies and test on staging first.

Sonatype recommends managing cleanup by lifecycle while using structured tagging conventions to avoid collisions and clean up unused tags. (https://help.sonatype.com/en/staging-concepts.html; https://help.sonatype.com/en/component-lifecycle-best-practices.html)

## 14. Credential Security and CI/CD Access Control

| Identity | Required Permissions |
|---|---|
| Build publisher | Add/upload to incoming hosted |
| Promotion service | Read source, move/promote to UAT/prod per policy |
| UAT consumer | Read UAT group |
| Production deployer | Read production group/hosted |
| Cleanup service | Delete candidates within approved scope |
| Repository admin | Manage repositories/security per change control |

Principles:

- Do not grant `nx-all` to pipelines.
- Fork PRs receive no publish/promote tokens.
- Production tokens exist only in protected release jobs after approval.
- Avoid sharing the same credential for build, promotion, and cleanup whenever separable.
- Store secrets in CI vaults/secret stores, mask logs, and rotate.
- Audit promotions: source, destination, tag, actor, ticket, and digest.
- Do not allow developers to upload directly to production hosted if process requires promotion.

Staging REST endpoints and the Maven plugin require specific privileges such as add/move/delete on involved repositories; check instance roles and entitlements. Promotion pipelines do not need Nexus administrative permissions.

## 15. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| UAT digest differs from incoming | Rebuild, wrong upload, or flawed promotion/copy | Block; compare manifest, source path, and read-back hash |
| Production has same version but different binary | Version redeployed or tag moved | Pin digest, disable redeploy, check history |
| Staging move finds no artifacts | Wrong tag or components not tagged | Search components/tags before moving |
| Move returns 403 | Promotion identity lacks privileges | Check add/move/delete privileges and scope |
| Move fails between two repos | Incompatible version policies | Check snapshot/release policies |
| Docker staging move fails | Hosted is a writable Docker group member or layers in another member | Push to dedicated hosted repo, address Docker limitations |
| Docker disk usage unchanged after move | Layers copied and retained at source for sharing | Run cleanup policy/task after checking references |
| Group consumer sees stale artifact | Member order, cache, or member not removed | Check member list/metadata and client caches |
| UAT passes but prod deploy fails | Runtime config/secret/network/schema differs | Keep artifact; debug environment inputs |
| Rollback produces different output | Rebuilt old source instead of deploying old artifact | Pull saved digest from release repo |
| Cleanup deletes needed candidate | Overly broad retention/tag rule | Halt cleanup, investigate policy, and restore |
| Maven plugin Java error | Plugin 1.0.11+ requires Java 17+ | Check Java/Maven/plugin compatibility |

### 15.1. Investigating Digest Mismatches

1. Preserve incoming, UAT, and production artifacts along with the manifest.
2. Re-hash each copy with SHA-256.
3. Verify the release manifest/signature/provenance.
4. Inspect CI job IDs, promotion operations, and Nexus audits/logs.
5. Determine which step altered the content.
6. Block further deployments and assess whether any consumers pulled the wrong copy.
7. Publish a new release candidate with a new version/build ID if needed; never overwrite immutable paths.

### 15.2. Special Case: Docker Staging Moves

If a Docker move fails, check whether the source/destination is configured as a writable member in a Docker group. Docker clients can upload manifests/layers to different members when using a writable group; staging cannot guarantee all image data for a tag resides in the source repository. Push to the target hosted/group endpoint per Nexus Docker documentation and verify the digest. Do not use staging moves as Docker layer disk cleanup.

## 16. Hands-On Exercises

### Exercise 1 — Build Once, Deploy to Three Environments

1. Check out a commit SHA.
2. Build a JAR/ZIP or container image once.
3. Generate a build ID, manifest, and SHA-256/OCI digest.
4. Upload to Nexus incoming.
5. Deploy/test through the dev group, UAT group, and then production group.
6. Record the digest at each stage and prove they match.

**Outcome:** all three environments run the same artifact digest; only environment config differs.

### Exercise 2 — Nexus Staging Move

If your instance has Staging entitlement:

1. Create incoming/UAT/prod hosted repositories and matching groups.
2. Tag components with `demo-build-001`.
3. Move the tag from incoming to UAT.
4. Test UAT and approve.
5. Move the same tag to production.
6. GET/resolve the artifact in production and compare digests.

If entitlement is absent, simulate the fallback via download/verify/upload/read-back of identical bytes.

### Exercise 3 — Prevent Unintended Rebuilds

Create two builds from the same source while varying timestamps/environment inputs so digests differ. Explain why identical versions do not guarantee identical artifacts. Design a pipeline that creates the release output once and supplies runtime config per environment.

### Exercise 4 — Docker Digest Promotion

Push an image to Docker incoming, capture `RepoDigest`, and deploy to UAT and production by digest. Try moving the tag to a different image in a staging test; prove that digest-pinned deployments still reference the exact image. Test writable group member limitations.

### Exercise 5 — UAT Failure and Candidate Drop

Tag a build batch, force a test gate failure, halt promotion, and drop/delete the candidate for that exact tag. Prove no other build tags or previous production releases are affected.

### Exercise 6 — Rollback

Release version `2.7.1`, followed by a faulty `2.7.2`. Use the saved digest/manifest of `2.7.1` to roll back without rebuilding source. Record deployment ID, config revision, and approval.

## 17. Acceptance Checklist

- [ ] Built from a pinned commit SHA and locked dependency graph.
- [ ] Artifact created once; not rebuilt/repackaged in UAT/prod.
- [ ] Version, build ID, source commit, and digest recorded in manifest.
- [ ] SBOM, provenance, and signatures attached to the exact artifact.
- [ ] Hosted repositories separated by lifecycle; group endpoints reserved for consumers.
- [ ] Production group does not expose candidates that have not passed gates.
- [ ] Permissions for build publisher, promotion, UAT consumer, and production deploy are separated.
- [ ] Staging entitlement/version verified; endpoints follow instance Swagger.
- [ ] Staging source/destination share the same version policy.
- [ ] Unique tag identifies the entire build batch.
- [ ] Promotion happens only after test/security/approval gates.
- [ ] Artifacts are read back after every promotion and digests match incoming.
- [ ] Docker deployed by digest; Docker staging limitations accounted for.
- [ ] Configs/secrets/environment inputs injected at runtime, not baked into artifacts.
- [ ] Fallback copy includes read-back hashes and idempotent retries.
- [ ] Failed candidates quarantined/dropped by exact build tag.
- [ ] Cleanup does not delete active releases or rollback candidates.
- [ ] Production deployment records include digest, build ID, config revision, and approver.
- [ ] Rollback uses saved artifacts without rebuilding old source.
- [ ] Tests prove dev/UAT/prod digests are identical.

## Official References

1. [Sonatype — Staging](https://help.sonatype.com/en/staging.html): hosted repositories, component tags, REST move/delete workflows, supported formats, and Docker/version policy limitations.
2. [Sonatype — Staging Concepts](https://help.sonatype.com/en/staging-concepts.html): promotion lifecycle, group endpoints, metadata tagging, CI-driven stage transitions, and cleanup.
3. [Sonatype — Nexus Repository Pro Features](https://help.sonatype.com/en/nexus-repository-pro-features.html): Staging/Build Promotion entitlement.
4. [Sonatype — Nexus Repository Maven Plugin](https://help.sonatype.com/en/nexus-repository-maven-plugin.html): staging deploy/move/delete Maven goals and Java compatibility.
5. [Sonatype — Upgrading Staging](https://help.sonatype.com/en/upgrading-staging.html): differences between Nexus 2 and Nexus 3 staging.
6. [Sonatype — Component Lifecycle Best Practices](https://help.sonatype.com/en/component-lifecycle-best-practices.html): lifecycle, tagging, cleanup, and retention.
7. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): hosted repository deployment policies.
