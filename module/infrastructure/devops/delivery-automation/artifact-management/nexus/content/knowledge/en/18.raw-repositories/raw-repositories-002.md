# Creating Raw Hosted, Proxy, or Group Repositories Based on Requirements

> **Chapter:** Raw Repositories  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS

This lesson guides you through choosing, creating, and operating Raw hosted, proxy, and group repositories in Sonatype Nexus Repository; uploading/downloading via HTTP; distributing documentation, binaries, and static sites; managing permissions, caching, Content-Disposition, integrity, CI/CD, and troubleshooting.

## 1. What Is a Raw Repository?

Raw is a general-purpose format for storing and serving files over HTTP(S). Use cases include PDFs, DOCX files, ZIP/TAR.GZ archives, tools, agents, SDKs, binaries, firmware, installers, scripts, static websites, release notes, checksums, signatures, and manifests.

| Feature | Raw | Maven/npm |
|---|---|---|
| Management unit | Individual files | Components/packages with metadata |
| Version | Determined by path/filename conventions | Coordinates/name and version |
| Dependency | Not automatically understood | Understood by format/client |
| Publish | HTTP PUT or file upload | Format-specific protocol |
| Search | Primarily by path/filename | Extracted metadata |

Sonatype defines **each Raw file as an individual component with no grouping or metadata association**. If you upload release.zip, release.sha256, and release.sig, Nexus treats them as three separate files; pipelines must link them via paths, manifests, checksums, and release records. [Component Definitions](https://help.sonatype.com/en/nexus-repository-component-definitions.html)

## 2. Choosing Hosted, Proxy, or Group

### Hosted

Use Raw hosted for internal documentation, binaries/tools, static sites, release archives, firmware, checksums, signatures, and manifests published by the organization.

Logical path example:

```text
raw-releases/
└── billing-agent/
    ├── 1.4.2/
    │   ├── billing-agent-linux-amd64.tar.gz
    │   ├── billing-agent-linux-amd64.tar.gz.sha256
    │   └── billing-agent-linux-amd64.tar.gz.sig
    └── 1.4.1/
```

This is a path convention; Nexus does not derive package/version logic from folders.

### Proxy

Raw proxy serves static content from a remote HTTP(S) source, such as static websites, Maven sites on a web server, or directory trees containing archives. When a client GETs a path, Nexus checks its cache; if missing or needing revalidation, Nexus fetches from the remote.

The proxy does not modify HTML and does not rewrite URLs. Absolute links in HTML may cause browsers to call the original host, bypassing Nexus. Inspect URLs and assets before using a Raw proxy as a website mirror. [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html)

### Group

Example:

```text
raw-public (group)
  1. raw-releases (hosted)
  2. raw-docs (hosted)
  3. vendor-downloads (proxy)
```

A group gives consumers a single URL. A Raw group **has no conflict-resolution logic by package/version**: Nexus searches members in order and returns the first matching content. Overlapping paths between hosted and proxy members can cause member-order changes to change the bytes consumers receive. Uploads must target a specific hosted member. [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html)

| Need | Type |
|---|---|
| CI uploading company-built binaries | Hosted |
| Publishing documentation/static docs | Hosted |
| Caching archives from a web server | Proxy |
| Mirroring a static directory | Proxy |
| One URL reading multiple file repositories | Group |
| Uploading files | Hosted |

## 3. Designing Repositories and Paths

Suggested names: raw-releases, raw-docs, raw-internal-tools, vendor-downloads-proxy, raw-public. Avoid ambiguous names like raw1/files/test in production.

Raw does not understand groupId/artifactId/version. The path is the lookup contract; keep it consistent:

```text
/<team>/<project>/<version>/<filename>
/<team>/<project>/<version>/<os>-<arch>/<filename>
/docs/<product>/<release>/<filename>
/tools/<tool>/<version>/<platform>/<filename>
```

Principles:
- Do not reuse release versions for different content.
- Keep filenames stable and lowercase.
- Encode special characters according to URL semantics.
- Separate candidate/staging/releases by repository or namespace.
- Do not put secrets/tokens in filenames or query strings.
- Do not use timestamps as proof of integrity.

Static sites should use relative paths so relative links work:

```text
site/
├── index.html
├── getting-started/index.html
├── assets/app.css
├── assets/app.js
└── images/architecture.png
```

If HTML uses absolute URLs to a public host, browsers will call that host instead of Nexus. Use relative URLs or rewrite the base path at the build/reverse proxy step; verify the root page, subpages, CSS, JS, fonts, and images.

## 4. Creating Raw Hosted via the UI

**Nexus One UI**
1. Sign in with a repository administrator account.
2. Open **Settings → Repositories**.
3. Select **Create Repository**.
4. Select Format **raw**, Type **Hosted**.
5. Enter a Name, such as raw-releases.
6. Choose a Blob Store with suitable capacity, backup, and lifecycle.
7. Check Strict Content Type Validation, Deployment Policy, and Content-Disposition.
8. Enable Online and create the repository.
9. Reopen details and verify the URL, type, blob store, and state.

**Classic UI**
1. Open **Settings → Repository → Repositories**.
2. Select **Create repository**.
3. Select recipe **raw (hosted)**.
4. Enter a name and choose a blob store.
5. Check raw content settings, write policy, and Content-Disposition.
6. Create the repository and verify.

Administrative permissions to create a repository typically require nx-repository-admin-*-*-add and nx-repository-admin-*-*-read. [Creating Repositories](https://help.sonatype.com/en/creating-repositories.html)

| Setting | Meaning | Recommendation |
|---|---|---|
| Online | Repository serves requests | Enable after configuration |
| Blob Store | Storage location for bytes | Backend with capacity/backup |
| Strict Content Type Validation | Validates content type | Choose based on clients and test with real files |
| Deployment/Write Policy | Controls overwriting | Prevent release overwrites if supported by policy |
| Content-Disposition | Whether browser renders or downloads file | Choose based on content |
| Cleanup | File retention/deletion | Finalize rollback needs before applying |

Raw lacks package version metadata to protect releases. Use versioned paths and policies restricting overwrites.

## 5. Uploading Files with HTTP PUT

Repository URL:

```text
https://nexus.example.internal/repository/raw-releases/<path>/<filename>
```

Example:

```bash
curl --fail --show-error --silent \
  --user "$NEXUS_RAW_USER:$NEXUS_RAW_TOKEN" \
  --upload-file ./operations.pdf \
  "https://nexus.example.internal/repository/raw-docs/operations/2026.11/operations.pdf"
```

HTTP PUT creates content at the target path in hosted Raw. Sonatype illustrates `curl --upload-file` and GETting the same URL after upload. [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html)

Use HTTPS only; inject credentials from a secret store; verify write permissions, HTTP status, and response body; use unique paths/versions; do not upload to a group/proxy; and do not write files directly to the blob store filesystem.

### Uploading a Multi-File Website

PUT each file while preserving relative paths. The upload script should select reviewed build output, URL-encode paths, fail the pipeline if any PUT fails, generate manifests/checksums, and avoid deleting the old version before the new build is verified. Raw does not provide atomic transactions across multiple HTTP PUTs; upload to a versioned path, verify all files, then switch routing/pointers.

### Readback Verification

```bash
curl --fail --show-error --silent \
  --user "$NEXUS_RAW_READ_USER:$NEXUS_RAW_READ_TOKEN" \
  -o ./operations.downloaded.pdf \
  "https://nexus.example.internal/repository/raw-docs/operations/2026.11/operations.pdf"

sha256sum operations.pdf operations.downloaded.pdf
```

PowerShell `Get-FileHash` with SHA256 can also be used. Hashes must match; HTTP 201/204/200 status depending on behavior does not replace a GET check.

## 6. Raw Proxy: Remote URL and Caching

Create a proxy:
1. Open Create Repository.
2. Select Format raw, Type Proxy.
3. Name it node-dist-proxy.
4. Enter the Remote Storage URL, e.g. https://nodejs.org/dist/.
5. Configure HTTP/network authentication if required by upstream.
6. Select blob store, Online, and cache fields.
7. Create the repository and verify remote status.

Example archive download:

```bash
curl --fail --show-error --silent \
  "https://nexus.example.internal/repository/node-dist-proxy/v22.11.0/node-v22.11.0-linux-x64.tar.xz" \
  -o node-v22.11.0-linux-x64.tar.xz
```

Proxy fields may include:
- **Maximum Component Age:** how long cached files are considered fresh before checking the remote.
- **Maximum Metadata Age:** age of metadata before rechecking, if the recipe has metadata.
- **Negative Cache:** caches Not Found results for a TTL.

Raw is file-oriented and lacks package metadata like Maven. Do not project maven-metadata.xml/npm packument semantics onto Raw. Check the actual fields on your Raw proxy recipe and Nexus version.

When a proxy returns 404:
1. Verify the URL/path exists directly upstream.
2. Check the Remote Storage URL and path mapping.
3. Check Online status, DNS, TLS, and egress.
4. Check Not Found Cache/TTL.
5. If stale, invalidate that specific proxy and GET again.
6. Record status and timestamps before/after.

Sonatype notes that Repository Firewall coverage for Raw proxies is limited to open-source components in the catalog from supported registries. Raw is not a general-purpose malware scanner for PDFs, firmware, executables, or arbitrary files; use a separate scanning system. [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html)

## 7. Raw Group and Content-Disposition

### Member Order

Create a group with Format raw, Type Group; select members in order, then verify URL/Online status. For example, raw-releases has `/tools/agent/latest.zip` (internal build), and vendor-proxy also has the same path. If hosted comes first, the group returns the content in hosted; changing order can change the bytes without changing the URL.

Prioritize internal hosted repos; avoid duplicate paths; use `/internal/` and `/vendor/` namespaces; test collisions in a lab; and audit every member-order change. Privileges on a group apply to transitive members when requested via the group URL; direct member URLs require separate privileges. [Repository Types](https://help.sonatype.com/en/repository-types.html)

### Inline or Attachment?

Raw supports Content-Disposition so browsers display files inline or download them as attachments.

| Value | Behavior | Use Case |
|---|---|---|
| Attachment | Browser downloads file | ZIPs, binaries, installers, release archives |
| Inline | Browser attempts to render | HTML, images, PDF viewer, static docs |

Sonatype defaults to **Attachment** for new Raw repositories; this can be changed to **Inline** in Raw settings. Binaries/executables should generally use Attachment; static websites need Inline. This header does not guarantee MIME/CSP/security. Do not render untrusted content inline without evaluating XSS/content sniffing risks. [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html)

Inspect headers:

```bash
curl -sSI "https://nexus.example.internal/repository/raw-docs/index.html"
```

## 8. UI Upload, HTTP, and REST API

Nexus UI upload:
1. Go to Browse/Upload.
2. Select the Raw hosted repository.
3. Choose one or more files.
4. Provide the path in the form.
5. Upload and verify the result.

UI uploads typically require `nx-component-upload` and `nx-repository-view-raw-<repository>-edit`; viewing results requires browse/read. UI upload only targets hosted repositories; Raw does not restrict extensions. [Uploading Components](https://help.sonatype.com/en/uploading-components.html)

Raw repository management API:

```http
POST /service/rest/v1/repositories/raw/hosted
GET  /service/rest/v1/repositories/raw/hosted/{repositoryName}
PUT  /service/rest/v1/repositories/raw/hosted/{repositoryName}
POST /service/rest/v1/repositories/raw/proxy
GET  /service/rest/v1/repositories/raw/proxy/{repositoryName}
PUT  /service/rest/v1/repositories/raw/proxy/{repositoryName}
POST /service/rest/v1/repositories/raw/group
GET  /service/rest/v1/repositories/raw/group/{repositoryName}
PUT  /service/rest/v1/repositories/raw/group/{repositoryName}
```

This is the **repository configuration management API**, not the file upload endpoint. Content uploads use the repository URL/HTTP PUT or the UI. Schemas depend on version; check API Reference/Swagger. [API Reference](https://help.sonatype.com/en/api-reference.html)

## 9. Permissions and Content Selectors

| Role | Target | Permissions |
|---|---|---|
| CI publisher | Specific Raw hosted | Required add/edit |
| Consumer | Approved Raw group/hosted | browse/read |
| Proxy reader | Raw proxy via selected endpoint | browse/read |
| Repository admin | Repository administration | add/edit/delete repos per duties |

Privileges typically follow `nx-repository-view-raw-<repo>-read`, `browse`, `add`, `edit`, `delete`. Upload Components UI also needs `nx-component-upload`; HTTP PUT authorization depends on write permissions and auth realms. Verify in Security → Roles/Privileges.

Raw supports **basic-level** Content Selectors, filtering by format/path. Example:

```text
format == "raw" and path =^ "/engineering/"
```

Content Selectors attach to custom privileges, then roles/groups/users. Raw selectors lack package metadata like Maven groupId/version. Test selectors with PUT/GET/DELETE before relying on them as a security boundary. [Content Selectors](https://help.sonatype.com/en/content-selectors.html)

## 10. CI/CD, Integrity, and Retention

Pipeline:
1. Check out a pinned commit.
2. Build binaries/site in a clean workspace.
3. Run unit/integration/security tests.
4. Generate SHA-256 checksums and signatures if policy requires.
5. Upload to a versioned path in Raw hosted.
6. Perform GET readback using consumer credentials or the group.
7. Compare SHA-256 checksums and file lists.
8. Create a release manifest including commit, build ID, path, size, hash, and approval.
9. After approval, update pointers/aliases if using stable/current; do not modify versioned path content.
10. Retain older versions per rollback policy.

Upload example:

```bash
set -euo pipefail
FILE="dist/billing-agent-linux-amd64.tar.gz"
BASE_URL="https://nexus.example.internal/repository/raw-releases"
REMOTE_PATH="engineering/billing-agent/1.4.2/linux-amd64"

sha256sum "$FILE" > "$FILE.sha256"

curl --fail --silent --show-error \
  --user "$NEXUS_RAW_USER:$NEXUS_RAW_TOKEN" \
  --upload-file "$FILE" \
  "$BASE_URL/$REMOTE_PATH/billing-agent-linux-amd64.tar.gz"

curl --fail --silent --show-error \
  --user "$NEXUS_RAW_USER:$NEXUS_RAW_TOKEN" \
  --upload-file "$FILE.sha256" \
  "$BASE_URL/$REMOTE_PATH/billing-agent-linux-amd64.tar.gz.sha256"
```

Obtain users/tokens from a secret store, never hardcode. Log URLs/paths/statuses, not credentials.

Readback:

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_RAW_READ_USER:$NEXUS_RAW_READ_TOKEN" \
  -o downloaded.tar.gz \
  "https://nexus.example.internal/repository/raw-public/engineering/billing-agent/1.4.2/linux-amd64/billing-agent-linux-amd64.tar.gz"

sha256sum "$FILE" downloaded.tar.gz
```

Raw does not inherently understand versions/dependencies/provenance. Each release should have an immutable path, checksums, signatures if needed, a manifest listing files/sizes/hashes/source commit/build ID, and appropriate backup/restore. Manifests are managed by the pipeline; Nexus does not automatically verify hashes for all files.

Cleanup requires caution: in Raw, each file is a separate component; deleting part of a release can leave a manifest pointing to missing files. Preview, verify paths/versions, and check rollback needs before cleanup. Physical disk usage may only shrink after compaction/GC depending on backend/version.

## 11. Troubleshooting

| Symptom | Cause | Check |
|---|---|---|
| PUT 401 | Wrong credentials/token or realm | Account, realm, HTTPS |
| PUT 403 | Missing write/edit or selector mismatch | Hosted privileges and path |
| PUT 404 | Wrong repo/path or offline | Details and URL |
| PUT overwrote file | Write policy allows redeploy | Versioned path, publisher role |
| GET 404 after upload | Wrong repo/path or group member | GET direct hosted then group |
| Group returns wrong file | Duplicate path/member order | Check each member |
| Proxy 404 | Wrong upstream path, missing file, negative cache | GET upstream, remote URL, TTL |
| Proxy 502/503 | DNS/TLS/network/upstream timeout | Remote status, egress, logs |
| HTML opens but CSS/JS fail | Absolute URL bypass or wrong relative path | Inspect HTML/network, base path |
| Browser downloads instead of rendering | Content-Disposition Attachment | Header and Inline if suitable |
| Unsafe inline file | Active/untrusted content or wrong MIME | Attachment, scan, separate repo |
| Readback hash mismatch | Wrong upload, download error, or shadowing | Direct hosted, size, hash, order |
| Disk not freed after cleanup | Soft-deleted blobs not compacted | Tasks/blob store |
| Site shows half old, half new | Non-atomic multi-PUT/caching | Versioned paths then switch routing |

Diagnose in order: repository/type → path → account/privilege → direct hosted/proxy → group order → HTTP response/headers → hashes/logs → upstream/cache. Do not delete repositories or disable authentication to fix path errors.

## 12. Lab: Building Three Raw Repositories

**Hosted binary:** create `raw-lab-hosted`; PUT `hello.txt`/checksum to a versioned path; GET with a reader; compare hashes; try PUTting again to observe write policy.

**Proxy archive:** create `raw-lab-proxy` pointing to an upstream directory/archive; GET a file, compare status/size/hash; GET again to observe caching; request a nonexistent file; invalidate that specific lab proxy and compare results.

**Group collision:** create two hosted repos; upload `collision.txt` with content A/B; create a group with A before B; GET via the group; swap the order in the lab and observe the bytes change.

**Static site:** upload a site preserving relative paths; select Inline; verify CSS/images; test an absolute URL; record headers and base path.

## 13. Self-Check Questions

1. How does a Raw repository treat a file as a component?
2. Why does Raw not replace Maven/npm for packages requiring dependency metadata?
3. How do hosted, proxy, and group differ in data flow?
4. What types of content is a Raw proxy suited to mirror?
5. Why does a Raw proxy not rewrite absolute URLs in HTML?
6. What rule does a Raw group use to handle duplicate paths?
7. Why is uploading to a group not a default publishing workflow?
8. What URL structure does HTTP PUT use?
9. Which privileges are needed for the Upload Components UI and reading results?
10. How does Inline differ from Attachment in browser behavior?
11. When should Raw docs be separated from Raw binary releases?
12. What level of metadata do Raw Content Selectors support?
13. Why is a separate checksum file not automatically linked to a binary by Nexus?
14. How do you deploy a static site while avoiding a half-old, half-new state?
15. Why are versioned paths safer than overwriting `latest.zip`?
16. If a file fetched via a group has a different hash from direct hosted, what should you check?
17. How can cleaning up a Raw release leave a manifest missing files?
18. Which fields should a release manifest store for auditing/rollback?

## 14. Official Documentation

1. [Sonatype — Raw Repositories](https://help.sonatype.com/en/raw-repositories.html) — hosted/proxy/group, non-rewriting proxy URLs, Content-Disposition, and HTTP PUT.
2. [Sonatype — Uploading Components](https://help.sonatype.com/en/uploading-components.html) — nx-component-upload, edit privilege, and Raw uploads.
3. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted/proxy/group, caching, member order, and group permissions.
4. [Sonatype — Creating Repositories](https://help.sonatype.com/en/creating-repositories.html) — creating repositories via Nexus One UI.
5. [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html) — path selectors, Raw basic support, and privilege mapping.
6. [Sonatype — API Reference](https://help.sonatype.com/en/api-reference.html) — REST API to create/get/update Raw hosted, proxy, group.
7. [Sonatype — Component Definitions](https://help.sonatype.com/en/nexus-repository-component-definitions.html) — each Raw file is a separate component.

> **Completion Criteria:** choose the right Raw hosted/proxy/group; publish/download files via path conventions; verify HTTP responses and SHA-256; understand member order, proxy cache, Content-Disposition, and URL semantics; configure proper roles/selectors; implement CI/CD with versioned paths, integrity, retention, and rollback.
