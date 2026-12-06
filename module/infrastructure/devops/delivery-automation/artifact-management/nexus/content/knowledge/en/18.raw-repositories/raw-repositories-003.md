# Organizing Paths and Versioning Conventions for Distributed Files

> **Chapter:** Raw Repositories. **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — operating Sonatype Nexus Repository to manage, distribute, and control artifacts across the build/release pipeline, including hosted/proxy/group repositories, Maven, npm, Docker registries, access control, CI/CD, backup, and troubleshooting.

## 1. Problem Statement and Objectives

A platform team uses Nexus to distribute files that do not follow a specialized package format: CLI binaries, installers, static documentation, sample configuration files, firmware, models, data archives, and deployment bundles. After a few months, the repository accumulates confusing names like `release.zip`, `release-final.zip`, `latest.tar.gz`, and `linux.zip`. Nobody knows which application a file belongs to, which version was released, which platform is compatible, or which files are safe to delete.

A Raw repository stores and distributes arbitrary files over HTTP. It **does not enforce coordinates and versions** like Maven, NuGet, or npm. Teams must define paths, filenames, versions, metadata, and retention themselves to keep the repository searchable, verifiable, and maintainable long-term.

After this lesson, learners will be able to:

1. Distinguish Raw repositories from repositories with package coordinates.
2. Design layouts containing namespace, product, release channel, version, and platform.
3. Name versions for release, prerelease, nightly, and internal builds.
4. Publish multiple related files alongside manifests, checksums, and signatures.
5. Upload/download via HTTP PUT/GET and verify status/content.
6. Design path-based permissions, content selectors, group member order, and retention.
7. Prevent release overwrites, handle rollbacks, and clean up artifacts by owner/lifecycle.

Hostnames, repositories, and packages in this lesson are examples; substitute your organization's approved conventions.

## 2. What Does a Raw Repository Store and What Does It Not Understand?

Raw is a format for arbitrary file content. A Raw hosted repository receives files at an HTTP PUT path and serves files via the repository URL. Example:

```text
https://nexus.example.internal/repository/raw-releases/
```

If a file is uploaded to `tools/agent/2.4.1/linux-amd64/agent.tar.gz`, the corresponding download URL is:

```text
https://nexus.example.internal/repository/raw-releases/tools/agent/2.4.1/linux-amd64/agent.tar.gz
```

Nexus understands the raw format, content path, and asset; it does not inherently know what `tools`, `agent`, `2.4.1`, or `linux-amd64` mean in business terms. Those are conventions established by the team owning the repository.

| Capability | Raw Repository | Maven/NuGet/npm |
| --- | --- | --- |
| Arbitrary files | Yes | Governed by format structure/metadata |
| Package coordinates/ID/version | Represented by organization in paths/names/manifests | Has its own package model |
| Searching business metadata | Requires conventions, naming, or an external catalog | Can rely on format metadata |
| HTTP PUT upload to path | Supported for Raw hosted | Not a universal upload method across all formats |
| Automatic dependency resolution | No | Depends on package manager/format |
| Version immutability | Must be designed via policies/permissions/CI | Has format-specific version mechanisms, still needs policies |

**Consequence:** with Raw, the path is part of the distribution API. Changing folders or filenames can break links used by installers, scripts, documentation, CDNs, or downstream pipelines.

### 2.1. Choosing the Repository Type

- **Raw hosted:** where the organization publishes files it owns; suited for approved release binaries and documentation.
- **Raw proxy:** proxies static websites or directory structures over HTTP(S), such as upstream archives. Content is proxied without modifying HTML or rewriting absolute URLs.
- **Raw group:** combines multiple Raw repositories. When a client requests a path, Nexus checks members in order and returns the first matching content; a Raw group does not automatically resolve conflicts between members.

Raw proxy is suitable for static file sources, but it is not a general-purpose scanner for arbitrary binaries. Sonatype notes that Repository Firewall on a Raw proxy only covers open-source components from supported registries present in the catalog; it is not a malware scanning service for any arbitrary file. See [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html).

## 3. Designing the Path Layout

A good layout should answer directly from the URL: which team/product the file belongs to, which release channel, which version/build, which platform/architecture, and whether the file is a binary, archive, checksum, signature, or metadata.

### 3.1. Recommended Layout

```text
<namespace>/<product>/<channel>/<version>/<platform>/<filename>
```

Examples:

```text
acme/desktop-agent/stable/2.4.1/windows-x64/agent-2.4.1-windows-x64.zip
acme/desktop-agent/stable/2.4.1/linux-x64/agent-2.4.1-linux-x64.tar.gz
acme/desktop-agent/stable/2.4.1/linux-arm64/agent-2.4.1-linux-arm64.tar.gz
acme/desktop-agent/beta/2.5.0-rc.2/linux-x64/agent-2.5.0-rc.2-linux-x64.tar.gz
acme/desktop-agent/nightly/2026.11.30.1452/linux-x64/agent-nightly-2026.11.30.1452.tar.gz
```

| Layer | Example | Rule |
| --- | --- | --- |
| Namespace/team | acme, payments, research | Stable name; avoid personal or sprint names |
| Product/project | desktop-agent, payment-connector | Consistent identifier |
| Channel | stable, beta, nightly | Distinguish stability and lifecycle |
| Version/build | 2.4.1, 2.5.0-rc.2, 2026.11.30.1452 | Do not mix product versions with build IDs |
| Platform | linux-x64, linux-arm64, windows-x64 | Standard vocabulary; distinguish OS/CPU/ABI when needed |
| Filename | agent-2.4.1-linux-x64.tar.gz | Self-describing; avoid final/final2/latest as versions |

If a file is platform-independent, such as a PDF guide, use `all` or omit the platform layer. Do not create meaningless directories just to make every product look identical.

### 3.2. Safe Path Rules

- Use lowercase consistently; standardize hyphen and dot usage.
- Avoid spaces, control characters, and special characters in URLs unless a consistent encoding rule exists.
- Never use `..`, absolute paths, or raw user-supplied filenames without normalization/validation.
- Never put tokens, personal emails, hostnames, sensitive internal IPs, or secrets into URLs; URLs can appear in logs/proxy histories.
- Avoid overly deep paths or long filenames that cause errors in clients, CDNs, filesystems, or packaging tools.
- If Unicode is present, define normalization and encoding between producers/consumers; prefer ASCII for cross-system artifact paths.
- Never modify published release content at the same path; increment the version or build ID to create a new path.

**A path should have only one meaning throughout its entire lifecycle.**

## 4. Versioning Conventions for Releases and Builds

Raw does not enforce SemVer, CalVer, or any other scheme. Choose one suited to the product lifecycle and document it as a team convention.

### 4.1. Stable Releases: Semantic Versioning

If artifacts have API-compatible versions, SemVer is often useful:

```text
MAJOR.MINOR.PATCH
2.4.1
```

- **MAJOR:** incompatible changes.
- **MINOR:** backward-compatible feature additions.
- **PATCH:** backward-compatible bug fixes.

Prereleases can use suffixes:

```text
2.5.0-alpha.1
2.5.0-beta.3
2.5.0-rc.2
2.5.0
```

Under SemVer, a release without a prerelease identifier has higher precedence than a prerelease with the same MAJOR.MINOR.PATCH. Build metadata after a plus sign does not affect precedence; if unique pipeline identification is needed, use a separate build ID in the path/filename/manifest. See [Semantic Versioning 2.0.0](https://semver.org/).

### 4.2. Scheduled Builds: Calendar Versioning or Build IDs

For documentation, data snapshots, firmware, or nightly builds, calendar versioning can fit well:

```text
2026.11.30
2026.11.30.1452
2026.11.30+build.1452
```

Specify the timezone and precision if build IDs are time-based. Two runners can build within the same second; add a sequence number, pipeline ID, or short commit SHA to guarantee uniqueness.

Example:

```text
acme/data-bundle/nightly/2026.11.30.1452/all/data-bundle-2026.11.30.1452.tar.zst
```

Do not rely solely on timestamps as proof of provenance. Record commit SHA, source revision, builder identity, and pipeline URL in the release manifest.

### 4.3. Snapshots, Nightlies, and Mutable Pointers

A nightly channel can have multiple builds on the same day. Do not overwrite `nightly/latest.tar.gz` if consumers need reproducibility. Use unique paths:

```text
acme/desktop-agent/nightly/2026.11.30.1452/linux-x64/agent-2026.11.30.1452-linux-x64.tar.gz
acme/desktop-agent/nightly/2026.11.30.1810/linux-x64/agent-2026.11.30.1810-linux-x64.tar.gz
```

You can create a separate pointer for the current nightly build:

```text
acme/desktop-agent/channels/nightly/current.json
```

This pointer is **mutable** by design; it contains the version/build ID and the immutable path to the binary. Separate mutable channel metadata from immutable release payloads so updating the pointer does not alter build history.

### 4.4. Separating Product Version from File Format Version

```json
{
  "product": "desktop-agent",
  "productVersion": "2.4.1",
  "packageFormatVersion": 3,
  "buildId": "2026.11.30.1452",
  "platform": "linux-x64"
}
```

Do not share a single version number across an API, data schema, and binary if they have independent lifecycles.

## 5. Filenames and Verifiable Artifact Bundles

Filenames should allow downloaders to identify the content even after saving locally, attaching to tickets, or copying to another mirror.

```text
<product>-<version>-<os>-<arch>.<extension>
```

| Artifact | Filename |
| --- | --- |
| Linux x64 archive | desktop-agent-2.4.1-linux-x64.tar.gz |
| Windows x64 installer | desktop-agent-2.4.1-windows-x64.msi |
| Linux ARM64 | desktop-agent-2.4.1-linux-arm64.tar.gz |
| Checksum manifest | SHA256SUMS |
| Release metadata | release-manifest.json |
| Signature | release-manifest.json.sig |

Avoid `latest.zip` as the sole name, `release-final-final2.zip` without source version, or `agent-linux.zip` when multiple architectures exist.

A release typically includes binaries/archives, manifests, checksums, signatures, SBOMs, and documentation. Example:

```text
acme/desktop-agent/stable/2.4.1/
  linux-x64/desktop-agent-2.4.1-linux-x64.tar.gz
  linux-arm64/desktop-agent-2.4.1-linux-arm64.tar.gz
  windows-x64/desktop-agent-2.4.1-windows-x64.msi
  metadata/release-manifest.json
  metadata/SHA256SUMS
  metadata/SHA256SUMS.sig
  metadata/sbom.cdx.json
  metadata/provenance.json
  metadata/release-notes.md
```

### 5.1. Checksums

Checksums help detect corrupted files or mismatches against recorded artifacts:

```bash
sha256sum desktop-agent-2.4.1-linux-x64.tar.gz > SHA256SUMS
sha256sum -c SHA256SUMS
```

For multiple platforms, generate checksums from the staging directory and keep relative paths consistent:

```bash
find linux-x64 linux-arm64 windows-x64 -type f -print0 |
  sort -z |
  xargs -0 sha256sum > metadata/SHA256SUMS
```

This is an illustrative Linux command. On Windows, `Get-FileHash` with SHA256 can be used; manifest formats must specify consistent delimiters, filename escaping, and encoding. Generate checksums in a clear order so the checksum file does not include a checksum of itself.

Checksums distributed alongside binaries detect data corruption, but if an attacker can replace both the binary and the checksum, the checksum does not prove publisher trustworthiness. Combine with digital signatures and verify the signer/key via a trusted channel.

### 5.2. Release Manifest

The manifest describes the set of artifacts expected for the release:

```json
{
  "schemaVersion": 1,
  "product": "desktop-agent",
  "version": "2.4.1",
  "channel": "stable",
  "sourceRevision": "7d91b3a",
  "buildId": "2026.11.30.1452",
  "artifacts": [
    {
      "path": "linux-x64/desktop-agent-2.4.1-linux-x64.tar.gz",
      "platform": "linux-x64",
      "sha256": "REPLACE_WITH_64_HEX_DIGEST",
      "sizeBytes": 48219304
    },
    {
      "path": "windows-x64/desktop-agent-2.4.1-windows-x64.msi",
      "platform": "windows-x64",
      "sha256": "REPLACE_WITH_64_HEX_DIGEST",
      "sizeBytes": 50981280
    }
  ]
}
```

Digests and byte sizes are illustrative placeholders; the pipeline must substitute values computed from real files. The manifest can be uploaded after all binaries/checksums are created to represent the staged release bundle.

### 5.3. Signatures and Provenance

For releases requiring origin verification:

- Sign manifests/checksums using private keys managed in an HSM/KMS or signing service.
- Publish public keys, certificate chains, or trust metadata via a separately authenticated channel; do not trust a public key downloaded alongside an unverified file.
- Record commit, builder, pipeline ID, timestamp, and build inputs.
- Verify signatures before installing or executing binaries.
- Store SBOM/provenance alongside the version path and bind digests to binaries.

A Raw repository only stores and distributes files. It does not generate signatures, attest provenance, or enforce that consumers verify them.

## 6. Uploading to Raw Hosted via HTTP PUT

Sonatype supports uploading files to Raw hosted via HTTP PUT to a repository path:

```text
/repository/<repository-name>/<path-of-file>
```

Example:

```bash
curl --fail-with-body --show-error --silent \
  --user "$NEXUS_UPLOAD_USER:$NEXUS_UPLOAD_PASSWORD" \
  --upload-file ./desktop-agent-2.4.1-linux-x64.tar.gz \
  "https://nexus.example.internal/repository/raw-releases/acme/desktop-agent/stable/2.4.1/linux-x64/desktop-agent-2.4.1-linux-x64.tar.gz"
```

The sample uses a curl version supporting `--fail-with-body`; with older curl versions, check HTTP status separately. Credentials must come from a secret manager/runtime environment, never written literally into scripts, Git, or logs. Production publishers only need add/edit permissions within their assigned namespace.

Sonatype documentation describes HTTP PUT using `curl --upload-file` and paths under `/repository/<repo>/<file>`. See [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html) and [programmatic upload guidance](https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3).

### 6.1. Uploading a Multi-File Release

1. Build and test in a staging directory.
2. Create filenames/paths following conventions.
3. Generate checksums, manifest, SBOM, and signatures.
4. Verify the manifest references all files and hashes exist.
5. Upload binaries and metadata to a new version path.
6. GET/HEAD each URL to confirm status, size, and digest.
7. Only after every file verifies successfully, update mutable pointers such as `channels/stable/current.json`.

Static websites with multiple HTML/CSS/JS/image files can also be uploaded via multiple HTTP PUT requests. If a partial upload fails, do not update the release pointer; rerun in a controlled manner and verify each asset.

### 6.2. Uploading Multiple Files via Script

Minimal Bash example:

```bash
set -euo pipefail

test -n "$NEXUS_UPLOAD_USER"
test -n "$NEXUS_UPLOAD_PASSWORD"

BASE_URL="https://nexus.example.internal/repository/raw-releases"
VERSION_PATH="acme/desktop-agent/stable/2.4.1"

while IFS= read -r -d '' file; do
  relative_path=$(printf '%s' "$file" | sed 's#^./staging/##')
  target_url="$BASE_URL/$VERSION_PATH/$relative_path"
  curl --fail-with-body --silent --show-error \
    --user "$NEXUS_UPLOAD_USER:$NEXUS_UPLOAD_PASSWORD" \
    --upload-file "$file" "$target_url"
done < <(find ./staging -type f -print0)
```

Before running, ensure staging contains only approved files, no out-of-scope symlinks, normalized filenames, and a new release version path. Do not run with admin credentials.

### 6.3. Do Not Assume PUTting to the Same Path Is Safe

Raw lacks package identity like NuGet. If the same path is PUT again, content at the URL can change depending on repository configuration and permissions. Design immutable release paths:

- Increment the version/build ID when content changes.
- Block edit/delete permissions for consumers.
- Grant publish permissions only to controlled release jobs.
- If using overwrites/mutable pointers, restrict them to a dedicated path zone and record audit logs.
- Keep release checksums/signatures in a release record outside the repository.

## 7. Downloads and Content-Disposition

After upload, files are downloaded via the repository path URL:

```bash
curl --fail --location --show-error \
  --output desktop-agent-2.4.1-linux-x64.tar.gz \
  "https://nexus.example.internal/repository/raw-releases/acme/desktop-agent/stable/2.4.1/linux-x64/desktop-agent-2.4.1-linux-x64.tar.gz"

sha256sum -c SHA256SUMS
```

When downloading, use versioned URLs approved by the release record; check HTTP status, size, and hash; verify signatures if required by the release. Do not treat HTML login/404 error pages as valid files, and do not use stale local caches as proof that the server holds the file.

A Raw repository has a **Content Disposition** field. New repositories default to Attachment, causing browsers to download files as attachments; it can be changed to Inline if you want browsers to render content like web pages. For static websites, Inline may fit; for binaries/installers, Attachment is usually better. Changing this affects how browsers handle responses without altering paths or content. See [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html).

Do not assume a Raw repository provides the right cache-control policy for every CDN/browser. If you need to cache immutable releases long-term without caching mutable pointers, design a tested reverse proxy/CDN/header policy; avoid accidentally caching `current.json`.

## 8. Raw Groups and Path Conflicts

A Raw group is often used to combine multiple static sites or directories:

```text
raw-group
  ├── raw-product-a
  ├── raw-product-b
  └── raw-docs
```

If multiple members share the same path, a Nexus Raw group **does not merge directories and does not resolve conflicts by version**. It checks members in configured order and returns the first matching content. Therefore:

- Member order is part of the distribution contract.
- Duplicate paths can shadow later members.
- Do not rely on a group to automatically merge indexes/listings from multiple sites.
- Before changing member order, check overlapping URLs and consumers relying on order.
- If a combined file is needed, generate a dedicated index/catalog in the pipeline and publish it to a unique path.

Namespaces help reduce conflicts:

```text
acme/team-a/tool-a/...
acme/team-b/tool-b/...
partner/vendor-x/product-y/...
```

Raw proxies do not modify website content. Absolute URLs in HTML continue pointing to the original host and may bypass the proxy. Review absolute links before publishing a new endpoint. See [Raw Repositories — Proxying and Grouping](https://help.sonatype.com/en/raw-repositories.html).

## 9. Path-Based Access Control and Ownership

A single Raw repository may store artifacts from multiple teams. Not all developers need read/write access across the entire repository.

| Role | Recommended Permissions | Scope |
| --- | --- | --- |
| Consumer/download | Read/browse | Needed repositories/paths |
| CI publisher | Add/edit | Product namespace owned by pipeline |
| Release approver | Approve externally; publish via protected job | Stable channel |
| Repository administrator | Manage config, tasks, security | Restricted number of people |
| Cleanup job | Delete if assigned | Approved paths/lifecycles |

Raw Content Selectors support basic matching by format and path. Paths must start with `/`. Example namespace selector:

```text
format == "raw" and path =^ "/acme/desktop-agent/"
```

This is an illustrative path-prefix expression; verify operators/syntax for your edition and instance configuration. Attach the selector to a Repository Content Selector privilege and grant that privilege to a role. Raw belongs to the formats supporting basic selectors (format/path). In PostgreSQL/HA setups, Sonatype recommends avoiding unnecessary regexes for performance; prefer equality/prefix when possible. See [Content Selectors](https://help.sonatype.com/en/content-selectors.html).

For each path prefix, record the owner team/technical contact, data type, channel, retention, rollback window, who may publish/delete, artifact source, and pipeline ID. Use teams/services as owners rather than individual names.

## 10. Version Retention and Raw Repository Cleanup

Raw lacks version semantics to know which path is an old release, which version is latest, or which file consumers are still using. Retention must rely on path conventions, owners, and separate policies.

| Channel | Path Example | Retention Decision Needed |
| --- | --- | --- |
| Stable release | .../stable/2.4.1/... | Retain per support and rollback lifecycle |
| Beta/RC | .../beta/2.5.0-rc.2/... | Retain within testing window |
| Nightly | .../nightly/2026.11.30.1452/... | Retain last N days/builds |
| Temporary/staging | .../staging/<pipeline-id>/... | Clean up after publish/verify or TTL expiry |
| Mutable pointer | .../channels/stable/current.json | Keep only current content; store history in release records |

Exact retention periods depend on contracts, audits, storage capacity, and rollback policies. Do not apply one single retention number to all files.

### 10.1. Controlled Cleanup Workflow

1. List candidate paths by channel/version/build age.
2. Retrieve owners from the catalog/path conventions.
3. Exclude any release still deployed, eligible for rollback, or referenced by manifests/pointers.
4. Export a dry-run list with reason, size, owner, and publish timestamp.
5. Require approval for stable releases and artifacts with compliance requirements.
6. Delete via supported API/UI/HTTP methods using least-privilege delete credentials.
7. After cleanup, verify deleted URLs return expected status and consumers no longer depend on those paths.
8. Record an audit entry; re-measure storage after soft-delete/compaction mechanisms if applicable.

Never delete files directly from the blob store filesystem. Never assume generic cleanup automatically understands version semantics in Raw paths. Retention scripts must parse path conventions, provide dry-run mode, allowlist/denylist support, approvals, and logging.

### 10.2. Mutable Pointers

A path like `channels/stable/current.json` can change after every release. This is an intentional exception:

```json
{
  "channel": "stable",
  "version": "2.4.1",
  "manifest": "../../stable/2.4.1/metadata/release-manifest.json"
}
```

Clients download the manifest, verify signatures/checksums, and only then download the versioned binary. The pointer contains no binary and does not replace the immutable release manifest. If pointers are cached by a CDN/browser, apply short caching or dedicated revalidation.

## 11. URL Compatibility for Consumers

Clients may embed Raw URLs in installers, scripts, documentation, or pipelines. Treat the following components as a public contract:

| URL Component | Should Change? | Rule |
| --- | --- | --- |
| Nexus hostname | Avoid changing | Use stable DNS aliases/gateways if available |
| Repository name | Avoid changing | Requires redirects/migration and consumer notice |
| Namespace/product | Do not change arbitrarily | Long-term identifier |
| Channel/version | Adding new paths allowed | Do not reuse paths for different releases |
| Platform/filename | Follow published schema | Maintain installer/client compatibility |
| Checksum/manifest path | Fixed per version | Consumers need a predictable verification location |

If changing layouts, you may maintain old paths as compatibility aliases during a transition period; aliases should point to verified versioned content. Avoid maintaining multiple unowned mutable copies.

## 12. Common Troubleshooting Scenarios

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| PUT returns 401 | Missing/wrong credentials or unauthenticated | Check token/user, realm, and request URL |
| PUT returns 403 | Missing add/edit or selector does not match path | Check roles, repository privileges, and path |
| PUT returns 400/404 | Invalid URL/path, nonexistent repository | Verify repository name, encoding, and target path |
| PUT succeeds but GET 404 | Uploaded to different path/repo or wrong download URL | Compare upload response URL with download URL |
| File downloads with wrong content | Path overwritten or pipeline published wrong version | Compare checksum, audit log, owner, and build ID |
| Browser displays file instead of downloading | Content Disposition Inline | Check repository Content Disposition |
| Browser downloads HTML instead of rendering site | Content Disposition Attachment | Select Inline if static site needs rendering |
| Raw group returns file from another team | Duplicate path and member order favors the other repo | Check group order and namespaces |
| Proxied website still calls origin host | HTML has absolute URLs; Raw proxy does not rewrite | Inspect HTML/CSS/JS and external origins |
| Partial website missing files | Upload aborted mid-way or wrong relative paths | Compare manifest against GET/HEAD list |
| Cleanup deleted wrong release | Missing owner/retention inventory or parser bug | Stop job, check backup/audit and allowlist |
| URL leaks secret | Token embedded in query/path | Revoke secret, switch to proper auth header/credentials |

### Quick Investigation Procedure

1. Gather repository, exact path, HTTP method, status code, and timestamp.
2. Verify authentication, roles, selectors, and repository permissions.
3. Compare upload path with download path, including URL encoding and filename.
4. Check Content-Disposition/Content-Type if browsers handle files incorrectly.
5. Compare manifests/checksums and build IDs if content is wrong.
6. If Raw group, check member order and path collisions.
7. If Raw proxy, verify remote source and absolute links.
8. Check cleanup task/audit logs before concluding a file vanished.

Do not fix 403 errors by granting admin to a pipeline, or path collisions by changing group order without checking consumer impact.

## 13. Hands-on Lab: Publishing a Versioned Raw Release Bundle

**Lab context:** Nexus has a Raw hosted repository `raw-releases`, user `ci-publisher` with add/edit permissions strictly on namespace `/acme/desktop-agent/`, and user `ci-reader` with read-only access. The sample release bundle contains a Linux archive, Windows installer, and metadata.

### Execution

1. Finalize the namespace/product/channel/version/platform/filename layout for release 2.4.1.
2. Create a staging directory for Linux x64, Windows x64, and metadata; exclude temp files/secrets.
3. Create `release-manifest.json` with product/version/build ID, paths, platforms, sizes, and actual SHA-256 values.
4. Generate `SHA256SUMS` from binaries and verify before upload.
5. Upload via HTTP PUT/curl with `ci-publisher` credentials to the versioned path.
6. GET/HEAD each URL; verify status, content length, and post-download checksums.
7. Attempt an upload with `ci-reader` and confirm the request is denied; do not use an admin token.
8. Try re-uploading to the same path in the lab and record the policy/behavior; never reuse stable paths for different content.
9. If using `channels/stable/current.json`, update it only after all versioned artifacts are verified.
10. Generate a cleanup dry-run for old nightlies/staging based on path and owner; exclude supported stable releases.
11. Record the manifest, hashes, signer/build ID, URLs, and approval in the release record.

### Acceptance Sheet

| ID | PASS Condition | Evidence |
| --- | --- | --- |
| RAW-01 | Layout has consistent namespace/product/channel/version/platform | Approved path table |
| RAW-02 | Unique release version and build ID | Release manifest |
| RAW-03 | Filenames self-describe product/version/platform | File inventory |
| RAW-04 | Checksums match staged files | Pre-upload SHA-256 |
| RAW-05 | HTTP PUT uses least-privilege publisher | Request logs/status, user/role |
| RAW-06 | HTTP GET downloads exact matching bytes | Matching download hash |
| RAW-07 | Manifest describes all release bundle artifacts | Manifest audit |
| RAW-08 | Read-only consumer cannot upload | Permission-denied |
| RAW-09 | Group path collision/member order understood | Same-path test on lab group |
| RAW-10 | Cleanup has owner, dry-run, and approval | Candidate report |
| RAW-11 | Mutable pointer updated only after verification | Pointer and release record |

**Self-Check Questions:** Why does a Raw repository not natively understand SemVer or package coordinates? Why should paths include namespace, product, channel, version, and platform? When do you use SemVer, CalVer, or build IDs? Why should stable releases not be overwritten at the same version path? How do checksums differ from digital signatures? Why is a manifest needed for multi-platform release bundles? How does a Raw group handle duplicate paths across members? Why can a Raw proxy return absolute links pointing upstream? What character must a Raw Content Selector path begin with? How do you clean up nightlies/staging while preserving rollback artifacts?

Learners pass when they design stable Raw URLs, publish a versioned artifact bundle with manifests/checksums, verify downloaded files, assign namespace-scoped permissions, and explain how to safely retain/delete releases.

## 14. Official References

- [Sonatype — Raw Repositories](https://help.sonatype.com/en/raw-repositories.html): Raw hosted/proxy/group, HTTP PUT uploads, Content-Disposition, and first-match behavior.
- [Sonatype Support — Programmatic upload to Nexus 3](https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3): direct HTTP PUT for Raw and supported formats.
- [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html): path/format selectors, Raw limitations, and regex notes for PostgreSQL/HA.
- [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): REST API for assets/components and repository operations.
- [Semantic Versioning 2.0.0](https://semver.org/): MAJOR.MINOR.PATCH versioning and prerelease precedence.
