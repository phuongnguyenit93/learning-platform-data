# Checking Content Types, Checksums, and Access Permissions in a Nexus Raw Repository

## 1. Why Does a Raw Repository Need Clear Rules?

An organization uses **Sonatype Nexus Repository** to distribute Maven, npm, Docker libraries, and build artifacts. However, not every file has a dedicated package manager. Pipelines may need to store application ZIPs, binary installers, firmware, source maps, release docs, checksums, signatures, configuration bundles, or test datasets.

Those files can be stored in a **Raw repository**. Nexus provides HTTP endpoints to upload, download, and manage content by path. Raw does not inherently understand the business structure of a ZIP, firmware, or manifest. Operators must define **content types**, **expected checksums**, and **who can read/write/delete**.

For example, a pipeline publishes the file:

~~~text
billing-api/2.4.0/billing-api-2.4.0-linux-amd64.tar.gz
~~~

Consumers download the file from Nexus. To trust the artifact, consumers need to know which release it belongs to, which pipeline produced it, what the approved SHA-256 is, and whether the endpoint requires authentication. Seeing HTTP 200 alone does not prove the bytes are right or the release source is valid.

This lesson belongs to the **Raw Repositories** chapter of the Sonatype Nexus Repository operations module for managing, distributing, and controlling artifacts in build/release pipelines. The direct focus is **verifying content types, checksums, and access permissions**.

After this lesson, you will be able to:

1. Explain how Raw repositories store assets by path and differ from repositories with package metadata formats.
2. Distinguish Raw hosted, proxy, and group repositories, and select the right endpoint for upload/download.
3. Inspect an artifact's content type, filename, size, checksum, and metadata.
4. Generate independent SHA-256 checksums and verify them against release manifests.
5. Assign appropriate read, add/edit, and delete permissions for publishers, consumers, and operators.
6. Verify anonymous access, HTTP authentication, and repository-level access permissions.
7. Design CI/CD upload/download flows with verification, audit trails, and error handling.
8. Establish retention, backup, and investigation procedures when checksums or permissions are wrong.

> Hostnames, repository names, paths, and files in this lesson are examples. Privilege names, HTTP client configs, admin UIs, and Raw behaviors may vary across Nexus Repository versions. This lesson distinguishes checksums recorded by Nexus from expected checksums managed by the pipeline or release system; do not treat both values as identical evidence.

## 2. What Does a Raw Repository Store?

### 2.1. Raw Is a Path-Based File Distribution Format

Raw fits content that does not require a specialized package manager to understand metadata. An asset is placed under a path, for example:

~~~text
/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz
/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz.sha256
/releases/billing-api/2.4.0/release-manifest.json
/tools/agent/5.1.0/agent-windows-x64.zip
/firmware/device-x/rev-12/device-x.bin
~~~

Paths organize and access files. Nexus can store asset metadata such as name, size, checksum, and content type depending on format/version capabilities. However, Raw does not inherently understand that the first file is a production release, the second is signed firmware, or the third is a mandatory manifest. That meaning must be established through naming conventions, manifests, pipelines, and access control.

### 2.2. How Raw Differs from Maven, npm, and Docker

| Feature | Raw | Maven/npm/Docker |
| --- | --- | --- |
| Content structure | Paths and files defined by publisher | Format-specific layouts/APIs |
| Metadata | Primarily tied to assets and repo config | Ecosystem-standard components/packages/manifests |
| Client | HTTP client, curl, wget, scripts | Maven/Gradle, npm, Docker CLI |
| Dependency resolution | Does not resolve dependencies via package graph | Has format metadata and resolvers |
| Checksum | Has asset checksum metadata; expected policies need explicit management | Has format/client mechanisms, still requires verification |
| Group | Can provide aggregated read endpoint for Raw members | Depends on format and capabilities |
| Upload | HTTP request to hosted path | Format-specific upload APIs/endpoints |

Use Raw when content truly consists of path-distributed files and consumers know how to handle them. If a package is a Maven artifact, npm package, or Docker image, use the specialized format for proper metadata and client behavior.

### 2.3. Reasonable Use Cases for Raw

- Release bundles comprising multiple tested build files.
- Binaries without a corresponding package manager.
- Firmware or device images downloaded by model/revision.
- Release documentation, checksums, and signatures.
- Internal tools distributed to runners by pipelines.

Do not use Raw to build an ad-hoc package manager with unstandardized naming/versioning/dependencies. If file counts, metadata, and dependencies grow complex, consider a specialized format or a catalog/artifact service with a proper schema.

## 3. Hosted, Proxy, and Group in Raw

### 3.1. Hosted: Where Publishers Write Artifacts

Raw hosted stores files published by the organization. Example:

~~~text
raw-releases (hosted)
https://nexus.example.internal/repository/raw-releases/
~~~

CI can upload the path:

~~~text
billing-api/2.4.0/billing-api-2.4.0-linux-amd64.tar.gz
~~~

Hosted is the appropriate write target for internal releases. Decide whether deployment policy allows overwriting existing assets. For immutable releases, configure anti-redeploy policies per Nexus capabilities and keep write permissions narrow.

### 3.2. Proxy: Caching Files from External HTTP Sources

A Raw proxy can access remote HTTP/HTTPS sources compatible with how the content is published. Example:

~~~text
raw-vendor-proxy
Remote storage:
https://downloads.vendor.example/releases/
~~~

Clients can read through Nexus instead of calling external hosts directly. When a file is uncached or the cache needs checking per policy, Nexus fetches upstream.

A Raw proxy does not turn a remote source into an approved internal release. Owners must still assess the vendor, TLS, upstream permissions, checksums/signatures, and distribution terms.

### 3.3. Group: One Read Endpoint for Multiple Raw Sources

An example group:

~~~text
raw-downloads (group)
  - raw-releases
  - raw-vendor-proxy
~~~

Consumers use one stable URL:

~~~text
https://nexus.example.internal/repository/raw-downloads/
~~~

A group combines Raw members suitable for reading. It is not a general upload zone and does not automatically resolve path collisions across members. If the same path appears in both hosted and proxy with different bytes, check the group members, ordering, and actual Nexus version response. Do not treat a group as a tool that automatically compares hashes or selects approved versions.

~~~mermaid
flowchart LR
  CI["CI publisher"] -->|"HTTP upload"| H["raw-releases (hosted)"]
  User["Developer / deployment"] -->|"HTTP GET"| G["raw-downloads (group)"]
  G --> H
  G --> P["raw-vendor-proxy"]
  P --> U["Vendor HTTP source"]
~~~

| Need | Repository/Endpoint |
| --- | --- |
| CI publishing internal releases | Raw hosted |
| Consumer downloading internal and vendor releases | Raw group |
| Checking a single remote source | Raw proxy |
| Verifying a published file | Hosted URL or group URL depending on purpose |
| Deleting/cleanup | Authorized and approved operator workflow |

## 4. Designing Paths and Naming Conventions

### 4.1. A Path Should Answer Where a File Belongs

Example:

~~~text
/releases/<product>/<version>/<os>-<arch>/<filename>
~~~

When designing paths, standardize product/project, immutable release version, operating system and architecture, filename/extension, distinction between release/snapshot/nightly/beta/candidate, and locations for manifests/checksums/signatures if used.

Complete example:

~~~text
/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz
/releases/billing-api/2.4.0/linux-amd64/SHA256SUMS
/releases/billing-api/2.4.0/release-manifest.json
~~~

Never mix temporary build files into official release paths. Use separate paths for CI staging if needed, then promote/copy via an approved process.

### 4.2. Do Not Use Filenames as Proof of Origin

A file named `billing-api-2.4.0-linux-amd64.tar.gz` does not tell you who built it, from which commit, or whether its content is right. Release manifests should record:

~~~json
{
  "product": "billing-api",
  "version": "2.4.0",
  "commit": "abc123def456",
  "pipelineRun": "release-8421",
  "files": [
    {
      "path": "linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz",
      "size": 48123904,
      "sha256": "replace-with-approved-sha256"
    }
  ]
}
~~~

Hash and commit values are placeholders. Manifests should be generated in the release pipeline with access/integrity controls. If a manifest lives alongside files under the same write permissions, a compromised account can alter both; for higher assurance, sign the manifest or store digests in an independently controlled system.

### 4.3. Avoiding Path Collisions

If two teams upload to the same path, contents may compete or the second upload may fail due to deployment policy. Conventions must define owners and namespaces, for example:

~~~text
tools/platform/deploy-agent/5.1.0/...
tools/security/scanner/3.8.2/...
~~~

Do not rely on group order to resolve path collisions long-term. Determine authoritative sources, repository ownership, and publisher identities before exposing group endpoints.

## 5. Content Type: File Bytes and Client Interpretation

### 5.1. What Is Content-Type?

HTTP Content-Type describes the response body's media type:

| File | Common Content-Type |
| --- | --- |
| JSON | application/json |
| ZIP | application/zip |
| TAR.GZ | application/gzip or application/x-gzip depending on server |
| PDF | application/pdf |
| Generic binary | application/octet-stream |
| Text | text/plain |

Exact values depend on server MIME mappings, filenames, and configurations. Do not infer file bytes are valid just because Content-Type looks reasonable. Conversely, a binary with `application/octet-stream` does not mean it is corrupted.

### 5.2. Inspecting Response Headers

Headers from Nexus can be viewed via:

~~~bash
curl --silent --show-error --head \
  https://nexus.example.internal/repository/raw-releases/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz
~~~

Observe HTTP status, Content-Type, Content-Length if provided, Last-Modified or ETag if present, cache headers, and redirect Location.

HEAD only checks response headers for a HEAD request. Some proxies/upstreams or reverse proxies handle HEAD differently from GET; when investigating real downloads, test GETting a small file or downloading into a test directory and verifying hashes.

### 5.3. Content-Type Is Not a Checksum

Content-Type describes how content should be handled. A checksum is calculated from the bytes. Two files with the same name and Content-Type can still have different bytes.

Never use Content-Type as the sole security allowlist. If a pipeline only accepts ZIP/TAR.GZ, inspect the actual file format, checksum, build source, and archive contents in an appropriate verification environment.

### 5.4. File Extensions and MIME Mapping

If a file downloads with the wrong name or Content-Type, inspect the asset path/filename on upload, HTTP responses from Nexus, reverse proxy/CDN mappings, whether the client infers MIME from extensions, and whether an HTML login/error page was returned instead of the binary.

A common mistake is downloading a tiny file that is actually an error page; curl still writes the file unless fail options are enabled. Check status, size, and hash before using any artifact.

## 6. Checksums: Are the Bytes Correct?

### 6.1. What Is a Checksum?

A checksum is a value computed from file contents using a hash algorithm. SHA-256 produces a 256-bit digest, commonly represented as a 64-character hex string.

If two files share a SHA-256 digest, the probability of differing bytes is negligible in normal use cases; SHA-256 is suitable for integrity checks. However, a checksum alone **does not authenticate origin** if an attacker can replace both the file and its accompanying checksum.

### 6.2. Generating SHA-256 on Linux

~~~bash
sha256sum billing-api-2.4.0-linux-amd64.tar.gz
~~~

Illustrative output:

~~~text
<sha256-value>  billing-api-2.4.0-linux-amd64.tar.gz
~~~

Keep actual values from files generated and verified in the pipeline. Never copy placeholders into release manifests.

### 6.3. Generating SHA-256 on PowerShell

~~~powershell
Get-FileHash .\billing-api-2.4.0-linux-amd64.tar.gz -Algorithm SHA256
~~~

PowerShell returns Algorithm, Hash, and Path. Compare hash strings after normalizing case and trimming extraneous whitespace. Never compare based solely on filenames.

### 6.4. Independent Two-Sided Checksum Calculation

A straightforward workflow:

1. CI builds the file and computes SHA-256 before upload.
2. CI stores the hash in a protected release manifest or metadata store.
3. CI uploads the file to Raw hosted.
4. Consumer downloads the file via Raw group or hosted.
5. Consumer computes SHA-256 on the downloaded file.
6. Compare the hash against the approved value from a trusted channel.
7. If different, halt deployment and investigate.

~~~mermaid
flowchart TD
  A["Build artifact"] --> B["Compute SHA-256 in CI"]
  B --> C["Store controlled release manifest"]
  C --> D["Upload to Raw hosted"]
  D --> E["Consumer downloads via Nexus"]
  E --> F["Compute SHA-256 a second time"]
  F --> G{"Do digests match?"}
  G -->|"Yes"| H["Allow next deploy step"]
  G -->|"No"| I["Stop; preserve file/logs and investigate"]
~~~

Computing the hash client-side and comparing against an independent manifest catches transfer errors or content tampering. If an attacker controls both the file and manifest, separately protected digital signatures or provenance must be added.

## 7. Nexus Checksum Metadata vs. Checksum Sidecars

### 7.1. Nexus Can Record Asset Checksums

Nexus stores asset metadata, which may include checksums computed over stored content depending on repository format/version and APIs used. This data helps administration and repository inspection.

However, do not assume Nexus automatically rejects Raw uploads just because a file does not match a pipeline's expected SHA-256. To guarantee release accuracy, pipelines must compute and compare hashes themselves, or use explicitly implemented validation/verification mechanisms.

### 7.2. Checksum Sidecars

Some release systems distribute files like:

~~~text
billing-api.tar.gz
billing-api.tar.gz.sha256
~~~

Sidecar contents might be:

~~~text
<sha256-value>  billing-api.tar.gz
~~~

A sidecar is an ordinary file in a Raw repository once uploaded. Not every client reads it automatically, and Nexus does not automatically verify the relationship between two files simply because the sidecar ends in `.sha256`.

Consumers must download both files and run verification tools. Linux example:

~~~bash
sha256sum --check billing-api.tar.gz.sha256
~~~

If a sidecar uses another format, use syntax matching that actual format. Do not consider a pass result sufficient if both the sidecar and binary came from an untrusted source without signatures/provenance.

### 7.3. Checksums vs. Digital Signatures

| Mechanism | Primary Proof | Limitation |
| --- | --- | --- |
| SHA-256 | Downloaded bytes match reference digest | Does not prove who created the digest |
| Checksum sidecar | File matches digest in sidecar | Sidecar can be replaced alongside file |
| Digital signature | Digest/manifest signed by private key matching trusted public key | Requires key management and trust distribution |
| Provenance/attestation | Links artifact to build process, source, and identity | Requires securing release/attestation systems |

For critical releases, combine checksums with signatures or attestations per supply chain policies. Private signing keys do not belong in public Raw repositories or under the same write permissions as regular publishers.

## 8. Uploading Raw Assets via HTTP

### 8.1. Uploading to Hosted

Raw hosted typically accepts files via HTTP PUT to the asset path at the repository endpoint. Example:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file billing-api-2.4.0-linux-amd64.tar.gz \
  "https://nexus.example.internal/repository/raw-releases/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz"
~~~

This illustrates HTTP Basic credentials. Never use real secret values in shell history or logs. In CI, prefer secret masking and runner-appropriate credential injection; avoid enabling shell tracing when credentials are active.

Confirm the URL targets Raw hosted, the path lies under the repository path, the user has upload permissions, deployment policy permits the path, file checksums have been verified, and the reverse proxy supports the request body/file size.

### 8.2. Uploading Sidecars and Manifests

Checksums and manifests can be uploaded as separate assets:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file billing-api-2.4.0-linux-amd64.tar.gz.sha256 \
  "https://nexus.example.internal/repository/raw-releases/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz.sha256"
~~~

Then upload the release manifest to the same version path. If the manifest contains checksums, generate it after exact file bytes are finalized; protect or sign the manifest if higher assurance is required.

### 8.3. Verifying the Upload

~~~bash
curl --fail --silent --show-error --head \
  "https://nexus.example.internal/repository/raw-releases/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz"
~~~

Next, re-download the file and compare SHA-256. A successful HEAD only indicates the server returned headers for the asset; it does not prove downloaded content matches byte-for-byte.

### 8.4. PUT, POST, and Path Semantics

Raw uploads typically use PUT against repository paths, though exact endpoints and handling depend on repository type/version. Do not arbitrarily switch to POST or Maven component upload REST APIs when working with Raw. Follow Nexus Raw format documentation and test endpoints with a lab file.

URL paths must properly encode special characters. Do not let filenames/paths contain unexpected slashes or characters that cause the reverse proxy/Nexus to normalize to another asset. Keep naming conventions simple and normalize before upload.

## 9. Downloading and Verifying Assets

### 9.1. Downloading via a Group

~~~bash
curl --fail --location --silent --show-error \
  --output billing-api.tar.gz \
  "https://nexus.example.internal/repository/raw-downloads/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz"
~~~

Depending on whether the repository requires authentication, clients need appropriate read credentials. Never use `--insecure` to bypass TLS certificate validation in production.

### 9.2. Checking Status and File Size

~~~bash
test -s billing-api.tar.gz
sha256sum billing-api.tar.gz
file billing-api.tar.gz
tar -tzf billing-api.tar.gz
~~~

`test -s` checks the file is non-empty; `sha256sum` computes the digest; `file` identifies content type via magic/heuristics; `tar -tzf` lists archive contents without extracting to the system.

These commands are basic checks only. Untrusted archives must be inspected for path traversal, symlinks, file size expansion, and contents before extraction/execution. Never execute installers/binaries merely because a checksum matches an unauthenticated sidecar.

### 9.3. Inspecting Redirects and Domains

Raw proxies/upstreams or reverse proxies may issue redirects. When using `--location`, log the final destination and verify the host. Check whether redirects stay on HTTPS, whether the target host lies inside the trust boundary, whether credentials could be forwarded to another host, whether Content-Length/Content-Type/hashes align, and whether redirects drop needed paths/authorization.

Never put credentials into URLs to handle redirects conveniently.

## 10. Access Permissions: Read, Upload, and Delete

### 10.1. Three Distinct Actions

| Action | Meaning | Appropriate Identity |
| --- | --- | --- |
| Read/Browse | Download assets or view metadata | Consumer/deployment runner |
| Add/Edit/Upload | Create assets or alter content per policy | CI publisher |
| Delete | Delete assets or components | Approved operator/retention service |

Exact privilege names depend on Nexus version and repository format. Verify actual privileges under Security/Privileges and test with lab accounts. Do not just create a role with a clear name and assume it has permissions.

### 10.2. Roles by Responsibility

| Role | Raw Repository | Suggested Permissions |
| --- | --- | --- |
| raw-release-reader | raw-downloads group | Read/Browse |
| billing-release-publisher | raw-releases hosted | Upload within assigned scope per Nexus permissions |
| vendor-cache-reader | raw-vendor-proxy | Read |
| raw-retention-operator | managed repositories | Delete per workflow |
| nexus-admin | Nexus system | Authorized operations group only |

If Nexus only provides repository-level privileges rather than path-specific ones in your active configuration, do not assume a role can restrict a publisher to a subfolder. In that case, create separate hosted repositories per team/product or add controls at an API gateway/pipeline to scope access.

### 10.3. Anonymous Access

A Raw repository can be exposed for anonymous access if policy allows. Before enabling, confirm the content is truly public: verify no internal licenses/configs/debug symbols/sensitive data exist; no embargoed or unapproved releases exist; the group has no private members; what scope anonymous privileges cover; and that direct hosted/proxy URLs are not unintentionally public.

Test from a client without credentials or a clean HTTP credential store. A developer machine successfully downloading a file does not prove it is public, as browsers/curl may be using cached credentials.

### 10.4. Negative Access Control Testing

| Test | Identity | Action | Expected Result |
| --- | --- | --- | --- |
| A | Consumer | Download approved release | Success |
| B | Consumer | Upload new file | Denied |
| C | Publisher | Upload to assigned hosted | Success |
| D | Publisher | Delete old release | Denied unless granted permission |
| E | Anonymous | Download private file | Denied |
| F | Operator | Delete asset under approved change | Success with audit evidence |

Expectations must match real policies. Execute negative tests in a lab or test repository; never test deletions on production assets.

## 11. Authentication and Secrets in CI

### 11.1. Client-to-Nexus Credentials

Uploads/downloads may use username/password, tokens, or reverse proxy authentication depending on configuration. Separate identities: read-only consumer tokens; publisher tokens restricted to assigned hosted repositories; operator credentials strictly for admin/delete when needed; and upstream credentials used only by Nexus proxies if remotes require them.

Never use an admin account for curl in CI.

### 11.2. Avoiding Token Exposure in Shells

~~~bash
: "$NEXUS_USER"
: "$NEXUS_TOKEN"
~~~

This only checks that variables are set without printing secrets. Never `echo` tokens, enable `set -x` around commands with credentials, or dump the entire environment into build artifacts.

In CI:

1. Store secrets in a secret manager/credential store.
2. Inject only into required jobs.
3. Mask logs and avoid command-line exposure when runners display process arguments.
4. Revoke/rotate tokens periodically and upon suspected exposure.
5. Audit access logs by identity without storing credentials.
6. Never include tokens in release manifests, checksum files, or archives.

### 11.3. Reverse Proxies and HTTP Authentication

If Nexus sits behind a reverse proxy, confirm the proxy forwards Authorization as designed, does not cache private responses as public, and does not leak credentials across hosts. TLS must be verified from clients to public endpoints; if TLS terminates with internal hops, secure those segments per organizational architecture.

A 401 may mean an unauthenticated client; 403 means an unauthorized identity; 404 may mask nonexistent or unauthorized resources depending on policies and settings. Cross-reference Nexus logs to find the root cause.

## 12. Checksums, Manifests, and Signatures in Release Pipelines

### 12.1. A Structured Release Manifest

~~~json
{
  "schemaVersion": 1,
  "product": "billing-api",
  "version": "2.4.0",
  "source": {
    "commit": "abc123def456",
    "pipeline": "release-8421"
  },
  "artifacts": [
    {
      "path": "linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz",
      "mediaType": "application/gzip",
      "size": 48123904,
      "sha256": "replace-with-real-approved-digest"
    }
  ]
}
~~~

The manifest tells consumers and auditing systems which files belong to the release. Size, media type, and path support sanity checks. Digests must be computed from real files after build completion.

### 12.2. Creation and Upload Order

1. Build artifacts from reviewed source.
2. Run tests, scans, and generate SBOM/provenance per policy.
3. Compute SHA-256 for each file.
4. Generate the manifest from the file list and digests.
5. Sign the manifest or attestation if required.
6. Upload artifacts, sidecars, manifest, and signatures to Raw hosted.
7. Re-download each asset via consumer endpoints.
8. Compute hashes on the consumer/runner side and compare against the verified manifest.
9. Promote/deploy only when all checks pass.
10. Save a release record containing version, paths, digests, key ID, and pipeline run.

### 12.3. Handling Checksum Mismatches

When hashes differ, stop further deployment or publishing; quarantine downloaded and original files in a restricted investigation area; record endpoint, path, timestamp, identity, status, and response headers; recompute hashes on original and downloaded files; check path collisions, redeploys, reverse proxy caches, transfer failures, and group member sources; and cross-check manifests/signatures/provenance from a trusted channel.

Do not simply re-upload over the same path. If the release has already been consumed, publish a new version or perform a recall action per policy.

## 13. Retention, Cleanup, and Backup

### 13.1. Raw Paths Do Not Tell You If a File Is Still in Use

An old file in a Raw repository might be referenced by running deployments, used by rollback procedures, needed by older client installers, preserved as incident/audit evidence, or belong to a still-supported release branch.

Do not clean up solely based on Last-Modified or low download counts. Map artifact paths to owners, consumers, and retention periods.

### 13.2. Retention Rules

| Content | Suggested Policy |
| --- | --- |
| Production releases | Retain per support/rollback/audit lifecycle |
| Nightly builds | Shorter TTL, with owner |
| CI temporary artifacts | Clean up after review period expires |
| Vendor binaries | Retain per license and distribution rights |
| Firmware | Per device, deployed versions, and rollback needs |
| Checksums/manifests/signatures | Retain for the same duration as corresponding artifacts |
| Incident evidence | Legal/security hold if applicable |

If using cleanup policies, verify compatibility with Raw repositories and path semantics. Do not assume Maven component cleanup rules apply identically to Raw. Test in a lab repository before running against a release store.

### 13.3. Backup and Recovery

Nexus backups must account for consistency across databases/metadata, blob stores, and repository configurations per architecture and version. With Raw, path names help locate files but do not replace metadata needed for Nexus to serve assets properly.

After restoring, verify repositories/blob stores are Online; representative asset paths are readable; sizes and SHA-256 match backup manifests; roles/read/write policies are restored; anonymous access is not expanded; group/proxy endpoints point to proper members/upstreams; and consumers can download files via published URLs.

Do not treat a successful backup as proof of a successful restore. Perform periodic restore drills in an isolated environment.

## 14. Troubleshooting a Raw Repository

| Symptom | Causes to Check | Evidence |
| --- | --- | --- |
| Upload returns 401 | Invalid credentials or missing authentication | Auth configuration and identity |
| Upload returns 403 | User lacks add/edit privilege or denied by policy | Roles, privileges, and repository |
| Upload returns 404 | Wrong repository name/path or endpoint is not hosted | URL, repository type, and logs |
| Upload returns 405 | HTTP method/endpoint not supported as invoked | Raw format docs, request method |
| Upload returns 409 or redeploy error | Asset path already exists/deployment policy | Existing asset and policy |
| Upload timeout/413 | Reverse proxy body limit, timeout, or oversized file | Proxy/Nexus logs and request size |
| Download returns 404 | Wrong path, unuploaded asset, missing group member | Browse, hosted/proxy/group, and URL |
| Download returns HTML instead of binary | Login/error page or wrong proxy route | Status, Content-Type, file size |
| Unexpected Content-Type | MIME mapping or extension/response config | HEAD/GET headers and file signature |
| SHA-256 differs | Modified file, wrong release, proxy cache, or transfer | Two-sided hashes, manifest, and logs |
| Checksum sidecar fails verification | Wrong sidecar format or different file | Sidecar contents and verify command |
| Consumer downloads when unauthorized | Anonymous role or broad credential cache | Unauthenticated test, RBAC |
| Hosted right but group returns different bytes | Path collision/members/routing/cache | Download each member and group |
| Cache hit works, cache miss fails | Upstream DNS/TLS/auth/timeout | Proxy config, upstream responses |
| Restore returns 404/different bytes | Blob/metadata/config inconsistency | Restore logs, path, checksum, and repository state |

### 14.1. Gathering Information Without Leaking Secrets

Record Nexus version and repository name/type; sanitized asset paths; HTTP method/status; timestamps and request IDs if present; Content-Type, Content-Length, and ETag; identity/service account ID per policy; publisher and consumer SHA-256s; Nexus/reverse proxy logs stripped of Authorization/cookies; and cache hit/miss plus upstream if proxied.

Never record passwords, access tokens, full Authorization headers, or private keys. Strip userinfo from URLs before sharing logs.

### 14.2. Isolation Procedure

1. Verify URL and repository type.
2. Check account/role with the same request.
3. Confirm the path and asset exist in hosted/proxy.
4. Download directly from the member repository if authorized.
5. Download via the group and compare hashes.
6. Inspect content type, length, and redirects.
7. If proxy, test a cache miss in the lab and inspect upstream.
8. Fix one identified cause, then repeat the exact same test.
9. Document root cause and configuration changes.

## 15. Hands-on Lab: Publishing and Verifying a Raw Artifact

### 15.1. Lab Context

Lab Nexus already has:

~~~text
raw-releases (hosted)
raw-vendor-proxy (proxy)
raw-downloads (group)
~~~

A CI job builds the file:

~~~text
demo-agent-1.3.0-linux-amd64.tar.gz
~~~

The goal is to upload to hosted, download via group, check content type/size/checksum, and verify publisher/consumer permissions.

### 15.2. Part A — Creating the Artifact and Checksum

On a Linux lab host, create a sample archive from non-sensitive data:

~~~bash
mkdir -p demo-agent
printf 'training artifact\n' > demo-agent/README.txt
tar -czf demo-agent-1.3.0-linux-amd64.tar.gz demo-agent
sha256sum demo-agent-1.3.0-linux-amd64.tar.gz
~~~

Record the SHA-256 and file size. Create a small manifest containing product/version/path/hash. Never put placeholder hashes into real manifests.

### 15.3. Part B — Uploading to Raw Hosted

Use the lab-assigned publisher identity:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file demo-agent-1.3.0-linux-amd64.tar.gz \
  "https://nexus.example.internal/repository/raw-releases/releases/demo-agent/1.3.0/linux-amd64/demo-agent-1.3.0-linux-amd64.tar.gz"
~~~

Do not print tokens or enable shell tracing. Confirm the asset appears in hosted and the request status succeeded.

Upload the manifest/checksum to the corresponding release path. Record the publisher and CI run.

### 15.4. Part C — Downloading via Group

With the consumer identity:

~~~bash
curl --fail --location --silent --show-error \
  --output downloaded.tar.gz \
  "https://nexus.example.internal/repository/raw-downloads/releases/demo-agent/1.3.0/linux-amd64/demo-agent-1.3.0-linux-amd64.tar.gz"
~~~

Recompute the hash:

~~~bash
sha256sum downloaded.tar.gz
~~~

Compare against the build-step hash and approved manifest. Check size, file type, and list the archive without extracting.

### 15.5. Part D — Verifying Permissions

Use the lab identities:

| Test | Identity | Action | Expected Result |
| --- | --- | --- | --- |
| A | Consumer | Download via group | Success |
| B | Consumer | Upload to hosted | Denied |
| C | Publisher | Upload to assigned hosted | Success |
| D | Publisher | Delete release | Denied if unauthorized |
| E | Anonymous | Download private file | Denied |
| F | Operator | Inspect metadata/logs | Per granted permissions |

Run negative tests in the lab; never delete production assets.

### 15.6. Part E — Triggering Verification Errors

In the lab environment, try downloading a wrong path to observe 404; attempt an upload with a read-only account; download a file with an intentionally wrong reference checksum to confirm the pipeline halts; re-upload to an existing path to observe deployment policy; target the group for an upload and record behavior; and check Content-Type and size on both successful and failed requests.

After each test, record status, timestamp, repository/path, and secret-scrubbed logs.

### 15.7. Evidence Sheet Template

~~~text
Nexus version:
Repository name/type:
Public endpoint:
Asset path:
Filename:
Content-Type:
Content-Length:
Publisher identity:
Consumer identity:
HTTP upload status:
HTTP download status:
SHA-256 before upload:
SHA-256 after download:
Manifest verification:
Signature/attestation (if applicable):
Read privilege result:
Upload privilege result:
Delete negative test:
Group member/source:
Root cause (if error):
Corrective action:
Reviewer/owner:
~~~

### 15.8. Acceptance Checklist

| Item | Passing Evidence |
| --- | --- |
| Right format | Raw hosted/proxy/group confirmed |
| Clear path | Has product/version/platform/filename |
| Content type checked | HEAD/GET headers and file type |
| Reasonable size | Content-Length compared with local file |
| Independent checksum | Pre- and post-download SHA-256 match |
| Valid sidecar/manifest | Digests generated from real artifacts |
| Trusted source | Pipeline/commit/owner recorded |
| Right upload endpoint | Publisher uses hosted |
| Right download endpoint | Consumer uses group or approved read endpoint |
| Proper RBAC | Read, upload, delete separated by duty |
| Proper anonymous policy | Tested from credential-free client |
| No leaked secrets | Logs and manifests contain no tokens/private keys |
| Owned retention/backup | Has retention period, rollback, and restore test |
| Evidenced troubleshooting | Status, path, logs, hashes, and root cause |

## 16. Self-Assessment Questions

1. Which artifact types fit a Raw repository, and when should a specialized format be used?
2. What roles do hosted, proxy, and group play in a Raw flow?
3. Why is a group not a default upload target?
4. Does Content-Type prove a file's bytes are correct?
5. How does a Nexus-recorded SHA-256 differ from a pipeline's expected checksum?
6. Why does a checksum sidecar not authenticate a publisher by itself?
7. When should you sign a release manifest instead of storing only SHA-256?
8. Why should publishers not have delete privileges by default?
9. How do you determine whether a successful download used anonymous access or cached credentials?
10. If the same path exists in both hosted and proxy with different hashes, what must be investigated?
11. Why does a successful HEAD request not prove GET downloads the right file?
12. When restoring Nexus, what must be checked beyond assets appearing in Browse?

**Completion Criteria:** learners can distinguish Raw hosted/proxy/group, organize clear paths and content types, compute and compare SHA-256 independently, distinguish checksums from signatures/provenance, configure least-privilege read/upload/delete permissions, and demonstrate uploads/downloads via Nexus with HTTP status, metadata, logs, and hashes in a reproducible CI/CD workflow.
