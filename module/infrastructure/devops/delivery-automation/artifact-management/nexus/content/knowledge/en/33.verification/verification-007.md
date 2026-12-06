# Verifying Integrity and Metadata of Published Artifacts

An artifact is ready for release only when the team can confirm two things: the downloaded content matches the exact bytes produced, and the metadata accurately describes that artifact. In Sonatype Nexus Repository, verification must cover the repository, component, assets, package format, and the exact path used by actual consumers.

This article presents a verification workflow for artifacts stored in Nexus Repository Manager (Nexus). Examples cover Maven, npm, and Docker because each format represents metadata differently. Repository names, coordinates, and URLs in the examples are illustrative; replace them with your deployment environment's settings.

## 1. Objectives and concepts

**Integrity** indicates whether artifact content was altered, truncated, or corrupted during packaging, upload, storage, or download. The standard check computes a file checksum and compares it against a value generated from a trusted source prior to publishing.

**Metadata** describes the artifact and how it is identified. Metadata can include name, version, format, package coordinates, repository, filename, size, checksum, publish timestamp, uploader, and build details. In some formats, metadata also lives inside the package or manifest itself.

**Authenticity** answers whether the artifact was truly produced by the intended publisher. Checksums only prove two payloads are identical when the reference value is trusted. Digital signatures and provenance verify the signer's identity, source origin, and build process.

These three concepts are related but do not replace one another:

| Mechanism | What it confirms | What it does not prove on its own |
|---|---|---|
| SHA-256 or SHA-512 | Two copies have identical hash values | Who built the artifact or whether the artifact is safe |
| HTTPS/TLS | Connection to an authenticated server and data protected in transit | Whether artifact content matches the intended build |
| Digital signature | Content matches the signature and trusted public key | That source code or build process is bug-free |
| Provenance/attestation | Declared source and build attributes, verifiable per format | That the artifact has no vulnerabilities |
| Repository metadata | Artifact is stored and identified per repository-returned data | That the metadata always reflects release intent |

Accordingly, thorough verification combines independent checksums, identifying metadata, signatures or provenance when available, and test downloads through the exact path consumers will use.

## 2. Artifact model in Nexus

In Nexus Repository Manager, distinguish three layers:

- **Repository** is a storage area or access point defined by format and policies. Hosted repositories store internally published artifacts; proxy repositories store/cache content fetched from upstream; group repositories combine multiple repositories into a single client endpoint.
- **Component** is the logical unit typically seen in the Browse or Components view, such as a Maven version or an npm package.
- **Asset** is an individual file stored within a component. A Maven component may contain a POM, JAR, sources JAR, javadoc JAR, and checksum files. A Docker image may contain a manifest, config, and layers.

A component can hold multiple assets. Therefore, seeing a component appear in Nexus does not prove every required file is present and accurate. Specific assets must be checked, including path, size, checksum, and downloadability.

With group repositories, what a client receives may originate from a hosted or proxy member. When investigating, record the actual repository returned by the API and inspect that member's policies. For proxy repositories, inspect both upstream metadata and caching. For hosted repositories, inspect redeploy policies and write permissions to prevent published versions from being overwritten outside policy.

## 3. Define expected metadata

Before uploading, the pipeline should generate a release manifest or archive build outputs as an independent reference. At minimum, the manifest should specify:

- Target repository and package format.
- Name, version, coordinates, or asset path.
- File size and SHA-256.
- Commit hash, build ID, and build timestamp.
- Signature, provenance, or SBOM if required by release policy.

Simple manifest example:

~~~json
{
  "repository": "maven-releases",
  "format": "maven2",
  "coordinates": {
    "groupId": "com.acme",
    "artifactId": "orders-api",
    "version": "1.4.2"
  },
  "asset": "com/acme/orders-api/1.4.2/orders-api-1.4.2.jar",
  "sizeBytes": 1843200,
  "sha256": "REPLACE_WITH_64_HEX_CHARACTERS",
  "sourceCommit": "a1b2c3d4",
  "buildId": "release-1842"
}
~~~

The SHA-256 value in the manifest must be computed from the pipeline-verified output file. If the manifest is stored alongside the artifact in Nexus, retain an additional copy or signature of the manifest in a location with appropriate trust isolation. Reading both the file and the checksum from the same mutable location does not provide an independent verification point.

Avoid relying on MD5 or SHA-1 as trusted tamper-resistance evidence. These legacy checksums may still appear in ecosystem or repository metadata; prefer SHA-256 or SHA-512 for pipeline-managed verification.

## 4. Post-publish verification workflow

### Step 1: Record the original before upload

From the build directory, identify the exact files to release. Record filename, size, and SHA-256. Verify coordinates or package name/version in package metadata prior to upload. When a component contains multiple assets, list all required files, such as both POM and JAR for Maven.

Example on Linux:

~~~bash
sha256sum orders-api-1.4.2.jar
stat -c '%s' orders-api-1.4.2.jar
~~~

Example on Windows PowerShell:

~~~powershell
Get-FileHash .\orders-api-1.4.2.jar -Algorithm SHA256
(Get-Item .\orders-api-1.4.2.jar).Length
~~~

Store results in the pipeline manifest or access-controlled release logs. Never record passwords, tokens, or credentials in manifests.

### Step 2: Confirm the artifact is in the right repository

In the Nexus UI, open **Browse** or **Components**, select the target repository, and search for the component by coordinates or name and version. Open the component to view its asset list. Verify:

- Repository and format match the release plan.
- Package name, group, artifact, version, or path are exact.
- All required assets are present.
- Filenames, sizes, and checksums match pre-upload records.
- Upload timestamp and uploader identity match the expected pipeline, if those fields are displayed.

Menu names, metadata fields, and displayed attributes may vary by Nexus version and repository format. For automated checks, use the REST API of your deployed version and consult the API documentation hosted on that exact instance.

### Step 3: Query assets via REST API

Nexus 3 provides APIs to search components and assets. The following example searches for a Maven asset by repository and coordinates:

~~~bash
NEXUS_URL="https://nexus.example.com"

curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --get "$NEXUS_URL/service/rest/v1/search/assets" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "group=com.acme" \
  --data-urlencode "name=orders-api" \
  --data-urlencode "version=1.4.2" |
jq '.items[] | {
  repository,
  format,
  path,
  downloadUrl,
  fileSize,
  checksum
}'
~~~

`NEXUS_USER` and `NEXUS_PASSWORD` must come from the pipeline secret store or a secure runtime environment. Never hardcode credentials in source code or command logs.

Search results may paginate using `continuationToken`. For large result sets, continue querying with the token until all pages are read; never assume an asset is absent from the first page alone. Checksum fields or detailed metadata schemas may vary by format and Nexus version. Inspect the actual API schema before hardcoding JSON paths in a pipeline.

When querying a group repository, record the repository returned in the result and inspect the corresponding member source if traceability is needed. Do not assume a group endpoint name indicates which hosted repository stores the asset.

### Step 4: Re-download and compare checksums

Retrieve the exact asset's `downloadUrl` from API output or the Nexus UI. Download the file into an isolated verification directory, then compute SHA-256 on the downloaded file. Compare it against the pre-upload value recorded in a trusted manifest.

~~~bash
curl --fail --silent --show-error --location \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$DOWNLOAD_URL" \
  --output downloaded-orders-api-1.4.2.jar

ACTUAL_SHA256=$(sha256sum downloaded-orders-api-1.4.2.jar | awk '{print $1}')

printf 'Expected: %s\n' "$EXPECTED_SHA256"
printf 'Actual:   %s\n' "$ACTUAL_SHA256"

test "$ACTUAL_SHA256" = "$EXPECTED_SHA256"
~~~

The `test` command exits non-zero on mismatch, allowing the pipeline to block downstream release steps. On Windows, use `Get-FileHash` on the downloaded file and compare hashes after normalizing to lowercase.

Do not treat `ETag` or `Last-Modified` as a SHA-256 checksum unless the endpoint documentation explicitly guarantees it. `Content-Length` helps detect truncated files, but identical sizes do not prove identical content.

### Step 5: Inspect internal package metadata

Metadata shown by Nexus reflects information stored or inferred by the repository. Inspect metadata embedded inside the artifact whenever the format carries it.

- For Maven, check the POM, `groupId`, `artifactId`, `version`, `packaging`, dependencies, and classifiers. Match filenames against expected coordinates. Inspect POM, JAR, sources, and javadoc separately if included in the release list.
- For npm, check `name`, `version`, `dist.tarball`, and `dist.integrity` in package metadata. `dist.integrity` typically expresses Subresource Integrity, such as Base64-encoded SHA-512. Downloading or installing the package with an npm client from the target registry also verifies the consumer distribution path.
- For Docker/OCI, check image name, tag, manifest, architecture/platform, and digest. Tags can be updated depending on repository policy; digests provide a more reliable content identifier for pinning deployments.

Example inspecting npm metadata from a Nexus registry:

~~~bash
npm view @acme/orders-client@1.4.2 \
  name version dist.tarball dist.integrity \
  --registry="https://nexus.example.com/repository/npm-group/"
~~~

Example inspecting an image and digest:

~~~bash
docker buildx imagetools inspect \
  nexus.example.com:8443/team/orders-api:1.4.2
~~~

Compare outputs with the release manifest. For Docker, store the pipeline-verified digest and reference `image@sha256:...` when deploying immutable content. Do not rely solely on mutable tags like `latest` or release tags if policy allows tag overwrites.

### Step 6: Verify signatures and provenance

If your organization signs artifacts, download both the artifact and signature from the proper source, then verify using an independently managed public key or trust root. Never fetch an unverified public key from the same untrusted location and blindly trust it.

If the pipeline generates provenance or attestations, check at least builder identity, source repository, commit, build parameters, and the binding between the attestation digest and the downloaded artifact digest. If an SBOM exists, confirm it is bound to the exact digest or version being released. An SBOM describes software components; an SBOM alone does not prove a file has not been tampered with.

### Step 7: Test consumption through the actual endpoint

Finally, confirm clients can download the artifact through the URL used by downstream applications or pipelines. For Maven or npm, run a resolve/download operation from the corresponding repository endpoint. For Docker, pull the image and verify its digest. This step catches permission, group membership, routing, caching, or metadata issues that inspecting the hosted repository directly can miss.

If releasing through a group repository, test via the group URL itself. If consumers use a proxy, verify both post-cache results and upstream origin per operational procedure. Record the endpoint, check timestamp, digest, and client version for reproducibility.

## 5. Format-specific metadata to reconcile

| Format | Primary identifier | Common assets | Key checks |
|---|---|---|---|
| Maven | `groupId`, `artifactId`, `version`, classifier | POM, JAR, sources, javadoc, checksums | Coordinates in POM, path names, complete classifiers and checksums |
| npm | package name and version | package metadata, tarball | `name`, `version`, `dist.tarball`, `dist.integrity` |
| Docker/OCI | image repository, tag, manifest digest | manifest, config, layers | Digest, platform, manifest, and whether tag points to exact content |
| Raw/generic | repository and asset path | arbitrary files | Path, filename, size, SHA-256, and accompanying release metadata |

Some repository formats automatically generate or update metadata on upload. For those formats, use the package manager's native publish mechanism or the appropriate API so Nexus recognizes the component. Uploading a file to an arbitrary path may make the file downloadable without creating expected component metadata.

## 6. Automating verification in CI/CD

Verification can serve as a mandatory gate between publish and promote/deploy:

1. Build the artifact from an identified commit.
2. Generate a manifest with coordinates, assets, sizes, and SHA-256; record build ID and commit.
3. Upload to the target hosted repository using a least-privilege account.
4. Query Nexus to confirm the component and all required assets appear.
5. Re-download each asset via `downloadUrl`; compare size and SHA-256 against the manifest.
6. Verify signatures, provenance, and SBOM per release policy.
7. Test downloading via the endpoint consumers will use.
8. Only promote or allow deployment once all mandatory steps pass; save verification results linked to build ID and digest.

Logical gate condition example:

~~~text
publish_succeeded
AND component_metadata_matches
AND required_assets_present
AND downloaded_sha256_matches
AND signature_valid
AND provenance_matches
AND consumer_endpoint_resolves
=> allow_release
~~~

Here, `signature_valid` or `provenance_matches` may be mandatory or optional depending on organizational policy. If signing/provenance is not yet implemented, record explicitly that those checks were not performed rather than reporting them as passed.

Use a dedicated CI account granted only the required permissions on target repositories. Separate publish permissions from repository administration permissions. Avoid granting pipelines permission to delete or overwrite published release artifacts unnecessarily. For release versions, enforce redeploy restrictions and require cutting a new version when changes are needed. Manage tokens with a secret store, set expiration limits, and avoid printing auth headers in logs.

## 7. Handling failed checks

| Symptom | Possible cause | Remediation |
|---|---|---|
| Post-download SHA-256 differs from original | Wrong file uploaded, file overwritten, pipeline bug, or wrong asset fetched | Halt promote/deploy; re-verify build file, repository, path, and digest; re-download to rule out transit corruption |
| Component exists but assets are missing | Incomplete upload, wrong classifier/extension, or unfinished metadata publish | Compare against asset manifest; inspect publish logs and format-specific upload mechanism |
| Wrong coordinates or version | Misconfigured build, mismatched internal package metadata, or published to wrong repository | Block release; identify metadata generation source; publish a proper version per workflow |
| API returns multiple results | Under-constrained search, multiple repositories, or multiple assets in one component | Filter by repository, format, path, version, and classifier; never select solely by name |
| Direct download works but consumer cannot download | Permissions, group membership, URL, routing, or caching | Test with consumer account and endpoint; check read privileges and group members |
| Docker tag returns different digest | Tag was updated or points to another manifest | Compare digest against release manifest; pin image by digest; audit publish history |
| Invalid signature | Wrong signature file, wrong key, altered artifact, or trust store error | Halt release; verify key fingerprint via trusted channel and check artifact digest |

When a mismatch is detected, preserve the manifest, pipeline logs, API output, download URL, and actual digest for investigation. Do not overwrite a release artifact in place to force checksums to match. Once the root cause is identified, publish a new version or resolve cache state through an approved process. If credential or write-permission abuse is suspected, escalate to Nexus administrators and security teams to audit logs, accounts, and blast radius.

## 8. Checklist before confirming a published artifact

- [ ] Repository and format match the release plan.
- [ ] Component has the exact name, version, and coordinates.
- [ ] All required assets exist.
- [ ] Each asset's path and size match the manifest.
- [ ] Re-downloaded SHA-256 matches the pre-upload value.
- [ ] Internal package metadata or OCI manifest matches release details.
- [ ] Signatures and provenance are verified if required by policy.
- [ ] Consumers can download the artifact through the real endpoint.
- [ ] Digest, build ID, commit, and verification results are archived for traceability.

Mark verification as passed only when all mandatory release policy requirements complete. Results must identify the artifact, repository, assets, digest, build ID, and check timestamp so operators can re-verify during incidents.
