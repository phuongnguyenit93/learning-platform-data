# Downloading by Exact Identifier and Verifying Checksums

## 1. Objectives and Principles

In a build/release pipeline, a successful artifact download command only indicates that the client received bytes from an endpoint. It does not prove the artifact is the right product, right version, right variant, or approved content.

A trustworthy workflow requires two independent steps:

1. **Select the right artifact by exact identifier:** package coordinates, package ID/version, image digest, or an established versioned path.
2. **Verify content after downloading:** compute the checksum of received bytes and compare against an expected value from an independent trusted source.

This lesson covers downloading from Sonatype Nexus Repository using the appropriate client or HTTP/API call, identifying assets unambiguously, verifying checksums, and integrating the workflow into CI/CD. Coverage includes Maven, npm, NuGet, Docker/OCI, and Raw repositories.

Nexus is the artifact storage/distribution system. The package manager or HTTP client performs the download; the checksum tool computes the hash; the pipeline decides whether to accept the artifact or stop. Do not assume Nexus automatically verifies every downloaded file or that every repository format exposes the same API.

**Scope:** Examples use Nexus Repository 3 and common clients. Endpoints, REST APIs, metadata, and checksum behavior depend on version/edition/format. Illustrative URLs and versions are fictional; substitute your organization's approved repository endpoints and versions.

## 2. Why Use Exact Identifiers?

Short labels like `latest`, `stable`, or a bare package name are not enough to uniquely identify the bytes to download. A single name can have many versions, classifiers, platforms, architectures, or assets.

| Format | Identifiers to Specify | Risk If Components Are Missing |
| --- | --- | --- |
| Maven | `groupId`, `artifactId`, `version`, `classifier`, `extension`, `repository` | Downloading the wrong version or JAR/POM/sources/Javadoc |
| npm | package name, exact version, registry | Version range or tag selects a different build |
| NuGet | Package ID, exact version, feed/source | Floating version or unexpected source |
| Docker/OCI | Registry, repository, manifest digest | Mutable tag or different platform manifest |
| Raw | Repository and full versioned path | Overwritten alias path or wrong platform |
| REST asset search | Repository, format, path/name, and asset identity | Search returns multiple results or incomplete first page |

### 2.1. Version Ranges and Aliases

Forms such as `latest`, `stable`, `2.x`, or version ranges are convenient for development but may resolve to different versions at different times. Release pipelines should pin concrete versions and record the resolved version.

```text
Maven: com.acme.payments:payment-api:2.7.1:jar
npm:   @acme/payments-client@4.3.2
NuGet: Acme.Payments.Client 4.3.2
OCI:   registry.example.org/team/payments-api@sha256:...
Raw:   raw-releases/payments-api/2.7.1/linux-amd64/payments-api.tar.gz
```

Maven requires `classifier` when multiple variants exist for the same version; OCI requires a digest rather than a tag for immutable identification. Raw requires the full path, including version and platform when multiple builds exist.

## 3. Identifying the Exact Repository Endpoint in Nexus

Before downloading, confirm the repository name/format, public endpoint, hosted/proxy/group type, dev/release/approved environment, read permissions, TLS trust, and redirect hostnames.

Illustrative endpoints:

```text
https://nexus.example.org/repository/maven-releases/
https://nexus.example.org/repository/npm-all/
https://nexus.example.org/repository/nuget-all/v3/index.json
https://nexus.example.org/repository/raw-releases/
https://registry.example.org/
```

Docker connectors may use a separate hostname/port; do not assume `/repository/name` URLs like Maven or Raw. Obtain the endpoint from Nexus configuration and documentation for your exact version.

If policy requires all dependencies to flow through Nexus, configure clients to use approved endpoints and verify no external sources exist. A successful download from a laptop may come from a local cache, public registry, or another mirror.

## 4. Identifying and Downloading Maven Artifacts

Maven artifacts are identified by:

```text
groupId:artifactId:version:packaging:classifier
```

Examples:

```text
com.acme.payments:payment-api:2.7.1:jar
com.acme.payments:payment-api:2.7.1:pom
com.acme.payments:payment-api:2.7.1:jar:sources
```

Maven repository paths convert `groupId` into directories:

```text
com/acme/payments/payment-api/2.7.1/payment-api-2.7.1.jar
com/acme/payments/payment-api/2.7.1/payment-api-2.7.1.pom
```

Filenames change based on classifier/extension. When downloading directly, determine the exact path.

### 4.1. Using Maven `dependency:get`

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:get \
  -Dartifact=com.acme.payments:payment-api:2.7.1:jar \
  -DremoteRepositories=nexus::default::https://nexus.example.org/repository/maven-releases/
```

Pin plugin versions to your toolchain. If a dependency already exists in the local repository, Maven may skip requesting a new download; use a clean local repository when testing Nexus from scratch.

### 4.2. Direct HTTP Download

```bash
curl --fail --show-error --location \
  --output payment-api-2.7.1.jar \
  "https://nexus.example.org/repository/maven-releases/com/acme/payments/payment-api/2.7.1/payment-api-2.7.1.jar"
```

Validate `groupId`/`artifactId`/`version`/`classifier` before building URLs and encode paths as needed. Download the POM separately if the pipeline checks metadata; a POM does not substitute for JAR contents.

### 4.3. Snapshots and Metadata

Maven `SNAPSHOT`s can map to timestamped snapshots via metadata. A `1.0-SNAPSHOT` coordinate does not necessarily resolve to identical bytes across two downloads. For reproducible releases, prefer immutable release versions; if a snapshot must be used, record the resolved timestamped version and checksum.

## 5. Identifying and Downloading npm Packages

npm packages require package name, exact version, and registry. For scoped packages, the scope is part of the identifier:

```text
@acme/payments-client@4.3.2
```

Do not use ranges or mutable tags in release steps when the requirement is fetching exact approved bytes.

### 5.1. Verifying Registry and Metadata

```bash
npm config get registry
npm view @acme/payments-client@4.3.2 version dist.tarball dist.integrity \
  --registry=https://nexus.example.org/repository/npm-all/
```

The `view` command returns metadata for the exact version, including the tarball URL and integrity if provided by the registry. Verify the tarball URL belongs to an approved host/path.

### 5.2. Downloading the Tarball

```bash
npm pack @acme/payments-client@4.3.2 \
  --registry=https://nexus.example.org/repository/npm-all/
```

`npm pack` saves a tarball in the working directory. Record the actual generated filename; do not guess filenames for scoped packages.

### 5.3. `dist.integrity` and Lockfiles

npm metadata typically uses Subresource Integrity (SRI), commonly SHA-512, in the `dist.integrity` field. The value takes the form:

```text
sha512-BASE64_ENCODED_DIGEST
```

In independent verification, compute SHA-512 over the tarball bytes, Base64-encode the digest, and compare in the exact format. Never compare a hex string against Base64 SRI.

npm lockfiles record resolved URLs and integrity hashes. Use reviewed lockfiles and `npm ci`; still verify allowed URLs and registries.

## 6. Identifying and Downloading NuGet Packages

NuGet packages are identified by Package ID and exact version:

```text
Acme.Payments.Client 4.3.2
```

Example adding a package to a project:

```bash
dotnet add package Acme.Payments.Client \
  --version 4.3.2 \
  --source https://nexus.example.org/repository/nuget-all/v3/index.json
```

This is a `PackageReference` example, not suitable for every standalone download. For existing projects, use `NuGet.Config`, lock files, and `dotnet restore` per your toolchain.

### 6.1. Downloading a Specific `.nupkg`

Use the NuGet CLI or feed resources advertised by the service index. Do not guess flat-container URLs if your Nexus endpoint/feed version does not expose that resource. Check the service index, resource URLs, Package ID/version, and source.

### 6.2. Package Hashes

NuGet maintains metadata/content hashes in lock files and package caches in certain workflows. Use locked restores when repositories maintain `packages.lock.json`. Hashes must be compared against trusted values in locks/release records or authenticated feed metadata; never take a hash from a freshly downloaded file and treat it as the expected value.

## 7. Identifying Docker/OCI Images by Digest

Docker tags like `2.7.1`, `stable`, or `latest` are mutable labels. A stronger identifier for image content is the manifest or image index digest.

```text
registry.example.org/team/payments-api@sha256:0123456789abcdef...
```

Pull an image by digest:

```bash
docker pull registry.example.org/team/payments-api@sha256:REPLACE_WITH_APPROVED_DIGEST
```

Replace the placeholder with the full digest confirmed by the release record. Never use truncated digests or tags as expected digests.

### 7.1. Manifest Digest and Platform

Multi-platform images may consist of an image index pointing to multiple OS/architecture manifests. The index digest can differ from the `linux/amd64` or `linux/arm64` manifest digest. Explicitly record which digest type was approved and which platform is deployed.

Use approved registry/image inspection tools to read manifest digests. Do not treat internal image IDs or config digests as manifest digests.

### 7.2. Tag to Locate, Digest to Pin

Versioned tags are helpful for discovery; reproducible deployments should record digests. If a tag is retagged after release, the recorded digest still points to the original content.

## 8. Identifying Raw Artifacts by Full Path

Raw repositories lack a dedicated package resolver. The identifier is the repository and full path:

```text
raw-releases/
  payments-api/
    2.7.1/
      linux-amd64/
        payments-api.tar.gz
        SHA256SUMS
```

Download from the versioned URL:

```bash
curl --fail --show-error --location \
  --output payments-api.tar.gz \
  "https://nexus.example.org/repository/raw-releases/payments-api/2.7.1/linux-amd64/payments-api.tar.gz"
```

Never use `latest/` or `stable/` for consumers requiring reproducibility, unless aliases are promoted with auditing and manifests record immutable URLs/versions.

## 9. Verifying Checksums Properly

A checksum is a hash computed over artifact bytes. The workflow needs a **trusted expected checksum** before accepting a file.

Expected values can come from a signed release manifest, reviewed lockfile, integrity metadata from an authenticated registry/feed, controlled build release records, or verified signatures/attestations.

Never use a hash just computed from the downloaded file as the expected value. Likewise, do not treat a sidecar checksum downloaded alongside an artifact as independent if both originate from the same untrusted source.

### 9.1. SHA-256 on Linux

```bash
sha256sum payments-api.tar.gz
```

Automated comparison:

```bash
EXPECTED_SHA256="REPLACE_WITH_APPROVED_SHA256"
ACTUAL_SHA256="$(sha256sum payments-api.tar.gz | awk '{print $1}')"
test "$ACTUAL_SHA256" = "$EXPECTED_SHA256"
```

If the test fails, the job must exit with an error. Production scripts should also check that the expected value is non-empty and exactly 64 hex characters.

### 9.2. SHA-256 in PowerShell

```powershell
$Expected = "REPLACE_WITH_APPROVED_SHA256"
$Actual = (Get-FileHash .\payments-api.tar.gz -Algorithm SHA256).Hash
if ($Actual -ne $Expected) {
    throw "SHA-256 mismatch"
}
```

`$Expected` must come from a verified release record/lockfile—never copy the hash from the current download's output.

### 9.3. SHA-512 and SRI for npm

SRI `sha512` contains a Base64 digest. A compatible PowerShell/.NET runtime can compute:

```powershell
$Path = ".\acme-payments-client-4.3.2.tgz"
$Bytes = [System.IO.File]::ReadAllBytes($Path)
$Sha512 = [System.Security.Cryptography.SHA512]::HashData($Bytes)
$Encoded = [Convert]::ToBase64String($Sha512)
$ActualIntegrity = "sha512-" + $Encoded
if ($ActualIntegrity -ne $ExpectedIntegrity) {
    throw "npm integrity mismatch"
}
```

`HashData` requires a compatible .NET runtime. On older runners, use an `SHA512` provider and `ComputeHash`. `$ExpectedIntegrity` must come from a lockfile or trusted registry metadata.

### 9.4. Hashes Do Not Replace Signatures

SHA-256 detects bytes differing from an expected value, but does not prove who built the artifact. An attacker controlling the same source can replace both the file and checksum. When publisher provenance verification is required:
- Verify signatures using managed public keys/certificates.
- Verify provenance/attestations and builder identity.
- Check that the subject digest in the attestation matches the downloaded artifact.
- Manage trust roots and key rotation.
- Store verification results in release/deployment records.

## 10. Finding Assets via the Nexus REST API

When a URL is unknown upfront, the Nexus REST API can locate components/assets if supported by your API version. After locating the item, the consumer still selects the exact asset and downloads it via the appropriate URL/content endpoint.

### 10.1. Searching Components/Assets

Nexus Repository 3 provides version-dependent search REST APIs. Search may support filters for `repository`, `format`, `group`, `name`, `version`, or checksum depending on the API. Illustrative path example:

```text
/service/rest/v1/search/assets?repository=maven-releases&maven.groupId=com.acme.payments&maven.artifactId=payment-api&maven.baseVersion=2.7.1
```

Verify parameters and filters against your instance's API documentation. Do not use old endpoints/parameters from blog posts if absent in your running version.

### 10.2. Pagination and Ambiguous Results

The Search API can return a continuation token. When present, request subsequent pages until exhausted. Never assume the first response holds all assets.

If multiple results match the same version, check repository, component coordinates, classifier/extension or path, checksum, and platform. Never blindly pick the first JSON element. Scripts should enforce exactly one policy-matching asset; zero or more than one result should fail or be handled explicitly.

### 10.3. Download URLs

API responses may include a download URL or asset path depending on version/format. Verify the URL belongs to an approved Nexus public endpoint and enforce auth/redirect policies. If the API returns only metadata, use documented format-specific paths rather than arbitrary string concatenation.

## 11. Fail-Closed Download Automation in CI

A secure download job should:
1. Receive explicit identifiers from a reviewed release manifest/pipeline input.
2. Validate identifiers are non-empty and well-formed.
3. Allowlist target repositories/registries only.
4. Use read-only credentials from a secret store.
5. Download into a temporary file.
6. Verify HTTP status and file size.
7. Compute checksum and compare against a verified expected value.
8. Verify signature/attestation if required.
9. Rename/move into the destination directory only after all checks pass.
10. Log URL, identifier, hash, timestamp, and build ID; never log credentials.

Shell example for a Raw/Maven file:

```bash
set -euo pipefail

URL="https://nexus.example.org/repository/raw-releases/payments-api/2.7.1/linux-amd64/payments-api.tar.gz"
EXPECTED_SHA256="REPLACE_WITH_APPROVED_SHA256"
TMP="./downloads/payments-api.tar.gz.part"
FINAL="./downloads/payments-api.tar.gz"

mkdir -p ./downloads
curl --fail --show-error --location --output "$TMP" "$URL"

if [ ! -s "$TMP" ]; then
  echo "Downloaded artifact is empty" >&2
  exit 1
fi

ACTUAL_SHA256="$(sha256sum "$TMP" | awk '{print $1}')"
if [ "$ACTUAL_SHA256" != "$EXPECTED_SHA256" ]; then
  echo "Checksum mismatch" >&2
  rm -f "$TMP"
  exit 1
fi

mv "$TMP" "$FINAL"
```

In real pipelines, the expected hash must come from a verified manifest/release record. On mismatch, do not promote or execute the file; retain evidence per incident policy and abort.

### 11.1. Caching Does Not Replace Verification

Maven local repositories, npm caches, NuGet global packages, Docker image caches, or Nexus proxy caches can prevent a request from re-downloading bytes over the network. When testing endpoints, use a fresh cache directory or ephemeral runner. Whether cached or freshly downloaded, production still requires exact identifier and integrity policies.

## 12. Authentication, TLS, and Redirects

- Use HTTPS with valid CA trust from the runner.
- Use read-only service accounts for downloads.
- Never embed passwords/tokens in URLs, source code, process output, or build artifacts.
- Use client-appropriate credential helpers/secret injection.
- Never disable TLS verification or use insecure registries in production.
- Inspect redirect `Location` headers; verify target hostnames before sending credentials.
- If a proxy/registry token realm uses a different host from Nexus, allowlist/trust the realm per guidance.
- Redact `Authorization`, cookies, tokens, and secret-bearing queries from logs.

HTTP `200` is insufficient if the body is a login page or HTML error rather than an archive. Verify content type, reasonable size, and checksum; never execute a file before verification.

## 13. Troubleshooting

| Symptom | Possible Cause | Investigation Method |
| --- | --- | --- |
| Download `404` | Wrong repository/path/version/classifier | Check identifiers and asset list |
| Download `401`/`403` | Wrong credentials/read privilege | Account, token scope, repository role |
| Wrong version downloaded | Unpinned range/tag/metadata | Exact version and resolved metadata |
| Maven downloads sources instead of JAR | Wrong classifier/extension | Full coordinates and path |
| npm downloads different version | Tag/range or registry config | Exact version, lockfile, registry |
| NuGet restore differs across machines | Different source/config/cache | `NuGet.Config`, lock file, SDK |
| Docker image differs despite same tag | Mutable tag/different platform | Manifest digest/index/platform |
| Hash mismatch | Altered artifact, transfer error, or wrong expected value | Stop consumption, check manifest/source/logs |
| Checksum file also altered | Expected and artifact share untrusted source | Independent release record/signature |
| REST search returns multiple results | Missing classifier/platform/repository filter | Add criteria, fail on ambiguity |
| REST search misses results | Incomplete pagination/token or wrong filter | Continuation token and API docs |
| Curl `200` but invalid file | HTML body or wrong redirect | Content type, size, final URL, hash |
| Downloaded from stale cache | Client/local cache | Fresh runner/isolated cache and logs |
| TLS/x509 error | CA/hostname/expiry | Trust store and certificate chain |
| Checksum mismatch on one node | Proxy/CDN/storage inconsistency | Endpoint, request ID, server logs |

### 13.1. Checksum Mismatch Runbook

1. Stop the pipeline and block promotion/deployment of the artifact.
2. Preserve identifier, URL, timestamp, request ID, and redacted logs.
3. Never overwrite the expected file or update checksums merely to turn a job green.
4. Recompute the hash on the file in the temporary directory.
5. Verify the expected hash from a signed release record/manifest or independent source.
6. Search the asset in the repository and check repository/path/version/digest.
7. Inspect redirects, proxy caches, upload history, and publisher identity.
8. Compare against an artifact from an independent source/build if permitted by policy.
9. If tampering is suspected, open a security incident and preserve evidence.
10. Resume only after the owner approves the findings and a valid artifact.

## 14. Practice Scenarios

**Scenario A.** CI downloads Maven JAR version 2.7.1, but the build needs the `sources` classifier.

**Answer:** The identifier lacks classifier/extension. Specify `groupId`, `artifactId`, `version`, `classifier`, and `packaging`; select the exact asset and verify its hash.

**Scenario B.** npm uses the `latest` tag and today downloads a different package than yesterday.

**Answer:** Tags are mutable aliases. Pin the exact version, commit the lockfile, use `npm ci`, and verify resolved URL plus `dist.integrity`.

**Scenario C.** Docker tag `2.7.1` did not change, yet the image content changed.

**Answer:** Tags can be retagged. Record and pull by manifest digest and specify whether it is an index or platform manifest.

**Scenario D.** A Raw artifact and `SHA256SUMS` downloaded from the same path match each other, yet differ from the release record.

**Answer:** Stop using the file. A sidecar checksum from the same source does not replace an independent baseline. Check publisher, overwrites, upload logs, and the verified manifest.

**Scenario E.** REST search returns two JARs for the same version.

**Answer:** They may differ by classifier, repository, or asset. Never take the first result; filter by repository, coordinates, classifier/extension, and require exactly one match.

**Scenario F.** File returns HTTP `200`, but checksum mismatches after a redirect.

**Answer:** Inspect every redirect hop and the final host. Check the response body, host trust, caches, and download URL; never skip TLS or checksum checks.

**Scenario G.** Current hash differs from the expected hash in the lockfile.

**Answer:** Do not blindly update the lockfile. Verify source, release changes, lockfile reviews, and supply-chain events; update expected values only through change/release approval.

## 15. Acceptance Checklist

- [ ] Identifier specifies repository, format, package/version, and variant.
- [ ] No `latest`/ranges/floating versions used for reproducible releases.
- [ ] Maven specifies `groupId`, `artifactId`, `version`, `classifier`, and proper extension.
- [ ] npm uses exact version, approved registry, and integrity/lockfile.
- [ ] NuGet uses exact Package ID/version and clear source/lockfile.
- [ ] Docker/OCI pins digest, noting index vs. platform manifest.
- [ ] Raw uses full versioned path, without relying on mutable aliases.
- [ ] REST search uses specific filters, pagination, and fails on ambiguity.
- [ ] Downloads use HTTPS, read-only credentials, and safe redirect policies.
- [ ] Expected checksums originate from trusted release records/lockfiles/metadata.
- [ ] Hash algorithms/encodings are compared in matching format (hex vs. Base64 SRI).
- [ ] Checksum mismatch fails the job; files are not promoted or executed.
- [ ] Signature/provenance verification enabled where required by policy.
- [ ] Cache behavior understood so it does not skew source conclusions.
- [ ] Logs record identifier, URL, hash, and build ID without leaking secrets.
- [ ] Runbook exists for handling hash mismatches and asset ambiguity.

## 16. Conclusion

Safe artifact downloads require identifying the exact repository and target content, then verifying received bytes against a trusted expected checksum. Maven needs full coordinates/classifier/extension; npm and NuGet need Package ID and exact version; Docker/OCI should pin manifest digests; Raw needs repository and versioned paths. REST search must follow pagination and stop when multiple indistinguishable assets match.

Checksums do not prove origin if expected values come from the same untrusted source. Combine reviewed lockfiles/release manifests, independent hashes, signatures/provenance where needed, read-only credentials, and valid TLS. Promote artifacts into use only after identifier, HTTP response, size, and integrity all pass; this makes CI/CD downloads reproducible, auditable, and quick to catch discrepancies.