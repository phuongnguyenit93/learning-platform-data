# Storing ZIP Packages, Documentation, and Accompanying Verification Files

## Lesson Objectives

Not every artifact belongs to a package format with dedicated metadata and dependency rules. Offline installers, configuration bundles, release documentation, SBOMs, digital signatures, checksums, or handover ZIP archives may need centralized storage and HTTP downloads. Sonatype Nexus Repository's **Raw repository** fits such static content: Nexus stores and serves files at paths designed by the organization.

This lesson belongs to the **Raw Repositories** chapter in the module on operating Nexus Repository to manage, distribute, and control artifacts across build/release pipelines. The goal is to design a structured Raw repository with access control and integrity evidence.

After this lesson, you will be able to:

- Distinguish Raw hosted, proxy, and group repositories; choose the right type for each flow.
- Design paths to store ZIPs, documentation, manifests, checksums, signatures, and SBOMs by version/build.
- Create a Raw hosted repository and upload files via HTTP PUT to a repository path.
- Distinguish upload endpoints from download URLs; handle authentication, Content-Type, and Content-Disposition.
- Publish static websites/documentation via multiple requests and verify no assets are missing.
- Re-download using a read-only account and verify SHA-256 checksums, manifests, and signatures.
- Design immutable releases, redeploy policies, retention, cleanup, backup, and restore.
- Diagnose 401/403/404/409 errors, wrong paths, partial uploads, group conflicts, and rendering failures.
- Integrate publish/read-back and integrity verification into CI/CD.

> **Scope:** Sonatype Nexus Repository 3.x, Raw format. Repository names, hostnames, ZIPs, and paths in this lesson are examples. UI fields may vary by version. Raw stores static content by path; it does not provide dependency resolution like Maven/npm and is not a general-purpose malware scanning service for arbitrary files. Verify permissions, retention, backups, and policies on your actual instance.

## 1. What Types of Content Suit a Raw Repository?

Raw is suited when files need storage and distribution without requiring a dedicated package manager to resolve versions/dependencies.

| Artifact Type | Example | Accompanying Verification Content |
|---|---|---|
| Release ZIP package | agent-linux-amd64-2.7.1.zip | SHA-256, manifest, signature |
| Offline installer | platform-installer-5.4.0.zip | README, SBOM, checksum |
| Documentation | runbook-2026.11.pdf | Version, owner, review date |
| Static website | HTML, CSS, JS, images | Hash manifest, link checks |
| Sample config files | nginx-baseline-1.9.0.tar.gz | Schema, README, approval |
| Release evidence | build-manifest.json, provenance | Commit, build ID |

**Do not use Raw in place of a dedicated supported package format.** If Maven, npm, PyPI, NuGet, Cargo, or Docker require metadata/version/dependency semantics, use the corresponding repository format. Raw is for static binaries/documentation that consumers can fetch via URL/HTTP.

### 1.1. What Should Accompany a ZIP File?

~~~text
releases/
└── billing-agent/
    └── 2.7.1/
        ├── billing-agent-linux-amd64-2.7.1.zip
        ├── SHA256SUMS
        ├── SHA256SUMS.sig
        ├── manifest.json
        ├── sbom.cdx.json
        ├── provenance.intoto.jsonl
        ├── README.md
        └── release-notes.pdf
~~~

- **ZIP**: the content to download/install.
- **SHA256SUMS**: detects modified or corrupted downloads.
- **SHA256SUMS.sig**: verifies the checksums were signed by an owned key.
- **manifest.json**: describes files, version, platform, commit, and build.
- **SBOM/provenance**: describes components and links artifacts to source/build.
- **README/release notes**: instructions and change details.

Checksums alone do not prove provenance if an attacker can replace both the ZIP and the checksum. For critical releases, sign checksums/manifests; protect private signing keys outside Nexus; and have consumers verify using public keys obtained from an independent trust store.

## 2. Hosted, Proxy, and Group for Raw

Nexus Raw supports three models:

| Type | Role | Example |
|---|---|---|
| **Hosted** | Stores files uploaded by CI/teams | Release ZIPs, approved docs, evidence |
| **Proxy** | Proxies static content from a remote URL | Caching upstream docs/binaries |
| **Group** | Aggregates multiple Raw members | Single shared read URL |

~~~mermaid
flowchart LR
    Producer["Release CI / Docs CI"] -->|"HTTP PUT"| Hosted["raw-releases (hosted)"]
    Hosted --> Group["raw-downloads (group)"]
    Proxy["vendor-docs-proxy (proxy)"] -->|"Remote HTTP"| Vendor["Vendor static files"]
    Proxy --> Group
    Consumer["Developer / deploy job"] -->|"HTTP GET"| Group
~~~

### 2.1. Hosted Is the Usual Publish Target

Use Raw hosted when the organization owns the artifacts and wants to control who uploads/replaces/deletes files; paths containing product, version, platform, and build ID; deployment policies; Blob Stores; retention; and approval workflows.

Examples: `raw-staging` for unpromoted builds, `raw-releases` for ZIPs that passed release gates, `raw-docs` for internal documentation.

### 2.2. Proxy for Reading Remote Content

A Raw proxy points to a remote repository/static HTTP origin. Nexus can cache files per proxy behavior. Before using, verify the remote URL, URL structure, authentication, TLS, redirects, cache headers, network policies, and how to verify checksums/signatures from the source.

Proxy caching does not turn an untrusted source into an approved source. Do not use a Raw proxy to bypass package/security controls of specialized formats.

### 2.3. Groups Have Member Order and Do Not Resolve Conflicts

A Raw group can aggregate multiple Raw repositories. However, **the Raw format has no logic to resolve content conflicts across members**. Nexus checks members in configured order and returns the first content matching the request. (Sonatype: https://help.sonatype.com/en/raw-repositories.html)

If two members share the path `product/latest/README.pdf` with different content, clients should not rely on the group to pick the "newest" or "correct" version; member order dictates which file is returned.

Avoid collisions using clear namespaces (`internal/`, `vendor-a/`, `vendor-b/`) or separate groups by purpose. Never use `latest.zip` in place of immutable versions for releases.

## 3. Creating a Raw Hosted Repository

### 3.1. Steps in the Nexus UI

1. Open **Settings → Repositories**.
2. Select **Create Repository**.
3. Select recipe **raw (hosted)**.
4. Enter a name, such as `raw-releases`.
5. Choose an admin-approved Blob Store.
6. Set the appropriate **Deployment Policy**.
7. Set **Content Disposition** according to display/download needs.
8. Save and verify the repository URL.

Fields/labels may differ by Nexus version/UI. Raw hosted does not require groupId/artifactId/version like Maven; the organization defines its own paths. (Sonatype: https://help.sonatype.com/en/raw-repositories.html)

### 3.2. Deployment Policy

| Policy | Operational Meaning | Use When |
|---|---|---|
| **Disable redeploy** | Prevents overwriting an existing asset at the same path | Immutable releases |
| **Allow redeploy** | Allows re-uploading to the same path | Staging or controlled mutable content |
| **Read-only** | Rejects new changes, depending on config/version | Closed repositories |

Do not enable Allow redeploy for all releases just for retry convenience; re-uploading can cause the same URL to return different content and break reproducibility.

Recommended model: `raw-staging` allows redeploy for CI, `raw-releases` disables redeploy, `raw-archive` is read-only per policy. If a PUT times out and the client does not know whether the server received the file, check the path and checksum in Nexus before retrying.

## 4. Designing Paths for ZIPs, Docs, and Evidence

### 4.1. Paths Are the Producer/Consumer Contract

~~~text
/repository/raw-releases/
  products/
    billing-agent/
      2.7.1/
        linux-amd64/
          billing-agent.zip
          SHA256SUMS
          manifest.json
        linux-arm64/
          billing-agent.zip
          SHA256SUMS
          manifest.json
  docs/
    platform/
      2026.11/
        operations-runbook.pdf
        site.zip
  evidence/
    billing-agent/
      2.7.1/
        build-manifest.json
        sbom.cdx.json
        test-report.json
~~~

Paths should include product/project name, immutable version, platform/architecture, and a stable filename. Checksums/manifests/signatures should sit alongside the artifact. Never put tokens in names/paths/query strings.

Avoid spaces, `.`/`..` segments, and hard-to-encode characters. If paths come from user/CI input, validate them to prevent path traversal or namespace overwrites. Do not rely on lexical directory order to select the latest version; use manifests/release metadata.

### 4.2. Example Manifest

~~~json
{
  "schemaVersion": 1,
  "name": "billing-agent",
  "version": "2.7.1",
  "platform": "linux-amd64",
  "sourceCommit": "8d2b7e1a",
  "buildId": "release-4821",
  "files": [
    {
      "path": "billing-agent.zip",
      "sha256": "REPLACE_WITH_64_HEX_CHARACTERS"
    },
    {
      "path": "sbom.cdx.json",
      "sha256": "REPLACE_WITH_64_HEX_CHARACTERS"
    }
  ]
}
~~~

Actual manifests should be generated from build outputs, schema-validated, and signed if provenance is required. Never copy placeholders into real releases.

## 5. Uploading Files via HTTP PUT

### 5.1. Repository Path

For a Raw hosted repo named `raw-releases`:

~~~bash
NEXUS_BASE="https://nexus.example.org"
REPO="raw-releases"
LOCAL_FILE="./dist/billing-agent-linux-amd64-2.7.1.zip"
REMOTE_PATH="products/billing-agent/2.7.1/linux-amd64/billing-agent.zip"

curl --fail --show-error --silent \
  --user "$NEXUS_RAW_USERNAME:$NEXUS_RAW_PASSWORD" \
  --upload-file "$LOCAL_FILE" \
  "$NEXUS_BASE/repository/$REPO/$REMOTE_PATH"
~~~

`curl --upload-file` uses HTTP PUT. The target URL consists of the Nexus base URL, `/repository/<repository-name>/`, and the desired file path. Sonatype supports direct HTTP PUT to Raw repository paths. (Sonatype Support: https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3)

**Credential security:** shell examples use environment variables, yet `--user` with a password can still be exposed via process inspection or CI diagnostics. Production should use secret masking, protected ephemeral runners, and appropriate credentials; do not enable shell tracing, do not log expanded commands, and never store passwords in URLs/Git. Issue user tokens with write access strictly to the target repository instead of admin passwords.

### 5.2. Content-Type on Upload

You can specify a `Content-Type` header so browsers/clients interpret the file:

~~~bash
curl --fail --show-error \
  --header "Content-Type: application/zip" \
  --upload-file "./dist/billing-agent.zip" \
  "https://nexus.example.org/repository/raw-releases/products/billing-agent/2.7.1/billing-agent.zip"
~~~

| File | Suggested Content-Type |
|---|---|
| .zip | application/zip |
| .pdf | application/pdf |
| .json | application/json |
| .txt, .sha256 | text/plain; charset=utf-8 |
| .html | text/html; charset=utf-8 |
| .png | image/png |
| .tar.gz | application/gzip |

If unspecified, servers/clients may use defaults or infer types differently. Check response headers, especially when files are opened in a browser.

### 5.3. Uploading Multiple Files/Directories

Raw does not require uploading a single ZIP. Websites or documentation bundles can be uploaded file-by-file while preserving relative paths. A Bash script can use `find` to list files, compute relative paths, and PUT each to its corresponding path. Production scripts must URL-encode segments with special characters, validate paths, control symlinks/large files, verify file counts, and keep logs.

Never upload from an unfiltered directory; a bundle could accidentally include `.env` files, private keys, source dumps, or logs containing tokens.

### 5.4. Multi-File Uploads Are Non-Atomic

Each HTTP PUT is usually a separate request. With 100 files, the first 70 might succeed and request 71 might fail. Nexus does not turn a sequence of PUTs into an atomic directory transaction.

1. Build and stage all files locally.
2. Generate manifests/checksums.
3. Upload to a staging path or a version not yet used by consumers.
4. GET back each file and compare hashes.
5. Only with complete evidence, update the release pointer/metadata.
6. Record a successful release entry.

Do not direct consumers to a release directory while it is still mid-upload.

## 6. Content-Disposition: Display Inline or Download?

Raw repositories have a **Content Disposition** field:

| Value | HTTP Behavior | Experience |
|---|---|---|
| **Attachment** | Content-Disposition: attachment | Browser typically downloads the file |
| **Inline** | Content-Disposition: inline | Browser may render if MIME type is supported |

According to Sonatype documentation, new Raw repositories default to **Attachment**; this can be changed to **Inline** to serve static websites or render in browsers. (https://help.sonatype.com/en/raw-repositories.html)

ZIPs, installers, binaries, and checksums typically use Attachment. HTML, CSS, images, and preview docs may use Inline. PDFs depend on policy.

**Content-Disposition is not access control.** Inline does not make a file public; Attachment does not protect a file. RBAC/network/reverse proxies determine who can access files; the header only influences how clients handle responses.

If a repository holds both installers and websites, one repository-level Content Disposition setting may not fit every need. Consider splitting repositories by purpose.

## 7. Reading Back Artifacts and Verifying Integrity

### 7.1. HTTP GET Verification

After uploading, download from the exact path:

~~~bash
curl --fail --show-error --silent \
  --output downloaded-billing-agent.zip \
  "https://nexus.example.org/repository/raw-releases/products/billing-agent/2.7.1/linux-amd64/billing-agent.zip"
~~~

If the repository is private, use read-only credentials via a secure mechanism. Do not use an admin test result as proof that a consumer role has read access.

### 7.2. SHA-256 Before and After Upload

~~~bash
sha256sum ./dist/billing-agent-linux-amd64-2.7.1.zip
sha256sum ./downloaded-billing-agent.zip
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash .\dist\billing-agent-linux-amd64-2.7.1.zip -Algorithm SHA256
Get-FileHash .\downloaded-billing-agent.zip -Algorithm SHA256
~~~

The two digests must match. A hash proves the downloaded bytes match the hashed input bytes; it does not prove the source code is safe, the builder is trustworthy, or the artifact came from the expected commit.

### 7.3. Verifying a ZIP Before Extraction

~~~bash
unzip -t downloaded-billing-agent.zip
unzip -l downloaded-billing-agent.zip
~~~

Verify the archive opens cleanly, the file list matches the manifest, and there are no absolute paths or `../` escaping the target directory, unexpected executables, secrets, or abnormal sizes. Never extract untrusted archives with elevated privileges or into system directories. Check for Zip Slip, symlinks, and zip bombs per scanner policy.

### 7.4. Signature Verification

If a release has a detached signature for checksums/manifest:

1. Obtain the public key from a trust store/channel independent of that Raw repository.
2. Verify the approved fingerprint/key ID.
3. Verify the signature.
4. Verify the checksum file.
5. Only then extract/install.

If the ZIP, checksum, and public key are all fetched from the same compromised source, an attacker can replace all three. Trust anchors require an independent distribution channel and rotation/revocation processes.

## 8. Serving Static Documentation or Sites via Raw

Raw can store an HTML/CSS/JS site:

~~~text
site/
├── index.html
├── getting-started/
│   └── index.html
├── assets/
│   ├── app.css
│   ├── app.js
│   └── logo.svg
└── downloads/
    └── toolkit.zip
~~~

Upload each file preserving relative paths, then access:

~~~text
https://nexus.example.org/repository/raw-docs/platform/2026.11/site/index.html
~~~

For the site to work, HTML links must point to proper relative/absolute paths; all CSS/JS/fonts/images must be uploaded; and MIME types and Content-Disposition must be appropriate. Browsers may enforce same-origin/CSP/CORS or reverse proxy policies. Do not treat Nexus Raw as a full-featured CDN/web server; never embed tokens or internal data in JS/HTML.

If a group contains multiple sites with overlapping paths, member order and first-match behavior may cause browsers to see another version. Use a separate prefix for each site/team.

## 9. Access Control and Security

### 9.1. Separating Publishers and Consumers

| Group | Minimum Permissions to Consider | Example |
|---|---|---|
| Release publisher | Add/upload to `raw-releases` | CI protected tag |
| Documentation publisher | Upload to `raw-docs` | Docs pipeline |
| Consumer | Browse/read approved hosted/group | Developers, deploy jobs |
| Auditor | Read files/logs by scope | Security/release audit |
| Repository admin | Manage repositories and permissions | Platform team |

Never grant `nx-all` to upload pipelines. Never use a shared administrator password; create dedicated service identities with appropriate owners, rotation, and expiration.

### 9.2. Private and Public Content

A group can aggregate private and public members; granting broad read access on the group can expose private members by design. Therefore:

- Separate `raw-public-downloads` and `raw-internal-evidence`.
- Grant read access by role/team.
- Never place private files into a public group.
- Check anonymous/default roles and reverse proxy access.
- Use TLS, restrict network access, and keep audit logs.
- Do not assume path conventions automatically enforce access control.

### 9.3. Raw Does Not Automatically Scan All Files

Raw stores static files, but according to Sonatype documentation, it does not provide **general-purpose malware scanning for arbitrary files**. Before uploading/releasing ZIPs and installers, scan in an appropriate pipeline/security service: antivirus/malware, SBOM/vulnerability/license, secret scanning, archive path/file size checks, provenance/attestation, and signing.

Do not conclude a file is safe simply because the upload succeeded or a checksum exists.

## 10. REST API and Automation

### 10.1. HTTP PUT for Raw Paths

~~~http
PUT /repository/raw-releases/products/billing-agent/2.7.1/linux-amd64/billing-agent.zip
Content-Type: application/zip
Authorization: <credential managed by client>

<binary request body>
~~~

This is an illustrative HTTP request; Authorization is generated by the client/auth mechanism, never hardcoded. Check response statuses per your Nexus version/deployment policy.

### 10.2. Repository Management APIs Differ from Path Upload APIs

The Nexus REST API has resources for managing Raw hosted/group/proxy repositories, for example:

~~~text
GET  /service/rest/v1/repositories
POST /service/rest/v1/repositories/raw/hosted
GET  /service/rest/v1/repositories/raw/hosted/{repositoryName}
PUT  /service/rest/v1/repositories/raw/hosted/{repositoryName}
~~~

These are repository configuration APIs. Uploading Raw assets generally uses HTTP PUT to `/repository/<repo>/<path>`. Distinguish repository-creation APIs from file-upload APIs. Consult the Swagger/API tab on your exact instance/version for API schemas. (Sonatype API Reference: https://help.sonatype.com/en/api-reference.html)

Use service accounts with upload/read permissions scoped to their tasks. Do not use admin APIs to bypass deployment policies.

### 10.3. Publishing the Manifest Last

The pipeline creates ZIPs/docs, generates `SHA256SUMS`/manifests, uploads files, GETs each file back, compares checksums, and then uploads the release manifest or updates the pointer last. Consumers only proceed once the marker exists and all checks pass.

Raw does not automatically enforce transactional/atomic releases; markers only work if consumers follow them.

## 11. Retention, Cleanup, Redeploy, and Backup

### 11.1. Retention by Content Type

| Content | Policy-Based Retention | Reason |
|---|---|---|
| Unpromoted staging uploads | Short, with owner/expiry | Prevent accumulation of partial files |
| Immutable release ZIPs | Per support/audit lifecycle | Required to reproduce deployments |
| Operational documentation | Retain current version and approved history | Traceability |
| CI logs/test evidence | Per audit requirements | Data grows rapidly |
| Nightly/preview builds | Limit count/age | No need to keep indefinitely |
| SBOM/provenance/signatures | Per release lifecycle | Proof of origin |

Cleanup policies/tasks depend on Nexus configuration and format capabilities. Define criteria by supported repository/path, creation date, or lifecycle; test in staging first. Never delete files referenced by manifests/releases or under legal hold.

### 11.2. Immutable Paths

If redeploy permits replacing content at the same path, the URL stays unchanged while bytes can change; client caches may retain old copies; old checksums/manifests fail to match; and investigations struggle to determine which copy consumers downloaded.

For official releases, use versioned paths and disable redeploy. When changes are needed, increment the version/build ID. For mutable docs, separate `current/` from versioned snapshots and control pointers.

### 11.3. Backup and Restore

Raw assets depend on both Nexus metadata and Blob Stores. Backups must follow supported Nexus procedures, ensuring database and blob data consistency per version/topology guidance. Never manually copy/delete a live blob store and treat it as a valid backup.

Plans should define RPO/RTO, database/blob store backups per Sonatype guidance, encryption, backup access controls, periodic restore drills, post-recovery GET/SHA-256/manifest/signature checks, and logging of any unrecoverable files.

## 12. Troubleshooting Scenarios

| Scenario | Possible Cause | Resolution |
| --- | --- | --- |
| PUT 401 | Missing/wrong/expired credentials | Check secret, auth method, username/token |
| PUT 403 | Identity lacks write privilege | Check roles on Raw hosted |
| PUT 404 | Wrong repository name/base URL/path | Check repository URL and endpoint |
| PUT 400/409 | Invalid request/path or deployment policy conflict | Read response/logs; check redeploy setting |
| Upload passes but GET 404 | Different upload vs. consumer path or wrong repository | Use exact PUT URL, GET from hosted |
| Browser renders text/downloads unexpectedly | Wrong Content-Disposition/Content-Type | Check response headers |
| Group returns old version | Multiple members share same path | Check member order, separate namespaces |
| ZIP checksum differs | Wrong upload, redeploy, transfer/storage issue | Stop using, compare pre-upload hash |
| Site missing assets | Multi-file upload stopped midway | Compare manifest/file list, upload missing parts |
| Consumer 403 but admin downloads | RBAC/read privilege/anonymous policy | Test read-only principal, grant proper permissions |
| Proxy fails to fetch remote | Remote URL/auth/TLS/network/routing | Check upstream and outbound logs |
| Disk grows abnormally | Uncleaned staging/evidence, duplicate releases | Classify paths, retention, and owners |
| Post-restore URL 404 | DB/blob inconsistency or incomplete restore | Recover per Nexus guidance |

### 12.1. Quick Verification

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} content_type=%{content_type}\n' \
  "https://nexus.example.org/repository/raw-releases/products/billing-agent/2.7.1/linux-amd64/billing-agent.zip"

curl --fail --show-error --output downloaded.zip \
  "https://nexus.example.org/repository/raw-releases/products/billing-agent/2.7.1/linux-amd64/billing-agent.zip"

sha256sum downloaded.zip
~~~

For private repositories, supply auth via a credential store/secret manager. Never place passwords in URLs. Record status, path, timestamp, principal ID (never tokens), and checksum.

## 13. Practical Exercises

### Exercise 1 — Raw Hosted and ZIP Release

Create a Raw hosted repo `raw-training-releases` on staging Nexus with `sample-agent-1.0.0.zip`, `README.md`, `SHA256SUMS`, and `manifest.json`.

1. Select an approved Blob Store.
2. Configure the redeploy policy for immutable releases.
3. Design the path `training/sample-agent/1.0.0/linux-amd64/`.
4. Upload each file via HTTP PUT.
5. GET back using a read-only consumer.
6. Compare SHA-256 and run `unzip -t`.

**Result:** files at exact paths, readable by consumer, matching hashes, and no admin credentials used.

### Exercise 2 — Uploading a Documentation Site

Given a site containing HTML, CSS, JS, images, and PDFs:

1. Upload each file preserving relative paths.
2. Select the appropriate Content Disposition.
3. Verify `index.html`, asset links, and download links.
4. Inspect response headers.
5. Confirm no secrets or out-of-scope data exist.

### Exercise 3 — Collision in a Raw Group

Two members share the path `manuals/current.pdf` with different contents. Predict the returned file based on member order. Redesign paths/groups so consumers do not depend on nonexistent conflict resolution.

### Exercise 4 — Upload Timeout

A CI PUT for a ZIP times out and does not know whether Nexus wrote the file:

1. GET the path and check status.
2. Compare SHA-256 with the local artifact.
3. If the file exists with the right hash, record the upload as successful.
4. If missing or hash mismatches, collect logs and handle per policy.
5. Do not enable Allow redeploy across the whole repository just to retry.

### Exercise 5 — Backup/Restore

Write a runbook for `raw-releases` covering RPO/RTO, database/blob backup, encryption, restore permissions, file download tests, SHA-256/signature checks, and owner sign-off.

## 14. Acceptance Checklist

- [ ] Confirmed files suit Raw rather than requiring a dedicated package format.
- [ ] Hosted/proxy/group repositories match intended purposes.
- [ ] Hosted repo has approved name, Blob Store, deployment policy, and Content Disposition.
- [ ] Paths include product, version, platform/build with no collisions.
- [ ] ZIPs are accompanied by manifests, SHA-256, and signatures/SBOM/provenance per policy.
- [ ] No secrets, private keys, or unintended files inside archives.
- [ ] Uploads use HTTP PUT to exact `/repository/<repo>/<path>` over HTTPS.
- [ ] Credentials are least-privilege service identities; no admin passwords in scripts.
- [ ] Multi-file publishes include manifests and completeness verification.
- [ ] Consumers download via read-only identities and exact URLs.
- [ ] Pre/post-upload SHA-256 match; signatures verified against independent trust anchors if present.
- [ ] ZIPs are tested/listed and checked for path traversal before extraction.
- [ ] Content-Type/Content-Disposition match consumer experience.
- [ ] Group member ordering is understood; no unintended path conflicts exist.
- [ ] Raw is not treated as a malware scanner; proper pipeline scanning exists.
- [ ] Redeploy/retention/cleanup have owners and change policies.
- [ ] Backup/restore tested; database/blob data consistent.
- [ ] CI stores commit, build ID, hashes, identity, URLs, status, and read-back evidence.

## Official References

1. [Sonatype — Raw Repositories](https://help.sonatype.com/en/raw-repositories.html): hosted/proxy/group, static websites, Content-Disposition, HTTP PUT, and group member resolution.
2. [Sonatype Support — Programmatically upload files into Nexus 3](https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3): HTTP PUT by repository path and REST components API.
3. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): current REST API, Swagger, and Raw repository configuration.
4. [Sonatype — Repository Management API](https://help.sonatype.com/en/repositories-api.html): creating, reading, and updating repository configurations.
5. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): hosted, proxy, and group concepts.
