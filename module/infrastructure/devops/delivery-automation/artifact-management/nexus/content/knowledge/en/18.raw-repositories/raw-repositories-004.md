# Uploading and Downloading Files via HTTP or Supported APIs

## 1. Objectives

Nexus Repository can store and distribute arbitrary files via Raw repositories. Common examples include binaries, installers, release bundles, documentation, checksums, and SBOMs. Raw serves bytes by path; it does not interpret packages according to Maven, npm, NuGet, or Docker conventions.

This lesson explains how to use Raw hosted, upload/download over HTTP, verify content, use supported management APIs, and automate CI/CD.

**Scope:** Examples use Nexus Repository 3. Repository names and domains are illustrative. HTTP behavior, REST APIs, policies, and repository capabilities depend on version/edition; check the documentation for your deployed version.

## 2. Model and Paths

Raw hosted is where pipelines or authorized publishers upload files into Nexus. Consumers with read permissions download files via URL. Do not assume Raw supports proxies/groups identically to every other format; verify repository types in your active version/edition.

Repository example:

```text
raw-releases
```

Path example:

```text
acme-cli/2.4.1/acme-cli-linux-amd64
```

Corresponding URL:

```text
https://nexus.example.org/repository/raw-releases/acme-cli/2.4.1/acme-cli-linux-amd64
```

The path is part of the artifact's identity. Follow a `team/product/version/platform/filename` convention. Different releases should not write to the same path if history and rollbacks must be preserved. Avoid using a mutable alias like `latest.zip` as a production deployment source without promotion/auditing.

## 3. Configuring Raw Hosted

Authorized administrators create Raw hosted repositories in the Nexus UI if supported by their version. You need to choose the repository name, blob store, online state, deployment policy, read/upload permissions, and cleanup/retention.

Deployment policy governs whether writing to an existing path is allowed based on product behavior. Do not assume Raw policies work like Maven Release/Snapshot policies. For official releases, prefer versioned paths and policies that block overwrites if available. Temporary/dev artifacts may need updates, but limit publishers and retention.

Never use Raw as a secret store. Never store tokens, passwords, private keys, kubeconfigs, or runtime secrets in a repository.

## 4. Uploading via HTTP PUT

A common way to upload to Raw hosted is via HTTP PUT to the repository path URL. Verify the method and endpoint in the documentation for your exact Nexus version.

```bash
curl --fail --show-error \
  --upload-file ./acme-cli-linux-amd64 \
  "https://nexus.example.org/repository/raw-releases/acme-cli/2.4.1/acme-cli-linux-amd64"
```

Curl uses PUT when passing a file this way. `--fail` causes the request to exit with an error on HTTP error statuses; `--show-error` displays the error message. The account needs upload privileges on the repository.

### 4.1. Credentials

Store credentials in a secret manager or masked CI variables. Separate publisher credentials from read-only credentials; grant write access only to needed repositories. Never commit `.env`/configs containing tokens, and never print secrets to logs, shell history, or Docker build layers. Never pass tokens in URLs.

For example, in interactive environments, curl can prompt for a password; in CI, use proper secret injection mechanisms and protect process/log metadata. Never use a shared admin account for pipelines.

### 4.2. Uploading Multiple Files

A release bundle may include binaries, checksums, and SBOMs. Upload each file:

```bash
set -euo pipefail
BASE_URL="https://nexus.example.org/repository/raw-releases"
VERSION="2.7.1"
curl --fail --show-error --upload-file ./dist/app.tar.gz "$BASE_URL/app/$VERSION/app.tar.gz"
curl --fail --show-error --upload-file ./dist/SHA256SUMS "$BASE_URL/app/$VERSION/SHA256SUMS"
curl --fail --show-error --upload-file ./dist/sbom.spdx.json "$BASE_URL/app/$VERSION/sbom.spdx.json"
```

Multi-file Raw uploads are not inherently atomic. Consumers may access the bundle while the pipeline is mid-upload. Upload to an unpublished staging/version path, re-download and verify hashes of all files, and only then mark the release complete via a manifest or controlled promotion process.

## 5. Downloading via HTTP GET

```bash
curl --fail --show-error --location \
  --output acme-cli-linux-amd64 \
  "https://nexus.example.org/repository/raw-releases/acme-cli/2.4.1/acme-cli-linux-amd64"
```

`--output` writes the response body to a file. `--location` follows redirects if present. If redirected to a different hostname, verify the target host belongs to trusted infrastructure and credentials are not leaked unexpectedly.

HTTP 200 only indicates the endpoint returned a successful response. After downloading, check the file, size, and checksum. HEAD can be used if the endpoint supports metadata responses:

```bash
curl --head --fail --show-error \
  "https://nexus.example.org/repository/raw-releases/acme-cli/2.4.1/acme-cli-linux-amd64"
```

HEAD does not guarantee every server returns Content-Length, Last-Modified, or ETag. To prove the bytes, download the file and compute its hash.

Curl has resume/Range options, which are only safe when the local file is a prefix of the exact same content. For mutable paths, a local file may belong to an older version; pin versions and verify hashes after resuming.

## 6. Verifying Checksums

Linux:

```bash
sha256sum acme-cli-linux-amd64
sha256sum --check SHA256SUMS
```

Windows PowerShell:

```powershell
Get-FileHash .\acme-cli-linux-amd64 -Algorithm SHA256
```

Checksums detect bytes differing from a baseline. However, if both the binary and checksum come from a compromised source, both could be altered. For critical releases, obtain checksums from a trusted release record/build system or verify signatures/attestations.

Raw does not automatically generate specialized package metadata. Pipelines can store a sidecar manifest containing name, version, source commit, build ID, path, and SHA-256. This is an internal schema; consumers must verify it themselves, as Nexus does not automatically validate these fields.

## 7. Management/Lookup APIs vs. File Transfer APIs

Nexus provides version-dependent REST APIs for certain administrative and lookup tasks. Do not assume all component upload APIs behave identically across all formats.

| Need | Mechanism |
| --- | --- |
| Upload/download Raw by path | Documented HTTP Raw endpoint |
| List/search assets/components | Published REST API if endpoints/filters support it |
| Create/edit repositories | Supported management REST API or UI |
| Verify permissions | Roles/privileges and management API/UI |
| Verify bytes | Download and compute hash independently |

For assets/components APIs, payloads, queries, and upload support depend on format/version. Check your instance's API documentation: HTTP methods, paths, queries, bodies, response schemas, status codes, and required permissions. If list/search APIs use continuation tokens, paginate according to the documentation.

Do not copy Maven/NuGet upload payloads onto Raw. If an API does not support a needed operation, use the documented HTTP Raw endpoint. Do not call undocumented internal endpoints just because the UI uses them.

## 8. Verifying Uploads by Re-Downloading

After uploading, download back to a temporary directory:

```bash
curl --fail --show-error --location \
  --output ./verify/acme-cli-linux-amd64 \
  "https://nexus.example.org/repository/raw-releases/acme-cli/2.4.1/acme-cli-linux-amd64"
sha256sum ./verify/acme-cli-linux-amd64
```

Compare against the source file hash or approved release manifest. Record the hash, size, URL, timestamp, and request/build ID. Do not rely solely on Last-Modified or ETag as a signature.

## 9. CI/CD Publish and Consume

### Publish

1. Check out a protected commit/tag.
2. Build artifacts and generate checksums/manifests.
3. Scan/test and approve the release.
4. Upload to a versioned path in Raw hosted.
5. Re-download from Nexus.
6. Automatically compare hashes.
7. Only publish the release when all files validate.

The pipeline must check the exit code of every request. Use bounded retries; on hash mismatch, fail and do not promote.

### Consume

Use versioned URLs and pinned hashes. Download to a temporary directory, verify the hash, and only then move to the target location. Use read-only credentials if the repository is private. Never execute downloaded files before verification.

Flow example:

```bash
set -euo pipefail
URL="https://nexus.example.org/repository/raw-releases/acme-cli/2.4.1/acme-cli-linux-amd64"
TMP="./download/acme-cli.tmp"
mkdir -p ./download
curl --fail --show-error --location --output "$TMP" "$URL"
sha256sum "$TMP"
# Compare against hash from approved manifest; mismatch must stop pipeline.
```

The command above illustrates where the verification step belongs; merely printing the hash is not an automated check. Add a comparison against the expected hash and promote only on a match.

## 10. HTTP and Path Security

Use HTTPS with a certificate chain trusted by clients. If using a private CA, install the CA into the runner's trust store. Never use `curl -k` or disable TLS verification in production.

When redirecting to another host, verify the host before sending credentials. Avoid mechanisms that forward credentials to untrusted hosts.

Pipelines should validate paths from controlled inputs, blocking `..`, unexpected slashes/backslashes, queries/fragments, and encodings that alter paths. Normalize product/version against an allowlist. Never grant upload access to release namespaces to read-only users.

| Principal | Appropriate Permissions |
| --- | --- |
| Developer/consumer | Read on needed repositories |
| CI publisher | Upload to assigned Raw hosted/paths |
| Release approver | Approve/promote per workflow |
| Nexus administrator | Manage repositories, policies, roles |
| Anonymous | Read only if artifacts are public |

## 11. HTTP Error Troubleshooting

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| 401 | Missing/wrong credentials or expired token | Credentials, realm, secret injection |
| 403 | Authenticated but missing privilege | Repository roles, read/upload permissions |
| 404 | Wrong repository/path or nonexistent asset | URL, encoding, path case, upload result |
| 405 | Method not supported by endpoint | Raw upload method and repository type |
| 400 | Invalid request/path/headers | Method, encoding, Content-Type, server logs |
| 409 or overwrite error | Path exists or blocked by policy | Deployment policy, version/path |
| 413 | Proxy/gateway body limit | Reverse proxy, ingress, upload limit |
| 429 | Rate limit | Backoff, quota, request rate |
| 5xx | Nexus, proxy, or storage error | Nexus logs, blob store, gateway, disk |
| TLS/x509 | Certificate/hostname/trust store | CA, SAN, cert expiry, connecting host |
| 0-byte/missing file | Interrupted transfer or bad response handling | Status, size, timeout, retry, checksum |
| Upload 2xx but GET 404 | Upload/download path mismatch | Repository, path, slashes, request log |

### 11.1. Runbook

1. Record the redacted URL, method, status, timestamp, and request ID.
2. Confirm the repository is online and of type Raw hosted.
3. Check path, encoding, case, and filename.
4. Verify identity, roles, and authentication.
5. Test TLS from the exact runner/client.
6. Check reverse proxy timeout/body-size limits.
7. Inspect Nexus request logs and storage health.
8. Check whether the bundle is missing files or partially uploaded.
9. Re-download from an independent client and check the hash.
10. Save an incident record and adjust retries/policies in a controlled manner.

Retries suit transient errors such as timeouts/certain 5xx errors with backoff and limits. Do not endlessly retry 401/403/404 or wrong paths. PUT has idempotent semantics per the HTTP method, though behavior also depends on endpoints and policies; after retrying, still verify responses and hashes.

## 12. Retention, Backup, and Lifecycle

Raw repositories may contain files with different lifecycles:
- Official releases: retain per rollback/audit needs.
- Dev/temporary builds: short TTL with an owner.
- Documentation/SBOMs: per compliance requirements.
- Installers/tooling: retain supported versions.
- Staging artifacts: clean up after testing.

Do not delete a release based solely on age if it is still used by deployments or customers. Record paths/hashes in deployment records to identify still-referenced artifacts.

Backups must include databases/metadata, blob stores, and related configuration per consistent Nexus procedures. After restoring, verify paths, file GETs, checksums, permissions, and CI workflows. Never modify blobs/databases directly to move Raw assets.

## 13. Practical Scenarios

**Scenario A.** CI upload returns 2xx, but consumer GET receives 404.

**Answer:** Compare repository, path, encoding, filename, and base URL; inspect request logs, upload status, and read permissions.

**Scenario B.** A developer can download a file, but a new runner gets 401.

**Answer:** The laptop may use a credential helper/user config. CI needs secret injection and a read role; never copy a developer's password into source code.

**Scenario C.** Download returns HTTP 200, but the checksum differs from the manifest.

**Answer:** Stop using the artifact. Check mutable paths/versions, baseline hashes, publishers, upload history, and redirects. Preserve logs/files for investigation; never skip checksums.

**Scenario D.** Binary upload succeeds, but SBOM upload fails.

**Answer:** Do not mark the release complete. Retry the failed file, verify all required files, and only publish status once the bundle is consistent.

**Scenario E.** Large file upload fails with 413.

**Answer:** Check body-size limits at the reverse proxy/ingress/gateway and relevant Nexus settings.

**Scenario F.** Two pipelines simultaneously upload to `latest/agent.zip`.

**Answer:** A race occurs and the outcome depends on write order/policy. Use versioned/build-specific paths; any `latest` alias must be updated via sequential, audited promotion.

**Scenario G.** An example Maven upload API does not work for Raw.

**Answer:** API payloads/support depend on format. Check the API documentation for your exact version; use the supported HTTP Raw endpoint or specific Raw API if confirmed by the documentation.

## 14. Acceptance Checklist

- [ ] Raw hosted has the right name, is online, and uses an approved blob store.
- [ ] Paths follow `team/product/version/platform` conventions without collisions.
- [ ] HTTP upload method/endpoint verified against your Nexus version.
- [ ] Downloads use the exact repository path and HTTPS.
- [ ] Read/publish/admin credentials are separated and least-privilege.
- [ ] No tokens/passwords in URLs, Git, shell history, or CI logs.
- [ ] Reverse proxy, TLS, redirects, timeouts, and upload sizes verified.
- [ ] Bundles have a verification step before publishing the release.
- [ ] Downloaded on a clean machine and checksum compared against a trusted baseline.
- [ ] REST API matches published endpoints/schemas for the version/format.
- [ ] Management/lookup APIs are distinguished from HTTP byte-transfer endpoints.
- [ ] Not assuming Raw has proxy/group or policy behaviors identical to other formats.
- [ ] Retries are bounded and distinguish transient errors from 4xx errors.
- [ ] Retention, backup/restore, and audits have assigned owners.
- [ ] Runbooks exist for 401/403/404/405/409/413/5xx, TLS, and checksum mismatches.

## 15. Conclusion

Raw repositories provide path-based file storage and distribution. In typical workflows, pipelines upload to **Raw hosted** via an HTTP method supported by your Nexus version, consumers download via HTTPS GET, and the REST API handles documented management/lookup tasks.

Successful file transfer alone does not prove a correct release. Use versioned paths, separate read/upload permissions, protect TLS and credentials, verify status/size, re-download, and compare checksums against a trusted baseline; publish the bundle only when all components are ready. This approach keeps Raw artifacts traceable, reproducible, and safe to operate in CI/CD.
