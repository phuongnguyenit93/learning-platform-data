# Determining When to Use Raw Instead of a Specialized Format

## 1. What Need Does Raw Address?

Sonatype Nexus Repository supports many package and registry formats such as Maven, npm, Docker, PyPI, NuGet, Go, and other ecosystems. Those specialized formats understand the layout, metadata, and protocol of their corresponding tools. However, many workflows only need to **store and distribute files over HTTP** without requiring a package manager to understand package structure.

That is the right scenario to consider a **Raw repository**: static files, built websites, documentation, installers, archives, checksums, manifests, or CI-packaged binaries. Raw provides HTTP-like path-based access; it does not turn a file into a Maven artifact, npm package, or OCI image.

This lesson belongs to the **Raw Repositories** chapter of the Sonatype Nexus Repository operations module. The goal is to make informed decisions between Raw and specialized formats, understand the limitations of Raw hosted/proxy/group repositories, and design naming, metadata, integrity, permissions, retention, and upload/download workflows.

After this lesson, you will be able to:

1. Identify use cases suited for Raw and cases requiring a specialized format.
2. Choose Raw hosted, proxy, or group based on data flow.
3. Design path/layout and file versioning conventions.
4. Upload/download using HTTP clients, curl, and CI pipelines.
5. Control Content-Disposition, MIME types, and Strict Content Type Validation.
6. Manage authentication, RBAC, checksums, manifests, caching, and cleanup.
7. Identify Raw proxy/group limitations, especially absolute URLs and member conflicts.
8. Build checklists for decision-making, testing, and production operations.

> **Principle:** Choose Raw when the actual requirement is distributing files by HTTP path. Choose a specialized format when clients need protocol support, metadata, version resolution, dependency graphs, registry manifests, or format-specific semantics.

## 2. Raw vs. Specialized Formats

| Criterion | Raw | Specialized Format |
|---|---|---|
| Management unit | Files and paths | Components/packages/images per protocol |
| Metadata | Organization-defined or stored alongside assets | Format-specific, e.g., POM, package metadata, index, manifest |
| Version resolution | Self-designed path/manifest conventions | Client understands versions and metadata |
| Dependency graph | Not automatically resolved | Can be supported by the client |
| Publish | HTTP PUT or appropriate file upload | Specialized commands like Maven deploy, npm publish, Docker push |
| Download | HTTP GET/HEAD by URL/path | Package manager/registry client |
| Integrity | Self-organized checksums/signatures/manifests | May have format-specific checksums/metadata |
| Group | Aggregates paths; does not resolve conflicts semantically | Has format-specific rules |
| Security scanning | Does not automatically scan arbitrary files for malware | Policy capabilities depend on format/edition/integration |
| Client | Browser, curl, scripts, HTTP clients | Package manager/registry client |

Raw is a **controlled file repository**, not a general-purpose package manager.

### 2.1. When Is Raw Appropriate?

- Built static websites consisting of HTML/CSS/JavaScript and images.
- Installers, binaries, and archives not belonging to a supported package format.
- Documentation, exported runbooks, PDFs, and release notes.
- Sample configuration files, templates, or deployment datasets.
- Firmware or custom packages needing downloads at stable URLs.
- CI outputs where consumers only need to download files by path and verify checksums.
- Mirroring a static website or upstream download directory via a Raw proxy when policy allows.

### 2.2. When Should You Use a Specialized Format?

| Need | Choice |
|---|---|
| Maven needing GAV, POM, dependency resolution | Maven2 hosted/proxy/group |
| Node.js needing metadata, semver, and tarballs | npm hosted/proxy/group |
| Docker/Kubernetes needing manifests, layers, and registry API | Docker/OCI |
| Python needing wheels/sdists and simple index | PyPI |
| .NET needing NuGet package metadata | NuGet |
| Go needing module proxy/checksum semantics | Go repository |
| Helm needing chart/OCI flows | Helm/OCI depending on use case |
| Arbitrary files needing only HTTP download | Raw hosted |
| Caching static websites/file trees | Raw proxy |
| One URL aggregating multiple static file trees | Raw group if member order/conflict behavior is acceptable |

If consumers need to find the latest compatible version, resolve dependencies, understand signatures/indexes, or publish using registry commands, Raw will force the development team to build those mechanisms themselves. A specialized format is usually the better choice.

## 3. Three Types of Raw Repositories

| Type | Purpose | Source of Bytes |
|---|---|---|
| **Raw hosted** | Store and distribute files published by the organization | CI/operator/upload client |
| **Raw proxy** | Cache upstream websites or file directories | Remote HTTP server/another Nexus |
| **Raw group** | Provide a single URL for multiple Raw members | Hosted/proxy/group in order |

### 3.1. Raw Hosted

Use when the team owns the files and wants to store releases in Nexus:

~~~text
raw-releases/
  team-a/agent/2.4.1/
    agent-linux-amd64.tar.gz
    agent-linux-amd64.tar.gz.sha256
    manifest.json
    README.txt
~~~

CI uploads files after build/test; consumers download from the hosted URL. This is typically the right choice for internal release files and static websites.

### 3.2. Raw Proxy

Use when an upstream publishes static files over an HTTP directory structure. For example, an upstream provides versioned archives or a static website. The Nexus proxy caches requested paths.

~~~text
raw-downloads-proxy
Remote storage: https://downloads.example.org/releases/
~~~

Sonatype documentation notes that a Raw proxy can proxy static websites or directory structures to distribute archives, such as the Node.js download tree. The proxy **does not rewrite content**. If HTML contains absolute URLs pointing to another host, browsers may fetch resources directly from that host and bypass the Nexus proxy.

A Raw proxy is not an independent backup of the upstream website. Caching depends on age/policy, and the upstream can delete or replace files.

### 3.3. Raw Group

~~~text
downloads (group)
  1. internal-releases (hosted)
  2. vendor-mirror (proxy)
  3. archived-files (hosted)
~~~

A Raw group has no conflict-resolution logic across members. Requests are checked in order and the first matching content is returned. Therefore, avoid having the same path with different content across multiple members; order members intentionally; do not use a group to merge two website trees with overlapping paths; use dedicated namespaces to avoid collisions; and test paths after changing members.

## 4. Deciding Between Raw and a Specialized Format

| Question | Decision Direction |
|---|---|
| Does the client need specific protocol/package semantics? | Prefer a specialized format |
| Is automatic dependency/version metadata resolution needed? | Prefer a specialized format |
| Do consumers only need HTTP GET/HEAD for files by path? | Raw is a good candidate |
| Need to publish a static website? | Raw hosted |
| Need to mirror a static directory/file tree? | Consider Raw proxy |
| Need to combine multiple static file sources? | Raw group, if paths do not conflict |
| Need ecosystem signatures/indexes/security policies? | Specialized format or an independent workflow |
| Do files need complex versioning/promotion workflows? | Specialized format or an external release catalog |

For example, an internal installer has three files by OS/architecture, checksums, a manifest, and release notes. Users only download files and do not resolve dependencies. Raw hosted can store:

~~~text
raw-releases/product-x/4.2.0/
  product-x-linux-amd64.tar.gz
  product-x-windows-x64.zip
  product-x-macos-arm64.zip
  manifest.json
  SHA256SUMS
  release-notes.md
~~~

Conversely, a Java library needing groupId/artifactId/version, POMs, and transitive dependencies should use Maven hosted/proxy/group. Putting JARs/POMs in Raw does not make Maven automatically recognize them as Maven artifacts.

A built static website consisting of index.html, CSS, JS, and images can use Raw hosted. You must check MIME types, relative paths, and absolute URLs. Requests to CDNs/external hosts will not automatically route through the Nexus proxy.

## 5. Designing Paths and Naming Conventions

Raw does not enforce a common package layout. The organization must define a stable layout:

~~~text
<repository>/
  <team>/
    <product>/
      <version>/
        <platform-or-variant>/
          <filename>
        manifest.json
        SHA256SUMS
        signature.asc
        release-notes.md
~~~

Conventions to standardize:

- Use lowercase and safe characters for path names, avoiding spaces.
- Use explicit versions; avoid ambiguous names like `new`, `final2`, `latest-final`.
- Distinguish release, nightly/snapshot, and candidate builds by path or repository policy.
- Include OS/architecture/variant in the path if binaries differ.
- Do not include credentials or sensitive data in URLs.
- Do not replace already-published release files; use a new version/path when fixing binaries.
- Include a shared manifest and checksums alongside artifacts when appropriate.
- Avoid filenames tied to build machines or unstable local paths.

### 5.1. Example Manifest

~~~json
{
  "schemaVersion": 1,
  "product": "agent",
  "version": "2.4.1",
  "source": {
    "repository": "https://git.example.org/platform/agent",
    "commit": "FULL_COMMIT_SHA"
  },
  "build": {
    "system": "ci.example.org",
    "runId": "84271",
    "runAttempt": 1
  },
  "files": [
    {
      "path": "linux-amd64/agent.tar.gz",
      "size": 4812390,
      "sha256": "ACTUAL_SHA256"
    }
  ]
}
~~~

This is an organization-defined manifest, not a Nexus schema. Populate size/hash from the actual file after packaging. If tamper protection is required, sign the manifest or issue an attestation; a checksum alongside an artifact is only useful when the checksum source is trusted.

## 6. Creating a Raw Hosted Repository

In the Nexus UI (menu labels may vary by version):

1. Open **Settings → Repositories → Create Repository**.
2. Select format **raw**, type **hosted**.
3. Enter a name, for example raw-releases.
4. Select a blob store suited for retention, capacity, and backup.
5. Configure **Deployment Policy** according to write/overwrite requirements.
6. Configure **Content Disposition** as Attachment or Inline.
7. Review **Strict Content Type Validation** and expected MIME types.
8. Save the repository and record the URL.

### 6.1. Deployment Policy

Deployment policy determines whether redeploying/overwriting files is allowed as supported by the repository. For releases, immutability should be preferred:

- CI only publishes versions/paths that do not yet exist.
- When fixing a binary, publish a new version.
- Only enable Allow redeploy when there is a clear use case, strict write permissions, and auditing.
- Test uploading to the same path twice in a lab before deciding for production.

Do not enable redeploy just to make pipeline reruns more convenient. Reruns with different bytes can cause an old URL to point to different content and break checksums/traceability.

### 6.2. Content Disposition

HTTP Content-Disposition tells browsers whether to display content or download it:

| Value | Typical Behavior | Use Case |
|---|---|---|
| **Attachment** | Browser prompts to download the file | Installers, archives, binaries |
| **Inline** | Browser attempts to render based on MIME type | Static websites, HTML, approved PDFs/images |

Raw documentation notes that new repositories default to **Attachment**; this can be changed to **Inline** when rendering websites. Do not set Inline arbitrarily for active content such as HTML/JavaScript. Evaluate origin, CSP, domain isolation, browser security, and read permissions before serving web content.

### 6.3. Strict Content Type Validation

Raw has a Strict Content Type Validation option. If Nexus rejects a file because its MIME type mismatches or is unrecognized, check the setting, file type, and Content-Type. Sonatype notes that strict validation can be disabled when encountering MIME issues in Raw hosted; however, security policy must be evaluated. Do not disable it broadly if only one metadata file is misconfigured. It is better to standardize MIME types in the pipeline or scope exceptions to an appropriate repository.

## 7. Uploading Files to Raw Hosted

Raw hosted supports uploading files via HTTP PUT to a repository path. Example:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_RAW_USER:$NEXUS_RAW_PASSWORD" \
  --upload-file ./agent.tar.gz \
  "https://nexus.example.org/repository/raw-releases/platform/agent/2.4.1/linux-amd64/agent.tar.gz"
~~~

Use HTTPS with a valid CA; obtain credentials from a secret manager/CI variables; do not hardcode or enable shell tracing that exposes variables. The URL must match the exact repository name and relative path. Check HTTP status/body. Do not treat a 2xx upload response as sufficient; re-download and verify the checksum.

### 7.1. Publishing a Static Website

A multi-file website requires uploading each file to its corresponding path. Bash/Linux example:

~~~bash
set -euo pipefail

ROOT="site"
BASE_URL="https://nexus.example.org/repository/raw-sites/manual/2.4.1"

find "$ROOT" -type f -print0 |
while IFS= read -r -d '' file; do
  relative="$(realpath --relative-to="$ROOT" "$file")"
  target="$BASE_URL/$relative"
  curl --fail --show-error \
    --user "$NEXUS_RAW_USER:$NEXUS_RAW_PASSWORD" \
    --upload-file "$file" "$target"
done
~~~

This sample requires GNU realpath; check URL encoding if filenames contain special characters. Download index.html along with CSS/JS/images, open the hosted URL, and test relative links/MIME types.

### 7.2. Multi-File Uploads Are Not Atomic Transactions

Per-file HTTP PUTs do not create a transaction for the entire website. If one out of twenty files fails, a partial site may already be visible. To prevent consumers from seeing an incomplete build:

1. Publish to a new version/path not yet referenced by consumers.
2. Upload all assets, the manifest, and checksums.
3. Download/verify all files.
4. Only after verification, update the separate pointer/index/release catalog.
5. If the pointer resides in Raw, carefully manage overwrite/atomicity.

## 8. Downloading and Verifying Raw URLs

~~~bash
curl --fail --show-error --location \
  --output agent.tar.gz \
  "https://nexus.example.org/repository/raw-releases/platform/agent/2.4.1/linux-amd64/agent.tar.gz"

sha256sum agent.tar.gz
sha256sum -c SHA256SUMS
~~~

You can inspect response headers:

~~~bash
curl --head \
  "https://nexus.example.org/repository/raw-releases/platform/agent/2.4.1/manifest.json"
~~~

HEAD responses may include Content-Type, Content-Length, Last-Modified, ETag, or other headers depending on the server/version. **Do not assume ETag is always a SHA-256**; pipeline digests stored in the manifest are generally a clearer verification standard.

## 9. Raw Proxy: Mirroring Static Content

Example:

~~~text
Name: node-downloads
Type: raw proxy
Remote storage: https://nodejs.org/dist/
~~~

Clients can download files through the Nexus proxy:

~~~text
https://nexus.example.org/repository/node-downloads/v22.12.0/node-v22.12.0-linux-x64.tar.xz
~~~

The Remote URL must match the upstream structure and organizational policy. Websites with redirects, custom directory indexes, tokens, or JavaScript-generated routes may not work as expected.

Sonatype explicitly states that content through a Raw proxy **is not modified**. HTML retains absolute URLs; browsers may request CSS/JS/images from the original host and bypass the Nexus proxy. Cookies, CORS, CSP, redirects, and origin policies still depend on the source website. A Raw proxy does not rewrite an entire website into a complete mirror.

If you need to mirror a website to operate offline/isolated, identify all assets, rewrite links per policy, or build the website separately and publish it to Raw hosted.

### 9.1. Caching and Repository Firewall

The proxy caches according to Nexus mechanisms and upstream headers. Evaluate cache age, ETag/Last-Modified, negative caching, upstream auth/rate limits, deleted/replaced files, and cache invalidation procedures. Do not treat the cache as an authoritative backup. If upstream artifacts must be retained immutably long-term, download/verify them and publish to Raw hosted.

Sonatype notes that Raw proxy Firewall coverage is limited to open-source components in the catalog originating from supported registries. Raw support **does not provide general malware scanning for arbitrary files**. Internal installers/binaries require separate scanning, signing, and vulnerability review processes.

## 10. Raw Group: Paths and Conflicts

~~~text
raw-downloads (group)
  1. internal-releases
  2. vendor-proxy
  3. legacy-archive
~~~

When a request arrives, Nexus checks members in order and returns the **first content matching the path**. Raw does not merge directories or resolve versions semantically.

Suppose two members both have the path:

~~~text
/tools/agent/2.4.1/manifest.json
~~~

If the contents differ, the result depends on member order. The solution is to avoid duplicate paths, use separate namespaces like /internal/ and /vendor-a/, review ordering, record the URL of the member owning the release, and verify digests after group changes.

A Nexus group can grant privileges to transitive members when requests go through the group if configured appropriately; direct requests to members still require separate permissions. Test both the group URL and member URLs with a consumer account.

## 11. RBAC, Content Exposure, and Security

| Role | Recommended Permissions |
|---|---|
| CI publisher | Upload/edit to assigned Raw hosted repository |
| Consumer | Browse/read/download permitted files |
| Auditor | Read metadata/logs/evidence |
| Repository admin | Create/edit/delete repositories and policies |
| Anonymous | Read only if content is approved for public access |

The Uploading Components documentation specifies upload and repository edit privileges; viewing results requires browse/read. Uploading via HTTP PUT must be verified for exact behavior/privileges on the target Nexus version using a test account.

Principles:

- Do not enable anonymous read for internal files.
- Publishers do not need full-repository delete permissions.
- Use content selectors/path policies when supported.
- Do not place secrets, private keys, or .env files inside websites/archives.
- Do not serve active HTML/JavaScript from the same Nexus administrative origin without assessing risk.
- Use HTTPS and secret rotation.
- Record the publish identity and CI run.
- Control download bandwidth and public exposure via a reverse proxy.

Raw hosted with Content-Disposition Inline can render HTML in browsers. Content with untrusted scripts can introduce XSS/origin-trust risks. Consider a separate subdomain, isolated cookie/auth domains, CSP/security headers, static content review, and using Attachment for binaries.

## 12. Checksums, Signatures, and Traceability

Raw does not inherently provide package identity or semantic versioning like Maven/npm. Pipelines should generate independent evidence:

~~~text
release/
  manifest.json
  SHA256SUMS
  SHA256SUMS.sig
  agent-linux-amd64.tar.gz
  agent-windows-x64.zip
~~~

Safe sequence:

1. Check out a pinned commit.
2. Build/test and run security checks.
3. Package the final files.
4. Generate SHA-256 checksums and the manifest.
5. Sign the checksums/manifest if required by policy.
6. Upload to a new version path in Raw hosted.
7. Re-download from Nexus and recompute digests.
8. Compare against the manifest and mark the release verified.
9. Update the release catalog/consumer link last.

Example checksum generation:

~~~bash
set -euo pipefail
OUT="dist"
test -f "$OUT/agent-linux-amd64.tar.gz"
test -f "$OUT/agent-windows-x64.zip"
(
  cd "$OUT"
  sha256sum agent-linux-amd64.tar.gz agent-windows-x64.zip > SHA256SUMS
)
~~~

The manifest records source URL, full commit SHA, CI run ID/attempt, toolchain version, and per-file digests. Private keys are managed in KMS/HSM or a secret system, not stored in the workspace or Raw repository. A checksum alongside an artifact does not constitute provenance if an attacker can replace both the file and the checksum.

## 13. Retention, Cleanup, Storage, and Backup

| Content | Recommended Policy |
|---|---|
| Release installers | Retain per product lifecycle and rollback needs |
| Nightly/snapshot | Short TTL, clear path/version |
| Static documentation | Retain current version and archive |
| Proxy cache | Per cache policy; can re-download if upstream remains available |
| Manifests/checksums/signatures | Retain at least as long as referenced artifacts |
| Audit/build records | Per audit/security retention requirements |

Raw does not understand organization-defined semantic versions. Cleanup relies on supported tasks/path policies; do not use broad deletion regexes without simulating the deletion list first.

Capacity estimation:

~~~text
Total storage ≈ file sizes of retained releases
              + website assets
              + proxy cache
              + metadata/overhead
              + safety headroom
~~~

Monitor blob store capacity, growth rate, file counts/upload sizes, cache hit/miss ratios, download latency, and storage errors. Websites with many small assets create high request/component counts; large archives stress bandwidth and timeouts.

Nexus backups must keep the database, blob stores, and configuration consistent per Sonatype-supported methods for your version/deployment. Restore drills should verify paths, bytes/checksums, Content-Disposition/MIME, permissions, group order, proxy settings, and actual download permissions.

## 14. API and Automation

Raw is commonly automated using HTTP PUT to a URL:

~~~text
https://<nexus-host>/repository/<raw-hosted-name>/<path>/<filename>
~~~

Example:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_RAW_USER:$NEXUS_RAW_PASSWORD" \
  --upload-file ./manifest.json \
  "https://nexus.example.org/repository/raw-releases/platform/agent/2.4.1/manifest.json"
~~~

Use the Browse endpoint to display contents and consult the API Reference for your exact Nexus version. The REST API has endpoints to manage Raw hosted/proxy/group repositories as well as the Components API; repository administration endpoints are for creating/updating configuration, not to be confused with file upload endpoints. HTTP PUT is generally convenient for flexible Raw paths per Raw documentation.

Before automating, use a dedicated role, avoid sending admin tokens, handle pagination, and do not use API deletes in place of cleanup policies without understanding the impact.

## 15. Troubleshooting

| Symptom | Possible Cause | Check |
|---|---|---|
| PUT returns 401 | Wrong credentials/auth realm/endpoint | Login, token, TLS, request logs |
| PUT returns 403 | Missing upload/edit privilege or blocked by path policy | Role, repository privileges, selector |
| PUT returns 404 | Wrong repo/path, offline, or misrouted | Browse URL, status, reverse proxy |
| PUT returns 405 | Method not supported by route/endpoint | Raw hosted endpoint, method allowlist |
| PUT does not overwrite | Deployment policy forbids redeploy | Hosted policy, version path |
| PUT returns 413 | Reverse proxy body limit | Ingress/proxy config |
| Incomplete upload | Network timeout or storage pressure | File size, bytes, blob metrics |
| Browser downloads instead of rendering | Content-Disposition Attachment | Inline if use case is approved |
| HTML renders incorrectly | Wrong MIME or Content-Disposition | Content-Type, strict validation |
| Website missing CSS/images | Wrong relative path, absolute URL bypassing proxy | HTML source, asset URLs |
| Raw proxy returns stale content | Cache age/ETag/negative cache | Cache settings, outbound requests |
| Group returns wrong file | Duplicate path and member order | Group order, member content, digest |
| Consumer gets 404 but admin sees file | Browse/read privilege or wrong URL | User permissions, path |
| Storage growing rapidly | Uncleaned releases, website assets, proxy cache | Storage metrics, retention |
| Hash mismatch | File replaced, wrong path, redeploy, or stale manifest | Re-download, hash, audit |

### 15.1. Troubleshooting Workflow

1. Record the URL, HTTP method, status, response body, timestamp, and file hash.
2. Identify the actual Raw hosted/proxy/group repository and endpoint.
3. Verify publisher/consumer permissions and deployment policy.
4. Check Content-Disposition, MIME types, and strict validation.
5. Check reverse proxy body limits, timeouts, methods, and TLS.
6. If proxy, compare against upstream, cache headers, and remote logs.
7. If group, check path conflicts and member order.
8. Download the file directly from the member/hosted repo and compare checksums.
9. Only modify policies/caches after preserving pre-change evidence.

## 16. Hands-on Labs: Choosing Raw vs. a Specialized Format

### Lab A — Internal Installer

1. Design a Raw hosted path by product/version/platform.
2. Create a manifest containing source commit, CI run, and SHA-256.
3. Upload files and manifest using PUT.
4. Download using a consumer account.
5. Verify digests and permissions.
6. Explain why this is an appropriate Raw use case.

### Lab B — Java Dependency

1. Design a Maven hosted repository.
2. Compare against putting JAR/POM files in Raw.
3. Attempt Maven dependency resolution.
4. Explain the metadata/dependency semantics that Raw does not provide.

### Lab C — Static Website

1. Build a website into a `site` directory.
2. Upload files to Raw hosted.
3. Configure Content-Disposition Inline per policy.
4. Verify MIME types and relative asset paths.
5. Create an HTML page with an absolute URL to an external host and observe requests bypassing the Raw proxy.
6. Document limitations when using a Raw proxy to mirror websites.

### Lab D — Raw Group Conflict

1. Create two Raw members in the lab, each containing the same path with different content.
2. Create a group with a defined member order.
3. Download the path via the group and compare checksums.
4. Change the order in the lab and test again.
5. Explain why a Raw group has no merge/conflict resolution.

### PASS Criteria

| Criterion | Evidence |
|---|---|
| Decision | Explain Raw vs. native format based on client/protocol |
| Layout | Path/version/naming convention |
| Publish | Successful upload to hosted |
| Consumer | Correct file download per permissions |
| Integrity | Verifiable SHA-256/signature |
| HTTP behavior | Correct Content-Disposition and MIME |
| Proxy | Understand caching and non-rewriting of absolute URLs |
| Group | Understand member order and conflict behavior |
| Operations | Appropriate retention/backup/monitoring |
| Security | No leaked secrets, active content controlled |

## 17. Self-Check Questions

1. **Does Raw implement Maven/npm/Docker protocols?** No; it stores/serves files by HTTP path.
2. **When should you choose Raw hosted?** When publishing static files/binaries/websites that do not require package semantics.
3. **Does a Raw proxy rewrite URLs inside HTML?** No; absolute URLs may bypass the Nexus proxy.
4. **Does a Raw group resolve conflicts by version?** No; it returns the first matching content according to member order.
5. **What does Content-Disposition Attachment mean?** The browser typically downloads the file.
6. **Which use cases suit Inline?** Static sites or content approved for browser rendering.
7. **What does Strict Content Type Validation affect?** It may reject invalid/unrecognized MIME types.
8. **Can Raw uploads use HTTP PUT?** Yes, to a path in a Raw hosted repository.
9. **Is a multi-file website upload an atomic transaction?** No; each file is a separate request, requiring versioned paths and post-verification pointer updates.
10. **Does SHA256SUMS prove a trustworthy publisher?** No; a trusted checksum/signature source is required.
11. **Does Raw proxy Firewall scan arbitrary files for malware?** No; coverage is limited to supported catalogs/registries.
12. **Does Raw provide dependency resolution?** Not automatically.
13. **What happens if the same path exists in two group members?** The first matching member in order is returned.
14. **Should redeploy be enabled for all Raw releases?** No; prefer immutable paths/versions.
15. **What needs to be backed up?** Database, blob stores, and configuration using supported methods; also retain manifests/signatures/build records.

## Official References

- [Sonatype – Raw Repositories](https://help.sonatype.com/en/raw-repositories.html): Raw hosted/proxy/group, static websites, Content-Disposition, MIME validation, and HTTP PUT.
- [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html): hosted/proxy/group, cache age, and group ordering.
- [Sonatype – Uploading Components](https://help.sonatype.com/en/uploading-components.html): upload/read/browse privileges and hosted upload limits.
- [Sonatype – Browsing Repositories](https://help.sonatype.com/en/browsing-repositories.html): browsing paths, repository URLs, and permissions.
- [Sonatype – API Reference](https://help.sonatype.com/en/api-reference.html): repository administration, components, and browse API.
- [Sonatype – Repository Management](https://help.sonatype.com/en/repository-management.html): repository management permissions.

*Repository names, hostnames, paths, versions, and checksums in examples are illustrative. API capabilities, authentication, MIME validation, storage, and retention must be verified on the exact Nexus version/edition. Raw does not replace specialized package registries and does not inherently provide semantic versioning, dependency resolution, or general-purpose malware scanning.*
