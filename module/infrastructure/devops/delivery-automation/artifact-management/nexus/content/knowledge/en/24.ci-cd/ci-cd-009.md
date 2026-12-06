# Verifying Publish Results Before Allowing Deployment to Proceed

## 1. A Successful Publish Is Not Enough to Deploy

In CI/CD, build steps often end by uploading artifacts to Sonatype Nexus Repository. However, the upload result is only one part of release readiness. A successful HTTP response does not prove the artifact was stored in the right repository, at the right version, with all required assets, proper metadata, or that consumers can download it via the endpoint used by deployment environments.

For example, a pipeline might upload a JAR successfully while missing the POM; `npm publish` might update metadata while the tarball is unreachable; `docker push` might finish uploading layers without verifying the manifest digest; or an artifact might sit in a hosted repository while the group endpoint used for deployment does not yet expose that repository.

This lesson belongs to the **CI/CD** chapter of the Sonatype Nexus Repository operations module. Its goal is to design a release gate that verifies publish results with independent evidence before allowing artifact deployment or promotion.

After this lesson, you will be able to:

1. Distinguish a publish response from actual artifact state.
2. Verify repositories, components, assets, versions, metadata, and checksums.
3. Check artifacts via both direct hosted URLs and consumer/group endpoints.
4. Handle differences across Maven, npm, Docker, and Raw.
5. Bind verification to source commits, CI runs, tags, digests, and build provenance.
6. Block deployment when assets are missing, digests mismatch, versions are wrong, or consumers cannot download.
7. Integrate tagging/staging/promotion into release workflows when supported by entitlement.
8. Design retries and resumes to avoid duplicate publishing or deploying on lost responses.

> **Principle:** Allow deployment to proceed only when artifact identity, metadata, integrity, and consumer accessibility all match the pipeline-approved release manifest.

## 2. Three Layers of Required Evidence

~~~mermaid
flowchart TD
  A["CI build and test"] --> B["Publish to Nexus hosted"]
  B --> C{"Valid upload response?"}
  C -->|No| X["STOP - log publish error"]
  C -->|Yes| D["Search component/asset in Nexus"]
  D --> E{"Identity and metadata valid?"}
  E -->|No| Y["STOP - investigate state"]
  E -->|Yes| F["Download via consumer endpoint"]
  F --> G["Verify checksum/digest and content"]
  G --> H{"All assertions PASS?"}
  H -->|No| Z["STOP - do not deploy"]
  H -->|Yes| I["Approve / promote / deploy"]
~~~

| Evidence Layer | Question | Example |
|---|---|---|
| Publish acknowledgement | Did Nexus accept the upload request? | HTTP 204 from Components API |
| Repository verification | Did the right artifact appear in the repository? | Component/asset search, coordinates, version, checksum |
| Consumer verification | Can real consumers download the right artifact? | Maven resolve, `npm pack`, Docker pull by digest, Raw GET |

Do not collapse these three layers into a single condition of "`curl` returned exit code 0". Each layer has its own failure modes and must produce corresponding logs.

## 3. Defining Release Identity Before Publishing

The pipeline needs to generate a stable release identity before calling Nexus. This identity is used end-to-end from build to deployment.

A minimal release manifest may look like:

~~~yaml
release:
  product: "payment-api"
  version: "4.8.1"
  source:
    repository: "https://git.example.org/platform/payment-api"
    commit: "FULL_COMMIT_SHA"
  build:
    pipeline: "payment-api-release"
    runId: "84271"
    runAttempt: 1
    createdAt: "2026-11-30T10:20:00+07:00"
  target:
    format: "maven2"
    hostedRepository: "maven-incoming"
    consumerRepository: "maven-public"
  component:
    groupId: "com.acme.payments"
    artifactId: "payment-api"
    version: "4.8.1"
  assets:
    - path: "payment-api-4.8.1.jar"
      sha256: "ACTUAL_SHA256"
      size: 4812390
    - path: "payment-api-4.8.1.pom"
      sha256: "ACTUAL_SHA256"
      size: 2841
~~~

This is a pipeline-owned example schema, not a fixed Nexus schema.

The manifest should record product/component, version, format, publish repository, coordinates or image tag/digest/path, source commit, CI run ID, expected asset list, SHA-256/SHA-512, consumer endpoint, and approval/build tag if staging is used.

Do not use filename as the sole identifier. Maven coordinates, npm package name/version, Docker manifest digests, and Raw paths have distinct semantics.

## 4. Verifying the Upload Response

### 4.1. Do Not Assume Every Upload Returns the Same Status

The Components API provides the endpoint:

~~~text
POST /service/rest/v1/components?repository={repository-name}
~~~

Per Sonatype documentation, a successful upload through this endpoint can return **HTTP 204 No Content**. The response has no body, so pipelines must not attempt to parse JSON or expect a component ID.

Other operations/clients may return 200/201 or other statuses depending on endpoint/version. Check the OpenAPI spec of your exact Nexus instance and write assertions matching the API being called.

### 4.2. Curl Example Checking Status

~~~bash
set -euo pipefail

URL="https://nexus.example.org/service/rest/v1/components?repository=maven-incoming"

STATUS="$(
  curl --silent --show-error \
    --output upload-response.txt \
    --write-out '%{http_code}' \
    --user "$NEXUS_USER:$NEXUS_PASSWORD" \
    --form "maven2.groupId=com.acme.payments" \
    --form "maven2.artifactId=payment-api" \
    --form "maven2.version=4.8.1" \
    --form "maven2.asset1=@target/payment-api-4.8.1.jar" \
    --form "maven2.asset1.extension=jar" \
    --form "maven2.asset2=@target/payment-api-4.8.1.pom" \
    --form "maven2.asset2.extension=pom" \
    "$URL"
)"

case "$STATUS" in
  204|200|201)
    printf 'Upload endpoint accepted request: HTTP %s\n' "$STATUS"
    ;;
  *)
    printf 'Upload failed: HTTP %s\n' "$STATUS" >&2
    cat upload-response.txt >&2
    exit 1
    ;;
esac
~~~

The status allowlist here is an example for a verified endpoint/version. If your instance's OpenAPI specifies a different response, adjust the allowlist to match the contract; do not blindly accept any 2xx.

Do not print responses that may contain sensitive information. Restrict permissions on response files and do not save secrets into pipeline artifacts.

### 4.3. Upload Privileges and Repositories

Sonatype documentation states that a user uploading components needs:
- `nx-component-upload`.
- Repository edit privileges matching the format/type/repository.

To view upload results in Browse/Search, the caller also needs appropriate browse/read privileges. Component upload applies to hosted repositories and fields depend on format.

If upload returns 403:
1. Check token/user and realm.
2. Check `nx-component-upload`.
3. Check repository edit privilege on the exact repository.
4. Check whether the repository type is hosted.
5. Check deployment policy and format requirements.

Do not fix 403 errors with admin credentials in pipelines.

## 5. Verifying Components and Assets in Nexus

### 5.1. Components and Assets Differ

A component is a format-level package unit; one component can have multiple assets. For example, a Maven component has a JAR, POM, sources JAR, and javadoc JAR. A Docker image has a manifest and layers/blobs. Raw primarily consists of files by path.

| Check Level | Verification |
|---|---|
| Repository | Exact hosted repository and online status |
| Component | Right format, name, version/coordinates |
| Asset | All required files present, correct extension/classifier/path |
| Integrity | Checksums match build outputs |
| Metadata | Tags/attributes/source/build references correct |
| Visibility | Consumer endpoint finds and downloads assets |

Successfully finding a component does not prove all assets are present. Finding a single asset does not guarantee component metadata is complete.

### 5.2. Search API

Nexus provides Search APIs for components/assets:

~~~text
GET /service/rest/v1/search
GET /service/rest/v1/search/assets
GET /service/rest/v1/search/assets/download
~~~

Query parameters vary by format and endpoint. Example searching for a Maven component by coordinates:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --get "https://nexus.example.org/service/rest/v1/search" \
  --data-urlencode "repository=maven-incoming" \
  --data-urlencode "group=com.acme.payments" \
  --data-urlencode "name=payment-api" \
  --data-urlencode "version=4.8.1" \
  -o search-result.json
~~~

Validate JSON against the actual schema; do not assume every format returns the same attributes. Use the appropriate Search/Components/Assets endpoint and use your exact version's OpenAPI as the contract.

### 5.3. Checking the Expected Asset List

For example, a pipeline requires two Maven assets:

~~~json
{
  "expectedAssets": [
    {
      "name": "payment-api-4.8.1.jar",
      "extension": "jar"
    },
    {
      "name": "payment-api-4.8.1.pom",
      "extension": "pom"
    }
  ]
}
~~~

Assertions should check repository, `groupId`, `artifactId`, `version`, JAR/POM, checksums, and absence of coordinates outside the release manifest. Do not rigidly compare total asset counts if the format can generate additional sidecar metadata/checksums. Explicitly compare required assets and forbidden assets.

## 6. Pagination: Do Not Stop at the First Page

Search, Components, and Assets APIs can return multiple pages. When a response includes a `continuationToken`, keep requesting with that token until the token is null.

~~~json
{
  "items": [
    {
      "id": "asset-id",
      "path": "com/acme/payments/payment-api/4.8.1/payment-api-4.8.1.jar"
    }
  ],
  "continuationToken": "opaque-token"
}
~~~

Rules:
- Keep filters identical across pages.
- Do not invent offsets if the API does not support them.
- Do not assume a fixed page size.
- Do not drop `continuationToken`.
- Do not reuse a token from a different query.
- Enforce time/page-count bounds and log the executed query.
- When resuming, store the token alongside the query identity; if data changes mid-paging, re-run the verification query once publishing settles.

If a pipeline reads only the first page, artifacts can be missed in large repositories. With unique release identities, query by specific coordinates/tags/versions to narrow the scope.

## 7. Integrity: Comparing Checksums of Actual Bytes

### 7.1. Compute Hashes at Build Time

~~~bash
sha256sum target/payment-api-4.8.1.jar
sha256sum target/payment-api-4.8.1.pom
~~~

Store hashes in the release manifest along with size and path. Never record sample hashes; capture them from actual build files.

### 7.2. Re-Download from Nexus and Compare

If the Assets API provides checksums, compare against local hashes. For real consumer evidence, download the asset via the consumer URL and recompute:

~~~bash
curl --fail --show-error --location \
  --user "$NEXUS_READ_USER:$NEXUS_READ_PASSWORD" \
  --output downloaded-payment-api.jar \
  "https://nexus.example.org/repository/maven-public/com/acme/payments/payment-api/4.8.1/payment-api-4.8.1.jar"

EXPECTED="$(awk '$2 == "target/payment-api-4.8.1.jar" {print $1}' SHA256SUMS)"
ACTUAL="$(sha256sum downloaded-payment-api.jar | awk '{print $1}')"

test -n "$EXPECTED"
test "$ACTUAL" = "$EXPECTED"
~~~

The example assumes `SHA256SUMS` was created by `sha256sum` with matching paths. In implementation, parse a structured manifest rather than relying on arbitrary filenames.

Do not assume `ETag` is always a SHA-256. ETags can be generated differently; use checksum APIs where the contract explicitly specifies the algorithm, or compute the hash directly from downloaded bytes.

### 7.3. Matching Hashes Do Not Prove Provenance

Checksums prove two byte sequences are identical. They do not prove who built the artifact or which source code produced it.

Stronger evidence needs to bind source commit, CI run ID and builder identity, workflow/version, dependency/SBOM scans, signed provenance/attestations where available, release approvals, and immutable artifact digests.

If an attacker alters both the artifact and an unsigned checksum/manifest, hash comparison will not detect the forged release origin.

## 8. Consumer Verification: Testing Through the Actual Endpoint Used

A common mistake is publishing to a hosted repository and checking only the direct hosted URL. In production, Maven/npm/Docker clients normally use a group or a different registry endpoint.

Release gates should run with a consumer identity having permissions equivalent to the deployment workload.

### 8.1. Maven

Hosted repositories are publish targets; group repositories may be the endpoints consumers use to resolve.

Test:
1. Query the component on hosted.
2. Use Maven to resolve the dependency via the group URL.
3. Confirm the right version resolves.
4. Verify the downloaded artifact's SHA-256 matches the manifest.
5. Attempt an unauthorized dependency to confirm authorization policies still apply.

~~~bash
mvn -B -U dependency:get \
  -Dartifact=com.acme.payments:payment-api:4.8.1 \
  -DremoteRepositories=nexus::default::https://nexus.example.org/repository/maven-public/
~~~

The command must run with the test consumer's `settings.xml`/credentials. Do not use an admin account.

### 8.2. npm

Test metadata and tarball from the consumer registry:

~~~bash
npm view @acme/payment-api@4.8.1 version \
  --registry=https://nexus.example.org/repository/npm-group/

npm pack @acme/payment-api@4.8.1 \
  --registry=https://nexus.example.org/repository/npm-group/
~~~

Verify package name/version in metadata and hash the downloaded tarball. Never assume an already-published version can be safely overwritten.

### 8.3. Docker/OCI

For containers, tags are mutable references; digests identify manifest bytes. Release gates should:
1. Push the image to the hosted registry.
2. Capture the post-push digest from output/client/API.
3. Verify the manifest/digest in the registry.
4. Pull via the Docker group/consumer endpoint.
5. Compare the consumer-pulled digest against the published digest.
6. Deploy by digest when immutable artifact pinning is needed.

~~~bash
docker push registry.example.org/team-a/payment-api:4.8.1
docker pull registry.example.org/team-a/payment-api:4.8.1
docker image inspect registry.example.org/team-a/payment-api:4.8.1
~~~

Inspect output structure varies by Docker version; extract `RepoDigests` for comparison rather than merely checking tag existence. For multi-architecture images, verify the manifest index and platform-specific manifests if required.

### 8.4. Raw

~~~bash
curl --fail --show-error --head \
  "https://nexus.example.org/repository/raw-downloads/releases/payment-api/4.8.1/manifest.json"

curl --fail --show-error --location \
  --output manifest.json \
  "https://nexus.example.org/repository/raw-downloads/releases/payment-api/4.8.1/manifest.json"
~~~

Check HTTP status, `Content-Length` if present, JSON fields, and SHA-256 of every file referenced in the manifest. For Raw groups, verify the path is not shadowed by another member having the same filename with different content.

## 9. Metadata, Tags, and Provenance

Nexus tagging can attach descriptive metadata to components. Tags help group artifacts of a logical build, such as pipeline name/run ID, release candidate, scan report, or SBOM reference.

Tag names should be short, follow a stable convention, be unique or namespaced, contain no secrets, and avoid oversized free-form text.

Example:

~~~text
build-payment-api-84271
release-payment-api-4.8.1
~~~

Metadata attributes can contain:

~~~json
{
  "sourceCommit": "FULL_COMMIT_SHA",
  "pipelineRun": "84271",
  "buildUrl": "https://ci.example.org/job/payment-api/84271",
  "sbomUrl": "https://evidence.example.org/payment-api/4.8.1/sbom.json",
  "provenanceUrl": "https://evidence.example.org/payment-api/4.8.1/attestation.json"
}
~~~

These are organization-defined attributes. Tags do not inherently prove links/SBOMs are trustworthy; pipelines must verify evidence and restrict permissions to modify tags/metadata.

## 10. Staging and Promotion After Verification

With entitlements supporting Staging, Nexus can organize workflows across hosted repositories such as incoming, UAT, and production. CI tags the build's components/assets and calls REST endpoints to move/promote them through repositories.

~~~text
incoming (hosted)
      |
      | publish + verify
      v
uat (hosted)
      |
      | integration / security / approval gates
      v
releases (hosted)
      |
      v
production consumer group
~~~

Benefits:
- Unverified candidates do not appear in production endpoints.
- Builds are grouped by tags.
- CI orchestrates promotion via API.
- Staging moves components between hosted repositories; Sonatype documentation notes artifacts are not duplicated into separate copies.
- Builds failing gates can be discarded and cleaned up per lifecycle.

Staging belongs to licensed Nexus entitlements; verify edition/license before designing. Do not assume all formats/repository topologies support moves identically; check specific APIs and formats.

### 10.1. Promotion Conditions

Promote only when publishing is acknowledged, components/assets are complete, checksums/digests match, consumer tests succeed, security/policy scans pass or have approved waivers, provenance/SBOM are stored, and approval is complete.

A Promotion API timeout does not imply failure. GET/list to check whether the artifact resides in the source or destination repository; do not blindly retry the move.

## 11. Release Gate: Explicit PASS/FAIL Decisions

| Gate | PASS Condition | FAIL Action |
|---|---|---|
| Build | Unit/integration tests pass | Do not publish |
| Publish | Status matches endpoint contract | Stop and save response |
| Repository | Component in exact repository/version | Stop, investigate upload |
| Assets | Required asset set complete | Do not promote |
| Metadata | Coordinates, tag, commit, pipeline ID match | Do not promote |
| Integrity | Downloaded checksum/digest matches | Incident per policy |
| Consumer | Resolve/pull/download via actual endpoint | Do not deploy |
| Security | Scan/policy gate passes or approved exception | Hold candidate |
| Approval | Valid release approval present | Do not promote |
| Deployment | Deploy exact immutable version/digest | Roll back if post-deploy verify fails |

Gates should fail closed on undetermined conditions. If Nexus/APIs do not respond, the state is `UNKNOWN`/`RETRYING`, never automatically flipped to `PASS`.

### 11.1. Suggested Pipeline States

~~~text
BUILDING
  -> BUILT
  -> PUBLISHING
  -> PUBLISHED_UNVERIFIED
  -> VERIFIED
  -> APPROVED
  -> PROMOTING
  -> RELEASED
  -> DEPLOYED

Failure states:
  PUBLISH_FAILED
  VERIFY_FAILED
  INTEGRITY_FAILED
  POLICY_BLOCKED
  PROMOTION_UNKNOWN
  DEPLOYMENT_FAILED
~~~

Only `VERIFIED` and `APPROVED` may transition to `PROMOTING`/`DEPLOYING` per policy. If the publish response is lost, use `PUBLISHING_UNKNOWN` and reconcile before retrying.

## 12. Retries and Reconciliation on Ambiguous Responses

### 12.1. Publish Timeout

1. Save CI run ID, repository, coordinates/path, and local digest.
2. Query Nexus by specific identity.
3. If the artifact exists with all assets, re-download and compare hashes.
4. If bytes match, mark `PUBLISHED_UNVERIFIED` and proceed to consumer verification.
5. If absent, confirm the previous request is no longer in flight before retrying.
6. If the same identity exists with a different digest, halt the pipeline and require the release owner to resolve the conflict.

### 12.2. Consumer Verification Timeout

GET/download is a read operation and can be retried with bounded backoff. Never transition to `PASS` until all bytes are received and the hash computation finishes.

### 12.3. Promotion Timeout

- List/search the build tag or component at both source and destination repositories.
- Compare component identity and digest.
- If the artifact is already at the destination, proceed to verify.
- If still at source with no running operation, retry per API contract.
- If state is undetermined, stop and require operator inspection.

Do not rely solely on HTTP 200/204 or the last pipeline log line; reconcile against actual Nexus state.

## 13. Protecting Credentials and Logs

- Use dedicated service accounts/tokens for CI publishers and consumer verification.
- Separate publisher roles from deployment puller/read-only roles.
- Never use admin credentials on runners.
- Pull secrets from the CI secret store; never hardcode them.
- Redact Authorization headers, npm tokens, Docker configs, and credential-bearing query strings.
- Limit retention of response bodies containing sensitive metadata.
- Log Nexus endpoints, repositories, and identities without logging secrets.
- Rotate/revoke tokens per owner and lifecycle.
- Maintain audit trails for publish, tag, promote, delete, and role changes.

Publisher identities and deploy consumer identities should be separate. This lets the pipeline test the actual read permissions of the target environment while reducing the risk that a publish token is used to deploy arbitrarily.

## 14. Sample Script: State-Based Release Gate

This is pseudo-shell illustrating the logic; component, asset, and checksum verification commands must be implemented for your specific format and exact Nexus instance OpenAPI.

~~~bash
set -euo pipefail

echo "1/5 Publish to hosted repository"
publish_artifact

echo "2/5 Verify repository metadata and required assets"
verify_component_identity
verify_expected_assets

echo "3/5 Verify integrity"
download_from_consumer_endpoint
verify_sha256

echo "4/5 Verify consumer can resolve the release"
consumer_smoke_test

echo "5/5 Mark release candidate as verified"
write_release_state "VERIFIED"
~~~

In implementation:
- Each function returns non-zero if an assertion fails.
- `publish_artifact` records only request acknowledgement.
- `verify_component_identity` checks repository, format, name/version/coordinates.
- `verify_expected_assets` compares the required asset set.
- `verify_sha256` downloads bytes from the consumer endpoint.
- `consumer_smoke_test` runs using read-only consumer credentials.
- `write_release_state` records evidence and operation IDs.

Do not log tokens or responses containing secrets. Do not let deploy jobs depend solely on an `UPLOAD_SUCCESS=true` variable; require a verification record containing digest and endpoint.

## 15. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Action |
|---|---|---|
| Upload returns 204 but Search misses component | Wrong repository/filter, visibility delay, or wrong query format | Query exact coordinates/repository, check API/UI |
| Upload returns 204 but POM/sources missing | Incomplete multipart fields/asset list | Compare expected assets with component response |
| Upload returns 403 | Missing `nx-component-upload` or repository edit | Check roles/privileges and hosted type |
| Upload succeeds but consumer gets 404 | Hosted not in group, wrong group endpoint/path | Check group members and URL |
| Maven resolves wrong version | Metadata/version policy or cache | Query metadata/versions and consumer cache |
| `npm view` sees version but `npm pack` fails | Tarball URL, auth, or missing asset | Check metadata tarball URL and download directly |
| Docker push succeeds but pull digest differs | Tag changed, multi-arch manifest, or different endpoint | Pin digest and compare manifest/index |
| Raw GET retrieves file with wrong hash | File altered or group serves another member | Download direct member and consumer group; compare checksums |
| Search returns partial results | Did not follow `continuationToken` | Page through until token is null |
| Consumer test 401/403 | Wrong credentials/permissions | Use actual read-only role, check realm |
| Promotion API times out | Server moved it but client lost response | Reconcile source/destination before retrying |
| Gate PASSES despite Nexus unresponsive | Script treats `UNKNOWN` as success | Fail closed and require evidence |
| Release reuses same version | Mutable artifact/redeploy | Enforce immutable versions/digests |
| CI logs leak token | Verbose mode or printed env/config | Redact, rotate secret, and audit access |

### 15.1. Investigation Procedure

1. Gather CI run ID, release manifest, repository, and artifact identity.
2. Save redacted upload status/response.
3. Query Search/Components/Assets APIs by exact coordinates.
4. Check full pagination.
5. Cross-check asset list and checksums.
6. Test download using the consumer identity through the intended production endpoint.
7. Check group membership, repository online state, and policies/quarantine.
8. If using staging, check tag/build and component location before/after promotion.
9. Classify error as publish, verification, integrity, authorization, or routing.
10. Retry or promote only after state is reconciled.

## 16. Lab Exercise: Release Gate for Four Formats

### Exercise A — Maven Component

1. Build JAR and POM.
2. Create a manifest containing `groupId`/`artifactId`/`version` and SHA-256.
3. Upload to Maven hosted.
4. Verify upload status per endpoint contract.
5. Search the component and check JAR/POM.
6. Download via Maven group using consumer credentials.
7. Compare SHA-256 and pass the gate.

### Exercise B — npm Package

1. Build package with fixed name/version.
2. Publish to npm hosted.
3. Run `npm view` through npm group.
4. Use `npm pack` to download tarball.
5. Check package name/version and integrity.
6. Deploy only if tarball and metadata match.

### Exercise C — Docker Image

1. Build image from a specific commit.
2. Push candidate tag to Docker hosted.
3. Capture manifest digest.
4. Pull via Docker group.
5. Compare `RepoDigests` with manifest.
6. Attach release metadata/tag and promote per supported workflow.
7. Deploy by digest, not solely by mutable tag.

### Exercise D — Raw Release

1. Create archive, manifest, and `SHA256SUMS`.
2. Upload to Raw hosted.
3. GET/HEAD via Raw consumer/group endpoint.
4. Download archive and manifest.
5. Verify SHA-256, file size, and version in manifest.
6. Block deployment if mandatory assets are missing or hashes differ.

### Exercise E — Simulating Response Failures

1. Force a client timeout after the server receives the upload.
2. Do not re-upload immediately.
3. Query Nexus by release identity.
4. Download the artifact and compare digests.
5. Mark verified if matching; if differing, raise a conflict.
6. Simulate a promotion timeout and reconcile source/destination.

### PASS Criteria

| Criterion | PASS When... |
|---|---|
| Identity | Coordinates/path/tag/version match manifest |
| Publish | Status matches endpoint contract |
| Repository | Component resides in target hosted repo |
| Assets | All required files exist |
| Metadata | Commit, pipeline ID, tag/provenance match |
| Integrity | Downloaded hash/digest matches |
| Consumer | Resolve/pull/download via actual endpoint |
| Security | Scans/approvals pass |
| Promotion | Moved only after verified/approved |
| Recovery | Timeouts reconciled before retrying |

## 17. Self-Check Questions

1. **What does HTTP 204 from the Components API mean?** The upload request was accepted and the response has no body; repository state must still be verified.
2. **Why is a successful upload not enough for deployment?** Assets may be missing, metadata wrong, bytes wrong, or consumers unable to access it.
3. **How do components and assets differ?** A component is the package identity; assets are files belonging to the component.
4. **Why test through a group endpoint?** Consumers usually use group/registry URLs rather than hosted publish URLs.
5. **Why must hashes be computed from downloaded bytes?** To prove the exact bytes received by consumers.
6. **Do checksums prove provenance?** No; trusted source/build identity and attestation are required.
7. **What should Docker pin when deploying?** Manifest digest, especially for mutable tags.
8. **When does Nexus pagination end?** When `continuationToken` is null.
9. **If an upload times out but the component already exists, what should you do?** Reconcile metadata and digest; do not blindly re-upload.
10. **What problem does Staging solve?** Isolating release candidates and moving components between hosted stages after quality gates.
11. **Can any format/repository be promoted arbitrarily?** No; verify entitlement, format, and supported APIs.
12. **Who should run consumer verification?** A read-only identity equivalent to the deployment consumer.
13. **What if Search returns only the first page?** Continue following `continuationToken` until null.
14. **Can an `UNKNOWN` verification be treated as `PASS`?** No; fail closed.
15. **What is the final condition to deploy?** Identity, assets, metadata, integrity, consumer access, security, and approval all pass.

## Official References

- [Sonatype – Components API](https://help.sonatype.com/en/components-api.html): uploading components, per-format fields, 204 responses, and component endpoints.
- [Sonatype – Uploading Components](https://help.sonatype.com/en/uploading-components.html): privileges, hosted-only uploads, and verifying results.
- [Sonatype – Assets API](https://help.sonatype.com/en/assets-api.html): searching assets, metadata, and pagination.
- [Sonatype – Search API](https://help.sonatype.com/en/search-api.html): searching components/assets and queries.
- [Sonatype – Pagination](https://help.sonatype.com/en/pagination.html): `continuationToken`.
- [Sonatype – Staging](https://help.sonatype.com/en/staging.html): build tags and moving/promoting between hosted repositories.
- [Sonatype – Staging Concepts](https://help.sonatype.com/en/staging-concepts.html): lifecycle, group endpoints, and CI-driven promotion.
- [Sonatype – Automation](https://help.sonatype.com/en/automation.html): REST APIs, Tagging API, and CI/CD workflows.
- [Sonatype – Component Lifecycle Best Practices](https://help.sonatype.com/en/component-lifecycle-best-practices.html): staging, tagging, metadata, and cleanup.

*Repositories, hostnames, coordinates, versions, digests, and CI runs in examples are illustrative. Endpoint schemas, response statuses, format fields, Staging entitlements, and behaviors must be verified using the OpenAPI of your exact Nexus instance. This is a release gate design; test with real credentials, endpoints, and package managers before production rollout.*
