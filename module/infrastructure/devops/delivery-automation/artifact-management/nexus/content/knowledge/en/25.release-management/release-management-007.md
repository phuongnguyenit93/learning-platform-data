# Recovering Applications Using Published and Verified Artifacts

## 1. Objectives and Scope

When a release causes a production failure, operations teams must restore the application to a stable state using a published, clearly identified, and verifiable artifact. Sonatype Nexus Repository stores, manages, and distributes artifacts; the deployment pipeline is responsible for selecting the version, downloading the right assets, verifying integrity/provenance, and redeploying to the environment.

This lesson belongs to the **Release Management** chapter and focuses on **recovering applications using published and verified artifacts**. It covers an auditable recovery workflow starting from release manifests, GAVs or Docker digests, checking checksums/signatures/provenance, downloading artifacts from Nexus, canary/rollback deployment, handling database compatibility, and verifying services after recovery.

After this lesson, you will be able to:

1. Identify a known-good release from metadata and pre-incident production evidence.
2. Select artifacts with the right repository, coordinates, version, assets, and digest.
3. Distinguish checksums, cryptographic signatures, provenance, and manifests.
4. Download components/assets from Nexus via repository URLs or REST APIs.
5. Recover Maven, Docker, and other release packages by format.
6. Check schema/database/configuration compatibility before rolling back binaries.
7. Redeploy via canary/blue-green or controlled rollback.
8. Verify health, smoke tests, dependencies, and behavior post-deployment.
9. Document incident timelines, artifact identities, and recovery outcomes.

> **Scope:** Nexus Repository is the source of published artifacts. This lesson assumes the application and deployment infrastructure have their own pipelines/orchestrators. Nexus does not roll back production applications merely by selecting a component; it must be coordinated with Kubernetes, VM deployments, application servers, or the organization's release tooling.

## 2. Recovery Principle: Select a Known-Good Artifact

Do not choose a version merely because it has a lower version number or the `latest` tag. A recovery build must have evidence showing it was previously approved and operated cleanly in the target environment.

Evidence sources can include:

- The release manifest stored alongside the release by the pipeline.
- Corresponding Git tag and source commit.
- Build ID, workflow run, and approval record.
- GAV/version, repository, and asset paths in Nexus.
- SHA-256 or Docker image digest.
- Signature, SBOM, and provenance attestation if required by the organization.
- Deployment history and health metrics from the previous release.

Select the most recent version that ran stably and is compatible with the current database and configuration. If the faulty release affects only one service, assess dependency scope before rolling back the entire system.

### 2.1. Recovery Flow Model

~~~mermaid
flowchart TD
    A["Detect incident / faulty release"] --> B["Freeze rollout and capture current state"]
    B --> C["Select known-good release from manifest"]
    C --> D["Identify artifact in Nexus"]
    D --> E["Download asset / image by version or digest"]
    E --> F["Verify checksum, signature, provenance"]
    F --> G{"Evidence valid?"}
    G -->|No| H["Halt recovery, investigate artifact/source"]
    G -->|Yes| I["Check DB/config/runtime compatibility"]
    I --> J["Deploy canary or rollback per runbook"]
    J --> K["Health + smoke + business tests"]
    K --> L{"Service stable?"}
    L -->|No| M["Roll back further / shift traffic to safe version"]
    L -->|Yes| N["Open traffic and monitor"]
    N --> O["Save evidence, timeline, and post-incident review"]
~~~

### 2.2. Distinguishing Types of Evidence

| Evidence | Question answered | Limitation |
|---|---|---|
| Version/GAV/tag | Which release is this? | Identifiers can be reused if policies are weak |
| SHA-256 | Do downloaded bytes match hashed bytes? | Requires a trusted hash source |
| Docker digest | Which manifest/image content is identified? | Does not independently prove who published it |
| Digital signature | Did a trusted signing key sign this content? | Requires trust/key/revocation management |
| Provenance attestation | From which source/workflow was the artifact built? | Requires verifying signer, identity, and policy |
| SBOM | Which dependencies does the artifact declare? | Does not independently prove artifact safety |
| Release approval | Was the version authorized for release? | Must link to the exact artifact digest/version |

Checksums detect content changes relative to a reference value; signatures/provenance strengthen verification of the publishing origin. Never rely on a checksum served from the same untrusted channel as sole proof.

## 3. Standardizing Release Manifests Before an Incident Occurs

Every release should generate an immutable manifest stored with the release record or deployment management system. Example:

~~~yaml
release:
  service: orders-api
  environment: production
  version: 2.7.4
  source:
    repository: https://github.com/acme/orders-api
    commit: 7c3a91e7d9...
    tag: v2.7.4
  build:
    workflow: release.yml
    run_id: 18420571
    built_at: "2026-10-18T09:32:00Z"
  artifact:
    format: maven2
    repository: maven-releases
    group_id: com.acme.platform
    artifact_id: orders-api
    version: 2.7.4
    assets:
      - path: com/acme/platform/orders-api/2.7.4/orders-api-2.7.4.jar
        sha256: "REPLACE_WITH_REAL_SHA256"
      - path: com/acme/platform/orders-api/2.7.4/orders-api-2.7.4.pom
        sha256: "REPLACE_WITH_REAL_SHA256"
  verification:
    signature: "signature-or-attestation-reference"
    sbom: "sbom-reference"
  deployment:
    image_digest: null
    config_revision: "prod-config-9f17"
    database_schema: "orders-schema-42"
~~~

This is an organization-managed illustrative structure, not a mandatory Nexus schema. Never leave placeholders like `REPLACE_WITH_REAL_SHA256` in production manifests; replace them with real digests computed by the pipeline at publish time.

Manifests must link release identity to live assets in Nexus: repository name and format; component identity (Maven GAV, package name/version, or Docker image); asset paths and per-file checksums; Docker manifest digest; source commit/tag, build run, and build time; signature/SBOM/provenance references; approval/change records and deployed environments; and config revision and database schema compatibility.

Store manifests in a location with proper retention, backed up independently of the active deployment, and protected against edit/delete.

## 4. Selecting a Known-Good Artifact from Release History

### 4.1. Capturing Pre-Incident State

Before changing deployments, record the currently running services/pods/VMs and artifact versions/digests; the latest release and failure onset time; deployment ID, Git commit, and configuration revision; database schema version and executed migrations; image tag/digest or Maven coordinates; instance count, traffic routing, and health/error rates; as well as concurrent changes in secrets, network, dependencies, and feature flags.

Never delete old deployments or the faulty release before capturing logs/metrics and preserving investigative evidence.

### 4.2. Selecting the Release

| Criterion | Faulty release | Rollback candidate |
|---|---|---|
| Version | 2.7.5 | 2.7.4 |
| Source commit | New commit | Stably deployed commit |
| Artifact identity | Specific GAV/digest | Specific GAV/digest |
| Production history | Recently released | Previously ran stably |
| DB schema | Added new migration | Compatible with current schema? |
| Config | New revision | Compatible with active config? |
| Verification | Checksum/signature | Checksum/signature/provenance available |
| Decision | Stop rollout | Select if compatibility holds |

Select a candidate only after operators verify full identity and runtime prerequisites. Never guess version names from dashboards or mutable tags.

## 5. Identifying Components and Assets in Nexus

Nexus distinguishes **components** and **assets**. One component can contain multiple related assets:

- A Maven component may include POM, JAR, source JAR, javadoc, and checksum/signature files sharing a GAV.
- A Docker component is a manifest/tag; layers are blobs referenced by the manifest.
- A Raw component may correspond to a file/object depending on format.

Consequently, downloading only the JAR while omitting the POM or metadata/signature files can leave a release incomplete. Inspect the release manifest for all mandatory assets.

### 5.1. Maven Coordinates

~~~text
groupId    = com.acme.platform
artifactId = orders-api
version    = 2.7.4
packaging  = jar
~~~

Typical path layout:

~~~text
com/acme/platform/orders-api/2.7.4/orders-api-2.7.4.jar
com/acme/platform/orders-api/2.7.4/orders-api-2.7.4.pom
~~~

Check classifiers and extensions if the release includes sources, javadoc, test fixtures, or signatures. Never mistakenly pull a snapshot with the same base version.

### 5.2. Docker Images

Do not record only the image tag. Tags are mutable aliases; digests identify manifest content:

~~~text
repo.example.com/docker-release/orders-api:2.7.4
repo.example.com/docker-release/orders-api@sha256:<manifest-digest>
~~~

Release records should store both the tag for readability and the digest for exact-content deployment. Even if a tag has been updated, the digest still specifies the content to restore, provided the registry retains the corresponding manifest/layers.

### 5.3. Inspecting Search Results

The Search API can find components or assets by repository, group, name, version, and format-specific fields. Asset results include repository, path, download URL, and checksums provided by Nexus. For a single asset, the Search and Download Asset endpoint can redirect to that asset's download URL.

Endpoints to verify in your instance's runtime OpenAPI spec:

~~~text
GET /service/rest/v1/search
GET /service/rest/v1/search/assets
GET /service/rest/v1/search/assets/download
GET /service/rest/v1/components
GET /service/rest/v1/assets
GET /service/rest/v1/assets/{id}
GET /service/rest/v1/components/{id}
~~~

Do not assume all endpoints or query parameters are identical across every build. Inspect the runtime spec before automating.

## 6. Downloading Artifacts from Nexus

### 6.1. Downloading via Repository URL

This is straightforward for a known path:

~~~bash
NEXUS_BASE="https://repo.example.com"
REPOSITORY="maven-releases"
ASSET_PATH="com/acme/platform/orders-api/2.7.4/orders-api-2.7.4.jar"

curl --fail --location --silent --show-error \
  --connect-timeout 10 \
  --max-time 300 \
  --output orders-api-2.7.4.jar \
  "${NEXUS_BASE}/repository/${REPOSITORY}/${ASSET_PATH}"
~~~

If the repository requires authentication, supply credentials from a secret manager via an appropriate mechanism. Never put literal usernames/passwords in scripts, URLs, or command logs.

### 6.2. Downloading Assets via REST Search API

When you only know coordinates and want to confirm the asset, use the Search API to narrow results. Illustrative Maven example:

~~~bash
curl --fail --silent --show-error --get \
  --user "$NEXUS_READ_USER:$NEXUS_READ_PASSWORD" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "group=com.acme.platform" \
  --data-urlencode "name=orders-api" \
  --data-urlencode "version=2.7.4" \
  --data-urlencode "maven.extension=jar" \
  "https://repo.example.com/service/rest/v1/search/assets"
~~~

Parse the response and verify it matches only the exact asset needed for recovery. Never blindly pick the first item if search returns multiple classifiers/extensions or multiple repositories.

You can use Search and Download Asset if the operation is published in your runtime spec and filters guarantee a single result:

~~~bash
curl --fail --location --silent --show-error --get \
  --user "$NEXUS_READ_USER:$NEXUS_READ_PASSWORD" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "group=com.acme.platform" \
  --data-urlencode "name=orders-api" \
  --data-urlencode "version=2.7.4" \
  --data-urlencode "maven.extension=jar" \
  "https://repo.example.com/service/rest/v1/search/assets/download" \
  --output orders-api-2.7.4.jar
~~~

Search and Download Asset redirects to the asset download URL. Pass `--location` so `curl` follows redirects. If filters match multiple assets, the endpoint cannot uniquely resolve the desired asset; refine the query.

### 6.3. Pagination for Large Inventories

The Assets API returns pages and continuation tokens. When inventorying or searching assets in large repositories:

1. Call the endpoint with repository and filters.
2. Process items in the current page.
3. Save `continuationToken`.
4. Request the next page per the API contract.
5. Stop when the token is null/absent.
6. Deduplicate and log total pages/items.

Never treat the first page as the entire repository. Pagination defaults/behaviors can differ by endpoint and version.

## 7. Verifying Integrity and Provenance Before Deployment

### 7.1. Checking Checksums

Compute the checksum of the downloaded file:

~~~bash
sha256sum orders-api-2.7.4.jar
~~~

Compare against the SHA-256 in the stored/approved release manifest. If Nexus responses provide SHA-1 or MD5, they can serve as supplementary checks against transit corruption, but prefer SHA-256 or stronger algorithms per security policy.

Example validating a file against the manifest:

~~~bash
printf '%s  %s\n' "$EXPECTED_SHA256" "orders-api-2.7.4.jar" | sha256sum --check
~~~

The result must be OK. If checksums mismatch, do not deploy that artifact; inspect the manifest, repository metadata, and audit logs; compare checksums from independent release records/signatures; open an integrity incident; and never update expected checksums just to make the check pass.

### 7.2. Verifying Digital Signatures

If the release has a detached signature, verify it using a public key or trust policy managed independently of the artifact:

~~~bash
gpg --verify orders-api-2.7.4.jar.asc orders-api-2.7.4.jar
~~~

Verify the signer's fingerprint resides in an approved trust store/key inventory, check expiry/revocation, and understand signature semantics. Never download a public key from the same directory as the artifact and trust it immediately without verifying its fingerprint independently.

### 7.3. Verifying Provenance and SBOMs

If the organization publishes provenance/SBOMs, confirm the subject digest in the attestation matches the SHA-256/image digest; verify signer/workflow identity and repository/source commit; verify the build workflow complies with policy; cross-check Git tag and commit against the release manifest; and inspect the SBOM to assess dependencies/vulnerabilities relevant to the incident.

An artifact with a valid checksum can still have been built from untrusted source code. Integrity and provenance answer two distinct questions.

## 8. Recovering a Maven Release

A Maven release comprises a GAV and one or more assets. Procedure:

1. Verify GAV from the release manifest.
2. Locate the component in Release Hosted.
3. List all assets of the component.
4. Download required JAR/POM/classifiers/signatures.
5. Verify checksums of every asset.
6. Confirm dependencies/POM resolve through the Maven Group.
7. Deploy the JAR or run the Maven/Gradle deployment pipeline to deploy the app.

If the application is packaged as an executable JAR:

~~~bash
java -jar orders-api-2.7.4.jar
~~~

This example only applies when the app is designed to run directly. In production, use your existing service manager/container/orchestrator, externalized config, secret injection, and standard health checks.

### 8.1. Do Not Recover Only the JAR

A Maven component may include POM, sources, javadoc, signatures, and other assets. Runtime or downstream pipelines may require exact POM/dependency metadata. Record checksums for each asset and verify the asset set is complete.

Never edit a release POM in Nexus to work around dependency issues. If release metadata is flawed, address it via a new release or an audited correction workflow.

## 9. Recovering a Docker Image

Docker images are identified by registry path and manifest digest:

1. Read image name, tag, and digest from the deployment/release manifest.
2. Verify the registry/repository still retains the manifest and layers.
3. Verify the digest before pulling/deploying.
4. Pull by digest rather than by tag alone.
5. Deploy the selected image digest.
6. Run health/smoke checks before shifting traffic.

Example:

~~~bash
docker pull repo.example.com/docker-release/orders-api@sha256:REPLACE_WITH_DIGEST
~~~

Replace `REPLACE_WITH_DIGEST` with the actual digest from a trusted manifest. Never use placeholders in production commands.

If deployment tooling only accepts tags, verify the tag currently points to the expected digest before using it and lock redeploys/mutable aliases per policy. The `latest` tag is never proof of release identity.

### 9.1. Multi-Architecture Images

For multi-architecture manifest lists/indexes, verify both the index digest and the corresponding platform manifest digest. An index digest may reference `amd64`/`arm64` manifests. Ensure target runners/nodes pull the right platform and all layers remain in the registry.

Never delete old tags or run cleanup during recovery; shared manifests/layers can impact multiple images.

## 10. Database and Backward Compatibility

Rolling back a binary does not guarantee rolling back the entire application. Database migrations may have advanced to a schema the old binary cannot understand.

| Migration pattern | Binary rollback feasibility | Handling approach |
|---|---|---|
| Additive, backward-compatible | Usually possible | Old and new versions read/write under a tested contract |
| Expand-contract | Possible during expand phase | Do not drop old columns/APIs before the rollback window closes |
| Destructive (drop/rename/change type) | Often impossible | Requires forward fix or restoring a tested DB backup |
| One-way data transformation | High risk | Require backups, reversible migrations, or a recovery plan |

### 10.1. Expand-Contract

1. **Expand:** add new columns/indexes/APIs while preserving the old schema.
2. Deploy a version able to read both old and new schemas.
3. Shift traffic/writes as planned.
4. Confirm no old binaries still depend on old structures.
5. **Contract:** remove/alter old structures only after the rollback window ends.

If a release fails after a destructive migration, pause and evaluate DB backup/PITR. Never run untested down-migrations directly against production data.

### 10.2. Configuration and Secrets

Artifacts should contain only built executables/packages; environment-specific configs and secrets are injected from configuration/secret managers.

When rolling back, align the config revision compatible with the old binary; feature flags and compatibility modes; secret/schema/API contracts; runtime/JDK/base image and sidecar dependencies; and network routes, service discovery, and message schemas.

Never roll back a secret/password to a compromised value simply because the prior release used it.

## 11. Controlled Deployment Rollback

### 11.1. Stop the Bleeding

1. Halt the ongoing rollout.
2. Preserve recent deployments/pods/logs/metrics and events.
3. Disable faulty feature flags or routes if that is the lowest-risk mitigation.
4. Identify affected services and traffic.
5. Notify the incident commander/owner per runbook.

Do not change binaries, config, DB, and network simultaneously without understanding the root cause; simultaneous changes obscure which factor resolved the issue.

### 11.2. Canary or Blue-Green

~~~mermaid
flowchart LR
    T["Verified artifact"] --> C["Deploy canary"]
    C --> H["Health + smoke + metrics"]
    H --> Q{"Pass?"}
    Q -->|No| R["Stop canary / retain current traffic"]
    Q -->|Yes| P["Progressive traffic shift"]
    P --> M["Monitor error rate and latency"]
    M --> F{"Stable?"}
    F -->|No| R
    F -->|Yes| A["Complete rollback"]
~~~

When blue-green is feasible, deploy the verified artifact to the green environment, run tests, then switch traffic. Retain the blue version as a fallback if green fails.

### 11.3. Kubernetes Example

If the release deploys via Deployment with a verified image identity:

~~~bash
kubectl set image deployment/orders-api \
  orders-api=repo.example.com/docker-release/orders-api@sha256:EXPECTED_DIGEST

kubectl rollout status deployment/orders-api --timeout=180s
~~~

Commands are illustrative; substitute actual namespace, container name, and digest. Before running, verify the right cluster/context, RBAC permissions, and rollout strategy. A GitOps controller can modify manifests in the source of truth rather than mutating directly with `kubectl`.

Do not assume `kubectl rollout undo` always selects the verified artifact; it relies on revision history and might point to mutable tags. Compare manifest image digests before accepting.

## 12. Post-Recovery Verification

Consider recovery complete only after operational evidence passes:

### 12.1. Health Checks

- Processes/pods are ready with sufficient replicas.
- Dependencies such as database/cache/message broker are reachable.
- Error rates and restart/crash rates return within thresholds.
- CPU/memory/latency show no anomalies.
- Liveness/readiness endpoints respond properly.

### 12.2. Smoke Tests

Test critical business flows, not merely HTTP 200:

| Group | Example |
|---|---|
| Authentication | Valid tokens/sessions, accurate authorization |
| Read path | Query existing records |
| Write path | Create a cleanable test record |
| Integration | Send/receive messages, call downstream services |
| Artifact dependency | Module/service pulls exact release dependencies |
| Background jobs | Schedulers/consumers continue processing |
| Data integrity | No data loss/duplication beyond thresholds |

Avoid operations with production side effects in smoke tests unless dedicated test data/cleanup paths exist.

### 12.3. Matching Deployment Identity

After deployment, read the running image digest or application version from runtime and compare against the recovery manifest. Record artifact version, digest/checksum, and repository; deployment ID/environment/cluster; start time/rollout result/traffic-shift timestamps; before/after health metrics; smoke-test results; and verifier.

If runtime reports the right version but a different digest, do not consider recovery passed.

## 13. If the Artifact Is Missing from Nexus

Assets may have been cleaned up, accidentally deleted, or affected by a blob/database issue. Execute:

1. Search by exact coordinates/path/version and repository.
2. Check release manifests, artifact retention, and audit records.
3. Inspect the Hosted repository, not just Group/Proxy.
4. Check asset pagination and search filters.
5. Check Nexus backup/restore per its dedicated runbook.
6. Locate the release in an organization-approved mirror/replica or immutable registry backup.

Never pull artifacts from a developer's or CI runner's local cache as a default fallback. Use such copies only with independent provenance, valid checksums/signatures, and incident approval.

Never write directly into blob store filesystems or manually edit the metadata database to restore an artifact. Perform restores through procedures supported by Nexus/backup systems; verify database/blob store consistency after recovery.

## 14. Troubleshooting Recovery

| Symptom | Possible cause | Resolution |
|---|---|---|
| Search cannot find release | Wrong repository/filter/version or asset cleaned up | Check manifest, Hosted repository, pagination, and audits |
| Search returns multiple same-named assets | Different classifiers/extensions or repositories | Select by coordinates + path + repository; never take the first item |
| Download returns 401 | Missing/invalid/expired credentials | Use a valid read-only recovery principal |
| Download returns 403 | Missing read privilege | Grant read/browse on exact repository scope |
| Download 404 | Wrong path/context or asset absent | Use `downloadUrl` from Search/Assets API |
| SHA-256 mismatch | Wrong file downloaded, artifact corruption, or wrong manifest | Halt deploy, investigate checksum source and asset |
| Signature invalid | Wrong key, altered file, or mismatched signature | Verify signer/fingerprint and re-fetch asset |
| Docker digest unavailable | Manifest/layers cleaned up or wrong registry | Check retention, replication, and manifest inventory |
| Image tag matches but content wrong | Mutable tag changed digest | Pull/deploy by manifest-verified digest |
| Maven dependency resolution fails | Missing POM/assets or Group membership/cache | Check complete component and repository members |
| Old app fails to start after rollback | JDK/runtime/config incompatibility | Restore compatible runtime/config; check startup logs |
| Old binary errors against database | Non-backward-compatible migration | Forward fix or restore DB per approved recovery plan |
| Rollout healthy but business flow fails | Only checked liveness, skipped business smoke tests | Run integration/synthetic tests and limit traffic |
| Nexus Group hides newly published artifact | Group membership/order/cache or wrong Hosted | Check members, component paths, and metadata caches |

## 15. Lab Exercise: Rolling Back a Faulty Release to a Verified Artifact

**Context:** `orders-api` version 2.7.5 was just deployed and triggered spiking errors. Release 2.7.4 ran stably previously. Nexus hosts Maven Release Hosted and Docker Release Hosted. The system uses PostgreSQL; version 2.7.5 added an additive schema migration.

### Task A — Identify Candidate

1. Halt the 2.7.5 rollout and record current state.
2. Locate the 2.7.4 release manifest.
3. Cross-check Git tag, commit, GAV, and image digest.
4. Confirm 2.7.4 previously ran in production and holds approval.
5. Confirm the 2.7.5 migration is additive and maintains backward compatibility.

### Task B — Download and Verify

1. Download the JAR/POM or image 2.7.4 from Nexus Release Hosted.
2. Verify exact repository/path/version.
3. Compute SHA-256 or verify Docker digest.
4. Verify signatures/provenance if present on the release.
5. Record evidence and verifier.

### Task C — Deploy

1. Check config revision and runtime JDK/base image.
2. Deploy 2.7.4 to canary/green environment.
3. Run health, smoke, and business integration tests.
4. Shift traffic incrementally.
5. Monitor error rate, latency, saturation, and database errors.
6. Retain the 2.7.5 deployment/logs for root-cause analysis.

### Task D — Close the Incident

1. Record actual post-rollback version/digest.
2. Record deployment start/finish and traffic shifts.
3. Save checksum/signature evidence.
4. Ensure no automated job re-rolls out 2.7.5.
5. Open follow-ups for fixing 2.7.5, test coverage, and migration policy.

### Deliverables

| Evidence | Requirement |
|---|---|
| Incident timeline | Detection, stop rollout, rollback, and recovery |
| Known-good manifest | Release 2.7.4 with source/build identity |
| Artifact evidence | Repository, GAV/tag, path, and digest |
| Integrity evidence | SHA-256/signature/provenance verification |
| Compatibility review | DB/config/runtime compatibility |
| Deployment evidence | Canary/blue-green rollout and traffic shift |
| Validation | Health, smoke, and business tests pass |
| Audit | Executor, approver, and outcome |

**Pass criteria:** recovered the exact previously released, traceable artifact; valid checksums/digests; compatible database/config; service passed health and business tests; and deployment records accurately reflect the live version.

## 16. Production Recovery Checklist

- [ ] Incident commander/owner and service scope identified.
- [ ] New rollout halted; pre-change state/logs/metrics preserved.
- [ ] Known-good release chosen from manifest and deploy history.
- [ ] Version, GAV/path, or Docker digest precisely identified.
- [ ] Repository is an approved source with suitable retention.
- [ ] All required assets of the component downloaded.
- [ ] SHA-256 or digest matches trusted manifest.
- [ ] Signatures/provenance checked per policy if present.
- [ ] SBOM/vulnerability impact reviewed when relevant to the incident.
- [ ] Database migration backward compatibility verified.
- [ ] Config revision, secrets, and runtime compatible with old artifact.
- [ ] Backup/PITR verified in case DB rollback becomes necessary.
- [ ] Deployed via canary/blue-green or controlled runbook.
- [ ] Health, smoke, and business tests pass.
- [ ] Runtime version/digest matches recovery manifest.
- [ ] Traffic and metrics stable throughout observation window.
- [ ] Faulty release and evidence preserved for investigation.
- [ ] Incident timeline, approvals, and recovery outcome recorded.
- [ ] Cleanup will not delete artifacts/deployments needed for further rollback.

## 17. Official References

1. [Sonatype — Assets API](https://help.sonatype.com/en/assets-api.html): list assets, continuation tokens, download URLs, and checksum metadata.
2. [Sonatype — Components API](https://help.sonatype.com/en/components-api.html): component/asset identity and upload/component format behavior.
3. [Sonatype — Search API](https://help.sonatype.com/en/search-api.html): searching components/assets and Search and Download Asset.
4. [Sonatype — Download Artifacts Using URI](https://help.sonatype.com/en/download-artifacts-using-uri.html): direct download via repository-specific URI.
5. [Sonatype — How Components are Defined](https://help.sonatype.com/en/nexus-repository-component-definitions.html): components, assets, Maven GAV, and Docker manifests/tags/layers.
6. [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html): invalidate cache and rebuild search index; distinguishing cached vs. stored data.
7. [Sonatype — API Reference](https://help.sonatype.com/en/api-reference.html): verifying endpoints and schemas for a Nexus instance/build.
8. [SLSA — Provenance](https://slsa.dev/spec/v1.1/provenance): provenance model and subject digests.
9. [NIST — Secure Software Development Framework (SSDF)](https://csrc.nist.gov/Projects/ssdf): secure software release management and process evidence.

**Takeaway:** Recovery starts with a known-good release backed by a manifest, source/build identity, and deployment history. Locate the exact component/asset in Nexus, download from an approved repository, and verify checksums/digests and signatures/provenance before deploying. Verify database migrations, configuration, and runtime compatibility; deploy via canary/blue-green; verify health alongside business flows; and reconcile the live digest/version. Preserve evidence and the faulty release for investigation; never delete or overwrite artifacts to mask an incident.
